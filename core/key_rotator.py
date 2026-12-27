"""Xoay key tối giản: mỗi key thử tối đa 1 lần/chunk, hết key thì dừng."""

from typing import List, Optional


class KeyRotator:
    def __init__(self, keys: List[str]):
        self.keys = list(dict.fromkeys(k.strip() for k in keys if k.strip()))
        self.current_idx = 0
        self._tried_in_chunk = set()

    def has_keys(self) -> bool:
        return len(self.keys) > 0

    def start_chunk_attempt(self):
        """Đặt lại danh sách key đã thử cho chunk mới."""
        self._tried_in_chunk.clear()

    def get_current_key(self) -> str:
        if not self.keys:
            raise ValueError("Danh sách API Key đang trống! Vui lòng nạp key vào config/providers.json.")
        return self.keys[self.current_idx]

    def _next_untried(self) -> Optional[int]:
        # Không quay lại key đã 429 trong chunk này: chỉ tiến, tìm key chưa thử tiếp theo
        for i in range(self.current_idx + 1, len(self.keys)):
            if i not in self._tried_in_chunk:
                return i
        return None

    def try_next_key(self) -> Optional[str]:
        """Chuyển sang key tiếp theo khi gặp 429. None nếu đã thử hết."""
        self._tried_in_chunk.add(self.current_idx)
        nxt = self._next_untried()
        if nxt is None:
            return None
        self.current_idx = nxt
        return self.keys[self.current_idx]
