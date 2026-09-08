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
            "fields": [
                {"key": "side", "label": "Chia từ", "type": "select",
                 "options": [["sources", "Nguồn"], ["results", "Kết quả"]],
                 "default": "sources"},
                {"key": "max_chars", "label": "Ký tự/phần", "type": "number"},
            ],
        },
    },
}
