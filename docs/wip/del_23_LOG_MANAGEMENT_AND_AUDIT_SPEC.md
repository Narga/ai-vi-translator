# ĐẶC TẢ KỸ THUẬT: HỆ THỐNG NHẬT KÝ VÀ KIỂM TOÁN VẬN HÀNH (AUDIT TRAIL & LOG MANAGEMENT SPECIFICATION)

> **Tài liệu đặc tả kiến trúc:** Dành cho dự án mới (`content-translator` và các hệ thống dịch thuật tinh gọn).  
> **Mục tiêu:** Nâng cấp cơ chế `toolLog` từ hiển thị tạm thời trên UI/Terminal thành một **hệ thống Nhật ký kiểm toán (Audit Trail) bền vững, có cấu trúc**, thống nhất quản lý cả **tác vụ Plugin/Công cụ** và **lịch sử chạy AI**, bảo mật tuyệt đối (Zero Leaks), hỗ trợ cấu hình mức độ log (Log Levels) mà vẫn giữ nguyên triết lý kiến trúc đơn giản (Lean, Zero-dependency).

---

## 1. TỔNG QUAN & PHÂN TÍCH HIỆN TRẠNG

### 1.1. Vấn đề của cơ chế hiện tại
- **`toolLog` trên UI (`web/js/tools.js`)**: Chỉ là thao tác DOM tạm thời vào thẻ `<div id="toolLog"></div>` (giới hạn 200 dòng trong bộ nhớ trình duyệt). Khi người dùng tải lại trang (F5), chuyển tab hoặc tắt trình duyệt, **toàn bộ tiến trình và lịch sử thao tác công cụ biến mất hoàn toàn**.
- **Terminal Logs**: Các log `logger.info()` hay `logger.exception()` chỉ in ra cửa sổ terminal của tiến trình chạy server. Người dùng thông thường không xem được và không thể truy vết khi xảy ra lỗi ngoài ý muốn.
- **AI Run History (`runs` table)**: Bảng `runs` trong SQLite hiện chỉ lưu rất thô các lần chạy AI (`provider`, `model`, `status`, `error`), tách rời hoàn toàn với các tác vụ của plugin (convert, split, merge, epub, backup).
- **Thiếu kiểm toán vận hành (Audit Trail)**: Người dùng không thể biết:
  - Lần chạy gần nhất của plugin nào? Trên những file nào?
  - Tác vụ hoàn thành trong bao lâu? Bao nhiêu file thành công, bao nhiêu file lỗi?
  - Chi tiết lỗi kỹ thuật cụ thể là gì khi cần debug?

---

### 1.2. Mục tiêu thiết kế cho hệ sinh thái mới
1. **Lưu trữ có cấu trúc & Bền bỉ (Persistent & Structured)**:
   - Ghi nhận đầy đủ: Plugin, Action, danh sách file xử lý, thời gian bắt đầu/kết thúc, thời lượng (`duration_ms`), kết quả tóm tắt, chi tiết lỗi.
   - Thống nhất cơ chế ghi log cho cả **Plugin/Công cụ** và **Phiên chạy AI (AI Translation Runs)**.
2. **Bảo mật tuyệt đối (Zero Leaks Guarantee)**:
   - **CẤM ghi nội dung file**: Không lưu văn bản thô, prompt body, chunk content hay kết quả dịch vào file log.
   - **CẤM ghi API Key / Bí mật**: Tự động lọc sạch (Sanitize/Mask) các chuỗi nhạy cảm (`sk-...`, `AIza...`, Bearer tokens) nếu xuất hiện trong thông điệp lỗi.
3. **Cấu hình mức độ log linh hoạt (Log Levels)**:
   - Hỗ trợ 4 mức: `INFO` $\rightarrow$ `EVENT` $\rightarrow$ `WARN` $\rightarrow$ `ERROR`.
   - Có thể điều chỉnh ngay trên giao diện Cài đặt (Settings UI) mà không cần khởi động lại máy chủ.
4. **Kiến trúc tinh gọn (Lean Architecture)**:
   - Tận dụng SQLite (`core/app_db.py`) hoặc định dạng Append-only JSONL thuần stdlib.
   - Có chính sách tự động cắt tỉa (Auto-pruning) giữ dung lượng log luôn $< 5\text{MB}$.
   - Cung cấp API xem lịch sử, lọc tìm kiếm, tải log về máy (Export) và xóa trắng log khi cần.

---

## 2. NGUYÊN TẮC BẢO MẬT & VỆ SINH DỮ LIỆU (DATA PRIVACY & HYGIENE)

Hệ thống nhật ký phải tuân thủ nghiêm ngặt nguyên tắc **Chỉ ghi siêu dữ liệu (Metadata Only)**:

```
                  ┌────────────────────────────────────────────────────────┐
                  │                 DỮ LIỆU ĐƯỢC PHÉP (WHITELIST)          │
                  ├────────────────────────────────────────────────────────┤
                  │ • Tên plugin & Action (vd: "convert", "split")        │
                  │ • Danh sách tên file (vd: ["ch01.md", "ch02.md"])      │
                  │ • Dấu thời gian (ISO-8601) & Thời lượng thực thi (ms)  │
                  │ • Số lượng: file_count, success_count, error_count     │
                  │ • Provider & Model AI (vd: "gemini", "gemini-2.5-flash")│
                  │ • Mã trạng thái: "ok", "partial", "error", "cancelled" │
                  │ • Thông điệp lỗi đã lọc sạch (Sanitized Error String)  │
                  └────────────────────────────────────────────────────────┘
                                              ▲
                                              │ BỘ LỌC KIỂM TOÁN (AUDIT SANITIZER)
                                              ▼
                  ┌────────────────────────────────────────────────────────┐
                  │             TUYỆT ĐỐI NGHIÊM CẤM (STRICT BLACKLIST)    │
                  ├────────────────────────────────────────────────────────┤
                  │ ❌ Toàn văn nội dung file (.txt, .md, .html)           │
                  │ ❌ Nội dung prompt gửi cho AI & Nội dung AI trả về     │
                  │ ❌ API Keys, Bearer tokens, Passwords, Session cookies │
                  │ ❌ Đường dẫn tuyệt đối của hệ thống chứa username OS  │
                  └────────────────────────────────────────────────────────┘
```

### Bộ lọc khử nhạy cảm tự động (Regex Sanitizer):
Trước khi bất kỳ chuỗi lỗi hoặc chi tiết nào được ghi vào cơ sở dữ liệu:
```python
import re

PATTERNS_TO_MASK = [
    (re.compile(r"sk-[a-zA-Z0-9_-]{20,}", re.IGNORECASE), "sk-***MASKED***"),
    (re.compile(r"AIza[a-zA-Z0-9_-]{35}", re.IGNORECASE), "AIza***MASKED***"),
    (re.compile(r"(Bearer\s+)[a-zA-Z0-9_\-\.]{15,}", re.IGNORECASE), r"\1***MASKED***"),
    (re.compile(r"(api[_-]?key[\"'\s:=]+)[\"']?[a-zA-Z0-9_-]{10,}[\"']?", re.IGNORECASE), r"\1'***MASKED***'"),
]

def sanitize_log_text(text: str) -> str:
    if not text:
        return ""
    clean = str(text)
    for pattern, replacement in PATTERNS_TO_MASK:
        clean = pattern.sub(replacement, clean)
    return clean[:500]  # Giới hạn tối đa 500 ký tự cho thông báo lỗi
```

---

## 3. ĐẶC TẢ CẤU HÌNH MỨC ĐỘ LOG (LOG LEVELS)

### 3.1. Các cấp độ Log (Log Hierarchy)
Hệ thống định nghĩa 4 mức log có thứ bậc ưu tiên từ thấp đến cao:

| Mức độ (`level`) | Thứ bậc | Ý nghĩa nghiệp vụ | Ví dụ sự kiện ghi nhận |
| :--- | :---: | :--- | :--- |
| **`info`** | 0 | Mọi chi tiết chi tiết nhất về phiên chạy. | Từng file nhỏ được xử lý trong batch, kích thước chunk khi chia file, tham số temperature của AI model. |
| **`event`** *(Mặc định)* | 1 | Các cột mốc hành động quan trọng của người dùng. | Bắt đầu chạy plugin X, hoàn thành đóng gói EPUB, hoàn thành dịch xong 1 chương, lưu trữ dự án. |
| **`warn`** | 2 | Cảnh báo bất thường nhưng hệ thống vẫn tiếp tục chạy được. | Bỏ qua file nhị phân không đọc được UTF-8, model AI bị 429 phải đổi sang key kế tiếp, tên file có ký tự đặc biệt được tự đổi. |
| **`error`** | 3 | Lỗi làm gián đoạn hoặc thất bại tác vụ. | Plugin ném ngoại lệ không xử lý được, AI trả về từ chối (refusal) hoặc mất kết nối mạng, nén file thất bại. |

### 3.2. Quy tắc lọc (Filtering Rule)
- Nếu cấu hình là **`info`**: Ghi nhận tất cả (`info`, `event`, `warn`, `error`).
- Nếu cấu hình là **`event`**: Bỏ qua `info`, chỉ ghi `event`, `warn`, `error`.
- Nếu cấu hình là **`warn`**: Chỉ ghi `warn` và `error`.
- Nếu cấu hình là **`error`**: Chỉ ghi `error`.

### 3.3. Vị trí cấu hình & Cập nhật tức thời
- Lưu tại `config/settings.json`:
  ```json
  {
    "log_level": "event",
    "log_retention_days": 30,
    "log_max_entries": 2000
  }
  ```
- Cập nhật qua API `PUT /api/settings` $\rightarrow$ Có hiệu lực ngay lập tức trong phiên chạy mà không cần khởi động lại máy chủ.

---

## 4. THIẾT KẾ CƠ SỞ DỮ LIỆU & SCHEMA

Thay vì ghi file văn bản thô `.log` rất khó tìm kiếm, hệ thống mở rộng trực tiếp cơ sở dữ liệu SQLite nhẹ sẵn có (`workspace/app.db`) với bảng **`audit_logs`**.

### 4.1. Cấu trúc bảng `audit_logs`
```sql
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,          -- ISO-8601 UTC (YYYY-MM-DDTHH:MM:SS)
    category TEXT NOT NULL,           -- 'tool' (plugin) hoặc 'ai' (dịch thuật)
    level TEXT NOT NULL,              -- 'info', 'event', 'warn', 'error'
    project_slug TEXT,                -- Dự án liên quan (nếu có)
    target_name TEXT,                 -- Tên file chính hoặc 'batch(N)'
    action TEXT NOT NULL,             -- 'convert', 'split', 'merge', 'epub', 'translate'
    actor TEXT NOT NULL,              -- Plugin ID (vd 'epub', 'convert') hoặc AI Provider ('gemini')
    status TEXT NOT NULL,             -- 'ok', 'partial', 'error', 'cancelled'
    duration_ms INTEGER DEFAULT 0,    -- Thời gian chạy tính bằng mili-giây
    meta_json TEXT,                   -- JSON chứa metadata rút gọn (không chứa content/key)
    error_msg TEXT                    -- Lỗi đã được sanitize (nếu có)
);

-- Chỉ mục tối ưu hóa tốc độ truy vấn lịch sử
CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_logs(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_audit_cat_level ON audit_logs(category, level);
CREATE INDEX IF NOT EXISTS idx_audit_proj ON audit_logs(project_slug);
```

### 4.2. Mẫu bản ghi thực tế (Sample JSON Records)

#### Bản ghi tác vụ Plugin Công cụ (`category: "tool"`):
```json
{
  "id": 101,
  "timestamp": "2026-09-11T18:30:15",
  "category": "tool",
  "level": "event",
  "project_slug": "kiem_lai",
  "target_name": "ch01_10.txt",
  "action": "split",
  "actor": "splitmerge",
  "status": "ok",
  "duration_ms": 45,
  "meta_json": "{\"files_in\": [\"ch01_10.txt\"], \"parts_created\": 4, \"max_chars\": 16000}",
  "error_msg": null
}
```

#### Bản ghi tác vụ Dịch thuật AI (`category: "ai"`):
```json
{
  "id": 102,
  "timestamp": "2026-09-11T18:32:00",
  "category": "ai",
  "level": "event",
  "project_slug": "kiem_lai",
  "target_name": "ch01_chunk_001.txt",
  "action": "translate",
  "actor": "gemini",
  "status": "ok",
  "duration_ms": 3210,
  "meta_json": "{\"model\": \"gemini-2.5-flash\", \"chars\": 4500, \"input_tokens\": 1200, \"output_tokens\": 1850}",
  "error_msg": null
}
```

#### Bản ghi cảnh báo / lỗi:
```json
{
  "id": 103,
  "timestamp": "2026-09-11T18:35:22",
  "category": "ai",
  "level": "warn",
  "project_slug": "kiem_lai",
  "target_name": "ch01_chunk_002.txt",
  "action": "translate",
  "actor": "gemini",
  "status": "partial",
  "duration_ms": 1520,
  "meta_json": "{\"model\": \"gemini-2.5-flash\", \"retry_count\": 1, \"reason\": \"429_quota_exceeded\"}",
  "error_msg": "API rate limit 429. Đã tự động chuyển đổi sang key dự phòng thứ 2."
}
```

---

## 5. ĐẶC TẢ API CONTRACTS

Hệ thống cung cấp bộ API RESTful mỏng, nhất quán với chuẩn JSON của dự án:

### 5.1. `GET /api/history` (Truy vấn Nhật ký & Kiểm toán)
Nâng cấp endpoint hiện hữu để hỗ trợ lọc đa chiều:
- **Query Parameters**:
  - `category`: `all` (mặc định), `tool`, `ai`
  - `level`: `all`, `info`, `event`, `warn`, `error`
  - `project`: lọc theo slug dự án (tùy chọn)
  - `status`: `all`, `ok`, `error`, `cancelled`
  - `limit`: số bản ghi (mặc định: `20`, tối đa `100`)
- **Response**:
```json
{
  "total": 1,
  "entries": [
    {
      "id": 101,
      "timestamp": "2026-09-11T18:30:15",
      "category": "tool",
      "level": "event",
      "project": "kiem_lai",
      "target": "ch01_10.txt",
      "action": "split",
      "actor": "splitmerge",
      "status": "ok",
      "duration_ms": 45,
      "details": {
        "files_in": ["ch01_10.txt"],
        "parts_created": 4
      },
      "error": ""
    }
  ]
}
```

---

### 5.2. `GET /api/logs/export` (Tải toàn bộ nhật ký về máy)
- **Mục đích**: Người dùng xuất toàn bộ dữ liệu kiểm toán ra file `.json` hoặc `.csv` để lưu trữ hoặc gửi báo cáo lỗi.
- **Response**: Stream file tải về `attachment; filename="audit_log_YYYYMMDD.json"`.

---

### 5.3. `DELETE /api/logs` (Dọn dẹp nhật ký)
- **Query Params**:
  - `before_days`: Xóa log cũ hơn N ngày (vd `?before_days=7`).
  - `all=true`: Xóa toàn bộ (chỉ giữ lại 10 bản ghi mới nhất).
- **Response**:
```json
{
  "success": true,
  "deleted_count": 142
}
```

---

## 6. KIẾN TRÚC MÃ NGUỒN MẪU (REFERENCE IMPLEMENTATION)

### 6.1. Backend Module: `core/audit_logger.py` (Thuần stdlib)

```python
"""core/audit_logger.py - Hệ thống ghi nhật ký kiểm toán tinh gọn (Audit Trail)."""
from __future__ import annotations

import datetime
import json
import logging
import sqlite3
from pathlib import Path
from typing import Any

from core.app_db import DB_PATH, get_db

logger = logging.getLogger(__name__)

LEVEL_RANKS = {"info": 0, "event": 1, "warn": 2, "error": 3}
MAX_AUDIT_ENTRIES = 2000

def _get_configured_log_level() -> str:
    """Đọc mức log từ config/settings.json, mặc định 'event'."""
    cfg_file = Path(__file__).resolve().parent.parent / "config" / "settings.json"
    try:
        if cfg_file.is_file():
            data = json.loads(cfg_file.read_text(encoding="utf-8"))
            return data.get("log_level", "event").lower()
    except Exception:
        pass
    return "event"

def record_audit(
    category: str,
    action: str,
    actor: str,
    level: str = "event",
    status: str = "ok",
    project_slug: str = "",
    target_name: str = "",
    duration_ms: int = 0,
    meta: dict[str, Any] | None = None,
    error: str = "",
    db_path: Path = DB_PATH,
) -> None:
    """Ghi bản ghi kiểm toán, tự động áp dụng mức log và khử nhạy cảm."""
    cfg_level = _get_configured_log_level()
    if LEVEL_RANKS.get(level, 1) < LEVEL_RANKS.get(cfg_level, 1):
        return  # Bỏ qua nếu mức log thấp hơn cấu hình

    # Khử nhạy cảm (Sanitize error)
    clean_error = ""
    if error:
        from core.audit_logger import sanitize_log_text
        clean_error = sanitize_log_text(error)

    # Đảm bảo meta không chứa content/key
    clean_meta = {}
    if meta:
        for k, v in meta.items():
            if k in ("content", "text", "prompt", "api_key", "key", "token", "password"):
                continue  # Loại bỏ thẳng tay các trường nhạy cảm
            clean_meta[k] = v

    now = datetime.datetime.now().isoformat(timespec="seconds")
    try:
        con = get_db(db_path)
        # Tạo bảng nếu chưa tồn tại
        con.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                category TEXT NOT NULL,
                level TEXT NOT NULL,
                project_slug TEXT,
                target_name TEXT,
                action TEXT NOT NULL,
                actor TEXT NOT NULL,
                status TEXT NOT NULL,
                duration_ms INTEGER DEFAULT 0,
                meta_json TEXT,
                error_msg TEXT
            )
        """)
        con.execute(
            """INSERT INTO audit_logs 
               (timestamp, category, level, project_slug, target_name, action, actor, status, duration_ms, meta_json, error_msg)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (now, category, level, project_slug, target_name, action, actor, status,
             duration_ms, json.dumps(clean_meta, ensure_ascii=False), clean_error),
        )
        # Cắt tỉa nếu vượt quá giới hạn
        con.execute(f"""
            DELETE FROM audit_logs WHERE id IN (
                SELECT id FROM audit_logs ORDER BY id DESC LIMIT -1 OFFSET {MAX_AUDIT_ENTRIES}
            )
        """)
        con.commit()
        con.close()
    except sqlite3.Error as e:
        logger.warning(f"Không thể ghi audit log: {e}")
```

---

### 6.2. Tích hợp Backend: Tự động ghi Log khi chạy Plugin (`main.py`)
Trong khối xử lý action của plugin tại `POST /api/plugins/<id>/<action>`:

```python
import time
from core.audit_logger import record_audit

# ... Khi nhận request chạy plugin ...
t_start = time.time()
try:
    res = fn(ctx, data)
    duration = int((time.time() - t_start) * 1000)
    files = data.get("files") or []
    target_display = files[0] if len(files) == 1 else f"batch({len(files)} files)"
    
    # Tự động ghi nhận Audit Log
    record_audit(
        category="tool",
        action=urllib.parse.unquote(m.group(2)),
        actor=urllib.parse.unquote(m.group(1)),
        level="event",
        status="ok" if not res.get("errors") else "partial",
        project_slug=slug,
        target_name=target_display,
        duration_ms=duration,
        meta={
            "files_count": len(files),
            "converted": len(res.get("converted", [])),
            "split": len(res.get("split", [])),
            "merged": bool(res.get("merged")),
            "skipped": len(res.get("skipped", []))
        },
        error=str(res.get("errors") or "")
    )
    return self._json(res)
except Exception as e:
    duration = int((time.time() - t_start) * 1000)
    record_audit(
        category="tool",
        action=urllib.parse.unquote(m.group(2)),
        actor=urllib.parse.unquote(m.group(1)),
        level="error",
        status="error",
        project_slug=slug,
        duration_ms=duration,
        error=str(e)
    )
    raise
```

---

### 6.3. Tích hợp Frontend: Đồng bộ `toolLog` và Bảng lịch sử
- Hàm `toolLog(msg, isErr)` trên giao diện vẫn giữ nguyên vai trò hiển thị hộp cuộn tiến trình trực quan theo thời gian thực (visual terminal feedback).
- Trang **Cài đặt (Settings)** được bổ sung dropdown chọn `Mức độ ghi nhật ký`:
  ```html
  <div class="row spread">
      <label for="sLogLevel">Mức độ nhật ký:</label>
      <select id="sLogLevel" onchange="saveLogLevel(this.value)">
          <option value="error">Chỉ lỗi (Error only)</option>
          <option value="warn">Cảnh báo & Lỗi (Warn + Error)</option>
          <option value="event" selected>Sự kiện chính (Event - Khuyên dùng)</option>
          <option value="info">Chi tiết đầy đủ (Info / Debug)</option>
      </select>
  </div>
  ```
- Trang **Dự án / Lịch sử (`pHist`)**: Nâng cấp bảng lịch sử để hiển thị cả lượt dịch AI và lượt chạy công cụ (phân biệt bằng nhãn icon `🤖 AI` vs `🧰 Tool`), kèm thời gian thực thi.

---

## 7. KẾ HOẠCH BÀN GIAO & TIÊU CHÍ HOÀN THÀNH (Definition of Done)

1. [ ] **Thống nhất kiểm toán**: Chạy bất kỳ action nào của plugin (convert, split, merge, epub) hoặc gửi AI đều tự động sinh bản ghi trong `audit_logs`.
2. [ ] **Zero Leaks**: Kiểm tra bảng `audit_logs` — tuyệt đối không xuất hiện văn bản nội dung file hay chuỗi API key.
3. [ ] **Lọc Log Level**: Khi cấu hình mức `warn`, các lượt chạy thành công bình thường (mức `event`) không làm đầy bảng log; chỉ ghi khi có lỗi hoặc retry.
4. [ ] **Tải log (Export)**: Người dùng bấm Tải nhật ký $\rightarrow$ Tải về file `.json` đầy đủ danh sách kiểm toán.
5. [ ] **Hiệu năng & Kích thước**: Thao tác ghi log hoàn thành dưới $5\text{ms}$; cơ chế auto-pruning giữ database luôn dưới 2,000 bản ghi.
