"""Test Phase 2 server: workspace/db tạm, AI client giả. Không gọi mạng thật."""

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import main as server
from core.app_db import get_db as real_get_db
from core.file_handler import SafeFileHandler as RealHandler
from core.provider_manager import AIProviderManager as RealMgr


class FakeClient:
    def __init__(self, *a, **k):
        pass

    async def translate_chunk(self, prompt: str, on_attempt=None, abort=None) -> str:
        if on_attempt:
            on_attempt(1, 0)
        return "DỊCH:" + prompt[:20]


@pytest.fixture()
def app(tmp_path, monkeypatch):
    from core.config import CONFIG_FILE
    snapshot = CONFIG_FILE.read_bytes() if CONFIG_FILE.exists() else None
    ws = tmp_path / "workspace"
    monkeypatch.setattr(server, "SafeFileHandler", lambda: RealHandler(ws))
    monkeypatch.setattr(server, "get_db", lambda: real_get_db(tmp_path / "app.db"))
    import core.app_db as app_db_mod
    monkeypatch.setattr(app_db_mod, "get_db", lambda db_path=None: real_get_db(tmp_path / "app.db"))
    monkeypatch.setattr(server, "log_run", lambda *a, **k: None)
    monkeypatch.setattr(server, "clear_events", lambda *a, **k: 0)  # _delete_project_rows không chạm logs.db thật
    monkeypatch.setattr(server, "build_client", FakeClient)
    monkeypatch.setattr(server, "AIProviderManager", lambda: RealMgr(tmp_path / "pconfig"))
    RealMgr(tmp_path / "pconfig").update_provider_keys_and_model(
        "gemini-default", api_keys=["DUMMY"], selected_model="gemini-test-1")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    if snapshot is not None:  # PUT /settings ghi config thật → hoàn nguyên
        CONFIG_FILE.write_bytes(snapshot)


def call(base, method, path, body=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_health(app):
    s, b = call(app, "GET", "/api/health")
    d = json.loads(b)
    assert s == 200 and d["ok"] is True and d["version"] == "3.7.0"  # lệch version = server cũ
    assert "started_at" in d  # đổi sau restart -> phát hiện tiến trình cũ


def test_restart_args_absolute():
    import os
    import sys

    args = server._restart_args()
    assert args[0] == (sys.executable or "python3")
    assert os.path.isabs(args[1])  # chốt bài học uv run: không argv tương đối


def test_project_flow_and_chunks(app):
    assert call(app, "POST", "/api/projects", {"slug": "Kiem_Hiep"})[0] == 200
    s, b = call(app, "GET", "/api/projects")
    assert "Kiem_Hiep" in b.decode()
    # upload raw body
    req = urllib.request.Request(app + "/api/projects/Kiem_Hiep/upload?filename=ch01.md",
                                 data="Đoạn 1.\n\nĐoạn 2.".encode(), method="POST")
    with urllib.request.urlopen(req) as r:
        assert json.loads(r.read())["chars"] == 16
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/files")
    assert "ch01.md" in b.decode()
    s, b = call(app, "GET", "/api/chunks?project=Kiem_Hiep&file=ch01.md")
    assert json.loads(b)["chunks"][0]["chars"] == 16


def _seed(app):
    call(app, "POST", "/api/projects", {"slug": "Kiem_Hiep"})
    req = urllib.request.Request(app + "/api/projects/Kiem_Hiep/upload?filename=ch01.md",
                                 data="Đoạn 1.\n\nĐoạn 2.".encode(), method="POST")
    urllib.request.urlopen(req).read()


def test_prompts_and_translate_sse(app):
    _seed(app)
    s, b = call(app, "GET", "/api/prompts")
    assert "default_translation.txt" in b.decode()
    s, b = call(app, "POST", "/api/translate",
                {"project": "Kiem_Hiep", "file": "ch01.md",
                 "provider_id": "gemini-default", "prompt": "default_translation.txt"})
    assert s == 200
    txt = b.decode()
    assert "event: chunk" in txt and "DỊCH:" in txt and "event: done" in txt
    # save
    s, _ = call(app, "POST", "/api/save",
                {"project": "Kiem_Hiep", "file": "ch01.md", "content": "bản dịch xong"})
    assert s == 200


def test_file_delete_rename_and_project_delete(app):
    _seed(app)
    req = urllib.request.Request(app + "/api/projects/Kiem_Hiep/upload?filename=ch02.md",
                                 data="Nội dung 2.".encode(), method="POST")
    urllib.request.urlopen(req).read()
    # rename ok
    s, b = call(app, "POST", "/api/projects/Kiem_Hiep/rename", {"old": "ch02.md", "new": "ch02b.md"})
    assert s == 200 and json.loads(b)["filename"] == "ch02b.md"
    # rename ext lạ cho phép (không gate ext); traversal vẫn chặn
    s, b = call(app, "POST", "/api/projects/Kiem_Hiep/rename", {"old": "ch02b.md", "new": "x.exe"})
    assert s == 200 and json.loads(b)["filename"] == "x.exe"
    s, _ = call(app, "POST", "/api/projects/Kiem_Hiep/rename", {"old": "x.exe", "new": "../evil.md"})
    assert s in (400, 404)
    # rename trùng -> _conflict tự động, không 400, không đè
    s, b = call(app, "POST", "/api/projects/Kiem_Hiep/rename", {"old": "x.exe", "new": "ch01.md"})
    assert s == 200 and json.loads(b)["filename"] == "ch01_conflict.md"
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/files")
    assert "ch01.md" in b.decode() and "ch01_conflict.md" in b.decode()
    # delete file
    s, _ = call(app, "DELETE", "/api/projects/Kiem_Hiep/files?filename=ch01_conflict.md")
    assert s == 200
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/files")
    assert "ch02b" not in b.decode() and "ch01.md" in b.decode()
    s, _ = call(app, "DELETE", "/api/projects/Kiem_Hiep/files?filename=khongco.md")
    assert s == 404
    s, _ = call(app, "DELETE", "/api/projects/Kiem_Hiep/files?filename=../evil.md")
    assert s in (400, 404)
    # delete project
    s, _ = call(app, "DELETE", "/api/projects/Kiem_Hiep")
    assert s == 200
    s, b = call(app, "GET", "/api/projects")
    assert "Kiem_Hiep" not in b.decode()
    s, _ = call(app, "DELETE", "/api/projects/KhongCo")
    assert s == 404


def test_file_delete_side(app):
    _seed(app)
    s, _ = call(app, "POST", "/api/save",
                {"project": "Kiem_Hiep", "file": "ch01.md", "content": "bản dịch"})
    assert s == 200
    # xóa 1 bên sources -> results còn nguyên
    s, _ = call(app, "DELETE", "/api/projects/Kiem_Hiep/files?filename=ch01.md&side=sources")
    assert s == 200
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/files")
    d = json.loads(b)
    assert "ch01.md" not in d["sources"] and "ch01.md" in d["results"]
    # side lạ -> 400
    s, _ = call(app, "DELETE", "/api/projects/Kiem_Hiep/files?filename=ch01.md&side=evil")
    assert s == 400
    # không side = cả cặp (tương thích cũ)
    s, _ = call(app, "DELETE", "/api/projects/Kiem_Hiep/files?filename=ch01.md")
    assert s == 200
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/files")
    d = json.loads(b)
    assert "ch01.md" not in d["sources"] and "ch01.md" not in d["results"]
    # bên chỉ định không còn file -> 404
    s, _ = call(app, "DELETE", "/api/projects/Kiem_Hiep/files?filename=ch01.md&side=sources")
    assert s == 404


def test_rename_side(app):
    _seed(app)
    s, _ = call(app, "POST", "/api/save",
                {"project": "Kiem_Hiep", "file": "ch01.md", "content": "bản dịch"})
    assert s == 200
    # đổi 1 bên sources -> results giữ tên cũ
    s, b = call(app, "POST", "/api/projects/Kiem_Hiep/rename",
                {"old": "ch01.md", "new": "ch01s.md", "side": "sources"})
    assert s == 200
    assert json.loads(b)["renames"] == [{"side": "sources", "old": "ch01.md", "new": "ch01s.md"}]
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/files")
    d = json.loads(b)
    assert "ch01s.md" in d["sources"] and "ch01.md" in d["results"]
    # side lạ -> 400
    s, _ = call(app, "POST", "/api/projects/Kiem_Hiep/rename",
                {"old": "ch01s.md", "new": "x.md", "side": "evil"})
    assert s == 400
    # không side = cả cặp (tương thích cũ)
    req = urllib.request.Request(app + "/api/projects/Kiem_Hiep/upload?filename=ch02.md&side=sources",
                                 data="N2.".encode(), method="POST")
    urllib.request.urlopen(req).read()
    s, _ = call(app, "POST", "/api/save",
                {"project": "Kiem_Hiep", "file": "ch02.md", "content": "d2"})
    assert s == 200
    s, b = call(app, "POST", "/api/projects/Kiem_Hiep/rename",
                {"old": "ch02.md", "new": "ch02b.md"})
    assert s == 200
    assert sorted(x["side"] for x in json.loads(b)["renames"]) == ["results", "sources"]
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/files")
    d = json.loads(b)
    assert "ch02b.md" in d["sources"] and "ch02b.md" in d["results"]
    assert "ch02.md" not in d["sources"] + d["results"]


def test_view_file_sides(app):
    _seed(app)
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=ch01.md&side=sources")
    assert s == 200 and "Đoạn 1" in json.loads(b)["content"]
    s, _ = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=ch01.md&side=results")
    assert s == 404  # chưa dịch
    s, _ = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=../evil&side=sources")
    assert s in (400, 404)
    s, _ = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=ch01.md&side=other")
    assert s == 400


def test_path_traversal_blocked(app):
    s, b = call(app, "GET", "/api/chunks?project=X&file=../evil")
    assert s in (400, 404)


def test_provider_endpoints_masked_and_save(app):
    s, b = call(app, "GET", "/api/settings/providers")
    data = json.loads(b)
    assert data["active_id"] == "gemini-default"
    assert data["providers"][0]["api_keys"] == ["DUMMY"]  # single-user: full key
    # save đổi model + active
    s, _ = call(app, "POST", "/api/settings/save",
                {"provider_id": "gemini-default", "selected_model": "gemini-new-1"})
    assert s == 200
    s, b = call(app, "GET", "/api/settings/providers")
    assert json.loads(b)["providers"][0]["default_model"] == "gemini-new-1"
    # namespace validation: gpt-* vào gemini bị từ chối
    s, b = call(app, "POST", "/api/settings/save",
                {"provider_id": "gemini-default", "selected_model": "gpt-4o"})
    assert s == 400
    # api_keys sai kiểu -> 400 (không 500/disconnect)
    s, b = call(app, "POST", "/api/settings/save",
                {"provider_id": "gemini-default", "api_keys": "không phải list"})
    assert s == 400


def test_provider_crud_and_model_info(app):
    s, b = call(app, "POST", "/api/settings/providers",
                {"name": "Groq", "type": "openai", "base_url": "https://api.groq.com/openai/v1"})
    assert s == 200 and json.loads(b)["id"] == "groq"
    s, b = call(app, "GET", "/api/settings/model-info?provider_id=groq&model=qwen-x")
    assert s == 200 and "console.groq.com" in json.loads(b)["docs_url"]
    s, _ = call(app, "DELETE", "/api/settings/providers/groq")
    assert s == 200
    s, _ = call(app, "DELETE", "/api/settings/providers/gemini-default")
    assert s == 400  # active không xóa được


def test_prefs_extended(app):
    s, _ = call(app, "PUT", "/api/settings",
                {"max_chunk_chars": 8000, "api_delay_seconds": 0.5, "timeout_seconds": 60})
    assert s == 200
    s, b = call(app, "GET", "/api/settings")
    d = json.loads(b)
    assert (d["max_chunk_chars"], d["api_delay_seconds"], d["timeout_seconds"]) == (8000, 0.5, 60)
    assert "OFF" in d["thinking_levels"]


def test_merge_translate(app, monkeypatch):
    import main as server

    class MarkerFakeClient(FakeClient):
        async def translate_chunk(self, prompt: str, on_attempt=None, abort=None) -> str:
            if on_attempt:
                on_attempt(1, 0)
            # AI giữ marker của từng file để split_output tách chính xác
            return ("===== FILE: ch01.md =====\nDỊCH: một\n\n"
                    "===== FILE: ch02.md =====\nDỊCH: hai")

    monkeypatch.setattr(server, "build_client", MarkerFakeClient)
    _seed(app)
    req = urllib.request.Request(app + "/api/projects/Kiem_Hiep/upload?filename=ch02.md",
                                 data="Nội dung hai.".encode(), method="POST")
    urllib.request.urlopen(req).read()
    s, b = call(app, "POST", "/api/translate/merge",
                {"project": "Kiem_Hiep", "files": ["ch01.md", "ch02.md"],
                 "provider_id": "gemini-default", "prompt": "default_translation.txt"})
    assert s == 200
    txt = b.decode()
    assert "event: chunk" in txt and "event: done" in txt
    # 1 chunk gộp trải cả 2 file: chunk event liệt kê cả 2
    assert txt.count('"files": ["ch01.md", "ch02.md"]') >= 1
    # split-back: file có marker được lưu riêng vào results/
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=ch01.md&side=results")
    assert s == 200 and "DỊCH:" in json.loads(b)["content"]
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/files")
    d = json.loads(b)
    assert "ch01.md" in d["results"] and "ch02.md" in d["results"]
    assert '"file": "ch01.md"' in txt and '"file": "ch02.md"' in txt  # done liệt kê từng file
    # lỗi: rỗng / thiếu file
    s, _ = call(app, "POST", "/api/translate/merge",
                {"project": "Kiem_Hiep", "files": [], "provider_id": "gemini-default"})
    assert s == 400
    s, _ = call(app, "POST", "/api/translate/merge",
                {"project": "Kiem_Hiep", "files": ["khongco.md"], "provider_id": "gemini-default"})
    assert s == 404


def test_find_replace_scope(app):
    _seed(app)
    req = urllib.request.Request(app + "/api/projects/Kiem_Hiep/upload?filename=ch02.md",
                                 data="Đoạn 1 và đoạn 2.".encode(), method="POST")
    urllib.request.urlopen(req).read()
    s, b = call(app, "POST", "/api/find-replace",
                {"project": "Kiem_Hiep", "side": "sources", "pattern": "đoạn",
                 "repl": "PHẦN", "regex": False, "case": False})
    d = json.loads(b)
    assert s == 200 and d["total"] == 4 and set(d["files"]) == {"ch01.md", "ch02.md"}
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=ch02.md&side=sources")
    assert "PHẦN 1 và PHẦN 2" in json.loads(b)["content"]
    # regex lỗi / thiếu mẫu / side lạ
    s, _ = call(app, "POST", "/api/find-replace",
                {"project": "Kiem_Hiep", "side": "sources", "pattern": "(a", "repl": "x", "regex": True})
    assert s == 400
    s, _ = call(app, "POST", "/api/find-replace",
                {"project": "Kiem_Hiep", "side": "sources", "pattern": "", "repl": "x"})
    assert s == 400
    s, _ = call(app, "POST", "/api/find-replace",
                {"project": "../evil", "side": "sources", "pattern": "a", "repl": "x"})
    assert s == 400


def test_static_mime(app, tmp_path):
    import urllib.request
    import main as server

    css = server.WEB_DIR / "css" / "app.css"
    assert css.exists(), "web/css/app.css chưa được tách"
    with urllib.request.urlopen(app + "/css/app.css") as r:
        assert r.status == 200 and "text/css" in r.headers.get("Content-Type", "")
    with urllib.request.urlopen(app + "/js/app.js") as r:
        assert r.status == 200 and "javascript" in r.headers.get("Content-Type", "")
    with urllib.request.urlopen(app + "/vendor/marked.min.js") as r:
        assert r.status == 200 and "javascript" in r.headers.get("Content-Type", "")
    s, _ = call(app, "GET", "/css/../main.py")
    assert s == 404  # traversal vẫn chặn


def test_prompt_rename_delete_backup(app):
    s, _ = call(app, "PUT", "/api/prompts/tmp_x.txt", {"content": "nội dung X"})
    assert s == 200
    s, b = call(app, "POST", "/api/prompts/rename", {"old": "tmp_x.txt", "new": "tmp_y.txt"})
    assert s == 200 and json.loads(b)["filename"] == "tmp_y.txt"
    s, _ = call(app, "POST", "/api/prompts/rename", {"old": "tmp_y.txt", "new": "x.md"})
    assert s == 400
    s, _ = call(app, "POST", "/api/prompts/rename",
                {"old": "tmp_y.txt", "new": "default_translation.txt"})
    assert s == 400  # trùng tên
    s, _ = call(app, "DELETE", "/api/prompts/tmp_y.txt")
    assert s == 200
    s, _ = call(app, "DELETE", "/api/prompts/tmp_y.txt")
    assert s == 404
    # backup vào dự án
    _seed(app)
    s, b = call(app, "POST", "/api/projects/Kiem_Hiep/prompt-backup",
                {"name": "default_translation.txt"})
    assert s == 200 and json.loads(b)["path"] == "assets/prompts/default_translation.txt"
    s, _ = call(app, "POST", "/api/projects/Kiem_Hiep/prompt-backup", {"name": "khongco.txt"})
    assert s == 404
    s, _ = call(app, "POST", "/api/projects/../evil/prompt-backup", {"name": "default_translation.txt"})
    assert s in (400, 404)
    call(app, "DELETE", "/api/prompts/tmp_x.txt")  # dọn dù test giữa chừng có lỗi
    call(app, "DELETE", "/api/prompts/tmp_y.txt")


def test_project_archive(app, tmp_path, monkeypatch):
    import zipfile
    import main as server
    from core.file_handler import SafeFileHandler as RealHandler

    ws = tmp_path / "workspace"
    monkeypatch.setattr(server, "SafeFileHandler", lambda: RealHandler(ws))
    _seed(app)  # seed SAU patch để project nằm trong ws riêng của test này
    s, b = call(app, "POST", "/api/projects/Kiem_Hiep/archive")
    assert s == 200 and json.loads(b)["path"] == "archive/Kiem_Hiep.zip"
    assert zipfile.is_zipfile(ws / "archive" / "Kiem_Hiep.zip")
    assert not (ws / "projects" / "Kiem_Hiep").exists()
    s, b = call(app, "GET", "/api/projects")
    assert "Kiem_Hiep" not in b.decode()
    s, _ = call(app, "POST", "/api/projects/KhongCo/archive")
    assert s == 404


def test_translate_cancel_idle(app):
    s, b = call(app, "POST", "/api/translate/cancel")
    assert s == 200 and json.loads(b) == {"ok": True, "cancelled": False}  # không phiên nào chạy


def test_history(app, tmp_path, monkeypatch):
    import main as server
    from core.app_db import get_db as real_get_db, log_run as real_log_run

    db = tmp_path / "h.db"  # db riêng: fixture đang no-op log_run
    monkeypatch.setattr(server, "get_db", lambda: real_get_db(db))
    monkeypatch.setattr(server, "log_run",
                         lambda *a, **k: real_log_run(*a, **{**k, "db_path": db}))
    _seed(app)
    s, _ = call(app, "POST", "/api/translate",
                {"project": "Kiem_Hiep", "file": "ch01.md",
                 "provider_id": "gemini-default", "prompt": "default_translation.txt"})
    assert s == 200
    s, b = call(app, "GET", "/api/history?limit=5")
    d = json.loads(b)
    assert s == 200 and d["runs"]
    assert d["runs"][0]["project"] == "Kiem_Hiep" and d["runs"][0]["file"] == "ch01.md"
    assert d["runs"][0]["status"] == "ok"


def test_project_delete_clears_runs(app, tmp_path, monkeypatch):
    import main as server
    from core.app_db import get_db as real_get_db, log_run as real_log_run

    db = tmp_path / "app.db"  # cùng file fixture đang dùng
    monkeypatch.setattr(server, "log_run",
                         lambda *a, **k: real_log_run(*a, **{**k, "db_path": db}))
    _seed(app)
    s, _ = call(app, "POST", "/api/translate",
                {"project": "Kiem_Hiep", "file": "ch01.md",
                 "provider_id": "gemini-default", "prompt": "default_translation.txt"})
    assert s == 200
    con = real_get_db(db)
    assert con.execute("SELECT COUNT(*) FROM runs").fetchone()[0] >= 1
    con.close()
    s, _ = call(app, "DELETE", "/api/projects/Kiem_Hiep")
    assert s == 200
    con = real_get_db(db)
    assert con.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM files").fetchone()[0] == 0
    con.close()


def test_upload_conflict_and_binary(app):
    _seed(app)  # ch01.md đã có
    up = lambda fn, data: urllib.request.Request(
        app + "/api/projects/Kiem_Hiep/upload?filename=" + fn, data=data, method="POST")
    # trùng tên -> _conflict, không đè
    urllib.request.urlopen(up("ch01.md", "MỚI".encode())).read()
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=ch01.md&side=sources")
    assert "Đoạn 1" in json.loads(b)["content"]  # gốc nguyên
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=ch01_conflict.md&side=sources")
    assert "MỚI" in json.loads(b)["content"]
    # non-text nguyên bit (byte roundtrip đã test ở test_fileops; API check danh sách)
    blob = bytes(range(256))
    urllib.request.urlopen(up("b.dat", blob)).read()
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/files")
    assert "b.dat" in b.decode()
    # tên rỗng / side lạ / traversal
    s, _ = call(app, "POST", "/api/projects/Kiem_Hiep/upload?filename=")
    assert s == 400
    s, _ = call(app, "POST", "/api/projects/Kiem_Hiep/upload?filename=a.md&side=other")
    assert s == 400


def test_rename_batch(app):
    _seed(app)
    for fn, tx in (("raw_1.md", "một"), ("raw_2.md", "hai"), ("raw_3.md", "ba")):
        req = urllib.request.Request(
            app + "/api/projects/Kiem_Hiep/upload?filename=" + fn, data=tx.encode(), method="POST")
        urllib.request.urlopen(req).read()
    s, b = call(app, "POST", "/api/projects/Kiem_Hiep/rename-batch",
                {"side": "sources", "pattern": "Chuong{N}.md", "start": 1,
                 "zeropad": 2, "old_names": ["raw_1.md", "raw_2.md", "raw_3.md"]})
    d = json.loads(b)
    assert s == 200 and d["renamed"] == 3
    assert [r["new"] for r in d["results"]] == ["Chuong01.md", "Chuong02.md", "Chuong03.md"]
    # conflict 1 file không chặn file khác
    s, b = call(app, "POST", "/api/projects/Kiem_Hiep/rename-batch",
                {"side": "sources", "pattern": "Chuong{N}.md", "start": 1,
                 "zeropad": 2, "old_names": ["Chuong01.md", "Chuong02.md"]})
    d = json.loads(b)
    assert s == 200 and d["renamed"] == 0
    assert all(not r["ok"] and r["error"] for r in d["results"])
    # thiếu {N} / rỗng / traversal entry
    s, _ = call(app, "POST", "/api/projects/Kiem_Hiep/rename-batch",
                {"side": "sources", "pattern": "Chuong.md", "start": 1,
                 "zeropad": 2, "old_names": ["Chuong01.md"]})
    assert s == 400
    s, _ = call(app, "POST", "/api/projects/Kiem_Hiep/rename-batch",
                {"side": "sources", "pattern": "{N}.md", "start": 1,
                 "zeropad": 2, "old_names": []})
    assert s == 400
    s, b = call(app, "POST", "/api/projects/Kiem_Hiep/rename-batch",
                {"side": "sources", "pattern": "{N}.md", "start": 5,
                 "zeropad": 2, "old_names": ["../evil.md", "Chuong03.md"]})
    d = json.loads(b)
    assert s == 200 and d["renamed"] == 1
    assert d["results"][0]["ok"] is False and d["results"][1]["new"] == "06.md"


def test_find_replace_hardening(app):
    _seed(app)
    req = urllib.request.Request(app + "/api/projects/Kiem_Hiep/upload?filename=b.dat",
                                 data=bytes(range(256)), method="POST")
    urllib.request.urlopen(req).read()
    s, b = call(app, "POST", "/api/find-replace",
                {"project": "Kiem_Hiep", "side": "sources", "pattern": "o",
                 "repl": "0", "regex": False})
    d = json.loads(b)
    assert s == 200 and "b.dat" not in d["files"] and "b.dat" in d["skipped"]
    # write-error 1 file không lan (giả lập atomic_write_text raise đúng file đó)
    import main as server
    real_write = server.atomic_write_text
    server.atomic_write_text = lambda p, c, **k: (_ for _ in ()).throw(OSError("đĩa lỗi")) \
        if str(p).endswith("ch01.md") else real_write(p, c, **k)
    try:
        s, b = call(app, "POST", "/api/find-replace",
                    {"project": "Kiem_Hiep", "side": "sources", "pattern": "1",
                     "repl": "1", "regex": False})
        d = json.loads(b)
        assert s == 200 and "ch01.md" in d["errors"] and d["total"] >= 0
    finally:
        server.atomic_write_text = real_write


def test_default_prompt_protected_and_prefs(app):
    s, b = call(app, "GET", "/api/settings")
    assert json.loads(b)["default_prompt"] == "default_translation.txt"
    s, _ = call(app, "PUT", "/api/settings", {"default_prompt": "x"})  # xấu -> giữ cũ
    assert s == 200
    s, b = call(app, "GET", "/api/settings")
    assert json.loads(b)["default_prompt"] == "default_translation.txt"
    s, _ = call(app, "PUT", "/api/settings", {"default_prompt": "custom_x.txt"})
    assert s == 200
    from core.config import CONFIG_FILE
    stored = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))["default_prompt"]
    assert stored == "custom_x.txt"  # đã lưu dù file chưa tồn tại
    s, b = call(app, "GET", "/api/settings")
    d = json.loads(b)
    assert d["default_prompt"] == "default_translation.txt"  # fallback vì file chưa tồn tại
    assert d["default_prompt_missing"] is True
    # prompt mặc định bất khả xóa/đổi tên (dù file chưa tồn tại, guard chạy trước)
    s, _ = call(app, "DELETE", "/api/prompts/custom_x.txt")
    assert s == 400
    s, _ = call(app, "PUT", "/api/prompts/prot.txt", {"content": "P"})
    assert s == 200
    s, _ = call(app, "PUT", "/api/settings", {"default_prompt": "prot.txt"})
    assert s == 200
    s, _ = call(app, "DELETE", "/api/prompts/prot.txt")
    assert s == 400
    s, _ = call(app, "POST", "/api/prompts/rename", {"old": "prot.txt", "new": "prot2.txt"})
    assert s == 400
    call(app, "PUT", "/api/settings", {"default_prompt": "default_translation.txt"})
    call(app, "DELETE", "/api/prompts/prot.txt")


def test_concurrency_lock_scope(app, monkeypatch):
    import asyncio
    import threading
    import time
    import main as server

    _seed(app)
    req = urllib.request.Request(app + "/api/projects/Kiem_Hiep/upload?filename=other.md",
                                 data="khác".encode(), method="POST")
    urllib.request.urlopen(req).read()
    call(app, "POST", "/api/projects", {"slug": "Khac"})

    class SlowClient:
        def __init__(self, *a, **k):
            pass

        async def translate_chunk(self, prompt, on_attempt=None, abort=None):
            await asyncio.sleep(3)
            return "XONG"

    monkeypatch.setattr(server, "build_client", SlowClient)
    errs = {}

    def run_tl():
        try:
            call(app, "POST", "/api/translate",
                 {"project": "Kiem_Hiep", "file": "ch01.md",
                  "provider_id": "gemini-default", "prompt": "default_translation.txt"})
        except Exception as e:  # SSE đọc tới cancel -> error event, không exception HTTP
            errs["tl"] = str(e)

    t = threading.Thread(target=run_tl, daemon=True)
    t.start()
    time.sleep(1.0)  # phiên treo đang giữ lock
    try:
        s, _ = call(app, "DELETE", "/api/projects/Kiem_Hiep/files?filename=ch01.md")
        file_running = s
        s, _ = call(app, "DELETE", "/api/projects/Kiem_Hiep/files?filename=other.md")
        file_other = s
        s, _ = call(app, "DELETE", "/api/projects/Khac")
        proj_other = s
        s, _ = call(app, "DELETE", "/api/projects/Kiem_Hiep")
        proj_running = s
        s, _ = call(app, "POST", "/api/translate/cancel")
        assert s == 200
    finally:
        t.join(timeout=10)
    assert file_running == 409, "file đang dịch phải 409"
    assert file_other == 200, "file khác cùng project được phép"
    assert proj_other == 200, "project khác được phép"
    assert proj_running == 409, "project đang dịch phải 409"


def test_project_create_info_and_cards(app):
    import urllib.parse
    s, b = call(app, "POST", "/api/projects",
                {"title": "Truyện Kiếm Hiệp", "author": "Tác Giả", "description": "Mô tả"})
    assert s == 200
    slug = json.loads(b)["slug"]
    assert slug == "truyen_kiem_hiep"  # slug không dấu
    eslug = urllib.parse.quote(slug, safe="")
    s, b = call(app, "POST", "/api/projects",
                {"title": "Truyện Kiếm Hiệp", "author": "X", "description": ""})
    assert s == 200 and json.loads(b)["slug"] == "truyen_kiem_hiep_2"  # trùng tên -> suffix số
    s, b = call(app, "GET", f"/api/projects/{eslug}/info")
    d = json.loads(b)
    assert s == 200 and d["title"] == "Truyện Kiếm Hiệp" and d["author"] == "Tác Giả"
    s, b = call(app, "PUT", f"/api/projects/{eslug}/info",
                {"title": "Tên Mới", "author": "A2", "description": "D2"})
    assert s == 200
    new_slug = json.loads(b)["slug"]
    assert new_slug == "ten_moi"  # đổi tên sách = đổi slug thư mục
    s, b = call(app, "GET", "/api/projects")
    ps = {p["slug"]: p for p in json.loads(b)["projects"]}
    assert slug not in ps and ps[new_slug]["title"] == "Tên Mới" and ps[new_slug]["done"] == 0
    assert set(("slug", "title", "author", "description", "sources", "results", "done")) \
        <= set(ps[new_slug])
    s, b = call(app, "GET", f"/api/projects/{urllib.parse.quote(new_slug, safe='')}/info")
    assert s == 200 and json.loads(b)["title"] == "Tên Mới"
    s, _ = call(app, "PUT", "/api/projects/../evil/info", {"title": "x"})
    assert s in (400, 404)


def test_translate_single_saves_results(app):
    import main as server
    _seed(app)
    s, b = call(app, "POST", "/api/translate",
                {"project": "Kiem_Hiep", "file": "ch01.md",
                 "provider_id": "gemini-default", "prompt": "default_translation.txt"})
    assert s == 200 and "event: done" in b.decode()
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=ch01.md&side=results")
    assert s == 200 and "DỊCH:" in json.loads(b)["content"]  # file thật tồn tại, đủ nội dung
    con = server.get_db()
    row = con.execute("SELECT status FROM files WHERE project_slug=? AND filename=?",
                      ("Kiem_Hiep", "ch01.md")).fetchone()
    con.close()
    assert row[0] == "done"  # không còn "translating"


def test_cancel_between_delay_no_output(app, monkeypatch):
    import asyncio
    import threading
    import time
    import main as server

    _seed(app)

    class SlowClient:
        def __init__(self, *a, **k):
            pass

        async def translate_chunk(self, prompt, on_attempt=None, abort=None):
            for _ in range(100):  # giả lập request dài, kiểm tra abort như _post_or_abort
                if abort is not None and abort.is_set():
                    from core.errors import TranslateCancelled
                    raise TranslateCancelled("Đã hủy")
                await asyncio.sleep(0.1)
            return "XONG"

    monkeypatch.setattr(server, "build_client", SlowClient)
    done = {}

    def run_tl():
        s, b = call(app, "POST", "/api/translate",
                    {"project": "Kiem_Hiep", "file": "ch01.md",
                     "provider_id": "gemini-default", "prompt": "default_translation.txt"})
        done["body"] = b.decode()

    t = threading.Thread(target=run_tl, daemon=True)
    t.start()
    time.sleep(1.0)  # request đang bay -> cancel cắt giữa chừng
    s, _ = call(app, "POST", "/api/translate/cancel")
    assert s == 200
    t.join(timeout=15)
    assert "cancelled" in done.get("body", "")
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=ch01.md&side=results")
    assert s == 404  # hủy trước khi ghi -> không file dở dang
    s, _ = call(app, "GET", "/api/health")  # lock đã thả
    assert s == 200


def test_profiles_endpoint_removed(app):
    s, b = call(app, "GET", "/api/profiles")
    assert s == 404  # profile dropdown đã gỡ theo yêu cầu user


def test_done_carries_warnings(app):
    _seed(app)
    s, b = call(app, "POST", "/api/translate",
                {"project": "Kiem_Hiep", "file": "ch01.md",
                 "provider_id": "gemini-default", "prompt": "default_translation.txt"})
    assert s == 200
    body = b.decode()
    assert '"warnings"' in body  # done kèm cảnh báo heuristic (kể cả rỗng)


def test_batch_sequential_stops_at_failed_file(app, monkeypatch):
    """Task E lớp 1: API từng file — file1 ok+save, file2 lỗi, file3 nguyên trạng.
    Khóa hành vi server; logic skip của JS do test_batch_skip.mjs + manual cover."""
    import main as server

    for f in ("a.md", "b.md", "c.md"):
        req = urllib.request.Request(
            app + f"/api/projects/Kiem_Hiep/upload?filename={f}",
            data=f"Nội dung {f}.".encode(), method="POST")
        urllib.request.urlopen(req).read()
    body = {"project": "Kiem_Hiep", "provider_id": "gemini-default",
            "prompt": "default_translation.txt"}
    # file1: dịch (server đã persist) + lưu đè nội dung kiểm tra (vai trò Lưu tay sau done)
    s, b = call(app, "POST", "/api/translate", dict(body, file="a.md"))
    assert s == 200 and "event: done" in b.decode()
    s, _ = call(app, "POST", "/api/save",
                {"project": "Kiem_Hiep", "file": "a.md", "content": "DỊCH a"})
    assert s == 200
    # file2: AI sập giữa chừng
    class BoomClient:
        def __init__(self, *a, **k):
            pass

        async def translate_chunk(self, prompt, on_attempt=None, abort=None):
            raise RuntimeError("AI sập giữa chừng")

    monkeypatch.setattr(server, "build_client", BoomClient)
    s, b = call(app, "POST", "/api/translate", dict(body, file="b.md"))
    assert s == 200 and "event: error" in b.decode()
    # file2 không file dở, file1 còn nguyên, file3 chưa đụng
    s, _ = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=b.md&side=results")
    assert s == 404
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=a.md&side=results")
    assert s == 200 and "DỊCH a" in json.loads(b)["content"]
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=c.md&side=sources")
    assert s == 200
    s, _ = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=c.md&side=results")
    assert s == 404


def test_save_side_sources_and_results(app):
    _seed(app)
    # mặc định (không side) → results, tương thích cũ
    s, b = call(app, "POST", "/api/save",
                {"project": "Kiem_Hiep", "file": "ch01.md", "content": "bản dịch"})
    assert s == 200 and json.loads(b)["path"] == "results/ch01.md"
    # lưu nguồn → sources/, status new (nguồn sửa thì cần dịch lại)
    s, b = call(app, "POST", "/api/save",
                {"project": "Kiem_Hiep", "file": "ch01.md", "side": "sources",
                 "content": "nguồn đã sửa"})
    assert s == 200 and json.loads(b)["path"] == "sources/ch01.md"
    s, b = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=ch01.md&side=sources")
    assert s == 200 and "nguồn đã sửa" in json.loads(b)["content"]
    import main as server
    con = server.get_db()
    row = con.execute("SELECT status FROM files WHERE project_slug=? AND filename=?",
                      ("Kiem_Hiep", "ch01.md")).fetchone()
    con.close()
    assert row[0] == "new"
    # side lạ + traversal vẫn chặn
    s, _ = call(app, "POST", "/api/save",
                {"project": "Kiem_Hiep", "file": "ch01.md", "side": "other", "content": "x"})
    assert s == 400
    s, _ = call(app, "POST", "/api/save",
                {"project": "Kiem_Hiep", "file": "../evil.md", "side": "sources", "content": "x"})
    assert s == 400


def _sse_events(body):
    import re
    return re.findall(r"event: (\w+)", body.decode())


def test_sse_event_order_progress_chunk_done(app):
    _seed(app)
    s, b = call(app, "POST", "/api/translate",
                {"project": "Kiem_Hiep", "file": "ch01.md",
                 "provider_id": "gemini-default", "prompt": "default_translation.txt"})
    assert s == 200
    evs = _sse_events(b)
    assert evs[0] == "progress" and evs[-2] == "chunk" and evs[-1] == "done"
    assert "error" not in evs  # progress* -> chunk* -> done, không lẫn error


def test_error_releases_lock_and_no_partial(app, monkeypatch):
    import main as server
    _seed(app)

    class BoomClient:
        def __init__(self, *a, **k):
            pass

        async def translate_chunk(self, prompt, on_attempt=None, abort=None):
            raise RuntimeError("AI sập giữa chừng")

    monkeypatch.setattr(server, "build_client", BoomClient)
    body = {"project": "Kiem_Hiep", "file": "ch01.md",
            "provider_id": "gemini-default", "prompt": "default_translation.txt"}
    s, b = call(app, "POST", "/api/translate", body)
    assert s == 200 and "event: error" in b.decode()
    s, _ = call(app, "GET", "/api/projects/Kiem_Hiep/file?filename=ch01.md&side=results")
    assert s == 404  # lỗi -> không file dở dang
    monkeypatch.setattr(server, "build_client", FakeClient)
    s, b = call(app, "POST", "/api/translate", body)
    assert s == 200 and "event: done" in b.decode()  # lock đã thả, không 409


def test_single_persist_chunk_count_real(app):
    import main as server
    _seed(app)  # ch01.md 16 ký tự -> đúng 1 chunk
    s, b = call(app, "POST", "/api/translate",
                {"project": "Kiem_Hiep", "file": "ch01.md",
                 "provider_id": "gemini-default", "prompt": "default_translation.txt"})
    assert s == 200 and "event: done" in b.decode()
    con = server.get_db()
    row = con.execute("SELECT status, chunk_count FROM files WHERE project_slug=? AND filename=?",
                      ("Kiem_Hiep", "ch01.md")).fetchone()
    con.close()
    assert row[0] == "done" and row[1] == 1  # chunk_count thật, không 0 (hồi quy /api/save thừa)


def test_translate_rejects_bad_utf8(app):
    req = urllib.request.Request(app + "/api/projects/Kiem_Hiep/upload?filename=xau.md",
                                 data=b"\xff\xfe\x80nhi phan", method="POST")
    urllib.request.urlopen(req).read()
    s, b = call(app, "POST", "/api/translate",
                {"project": "Kiem_Hiep", "file": "xau.md",
                 "provider_id": "gemini-default", "prompt": "default_translation.txt"})
    assert s == 404 and "UTF-8" in b.decode()  # strict: từ chối sớm (contract đọc-lỗi -> 404 giữ nguyên), message cứu dữ liệu ổn định


def test_translate_prepare_oserror_releases_lock(app, monkeypatch):
    import main as server
    _seed(app)

    def boom(*a, **k):
        raise OSError("đĩa lỗi")

    monkeypatch.setattr(server.svc, "prepare_single", boom)
    body = {"project": "Kiem_Hiep", "file": "ch01.md",
            "provider_id": "gemini-default", "prompt": "default_translation.txt"}
    for _ in range(2):  # lần 2 không được 409: lock đã thả dù prepare lỗi
        s, _ = call(app, "POST", "/api/translate", body)
        assert s == 400
