"""Client Google Gemini qua REST thuần (httpx, zero SDK): BaseAIClient + hook riêng."""

from core.ai_base import BaseAIClient
from core.errors import AIResponseError


class GeminiClient(BaseAIClient):
    error_prefix = "GEMINI"

    def __init__(self, key_rotator, model: str = "",
                 timeout_seconds: float = 90.0, thinking_budget: int | None = None):
        super().__init__(key_rotator, model, timeout_seconds)
        # None/OFF = bỏ hẳn thinkingConfig (dùng default API)
        self.thinking_budget = thinking_budget

    def _build_request(self, key, prompt):
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.3},
        }
        if self.thinking_budget:
            payload["generationConfig"]["thinkingConfig"] = {
                "thinkingBudget": self.thinking_budget}
        return url, payload, None

    def _extract_text(self, data):
        candidates = data.get("candidates", [])
        first = candidates[0] if candidates else {}
        parts = first.get("content", {}).get("parts", []) if isinstance(first, dict) else []
        text = parts[0].get("text", "") if parts and isinstance(parts[0], dict) else ""
        if not candidates:
            raise AIResponseError(AIResponseError.SAFETY_BLOCK,
                "AI không trả về kết quả nội dung (Có thể bị bộ lọc an toàn chặn)!")
        if not text or not text.strip():
            raise AIResponseError(AIResponseError.EMPTY, "AI trả về nội dung rỗng!")
        return text

    def _all_429_error(self):
        return RuntimeError(
            "❌ TẤT CẢ API KEY ĐỀU BỊ LỖI 429 (RATE LIMIT)! Vui lòng chạy lại sau ít phút."
        )

    def _connect_error(self):
        return ConnectionError(
            "❌ LỖI KẾT NỐI MẠNG! Không thể kết nối tới Google Gemini. Vui lòng kiểm tra mạng."
        )

    def _http_error(self, status, text):
        return RuntimeError(
            f"❌ LỖI TỪ GEMINI (Mã HTTP {status}): {text}"
        )
