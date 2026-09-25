"""List-model live tách từ AIProviderManager (26 v2 B8c).

Nhận mgr (AIProviderManager) để dùng config/cache/constants — manager giữ wrapper
mỏng cùng tên nên test/import hiện tại không đổi. Không đổi hành vi."""

import hashlib
import logging
import time
from typing import Any, Dict, List

import httpx

logger = logging.getLogger(__name__)


def list_models_for_provider(mgr, provider_id: str) -> Dict[str, Any]:
    config = mgr.load_config()
    provider = next((p for p in config["providers"] if p["id"] == provider_id), None)
    if not provider:
        raise ValueError(f"Provider ID '{provider_id}' không tồn tại.")

    cred_str = f"{provider.get('api_keys')}-{provider.get('api_key')}-{provider.get('base_url')}"
    cred_hash = hashlib.sha256(cred_str.encode("utf-8")).hexdigest()[:16]
    cache_key = (provider_id, cred_hash)

    now = time.time()
    if cache_key in mgr._cache:
        cached_time, cached_models = mgr._cache[cache_key]
        if now - cached_time < mgr.CACHE_TTL_SECONDS:
            return {"provider_id": provider_id, "models": cached_models,
                    "selected_model": provider.get("default_model", ""),
                    "source": "cache", "error": None,
                    "docs_url": provider.get("docs_url", "")}

    models, error_msg, source = [], None, "api"
    try:
        if provider["type"] == "gemini":
            if not provider.get("api_keys"):
                raise RuntimeError("Chưa nhập API key — hiển thị danh sách dự phòng.")
            models = _fetch_gemini_models(mgr, provider.get("api_keys", []))
        else:
            models = _fetch_openai_models(mgr, provider.get("api_key", ""), provider.get("base_url", ""))
    except Exception as e:
        logger.warning(f"Lỗi truy vấn models của {provider_id}: {e}")
        error_msg, source = str(e), "fallback"
        models = [{"id": m} for m in mgr.FALLBACK_MODELS.get(provider["type"], [])]

    current_model = provider.get("default_model", "")
    if current_model and not any(m.get("id") == current_model for m in models):
        models.insert(0, {"id": current_model})

    if source == "api" and models:
        mgr._cache[cache_key] = (now, models)

    return {"provider_id": provider_id, "models": models,
            "selected_model": current_model, "source": source, "error": error_msg,
            "docs_url": provider.get("docs_url", "")}

def model_info(mgr, provider_id: str, model: str) -> Dict[str, Any]:
    """Chi tiết 1 model: limits + quota (fail-soft, thiếu thì None)."""
    provider = mgr.get_by_id(provider_id)
    info: Dict[str, Any] = {"provider_id": provider_id, "model": model,
                            "input_limit": None, "output_limit": None,
                            "context_length": None, "pricing": None,
                            "is_free": False, "rate_limits": {},
                            "docs_url": provider.get("docs_url", "")}
    try:
        if provider["type"] == "gemini":
            if provider.get("api_keys"):
                data = _gemini_model_get(mgr, provider["api_keys"][0], model)
                info["input_limit"] = data.get("inputTokenLimit")
                info["output_limit"] = data.get("outputTokenLimit")
                info["description"] = data.get("description", "")
            info["quota_url"] = mgr.GEMINI_QUOTA_URL  # REST không trả quota
        else:
            for m in _fetch_openai_models(mgr, provider.get("api_key", ""), provider.get("base_url", "")):
                if m.get("id") == model:
                    info.update({k: m.get(k) for k in ("context_length", "pricing", "is_free") if m.get(k) is not None})
                    break
            quota = get_quota(mgr, provider)
            if quota:
                info["rate_limits"] = quota
    except Exception as e:
        info["error"] = str(e)
    return info

def get_quota(mgr, provider: Dict[str, Any]) -> Dict[str, Any]:
    """Usage/limit của key. Chỉ OpenRouter hỗ trợ (/auth/key); Gemini → {}."""
    base = (provider.get("base_url") or "")
    if "openrouter.ai" not in base or not provider.get("api_key"):
        return {}
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(f"{base.rstrip('/')}/auth/key",
                              headers={"Authorization": f"Bearer {provider['api_key']}"})
            if resp.status_code != 200:
                return {}
            d = resp.json().get("data", {})
            return {k: d[k] for k in ("usage", "limit") if d.get(k) is not None}
    except Exception:
        return {}

def _gemini_model_get(mgr, api_key: str, model: str) -> Dict[str, Any]:
    name = model if "/" in model else f"models/{model}"
    url = f"https://generativelanguage.googleapis.com/v1beta/{name}?key={api_key}"
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(url)
        if resp.status_code != 200:
            raise RuntimeError(f"Gemini API error ({resp.status_code})")
        return resp.json()

def _fetch_gemini_models(mgr, api_keys: List[str]) -> List[Dict[str, Any]]:
    if not api_keys or not api_keys[0]:
        return [{"id": m} for m in mgr.FALLBACK_MODELS["gemini"]]
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_keys[0]}"
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(url)
        if resp.status_code != 200:
            raise RuntimeError(f"Gemini API error ({resp.status_code})")
        data = resp.json()
    models = []
    for item in data.get("models", []):
        if "generateContent" not in item.get("supportedGenerationMethods", []):
            continue
        name = item.get("name", "").replace("models/", "")
        if not (name.startswith("gemini-") or name.startswith("gemma-")):
            continue
        models.append({"id": name,
                       "name": item.get("displayName", name),
                       "input_limit": item.get("inputTokenLimit"),
                       "output_limit": item.get("outputTokenLimit")})
    models.sort(key=lambda m: m["id"], reverse=True)
    return models or [{"id": m} for m in mgr.FALLBACK_MODELS["gemini"]]

def _fetch_openai_models(mgr, api_key: str, base_url: str) -> List[Dict[str, Any]]:
    base = base_url.strip().rstrip("/") if base_url else "https://api.openai.com/v1"
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(f"{base}/models", headers=headers)
        if resp.status_code != 200:
            raise RuntimeError(f"OpenAI API error ({resp.status_code})")
        data = resp.json()
    models = []
    for item in data.get("data", []):
        if "id" not in item:
            continue
        pricing = item.get("pricing", {})
        free = item["id"].endswith(":free") or (
            pricing.get("prompt") in ("0", 0) and pricing.get("completion") in ("0", 0))
        models.append({"id": item["id"], "name": item.get("name", item["id"]),
                       "context_length": item.get("context_length"),
                       "pricing": pricing or None, "is_free": bool(free)})
    models.sort(key=lambda m: m["id"])
    return models or [{"id": m} for m in mgr.FALLBACK_MODELS["openai"]]
