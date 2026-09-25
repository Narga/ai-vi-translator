# 20. PHASE 5 — CƠ CHẾ PLUGIN + 3 PLUGIN SHIP KÈM (CONVERT, EPUB, SPLITMERGE)

> **Quyết định user (thay toàn bộ bản docs/20 cũ):**
> 1. Đây là **plugin thật** — hệ thống có **cơ chế plugin tối giản**: bật/tắt,
>    gắn tính năng vào dự án như built-in. Không quá phức tạp (không marketplace,
>    không sandbox, không hot-reload code plugin; chỉ cấu hình bật/tắt được đọc
>    lại theo request — hot-toggle, không restart).
> 2. **Không CLI độc lập** — CLI `tools/epub_tool.py` là di sản thừa của dự án cũ, bỏ hẳn.
> 3. Mọi tương tác qua WebUI + API, đúng tôn chỉ single-user local.
>
> Spec gốc: `docs/05_*` §1 (logic convert + EPUB). Quy ước plugin cũ "thêm file là
> chạy" (`docs/05_*` §5) được nâng thành cơ chế có registry + bật/tắt dưới đây.
>
> **Quyết định user (review 06/09/2026):**
> - KHÔNG làm xuất ZIP `results/` (đề xuất `docs/19` §2.1-giữ lại backlog).
> - Bật/tắt plugin ở **trang Cài đặt**, mức **global** (`config/plugins.json`).
>
> **Bước 0 — BẮT BUỘC trước Commit A (manifesto §0 READ-FIRST):**
> đồng bộ `docs/00` §6 + `docs/05` §5 + `docs/16` Phase 5 sang mô hình plugin
> thật (registry + bật/tắt, không CLI `tools/epub_tool.py`). Chưa xong Bước 0
> thì chưa chạm code.

---

## 1. THIẾT KẾ CƠ CHẾ (tổng quan 30 giây)

```
plugins/
  __init__.py    loader + registry + bật/tắt  (~60 dòng)
  convert.py     plugin Chuyển đổi định dạng   (~150 dòng, dùng core/convert.py)
  epub.py        plugin Đóng sách EPUB         (~150 dòng, dùng core/convert.py)
  splitmerge.py  plugin Chia/Ghép file         (đợt 2, §17)
core/convert.py  6 hàm thuần txt/md/html       (~90 dòng, có unit test)
config/plugins.json  {"convert": true, "epub": true, "splitmerge": true} (thiếu key = bật)
```

- Mỗi plugin = **1 module**, khai báo dict `PLUGIN` (id, tên, mô tả, version, actions).
- Backend chỉ thêm **3 route generic** — plugin thứ 3, 4… về sau **không đụng `main.py`**:
  `GET /api/plugins` (danh sách) · `PUT /api/plugins/{id}` (bật/tắt) ·
  `POST /api/plugins/{id}/{action}` (chạy action trong scope 1 project) ·
  `GET /api/plugins/{id}/download` (tải file plugin sinh ra).
- Action nhận `ctx` = đường dẫn project (`sources/ results/ assets/`) + `payload` JSON,
  trả dict → JSON. `raise ValueError` → 400 `{"error"}`; exception khác → 500
  `{"error"}` (route generic catch-all, không để lọt — §12.12).
- Bật/tắt **hot-toggle**: `load_plugins()` đọc `config/plugins.json` mỗi lần gọi,
  hiệu lực ngay theo request, không restart. (Không hot-reload code plugin mới —
  chỉ toggle bật/tắt.)
- UI: trang Công cụ riêng ở sidebar (§18, thay dialog cũ) render **động** từ
  `/api/plugins` (chỉ plugin bật — form theo `fields` khai báo trong action meta);
  khối bật/tắt trong trang Cài đặt (tái dùng pattern `savePrefs`).

## 2. MÃ NGUỒN — `core/convert.py` (mới)

```python
"""Chuyển đổi txt/md/html 2 chiều. Thuần string in/out, không chạm đĩa hay API."""
import re
from html.parser import HTMLParser
from xml.sax.saxutils import escape


class _Stripper(HTMLParser):
    """Bóc thẻ giữ text (đúng hơn regex với thẻ lồng nhau).
    Giữ xuống dòng ở thẻ block (§12.5): <br> → \\n, p/h1-h6/li → \\n\\n."""

    def __init__(self):
        super().__init__()
        self.out = []

    def handle_data(self, d):
        self.out.append(d)

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t == "br":
            self.out.append("\n")
        elif t in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr"):
            self.out.append("\n\n")


def _inline_md_to_html(text: str) -> str:
    """Inline bold/italic/code sau khi escape (QA Phase 5 §II.1: không được nuốt `**`)."""
    t = escape(text)
    t = re.sub(r"(\*\*|__)(.+?)\1", r"<strong>\2</strong>", t)
    t = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    return t


def html_to_text(content: str) -> str:
    s = _Stripper()
    s.feed(content or "")
    return "".join(s.out)


def md_to_txt(content: str) -> str:
    t = content or ""
    t = re.sub(r"^#{1,6}\s*", "", t, flags=re.M)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)  # link → giữ text (§12.6)
    t = re.sub(r"\*\*(.*?)\*\*", r"\1", t)
    t = re.sub(r"(?<!\*)\*(?!\*)(.*?)(?<!\*)\*(?!\*)", r"\1", t)
    t = re.sub(r"`{1,3}(.*?)`{1,3}", r"\1", t)
    t = re.sub(r"^\s*[-*+]\s+", "", t, flags=re.M)
    t = re.sub(r"^\s*\d+\.\s+", "", t, flags=re.M)
    return t


def txt_to_md(content: str) -> str:
    lines = (content or "").splitlines()
    # Dòng đầu có thể trống (copy từ web) → tìm dòng có chữ đầu tiên (QA §II.2)
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped:
            if len(stripped) < 60 and not stripped.startswith("#"):
                lines[i] = f"# {stripped}"
            break
    return "\n".join(lines)


def html_to_md(content: str) -> str:
    t = content or ""
    t = re.sub(r"<h1[^>]*>(.*?)</h1>", r"# \1\n", t, flags=re.I | re.S)
    t = re.sub(r"<h2[^>]*>(.*?)</h2>", r"## \1\n", t, flags=re.I | re.S)
    t = re.sub(r"<(strong|b)[^>]*>(.*?)</\1>", r"**\2**", t, flags=re.I | re.S)
    t = re.sub(r"<(em|i)[^>]*>(.*?)</\1>", r"*\2*", t, flags=re.I | re.S)
    t = re.sub(r"<p[^>]*>(.*?)</p>", r"\1\n\n", t, flags=re.I | re.S)
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)
    return html_to_text(t).strip()  # link <a> chỉ giữ text (tiểu thuyết hiếm link)


def _paras_to_html(content: str) -> str:
    out = []
    for p in (content or "").split("\n\n"):
        p = escape(p.strip())
        if p:
            out.append(f"<p>{p.replace(chr(10), '<br/>')}</p>")
    return "\n".join(out)


def md_to_html(content: str) -> str:
    out = []
    for p in (content or "").split("\n\n"):
        p = p.strip()
        if not p:
            continue
        m1 = re.match(r"^#\s+(.*)$", p, re.S)
        m2 = re.match(r"^##\s+(.*)$", p, re.S)
        m3 = re.match(r"^###\s+(.*)$", p, re.S)
        if m1:
            out.append(f"<h1>{escape(m1.group(1).strip())}</h1>")
        elif m2:
            out.append(f"<h2>{escape(m2.group(1).strip())}</h2>")
        elif m3:
            out.append(f"<h3>{escape(m3.group(1).strip())}</h3>")
        else:
            # Parse inline bold/italic/code từng dòng, giữ <br/> (QA §II.1)
            out.append("<p>" + "<br/>".join(
                _inline_md_to_html(ln) for ln in p.splitlines()) + "</p>")
    return "\n".join(out)


def txt_to_html(content: str) -> str:
    return _paras_to_html(content)


CONVERTERS = {
    ("md", "txt"): md_to_txt,
    ("txt", "md"): txt_to_md,
    ("html", "md"): html_to_md,
    ("md", "html"): md_to_html,
    ("html", "txt"): html_to_text,
    ("txt", "html"): txt_to_html,
}
```

## 3. MÃ NGUỒN — `plugins/__init__.py` (mới, cơ chế)

```python
"""Cơ chế plugin tối giản.
Quy ước: 1 plugin = 1 module trong gói này, khai báo PLUGIN:
  {"id","name","description","version",
   "actions": {action: {"label","description","handler"}}}
handler(ctx, payload) -> dict; raise ValueError -> 400 {"error"}.
Bật/tắt: config/plugins.json {"<id>": bool} (thiếu key = bật với built-in).
Hot-toggle: load_plugins() đọc config mỗi lần gọi → hiệu lực NGAY, không restart.
(QA §III.1 phát hiện bản cũ ghi restart là rào cản thừa — đã bỏ.)
Registry tĩnh (§12.2–3): chỉ module trong _REGISTRY mới được load, check
enabled TRƯỚC khi import → plugin tắt không chạy code cấp module.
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
            # Validate tường minh (KHÔNG dùng assert — bị loại khi chạy python -O, §19.2).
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
                            "description": v.get("description", "")}
                        for a, v in meta["actions"].items()
                    },
                },
                "actions": {a: v["handler"] for a, v in meta["actions"].items()},
            }
        except Exception:
            # Lỗi cấp module bất kỳ (kể cả RuntimeError) → bỏ qua plugin này,
            # không giết cả dàn, không crash GET /api/plugins (§15.2).
            logger.warning("bỏ qua plugin lỗi: plugins.%s", mod_name, exc_info=True)
            continue
    return out


def list_status():
    """Contract cho GET /api/plugins:
    {"plugins": [...bật...], "disabled": [{id, name}], "broken": [{id, name}]}.
    Tên plugin tắt/hỏng lấy từ registry tĩnh — không import module đã tắt.
    Phân biệt tắt-chủ-đích (disabled) với bật-nhưng-import-hỏng (broken, §16.3)."""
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
        raise ValueError(f"Plugin không tồn tại: {pid!r}")  # id lạ → 400, không ghi rác (§15.1)
    try:
        d = json.loads(_CONFIG.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            d = {}
    except (OSError, ValueError):
        d = {}
    d[pid] = bool(on)
    _CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = _CONFIG.with_name(_CONFIG.name + ".tmp")  # atomic: crash không hỏng config (§15.6)
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, _CONFIG)
    return {"id": pid, "enabled": bool(on)}
```

## 4. MÃ NGUỒN — `plugins/convert.py` (mới)

```python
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
        raw = name if isinstance(name, str) else repr(name)  # fallback khi tên xấu (§12.10)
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
        except (ValueError, FileNotFoundError) as e:  # file mất giữa chừng → errors, không 500 (§15.3)
            if isinstance(e, ValueError) and "UTF-8" in str(e):
                skipped.append(clean if clean is not None else raw)
            else:
                errors[clean if clean is not None else raw] = str(e)
            continue
        new_name = unique_name(src_dir, clean.rsplit(".", 1)[0] + "." + target)
        atomic_write_text(src_dir / new_name, fn(text))
        converted.append({"old": clean, "new": new_name})
        if wipe:  # chỉ xóa sau khi ghi xong; lỗi xóa → giữ file mới, ghi errors (§14.P3)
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
        },
    },
}
```

> Đã chốt (§12.10): nhánh `if/else` tường minh, `clean = None` + fallback `raw`
> để `guard_name()` lỗi không gây `UnboundLocalError`.

## 5. MÃ NGUỒN — `plugins/epub.py` (mới)

```python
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
    Token (loại, giá trị) để không TypeError khi so tên khác cấu trúc (§12.7)."""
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
            continue  # binary/file mất giữa chừng → bỏ qua (build không dừng vì 1 file, §15.3)
    if not chapters:
        raise ValueError("không có file text nào để đóng sách")
    slug = ctx["slug"]
    # title/author: payload (frontend prefill) → meta project từ route (§14.P1) → slug.
    # SafeFileHandler KHÔNG có get_info — không tự mở DB trong plugin.
    title = payload.get("title") or ctx.get("project_title") or slug
    author = payload.get("author") or ctx.get("project_author") or ""
    out_name = unique_name(ctx["assets"], f"{slug}.epub")
    # Atomic (§12.11): build ra .tmp rồi os.replace — crash không để lại zip nửa vời.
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
            "label": "Đóng sách",
            "description": "files[]? + title? + author? → assets/*.epub",
            "handler": _build_action,
        },
    },
}
```

> Đã chốt (§12.9/12.11): KHÔNG dùng `SafeFileHandler.get_info` (không tồn tại);
> title/author từ payload (frontend prefill), fallback slug; build qua `.tmp`
> + `os.replace` để giữ tính atomic.
>
> **EPUB ở Phase 5 là bản đóng gói trung gian, ưu tiên mở được và giữ đúng nội
> dung/chương. Không nhằm tái tạo đầy đủ HTML/CSS hoặc tạo ebook phát hành hoàn
> chỉnh; người dùng sẽ biên tập tiếp bằng Sigil hoặc công cụ EPUB chuyên dụng.**
> `_xml_safe_body()` giữ ở mức thực dụng tối thiểu (cắt script, vá `&`, tự đóng
> thẻ void) để file không hỏng hoàn toàn — HTML méo nặng còn sót sẽ sửa tiếp
> trong Sigil, không phải lỗi phải giải quyết trong plugin (§16.2).

## 6. MÃ NGUỒN — ROUTE GENERIC TRONG `main.py` (+~50 dòng, plugin sau khỏi đụng)

`do_GET`, đặt cạnh `/api/history`:

```python
if u.path == "/api/plugins":
    from plugins import list_status
    return self._json(list_status())  # {plugins, disabled, broken} (§12.4 + §16.3)

if u.path.startswith("/api/plugins/") and u.path.endswith("/download"):
    pid = urllib.parse.unquote(u.path[len("/api/plugins/"):-len("/download")].strip("/"))
    q = urllib.parse.parse_qs(u.query)
    slug, fname = q.get("project", [""])[0], q.get("file", [""])[0]
    from core.fileops import guard_name
    from plugins import load_plugins
    try:
        if pid not in load_plugins():
            return self._err("Plugin không tồn tại hoặc đang tắt", 404)
        fh = SafeFileHandler()
        pdir = fh.get_project_dir(slug)  # ValueError slug xấu → 400
        clean = guard_name(fname)
        if "." not in clean or clean.rsplit(".", 1)[-1].lower() not in ("epub", "zip"):
            return self._err("Chỉ tải file .epub/.zip do plugin sinh ra")
        target = (pdir / "assets" / clean).resolve()
        target.relative_to((pdir / "assets").resolve())  # ValueError → 400
        if not target.is_file():
            return self._err("File không tồn tại", 404)
        return self._send_file(target, clean)
    except ValueError as e:
        return self._err(str(e))
```

`PUT` (bật/tắt), cạnh `/api/settings` (do_PUT đã tồn tại):

```python
m = re.match(r"^/api/plugins/([^/]+)$", u.path)
if m:
    from plugins import set_enabled
    data = self._body_json()
    if not isinstance(data, dict):  # cùng contract POST: JSON phải là object (§16.1)
        return self._err("JSON phải là object")
    try:
        return self._json(set_enabled(urllib.parse.unquote(m.group(1)),
                                      bool(data.get("enabled"))))
    except ValueError as e:
        return self._err(str(e))
```

`do_POST`, đặt đầu block `/api/projects/`:

```python
m = re.match(r"^/api/plugins/([^/]+)/([^/]+)$", u.path)
if m:
    from plugins import load_plugins
    data = self._body_json()
    if not isinstance(data, dict):  # JSON array/string hợp lệ nhưng không phải object (§15.4)
        return self._err("JSON phải là object")
    plug = load_plugins().get(urllib.parse.unquote(m.group(1)))
    fn = (plug or {}).get("actions", {}).get(urllib.parse.unquote(m.group(2)))
    if fn is None:
        return self._err("Plugin/action không tồn tại hoặc đang tắt", 404)
    try:
        fh = SafeFileHandler()
        slug = (data.get("project") or "").strip()
        pdir = fh.get_project_dir(slug)
        con = get_db()  # enrich meta cho plugin (§14.P1); thiếu row → ""
        row = con.execute("SELECT title, author FROM projects WHERE slug=?",
                          (slug,)).fetchone()
        con.close()
        ctx = {"slug": slug, "project_dir": pdir,
               "sources": pdir / "sources", "results": pdir / "results",
               "assets": pdir / "assets",
               "project_title": (row[0] or "") if row else "",
               "project_author": (row[1] or "") if row else ""}
        return self._json(fn(ctx, data))
    except ValueError as e:
        return self._err(str(e))
    except Exception as e:  # lỗi lạ (OSError/disk…) → 500, không để treo (§12.12)
        logger.exception("plugin action lỗi")
        return self._err(f"Plugin lỗi nội bộ: {e}", 500)
```

`_send_file` (mới, tái dùng pattern `_serve_static` `main.py:273-296`):

```python
def _send_file(self, path: Path, filename: str):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    ctype = "application/epub+zip" if ext == "epub" else "application/zip"  # §12.13
    # guard_name cho phép " và control chars → loại trước khi vào header (§15.5)
    safe = "".join(c for c in filename if ord(c) >= 0x20 and c != "\x7f")
    safe = safe.replace('"', "%22")
    raw = Path(path).read_bytes()
    self.send_response(200)
    self.send_header("Content-Type", ctype)
    self.send_header("Content-Length", str(len(raw)))
    self.send_header("Content-Disposition", f'attachment; filename="{safe}"')
    self.end_headers()
    self.wfile.write(raw)
```

## 7. MÃ NGUỒN — UI `web/js/tools.js` (mới, render động theo plugin bật)

> **LỊCH SỬ — dialog đã gỡ.** Snippet dưới là bản dialog thời Commit E (giữ để trace).
> Hiện hành: **trang Công cụ riêng** `#v-tools` (§18) — form render theo `fields`,
> file list + selection độc lập, `toolLog`, không còn `toolDlg`/đóng/Esc.

```javascript
// --- Dialog Công cụ: render động từ /api/plugins (chỉ plugin đang bật) ---
let _toolPlugins = [];
async function openToolDlg() {
    _toolPlugins = (await fetch('/api/plugins').then(J)).plugins || [];
    const box = $('toolBody');
    box.innerHTML = '';
    if (!_toolPlugins.length) {
        const p = document.createElement('p');
        p.textContent = 'Chưa có plugin nào đang bật (xem Cài đặt → Plugin).';
        box.appendChild(p);
    }
    _toolPlugins.forEach(p => {
        const h = document.createElement('h4');
        h.textContent = p.name;
        box.appendChild(h);
        Object.entries(p.actions || {}).forEach(([act, a]) => {
            const b = document.createElement('button');
            b.className = 'btn';
            b.textContent = a.label || act;
            b.title = a.description || '';
            b.onclick = () => runToolAction(p.id, act);
            box.appendChild(b);
        });
    });
    // Prefill EPUB từ info project (endpoint .../info đã có)
    try {
        const info = await fetch('/api/projects/' + encodeURIComponent($('wProj').value) + '/info').then(J);
        if ($('toolTitle')) $('toolTitle').value = info.title || '';
        if ($('toolAuthor')) $('toolAuthor').value = info.author || '';
    } catch (e) {}
    const n = _sel ? _sel.size : 0;
    if ($('toolScope')) $('toolScope').textContent = n ? `Đã chọn ${n} file` : 'Chưa chọn file nào';
    if ($('toolFiles')) { // dòng scope riêng: tên file (tối đa 5) hoặc cảnh báo (§14.P2)
        const sel = _sel ? [..._sel] : [];
        $('toolFiles').textContent = sel.length
            ? sel.slice(0, 5).join(', ') + (sel.length > 5 ? `… (+${sel.length - 5} nữa)` : '')
            : 'EPUB build toàn bộ results/; convert cần chọn file trước.';
    }
    toolDlg.showModal();
}
async function runToolAction(pid, act) {
    const body = { project: $('wProj').value, files: _sel ? [..._sel] : [],
        side: $('toolSide') ? $('toolSide').value : 'sources',
        target: $('toolTarget') ? $('toolTarget').value : 'md',
        title: $('toolTitle') ? $('toolTitle').value : '',
        author: $('toolAuthor') ? $('toolAuthor').value : '',
        delete_source: $('toolDelete') ? $('toolDelete').checked : false }; // §14.P3, mặc định tắt
    if (pid === 'convert' && !body.files.length) {
        toast('Chọn file trước khi chuyển đổi.', true);
        return; // không bắn request vô nghĩa (§14.P2)
    }
    try {
        const r = await fetch(`/api/plugins/${encodeURIComponent(pid)}/${encodeURIComponent(act)}`,
            { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(J);
        if (r.path) { // plugin sinh file → link tải
            const a = document.createElement('a');
            a.href = `/api/plugins/${encodeURIComponent(pid)}/download?project=${encodeURIComponent(body.project)}&file=${encodeURIComponent(r.path.split('/').pop())}`;
            a.textContent = 'Tải ' + r.path.split('/').pop() + (r.chapters ? ` (${r.chapters} chương)` : '');
            a.className = 'btn pri';
            $('toolResult').innerHTML = '';
            $('toolResult').appendChild(a);
        } else { // convert: render chi tiết từng file (§14.A) thay vì chỉ toast count
            const lines = (r.converted || []).map(c => `${c.old} → ${c.new}`)
                .concat((r.deleted || []).map(d => `đã xóa ${d}`))
                .concat(Object.entries(r.errors || {}).map(([f, e]) => `${f}: LỖI — ${e}`))
                .concat((r.skipped || []).map(f => `${f}: bỏ qua (không phải text)`));
            const box = $('toolResult');
            box.innerHTML = '';
            const ul = document.createElement('ul');
            (lines.length ? lines : ['Không có gì để chuyển.']).forEach(t => {
                const li = document.createElement('li');
                li.textContent = t;
                ul.appendChild(li);
            });
            box.appendChild(ul);
            toast(`Xong: ${r.converted ? r.converted.length : 0} chuyển.`);
        }
        listFiles();
    } catch (e) { toast(e.message, true); }
}
```

Khối bật/tắt ở Cài đặt (tái dùng pattern `savePrefs`, ~25 dòng JS + fieldset HTML):

```javascript
async function loadPluginToggles() {
    const box = $('plugList');
    if (!box) return;
    const d = await fetch('/api/plugins').then(J);
    box.innerHTML = '';
    // Contract §12.4 + §16.3: {plugins: [...bật...], disabled: [{id, name}], broken: [...]} — render cả 3 nhóm
    const rows = [...(d.plugins || []).map(p => ({ ...p, on: true })),
                  ...(d.disabled || []).map(p => ({ ...p, on: false })),
                  ...(d.broken || []).map(p => ({ ...p, on: false, broken: true }))];
    rows.forEach(p => {
        const lab = document.createElement('label');
        const cb = document.createElement('input');
        cb.type = 'checkbox'; cb.checked = p.on;
        if (p.broken) cb.disabled = true; // import hỏng: không bật được, xem log server
        cb.onchange = async () => {
            await fetch('/api/plugins/' + encodeURIComponent(p.id),
                { method: 'PUT', headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({ enabled: cb.checked }) }).then(J);
            toast(p.name + (cb.checked ? ' đã bật.' : ' đã tắt.')); // hot-toggle, không restart
        };
        lab.appendChild(cb);
        lab.appendChild(document.createTextNode(' ' + p.name + (p.broken ? ' (lỗi import — xem log server)' : '') + (p.description ? ' — ' + p.description : '')));
        box.appendChild(lab);
    });
}
```

> Đã chốt (§12.4 + §16.3): `GET /api/plugins` trả `{plugins, disabled, broken}`,
> Settings render cả 3 nhóm (broken khóa checkbox + nhãn lỗi import) nên plugin tắt
> bật lại được (test tay T13), plugin hỏng không đội lốt "đang tắt".

## 8. TEST (mock/fake, không API thật)

- `tests/test_convert.py`: 6 chiều đúng (md strip `# ** * \` - 1.`; html lồng nhau;
  txt dòng đầu ngắn → heading); round-trip `txt→md→txt` giữ nội dung
  (normalize whitespace); rỗng/Unicode (tiếng Việt) không crash.
  **Bổ sung QA**: `**đậm**/*nghiêng*/\`code\`` md→html giữ `<strong>/<em>/<code>`;
  `html_to_md` giữ `**/**` từ `<strong>/<em>`; `txt_to_md` dòng đầu trống không sinh
  `# ` rỗng; natural sort `chuong_2 < chuong_10`; epub không trùng `<h1>`;
  `<br>`/`<img>` không đóng và `&` tự do được vá XML-safe.
- `tests/test_plugins.py`: registry chỉ load plugin bật (ghi `config/plugins.json`
  tạm trong tmp — KHÔNG chạm config thật, AGENTS.md); plugin import lỗi bị bỏ qua;
  action convert qua route generic: đổi ext + va chạm `_conflict` + binary skip +
  400 cùng-định-dạng; epub build: mimetype đầu tiên + STORED, OPF parse XML được,
  spine = số file; download traversal (`../`) → 400; plugin tắt → 404.
- `tests/test_frontend_hygiene.py`: `tools.js` không `innerHTML` chuỗi động
  (render DOM + textContent), trang `v-tools` đủ ID, không tab mới, không sót `toolDlg`.
- `docs/04_*` bảng endpoint +41–44, CHANGELOG `[Unreleased]`, `docs/16_*` tick,
  `docs/05_*` §5 cập nhật (cơ chế plugin đã tồn tại — thay dòng "chưa làm").

## 9. CHECKLIST TRIỂN KHAI (làm khi bạn duyệt)

1. [x] Nhánh `if/else` tường minh ở `plugins/convert.py` — **snippet §4 đã sửa**,
      thợ code copy nguyên (kèm `clean = None` + fallback `raw`).
2. [x] `GET /api/plugins` trả `{plugins, disabled, broken}` — **snippet §3
      (`list_status`) + §6 + §7 đã đồng bộ** (disabled = tắt chủ đích,
      broken = bật nhưng import hỏng, §12.4 + §16.3).
3. [x] `SafeFileHandler.get_info` **đã xác minh: KHÔNG tồn tại** — **snippet §5 đã xóa**,
      frontend prefill + backend fallback `slug`.
4. [x] `import re` đã có trong `main.py:14`; còn xác minh `do_PUT` + `self._body_json`
      khi triển khai.
5. [x] `_send_file` đối chiếu `_serve_static` (`main.py`) — đã triển khai:
      map ctype theo ext + quote filename + loại control chars (§12.13, §15.5).
6. [x] `config/plugins.json` đã thêm vào `.gitignore` (Commit D);
      runtime tự tạo default khi thiếu (thiếu file/key = bật built-in).
7. [x] Commit nguyên tử đã thực hiện: Bước 0 (`149de37`) → A (`76d7891`) →
      B (`7c7a094`) → C (`cac3387`) → D (`a6631dd`) → E (`b43fb6d`) →
      F (`2fb832b`) → fix vòng 3 (`55a029c`) → fix vòng 4 (`ee78c4b`) →
      §14 P1 (`cafbed3`) → P2+A (`88127b5`) → P3 (`5dc22cc`) →
      §17 G1 (`41bd9a7`) → G2 (`6037d55`) → G3 (`cd823b8`) → G4 (`eeaef76`) →
      trang Công cụ (`fe8c830`) + docs đi kèm từng chặng.
8. [x] (§12.2–3) Registry tĩnh + check enabled trước import; allowlist
      built-in, plugin mới mặc định tắt — **snippet §3 đã sửa**, không dùng
      `pkgutil.iter_modules` nữa.
9. [x] (§12.5–7) `_Stripper` giữ xuống dòng `br/p/h/li`; `md_to_txt` strip link;
      `_natural_key` token `(loại, giá trị)` — **snippet §2/§5 đã sửa**.
10. [x] (§12.10–13) `convert.py` except không dùng biến chưa gán; EPUB build qua
      `.tmp` + `os.replace`; route catch-all → 500; `_send_file` map ctype + quote
      filename — **snippet §4/§5/§6 đã sửa**.
11. [x] (§12.1) Đồng bộ `docs/00` §6 + `docs/05` §5 + `docs/16` Phase 5 — xong ở
      Bước 0 (`149de37`); `docs/05` §1 gắn banner LEGACY (§15.7).

## 10. DoD

Convert 6 chiều đúng trên file thật (html↔md giữ in đậm/nghiêng/code;
md→txt strip markup theo thiết kế, không hứa giữ bold trong .txt);
`.epub` trung gian mở được Calibre/librera/Sigil
(thứ tự chương đúng, không trùng H1, không XML parse error — HTML méo còn sót
sửa tiếp trong Sigil, không phải lỗi plugin);
plugin tắt → biến mất khỏi trang Công cụ + action 404 (hot-toggle, không restart);
`pytest` xanh (bắt buộc) + `node --check` xanh nếu có Node (tùy môi trường,
bắt buộc vẫn là pytest + frontend hygiene test); va chạm `_conflict` không đè;
binary không lọt convert; traversal download 400.

## 11. PHẢN BIỆN QA NGOÀI (đối chiếu trước khi cập nhật, 06/09/2026)

| # | Cáo buộc | Kết luận | Xử lý trong plan |
|---|---|---|---|
| II.1 | `md_to_html` nuốt `**`/`*`; `html_to_md` xóa `<strong>/<em>` | **ĐÚNG** (cả 2 chiều) | Thêm `_inline_md_to_html` (escape trước, parse sau) + `###`; `html_to_md` giữ `**`/`*` từ strong/em; link `<a>` giữ text (tiểu thuyết hiếm link — YAGNI) |
| II.2 | `txt_to_md` sinh `# ` rỗng khi dòng đầu trống | **ĐÚNG** | Tìm dòng có chữ đầu tiên; giữ ngưỡng `<60` cũ (bản QA đề xuất 80 — không lý do, giữ 60) |
| II.3 | EPUB trùng `<h1>` chương | **ĐÚNG** | Chỉ chèn `<h1>{title}</h1>` khi body chưa mở đầu bằng `<h1>` |
| II.4 | `sorted()` thô đảo thứ tự chương | **ĐÚNG** | `_natural_key`; chỉ sort khi build cả thư mục — `files[]` user chọn giữ nguyên thứ tự gửi |
| II.5 | HTML ngoài vào gây XML parse error | **ĐÚNG** | `_xml_safe_body` (cắt script, tự đóng void, escape `&` tự do). Rủi ro dư: HTML méo nặng (thẻ không đóng) vẫn có thể lọt — chấp nhận ở mức cơ bản, checklist tay Calibre trong DoD bắt lại |
| III.1 | Restart để toggle là thừa | **ĐÚNG** | Hot-toggle (load config mỗi lần gọi); bỏ mọi chữ "restart" khỏi toast/docstring |
| III.2 | EPUB thiếu CSS | **BỎ QUA theo user** | Sách để đem đi biên tập lại → không nhúng stylesheet (bản QA có code CSS mẫu — không lấy) |
| III.3 | Cần split/merge như dự án cũ | **SAI** | Core đã tự chunk (`split_text`, `main.py:455/1010/1098`, `run.py:116`) + tự nối (`"\n\n".join(outs)`, `main.py:182/1043`); user không bao giờ cần chia tay — thêm action split/merge là di sản thừa như CLI |

## 12. PHẢN BIỆN VÒNG 2 (tiếp nối review ngoài, chốt trước Commit A)

> Quy tắc: manifesto là contract — mọi mục "sửa docs trước" phải xong trước
> khi chạm code (manifesto §0 READ-FIRST). Mục nào ghi "sửa khi triển khai"
> thì thợ code sửa đúng chỗ đó, không mở rộng.

| # | Vấn đề | Kết luận | Xử lý |
|---|---|---|---|
| 1 | Contract mâu thuẫn: `docs/20` nói "plugin thật" nhưng manifesto §6 ("không framework plugin"), `docs/05` §5 ("thêm file là chạy"), `docs/16` Phase 5 (CLI `tools/epub_tool.py` + route riêng) vẫn mô tả cũ | **ĐÚNG — chặn Commit A** | Sửa docs trước code: manifesto §6 ghi plugin tối giản (registry + bật/tắt, không marketplace/sandbox/hot-reload); `docs/05` §5 + `docs/16` Phase 5 trỏ sang `docs/20` là spec chuẩn duy nhất |
| 2 | `load_plugins()` import module **trước** khi check enabled → plugin tắt vẫn chạy code cấp module | **ĐÚNG (semantics sai)** | Sửa khi triển khai: registry tĩnh `{(module, id)}` + check enabled **trước** `import_module`; import lỗi → bỏ qua lặng lẽ (giữ) |
| 3 | "Thiếu key = bật" khiến file lạ rơi vào `plugins/` tự chạy | **ĐÚNG — thu hẹp** | Chốt: chỉ load module trong allowlist built-in (`convert`, `epub`); plugin mới mặc định **tắt**; `config/plugins.json` thiếu file = bật hết built-in (đỡ gãy cài đặt cũ) |
| 4 | `GET /api/plugins` chỉ trả plugin bật → Settings không bật lại được cái đã tắt | **ĐÚNG (plan đã tự nhận)** | Sửa khi triển khai: trả `{plugins: [...bật...], disabled: [{id, name}]}`; Settings render cả 2 nhóm (§9.2) |
| 5 | `html_to_text` mất xuống dòng: `A<br>B` → `AB` (HTMLParser chỉ lấy `handle_data`) | **ĐÚNG — bổ sung** | Sửa khi triển khai: `_Stripper.handle_starttag` chèn `\n` với `br`, `\n\n` với `p/h1-h6/li`; test `A<br>B` → 2 dòng |
| 6 | `md_to_txt` bỏ sót link `[text](url)`; `html_to_md` bỏ sót `<a>` (giữ text là đủ) | **ĐÚNG 1 nửa** | `md_to_txt`: `re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)`; `html_to_md`: giữ text trong `<a>` (đã đúng — tiểu thuyết hiếm link, YAGNI, không giữ href) |
| 7 | `_natural_key` trả list trộn `str/int` → `TypeError` khi so tên khác cấu trúc (`a1` vs `aa`) | **ĐÚNG** | Sửa khi triển khai: token `(loại, giá trị)` — `[(0, n) if số else (1, s.lower())]`; thêm test `["a1", "aa", "1a", "chuong_10", "chuong_2"]` |
| 8 | Convert là "best effort", không round-trip lossless (list lồng, code fence, entities, nested tags) | **ĐÚNG — sửa DoD** | DoD (§10 đã sửa): chỉ hứa "giữ cấu trúc cơ bản"; test round-trip dùng normalize whitespace, không assert byte-identical |
| 9 | `get_info()` không tồn tại; plugin tự `SafeFileHandler()` mặc định gây side-effect tạo thư mục trong test | **ĐÚNG (đã xác minh)** | Xóa nhánh `get_info`; backend fallback `slug`; title/author lấy từ payload do frontend prefill (§9.3) |
| 10 | `plugins/convert.py` except dùng `clean` chưa chắc đã gán (guard_name lỗi → `UnboundLocalError`); trick `setdefault or` khó đọc | **ĐÚNG** | Viết `if/else` tường minh + `raw = name` fallback cho key errors (§9.1) |
| 11 | EPUB ghi thẳng `assets/slug.epub` bằng `ZipFile` — crash giữa chừng để lại zip nửa vời (trái quy ước atomic của app) | **ĐÚNG — mới** | Sửa khi triển khai: build ra `*.tmp` cùng thư mục rồi `os.replace`; reuse pattern `atomic_write_text` |
| 12 | Plugin `raise` lỗi lạ (OSError, UnicodeError…) → handler thread crash, client treo (route chỉ catch `ValueError`) | **ĐÚNG — mới** | Chốt error contract: `ValueError` → 400 `{"error"}`; exception khác → 500 `{"error"}` (catch-all trong route generic, không để lọt) |
| 13 | `_send_file` gắn cứng `application/epub+zip` + `filename="{clean}"` — sai ctype cho `.zip`, header injection nếu tên có `"` | **ĐÚNG — mới** | Map ctype theo ext; quote filename (`"` → `%22` hoặc RFC 5987) vì `guard_name` cho phép `"` |
| 14 | Convert/EPUB tạo file nhưng không upsert `app_db` → history thiếu | **BỎ QUA (YAGNI)** | `GET .../files` đọc thẳng filesystem nên UI vẫn thấy; plugin không chạm DB — ghi 1 dòng vào `docs/04` khi triển khai |
| 15 | `tools.js` dùng `J`, `$('wProj')`, `_sel` có sẵn (`app.js:11`, `workspace.js`) nhưng `toolDlg` + nút 🧰 chưa tồn tại | **ĐÚNG — mới** | Commit E tạo `toolDlg` + nút trong `#wActions` trước khi viết `tools.js`; test hygiene quét `innerHTML` như §8 đã ghi |

Thứ tự chốt (theo review ngoài, giữ nguyên): ① đồng bộ manifesto/spec/backlog
→ ② registry + semantics bật/tắt → ③ error contract + atomic artifact
→ ④ parser convert + định nghĩa fidelity → ⑤ triển khai 2 plugin.

## 13. CHECKLIST TEST TAY (browser, sau khi triển khai — in ra dùng trực tiếp)

> Mỗi dòng: thao tác → kết quả mong đợi. Đánh ✔/✘ vào ô đầu khi test.

**Convert:**

- [ ] T1. Workspace → chọn 1 file `.md` → 🧰 Công cụ → target `txt` → chuyển xong báo `1 chuyển`; file mới nằm cạnh file gốc, nội dung strip `# ** * \` - 1.` đúng.
- [ ] T2. Lặp T1 với file đã đúng định dạng (`.txt` → `txt`) → báo lỗi 400 `đã đúng định dạng`, không sinh file rác.
- [ ] T3. File binary (ảnh/zip đổi tên `.md`?) → `skipped`, không crash, không ghi file output.
- [ ] T4. Hai file cùng tên đích (convert 2 lần) → file thứ 2 có hậu tố `_conflict`, file cũ còn nguyên.
- [ ] T5. `A<br>B` (html→txt/md) → giữ xuống dòng, không thành `AB`.
- [ ] T6. `**đậm** / *nghiêng* / \`code\`` md→html → giữ `<strong>/<em>/<code>`; ngược lại `<strong>/<em>` html→md → giữ `**/*`.

**EPUB:**

- [ ] T7. Không chọn file → Đóng sách → gom cả `results/` theo `chuong_2 < chuong_10`; mở Calibre/librera được, TOC đủ chương.
- [ ] T8. Chọn tay 2 file theo thứ tự ngược → thứ tự chương trong sách = đúng thứ tự đã chọn (không bị sort lại).
- [ ] T9. File `.md` có `# Tiêu đề` → chương có đúng 1 `<h1>` (không trùng); file html ngoài có `<script>`/`&` tự do → sách vẫn mở được.
- [ ] T10. `results/` rỗng (hoặc toàn binary) → 400 `không có file text nào`, không sinh `.epub` nửa vời.
- [ ] T11. Link Tải → tải đúng `.epub`; thử `?file=../config/keys.json` → 400 (traversal bị chặn).

**Plugin on/off (Cài đặt):**

- [ ] T12. Tắt `convert` → trang 🧰 mất nhóm convert ngay (hot-toggle, không restart); gọi thẳng `POST /api/plugins/convert/convert` → 404.
- [ ] T13. Sau T12, mở Cài đặt → thấy `convert` trong nhóm tắt → bật lại được → trang 🧰 hiện lại.
- [ ] T14. `PUT /api/plugins/..` → 400 tên không hợp lệ (qua `guard_name`;
  id nhiều đoạn như `../x` không khớp route → 404, cũng an toàn).

## 14. CẢI TIẾN DIALOG + EPUB META + XÓA FILE GỐC (đề xuất user 07/09/2026, ĐÃ TRIỂN KHAI 08/09/2026)

> Cả 3 mục đều tương thích ngược (payload/ctx chỉ thêm field mới, thiếu = hành vi cũ).
> Đã triển khai: P1 (`cafbed3`) → P2+A (`88127b5`) → P3 (`5dc22cc`). Mỗi commit kèm test.

### P1. EPUB tự lấy tiêu đề/tác giả từ project info

- Hiện trạng: frontend prefill input từ `GET .../info`; để trống → backend fallback `slug`.
- Phương án: route generic enrich `ctx` từ DB (route đã có DB, plugin giữ thuần):
  `ctx["project_title"]`, `ctx["project_author"]` (lookup bảng `projects`, thiếu → `""`).
  `_build_action`: `title = payload.title or ctx["project_title"] or slug` (tương tự author).
  Frontend giữ prefill để user thấy/sửa trước khi chạy.
- Test: `title=""` + DB có title → epub lấy đúng; DB trống → fallback slug.

### P2. Dialog: nút X góc phải + scope file rõ ràng

- Hiện trạng: `toolScope` nằm trong `<h3>`, nút Đóng ở footer — mở dialog không biết đã chọn file chưa.
- Phương án:
  - Header dialog thành `.row`: tiêu đề trái + nút `✕` phải (`.icon-btn`, `margin-left:auto`,
    `aria-label="Đóng công cụ"`, `onclick="toolDlg.close()"`) — không thêm CSS mới.
  - Dòng scope riêng dưới header: chưa chọn file → `Chưa chọn file nào — EPUB build toàn bộ
    results/, convert cần chọn file`; đã chọn → `Đã chọn N file: a, b, c…` (tối đa 5 tên).
  - Frontend chặn convert khi `files` rỗng (toast, không bắn request vô nghĩa).
- Test tay bổ sung: T15. Mở trang Công cụ khi chưa chọn file → thấy cảnh báo + bấm convert bị chặn;
  T16. Chọn 2 file → scope hiện đúng tên (dialog cũ đã thay bằng trang, cách test giữ nguyên).

### P3. Convert thêm tùy chọn xóa file gốc

- Phương án: checkbox `toolDelete` (**mặc định TẮT**) → payload `delete_source: true` →
  `_convert_action` sau `atomic_write_text` thành công thì `unlink` file gốc; chỉ xóa file
  trong `converted`; lỗi xóa → ghi `errors`, giữ file mới; trả thêm `{"deleted": [...]}`.
  Không xóa khi cùng định dạng (đã chặn từ trước).
- DB: `files` table có thể còn row file đã xóa — chấp nhận (UI/counts đọc filesystem;
  history JOIN vô hại), không sync DB (YAGNI, nối §12.14).
- Test: md→html + `delete_source` → nhận html, mất md, `deleted=["x.md"]`; tắt option → md còn;
  lỗi xóa (file gốc biến mất giữa chừng) → file mới còn + `errors` có ghi.

### Đề xuất thêm của tác giả plan (ý kiến)

- **A. Hiện kết quả chi tiết trong dialog** (nên làm cùng P3): `toolResult` render list
  `old → new` + `deleted` + `errors` bằng `textContent` thay vì chỉ toast count — vì đã có
  xóa file, user cần biết chính xác file nào mất. Nhỏ, đúng nhu cầu kiểm chứng.
- **B. KHÔNG làm**: confirm dialog riêng cho xóa (checkbox explicit đã là confirm —
  thêm modal là phức tạp thừa cho app single-user); undo delete; sync DB; progress bar
  build EPUB (sách chương truyện build trong giây, YAGNI); nút X dùng CSS mới
  (tái dùng `.icon-btn` có sẵn).

### Ý kiến tổng thể

- P1 nên làm — đúng boundary (route có DB, plugin thuần), 5 dòng, mọi client gọi API tay
  cũng hưởng, xóa được fallback `slug` thô.
- P2 nên làm — lỗi UX thật (dialog "mù" selection); cost 1 nút + 1 dòng text + 1 nhánh toast.
- P3 nên làm với 3 chốt: mặc định tắt, chỉ xóa sau atomic write xong, lỗi xóa không mất
  file mới. Destructive nhưng explicit và có test khóa.
- Thứ tự: P1 → P2 (+A) → P3. Không mở rộng thêm ngoài A trong đợt này.

## 15. PHẢN BIỆN VÒNG 3 — 8 ĐIỂM KHÓA TRƯỚC CODE (07/09/2026, đã triển khai)

> Plan sẵn sàng từ vòng 2; 8 điểm này chỉ cần guard/test nhỏ, không thiết kế lại.
> Tất cả đã vào code + snippet + test (commit fix sau Commit F).

| # | Vấn đề | Xử lý |
|---|---|---|
| 1 | `set_enabled()` chấp nhận ID lạ → ghi rác vào config | Allowlist `_REGISTRY`: id lạ → `ValueError` → route trả 400 |
| 2 | `load_plugins()` chỉ bắt 3 loại lỗi → `RuntimeError` cấp module crash cả dàn | Bắt `Exception` + `logger.warning(exc_info)`, dựng `meta` trong cùng `try` |
| 3 | File bị xóa giữa lúc dialog mở → `FileNotFoundError` thành 500 | Convert: vào `errors`; EPUB: bỏ qua như binary (build không dừng vì 1 file) |
| 4 | `_body_json()` trả array/string hợp lệ → `data.get()` nổ 500 | Route check `isinstance(data, dict)` → 400 `JSON phải là object` |
| 5 | `guard_name` cho phép `\r/\n` → header injection qua `Content-Disposition` | `_send_file` loại control chars + quote `"` (ext check đã chặn phần lớn) |
| 6 | `set_enabled()` ghi trực tiếp → crash giữa chừng hỏng config | Ghi `.tmp` + `os.replace` (atomic) |
| 7 | `docs/05` §1 còn mô tả CLI cũ → agent sau chọn nhầm kiến trúc | Banner LEGACY ở §1, SSOT trỏ `docs/20` |
| 8 | DoD ghi "node xanh" như bắt buộc dù Node tùy môi trường | DoD + docs/16: pytest bắt buộc, node --check "nếu có Node" |

## 16. PHẢN BIỆN VÒNG 4 — 6 ĐIỂM (07/09/2026, đã triển khai)

| # | Vấn đề | Kết luận | Xử lý |
|---|---|---|---|
| 1 | PUT toggle chưa check payload object (`[]` → `AttributeError` 500, POST đã có) | **ĐÚNG** | Cùng contract POST: `not isinstance(data, dict)` → 400 + test |
| 2 | `_xml_safe_body` không cover `<` thô/control chars/event attrs | **HẠ THÀNH NON-BLOCKER** | EPUB là artifact trung gian để biên tập tiếp trong Sigil (ghi chú §5); giữ vá tối thiểu, tiêu chí = mimetype + ZIP/OPF/NCX + mở được Sigil/Calibre |
| 3 | `list_status` gộp plugin hỏng vào `disabled` gây hiểu nhầm | **ĐÚNG, nhẹ** | Thêm nhóm `broken` (bật nhưng load hỏng): response + UI khóa checkbox + nhãn lỗi + test |
| 4 | Checklist §9 mục 5, 6, 7, 11 còn `[ ]` dù code đã xong | **ĐÚNG** | Tick lại kèm hash commit/hash bằng chứng |
| 5 | `docs/05` §1 legacy | **ĐÃ XONG từ vòng 3** | Banner LEGACY + SSOT `docs/20` đã commit (`55a029c`); không làm thêm |
| 6 | Reviewer không chạy được pytest (thiếu tmp/pytest trong env họ) | **GHI NHẬN** | Maintainer chạy 09/09/2026 tại `0c9c3f3`: full suite 196 passed + 1 đỏ có sẵn do `config.json` local (`default_prompt: bi_mat.txt` — ngoài Phase 5, đã chứng minh pass khi checkout config gốc); `node --check` + 2 test `.mjs` xanh |
## 17. ĐỢT 2 — SCOPE MỞ RỘNG + CHIA/GHÉP FILE (đề xuất user 08/09/2026, ĐÃ TRIỂN KHAI)

> Đã triển khai: G1 (`41bd9a7`) → G2 (`6037d55`) → G3 (`cd823b8`) → G4 (`eeaef76`).
> Mục này giữ ở mức đặc tả (kèm test trong từng commit); code là nguồn chuẩn,
> không copy full snippet như §2–§7.

> Nguyên tắc giữ nguyên: route generic không đổi (action mới tự lộ qua registry),
> plugin thuần ctx+payload, tương thích ngược, mỗi ý 1 commit + test.

### F1. Scope thu gọn/mở rộng (link (+N nữa))

- Hiện trạng: `toolFiles` text thuần, 5 tên đầu + `(+N nữa)`.
- Phương án: `(+N nữa)` thành `<button class="link">` toggle mở/gộp danh sách đầy đủ
  (render lại bằng `textContent`, state trong biến JS, không request thêm).
  Dialog là modal nên selection đóng băng trong lúc mở — list tĩnh là đủ, không cần sync.
- Ý kiến: đồng ý, cost ~10 dòng. Không làm tooltip/ellipsis CSS riêng (YAGNI).

### F2. Form theo từng action + đổi nhãn nút

- Hiện trạng: title/author (chỉ EPUB dùng) và side/target/delete (chỉ convert dùng) nằm chung đầu dialog.
- Phương án: action meta thêm `fields[]` khai báo generic, UI render fieldset dưới tên từng plugin:
  `{"key","label","type": text|number|checkbox|select, "options"?, "default"?}`.
  GET `/api/plugins` đã loại `handler`, giữ `fields` (JSON-safe) — plugin thứ 3+ không đụng UI.
  - epub.build: fields title (text), author (text); label `Đóng sách` → **`Tạo`**.
  - convert.convert: fields side (select), target (select), delete_source (checkbox, tắt).
    Thay các input cứng `toolSide/toolTarget/toolDelete` hiện tại.
- Ý kiến: đồng ý chuyển form + đổi nhãn. Đi generic `fields` thay vì hardcode khối EPUB
  (chênh ~10 dòng, giữ đúng lời hứa "plugin sau khỏi đụng UI"). Giữ nút Đóng footer nguyên.

### F3. Chia file (action `split`, plugin mới `splitmerge`)

- Spec: tách mỗi file đã chọn thành nhiều phần theo số ký tự.
  - `max_chars`: input text (`inputmode="numeric"`, KHÔNG spinner), validate int > 0 → 400 nếu sai;
    default = `$('sMax').value` (Chunk Size cấu hình) || 16000; backend fallback 16000.
  - Ranh giới cắt: ngắt tự nhiên, tái dùng `core.chunker.split_text` NGUYÊN TRẠNG (đã chốt Q3).
    ĐÃ KIỂM CHỨNG: `split_text` đệ quy mọi phần > max nên output LUÔN ≤ max
    (300 trials ngẫu nhiên 100–25000 chars, max 500/2000/10000 — không chunk nào vượt).
    Ràng buộc "chỉ giảm không tăng" của user thỏa sẵn, không sửa core; G3 thêm test
    bất biến max này.
  - Tên phần: `{stem}_{i:03d}{ext}` (width 3 cố định; `:03d` tự nở qua 999, không tràn);
    va chạm → `unique_name` từng phần. Binary → skipped, file mất → errors (như convert).
  - Trả `{"split": [{old, new: [...]}], "skipped": [...], "errors": {...}}`.
  - Nhà mới: plugin `plugins/splitmerge.py` ("Chia/Ghép file", actions split/merge) thay vì
    nhét vào convert (split/merge không phải chuyển định dạng; registry +1 dòng).
- Test: md 5000 chars + max_chars=2000 → 3 phần đúng tên; sai max_chars → 400; binary skip.

### F4. Ghép file (action `merge`, cùng plugin `splitmerge`) — ĐÃ CHỐT Q1+Q2

- Thứ tự: `order=select` (mặc định, đúng thứ tự click từ `_sel`) + `order=name` (sort A–Z backend).
- Dải phân cách: 1 dòng trống `\n\n` cố định (khớp quy ước ghép của app).

Tình huống đã rà:

| # | Tình huống | Xử lý đề xuất |
|---|---|---|
| 1 | Thứ tự ghép | ĐÃ CHỐT Q1: `order=select` (mặc định) + `order=name` sort A–Z backend. Không đọc "thứ tự hiển thị sau filter" — ngoài phạm vi. |
| 2 | Dải phân cách giữa các file | ĐÃ CHỐT Q2: 1 dòng trống `\n\n` cố định (khớp quy ước ghép app). |
| 3 | Lẫn đuôi file (md+html) | Nối cơ học nguyên bytes-text, không chuyển đổi; ext output = ext file đầu tiên; ghi chú trong guide dialog. Không từ chối (đúng "cơ học"). |
| 4 | File binary/lẫn | `read_text_strict` lỗi → bỏ vào `skipped`, vẫn ghép phần còn lại; toàn bộ skip → 400. |
| 5 | Tên output | Input text prefill `{stem_file_đầu}_gop{ext}` (sửa được) + `unique_name` chống đè. Không dropdown mẫu (YAGNI). |
| 6 | Tổng dung lượng lớn | Không cap cứng (local single-user; 100 chương × 40KB vẫn nhẹ); đọc/ghi theo pattern hiện có. |
| 7 | Side | Dùng side đã chọn (dropdown chung như convert); file chọn ở tab nào thì chọn side đó — ghi 1 dòng guide. |
| 8 | Xóa file gốc sau ghép | KHÔNG làm đợt này (có `delete_source` ở convert làm mẫu; thêm khi bạn yêu cầu). |

- Trả `{"merged": name, "parts": n, "skipped": [...], "errors": {...}}`.
- Test: 3 file theo click-order ngược tên + order=name → thứ tự đúng cả 2 mode; lẫn binary → skip.

### F5. Dialog + khung tiến trình kiểu Nhật ký hệ thống (ĐÃ CHỐT: giữ dialog + thêm log)

- Trả lời Q4: **có, được** — `tlog` + `#wTerm` chỉ là div + append `textContent` + autoscroll
  (~6 dòng JS, CSS đã có `#wTerm`; dialog dùng lại selector hoặc id riêng `toolLog` + 3 dòng CSS).
- Nhưng log chỉ "thật" khi kết quả về dần. Hiện 1 request = 1 response cuối → log trang trí.
  Phương án thật, không cần backend/SSE: frontend gọi **1 POST/file** tuần tự cho action
  nhiều-file (convert/split), 1 POST cho epub/merge; mỗi file xong ghi 1 dòng log ngay.
  Backend đã chịu per-file (viết dần từng file) nên không mất tính atomic nào đang có.
  Cost ~30 dòng trong `runToolAction`. Lỗi giữa chừng → các file trước vẫn giữ + log đỏ dòng lỗi.
- Ý kiến giữ nguyên: **giữ dialog** (bảng F5 cũ còn hiệu lực); thêm `toolLog` + gọi per-file
  thay vì trang riêng. Trang riêng chỉ khi ≥4 plugin hoặc tác vụ dài.

### Thứ tự triển khai (Q1–Q4 đã chốt)

G1 (F1 scope toggle) → G2 (F2 fields + nhãn Tạo + `toolLog`) → G3 (split + gọi per-file) →
G4 (merge), mỗi commit kèm test như cũ.

- Bối cảnh F5 (giữ để tham chiếu): trang riêng nghĩa là tab/sidebar mới, list file riêng
  (copy hoặc refactor `listFiles`), panel tác vụ thay vị trí 2 editor; ước tính +~300 dòng
  + rủi ro 2 selection model lệch nhau. Chỉ làm khi ≥4 plugin hoặc có tác vụ dài.

## 18. TRANG CÔNG CỤ RIÊNG (user chốt làm ngay 08/09/2026, ĐÃ TRIỂN KHAI `fe8c830`)

> User đổi ý so với F5 (giữ dialog): cần chọn file ↔ tùy chọn cạnh nhau + chỗ cho guide/log.
> `toolDlg` đã gỡ hoàn toàn (HTML/JS/test); không còn dialog, không còn đóng/xác nhận/Esc.

### Layout (`#v-tools`, sidebar 🧰 Công Cụ sau Biên Dịch)

- `#toolCols` grid 2 cột (300px file + 1fr tác vụ), gộp 1 cột dưới 820px.
- Trái: card Tập tin — tab Nguồn/Kết quả (`toolTabSrc/Res`), Chọn hết indeterminate
  (`toolSelAll`), list checkbox (`toolFileList`, tái dùng class `.pfile`).
- Phải: card Phạm vi (`toolScope` + `toolFiles` toggle + 1 dòng guide) → `#toolBody`
  (section `.card` mỗi plugin: tên + description làm guide + fields + nút) →
  card Kết quả (`toolResult`) → card Tiến trình (`toolLog`).
- Vào trang: nút 🧰 ở `#wActions` (`goTools()`) hoặc sidebar; cả hai nạp lại file + panel.
  Đổi project/tab workspace: clear selection + nạp lại (hook trong `init.js`).

### File list + selection độc lập workspace

- `_toolSel` (Set riêng), `_toolTab`, `_toolLists` trong `tools.js`; KHÔNG dùng chung
  `_sel`/`_lists` của workspace để tránh regress 2 chiều (đúng rủi ro F5 đã nêu —
  chấp nhận duplicate ~40 dòng render thay vì refactor `listFiles`).
- `runToolAction` đọc `_toolSel`; xong việc refresh cả 2 list (`listFiles()` + `loadToolFiles()`).

### Các thay đổi trước đây chưa vào kế hoạch (backfill tham chiếu)

- Dialog fullscreen + grid + đóng-xác nhận-chặn-Esc (`5b7e867`): đã BÃI BỎ cùng `toolDlg`,
  thay bằng trang (không cần đóng/xác nhận nữa).
- Restart 1 confirm + toast "tự tải lại sau ~4 giây" (`5b7e867`, `web/js/app.js`):
  ngoài phạm vi plugin nhưng user yêu cầu cùng đợt — giữ, không revert.
- `broken` tách khỏi `disabled` + PUT/POST từ chối JSON phi-object (§16): đã vào code/test/docs.
- EPUB "bản trung gian biên tập tiếp trong Sigil" (§16.2): giữ nguyên scope.

## 19. PHẢN BIỆN VÒNG 5 — 4 ĐIỂM MỨC THẤP (09/09/2026, đã triển khai)

| # | Vấn đề | Kết luận | Xử lý |
|---|---|---|---|
| 1 | `goTools()` nạp trùng với handler sidebar (request dư, không sai) | **ĐÚNG, nhẹ** | `goTools()` chỉ click tab; nạp dồn về listener sidebar trong `init.js` |
| 2 | Registry dùng `assert` validate metadata (mất tác dụng với `python -O`) | **ĐÚNG** | Validate tường minh + `raise ValueError`; test `-O` xanh, thêm test meta thiếu key |
| 3 | Plan ghi số liệu test cố định "186 passed" gây hiểu nhầm | **ĐÚNG** | §16.6 ghi số mới + ngày + commit (`0c9c3f3`): 196 passed + 1 đỏ local |
| 4 | Test frontend chỉ kiểm tra tĩnh | **ĐÚNG một nửa** | `tests/test_tool_logic.mjs` (pattern `vm` như batch): `toolNeedsFiles` + `toolPruneSel` 8/8 — logic thuần đã tách khỏi DOM để test được |

