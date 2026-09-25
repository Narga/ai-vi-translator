"""Log vận hành tối thiểu cho single-user local (D1, D2).

1 bảng `events`, 1 dòng = 1 action đã kết thúc (D3). Không log HTTP access (D4),
không level lúc ghi — lọc ở client (D5), không mask key (D6, manifesto §7).
Xóa là bỏ (D8).
"""
from __future__ import annotations

import datetime
import logging
import sqlite3
from pathlib import Path

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOG_DB_PATH = PROJECT_ROOT / "workspace" / "logs.db"  # private nhờ .gitignore `workspace/`
MAX_EVENTS = 1000  # lưới an toàn (~vài trăm KB); dọn tay là chính (view Nhật ký riêng).
MAX_ERROR_CHARS = 500

# Không index phụ: `id INTEGER PRIMARY KEY` đã là rowid alias,
# `ORDER BY id DESC LIMIT` dùng thẳng PK — index riêng chỉ tốn chỗ trong DB lập ra để tiết kiệm chỗ.
_SCHEMA = """
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, kind TEXT NOT NULL,
  project_slug TEXT DEFAULT '', label TEXT NOT NULL,
  status TEXT NOT NULL,
  error TEXT DEFAULT ''
);
"""
# kind hiện luôn là 'tool' (D9: AI nằm ở runs, gộp hiển thị ở client).
# Giữ cột (1 từ/dòng) để shape 2 nguồn đồng nhất ở JS, không lọc server theo kind.


def _connect(db_path: Path = LOG_DB_PATH) -> sqlite3.Connection:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA busy_timeout=5000;")  # như app_db: chờ thay vì ném lock; WAL hoãn
    con.executescript(_SCHEMA)
    con.commit()
    return con


def log_event(kind: str, label: str, status: str, project_slug: str = "",
              error: str = "", db_path: Path = LOG_DB_PATH) -> None:
    """Ghi 1 dòng log. Không bao giờ raise — log hỏng không được làm fail action chính."""
    try:
        con = _connect(db_path)
        try:
            now = datetime.datetime.now().isoformat(timespec="seconds")
            con.execute(
                "INSERT INTO events(ts, kind, project_slug, label, status, error)"
                " VALUES (?,?,?,?,?,?)",
                (now, kind, project_slug, label, status, str(error)[:MAX_ERROR_CHARS]),
            )
            con.execute(
                "DELETE FROM events WHERE id <= "
                f"(SELECT MAX(id)-{MAX_EVENTS} FROM events)"
            )
            con.commit()
        finally:
            con.close()
    except Exception:
        # sqlite3.Error (lock/corrupt) + OSError (quyền đĩa/workspace read-only):
        # mất 1 dòng log thì thôi, action chính không được chết theo.
        logger.warning("Cannot write event log %s/%s", kind, label, exc_info=True)


def query_events(limit: int = 1000,
                 db_path: Path = LOG_DB_PATH) -> list[dict]:
    """Chỉ nhận limit (D5: mọi filter ở client để áp dụng đồng đều cho runs+events).

    Trần 1000 = đúng cap MAX_EVENTS: client lọc/hiển thị trên toàn bộ tập log
    hiện có, không lọt log cũ.
    """
    limit = max(1, min(int(limit or 1000), 1000))
    if not Path(db_path).is_file():
        return []  # chưa từng log → không tạo file rác chỉ vì 1 request đọc
    con = _connect(db_path)
    try:
        rows = con.execute(
            "SELECT ts, kind, project_slug, label, status, error FROM events"
            " ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    finally:
        con.close()
    return [{"ts": r[0], "kind": r[1], "project": r[2], "label": r[3],
             "status": r[4], "error": r[5] or ""} for r in rows]


def clear_events(before_days: int = 0, all_: bool = False, project: str = "",
                 db_path: Path = LOG_DB_PATH) -> int:
    """Xóa là bỏ (D8). Trả về số dòng đã xóa; có xóa thì VACUUM để file nhỏ lại (D1)."""
    if not Path(db_path).is_file():
        return 0  # chưa từng log → không tạo file rác chỉ vì 1 request xóa
    con = _connect(db_path)
    try:
        if project:
            # Dọn khi project rời hệ thống (xóa/archive/sync khởi động).
            cur = con.execute("DELETE FROM events WHERE project_slug=?", (project,))
        elif all_:
            cur = con.execute("DELETE FROM events")
        elif before_days > 0:
            cutoff = (datetime.datetime.now()
                      - datetime.timedelta(days=before_days)).isoformat(timespec="seconds")
            cur = con.execute("DELETE FROM events WHERE ts < ?", (cutoff,))
        else:
            return 0
        deleted = cur.rowcount or 0
        con.commit()
        if deleted:
            con.execute("VACUUM")  # ngoài transaction (đã commit) — thu hồi freelist pages
        return deleted
    finally:
        con.close()
