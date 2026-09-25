# Log tối thiểu: events trong `logs.db` riêng + bảng Lịch sử + nút Copy — Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sau F5 vẫn xem được tool/AI nào vừa chạy trên file nào, lỗi gì; kèm nút Copy để gửi lỗi; log nằm DB riêng, xóa là gọn.

**Architecture:** Module mới `core/log_db.py` ghi 1 dòng/action vào `workspace/logs.db` (SQLite stdlib, tách khỏi `app.db`); `GET /api/history` trả thêm `events` (chỉ `limit`, lọc ở client); `DELETE /api/history` dọn + `VACUUM`; tab Dự Án thêm bảng Lịch sử đọc-only + nút Copy từng dòng; xóa/archive project dọn luôn `runs` mồ côi trong `app.db`.

**Tech Stack:** stdlib `sqlite3` + vanilla JS hiện có. Không dependency mới, không migration framework.

---

## §0. TIÊU CHÍ QUYẾT ĐỊNH (đọc trước khi đụng code)

Mọi quyết định dưới đây đo bằng 2 câu trong `docs/00_PROJECT_MANIFESTO.md`: *"có giúp gửi chunk cho AI và nhận bản dịch về nhanh/nhẹ hơn?"* (§5 Litmus) và *"kẻ tấn công ở đâu, khi app không public?"* (§7). Log chỉ phục vụ 1 việc: **debug lỗi vừa gặp sau khi F5**.

| # | Quyết định | Vì sao (người đọc sau hiểu lý do, không đoán) |
|---|---|---|
| D1 | `logs.db` riêng, KHÔNG thêm bảng vào `app.db` | Log là dữ liệu vòng đời ngắn, xóa thường xuyên; `DELETE` liên tục gây phình file SQLite (freelist pages). DB riêng → `VACUUM` sau xóa thu hồi size ngay mà không khóa/chạm `projects/files/runs`. Đồng thời giữ nguyên contract manifesto "app.db 3 bảng" — không cần sửa §1/§6.3, chỉ thêm 1 dòng ghi chú file mới |
| D2 | KHÔNG file log text theo ngày/phiên | `logs.db` đã persist qua restart, đã private (`.gitignore:28` có sẵn `workspace/` → không cần sửa gitignore). File text thêm code rotation/prune/parse mà không cho lọc theo file/project/ngày rẻ như `WHERE` |
| D3 | Chỉ ghi khi action KẾT THÚC (`ok/partial/error/cancelled`), không persist trạng thái `running`/“chờ AI” | Dòng `running` + crash = dòng thối cần reconciler dọn — đúng complexity `LEASE_LOST`/worker-claim của dự án cũ user đã bỏ. Trạng thái đang-chạy ở `toolLog` + SSE hiện có là đủ; “sắp làm gì” = file user đã chọn trong UI |
| D4 | KHÔNG log HTTP access/polling | Nhiễu trong log cũ (`GET /api/tasks … 200` mỗi giây) sinh ra từ đây. Quy ước cứng: `log_event` chỉ gọi ở 2 điểm (Task 2 wrap POST plugin; Task 4 xóa theo project), không gắn middleware/handler GET |
| D5 | KHÔNG log-level lúc ghi, KHÔNG settings; lọc ở client, API chỉ `limit` (tối đa 1000) | Volume 1 user không cần suppression. Giảm nhiễu bằng filter client (`kind/status/q/day`) trên tập tải về — rẻ hơn toàn bộ §3 spec 23 và tránh tình trạng filter server chỉ đúng cho 1 trong 2 nguồn. Vì chỉ tải 1000 dòng/nguồn, UI phải ghi rõ đây là **lịch sử gần đây, không phải tìm kiếm toàn bộ**. Không lọc project tự động (vòng 4: đó là lý do bảng chỉ hiện 11 dòng — user tưởng mất log); project hiện trong từng dòng + tìm được bằng ô search |
| D6 | KHÔNG mask/redact key trong error | Manifesto §7.1 hiển thị FULL key, §7.3 cấm redact log nội bộ (đã chốt). Chống lộ = `.gitignore` + không paste log công cộng. Chỉ cắt error 500 ký tự + không bao giờ truyền content/prompt/response vào `log_event` |
| D7 | Nút Copy từng dòng (thay export file) | Nhu cầu thật: gửi 1 lỗi cho dev xem. Export `.json/.csv` (§5.2 spec 23) là báo cáo nhiều-user. Format copy: `[ts] kind project/label status` + dòng `error` |
| D8 | Xóa = bỏ hẳn (không giữ N dòng mới nhất), `VACUUM` sau xóa | User chốt: log hiếm dùng, không lưu trữ lâu. Giữ 10 dòng “mới nhất” (spec 23) chỉ thêm `WHERE id NOT IN` khó hiểu mà không ai đọc. `VACUUM` khi `deleted>0` để file `logs.db` nhỏ lại thật — đây là lý do tồn tại của D1 |
| D9 | Lịch sử AI (`runs`) giữ nguyên trong `app.db`, gộp hiển thị ở client | Không đụng SSE translate/merge (luồng nóng, đã có bug P0.1/P0.3a lịch sử — docs/17). Gộp 2 nguồn ở JS rẻ và an toàn hơn sửa 5 điểm `log_run` trong `main.py:174,1405-1509` |

---

## §1. HIỆN TRẠNG (điểm neo trong code)

- `core/app_db.py:15-63` — `get_db/log_run/file_id`, DB `workspace/app.db`, schema `core/schema.sql` (3 bảng). Task 4 không sửa `log_run`, chỉ thêm câu DELETE ở điểm xóa.
- `main.py:771-801` — `POST /api/plugins/<pid>/<act>`, dòng ghi log tương lai là `794: return self._json(fn(ctx, data))`. Fan-out per-file nằm ở frontend (`web/js/tools.js:211-231` bắn 1 POST/file) → backend ghi 1 dòng/POST là tự nhiên có log per-file, không cần vòng lặp.
- `main.py:445-460` — `GET /api/history` trả `{runs:[...]}` (JOIN runs+files, `limit` clamp 1..100). `data` ở route plugin đã validate là dict (`main.py:775-776`).
- `main.py:1258-1312` — `do_DELETE` tồn tại; các route generic đều prefix `/api/projects/*`, `/api/prompts/*` → block exact-match `u.path == "/api/history"` đặt đâu trong `do_DELETE` cũng an toàn (đã xác minh, không route nào nuốt).
- Frontend hiện **chưa có** bảng lịch sử (`web/` không chứa `pHist` hay fetch `/api/history`; code docs/19:690-706 chỉ là đề xuất). Tab Dự Án render ở `web/index.html:32` (`#pCards`); scripts load `defer` theo thứ tự, `init.js` cuối cùng (`index.html:262-273`) → file JS mới chèn trước dòng 273. Boot ở `web/js/init.js:1`, tab-click hook mẫu ở `init.js:3`. Test `test_no_dangling_dom_references` (`tests/test_frontend_hygiene.py:28-33`) bắt mọi `$('id')` phải tồn tại trong HTML → ID mới nào cũng phải thêm vào `index.html`.
- Test pattern: `tests/test_server.py:27-57` (fixture `app` + helper `call(base, method, path, body)` — hỗ trợ body cho mọi method, kể cả DELETE) và `test_history:325-342` (monkeypatch `get_db/log_run` sang db tạm).

---

## §2. THIẾT KẾ CHI TIẾT (mã nguồn đầy đủ)

### Task 0 — Cập nhật manifesto TRƯỚC mọi thay đổi hành vi (bước đầu tiên)

Rule READ-FIRST (`docs/00_PROJECT_MANIFESTO.md` §0): `workspace/logs.db` là path/file convention mới → tài liệu đi trước code, không phải “trước khi merge”.

- [ ] **Step 1:** thêm 1 dòng vào khối FILE & CẤU HÌNH (`00_PROJECT_MANIFESTO.md:43-44`):
```
  ├── workspace/logs.db (SQLite stdlib): 1 bảng events, log tool khi kết thúc action, xóa+VACUUM, KHÔNG checkpoint nội dung
```
- [ ] **Step 2:** commit riêng `git commit -m "docs: manifesto ghi nhận workspace/logs.db (log tool vòng đời ngắn)"` — commit docs đứng trước mọi commit code.

### Task 1 — `core/log_db.py` mới (DB log riêng)

**Files:** Create `core/log_db.py` · Test `tests/test_log_db.py` (mới)

Toàn bộ module (~80 dòng):

```python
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
    hiện có, không lọt log cũ."""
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
            # Dọn khi project rời hệ thống (Task 4 gọi).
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
```

Lưu ý race (ghi vào plan để người sau không “sửa” thừa): server là `ThreadingHTTPServer`, SQLite không WAL. Hai POST đồng thời → `database is locked` → `log_event` nuốt lỗi, mất 1 dòng log, action vẫn thành công. Không retry/lock — retry là complexity cho bệnh không ai gặp ở 1 user.

- [ ] **Step 1:** tạo `tests/test_log_db.py` (mã đầy đủ ở §3) → chạy, FAIL (`log_db` chưa tồn tại)
- [ ] **Step 2:** tạo `core/log_db.py` như trên → `python -m pytest tests/test_log_db.py -q` PASS
- [ ] **Step 3:** commit `git add core/log_db.py tests/test_log_db.py && git commit -m "feat: logs.db riêng + log_event/query/clear (cap 200, vacuum)"`

### Task 2 — `main.py`: ghi log plugin + đọc/xóa history

**Files:** Modify `main.py:23` (import), `:771-801` (wrap POST plugin), `:445-460` (GET history), `do_DELETE` (thêm block) · Test `tests/test_server.py`

**2a. Import** (thêm sau dòng `from core.app_db import ...` ở `main.py:23`):

```python
from core.log_db import log_event, query_events, clear_events
```

**2b. Wrap `POST /api/plugins/<pid>/<act>`** — thay đúng 1 dòng `main.py:794` (`return self._json(fn(ctx, data))`) thành:

```python
                try:
                    res = fn(ctx, data)
                except Exception as e:
                    files = data.get("files")
                    files = files if isinstance(files, list) else []
                    log_event("tool", _event_label(m, files), "error",
                              slug, str(e))  # D6: giữ nguyên chuỗi lỗi, không mask
                    raise  # ném lại để 3 except 404/400/500 bên dưới map status code như cũ
                files = data.get("files")
                files = files if isinstance(files, list) else []
                errs = (res.get("errors") or {}) if isinstance(res, dict) else {}
                log_event("tool", _event_label(m, files),
                          "ok" if not errs else "partial", slug,
                          "" if not errs else str(errs)[:500])
                return self._json(res)
```

Helper module-level (đặt ngay trên route plugin hoặc cạnh `_file_id`):

```python
def _event_label(m, files: list) -> str:
    base = f"{urllib.parse.unquote(m.group(1))}/{urllib.parse.unquote(m.group(2))}"
    if len(files) == 1:
        return f"{base}: {files[0]}"
    if len(files) > 1:
        return f"{base}: batch({len(files)})"  # chi tiết từng file đã có ở các POST per-file riêng
    return f"{base}: all"
```

Không đo `duration_ms` (đã cắt ở review vòng 0).

**2c. `GET /api/history`** — thay block `main.py:445-460`, giữ phần `runs` nguyên từng dòng, thêm `events`:

```python
        if u.path == "/api/history":
            try:
                limit = max(1, min(int(q.get("limit", ["1000"])[0]), 1000))
            except (ValueError, TypeError):
                limit = 1000
            con = get_db()
            rows = con.execute(
                "SELECT f.project_slug, f.filename, r.provider, r.model,"
                " r.status, r.error, r.started_at, r.finished_at"
                " FROM runs r LEFT JOIN files f ON r.file_id = f.id"
                " ORDER BY r.id DESC LIMIT ?", (limit,)).fetchall()
            con.close()
            try:  # logs.db hỏng/xóa → vẫn trả runs, không 500 cả endpoint
                events = query_events(limit=limit)
            except Exception:
                logger.warning("query events thất bại", exc_info=True)
                events = []
            return self._json({"runs": [
                {"project": r[0] or "—", "file": r[1] or "—", "provider": r[2],
                 "model": r[3], "status": r[4], "error": r[5] or "",
                 "started_at": r[6], "finished_at": r[7]} for r in rows],
                "events": events})
```

**`DELETE /api/history`** — chèn vào `do_DELETE`, sau block `/api/archives` (trước block generic `/api/projects/` cho gọn mắt; exact-match nên vị trí không ảnh hưởng routing):

```python
        if u.path == "/api/history":
            # Chỉ xóa tool events trong logs.db (D9: runs AI giữ lại, nhãn UI nói rõ).
            # Ngược với GET (suy thoái lặng lẽ vì history chỉ phụ cho page load),
            # DELETE là hành động explicit của user → lỗi phải hiện rõ, không nuốt.
            data = self._body_json() or {}
            try:
                if data.get("all") is True:
                    n = clear_events(all_=True)
                else:
                    try:
                        days = int(data.get("before_days", 7))
                    except (ValueError, TypeError):
                        days = 7
                    n = clear_events(before_days=max(1, days))
            except Exception as e:  # main.py không import sqlite3: bắt chung nhưng message giữ nguyên nhân gốc
                logger.warning("xóa events thất bại", exc_info=True)
                return self._err(f"Xóa log thất bại: {e}", 500)
            return self._json({"success": True, "deleted_count": n})
```

- [ ] **Step 1:** thêm test vào `tests/test_server.py` (mã ở §3) → FAIL
- [ ] **Step 2:** sửa `main.py` (2a–2c) → `python -m pytest tests/test_server.py tests/test_log_db.py -q` PASS. Lưu ý: patch `server.log_event/query_events/clear_events` (tên global đã import ở 2a — patch đúng 3 tên này là đủ, không cần patch thêm `LOG_DB_PATH`)
- [ ] **Step 3:** commit `git commit -m "feat: log plugin actions sang logs.db, history trả events, DELETE dọn+VACUUM"`

### Task 3 — Frontend: bảng Lịch sử + Copy + Xóa

**Files:** Modify `web/index.html` (card Lịch sử sau `#pCards` + 1 dòng `<script>`) · Create `web/js/history.js` · Modify `web/js/init.js:1,3` (hook) · Test `tests/test_frontend_hygiene.py`

**3a. `web/index.html`** — 3 thay đổi (chuyển tab generic ở `app.js:3-7` nên không cần JS chuyển view mới):

1. Sidebar, ngay trên nút Tài liệu (`index.html:17`):
```html
<button data-v="logs">🧾 <span class="lbl">Nhật Ký</span></button>
```
2. Xóa nút Công cụ trong Biên dịch (`index.html:87`, giữ nút Gửi AI): xóa
`<button class="btn" id="wToolBtn" onclick="goTools()" ...>🧰 Công cụ</button>` + xóa hàm `goTools()` chết (`tools.js:3-6`, chỉ còn mỗi nút này gọi) + sửa test `test_tools_wiring_and_safety:153,161` (assert vắng mặt thay vì có mặt).
3. Section view riêng đặt ngay trước `v-docs` + khung scroll `#histWrap` (CSS `app.css`, cạnh `#toolFileList:77`):
```html
<section id="v-logs" class="view">
<h2>Nhật ký</h2>
<p style="color:var(--text-muted)">Lịch sử chạy tool + AI (lưu DB, còn sau F5). Hiện tất cả dòng đã lưu — lọc để tìm, xóa tay để dọn.</p>
<div class="card"><h4>Lịch sử gần đây</h4>
<div class="row">
<select id="histKind" aria-label="Loại"><option value="">Tool + AI</option><option value="tool">Tool</option><option value="ai">AI</option></select>
<select id="histStatus" aria-label="Trạng thái"><option value="">Mọi trạng thái</option><option value="ok">ok</option><option value="partial">partial</option><option value="error">error</option></select>
<input id="histQ" type="text" placeholder="Tìm project/file/action…" aria-label="Tìm trong lịch sử">
<input id="histDay" type="date" aria-label="Ngày">
<button class="btn" id="histBtn" type="button">Lọc</button>
<button class="btn" id="histClear7" type="button" title="Xóa log tool cũ hơn 7 ngày (lịch sử AI giữ lại)">Xóa log Tool &gt;7 ngày</button>
<button class="btn" id="histClearAll" type="button" title="Xóa toàn bộ log tool (lịch sử AI giữ lại)">Xóa hết log Tool</button>
</div>
<p id="histMsg" class="f7"></p>
<div id="histWrap"><table><tbody id="histRows"></tbody></table></div>
</div>
</section>
```
```css
#histWrap{overflow:auto;max-height:60vh;min-height:120px}
```

Thêm đúng 1 dòng script, ngay trước `init.js` (`index.html:273`):

```html
<script src="js/history.js" defer></script>
```

**3b. `web/js/history.js`** mới (render bằng `textContent` — luật `test_frontend_hygiene.py:1`, chống XSS từ tên file/error):

```js
// Nhật ký vận hành (view Sidebar riêng, D9): đọc GET /api/history, gộp runs+events ở client.
// Hiển thị TẤT CẢ dòng đã tải (cap 1000/nguồn ở server là lưới an toàn, dọn tay là chính) —
// lọc khi cần, khung #histWrap scroll (CSS) chứ không cắt bớt ở JS.
// Không lọc project tự động (vòng 4: đó là lý do bảng chỉ hiện 11 dòng — user tưởng mất log);
// project hiện trong từng dòng + tìm được bằng ô search.
async function loadHistory() {
    const box = $('histRows');
    if (!box) return;
    const kind = $('histKind').value, status = $('histStatus').value;
    const kw = $('histQ').value.trim().toLowerCase();
    const day = $('histDay').value;  // 'yyyy-mm-dd' hoặc ''
    let d;
    try { d = await fetch('/api/history?limit=1000').then(J); }
    catch (e) { $('histMsg').textContent = 'Không tải được lịch sử: ' + e.message; return; }
    // runs (AI, từ app.db) → chuẩn hóa về cùng shape events để render 1 bảng
    const fromRuns = (d.runs || []).map(r => ({ ts: r.finished_at || r.started_at || '',
        kind: 'ai', project: r.project, label: (r.provider || '') + '/' + (r.model || '') + ': ' + (r.file || ''),
        status: r.status === 'success' ? 'ok' : r.status, error: r.error || '' }));
    // 'cancelled' không có trong dropdown: tool action không có cơ chế hủy,
    // trạng thái này chỉ sinh từ AI runs (hủy phiên dịch) → các dòng đó hiện khi
    // không lọc status. Không thêm option cho trạng thái không có nguồn sinh ở tool.
    const rows = fromRuns.concat(d.events || [])
        .filter(r => (!kind || r.kind === kind)
                 && (!status || r.status === status)
                 && (!kw || ((r.project || '') + ' ' + (r.label || '') + ' ' + (r.error || '')).toLowerCase().includes(kw))
                 && (!day || (r.ts || '').indexOf(day) === 0))
        .sort((a, b) => ((b.ts || '') < (a.ts || '') ? -1 : ((b.ts || '') > (a.ts || '') ? 1 : 0)));
    box.innerHTML = '';
    // Nói rõ phạm vi: lịch sử gần đây (≤1000 dòng/nguồn, cũ hơn tự prune), không phải tìm kiếm toàn bộ.
    $('histMsg').textContent = rows.length
        ? rows.length + ' dòng (lịch sử gần đây: tối đa 1000 dòng mỗi loại, cũ hơn tự prune — xóa tay khi đầy).'
        : 'Chưa có lịch sử.';
    rows.forEach(r => box.appendChild(histRow(r)));
}
function histRow(r) {
    const tr = document.createElement('tr');
    const tdT = document.createElement('td'); tdT.textContent = r.ts || ''; tr.appendChild(tdT);
    const tdL = document.createElement('td');
    tdL.textContent = (r.kind === 'ai' ? '[AI] ' : '[Tool] ') + (r.project ? r.project + '/' : '') + r.label;
    tr.appendChild(tdL);
    const tdS = document.createElement('td');
    tdS.textContent = r.status + (r.error ? ' — ' + r.error.slice(0, 80) : ''); tr.appendChild(tdS);
    const tdC = document.createElement('td');
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'btn'; b.textContent = 'Copy'; b.title = 'Copy dòng log để gửi dev';
    b.onclick = () => histCopy(r, b);
    tdC.appendChild(b); tr.appendChild(tdC);
    return tr;
}
async function histCopy(r, btn) {
    const text = `[${r.ts}] ${r.kind} ${r.project || ''}/${r.label} ${r.status}` + (r.error ? `\n${r.error}` : '');
    try { await navigator.clipboard.writeText(text); }
    catch (e) { // fallback khi clipboard API bị chặn
        const ta = document.createElement('textarea');
        ta.value = text; document.body.appendChild(ta); ta.select();
        try { document.execCommand('copy'); } catch (_e) {}
        ta.remove();
    }
    const old = btn.textContent; btn.textContent = 'Đã copy';
    setTimeout(() => { btn.textContent = old; }, 1200);
}
async function histClear(all) {
    // Chỉ xóa tool events (D9) — nhãn nút và message đã nói rõ, không dùng chữ "toàn bộ lịch sử".
    if (!confirm(all ? 'Xóa hết log Tool? Lịch sử AI giữ lại. Không hoàn tác được.'
                     : 'Xóa log Tool cũ hơn 7 ngày? Lịch sử AI giữ lại.')) return;
    try {
        const r = await fetch('/api/history', { method: 'DELETE',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(all ? { all: true } : { before_days: 7 }) }).then(J);
        toast('Đã xóa ' + r.deleted_count + ' dòng log Tool.');
    } catch (e) { toast(e.message, true); return; }
    loadHistory();
}
```

Quy ước lọc project (ghi rõ để không ai “sửa” nhầm): mặc định lọc theo project đang mở (`wProj`); dòng mồ côi (`project` rỗng/`—`, vd runs CLI direct-mode) luôn hiện vì chúng không thuộc về đâu cả.

**3c. `web/js/init.js`** — hook theo đúng mẫu tools tab (`init.js:3`); history ở view riêng nên chỉ nạp khi mở tab Nhật ký (không nạp kèm boot như bản cũ):

```js
// dòng 1 giữ nguyên boot cũ (KHÔNG thêm loadHistory):
listProjects().then(listFiles);loadMeta().then(loadProvDetail);loadPluginToggles();
// thêm dòng mới:
document.querySelector('#side [data-v="logs"]').addEventListener('click', loadHistory);
$('histBtn').onclick = loadHistory;
$('histClear7').onclick = () => histClear(false);
$('histClearAll').onclick = () => histClear(true);
```

- [ ] **Step 1:** assert mới trong `tests/test_frontend_hygiene.py` (mã §3) → FAIL
- [ ] **Step 2:** sửa HTML + tạo `history.js` + hook init → `python -m pytest tests/test_frontend_hygiene.py -q` PASS
- [ ] **Step 3:** verify tay: chạy 1 action tool → F5 → bảng còn dòng, sort mới-nhất-trước khi có cả AI run xen kẽ; action lỗi → Copy dán ra đủ `ts/project/label/status/error`; lọc ngày/project; Xóa >7 ngày + Xóa hết (`ls -la workspace/logs.db` nhỏ lại, `runs` trong `app.db` còn nguyên)
- [ ] **Step 4:** commit `git commit -m "feat: bảng Lịch sử + Copy + Xóa log Tool (tab Dự Án)"`

---

## §2b. Task 4 — Dọn `runs` mồ côi trong `app.db` (không thêm bảng/cột, không đổi contract)

**Vấn đề:** `_delete_project_rows` (`main.py:193-198`) chỉ xóa `files` + `projects`; `runs` không bao giờ bị xóa ở bất kỳ đâu. `runs.file_id` trỏ sang `files.id` qua `LEFT JOIN` không FK → mỗi project archive/xóa để lại toàn bộ runs mồ côi (hiện `—` ở history, `test_server.py:341` đã chấp nhận `—` cho rows cũ). Xóa file lẻ (`_delete_file_row:177-181`) và sync khởi động (`main.py:136-139`, dọn project mất khỏi đĩa) cũng bỏ sót `runs` y hệt.

**Nguyên tắc:** project rời hệ thống (xóa/archive) → DB quên hẳn; zip archive là nơi lưu trữ dài hạn, không phải DB (khôi phục lại = `_reindex` quét lại từ đĩa, docs/22). Không export runs vào zip — runs là debug, không phải hồ sơ. Không `VACUUM app.db` (freelist của DB nhỏ không gây vấn đề thực tế; tránh biến thao tác xóa thành khóa file toàn DB). Không cap `runs` ở đây (giữ nguyên behavior/history AI; phình thật thì lập plan DB riêng với số liệu).

**Files:** Modify `main.py:177-181, 136-139, 193-198` · Test `tests/test_server.py`, `tests/test_portable.py`

```python
# main.py — _delete_project_rows: xóa runs TRƯỚC files (runs chỉ biết project qua files)
def _delete_project_rows(slug: str):
    con = get_db()
    con.execute("DELETE FROM runs WHERE file_id IN "
                "(SELECT id FROM files WHERE project_slug=?)", (slug,))
    con.execute("DELETE FROM files WHERE project_slug=?", (slug,))
    con.execute("DELETE FROM projects WHERE slug=?", (slug,))
    con.commit()
    con.close()
    try:
        clear_events(project=slug)  # events project này ở logs.db cũng hết ý nghĩa
    except Exception:
        logger.warning("clear events thất bại cho %s", slug, exc_info=True)
```

```python
# main.py — _delete_file_row: xóa file lẻ cũng kéo runs theo (trước đây sót)
def _delete_file_row(project: str, filename: str):
    con = get_db()
    row = con.execute("SELECT id FROM files WHERE project_slug=? AND filename=?",
                      (project, filename)).fetchone()
    if row:
        con.execute("DELETE FROM runs WHERE file_id=?", (row[0],))
    con.execute("DELETE FROM files WHERE project_slug=? AND filename=?", (project, filename))
    con.commit()
    con.close()
```

```python
# main.py — sync khởi động (:136-139): project mất khỏi đĩa cũng dọn runs (1 dòng thêm);
# kèm dọn events theo slug để lịch sử không giữ dòng trỏ project không còn tồn tại
# (best-effort: fail thì thôi, sync khởi động không được chết vì DB log).
        for (s,) in con.execute("SELECT slug FROM projects").fetchall():
            if s not in slugs:
                con.execute("DELETE FROM runs WHERE file_id IN "
                            "(SELECT id FROM files WHERE project_slug=?)", (s,))
                con.execute("DELETE FROM files WHERE project_slug=?", (s,))
                con.execute("DELETE FROM projects WHERE slug=?", (s,))
                try:
                    clear_events(project=s)
                except Exception:
                    logger.warning("clear events thất bại cho %s", s, exc_info=True)
```

- [ ] **Step 1:** test: archive/xóa project → `runs` hết dòng project đó; xóa file lẻ tương tự. Mở rộng case archive (`test_portable.py:233`) + case delete (`test_server.py:114`) — assert `SELECT COUNT(*) FROM runs … == 0` cho slug đó → FAIL
- [ ] **Step 2:** sửa 3 điểm trên → full suite PASS
- [ ] **Step 3:** commit `git commit -m "feat: dọn runs mồ côi khi xóa/archive/file-lẻ"`
- [ ] **Step 4:** CHANGELOG 1 dòng. Không cần sửa manifesto (không đổi schema/API/contract — chỉ thêm DELETE)

**KHÔNG làm:** export runs vào zip archive (DB quên, zip nhớ file); UI quản lý DB; FK constraints + migration (app tự dọn ở điểm xóa là đủ, tránh migration risk trên DB người dùng đang có).

---

## §3. TESTS (mã đầy đủ, fake/no-network theo AGENTS.md)

**`tests/test_log_db.py`** (mới):

```python
from core.log_db import log_event, query_events, clear_events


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
    monkeypatch.setattr(m.sqlite3, "connect", lambda *a, **k: (_ for _ in ()).throw(m.sqlite3.OperationalError("corrupt")))
    m.log_event("tool", "y", "error", "P", "boom", db_path=tmp_path / "ok.db")  # sqlite lỗi → vẫn không raise
```

**Fixture bắt buộc (cả 3 file có fixture `app`):** mọi POST plugin đều ghi `logs.db` thật qua `server.log_event` nếu không patch — đã bắt quả tang 1 file `workspace/logs.db` 8KB do test tạo ra (đã xóa, verify hết rò). Pattern chuẩn, thêm cạnh dòng no-op `log_run` sẵn có:
- `test_server.py`, `test_portable.py`: `monkeypatch.setattr(server, "clear_events", lambda *a, **k: 0)` (2 file này không bắn POST plugin; chỉ `_delete_project_rows` chạm log_db).
- `test_plugin_routes.py`: dồn cả 3 tên về tmp (vì mọi test ở đây đều bắn POST plugin):
```python
import core.log_db as logdb
_tmpdb = tmp_path / "logs.db"
monkeypatch.setattr(server, "log_event", lambda *a, **k: logdb.log_event(*a, **{**k, "db_path": _tmpdb}))
monkeypatch.setattr(server, "query_events", lambda **k: logdb.query_events(**{**k, "db_path": _tmpdb}))
monkeypatch.setattr(server, "clear_events", lambda **k: logdb.clear_events(**{**k, "db_path": _tmpdb}))
```
Verify hết rò: `rm -f workspace/logs.db && pytest tests/test_plugin_routes.py -q && ls workspace/logs.db` phải báo không tồn tại.

**Thêm vào `tests/test_server.py`** (theo mẫu `test_history:325-342`; patch đúng 3 tên global đã import ở Task 2a — không cần patch thêm `LOG_DB_PATH`):

```python
def test_plugin_action_logged_and_cleared(app, tmp_path, monkeypatch):
    import main as server
    import core.log_db as logdb
    tmpdb = tmp_path / "logs.db"
    monkeypatch.setattr(server, "log_event", lambda *a, **k: logdb.log_event(*a, **{**k, "db_path": tmpdb}))
    monkeypatch.setattr(server, "query_events", lambda **k: logdb.query_events(**{**k, "db_path": tmpdb}))
    monkeypatch.setattr(server, "clear_events", lambda **k: logdb.clear_events(**{**k, "db_path": tmpdb}))
    _seed(app)
    s, b = call(app, "POST", "/api/plugins/splitmerge/split",
                {"project": "Kiem_Hiep", "files": ["ch01.md"]})
    assert s == 200
    s, b = call(app, "GET", "/api/history?limit=5")
    d = json.loads(b)
    assert s == 200 and any("splitmerge/split" in e["label"] for e in d["events"])
    assert d["events"][0]["project"] == "Kiem_Hiep"
    s, b = call(app, "DELETE", "/api/history", {"all": True})
    assert json.loads(b)["deleted_count"] >= 1
    assert json.loads(call(app, "GET", "/api/history?limit=5")[1])["events"] == []
```

(`call()` hỗ trợ body cho DELETE — `test_server.py:49-57`, đã xác minh.)

**Thêm vào `tests/test_frontend_hygiene.py`:**

```python
def test_history_ids_and_safe_render():
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert '<button data-v="logs">' in html and 'id="v-logs"' in html  # view Sidebar riêng, trên Tài liệu
    for i in ("histKind", "histStatus", "histQ", "histDay", "histBtn", "histRows",
              "histMsg", "histClear7", "histClearAll", "histWrap"):
        assert f'id="{i}"' in html  # luật dangling-ref: $() nào cũng phải có trong HTML
    assert html.index('id="histRows"') > html.index('id="v-logs"')  # card nằm trong view logs, không còn ở Dự Án
    assert "js/history.js" in html  # load trước init.js
    s = _src("history.js")
    assert ".textContent" in s and "innerHTML" not in s.replace("box.innerHTML = ''", "")
    assert "navigator.clipboard" in s and "execCommand('copy')" in s  # fallback copy
    assert ".sort(" in s  # sort chung runs+events theo ts, không render runs trước
    assert "slice(0, 200)" not in s and "slice(0, 20)" not in s  # hiện TẤT CẢ (chỉ còn slice(0, 80) cắt chuỗi error)
    assert "limit=1000" in s and "lịch sử gần đây" in s  # phạm vi nói rõ, không giả vờ full-search
    assert 'value="cancelled"' not in html  # tool không sinh cancelled → không có option riêng
    assert 'id="wToolBtn"' not in html  # nút Công cụ trong Biên dịch đã gỡ (sidebar đủ)
    assert "function goTools" not in _src("tools.js")  # hàm chết theo nút (comment được nhắc tên)
    css = open(REPO / "web" / "css" / "app.css").read()
    assert "#histWrap{overflow:auto" in css  # khung scroll vừa màn hình


def test_tools_no_workspace_button():
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert 'id="wSendBtn"' in html  # nút Gửi AI giữ lại, chỉ gỡ nút Công cụ
```

---

## §4. DOCS + DoD

- `CHANGELOG.md`: 2 dòng (Unreleased — theo format Keep a Changelog hiện có): `logs.db` riêng + bảng Lịch sử/Copy/Xóa log Tool; dọn `runs` mồ côi khi xóa/archive.
- `docs/00_PROJECT_MANIFESTO.md`: đã xong ở Task 0 (bước đầu tiên, không để tới lúc merge).
- **DoD:**
  1. Tool bất kỳ → mở tab Nhật ký → thấy dòng (project/label/status đúng), HIỆN TẤT CẢ dòng đã lưu (không còn cảnh 11 dòng do lọc project ngầm); AI run cũ vẫn hiện qua `runs` gộp ở client, sort mới-nhất-trước kể cả khi 2 nguồn xen kẽ; khung scroll vừa màn hình.
  2. `events` không chứa content/prompt/response; key hiện FULL nếu lỗi kèm theo (đúng §7).
  3. Copy 1 dòng lỗi → paste đủ `ts/project/label/status/error`.
  4. Xóa hết log Tool → `events` rỗng + `workspace/logs.db` nhỏ lại (VACUUM), `runs` trong `app.db` còn nguyên; archive/xóa project → `runs`/`files`/`events` của project đó hết sạch.
  5. `python -m pytest tests/ -q` xanh toàn suite; diff tổng < ~500 dòng (vượt → đang over-engineer, cắt tiếp).

// ponytail: cố tình không làm — log-level lúc ghi, export file, mask key, file log ngày, persist running, HTTP access log, cap runs, VACUUM app.db, filter server-side. Thêm khi user xin, không đoán trước.

---

## §5. PHẢN BIỆN VÀ QUYẾT ĐỊNH VÒNG 1 (12/09/2026)

> Review theo `docs/00_PROJECT_MANIFESTO.md`: single-user, local, không public,
> người dùng tự ý thức thao tác, ưu tiên đơn giản và hữu dụng. Mục này ghi lại
> các quyết định đã chốt để implementation không mở rộng thành hệ thống audit.

### 5.1. DELETE history chỉ xóa tool events

**Quyết định:** Giữ `runs` AI trong `app.db`; `DELETE /api/history` chỉ xóa
`logs.db.events`.

- Đổi nhãn UI từ **“Xóa tất cả”** thành **“Xóa log Tool”** hoặc tương đương.
- Message xác nhận phải nói rõ lịch sử AI (`runs`) không bị xóa.
- DoD không được mô tả đây là xóa toàn bộ history.
- Không mở thêm API xóa `runs` trong plan này.

### 5.2. Gộp lịch sử phải sort chung theo thời gian

**Quyết định:** Frontend chuẩn hóa `runs` và `events` về cùng shape, gộp rồi
sort giảm dần theo `ts` trước khi `.slice(0, 20)`.

- Không render toàn bộ `runs` trước rồi mới tới `events`.
- Khi lấy dữ liệu, có thể lấy nhiều hơn 20 dòng từ mỗi nguồn để không làm mất
  event mới chỉ vì nguồn kia có đủ 20 dòng cũ.
- Test phải có một AI run và một tool event với timestamp xen kẽ, assert thứ tự
  hiển thị là mới nhất trước.

### 5.3. Bỏ filter server-side ở MVP

**Quyết định:** `GET /api/history` chỉ trả dữ liệu giới hạn theo `limit`; không
lọc `project/kind/status/q/day` ở SQLite trong giai đoạn đầu.

- Frontend gộp, sort và lọc trên tập dữ liệu nhỏ (`events` tối đa 200 dòng +
  `runs` local).
- Không để tình trạng filter chỉ áp dụng cho `events` nhưng không áp dụng cho
  `runs`.
- Có thể giữ các control lọc ở UI nếu muốn, nhưng chúng chỉ lọc client-side.
- Nếu không cần ngay, bỏ luôn filter ngày và query khỏi UI để giảm code.

### 5.4. Không `VACUUM app.db` tự động

**Quyết định:** Bỏ `_vacuum_app_db()` khỏi luồng xóa project/file.

- `logs.db` vẫn `VACUUM` sau khi người dùng xóa events vì đây là mục đích chính
  của DB log riêng.
- `app.db` nhỏ và `freelist` không gây vấn đề thực tế trong app một người dùng.
- Không biến thao tác xóa đơn giản thành thao tác khóa DB toàn file.

### 5.5. Không cap `runs` trong kế hoạch log

**Quyết định:** Không sửa `core/app_db.log_run()` để tự động giữ 1000 dòng.

- Không thay đổi behavior/history hiện tại của AI runs.
- Không thêm logic prune hoặc test cap vào plan này.
- Nếu sau này `app.db` thực sự phình, lập kế hoạch quản lý DB riêng với bằng chứng
  dung lượng thực tế.

### 5.6. Dọn `runs` mồ côi ở các điểm xóa

**Quyết định:** Giữ cleanup nhỏ và trực tiếp:

- Xóa `runs` theo `file_id` trước khi xóa row `files`.
- Xóa project thì xóa runs của toàn bộ file thuộc project trước.
- Dọn runs của project không còn trên filesystem trong migration/sync khởi động.
- Khi xóa project, gọi `clear_events(project=slug)` để log tool của project cũng
  biến mất.

Không thêm `VACUUM app.db`, FK migration, dashboard quản lý DB hoặc archive
`runs`. `runs` vẫn là log cục bộ phục vụ debug, không phải dữ liệu portable của
project.

### 5.7. Sửa test và contract theo quyết định mới

- Test prune phải query một event còn tồn tại sau cap 200; không query `f004`
  sau khi chính event đó đã bị prune.
- `log_event()` nếu giữ contract “không bao giờ làm fail action chính” phải bắt
  cả lỗi mở/tạo file (`OSError`) ngoài `sqlite3.Error`.
- UI/API không dùng cụm “xóa toàn bộ lịch sử” cho thao tác chỉ xóa `events`.
- Kiểm tra route `DELETE /api/history` nằm trong `do_DELETE`, không bị route
  project tổng quát nuốt.

### 5.8. Phạm vi cuối đã chốt

Giữ: `logs.db` riêng, một bảng `events`, log tool khi kết thúc action, bảng lịch
sử sau F5, Copy từng dòng, xóa tool events, cap 200 events và `VACUUM logs.db`.

Không làm trong kế hoạch này: audit trail, log-level, export log, file log ngày,
HTTP access log, persist trạng thái running, cap `runs`, `VACUUM app.db`, filter
server-side, queue/worker hoặc cơ chế khôi phục log phức tạp.

---

## §6. RÀ SOÁT VÒNG 2 (12/09/2026) — áp dụng vào §§0–4, loại điểm không có thật

Rà lại từng phản biện vòng 1 + tự phản biện mã mẫu, đối chiếu trực tiếp code.
Kết quả xử lý:

**Đã áp dụng toàn bộ (sửa §§0–4):**
- Bỏ filter server-side → `query_events(limit, db_path)`, lọc client (D5, Task 1/2c/3b).
- Bỏ `_vacuum_app_db()` và cap `runs` khỏi Task 4; Task 4 còn đúng 3 câu DELETE dọn mồ côi.
- Nhãn UI/confirm/toast/DoD nói rõ “log Tool”, không chữ “toàn bộ lịch sử” (§5.1 → Task 3, DoD#4).
- Sort chung + chứng minh `limit=20` mỗi nguồn là đủ (top-20 tổng thể ⊆ top-20 từng nguồn) → Task 3b + assert `.sort(` ở test.
- Test prune sửa `f004` → `f204` (§5.7 → §3); `log_event` bắt `Exception` (§5.7 → Task 1).
- Xóa mã chết: biến `t0`, khối giữ-chỗ `and False`, index `idx_events_id` thừa (PK đã đủ).
- Bù thiếu sót: thêm ô `histDay` (UI hứa lọc ngày thì phải có control — `<input type=date>`, native theo manifesto §9), dòng `<script js/history.js>`, quy ước lọc project client, ghi chú race SQLite, gọn monkeypatch.

**Đã loại (xác minh code thấy không có thật):**
- “Route DELETE bị route project nuốt” (§5.7): `do_DELETE` (`main.py:1258`) chỉ có prefix `/api/projects/*`, `/api/prompts/*`; `u.path == "/api/history"` exact-match đặt đâu cũng an toàn.
- “`call()` không gửi body cho DELETE” (§3 ghi chú): helper `call(base, method, path, body)` serialize body cho mọi method (`test_server.py:49-57`) — test DELETE-with-body chạy được, không cần mở rộng helper.

Từ đây §§0–4 là bản duy nhất để implement; §5 giữ làm biên bản quyết định, §6–§8 làm biên bản rà soát + implement.

---

## §9. ĐIỀU CHỈNH VÒNG 4 (12/09/2026) — view Sidebar riêng + hiện tất cả

Phản hồi user sau khi dùng thử bảng trong tab Dự Án:

1. **Bỏ nút 🧰 Công cụ trong Biên dịch** (`index.html:87`): Sidebar đã có tab Công Cụ — 2 đường vào 1 chỗ là thừa. Xóa nút + hàm `goTools()` chết theo + sửa test (assert vắng mặt).
2. **Nhật ký thành view Sidebar riêng, trên Tài liệu**: card lịch sử dời khỏi tab Dự Án sang `<section id="v-logs">`. Chuyển tab generic sẵn (`app.js:3-7`, `data-v` ↔ `v-`) nên không cần JS chuyển view mới — chỉ thêm nút + section + hook nạp dữ liệu khi mở tab.
3. **“Chỉ hiện 11 dòng” là do lọc project ngầm, không phải mất log**: `loadHistory` cũ tự lọc theo `wProj` đang mở. Bỏ lọc tự động → hiện tất cả; project in trong từng dòng + search được. Lọc chỉ khi user chủ động (kind/status/từ khóa/ngày).
4. **Hiện tất cả + scroll**: bỏ `.slice()`, khung `#histWrap` (`max-height:60vh`, `overflow:auto`). Cap DB nâng 200 → 1000 (lưới an toàn ~vài trăm KB; dọn tay là chính): `MAX_EVENTS`, trần `query_events`, trần `GET /api/history`, fetch `limit=1000` đồng bộ. Trả lời câu hỏi “log cũ có lưu không”: events tối đa 1000 dòng (cũ hơn tự prune), runs không cap nhưng dọn khi xóa project — UI ghi rõ “lịch sử gần đây”, không giả vờ full-search.

## §10. ĐIỀU CHỈNH VÒNG 5 (12/09/2026) — prompt/dropdown/icon (ngoài scope log, ghi để tổng kết pha)

1. **Prompt mở ngay khi chọn dropdown, bỏ nút Mở** (`prompts.js`, `index.html`, `init.js`): `prList.onchange → openPrompt()`. Dirty-check qua `_prOrig` (nội dung đang mở): editor bẩn → `confirm` OK = lưu rồi mở, Cancel = bỏ thay đổi và mở; lưu fail → toast + trả dropdown về prompt cũ, không mất editor. `new/rename/del` tự mở prompt hợp lệ sau `loadMeta` (mới → mở file mới; rename → giữ nội dung, đổi tên sở hữu; xóa → mở dòng đầu) để editor không treo nội dung file đã mất.
2. **Dropdown Biên dịch/Prompt hiện title** (`projects.js:listProjects`): `<option value=slug>title||slug</option>` — `value` vẫn slug nên mọi API/logic dùng `.value` nguyên vẹn; rebuild giữ lại lựa chọn đang mở (đổi tên title xong không nhảy về project đầu). Hết bối rối “đổi tên rồi mà dropdown vẫn tên cũ”.
4. **Khối biến prompt dưới editor** (vòng 5b, `index.html` v-prompts, HTML tĩnh không JS): chỉ liệt kê 2 biến hệ thống thực sự thay thế (`{{source_text}}`, `{{glossary_terms}}` — `main.py:_build_prompts:231`, nguồn `assets/glossary.txt` qua `_glossary_for_chunk`) + ghi rõ prompt bổ sung ghép nguyên văn không thay biến. Cấm bịa `translation_guidelines/previous_chunk_context/project_summary` (test assert vắng mặt).

3. **Icon SVG thay emoji màu** (quy ước khóa bằng test `test_sidebar_svg_no_color_emoji`):
   - Sidebar 7 nút → SVG inline `stroke=currentColor` 16px, cùng họ icon `icon-btn` sẵn có (`projects.js`). Giữ `.lbl` text.
   - Nút/placeholder/tiêu đề: strip pictograph màu, giữ text (`Làm mới`, `Tải danh sách file`, `Lưu vào dự án`…). Giữ glyph đơn sắc ★✓ (marker active/default — không phải emoji màu).
   - Toast/tlog/docs: strip 🎉💾📄📋🔑🧩⚠️✅, giữ nguyên câu chữ (không test nào assert các chuỗi này — đã xác minh).

## §8. GHI CHÉP IMPLEMENT (12/09/2026) — 2 việc phát sinh, đã xử lý

1. **Test làm rò `workspace/logs.db` thật (8KB).** Nguyên nhân: fixture chỉ no-op `log_run`; các POST plugin trong `test_plugin_routes.py` gọi `server.log_event` thật → ghi vào `LOG_DB_PATH` production. Đã sửa: dồn `log_db` về tmp trong cả 3 fixture (chi tiết ở §3 “Fixture bắt buộc”), xóa file rò, verify `rm + rerun + ls` không tái hiện. Quy ước từ đây: **mọi fixture `app` mới đều phải redirect hoặc no-op `log_event/query_events/clear_events`**, giống như đã làm với `log_run`.
2. **`test_default_prompt_protected_and_prefs` đỏ từ trước, không liên quan plan này.** `config/config.json` local đang `default_prompt: bi_mat.txt` trong khi test đòi `default_translation.txt` (đỏ cả khi chạy đơn lẻ trên cây chưa sửa prefs). Không đụng config user để “chữa” test; suite nghiệm thu chạy với `--deselect` test này cho tới khi config local được hoàn nguyên hoặc test được sửa riêng.

---

## §7. RÀ SOÁT VÒNG 3 (12/09/2026) — 6 điểm mới, đã áp dụng

1. **Mâu thuẫn trần limit 100 vs cap 200:** `query_events` trần 100 trong khi prune giữ 200 và test đọc 200 → thống nhất trần 200 (= cap). Frontend fetch `limit=200` mỗi nguồn để filter client không lọt log cũ; UI ghi rõ “lịch sử gần đây, tối đa 200 dòng mỗi loại”, không giả vờ full-search.
2. **Manifesto thành Task 0:** `workspace/logs.db` là path convention mới → docs đi trước mọi commit code, không phải “trước khi merge”.
3. **DELETE nhất quán với GET:** GET suy thoái lặng lẽ (history phụ cho page load); DELETE là hành động explicit → lỗi hiện rõ qua `self._err(..., 500)`, không nuốt.
4. **Startup dọn events theo slug:** sync phát hiện project mất khỏi đĩa → `clear_events(project=s)` best-effort, để lịch sử không giữ dòng trỏ project không tồn tại.
5. **Test `never_raises` truyền `db_path` tường minh:** default argument bind lúc `def` nên patch `LOG_DB_PATH` vô tác dụng — dùng file-chặn-thư-mục (OSError) + monkeypatch `connect` (sqlite lỗi).
6. **Bỏ option `cancelled` khỏi dropdown:** tool action không có cơ chế hủy → trạng thái không nguồn sinh ở tool. Dòng AI-cancelled vẫn hiện khi không lọc status; ghi chú nguồn trong code.
