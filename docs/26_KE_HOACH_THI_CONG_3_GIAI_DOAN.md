# 26. Kế hoạch thi công (v2 — theo thứ tự 8 bước đã duyệt)

> Thay thế thứ tự GĐ1/2/3 của bản v1. Ghi rõ quyết định cuối: **ưu tiên UI
> auto-save trước, D1/D4 sau** (đảo với §7 báo cáo 25 — đây là quyết định cuối).
> Mỗi mục là 1 commit riêng, không gộp (ngoại lệ duy nhất: code + test của cùng
> 1 mục trong 1 commit). Quy tắc commit: không đổi API route; test suite xanh mới
> được sang bước tiếp theo. "Service" dưới đây nghĩa là **service orchestration**
> (điều phối split/prompt/run/persist), không phải pure service.

---

## 0. Bảng trọng tài phản biện (v1 → v2)

| # | Nội dung | Phán quyết | Xử lý ở |
|---|---|---|---|
| A | GĐ3 quá lớn, tách 5 việc độc lập | **Đồng ý** | Thứ tự 8 bước dưới; mỗi việc 1 commit |
| B | Strict UTF-8 là đổi hành vi, không phải refactor | **Đồng ý** | Bước 8a: gắn nhãn "đổi hành vi có chủ đích" + message ổn định + test + hướng dẫn cứu dữ liệu |
| C | Shared selection cần scope rõ, không `Set<string>` trần | **Đồng ý** | Bước 6a: store trung tâm key = project+side (code mẫu mới) |
| D | Nav 1-project là đổi UX trung bình, cần acceptance riêng | **Đồng ý** | Bước 6b: tách commit + 5 acceptance criteria + confirm khi pane bẩn |
| E | `BaseAIClient` mẫu chưa chặt (đếm hook sai, check `"AI " in str` fragile, thiếu test) | **Đồng ý** | Bước 5: `AIResponseError(code)` thay check chuỗi; liệt kê đủ 6 điểm mở rộng; test contract viết **trước** (bước 3) |
| F | `atomic_write_json` chưa đạt durability như mô tả | **Đồng ý một phần** | Bước 4: hạ scope hợp đồng xuống "chống ghi dở tiến trình" (ghi rõ không cam kết mất điện); validator nhận object; giữ mode file; backup best-effort theo đúng quy ước `.json.bak` sẵn có |
| G | Dọn `keys.json` thiếu migration plan, mâu thuẫn 25 vs 26 | **Đồng ý** | Bước 4b: kiểm chứng xong (dưới) — xóa accessor chết ngay, **giữ migrator** vĩnh viễn |
| H | Nghiệm thu thiếu đo lường; SSE cần test tự động | **Đồng ý** | Bước 3 viết test trước; mỗi bước có acceptance đo được (số request, thứ tự event, lock, DB) |

**Kiểm chứng cho G (quyết định xóa an toàn):** prod không còn gọi
`AppConfig.get_keys/save_keys` (chỉ `mgr.get_keys()` ở `run.py:64`,
`main.py:1408`); `keys.json` có keys thật chỉ còn ý nghĩa với máy nâng cấp từ bản
cũ chưa có `providers.json` — trường hợp này `_migrate_legacy`
(`provider_manager.py:85-118`) đã tự migrate khi `providers.json` vắng. Vì vậy:
xóa 5 hàm/accessor chết trong `config.py` + ngừng tạo file `keys.json` rỗng trong
`_ensure_files` ngay được; **giữ `_migrate_legacy` vĩnh viễn** (12 dòng, chỉ chạy
khi thiếu `providers.json`) — không mất cấu hình user nào. Không test nào dùng
chúng (`test_config.py` không chạm keys; các `get_keys` trong test là fake riêng).

**Caller `scan_project_files` (liệt kê đủ, không sót):** `main.py:155`
(`_reindex_project`), `file_handler.py:261` (`import_package`), test
(`test_portable.py:93`). Cả 3 phải truyền `max_chars` khi signature thành bắt buộc;
`import_package` nhận thêm tham số `max_chars` từ route import (route đọc
`AppConfig` 1 lần — tầng HTTP là nơi duy nhất đọc config, `file_handler` không
tự đọc nữa).
**Đã hoàn tất sau bàn giao (D5 dứt điểm):** `scan_project_files(slug, max_chars)`
bắt buộc + xóa import `AppConfig`; `import_package(..., *, max_chars)` keyword-only;
`_reindex_project(slug, max_chars)`; route import/restore/reindex đọc config 1 lần;
7 call site test truyền `16000`. `file_handler.py` không còn chạm `AppConfig`.

---

## Thứ tự thi công (8 bước)

### Bước 1. Sửa UI auto-save + gỡ `/api/save` thừa (duyệt — làm đầu tiên)

Code giữ nguyên v1 §GĐ1-T3 (message đúng + `_paneSaved` + `listFiles()`; xóa 3 dòng
`POST /api/save` ở `workspace.js:230-232`). Thêm gộp nút T4 (1 nút "Dịch lại") và
T2 (1 file gửi ngay) vào cùng bước vì cùng file, mỗi việc 1 commit (3 commit).
Acceptance: dịch 1 file → message "Đã lưu vào results/", tick xanh hiện sau
`listFiles()`, F5 không hỏi lưu thừa; DB `chunk_count` sau bulk = số thật (không 0).

### Bước 2. `busy_timeout` 2 SQLite (duyệt)

```python
# app_db.get_db + log_db._connect, ngay sau connect:
con.execute("PRAGMA busy_timeout=5000;")
```
WAL hoãn theo quyết định cũ. Acceptance: `PRAGMA busy_timeout` đọc lại = 5000 ở cả
2 DB; suite xanh.

### Bước 3. Test contract viết trước (mới — bắt buộc trước bước 5 và 7)

Không viết implementation mới, chỉ thêm test khóa hành vi hiện tại. Tận dụng hạ
tầng sẵn có (`test_server.py` đã patch `server.build_client` bằng FakeClient;
`test_translate_flow.py` đã cover retry/cancel/split).

1. `tests/test_ai_contract.py` (mới, tham số hóa cả 2 client — import helper
   `_gemini_ok/_openai_ok/_status` từ `test_translate_flow` thay vì copy):
   all-keys-429 (số POST đúng bằng số key, `RuntimeError`), 429 xen kẽ 5xx rồi
   thành công, timeout hết budget (đúng 2 attempt), cancel giữa request
   (`TranslateCancelled`, <2s), response rỗng (`ValueError` match "rỗng"),
   response sai schema (JSON list → `ValueError` "không hợp lệ"),
   Gemini `candidates: []` (mã `safety_block`, xem bước 5).
2. Mở rộng `test_server.py`: thứ tự event SSE (`progress* → chunk* → done`),
   request thứ 2 sau lỗi không 409 (lock đã release), lỗi giữa chừng không tạo
   file `results/` (no partial), `chunk_count` trong DB sau single = số chunk thật
   và sau bulk cũng vậy (khóa fix bước 1).
3. Browser tay (ghi vào commit message, không thay test tự động): project bị đổi
   tên/xóa giữa chừng, reload/restart giữa phiên.

### Bước 4. `atomic_write_json` + dọn `keys.json` (duyệt có điều kiện F, G)

Hợp đồng durability hạ scope, ghi rõ trong docstring: **chống ghi dở do lỗi ứng
dụng/crash tiến trình; không cam kết mất điện** (không fsync dir). Quy ước khớp
`save_config` sẵn có (`.json.bak` qua `with_suffix`, `shutil.copy2`, verify đọc
lại + validate):

```python
# core/fileops.py — MỚI
def atomic_write_json(path, data, backup=True, validator=None):
    """Ghi JSON atomic, chống ghi dở tiến trình (KHÔNG cam kết mất điện).
    - validator nhận OBJECT đã parse (schema-level), không phải chuỗi.
    - backup: copy file cũ sang .bak TRƯỚC replace; copy hỏng -> abort,
      file gốc nguyên vẹn; .bak là cứu hộ best-effort (load_config đã biết
      fallback sang .bak).
    - Giữ nguyên file mode cũ (stat trước, chmod tmp trước replace)."""
    import json as _json, shutil as _shutil
    path = Path(path)
    obj = _json.loads(_json.dumps(data, ensure_ascii=False))
    if validator is not None:
        validator(obj)  # raise ValueError nếu sai schema
    text = _json.dumps(obj, ensure_ascii=False, indent=2)
    mode = path.stat().st_mode & 0o777 if path.exists() else None
    if backup and path.exists():
        _shutil.copy2(path, path.with_name(path.name + ".bak"))  # hỏng -> raise, gốc còn
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text); f.flush(); os.fsync(f.fileno())
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        try: os.unlink(tmp)
        except OSError: pass
        raise
```
Caller: `save_config`, `plugins.set_enabled`, `PUT /api/settings` (bản này được
backup/verify miễn phí). Cùng bước, commit riêng G: xóa `KEYS_FILE` tạo rỗng +
5 hàm keys chết trong `config.py`, giữ `_migrate_legacy`; CHANGELOG 1 dòng
deprecation. Acceptance: validator sai không đụng file gốc; ngắt giữa ghi
(kill -9 test tay 1 lần) file gốc đọc được; `keys.json` rỗng không còn tự sinh.

### Bước 5. `BaseAIClient` sau test contract (duyệt có điều kiện E)

Điểm mở rộng nói thật: **6** (`_build_request`, `_extract_text`, `_all_429_error`,
`_connect_error`, `_timeout_error`, `_http_error`) — policy retry (`classify` +
`MAX_SAME_KEY_ATTEMPTS`) nằm chết trong base, message nằm ở hook. Bỏ check chuỗi
fragile bằng exception có mã (tương thích handler cũ vì kế thừa `ValueError`):

```python
# core/errors.py — THÊM (text giữ nguyên để test cũ xanh; code cho tương lai)
class AIResponseError(ValueError):
    """Response lỗi nội dung: code ổn định cho logic, message cho người đọc."""
    EMPTY = "empty"
    SAFETY_BLOCK = "safety_block"
    BAD_SCHEMA = "bad_schema"

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
```

```python
# core/ai_base.py — khung vòng lặp (giữ nguyên văn policy, chỉ đổi 2 điểm):
#  (1) _extract_text raise AIResponseError(code, <message cũ nguyên văn>);
#  (2) base bắt AIResponseError -> raise lại trực tiếp, không bọc.
                    try:
                        data = resp.json()
                        if not isinstance(data, dict):
                            raise AIResponseError(AIResponseError.BAD_SCHEMA,
                                                  "JSON response không phải object")
                        text = self._extract_text(data)
                    except AIResponseError:
                        raise
                    except (AttributeError, KeyError, TypeError, ValueError) as e:
                        raise AIResponseError(AIResponseError.BAD_SCHEMA,
                            f"Cấu trúc response từ AI không hợp lệ ({type(e).__name__})")
```
`_post_or_abort` chuyển sang `ai_base.py`. Hai client còn ~30 dòng hook với text
cũ nguyên văn. Cổng: `test_ai_contract.py` (bước 3) + 4 file test client cũ xanh
**nguyên văn, không sửa test**. Về lâu dài text là presentation, code mới là
contract — bước này đặt nền nhưng chưa đổi consumer nào.

### Bước 6a. Shared selection với scope trung tâm (duyệt có điều kiện C)

Trả lời 5 câu hỏi của phản biện bằng thiết kế: selection thuộc về scope
**(project, side)**; đổi project luôn clear; cùng tên khác side là 2 ngữ cảnh khác
nhau; 2 view cùng ngữ nghĩa "file của project+side hiện tại"; đếm và action đọc
chung 1 nguồn nên không thể "đếm có mà action không".

```js
// app.js — store trung tâm duy nhất (thay 2 Set rời)
const _selStore={proj:null,side:null,files:new Set()};
function selEnsure(side){ // view nào cũng qua đây: sai scope -> nhận scope mới + Set rỗng
  if(_selStore.proj!==wsProj()||_selStore.side!==side){
    _selStore.proj=wsProj();_selStore.side=side;_selStore.files.clear();}
  return _selStore.files;}
```
Factory `createFileList()` trong `batch.js` giữ như v1 (bọc đúng 5 hàm test khóa);
mỗi list gọi `selEnsure(sideCủaMình)` khi render/toggle/count; `setProject()` clear
store; giữ 2 anchor Shift riêng (phụ thuộc thứ tự hiển thị). UI ghi chú scope
("Áp dụng cho tab đang mở"). Commit riêng. Acceptance: chọn ở Nguồn → sang Công
cụ cùng side còn nguyên; đổi side/tab hiển thị trắng nhưng không mất khi quay lại
cùng side; đổi project clear hẳn; reload giữa chừng không stale (store memory-only,
render lại từ DOM).

### Bước 6b. Nav 1-project (tách riêng, đổi UX trung bình — điều kiện D)

Code `setProject/goWS/goWorkspace` như v1 §GĐ1-T5, **thêm**: (1) guard project mất
(`ct_proj` không còn trong danh sách → về dòng đầu + toast + xóa neo);
(2) confirm khi pane bẩn (dùng `_paneSaved` sẵn có):

```js
// projects.js — setProject chặn khi còn nháp chưa lưu
function setProject(slug){if(slug&&slug!==_curProj&&wsDirty()&&
  !confirm('Nội dung đang sửa chưa lưu vào server.\nOK = chuyển project (mất nháp).\nCancel = ở lại để bấm Lưu trước.'))return false;
  ...phần còn lại như v1...;return true;}
```
Acceptance riêng (5 case): project hiện tại không tồn tại; bị rename; reload trang;
mở thẳng workspace khi chưa có `ct_proj` (→ tab Dự án + toast); chuyển project khi
pane bẩn (hỏi, Cancel ở lại đúng). Trade-off ghi nhận: mất so sánh nhanh 2 project
(quyết định product không đa nhiệm đã chốt).

### Bước 7. Tách `translate_service` orchestration (cuối nhóm lõi)

Khung như v1 §GĐ3-T1, đổi tên gọi "service orchestration", persist là callback
(đề xuất b), `_file_id/_upsert_file` ở yên `main.py`. Lưu ý test: các test hiện
import `main._attribute/_split_output/_split_marked/_run_chunks`
(`test_translate_flow.py:113-171`) phải đổi import sang `core.translate_service`
(cập nhật cơ học trong cùng commit). Cổng: test bước 3 (SSE order/lock/no-partial)
xanh sau tách — đây chính là lưới an toàn cho refactor rủi ro cao nhất.

### Bước 8. Nhóm cuối (mỗi việc 1 commit, làm khi bước 1–7 xong)

- **8a. Strict UTF-8 = đổi hành vi có chủ đích (B):** `read_source`
  (`file_handler.py:332`) strict + bọc message ổn định:
  `ValueError("File không phải UTF-8 hợp lệ: {name}. Mở bằng editor và lưu lại UTF-8.")`
  (400 sẵn có, shape `{error}` không đổi); `run.py:103` strict + exit 1 thân thiện;
  glossary giữ replace fail-soft (ghi comment lý do); test file bytes lỗi →
  400 đúng message; CHANGELOG + 1 đoạn runbook "cứu dữ liệu cũ" (mở editor lưu
  lại UTF-8, không làm tool convert tự động — tránh phình scope).
- **8b. Multipart dùng chung** (code v1 §GĐ3-T5 giữ nguyên).
- **8c. `provider_catalog.py`** (code v1 §GĐ3-T3 giữ nguyên, wrapper mỏng).
- **8d. Cờ merge-guessed** (code v1 §GĐ3-T6 + `tests/test_translate_service.py` mới).

---

## Không làm trong đợt này (ghi rõ để khỏi lan man)

- Nhớ provider/model/prompt per-project, badge filter-model, `sendInfo` 3 dòng,
  layout sticky-toolbar 1 màn hình, dark mode: tiện ích/polish, để backlog khi UI
  hết rối. Ngoại lệ duy nhất giữ lại: **keyboard Cmd/Ctrl+Enter+S+F/Esc** (v1
  §GĐ1-T7, ~20 dòng, giảm click ngay) + **badge filter-model** (~5 dòng, chống đổi
  model lặng lẽ gây tốn tiền/token oan — thuộc "tình huống nghiêm trọng").
- WAL, plugin hóa, checkpoint/resume, marketplace: đã chốt không làm.

## Ước tính lại (nói thẳng)

GĐ UI thiết yếu (bước 1+6+keyboard) ≈ −40; test contract +3 file ≈ +120 (test không
tính vào nợ bảo trì runtime); backend (4+5+7+8) ≈ +30 ròng runtime nhưng
`main.py` −~35%, trùng lặp về 0. Tổng runtime ≈ +10~+30 — như v1 đã nói thẳng, giá
trị là giảm độ phức tạp, không phải giảm số dòng.

## Phụ lục. File test chạm tới (liệt kê trước)

- Mới: `test_ai_contract.py`, `test_translate_service.py` (8d).
- Sửa: `test_translate_flow.py` (đổi import sau bước 7), `test_frontend_hygiene.py`
  (T4 gộp nút, nav, factory — như v1 Phụ lục B), `test_server.py` (mở rộng SSE ở
  bước 3), `test_portable.py:93` (truyền `max_chars`), `test_config.py` (nếu chạm
  keys — hiện không).
