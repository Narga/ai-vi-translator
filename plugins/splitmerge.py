"""Plugin Chia/Ghép file: tách nhỏ theo ký tự và gộp cơ học file text."""

from core.chunker import split_text
from core.fileops import atomic_write_text, guard_name, read_text_strict, unique_name


def _split_action(ctx, payload):
    files = payload.get("files") or []
    side = payload.get("side", "sources")
    if side not in ("sources", "results"):
        raise ValueError("side phải là sources|results")
    try:
        max_chars = int(payload.get("max_chars") or 16000)
    except (TypeError, ValueError):
        raise ValueError("max_chars phải là số nguyên > 0")
    if max_chars <= 0:
        raise ValueError("max_chars phải là số nguyên > 0")
    src_dir = ctx["sources"] if side == "sources" else ctx["results"]
    split, skipped, errors = [], [], {}
    for name in files:
        raw = name if isinstance(name, str) else repr(name)  # fallback khi tên xấu
        clean = None
        try:
            clean = guard_name(name)
            text = read_text_strict(src_dir / clean)  # binary → ValueError → skipped
        except (ValueError, FileNotFoundError) as e:  # file mất giữa chừng → errors, không 500
            if isinstance(e, ValueError) and "UTF-8" in str(e):
                skipped.append(clean if clean is not None else raw)
            else:
                errors[clean if clean is not None else raw] = str(e)
            continue
        # split_text ngắt tự nhiên và LUÔN ≤ max_chars (kiểm chứng 300 trials, §17.Q3)
        parts = split_text(text, max_chars)
        if len(parts) < 2:
            skipped.append(clean)  # đã ngắn hơn max, không có gì để chia
            continue
        if "." in clean:
            stem, suffix = clean.rsplit(".", 1)
            ext = "." + suffix
        else:
            stem, ext = clean, ""
        names = []
        for i, part in enumerate(parts, 1):
            part_name = unique_name(src_dir, f"{stem}_{i:03d}{ext}")  # :03d tự nở qua 999
            atomic_write_text(src_dir / part_name, part)
            names.append(part_name)
        split.append({"old": clean, "new": names})
    return {"split": split, "skipped": skipped, "errors": errors}


def _merge_action(ctx, payload):
    files = payload.get("files") or []
    side = payload.get("side", "sources")
    order = (payload.get("order") or "select").lower()
    if side not in ("sources", "results"):
        raise ValueError("side phải là sources|results")
    if order not in ("select", "name"):
        raise ValueError("order phải là select|name")
    names = [f for f in files if isinstance(f, str) and f.strip()]
    if len(names) < 2:
        raise ValueError("cần ít nhất 2 file để ghép")
    if order == "name":
        names = sorted(names)  # A–Z; mặc định giữ đúng thứ tự đã chọn (§17.Q1)
    src_dir = ctx["sources"] if side == "sources" else ctx["results"]
    wipe = bool(payload.get("delete_source"))  # mặc định TẮT, checkbox explicit mới xóa
    texts, skipped, errors, read_ok = [], [], {}, []
    for name in names:
        try:
            clean = guard_name(name)
        except ValueError as e:
            errors[name] = str(e)
            continue
        try:
            texts.append(read_text_strict(src_dir / clean))
            read_ok.append(clean)  # chỉ file đọc thành công mới được xóa khi wipe
        except (ValueError, FileNotFoundError) as e:  # binary/mất → skip-ghép tiếp
            if isinstance(e, ValueError) and "UTF-8" in str(e):
                skipped.append(clean)
            else:
                errors[clean] = str(e)
    if not texts:
        raise ValueError("không có file text nào để ghép")
    want = (payload.get("name") or "").strip()
    if not want:  # mặc định {stem_file_đầu}_gop{ext_file_đầu}, nối cơ học giữ nguyên ext
        f0 = names[0]
        dot = f0.rfind(".")
        stem, ext = (f0[:dot], f0[dot:]) if dot > 0 else (f0, ".txt")
        want = f"{stem}_gop{ext}"
    out_name = unique_name(src_dir, guard_name(want))  # tên xấu → 400
    atomic_write_text(src_dir / out_name, "\n\n".join(texts))  # dải phân cách Q2
    deleted = []
    if wipe:  # chỉ xóa sau khi ghi xong; lỗi xóa → giữ file mới, ghi errors
        for clean in read_ok:
            try:
                (src_dir / clean).unlink()
            except OSError as e:
                errors[clean] = f"Không xóa được file gốc: {e}"
            else:
                deleted.append(clean)
    return {"merged": out_name, "parts": len(texts),
            "skipped": skipped, "errors": errors, "deleted": deleted}


PLUGIN = {
    "id": "splitmerge",
    "name": "Chia/Ghép file",
    "description": "Chia nhỏ file theo ký tự, ghép nhiều file thành một.",
    "version": "1.0",
    "actions": {
        "split": {
            "label": "Chia nhỏ",
            "description": "files[] + side + max_chars → file mới {stem}_001{ext}",
            "handler": _split_action,
            "per_file": True,  # frontend gọi 1 POST/file để log tiến trình (§17.F5)
            "requires_files": True,  # frontend chặn files rỗng (thay hardcode theo id)
            "fields": [
                {"key": "side", "label": "Chia từ", "type": "select",
                 "options": [["sources", "Nguồn"], ["results", "Kết quả"]],
                 "default": "sources"},
                {"key": "max_chars", "label": "Ký tự/phần", "type": "number"},
            ],
        },
        "merge": {
            "label": "Ghép file",
            "description": "files[] + order + name → 1 file nối cơ học",
            "handler": _merge_action,
            "requires_files": True,  # frontend chặn files rỗng (backend vẫn 400 khi <2 file)
            "fields": [
                {"key": "side", "label": "Ghép từ", "type": "select",
                 "options": [["sources", "Nguồn"], ["results", "Kết quả"]],
                 "default": "sources"},
                {"key": "order", "label": "Thứ tự", "type": "select",
                 "options": [["select", "Thứ tự đã chọn"], ["name", "Tên A–Z"]],
                 "default": "select"},
                {"key": "name", "label": "Tên file ghép", "type": "text"},
                {"key": "delete_source", "label": "Xóa file gốc", "type": "checkbox",
                 "default": False},
            ],
        },
    },
}
