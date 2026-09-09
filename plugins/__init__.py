"""Cơ chế plugin tối giản.
Quy ước: 1 plugin = 1 module trong gói này, khai báo PLUGIN:
  {"id","name","description","version",
   "actions": {action: {"label","description","handler"}}}
handler(ctx, payload) -> dict; raise ValueError -> 400 {"error"}.
Bật/tắt: config/plugins.json {"<id>": bool} (thiếu key = bật với built-in).
Hot-toggle: load_plugins() đọc config mỗi lần gọi → hiệu lực NGAY, không restart.
Registry tĩnh: chỉ module trong _REGISTRY mới được load, check enabled
TRƯỚC khi import → plugin tắt không chạy code cấp module.
"""
import importlib
import json
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

# (module, plugin-id, tên hiển thị). Plugin mới chưa có mặt ở đây mặc định KHÔNG load.
_REGISTRY = (
    ("convert", "convert", "Chuyển đổi định dạng"),
    ("epub", "epub", "Đóng sách EPUB"),
    ("splitmerge", "splitmerge", "Chia/Ghép file"),
)

_CONFIG = Path(__file__).resolve().parent.parent / "config" / "plugins.json"


def _enabled_map():
    try:
        d = json.loads(_CONFIG.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def load_plugins():
    """{id: {"meta": {...json được...}, "actions": {action: handler}}}.
    Plugin import lỗi → bỏ qua lặng lẽ, không giết cả dàn."""
    enabled = _enabled_map()
    out = {}
    for mod_name, pid, _label in _REGISTRY:
        if not enabled.get(pid, True):
            continue  # check TRƯỚC import: tắt là không chạy code module
        try:
            m = importlib.import_module(f"plugins.{mod_name}")
            meta = m.PLUGIN
            # Validate tường minh (KHÔNG dùng assert — bị loại khi chạy python -O).
            if not isinstance(meta, dict) or not set(("id", "name", "actions")) <= set(meta):
                raise ValueError(f"PLUGIN thiếu key id/name/actions: plugins.{mod_name}")
            if meta["id"] != pid:  # registry và PLUGIN.id phải khớp
                raise ValueError(f"PLUGIN.id {meta['id']!r} lệch registry {pid!r}")
            if not isinstance(meta["actions"], dict):
                raise ValueError(f"PLUGIN.actions phải là dict: plugins.{mod_name}")
            out[pid] = {
                "meta": {
                    "id": meta["id"],
                    "name": meta.get("name", meta["id"]),
                    "description": meta.get("description", ""),
                    "version": meta.get("version", "1.0"),
                "actions": {
                    a: {"label": v.get("label", a),
                        "description": v.get("description", ""),
                        "fields": v.get("fields", []),  # khai báo form (§17.F2, JSON-safe)
                        "per_file": bool(v.get("per_file", False)),  # frontend gọi 1 POST/file
                        "requires_files": bool(v.get("requires_files", False))}  # chặn files rỗng ở UI
                    for a, v in meta["actions"].items()
                },
                },
                "actions": {a: v["handler"] for a, v in meta["actions"].items()},
            }
        except Exception:
            # Lỗi cấp module bất kỳ (kể cả RuntimeError) → bỏ qua plugin này,
            # không giết cả dàn, không crash GET /api/plugins.
            logger.warning("bỏ qua plugin lỗi: plugins.%s", mod_name, exc_info=True)
            continue
    return out


def list_status():
    """Contract cho GET /api/plugins:
    {"plugins": [...bật...], "disabled": [{id, name}], "broken": [{id, name}]}.
    Tên plugin tắt/hỏng lấy từ registry tĩnh — không import module đã tắt.
    Phân biệt tắt-chủ-đích (disabled) với bật-nhưng-import-hỏng (broken)."""
    loaded = load_plugins()
    enabled = _enabled_map()
    on = set(loaded)
    plugins = [{"id": pid, **p["meta"]} for pid, p in sorted(loaded.items())]
    disabled, broken = [], []
    for _, pid, label in _REGISTRY:
        if pid in on:
            continue
        if enabled.get(pid, True):
            broken.append({"id": pid, "name": label})  # bật nhưng load hỏng
        else:
            disabled.append({"id": pid, "name": label})
    return {"plugins": plugins, "disabled": disabled, "broken": broken}


def set_enabled(pid: str, on: bool) -> dict:
    from core.fileops import guard_name  # import muộn, tránh circular
    guard_name(pid)
    if pid not in {p for _, p, _ in _REGISTRY}:
        raise ValueError(f"Plugin không tồn tại: {pid!r}")  # id lạ → 400, không ghi rác
    try:
        d = json.loads(_CONFIG.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            d = {}
    except (OSError, ValueError):
        d = {}
    d[pid] = bool(on)
    _CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = _CONFIG.with_name(_CONFIG.name + ".tmp")  # atomic: crash không hỏng config
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, _CONFIG)
    return {"id": pid, "enabled": bool(on)}
