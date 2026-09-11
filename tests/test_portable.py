"""Test Task 0: require_project_dir — luồng đọc không tạo project ma."""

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


def test_require_dir_never_creates(tmp_path):
    from core.file_handler import SafeFileHandler
    fh = SafeFileHandler(tmp_path / "ws")
    with pytest.raises(FileNotFoundError):
        fh.require_project_dir("khongco")
    assert not (tmp_path / "ws" / "projects" / "khongco").exists()


def test_read_routes_do_not_create_ghost(app, tmp_path):
    for method, path in [("GET", "/api/projects/Ma/files"),
                         ("GET", "/api/projects/Ma/file?filename=a.md&side=sources"),
                         ("GET", "/api/projects/Ma/info")]:
        assert call(app, method, path)[0] in (400, 404)
    assert not (tmp_path / "workspace" / "projects" / "Ma").exists()


def test_manifest_write_read_roundtrip(tmp_path):
    from core.file_handler import SafeFileHandler
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("sach")
    fh.write_project_manifest("sach", title="Truyện", author="TG", description="Mô tả")
    import json
    d = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
    assert d["format_version"] == 1 and d["slug"] == "sach"
    assert d["title"] == "Truyện" and "created_at" in d and "updated_at" in d
    full = fh.read_project_manifest(pdir)
    assert full["author"] == "TG" and full["slug"] == "sach"
    assert fh.project_meta(pdir) == {"title": "Truyện", "author": "TG", "description": "Mô tả"}


def test_manifest_invalid_falls_back(tmp_path):
    from core.file_handler import SafeFileHandler
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("sach")
    (pdir / "project.json").write_text("{{{", encoding="utf-8")
    assert fh.read_project_manifest(pdir) == {}
    (pdir / "project.json").write_text('{"format_version": 99, "title": 123}', encoding="utf-8")
    assert fh.read_project_manifest(pdir) == {}


def test_reindex_semantics_pair_only_results_binary(tmp_path):
    from core.file_handler import SafeFileHandler
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("sach")
    (pdir / "sources" / "cap.md").write_text("nguồn", encoding="utf-8")
    (pdir / "results" / "cap.md").write_text("dịch", encoding="utf-8")
    (pdir / "sources" / "moi.md").write_text("mới", encoding="utf-8")
    (pdir / "results" / "le.md").write_text("lẻ", encoding="utf-8")
    (pdir / "sources" / "anh.png").write_bytes(b"\x89PNG-binary")
    rows = {r[0]: r[1] for r in fh.scan_project_files("sach")}
    assert rows == {"cap.md": "done", "moi.md": "new", "le.md": "done"}
    assert "anh.png" not in rows


def test_copied_dir_with_renamed_folder_uses_dirname(tmp_path):
    import json
    import shutil
    from core.file_handler import SafeFileHandler
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("goc")
    (pdir / "sources" / "c1.md").write_text("x", encoding="utf-8")
    fh.write_project_manifest("goc", title="T")
    shutil.copytree(pdir, fh.base_dir / "projects" / "doi_ten")
    import main as server
    from core.app_db import get_db as real_get_db
    con = real_get_db(tmp_path / "app.db")
    try:
        server.ensure_portable_projects(fh, con)
    finally:
        con.close()
    assert (fh.base_dir / "projects" / "doi_ten" / "project.json").exists()
    assert json.loads((fh.base_dir / "projects" / "doi_ten" / "project.json").read_text())["slug"] == "doi_ten"


def _upload_raw(app, slug, side, fname, text):
    req = urllib.request.Request(
        f"{app}/api/projects/{slug}/upload?side={side}&filename={fname}",
        data=text.encode(), method="POST")
    with urllib.request.urlopen(req):
        pass


def test_list_prefers_manifest_over_db(app, tmp_path):
    assert call(app, "POST", "/api/projects", {"slug": "Sach", "title": "DB"})[0] == 200
    (tmp_path / "workspace" / "projects" / "Sach" / "project.json").write_text(json.dumps(
        {"format_version": 1, "slug": "Sach", "title": "Dia", "author": "",
         "description": "", "created_at": "", "updated_at": ""}), encoding="utf-8")
    projs = json.loads(call(app, "GET", "/api/projects")[2])["projects"]
    assert [p for p in projs if p["slug"] == "Sach"][0]["title"] == "Dia"


def test_reindex_endpoint_rebuilds_rows(app, tmp_path):
    import sqlite3
    assert call(app, "POST", "/api/projects", {"slug": "Sach"})[0] == 200
    _upload_raw(app, "Sach", "sources", "c1.md", "nguồn")
    _upload_raw(app, "Sach", "results", "c1.md", "dịch")
    db = tmp_path / "app.db"
    con = sqlite3.connect(db)
    con.execute("DELETE FROM files")
    con.commit()
    con.close()
    s, _, b = call(app, "POST", "/api/projects/Sach/reindex")
    assert s == 200 and json.loads(b)["files"] == 1
    rows = sqlite3.connect(db).execute(
        "SELECT status FROM files WHERE project_slug='Sach'").fetchall()
    assert rows == [("done",)]
