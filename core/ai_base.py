"""BaseAIClient: 1 vòng retry/rotate/classify cho mọi provider REST (D1).

Policy retry (classify + MAX_SAME_KEY_ATTEMPTS) nằm chết trong base;
message người dùng nằm ở 6 hook subclass override. _extract_text báo lỗi
nghiệp vụ bằng AIResponseError(code) — base trả lại nguyên, không bọc."""

import asyncio
import logging

import httpx

from core.errors import AIResponseError, MAX_SAME_KEY_ATTEMPTS, TranslateCancelled, classify
from core.key_rotator import KeyRotator

logger = logging.getLogger(__name__)


async def _post_or_abort(client, url, *, json=None, headers=None, abort=None):
    """POST có thể hủy GIỮA request: abort.set() -> cắt kết nối, raise TranslateCancelled.
    Không abort thì hành vi cũ. CancelledError (BaseException) không bị nuốt bởi
    các except httpx bên dưới."""
    task = asyncio.create_task(client.post(url, json=json, headers=headers))
    if abort is None:
        return await task
    while not task.done():
        if abort.is_set():
            task.cancel()
            raise TranslateCancelled("Đã hủy giữa request — kết nối đã cắt")
        await asyncio.sleep(0.05)
    return task.result()


class BaseAIClient:
    error_prefix = "AI"  # subclass đè để log rõ provider

    def __init__(self, rotator: KeyRotator, model: str, timeout_seconds: float = 90.0):
        self.rotator = rotator
        self.model = model
        self.timeout = float(timeout_seconds)

    # ---- 6 hook subclass override ----
    def _build_request(self, key: str, prompt: str):
        """-> (url, payload, headers|None)."""
        raise NotImplementedError

    def _extract_text(self, data: dict) -> str:
        """Parse text từ JSON đã verify dict. Lỗi nghiệp vụ -> AIResponseError(code, text cũ)."""
        raise NotImplementedError

    def _all_429_error(self) -> RuntimeError:
        raise NotImplementedError

    def _connect_error(self) -> ConnectionError:
        return ConnectionError(
            f"❌ LỖI KẾT NỐI MẠNG! Không thể kết nối tới {self.error_prefix}.")

    def _timeout_error(self) -> TimeoutError:
        return TimeoutError(f"❌ QUÁ THỜI GIAN CHỜ ({self.timeout}s)! AI không phản hồi kịp.")

    def _http_error(self, status: int, text: str) -> RuntimeError:
        return RuntimeError(f"❌ LỖI TỪ {self.error_prefix} (Mã HTTP {status}): {text}")

    async def translate_chunk(self, prompt: str, on_attempt=None, abort=None) -> str:
        """on_attempt(attempt, key_idx): callback trước mỗi lần gọi HTTP.
        abort (threading.Event): hủy cả request đang bay, không chỉ giữa chunk."""
        self.rotator.start_chunk_attempt()
        same_key_tries = 0

        while True:
            key = self.rotator.get_current_key()
            url, payload, headers = self._build_request(key, prompt)
            if on_attempt:
                on_attempt(same_key_tries + 1, self.rotator.current_idx)

            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await _post_or_abort(client, url, json=payload,
                                                     headers=headers, abort=abort)

                    if resp.status_code == 429:
                        same_key_tries = 0
                        if self.rotator.try_next_key() is not None:
                            logger.warning("⚠️ %s 429, đổi key...", self.error_prefix)
                            continue
                        raise self._all_429_error()

                    resp.raise_for_status()

                    try:
                        data = resp.json()
                        if not isinstance(data, dict):
                            raise AIResponseError(AIResponseError.BAD_SCHEMA,
                                                  "Cấu trúc response từ AI không hợp lệ (JSON không phải object)")
                        text = self._extract_text(data)
                    except AIResponseError:
                        raise  # message nghiệp vụ của subclass giữ nguyên
                    except (AttributeError, KeyError, TypeError, ValueError) as e:
                        raise AIResponseError(AIResponseError.BAD_SCHEMA,
                            f"Cấu trúc response từ AI không hợp lệ ({type(e).__name__})")
                    if not text or not text.strip():
                        raise AIResponseError(AIResponseError.EMPTY, "AI trả về nội dung rỗng!")
                    return text

            except (httpx.ConnectError, httpx.TimeoutException) as e:
                same_key_tries += 1
                if same_key_tries < MAX_SAME_KEY_ATTEMPTS:
                    logger.warning("⚠️ Lỗi tạm thời, thử lại cùng key (%s/%s)...",
                                   same_key_tries + 1, MAX_SAME_KEY_ATTEMPTS)
                    continue
                raise self._timeout_error() if isinstance(e, httpx.TimeoutException) \
                    else self._connect_error()
            except httpx.HTTPStatusError as e:
                if classify(status_code=e.response.status_code) == "retry_same":
                    same_key_tries += 1
                    if same_key_tries < MAX_SAME_KEY_ATTEMPTS:
                        logger.warning("⚠️ %s %s, thử lại cùng key...",
                                       self.error_prefix, e.response.status_code)
                        continue
                raise self._http_error(e.response.status_code, e.response.text)
            except httpx.RequestError as e:
                raise ConnectionError(
                    f"❌ LỖI MẠNG ({type(e).__name__})! Không thể hoàn tất request tới AI.")
