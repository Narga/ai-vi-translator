"""Unit core/convert.py: 6 chiều txt/md/html + round-trip + rỗng/Unicode."""

from core.convert import CONVERTERS, html_to_md, html_to_text, md_to_html, md_to_txt, \
    txt_to_html, txt_to_md


def test_six_directions_present():
    assert set(CONVERTERS) == {
        ("md", "txt"), ("txt", "md"), ("html", "md"),
        ("md", "html"), ("html", "txt"), ("txt", "html"),
    }


def test_md_to_txt_strips_markup():
    assert md_to_txt("# Tiêu đề\n**đậm** và *nghiêng* với `code`") == \
        "Tiêu đề\nđậm và nghiêng với code"
    assert md_to_txt("- item 1\n1. item 2\n[x](http://y) xong") == \
        "item 1\nitem 2\nx xong"  # list + link → giữ text


def test_txt_to_md_heading_first_line():
    assert txt_to_md("Chương một\nNội dung ở đây.") == "# Chương một\nNội dung ở đây."
    assert txt_to_md("\n\nChương một\nNội dung.") == "\n\n# Chương một\nNội dung."  # QA II.2
    assert txt_to_md("") == ""
    long_first = "x" * 60 + "\nngắn"
    assert txt_to_md(long_first) == long_first  # dòng đầu dài → không heading


def test_html_nested_and_br():
    assert html_to_text("<div><p>A<strong>B</strong></p></div>") == "\n\nAB"
    assert html_to_text("A<br>B") == "A\nB"  # §12.5: không nuốt xuống dòng
    assert html_to_text("<h1>T</h1><p>P</p>") == "\n\nT\n\nP"


def test_md_to_html_keeps_inline():
    out = md_to_html("**đậm** và *nghiêng* với `code`")  # QA II.1
    assert "<strong>đậm</strong>" in out
    assert "<em>nghiêng</em>" in out
    assert "<code>code</code>" in out
    assert md_to_html("# T") == "<h1>T</h1>"
    assert md_to_html("a\nb") == "<p>a</p>\n<p>b</p>"


def test_html_to_md_keeps_bold_italic():
    assert "**đậm**" in html_to_md("<p><strong>đậm</strong></p>")
    assert "*nghiêng*" in html_to_md("<p><em>nghiêng</em></p>")
    assert html_to_md("<h1>T</h1>") == "# T"
    assert "B" in html_to_md('A<br><a href="http://x">B</a>')  # link giữ text


def test_txt_to_html_paras():
    assert txt_to_html("a\n\nb") == "<p>a</p>\n<p>b</p>"
    assert txt_to_html("a\nb") == "<p>a</p>\n<p>b</p>"


def test_roundtrip_txt_md_txt_normalized():
    src = "Chương một\n\nNội dung **đậm** ở đây."
    back = md_to_txt(txt_to_md(src))
    norm = lambda s: " ".join(s.split())  # best-effort: normalize whitespace
    assert norm(back) == norm("Chương một\n\nNội dung đậm ở đây.")


def test_empty_and_vietnamese_no_crash():
    for fn in (md_to_txt, txt_to_md, html_to_md, md_to_html, html_to_text, txt_to_html):
        assert isinstance(fn(""), str)
        assert isinstance(fn(None), str)
    vi = "Tiếng Việt: Nguyễn Du, Truyện Kiều — ươn ươm ăâ êô ơư đ Đ"
    assert "Nguyễn Du" in md_to_txt(vi)
    assert "Truyện Kiều" in html_to_text(f"<p>{vi}</p>")
    assert "Nguyễn Du" in md_to_html(vi)
