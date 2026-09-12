"""Test route plugin generic: list/toggle/action/download. Workspace/db/config tmp."""

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import main as server
from core.app_db import get_db as real_get_db
from core.file_handler import SafeFileHandler as RealHandler


@pytest.fixture()
def app(tmp_path, monkeypatch):
    ws = tmp_path / "workspace"
    monkeypatch.setattr(server, "SafeFileHandler", lambda: RealHandler(ws))
    monkeypatch.setattr(server, "get_db", lambda: real_get_db(tmp_path / "app.db"))
    import core.app_db as app_db_mod
    monkeypatch.setattr(app_db_mod, "get_db", lambda db_path=None: real_get_db(tmp_path / "app.db"))
    monkeypatch.setattr(server, "log_run", lambda *a, **k: None)
    import core.log_db as logdb
    _tmpdb = tmp_path / "logs.db"  # POST plugin nào cũng ghi log → dồn về db tạm, không chạm workspace thật
    monkeypatch.setattr(server, "log_event", lambda *a, **k: logdb.log_event(*a, **{**k, "db_path": _tmpdb}))
    monkeypatch.setattr(server, "query_events", lambda **k: logdb.query_events(**{**k, "db_path": _tmpdb}))
    monkeypatch.setattr(server, "clear_events", lambda **k: logdb.clear_events(**{**k, "db_path": _tmpdb}))
    import plugins
    monkeypatch.setattr(plugins, "_CONFIG", tmp_path / "plugins.json")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def call(base, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def setup_proj(app):
    assert call(app, "POST", "/api/projects", {"slug": "Sach"})[0] == 200
    req = urllib.request.Request(
        app + "/api/projects/Sach/upload?side=results&filename=c1.md",
        data="# Một\nNội dung.".encode(), method="POST")
    with urllib.request.urlopen(req):
        pass


def test_list_and_toggle(app):
    s, _, b = call(app, "GET", "/api/plugins")
    d = json.loads(b)
    assert s == 200 and {p["id"] for p in d["plugins"]} == {"convert", "epub", "splitmerge"}
    assert d["disabled"] == [] and d["broken"] == []
    s, _, _ = call(app, "PUT", "/api/plugins/epub", {"enabled": False})
    assert s == 200
    d = json.loads(call(app, "GET", "/api/plugins")[2])
    assert [p["id"] for p in d["plugins"]] == ["convert", "splitmerge"]
    assert d["disabled"] == [{"id": "epub", "name": "Đóng sách EPUB"}]
    assert call(app, "PUT", "/api/plugins/epub", {"enabled": True})[0] == 200
    assert call(app, "PUT", "/api/plugins/..", {"enabled": True})[0] == 400
    s, _, b = call(app, "PUT", "/api/plugins/plugin-ma", {"enabled": True})
    assert s == 400 and "không tồn tại" in b.decode()  # id lạ trong allowlist → 400, không ghi rác
    assert call(app, "PUT", "/api/plugins/convert", [])[0] == 400  # payload phải là object


def test_plugin_post_requires_dict_body(app):
    setup_proj(app)
    assert call(app, "POST", "/api/plugins/convert/convert", [])[0] == 400
    assert call(app, "POST", "/api/plugins/convert/convert", "text")[0] == 400


def test_convert_action_via_route(app):
    setup_proj(app)
    s, _, b = call(app, "POST", "/api/plugins/convert/convert",
                   {"project": "Sach", "files": ["c1.md"],
                    "side": "results", "target": "txt"})
    assert s == 200
    assert json.loads(b)["converted"] == [{"old": "c1.md", "new": "c1.txt"}]
    s, _, b = call(app, "POST", "/api/plugins/convert/convert",
                   {"project": "Sach", "files": ["c1.txt"],
                    "side": "results", "target": "txt"})
    assert s == 200  # lỗi per-file nằm trong errors, không phải 400 cả request
    assert "đã đúng định dạng" in json.loads(b)["errors"]["c1.txt"]
    assert call(app, "POST", "/api/plugins/khongco/convert", {"project": "Sach"})[0] == 404


def test_disabled_plugin_action_404(app):
    setup_proj(app)
    call(app, "PUT", "/api/plugins/convert", {"enabled": False})
    s, _, _ = call(app, "POST", "/api/plugins/convert/convert",
                   {"project": "Sach", "files": [], "target": "txt"})
    assert s == 404  # hot-toggle: tắt là 404 ngay, không restart
    call(app, "PUT", "/api/plugins/convert", {"enabled": True})


def test_split_action_via_route(app):
    setup_proj(app)
    s, _, b = call(app, "POST", "/api/plugins/splitmerge/split",
                   {"project": "Sach", "files": ["c1.md"],
                    "side": "results", "max_chars": 5})
    assert s == 200
    d = json.loads(b)
    assert d["split"][0]["old"] == "c1.md"
    assert len(d["split"][0]["new"]) >= 2  # "# Một\nNội dung." (16 chars) chia nhỏ
    s, _, b = call(app, "POST", "/api/plugins/splitmerge/split",
                   {"project": "Sach", "files": ["c1.md"], "max_chars": "x"})
    assert s == 400


def test_merge_action_via_route(app):
    setup_proj(app)
    req = urllib.request.Request(
        app + "/api/projects/Sach/upload?side=results&filename=c2.md",
        data="# Hai".encode(), method="POST")
    with urllib.request.urlopen(req):
        pass
    s, _, b = call(app, "POST", "/api/plugins/splitmerge/merge",
                   {"project": "Sach", "files": ["c2.md", "c1.md"],
                    "side": "results", "order": "select"})
    assert s == 200
    assert json.loads(b)["merged"] == "c2_gop.md"  # giữ thứ tự đã chọn


def test_epub_uses_project_meta_when_title_empty(app, tmp_path):
    assert call(app, "POST", "/api/projects",
                {"slug": "Sach2", "title": "Truyện Meta", "author": "TG Meta"})[0] == 200
    req = urllib.request.Request(
        app + "/api/projects/Sach2/upload?side=results&filename=c1.md",
        data="# Một".encode(), method="POST")
    with urllib.request.urlopen(req):
        pass
    s, _, b = call(app, "POST", "/api/plugins/epub/build",
                   {"project": "Sach2", "title": "", "author": ""})
    assert s == 200
    import zipfile
    epub = tmp_path / "workspace" / "projects" / "Sach2" / "assets" / "Sach2.epub"
    opf = zipfile.ZipFile(epub).read("OEBPS/content.opf").decode("utf-8")
    assert "<dc:title>Truyện Meta</dc:title>" in opf  # meta DB, không phải slug
    assert "<dc:creator>TG Meta</dc:creator>" in opf


def test_epub_build_download_traversal(app):
    setup_proj(app)
    s, _, b = call(app, "POST", "/api/plugins/epub/build", {"project": "Sach"})
    d = json.loads(b)
    assert s == 200 and d["chapters"] == 1 and d["path"] == "assets/Sach.epub"
    fname = d["path"].split("/")[-1]
    s, h, b = call(app, "GET", f"/api/plugins/epub/download?project=Sach&file={fname}")
    assert s == 200 and h.get("Content-Type") == "application/epub+zip"
    assert b[:2] == b"PK"
    assert call(app, "GET", "/api/plugins/epub/download?project=Sach&file=../x.epub")[0] == 400
    assert call(app, "GET", "/api/plugins/epub/download?project=Sach&file=a.txt")[0] == 400
    call(app, "PUT", "/api/plugins/epub", {"enabled": False})
    assert call(app, "GET",
                f"/api/plugins/epub/download?project=Sach&file={fname}")[0] == 404
    call(app, "PUT", "/api/plugins/epub", {"enabled": True})


def test_plugin_action_logged_and_cleared(app):
    # fixture đã dồn log_db về tmp logs.db — test này chỉ assert hành vi API
    setup_proj(app)
    s, _, b = call(app, "POST", "/api/plugins/splitmerge/split",
                   {"project": "Sach", "files": ["c1.md"],
                    "side": "results", "max_chars": 5})
    assert s == 200
    s, _, b = call(app, "GET", "/api/history?limit=5")
    d = json.loads(b)
    assert s == 200 and any("splitmerge/split" in e["label"] for e in d["events"])
    assert d["events"][0]["project"] == "Sach"
    s, _, b = call(app, "DELETE", "/api/history", {"all": True})
    assert json.loads(b)["deleted_count"] >= 1
    assert json.loads(call(app, "GET", "/api/history?limit=5")[2])["events"] == []


def test_download_filename_quoted(app, tmp_path):
    setup_proj(app)
    tricky = 'q"x.epub'
    (tmp_path / "workspace" / "projects" / "Sach" / "assets" / tricky).write_bytes(b"PK-fake")
    import urllib.parse
    s, h, _ = call(app, "GET", "/api/plugins/epub/download?project=Sach&file=" +
                   urllib.parse.quote(tricky, safe=""))
    assert s == 200
    disp = h.get("Content-Disposition", "")
    assert "%22" in disp and '"q"' not in disp  # quote " trong header
