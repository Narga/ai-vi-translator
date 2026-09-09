"""Plugin Chuyển đổi định dạng: 6 chiều txt/md/html trên file của 1 project."""

from core.convert import CONVERTERS
from core.fileops import atomic_write_text, guard_name, read_text_strict, unique_name

TARGETS = ("txt", "md", "html")


def _convert_action(ctx, payload):
    files = payload.get("files") or []
    side = payload.get("side", "sources")
    target = (payload.get("target") or "").lower()
    if side not in ("sources", "results"):
        raise ValueError("side phải là sources|results")
    if target not in TARGETS:
        raise ValueError("target phải là txt|md|html")
    src_dir = ctx["sources"] if side == "sources" else ctx["results"]
    wipe = bool(payload.get("delete_source"))  # §14.P3: mặc định TẮT, checkbox explicit mới xóa
    converted, skipped, errors, deleted = [], [], {}, []
    for name in files:
        raw = name if isinstance(name, str) else repr(name)  # fallback khi tên xấu
        clean = None
        try:
            clean = guard_name(name)
            src_ext = clean.rsplit(".", 1)[-1].lower() if "." in clean else ""
            if src_ext == target:
                raise ValueError("đã đúng định dạng, không cần chuyển")
            fn = CONVERTERS.get((src_ext, target))
            if fn is None:
                raise ValueError(f"không chuyển được .{src_ext} → .{target}")
            text = read_text_strict(src_dir / clean)  # binary → ValueError → skipped
        except (ValueError, FileNotFoundError) as e:  # file mất giữa chừng → errors, không 500
            if isinstance(e, ValueError) and "UTF-8" in str(e):
                skipped.append(clean if clean is not None else raw)
            else:
                errors[clean if clean is not None else raw] = str(e)
            continue
        new_name = unique_name(src_dir, clean.rsplit(".", 1)[0] + "." + target)
        atomic_write_text(src_dir / new_name, fn(text))
        converted.append({"old": clean, "new": new_name})
        if wipe:  # chỉ xóa sau khi ghi xong; lỗi xóa → giữ file mới, ghi errors
            try:
                (src_dir / clean).unlink()
            except OSError as e:
                errors[clean] = f"Không xóa được file gốc: {e}"
            else:
                deleted.append(clean)
    return {"converted": converted, "skipped": skipped, "errors": errors, "deleted": deleted}


PLUGIN = {
    "id": "convert",
    "name": "Chuyển đổi định dạng",
    "description": "Chuyển file txt/md/html qua lại (6 chiều), lưu cạnh file gốc.",
    "version": "1.0",
    "actions": {
        "convert": {
            "label": "Chuyển đổi",
            "description": "files[] + side + target → file mới đổi ext",
            "handler": _convert_action,
            "per_file": True,  # frontend gọi 1 POST/file để log tiến trình (§17.F5)
            "requires_files": True,  # frontend chặn files rỗng (thay hardcode theo id)
            "fields": [
                {"key": "side", "label": "Chuyển từ", "type": "select",
                 "options": [["sources", "Nguồn"], ["results", "Kết quả"]],
                 "default": "sources"},
                {"key": "target", "label": "sang", "type": "select",
                 "options": [["txt", "TXT"], ["md", "Markdown"], ["html", "HTML"]],
                 "default": "md"},
                {"key": "delete_source", "label": "Xóa file gốc", "type": "checkbox",
                 "default": False},
            ],
        },
    },
}
