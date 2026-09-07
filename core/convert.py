"""Chuyển đổi txt/md/html 2 chiều. Thuần string in/out, không chạm đĩa hay API.

Best-effort: giữ cấu trúc cơ bản (heading, in đậm/nghiêng, code inline,
đoạn văn, xuống dòng), KHÔNG round-trip lossless (list lồng, code fence,
entities, thẻ lồng phức tạp có thể mất — docs/20 §12.8).
"""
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
