"""Test Task 0: require_project_dir — luồng đọc không tạo project ma."""

import io
import json
import threading
import urllib.request
import zipfile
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
    monkeypatch.setattr(server, "clear_events", lambda *a, **k: 0)  # _delete_project_rows không chạm logs.db thật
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
    rows = {r[0]: r[1] for r in fh.scan_project_files("sach", 16000)}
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


def _save_raw(app, slug, fname, content, side="results"):
    s, _, _ = call(app, "POST", "/api/save",
                   {"project": slug, "file": fname, "content": content, "side": side})
    assert s == 200


def _import_multipart(app, zip_bytes, fname="sach.zip", policy="cancel", slug=None):
    boundary = "----PlanTestBoundary123"
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"policy\"\r\n\r\n{policy}\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{fname}\"\r\n"
            f"Content-Type: application/zip\r\n\r\n").encode() + zip_bytes + \
        f"\r\n--{boundary}--\r\n".encode()
    if slug:
        body = body.replace(f"--{boundary}--".encode(),
                            (f"--{boundary}\r\nContent-Disposition: form-data; name=\"slug\"\r\n\r\n"
                             f"{slug}\r\n--{boundary}--\r\n").encode())
    req = urllib.request.Request(app + "/api/projects/import", data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_manifest_failure_blocks_db_commit(app, tmp_path, monkeypatch):
    import sqlite3
    import core.file_handler as fhmod

    def boom(self, *a, **k):
        raise OSError("disk đầy (giả lập)")

    monkeypatch.setattr(fhmod.SafeFileHandler, "write_project_manifest", boom)
    s, _, b = call(app, "POST", "/api/projects", {"slug": "Sach", "title": "T"})
    assert s == 500 and "manifest" in json.loads(b)["error"]
    from core.app_db import get_db as real_get_db
    con = real_get_db(tmp_path / "app.db")
    rows = con.execute("SELECT slug FROM projects WHERE slug='Sach'").fetchall()
    con.close()
    assert rows == []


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


def test_export_import_via_routes(app, tmp_path):
    assert call(app, "POST", "/api/projects", {"slug": "Sach", "title": "T"})[0] == 200
    _upload_raw(app, "Sach", "sources", "c1.md", "nguồn")
    _save_raw(app, "Sach", "c1.md", "dịch tay")
    s, h, zb = call(app, "GET", "/api/projects/Sach/export")
    assert s == 200 and h.get("Content-Type") == "application/zip"
    assert "attachment" in h.get("Content-Disposition", "")
    import io
    import zipfile as _zf
    zf = _zf.ZipFile(io.BytesIO(zb))
    assert "project.json" in zf.namelist() and "results/c1.md" in zf.namelist()
    assert zf.read("results/c1.md").decode("utf-8") == "dịch tay"
    assert call(app, "DELETE", "/api/projects/Sach")[0] == 200
    s, d = _import_multipart(app, zb, policy="cancel")
    assert s == 200 and d["slug"] == "Sach"
    assert "c1.md" in json.loads(call(app, "GET", "/api/projects/Sach/files")[2])["results"]
    projs = json.loads(call(app, "GET", "/api/projects")[2])["projects"]
    assert [p for p in projs if p["slug"] == "Sach"][0]["title"] == "T"
    projs = json.loads(call(app, "GET", "/api/projects")[2])["projects"]
    assert [p for p in projs if p["slug"] == "Sach"][0]["title"] == "T"


def test_import_missing_db_rebuilds_index(app, tmp_path):
    assert call(app, "POST", "/api/projects", {"slug": "Sach", "title": "T"})[0] == 200
    _upload_raw(app, "Sach", "sources", "c1.md", "nguồn")
    s, _, zb = call(app, "GET", "/api/projects/Sach/export")
    assert s == 200
    (tmp_path / "app.db").unlink()  # mất DB hoàn toàn
    import shutil
    shutil.rmtree(tmp_path / "workspace" / "projects")  # mất cả thư mục (máy mới)
    s, d = _import_multipart(app, zb, policy="cancel")
    assert s == 200
    projs = json.loads(call(app, "GET", "/api/projects")[2])["projects"]
    assert [p for p in projs if p["slug"] == "Sach"][0]["title"] == "T"


def test_archive_auto_unique_and_cleans_rows(app, tmp_path):
    import sqlite3
    assert call(app, "POST", "/api/projects", {"slug": "Sach", "title": "T"})[0] == 200
    _upload_raw(app, "Sach", "sources", "c1.md", "x")
    s, _, b = call(app, "POST", "/api/projects/Sach/archive", {})
    d = json.loads(b)
    assert s == 200 and d["archive_file"] == "Sach.zip" and d["path"] == "archive/Sach.zip"
    assert not (tmp_path / "workspace" / "projects" / "Sach").exists()
    con = sqlite3.connect(tmp_path / "app.db")
    assert con.execute("SELECT slug FROM projects WHERE slug='Sach'").fetchall() == []
    con.close()
    # archive dọn luôn runs của project (không để mồ côi hiện "—")
    assert call(app, "POST", "/api/projects", {"slug": "Sach3"})[0] == 200
    _upload_raw(app, "Sach3", "sources", "c9.md", "z")
    con = sqlite3.connect(tmp_path / "app.db")
    fid = con.execute("SELECT id FROM files WHERE project_slug='Sach3'").fetchone()[0]
    con.execute("INSERT INTO runs(provider, model, started_at, finished_at, status, file_id)"
                " VALUES ('g','m','t','t','ok',?)", (fid,))
    con.commit()
    con.close()
    assert call(app, "POST", "/api/projects/Sach3/archive", {})[0] == 200
    con = sqlite3.connect(tmp_path / "app.db")
    assert con.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0
    con.close()
    assert call(app, "POST", "/api/projects", {"slug": "Sach"})[0] == 200
    _upload_raw(app, "Sach", "sources", "c2.md", "y")
    s, _, b = call(app, "POST", "/api/projects/Sach/archive", {})
    d2 = json.loads(b)
    assert s == 200 and d2["archive_file"] != "Sach.zip"  # auto-unique, không đè
    assert (tmp_path / "workspace" / "archive" / "Sach.zip").is_file()


def test_import_conflict_cancel_409_then_replace(app, tmp_path):
    assert call(app, "POST", "/api/projects", {"slug": "Sach"})[0] == 200
    _upload_raw(app, "Sach", "sources", "cu.md", "cũ")
    s, _, zb = call(app, "GET", "/api/projects/Sach/export")
    assert s == 200
    s, d = _import_multipart(app, zb, policy="cancel")
    assert s == 409  # trùng slug, không rename/replace
    s, d = _import_multipart(app, zb, policy="replace")
    assert s == 200 and d["slug"] == "Sach"


def test_safe_extract_rejects_symlink_absolute_dup(tmp_path):
    import stat
    import zipfile
    from core.file_handler import safe_extract_zip
    dest = tmp_path / "proj"
    dest.mkdir()
    cases = {
        "link.zip": ["evil-link"],
        "abs.zip": ["/abs.txt", "C:/win.txt"],
        "dup.zip": ["a.md", "a.md"],
    }
    for zname, names in cases.items():
        zp = tmp_path / zname
        with zipfile.ZipFile(zp, "w") as z:
            for n in names:
                zi = zipfile.ZipInfo(n)
                if n == "evil-link":
                    zi.external_attr = (stat.S_IFLNK | 0o777) << 16
                    zi.create_system = 3
                z.writestr(zi, "x")
        with pytest.raises(ValueError, match="không an toàn|trùng tên"):
            safe_extract_zip(zp, dest)
    assert list(dest.iterdir()) == []  # fail-fast: chưa ghi gì


def test_package_export_import_roundtrip_across_workspaces(tmp_path):
    from core.file_handler import SafeFileHandler
    fh1 = SafeFileHandler(tmp_path / "ws1")
    p1 = fh1.get_project_dir("sach")
    (p1 / "sources" / "c1.md").write_text("nguồn", encoding="utf-8")
    (p1 / "results" / "c1.md").write_text("dịch tay sửa", encoding="utf-8")
    fh1.write_project_manifest("sach", title="Truyện", author="TG", description="Mô tả")
    n, skipped = fh1.build_project_zip("sach", tmp_path / "sach.zip")
    assert n > 0 and (tmp_path / "sach.zip").is_file()
    import shutil
    shutil.rmtree(tmp_path / "ws1")  # mất máy cũ hoàn toàn (kể cả app.db)
    fh2 = SafeFileHandler(tmp_path / "ws2")
    slug, meta, rows = fh2.import_package(tmp_path / "sach.zip", policy="cancel", max_chars=16000)
    assert slug == "sach" and meta["title"] == "Truyện"
    p2 = fh2.base_dir / "projects" / "sach"
    assert (p2 / "results" / "c1.md").read_text(encoding="utf-8") == "dịch tay sửa"
    assert (p2 / "project.json").is_file()
    assert {r[0] for r in rows} == {"c1.md"}


def test_import_conflict_policies(tmp_path):
    import json
    import zipfile
    from core.file_handler import SafeFileHandler
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("sach")
    (pdir / "sources" / "cu.md").write_text("cũ", encoding="utf-8")
    zp = tmp_path / "new.zip"
    with zipfile.ZipFile(zp, "w") as z:
        z.writestr("project.json", json.dumps({"format_version": 1, "slug": "sach",
            "title": "Mới", "author": "", "description": "",
            "created_at": "", "updated_at": ""}))
        z.writestr("sources/moi.md", "mới")
    with pytest.raises(FileExistsError):
        fh.import_package(zp, policy="cancel", max_chars=16000)
    assert (pdir / "sources" / "cu.md").is_file()  # cancel không đụng đích
    slug, _, _ = fh.import_package(zp, policy="rename", max_chars=16000)
    assert slug != "sach" and (fh.base_dir / "projects" / slug / "sources" / "moi.md").is_file()
    assert json.loads((fh.base_dir / "projects" / slug / "project.json").read_text())["slug"] == slug
    slug2, meta2, _ = fh.import_package(zp, policy="replace", max_chars=16000)
    assert slug2 == "sach" and meta2["title"] == "Mới"
    assert not (fh.base_dir / "projects" / "sach" / "sources" / "cu.md").exists()


def test_import_rejects_traversal_and_keeps_originals(tmp_path):
    import zipfile
    from core.file_handler import SafeFileHandler
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("sach")
    (pdir / "sources" / "cu.md").write_text("cũ", encoding="utf-8")
    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("project.json", '{"format_version": 1, "slug": "sach"}')
        z.writestr("../../poc.txt", "x")
    with pytest.raises(ValueError, match="không an toàn"):
        fh.import_package(evil, policy="replace", max_chars=16000)
    assert (pdir / "sources" / "cu.md").read_text(encoding="utf-8") == "cũ"
    assert not (tmp_path / "poc.txt").exists()
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("project.json", '{"format_version": 1, "slug": "sach"}')
        z.writestr("sources/ok.md", "ok")
    bad.write_bytes(bad.read_bytes()[:20])  # cắt cụt → hỏng giữa chừng
    with pytest.raises(Exception):
        fh.import_package(bad, policy="replace", max_chars=16000)
    assert (pdir / "sources" / "cu.md").is_file()


def test_build_skips_symlinks_and_dotfiles(tmp_path):
    from core.file_handler import SafeFileHandler
    import zipfile
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("sach")
    (pdir / "sources" / "c1.md").write_text("x", encoding="utf-8")
    outside = tmp_path / "secret.txt"
    outside.write_text("BÍ MẬT NGOÀI PROJECT", encoding="utf-8")
    (pdir / "assets" / "link").symlink_to(outside)
    (pdir / "sources" / ".DS_Store").write_text("rác", encoding="utf-8")
    fh.write_project_manifest("sach")
    n, skipped = fh.build_project_zip("sach", tmp_path / "sach.zip")
    names = zipfile.ZipFile(tmp_path / "sach.zip").namelist()
    assert "sources/c1.md" in names and "project.json" in names
    assert not any("link" in x or "DS_Store" in x for x in names)
    for x in names:
        assert "BÍ MẬT" not in zipfile.ZipFile(tmp_path / "sach.zip").read(x).decode("utf-8", "replace")


def test_archive_repo_crud_and_restore_is_import(app, tmp_path):
    assert call(app, "POST", "/api/projects", {"slug": "Sach", "title": "T"})[0] == 200
    _upload_raw(app, "Sach", "sources", "c1.md", "x")
    s, _, b = call(app, "POST", "/api/projects/Sach/archive", {})
    assert s == 200 and json.loads(b)["archive_file"] == "Sach.zip"
    s, _, b = call(app, "GET", "/api/archives")
    items = json.loads(b)["archives"]
    assert s == 200 and len(items) == 1 and items[0]["filename"] == "Sach.zip"
    assert items[0]["size"] > 0 and items[0]["mtime"] > 0
    s, h, zb = call(app, "GET", "/api/archives/download?file=Sach.zip")
    assert s == 200 and zb[:2] == b"PK"
    assert call(app, "GET", "/api/archives/download?file=../x.zip")[0] == 400
    s, _, b = call(app, "POST", "/api/archives/restore", {"filename": "Sach.zip"})
    d = json.loads(b)
    assert s == 200 and d["slug"] == "Sach"  # restore = import, đủ metadata
    projs = json.loads(call(app, "GET", "/api/projects")[2])["projects"]
    assert [p for p in projs if p["slug"] == "Sach"][0]["title"] == "T"
    assert "c1.md" in json.loads(call(app, "GET", "/api/projects/Sach/files")[2])["sources"]
    assert (tmp_path / "workspace" / "archive" / "Sach.zip").is_file()  # giữ zip sau restore
    s, _, _ = call(app, "POST", "/api/archives/restore", {"filename": "Sach.zip"})
    assert s == 409  # slug đã tồn tại
    assert call(app, "DELETE", "/api/archives?filename=Sach.zip")[0] == 200
    assert json.loads(call(app, "GET", "/api/archives")[2])["archives"] == []
    assert call(app, "DELETE", "/api/archives?filename=Sach.zip")[0] == 404


def test_download_unicode_filename_intact(app, tmp_path):
    """Hồi quy Corrupted Content: slug tiếng Việt trong header latin-1 làm cụt response."""
    import urllib.parse
    import zipfile
    slug = "Truyện_Kiều"
    assert call(app, "POST", "/api/projects", {"slug": slug})[0] == 200
    eslug = urllib.parse.quote(slug, safe="")
    req = urllib.request.Request(
        f"{app}/api/projects/{eslug}/upload?side=sources&filename=c1.md",
        data="x".encode(), method="POST")
    with urllib.request.urlopen(req):
        pass
    s, h, zb = call(app, "GET", f"/api/projects/{eslug}/export")
    assert s == 200  # trước fix: UnicodeEncodeError cụt response giữa chừng
    disp = h.get("Content-Disposition", "")
    assert 'filename="Truyen_Kieu.zip"' in disp  # ASCII fallback đề dấu
    assert "filename*=UTF-8''Truy%E1%BB%87n_Ki%E1%BB%81u.zip" in disp
    assert [x for x in zipfile.ZipFile(io.BytesIO(zb)).namelist()
            if x == "sources/c1.md"]
