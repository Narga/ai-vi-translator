"""Unit plugins/: registry bật/tắt + action convert/epub/split (config tmp, không chạm thật)."""

import json
import zipfile

import pytest

import plugins
from plugins import convert as convert_plugin
from plugins import list_status, load_plugins, set_enabled
from plugins import splitmerge
from plugins.epub import SimpleEpubPacker, _build_action, _natural_key, _xml_safe_body
from plugins.splitmerge import _merge_action, _split_action


@pytest.fixture
def cfg_tmp(tmp_path, monkeypatch):
    """_CONFIG trỏ sang file tmp — test KHÔNG chạm config/plugins.json thật."""
    fake = tmp_path / "plugins.json"
    monkeypatch.setattr(plugins, "_CONFIG", fake)
    return fake


def _ctx(tmp_path):
    src = tmp_path / "sources"
    res = tmp_path / "results"
    assets = tmp_path / "assets"
    for d in (src, res, assets):
        d.mkdir()
    return {"slug": "demo", "project_dir": tmp_path,
            "sources": src, "results": res, "assets": assets}


def test_registry_loads_enabled_only(cfg_tmp):
    cfg_tmp.write_text(json.dumps({"convert": True, "epub": False}), encoding="utf-8")
    loaded = load_plugins()
    assert "convert" in loaded
    assert "epub" not in loaded
    assert set(("meta", "actions")) <= set(loaded["convert"])
    meta = loaded["convert"]["meta"]["actions"]["convert"]
    assert meta["fields"] and meta["per_file"] is True  # form khai báo cho UI (§17.F2)
    assert meta["requires_files"] is True  # chặn files rỗng ở UI, generic theo meta
    import json as _json
    _json.dumps(loaded["convert"]["meta"])  # meta JSON-safe, không lọt handler


def test_registry_missing_key_means_on(cfg_tmp):
    if cfg_tmp.exists():
        cfg_tmp.unlink()
    assert set(load_plugins()) == {"convert", "epub", "splitmerge"}
    assert load_plugins()["epub"]["meta"]["actions"]["build"]["label"] == "Tạo"  # §17.F2


def test_registry_broken_module_skipped(cfg_tmp, monkeypatch):
    monkeypatch.setattr(plugins, "_REGISTRY", (("khong_ton_tai_xyz", "xyz", "Xyz"),))
    assert load_plugins() == {}
    assert list_status() == {"plugins": [], "disabled": [],
                             "broken": [{"id": "xyz", "name": "Xyz"}]}


def test_list_status_disabled_group(cfg_tmp):
    cfg_tmp.write_text(json.dumps({"convert": False}), encoding="utf-8")
    st = list_status()
    assert [p["id"] for p in st["plugins"]] == ["epub", "splitmerge"]
    assert st["disabled"] == [{"id": "convert", "name": "Chuyển đổi định dạng"}]
    assert st["broken"] == []


def test_set_enabled_roundtrip(cfg_tmp):
    assert set_enabled("convert", False) == {"id": "convert", "enabled": False}
    assert "convert" not in load_plugins()
    assert set_enabled("convert", True)["enabled"] is True
    assert "convert" in load_plugins()
    assert json.loads(cfg_tmp.read_text(encoding="utf-8"))["convert"] is True  # ghi atomic xong vẫn parse được
    with pytest.raises(ValueError):
        set_enabled("../x", True)


def test_set_enabled_unknown_id_rejected(cfg_tmp):
    with pytest.raises(ValueError, match="không tồn tại"):
        set_enabled("plugin-ma", True)
    assert not cfg_tmp.exists() or "plugin-ma" not in cfg_tmp.read_text(encoding="utf-8")


def test_broken_module_runtime_error_skipped(cfg_tmp, monkeypatch):
    import sys

    class Boom:
        def __getattr__(self, name):
            raise RuntimeError("nổ cấp module")

    monkeypatch.setitem(sys.modules, "plugins.broken", Boom())
    monkeypatch.setattr(plugins, "_REGISTRY", (("broken", "broken", "Broken"),))
    assert load_plugins() == {}  # RuntimeError cũng bỏ qua, không crash
    # Bật nhưng load hỏng → nhóm broken, KHÔNG lẫn vào disabled
    assert list_status() == {"plugins": [], "disabled": [],
                             "broken": [{"id": "broken", "name": "Broken"}]}


def test_malformed_plugin_meta_skipped(cfg_tmp, monkeypatch):
    import sys
    import types
    bad = types.ModuleType("plugins.malformed")
    bad.PLUGIN = {"id": "malformed", "name": "Sai"}  # thiếu actions → ValueError tường minh
    monkeypatch.setitem(sys.modules, "plugins.malformed", bad)
    monkeypatch.setattr(plugins, "_REGISTRY", (("malformed", "malformed", "Sai"),))
    assert load_plugins() == {}  # không assert nào lọt qua cả khi python -O  # RuntimeError cũng bỏ qua, không crash


def test_convert_action_changes_ext(tmp_path):
    ctx = _ctx(tmp_path)
    (ctx["sources"] / "a.md").write_text("# T\n**đậm**", encoding="utf-8")
    out = plugins.convert._convert_action(
        ctx, {"files": ["a.md"], "side": "sources", "target": "txt"})
    assert out == {"converted": [{"old": "a.md", "new": "a.txt"}],
                   "skipped": [], "errors": {}, "deleted": []}
    assert (ctx["sources"] / "a.txt").read_text(encoding="utf-8") == "T\nđậm"
    assert (ctx["sources"] / "a.md").is_file()  # mặc định KHÔNG xóa gốc


def test_convert_action_conflict_binary_and_same_format(tmp_path):
    ctx = _ctx(tmp_path)
    (ctx["sources"] / "a.md").write_text("# T", encoding="utf-8")
    (ctx["sources"] / "a.txt").write_text("cũ", encoding="utf-8")
    (ctx["sources"] / "bin.md").write_bytes(b"\xff\xfe\x00binary")
    out = plugins.convert._convert_action(
        ctx, {"files": ["a.md", "bin.md", "a.txt", "../evil", "noext"],
              "side": "sources", "target": "txt"})
    assert out["converted"] == [{"old": "a.md", "new": "a_conflict.txt"}]  # không đè
    assert (ctx["sources"] / "a.txt").read_text(encoding="utf-8") == "cũ"
    assert out["skipped"] == ["bin.md"]
    assert "đã đúng định dạng" in out["errors"]["a.txt"]
    assert "../evil" in out["errors"]  # guard_name lỗi vẫn có key, không UnboundLocalError
    assert "noext" in out["errors"]


def test_convert_delete_source(tmp_path):
    ctx = _ctx(tmp_path)
    (ctx["sources"] / "x.md").write_text("# X", encoding="utf-8")
    out = convert_plugin._convert_action(
        ctx, {"files": ["x.md"], "side": "sources", "target": "html",
              "delete_source": True})
    assert out["converted"] == [{"old": "x.md", "new": "x.html"}]
    assert out["deleted"] == ["x.md"]  # nhận html, mất md
    assert (ctx["sources"] / "x.html").is_file()
    assert not (ctx["sources"] / "x.md").exists()


def test_convert_delete_failure_keeps_new_file(tmp_path, monkeypatch):
    from pathlib import Path
    ctx = _ctx(tmp_path)
    (ctx["sources"] / "a.md").write_text("# A", encoding="utf-8")
    real_unlink = Path.unlink

    def boom(self, *a, **k):
        if self.name == "a.md":
            raise OSError("kẹt")
        return real_unlink(self, *a, **k)

    monkeypatch.setattr(Path, "unlink", boom)
    out = convert_plugin._convert_action(
        ctx, {"files": ["a.md"], "side": "sources", "target": "txt",
              "delete_source": True})
    assert out["converted"] == [{"old": "a.md", "new": "a.txt"}]
    assert out["deleted"] == []  # file mới còn nguyên
    assert "Không xóa được file gốc" in out["errors"]["a.md"]


def test_convert_missing_file_goes_to_errors(tmp_path):
    ctx = _ctx(tmp_path)
    out = convert_plugin._convert_action(
        ctx, {"files": ["da-xoa.md"], "side": "sources", "target": "txt"})
    assert out["converted"] == [] and out["skipped"] == []
    assert "da-xoa.md" in out["errors"]  # file mất giữa chừng → errors, không 500


def test_convert_action_bad_side_target(tmp_path):
    ctx = _ctx(tmp_path)
    with pytest.raises(ValueError):
        plugins.convert._convert_action(ctx, {"files": [], "side": "x", "target": "txt"})
    with pytest.raises(ValueError):
        plugins.convert._convert_action(ctx, {"files": [], "target": "pdf"})


def test_natural_key_mixed_names_no_crash():
    names = ["chuong_10.md", "a1", "aa", "1a", "chuong_2.md"]
    assert sorted(names, key=_natural_key) == ["1a", "a1", "aa", "chuong_2.md", "chuong_10.md"]


def test_xml_safe_body_patches_void_and_amp():
    out = _xml_safe_body('<p>A & B</p><script>x()</script><br><img src="a">')
    assert "<script>" not in out
    assert "<br/>" in out
    assert '<img src="a"/>' in out
    assert "A &amp; B" in out
    import xml.etree.ElementTree as ET
    ET.fromstring(f"<body>{out}</body>")  # vá xong phải parse được


def test_epub_build_mimetype_first_and_opf_parses(tmp_path):
    import xml.etree.ElementTree as ET
    out = tmp_path / "sach.epub"
    n = SimpleEpubPacker("Sách test", "Tác giả").build(
        [("c1.md", ".md", "# Một\nNội dung **đậm**."),
         ("c2.txt", ".txt", "Hai\nNội dung."),
         ("c3.html", ".html", "<html><body><p>Ba & lẻ</p><script>evil()</script></body></html>")],
        out)
    assert n == 3
    z = zipfile.ZipFile(out)
    assert z.namelist()[0] == "mimetype"  # PHẢI đầu tiên
    assert z.getinfo("mimetype").compress_type == zipfile.ZIP_STORED  # không nén
    opf = ET.fromstring(z.read("OEBPS/content.opf"))
    assert len(opf.findall(".//{http://www.idpf.org/2007/opf}itemref")) == 3  # spine = số file
    ch1 = z.read("OEBPS/chapter_001.xhtml").decode("utf-8")
    assert ch1.count("<h1>") == 1  # QA II.3: body md có <h1> → không chèn thêm
    ch3 = z.read("OEBPS/chapter_003.xhtml").decode("utf-8")
    assert "evil()" not in ch3
    ET.fromstring(z.read("OEBPS/toc.ncx"))


def test_split_action_names_and_max_invariant(tmp_path):
    ctx = _ctx(tmp_path)
    body = "\n\n".join(f"Đoạn {i} " + "nội dung ở đây. " * 40 for i in range(12))
    (ctx["sources"] / "a.html").write_text(body, encoding="utf-8")
    out = _split_action(ctx, {"files": ["a.html"], "side": "sources", "max_chars": "2000"})
    assert len(out["split"]) == 1
    entry = out["split"][0]
    assert entry["old"] == "a.html" and len(entry["new"]) == 4
    assert entry["new"] == ["a_001.html", "a_002.html", "a_003.html", "a_004.html"]
    for n in entry["new"]:
        assert len((ctx["sources"] / n).read_text(encoding="utf-8")) <= 2000  # §17.Q3
    assert out["skipped"] == [] and out["errors"] == {}


def test_split_action_bad_max_and_short_and_binary(tmp_path):
    ctx = _ctx(tmp_path)
    (ctx["sources"] / "ngan.md").write_text("ngắn", encoding="utf-8")
    (ctx["sources"] / "bin.md").write_bytes(b"\xff\xfe\x00binary")
    for bad in ("abc", "0", "-5"):
        with pytest.raises(ValueError, match="max_chars"):
            _split_action(ctx, {"files": ["ngan.md"], "max_chars": bad})
    out = _split_action(ctx, {"files": ["ngan.md", "bin.md", "mat.md"], "max_chars": 2000})
    assert out["split"] == []  # ngắn hơn max → skip; binary → skip; mất → errors
    assert out["skipped"] == ["ngan.md", "bin.md"]
    assert "mat.md" in out["errors"]


def test_merge_action_select_and_name_order(tmp_path):
    ctx = _ctx(tmp_path)
    (ctx["sources"] / "c.md").write_text("C", encoding="utf-8")
    (ctx["sources"] / "a.md").write_text("A", encoding="utf-8")
    (ctx["sources"] / "b.md").write_text("B", encoding="utf-8")
    r = _merge_action(ctx, {"files": ["c.md", "a.md", "b.md"], "side": "sources"})
    assert r["merged"] == "c_gop.md" and r["parts"] == 3  # giữ thứ tự đã chọn
    assert (ctx["sources"] / "c_gop.md").read_text(encoding="utf-8") == "C\n\nA\n\nB"
    r = _merge_action(ctx, {"files": ["c.md", "a.md", "b.md"], "order": "name",
                            "name": "gop2.md"})
    assert r["merged"] == "gop2.md"
    assert (ctx["sources"] / "gop2.md").read_text(encoding="utf-8") == "A\n\nB\n\nC"


def test_merge_action_mixed_ext_binary_and_validation(tmp_path):
    ctx = _ctx(tmp_path)
    (ctx["sources"] / "x.md").write_text("X", encoding="utf-8")
    (ctx["sources"] / "y.html").write_text("<p>Y</p>", encoding="utf-8")
    (ctx["sources"] / "z.bin").write_bytes(b"\xff\xfe binary")
    r = _merge_action(ctx, {"files": ["x.md", "y.html", "z.bin"]})
    assert r["merged"] == "x_gop.md"  # ext theo file đầu, nối cơ học không convert
    assert (ctx["sources"] / "x_gop.md").read_text(encoding="utf-8") == "X\n\n<p>Y</p>"
    assert r["skipped"] == ["z.bin"] and r["parts"] == 2
    with pytest.raises(ValueError, match="ít nhất 2 file"):
        _merge_action(ctx, {"files": ["x.md"]})
    with pytest.raises(ValueError, match="order"):
        _merge_action(ctx, {"files": ["x.md", "y.html"], "order": "x"})
    with pytest.raises(ValueError, match="không có file text"):
        _merge_action(ctx, {"files": ["z.bin", "mat.md"]})
    r = _merge_action(ctx, {"files": ["x.md", "y.html"], "name": "x_gop.md"})
    assert r["merged"] == "x_gop_conflict.md"  # va chạm không đè


def test_merge_delete_source(tmp_path):
    ctx = _ctx(tmp_path)
    (ctx["sources"] / "a.md").write_text("A", encoding="utf-8")
    (ctx["sources"] / "b.md").write_text("B", encoding="utf-8")
    r = _merge_action(ctx, {"files": ["a.md", "b.md"], "delete_source": True})
    assert r["merged"] == "a_gop.md" and r["parts"] == 2
    assert r["deleted"] == ["a.md", "b.md"]  # gốc mất sau khi ghép xong
    assert (ctx["sources"] / "a_gop.md").is_file()
    assert not (ctx["sources"] / "a.md").exists()
    assert not (ctx["sources"] / "b.md").exists()


def test_merge_no_wipe_by_default(tmp_path):
    ctx = _ctx(tmp_path)
    (ctx["sources"] / "a.md").write_text("A", encoding="utf-8")
    (ctx["sources"] / "b.md").write_text("B", encoding="utf-8")
    r = _merge_action(ctx, {"files": ["a.md", "b.md"]})
    assert r["deleted"] == []  # mặc định TẮT, gốc còn nguyên
    assert (ctx["sources"] / "a.md").is_file()


def test_epub_build_action_defaults_and_order(tmp_path):
    ctx = _ctx(tmp_path)
    (ctx["results"] / "chuong_10.md").write_text("# Mười", encoding="utf-8")
    (ctx["results"] / "chuong_2.md").write_text("# Hai", encoding="utf-8")
    (ctx["results"] / "anh.png").write_bytes(b"\x89PNG-binary")
    r = _build_action(ctx, {})
    assert r == {"path": "assets/demo.epub", "chapters": 2}  # natural sort, binary bỏ qua
    z = zipfile.ZipFile(ctx["assets"] / "demo.epub")
    ch1 = z.read("OEBPS/chapter_001.xhtml").decode("utf-8")
    assert "Hai" in ch1  # chuong_2 trước chuong_10
    assert not list(ctx["assets"].glob("*.tmp"))  # không sót file tmp


def test_epub_build_action_user_order_kept_and_empty(tmp_path):
    ctx = _ctx(tmp_path)
    (ctx["results"] / "b.md").write_text("# B", encoding="utf-8")
    (ctx["results"] / "a.md").write_text("# A", encoding="utf-8")
    r = _build_action(ctx, {"files": ["b.md", "a.md"], "title": "T", "author": "TG"})
    assert r["chapters"] == 2
    z = zipfile.ZipFile(ctx["assets"] / "demo.epub")
    assert ">B</h1>" in z.read("OEBPS/chapter_001.xhtml").decode("utf-8")  # giữ thứ tự user
    (tmp_path / "trong").mkdir()
    with pytest.raises(ValueError, match="không có file text"):
        _build_action(_ctx(tmp_path / "trong"), {})
    # file ghi trong files[] nhưng đã mất trước khi đọc → bỏ qua, không FileNotFoundError
    with pytest.raises(ValueError, match="không có file text"):
        _build_action(ctx, {"files": ["da-xoa.md"]})


def test_epub_build_action_project_meta_fallback(tmp_path):
    ctx = _ctx(tmp_path)
    (ctx["results"] / "c1.md").write_text("# Một", encoding="utf-8")
    # payload trống + ctx có meta từ route (§14.P1) → dùng meta, không phải slug
    ctx["project_title"] = "Truyện Test"
    ctx["project_author"] = "Tác Giả"
    r = _build_action(ctx, {"title": "", "author": ""})
    assert r["chapters"] == 1
    z = zipfile.ZipFile(ctx["assets"] / "demo.epub")
    opf = z.read("OEBPS/content.opf").decode("utf-8")
    assert "<dc:title>Truyện Test</dc:title>" in opf
    assert "<dc:creator>Tác Giả</dc:creator>" in opf
    # payload thắng meta; thiếu cả hai → fallback slug
    r = _build_action(ctx, {"title": "Tay", "author": ""})
    opf = zipfile.ZipFile(ctx["assets"] / r["path"].split("/")[-1]).read(
        "OEBPS/content.opf").decode("utf-8")
    assert "<dc:title>Tay</dc:title>" in opf
    del ctx["project_title"], ctx["project_author"]
    r = _build_action(ctx, {})
    opf = zipfile.ZipFile(ctx["assets"] / r["path"].split("/")[-1]).read(
        "OEBPS/content.opf").decode("utf-8")
    assert "<dc:title>demo</dc:title>" in opf  # fallback slug
