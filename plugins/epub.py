"""Plugin Đóng sách EPUB 2.0 từ results/ (stdlib zipfile, không CLI)."""

import re
import zipfile
from xml.sax.saxutils import escape

from core.convert import md_to_html, txt_to_html
from core.fileops import guard_name, read_text_strict, unique_name

CHAPTER_EXTS = {".txt": txt_to_html, ".md": md_to_html}


def _body_of_html(content: str) -> str:
    m = re.search(r"<body[^>]*>([\s\S]*)</body>", content or "", re.I)
    return (m.group(1) if m else (content or "")).strip()


def _xml_safe_body(html: str) -> str:
    """HTML ngoài vào thường không phải XML hợp lệ → máy đọc sách từ chối cả sách.
    Vá tối thiểu (QA §II.5): cắt <script>, tự đóng thẻ void, escape & tự do."""
    t = re.sub(r"<script[\s\S]*?</script>", "", html or "", flags=re.I)
    t = re.sub(r"<(br|hr|img|meta|link|input)([^>]*?)(?<!/)>", r"<\1\2/>", t, flags=re.I)
    return re.sub(r"&(?!(amp|lt|gt|quot|apos);|#\d+;)", "&amp;", t)


def _natural_key(s: str):
    """chuong_2 đứng trước chuong_10 (QA §II.4: sorted() thô đảo thứ tự chương).
    Token (loại, giá trị) để không TypeError khi so tên khác cấu trúc."""
    return [(0, int(t)) if t.isdigit() else (1, t.lower())
            for t in re.split(r"(\d+)", s or "")]


def _chapter_title(text: str, ext: str, fallback: str) -> str:
    if ext == ".md":
        m = re.search(r"^#\s+(.+)$", text or "", re.M)
        if m:
            return m.group(1).strip()[:120]
    return fallback


class SimpleEpubPacker:
    """EPUB 2.0 tối giản (OPF + NCX) — tương thích Calibre/librera."""

    def __init__(self, title: str, author: str = ""):
        self.title = title or "Sách dịch"
        self.author = author or ""

    def build(self, chapters: list, out_path) -> int:
        """chapters: [(tên_file, ext, nội_dung)]. Trả số chương đã đóng."""
        manifest, spine, nav = [], [], []
        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("mimetype", "application/epub+zip",
                       compress_type=zipfile.ZIP_STORED)  # PHẢI đầu tiên + không nén
            z.writestr("META-INF/container.xml",
                       '<?xml version="1.0"?>\n<container version="1.0" '
                       'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                       "<rootfiles><rootfile full-path=\"OEBPS/content.opf\" "
                       'media-type="application/oebps-package+xml"/></rootfiles></container>')
            for idx, (fname, ext, text) in enumerate(chapters, 1):
                if ext == ".html":
                    body = _xml_safe_body(_body_of_html(text))
                else:
                    body = CHAPTER_EXTS.get(ext, txt_to_html)(text)
                title = escape(_chapter_title(text, ext, fname.rsplit(".", 1)[0]))
                chap = f"chapter_{idx:03d}.xhtml"
                # Body md đã có <h1> từ heading → không chèn thêm (QA §II.3)
                header = "" if re.search(r"^\s*<h1[^>]*>", body, re.I) else f"<h1>{title}</h1>\n"
                z.writestr(f"OEBPS/{chap}",
                           '<?xml version="1.0" encoding="utf-8"?>\n'
                           '<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml">'
                           f"<head><title>{title}</title></head><body>\n"
                           f"{header}{body}\n</body></html>")
                manifest.append(f'<item id="chap_{idx}" href="{chap}" '
                                'media-type="application/xhtml+xml"/>')
                spine.append(f'<itemref idref="chap_{idx}"/>')
                nav.append(f'<navPoint id="nav_{idx}" playOrder="{idx}"><navLabel>'
                           f"<text>{title}</text></navLabel>"
                           f'<content src="{chap}"/></navPoint>')
            z.writestr("OEBPS/content.opf",
                       '<?xml version="1.0" encoding="utf-8"?>\n<package '
                       'xmlns="http://www.idpf.org/2007/opf" unique-identifier="BookID" '
                       'version="2.0"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
                       f"<dc:title>{escape(self.title)}</dc:title>"
                       f"<dc:creator>{escape(self.author)}</dc:creator>"
                       "<dc:language>vi</dc:language></metadata><manifest>"
                       '<item id="ncx" href="toc.ncx" '
                       'media-type="application/x-dtbncx+xml"/>'
                       f"{''.join(manifest)}</manifest>"
                       f'<spine toc="ncx">{"".join(spine)}</spine></package>')
            z.writestr("OEBPS/toc.ncx",
                       '<?xml version="1.0" encoding="UTF-8"?>\n<ncx '
                       'xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">'
                       "<head></head>"
                       f"<docTitle><text>{escape(self.title)}</text></docTitle>"
                       f"<navMap>{''.join(nav)}</navMap></ncx>")
        return len(chapters)


def _build_action(ctx, payload):
    import os
    files = payload.get("files") or []
    res_dir = ctx["results"]
    if not files:
        # Mặc định = cả results/, natural sort (QA §II.4); user chọn tay → giữ đúng
        # thứ tự user gửi, KHÔNG sort lại.
        files = sorted((p.name for p in res_dir.iterdir()
                        if p.is_file() and p.suffix.lower() in (".txt", ".md", ".html")),
                       key=_natural_key)
    chapters = []
    for name in files:
        clean = guard_name(name)
        ext = "." + clean.rsplit(".", 1)[-1].lower() if "." in clean else ""
        if ext not in (".txt", ".md", ".html"):
            continue
        try:
            chapters.append((clean, ext, read_text_strict(res_dir / clean)))
        except (ValueError, FileNotFoundError):
            continue  # binary/file mất giữa chừng → bỏ qua (build không dừng vì 1 file)
    if not chapters:
        raise ValueError("không có file text nào để đóng sách")
    slug = ctx["slug"]
    # title/author: payload (frontend prefill) → meta project từ route (§14.P1) → slug.
    # SafeFileHandler KHÔNG có get_info — không tự mở DB trong plugin.
    title = payload.get("title") or ctx.get("project_title") or slug
    author = payload.get("author") or ctx.get("project_author") or ""
    out_name = unique_name(ctx["assets"], f"{slug}.epub")
    # Atomic: build ra .tmp rồi os.replace — crash không để lại zip nửa vời.
    tmp = ctx["assets"] / (out_name + ".tmp")
    try:
        n = SimpleEpubPacker(title, author).build(chapters, tmp)
        os.replace(tmp, ctx["assets"] / out_name)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return {"path": f"assets/{out_name}", "chapters": n}


PLUGIN = {
    "id": "epub",
    "name": "Đóng sách EPUB",
    "description": "Gom results/ (.txt/.md/.html) thành .epub 2.0 + tải về.",
    "version": "1.0",
    "actions": {
        "build": {
            "label": "Tạo",
            "description": "files[]? + title? + author? → assets/*.epub",
            "handler": _build_action,
            "fields": [
                {"key": "title", "label": "Tiêu đề sách", "type": "text"},
                {"key": "author", "label": "Tác giả", "type": "text"},
            ],
        },
    },
}
