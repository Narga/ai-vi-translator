import json
from pathlib import Path
from typing import Dict, Any

from core.file_handler import atomic_write_text

# Định vị đường dẫn tuyệt đối theo thư mục gốc của project
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"
CONFIG_FILE = CONFIG_DIR / "config.json"
# KEYS_FILE cũ (config/keys.json) đã ngừng tạo/đọc ở đây:
# - key đọc/ghi theo provider do AIProviderManager.get_keys/update_provider_keys_and_model (providers.json SSOT).
# - migration 1 chiều máy cũ giữ ở AIProviderManager._migrate_legacy (chạy khi thiếu providers.json).

DEFAULT_CONFIG = {
    "max_chunk_chars": 16000,
    "timeout_seconds": 90,
    "api_delay_seconds": 2.0,
    "default_prompt": "default_translation.txt",
}


def _num(v, default, integer=False, allow_zero=False):
    try:
        n = float(v)
    except (ValueError, TypeError):
        return default
    if n > 0 or (allow_zero and n == 0):
        return int(n) if integer else n
    return default


def normalize_prefs(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Chuẩn hóa prefs về contract duy nhất (manifesto v2.4 §8).
    Sai → rơi về mặc định, key lạ → bỏ. Dùng chung cho get_config() và PUT /api/settings."""
    raw = raw if isinstance(raw, dict) else {}
    prefs = {
        "max_chunk_chars": _num(raw.get("max_chunk_chars", 16000), 16000, integer=True),
        "timeout_seconds": _num(raw.get("timeout_seconds", 90), 90.0),
        "api_delay_seconds": _num(raw.get("api_delay_seconds", 2.0), 2.0, allow_zero=True),
    }
    dp = raw.get("default_prompt", "default_translation.txt")
    prefs["default_prompt"] = dp.strip() if isinstance(dp, str) and dp.strip().endswith(".txt") \
        and "/" not in dp and "\\" not in dp else "default_translation.txt"
    return prefs


class AppConfig:
    def __init__(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self._ensure_files()

    def _ensure_files(self):
        if not CONFIG_FILE.exists():
            atomic_write_text(CONFIG_FILE, json.dumps(DEFAULT_CONFIG, indent=2, ensure_ascii=False))
        # không tạo keys.json rỗng nữa (xem ghi chú KEYS_FILE trên đầu file)

    def get_config(self) -> Dict[str, Any]:
        if CONFIG_FILE.exists():
            try:
                data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            except Exception:
                data = {}
        else:
            data = {}
        return normalize_prefs(data)
