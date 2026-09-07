"""Unit plugins/: registry bật/tắt + action convert (config tmp, không chạm thật)."""

import json

import pytest

import plugins
from plugins import list_status, load_plugins, set_enabled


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


def test_registry_missing_key_means_on(cfg_tmp):
    if cfg_tmp.exists():
        cfg_tmp.unlink()
    assert "convert" in load_plugins()  # epub bổ sung ở Commit C


def test_registry_broken_module_skipped(cfg_tmp, monkeypatch):
    monkeypatch.setattr(plugins, "_REGISTRY", (("khong_ton_tai_xyz", "xyz", "Xyz"),))
    assert load_plugins() == {}
    assert list_status() == {"plugins": [], "disabled": [{"id": "xyz", "name": "Xyz"}]}


def test_list_status_disabled_group(cfg_tmp):
    cfg_tmp.write_text(json.dumps({"convert": False}), encoding="utf-8")
    st = list_status()
    assert "convert" not in [p["id"] for p in st["plugins"]]
    assert {"id": "convert", "name": "Chuyển đổi định dạng"} in st["disabled"]


def test_set_enabled_roundtrip(cfg_tmp):
    assert set_enabled("convert", False) == {"id": "convert", "enabled": False}
    assert "convert" not in load_plugins()
    assert set_enabled("convert", True)["enabled"] is True
    assert "convert" in load_plugins()
    with pytest.raises(ValueError):
        set_enabled("../x", True)


def test_convert_action_changes_ext(tmp_path):
    ctx = _ctx(tmp_path)
    (ctx["sources"] / "a.md").write_text("# T\n**đậm**", encoding="utf-8")
    out = plugins.convert._convert_action(
        ctx, {"files": ["a.md"], "side": "sources", "target": "txt"})
    assert out == {"converted": [{"old": "a.md", "new": "a.txt"}],
                   "skipped": [], "errors": {}}
    assert (ctx["sources"] / "a.txt").read_text(encoding="utf-8") == "T\nđậm"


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


def test_convert_action_bad_side_target(tmp_path):
    ctx = _ctx(tmp_path)
    with pytest.raises(ValueError):
        plugins.convert._convert_action(ctx, {"files": [], "side": "x", "target": "txt"})
    with pytest.raises(ValueError):
        plugins.convert._convert_action(ctx, {"files": [], "target": "pdf"})
