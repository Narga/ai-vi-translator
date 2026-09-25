"""Client OpenAI-compatible (OpenRouter/Groq/DeepSeek/Ollama): BaseAIClient + hook riêng."""

from core.ai_base import BaseAIClient
from core.errors import AIResponseError


class OpenAICompatClient(BaseAIClient):
    error_prefix = "OPENAI-COMPAT"

    def __init__(self, key_rotator, model, base_url,
                 timeout_seconds: float = 90.0):
        super().__init__(key_rotator, model, timeout_seconds)
        self.base_url = base_url.rstrip("/")

    def _build_request(self, key, prompt):
        return (
            f"{self.base_url}/chat/completions",
            {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.3,
            },
            {"Authorization": f"Bearer {key}"},
        )

    def _extract_text(self, data):
        choices = data.get("choices")
        msg = (choices or [{}])[0].get("message", {}) or {}
        text = msg.get("content", "") if isinstance(msg, dict) else ""
        if not text or not text.strip():
            raise AIResponseError(AIResponseError.EMPTY,
                                  "AI không trả về nội dung (response rỗng)!")
        return text

    def _all_429_error(self):
        return RuntimeError(
            "❌ TẤT CẢ OPENAI-COMPAT KEY ĐỀU 429! Chạy lại sau ít phút."
        )

    def _connect_error(self):
        return ConnectionError("❌ LỖI KẾT NỐI tới OpenAI-compatible endpoint!")

    def _http_error(self, status, text):
        return RuntimeError(
            f"❌ LỖI TỪ OPENAI-COMPAT (Mã HTTP {status}): {text}"
        )
