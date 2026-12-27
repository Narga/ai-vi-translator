"""AI Provider Manager: lưu API keys, dynamic model listing & model selection.

Hỗ trợ Google Gemini & OpenAI-Compatible (OpenRouter, Groq, Ollama, DeepSeek).
`config/providers.json` là nguồn sự thật duy nhất (SSOT).
Theo docs/06_AI_MODELS_MANAGEMENT_SPEC.md (học từ Novel-Translator).
"""

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_DIR = PROJECT_ROOT / "config"


class AIProviderManager:
    CACHE_TTL_SECONDS = 300  # Bộ đệm 5 phút

    # Thinking budgets cho Gemini (OFF = bỏ hẳn thinkingConfig, dùng default API).
    # OpenAI-compatible: API không hỗ trợ → bỏ qua hoàn toàn.
    THINKING_LEVELS = ("OFF", "LOW", "MEDIUM", "HIGH")
    THINKING_BUDGETS = {"OFF": 0, "LOW": 1024, "MEDIUM": 8192, "HIGH": 24576}

    # Link docs mặc định theo host quen (khi API không trả đủ metadata).
    DOCS_URLS = (
        ("openrouter.ai", "https://openrouter.ai/models"),
        ("api.groq.com", "https://console.groq.com/docs/models"),
        ("api.deepseek.com", "https://api-docs.deepseek.com/"),
        ("api.mistral.ai", "https://docs.mistral.ai/getting-started/models/"),
        ("11434", "https://ollama.com/library"),
        ("api.openai.com", "https://platform.openai.com/docs/models"),
    )
    GEMINI_DOCS_URL = "https://ai.google.dev/gemini-api/docs/models"
    GEMINI_QUOTA_URL = "https://aistudio.google.com/app/plan"

    # Dự phòng khi mất mạng/key lỗi. Danh sách live từ API mới là chuẩn —
    # fallback chỉ để UI không chết, sẽ lỗi thời theo thời gian là bình thường.
    FALLBACK_MODELS = {
        "gemini": [
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "gemini-1.5-flash",
            "gemini-1.5-pro",
        ],
        "openai": [
            "gpt-4o",
            "gpt-4o-mini",
        ],
    }

    def __init__(self, config_dir: Path = DEFAULT_CONFIG_DIR):
        self.config_dir = Path(config_dir)
        self.config_file = self.config_dir / "providers.json"
        self._cache: Dict[Tuple[str, str], Tuple[float, List[str]]] = {}
        self._ensure_config_exists()

    # ------------------------------------------------------------------
    # 1. File cấu hình (atomic write + migration 1 chiều từ keys.json)
    # ------------------------------------------------------------------
    def _ensure_config_exists(self) -> None:
        if self.config_file.exists():
            return
        migrated = self._migrate_legacy()
        self.save_config(migrated or {
            "version": 1,
            "active_id": "gemini-default",
            "providers": [{
                "id": "gemini-default",
                "type": "gemini",
                "name": "Google Gemini",
                "api_keys": [],
                "default_model": "",
            }],
        })

    def _migrate_legacy(self) -> Optional[Dict[str, Any]]:
        """Migration 1 chiều: keys.json + config.json cũ -> providers.json."""
        keys_file = self.config_dir / "keys.json"
        cfg_file = self.config_dir / "config.json"
        if not keys_file.exists() and not cfg_file.exists():
            return None
        try:
            keys = json.loads(keys_file.read_text(encoding="utf-8")) if keys_file.exists() else {}
            cfg = json.loads(cfg_file.read_text(encoding="utf-8")) if cfg_file.exists() else {}
        except Exception:
            return None
        if not isinstance(keys, dict):
            keys = {}
        if not isinstance(cfg, dict):
            cfg = {}
        gemini_keys = [k for k in keys.get("gemini_keys", []) if isinstance(k, str) and k.strip()]
        oa_keys = [k for k in keys.get("openai_compat_keys", []) if isinstance(k, str) and k.strip()]
        providers = []
        if gemini_keys or not oa_keys:
            providers.append({
                "id": "gemini-default", "type": "gemini", "name": "Google Gemini",
                "api_keys": gemini_keys, "default_model": "",
            })
        if oa_keys:
            prov_cfg = cfg.get("providers", {}).get("openai_compat", {}) if isinstance(cfg.get("providers"), dict) else {}
            providers.append({
                "id": "openai-compat", "type": "openai", "name": "OpenAI-Compatible",
                "api_key": oa_keys[0], "base_url": prov_cfg.get("base_url", "https://openrouter.ai/api/v1"),
                "default_model": "",
            })
        if not providers:
            return None
        logger.info("Migrated legacy keys.json -> providers.json")
        return {"version": 1, "active_id": providers[0]["id"], "providers": providers}

    def load_config(self) -> Dict[str, Any]:
        if not self.config_file.exists():
            self._ensure_config_exists()
        try:
            with open(self.config_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            bak = self.config_file.with_suffix(".json.bak")
            if bak.exists():
                logger.warning("providers.json hỏng, khôi phục từ .bak")
                with open(bak, "r", encoding="utf-8") as f:
                    data = json.load(f)
            else:
                raise RuntimeError(f"providers.json bị corrupt và không có backup: {e}")
        for p in data.get("providers", []):  # điền default cho record cũ (in-memory)
            p.setdefault("thinking", "OFF")
            p.setdefault("docs_url", self.guess_docs_url(p))
        return data

    def save_config(self, data: Dict[str, Any]) -> None:
        """Atomic write + backup + validate (chuẩn fileops.atomic_write_json)."""
        from core.fileops import atomic_write_json  # import muộn, tránh circular
        self.config_dir.mkdir(parents=True, exist_ok=True)
        try:
            atomic_write_json(self.config_file, data, validator=self._validate)
        except ValueError:
            raise
        except Exception as e:
            raise RuntimeError(f"Lưu providers.json thất bại: {e}")

    @staticmethod
    def _validate(data: Dict[str, Any]) -> None:
        if not isinstance(data.get("providers"), list):
            raise ValueError("providers phải là array")
        ids = [p.get("id") for p in data["providers"]]
        if data.get("active_id") not in ids:
            raise ValueError(f"active_id '{data.get('active_id')}' không tồn tại trong providers")

    # ------------------------------------------------------------------
    # 2. Truy vấn provider đang dùng
    # ------------------------------------------------------------------
    def get_active(self) -> Dict[str, Any]:
        config = self.load_config()
        active = next((p for p in config["providers"] if p.get("id") == config.get("active_id")), None)
        if active:
            return active
        return config["providers"][0]

    def get_by_id(self, provider_id: str) -> Dict[str, Any]:
        config = self.load_config()
        p = next((x for x in config["providers"] if x.get("id") == provider_id), None)
        if not p:
            raise ValueError(f"Provider ID '{provider_id}' không tồn tại.")
        return p

    def get_keys(self, provider: Dict[str, Any]) -> List[str]:
        """Keys xoay vòng: Gemini = mảng, OpenAI = key đơn."""
        if provider.get("type") == "gemini":
            return [k for k in provider.get("api_keys", []) if isinstance(k, str) and k.strip()]
        k = (provider.get("api_key") or "").strip()
        return [k] if k else []

    # ------------------------------------------------------------------
    # 3. Cập nhật keys/model (sentinel protection) + đổi active
    # ------------------------------------------------------------------
    def update_provider_keys_and_model(
        self,
        provider_id: str,
        api_keys: Optional[List[str]] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        selected_model: Optional[str] = None,
        thinking: Optional[str] = None,
        docs_url: Optional[str] = None,
    ) -> bool:
        config = self.load_config()
        provider = next((p for p in config["providers"] if p["id"] == provider_id), None)
        if not provider:
            raise ValueError(f"Provider ID '{provider_id}' không tồn tại.")

        if api_keys is not None:  # single-user: lưu nguyên danh sách đang sửa
            if not isinstance(api_keys, list) or not all(isinstance(k, str) for k in api_keys):
                raise ValueError("api_keys phải là danh sách chuỗi.")
            provider["api_keys"] = [k.strip() for k in api_keys if k.strip()]

        if api_key is not None:
            provider["api_key"] = api_key.strip()

        if base_url is not None:
            provider["base_url"] = base_url.strip().rstrip("/")
            if not docs_url:  # đổi host → gợi ý lại docs
                provider["docs_url"] = self.guess_docs_url(provider)

        if selected_model is not None and selected_model.strip():
            model_clean = selected_model.strip()
            self._validate_model_namespace(provider["type"], model_clean, provider.get("base_url", ""))
            provider["default_model"] = model_clean

        if thinking is not None:
            lvl = thinking.strip().upper()
            if lvl not in self.THINKING_LEVELS:
                raise ValueError(f"Thinking phải là một trong {self.THINKING_LEVELS}.")
            provider["thinking"] = lvl

        if docs_url is not None:
            provider["docs_url"] = docs_url.strip()

        self.save_config(config)
        return True

    def add_provider(self, name: str, ptype: str, base_url: str = "", api_key: str = "") -> Dict[str, Any]:
        """Thêm provider OpenAI-compatible (hoặc gemini thứ 2). Trả record mới."""
        if ptype not in ("gemini", "openai"):
            raise ValueError("type phải là 'gemini' hoặc 'openai'.")
        slug = "".join(c.lower() if (c.isalnum()) else "-" for c in name.strip()).strip("-") or "provider"
        config = self.load_config()
        ids = {p["id"] for p in config["providers"]}
        pid, n = slug, 2
        while pid in ids:
            pid, n = f"{slug}-{n}", n + 1
        record: Dict[str, Any] = {"id": pid, "type": ptype, "name": name.strip(),
                                  "default_model": "", "thinking": "OFF"}
        if ptype == "gemini":
            record["api_keys"] = [api_key.strip()] if api_key.strip() else []
        else:
            record["api_key"] = api_key.strip()
            record["base_url"] = base_url.strip().rstrip("/")
        record["docs_url"] = self.guess_docs_url(record)
        config["providers"].append(record)
        self.save_config(config)
        return record

    def remove_provider(self, provider_id: str) -> None:
        config = self.load_config()
        if config.get("active_id") == provider_id:
            raise ValueError("Không xóa provider đang active. Đổi active trước.")
        if len(config["providers"]) <= 1:
            raise ValueError("Không xóa provider cuối cùng.")
        config["providers"] = [p for p in config["providers"] if p["id"] != provider_id]
        self.save_config(config)

    def set_active_provider(self, provider_id: str) -> None:
        config = self.load_config()
        if not any(p["id"] == provider_id for p in config["providers"]):
            raise ValueError(f"Provider ID '{provider_id}' không tồn tại.")
        config["active_id"] = provider_id
        self.save_config(config)

    # ------------------------------------------------------------------
    # 4. Dynamic model listing: implementation ở core.provider_catalog (26 v2 B8c).
    #    Wrapper mỏng giữ nguyên tên/sign để test/import hiện tại không đổi.
    # ------------------------------------------------------------------
    def list_models_for_provider(self, provider_id: str) -> Dict[str, Any]:
        from core import provider_catalog as _cat
        return _cat.list_models_for_provider(self, provider_id)

    def model_info(self, provider_id: str, model: str) -> Dict[str, Any]:
        from core import provider_catalog as _cat
        return _cat.model_info(self, provider_id, model)

    def get_quota(self, provider: Dict[str, Any]) -> Dict[str, Any]:
        from core import provider_catalog as _cat
        return _cat.get_quota(self, provider)


    # ------------------------------------------------------------------
    # 5. Helpers
    # ------------------------------------------------------------------
    def thinking_budget(self, provider: Dict[str, Any]) -> Optional[int]:
        """Budget gửi kèm request. None = bỏ hẳn (OFF hoặc không phải Gemini)."""
        if provider.get("type") != "gemini":
            return None  # OpenAI-compatible: API không hỗ trợ, bỏ qua hoàn toàn
        lvl = (provider.get("thinking") or "OFF").upper()
        if lvl not in self.THINKING_BUDGETS or lvl == "OFF":
            return None
        return self.THINKING_BUDGETS[lvl]

    @classmethod
    def guess_docs_url(cls, provider: Dict[str, Any]) -> str:
        if provider.get("type") == "gemini":
            return cls.GEMINI_DOCS_URL
        base = (provider.get("base_url") or "").lower()
        for host, url in cls.DOCS_URLS:
            if host in base:
                return url
        return ""
    def _validate_model_namespace(self, provider_type: str, model: str, base_url: str) -> None:
        if provider_type == "gemini":
            if not (model.startswith("gemini-") or model.startswith("gemma-")):
                raise ValueError(f"Model '{model}' không hợp lệ cho Google Gemini.")
        elif provider_type == "openai":
            if not ("openrouter.ai" in (base_url or "") or "/" in model):
                if model.startswith(("gemini-", "gemma-")):
                    raise ValueError(f"Model '{model}' thuộc Gemini, không hợp lệ cho OpenAI chuẩn.")

    @staticmethod
    def mask_key(key: str) -> str:
        if not key:
            return ""
        if len(key) <= 8:
            return "****"
        return f"{key[:4]}...{key[-4:]}"

    def masked_providers(self, mask: bool = False) -> Dict[str, Any]:
        """Dữ liệu cho UI. Single-user: mặc định trả FULL key để sửa trực tiếp.
        mask=True chỉ dùng khi cần che (log/share)."""
        config = self.load_config()
        out = []
        for p in config["providers"]:
            q = dict(p)
            if mask:
                if "api_keys" in q:
                    q["api_keys"] = [self.mask_key(k) for k in q["api_keys"]]
                if "api_key" in q:
                    q["api_key"] = self.mask_key(q["api_key"])
            out.append(q)
        return {"version": config.get("version", 1), "active_id": config.get("active_id"), "providers": out}
