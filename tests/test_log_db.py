"""Log tool vòng đời ngắn trong logs.db riêng (không chạm app.db)."""
from core.log_db import clear_events, log_event, query_events


def test_write_and_query(tmp_path):
    db = tmp_path / "logs.db"
    log_event("tool", "splitmerge/split: ch01.txt", "ok", "kiem_lai", db_path=db)
    log_event("tool", "epub/build: all", "error", "kiem_lai", "disk full", db_path=db)
    rows = query_events(db_path=db)
    assert [r["status"] for r in rows] == ["error", "ok"]  # mới nhất trước
    assert rows[1]["project"] == "kiem_lai" and rows[0]["error"] == "disk full"


def test_prune_keeps_cap(tmp_path, monkeypatch):
    import core.log_db as m
    db = tmp_path / "logs.db"
    monkeypatch.setattr(m, "MAX_EVENTS", 10)  # cap thật 1000: test với cap nhỏ cho nhanh
    for i in range(13):
        m.log_event("tool", f"act: f{i:02d}.txt", "ok", "P", db_path=db)
    rows = m.query_events(limit=500, db_path=db)
    assert len(rows) == 10
    assert rows[0]["label"].endswith("f12.txt")  # dòng mới nhất còn
    assert not any("f00.txt" in r["label"] or "f01.txt" in r["label"]
                   or "f02.txt" in r["label"] for r in rows)  # 3 dòng đầu đã bị prune


def test_clear_project_and_vacuum_shrinks(tmp_path):
    db = tmp_path / "logs.db"
    for i in range(30):
        log_event("tool", f"act: f{i}.txt", "ok", "A", db_path=db)
    for i in range(20):
        log_event("tool", f"act: g{i}.txt", "ok", "B", "e" * 400, db_path=db)
    big = db.stat().st_size
    assert clear_events(project="B", db_path=db) == 20
    assert {r["project"] for r in query_events(limit=500, db_path=db)} == {"A"}
    assert clear_events(all_=True, db_path=db) == 30
    assert query_events(db_path=db) == []
    assert db.stat().st_size < big  # VACUUM thu hồi thật (D1/D8)


def test_log_never_raises(tmp_path, monkeypatch):
    # default argument db_path được bind lúc def → patch LOG_DB_PATH vô tác dụng;
    # phải truyền db_path tường minh vào đường lỗi.
    import core.log_db as m
    blocker = tmp_path / "blocked"
    blocker.write_text("tôi là file, không phải thư mục")
    m.log_event("tool", "x", "ok", db_path=blocker / "logs.db")  # mkdir → OSError, nuốt, không raise
    monkeypatch.setattr(m.sqlite3, "connect",
                        lambda *a, **k: (_ for _ in ()).throw(m.sqlite3.OperationalError("corrupt")))
    m.log_event("tool", "y", "error", "P", "boom", db_path=tmp_path / "ok.db")  # sqlite lỗi → vẫn không raise
