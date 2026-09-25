# 25. Báo cáo đánh giá toàn diện mã nguồn & tài liệu (18/09/2026, soát xét sau phản biện 19/09/2026)

> **Phạm vi:** toàn bộ `main.py`, `run.py`, `core/`, `plugins/`, `web/`, `prompts/`, `tests/`, `docs/`
> (~15.000 dòng). **Không đổi hành vi code** — báo cáo chỉ đọc và đề xuất.
> Quy chiếu: `docs/00_PROJECT_MANIFESTO.md` là contract tối cao.
> Bản này đã đối chiếu toàn bộ phản biện của user với mã nguồn thực tế (§8.1):
> điểm nào user đúng được viết lại thành kết luận chính; 2 điểm chưa quyết
> (§8.4) giữ nguyên cả hai chiều để user review.

---

## 1. Kết luận nhanh (30 giây)

1. **Lõi send/receive đúng manifesto, chạy ổn:** split → prompt → gửi tuần tự →
   xoay key (mỗi key 1 lần/chunk) → ghép `\n\n` → ghi atomic. Không checkpoint,
   không fallback ngầm model. Giữ nguyên.
2. **Nợ lớn nhất là 3 chỗ:** `main.py` Handler ~1.250 dòng (God file),
   2 provider client trùng ~70 dòng retry/rotate, ghi config JSON 3 bản không
   cùng chuẩn. Gộp 3 chỗ này là giảm phần lớn nợ bảo trì — **không** tách
   `SafeFileHandler` thành nhiều class, **không** bọc 3 plugin vào wrapper chung
   (cả hai đều là over-engineering; xem §3.1, §3.3).
3. **Hai SSOT config song song:** `config/config.json` (prefs) + `config/providers.json`
   (provider) + tàn dư `keys.json`. Xóa đường đọc `keys.json`, bắt `file_handler`
   nhận `max_chars` từ caller thay vì tự đọc config (phá import vòng).
4. **UI đúng bệnh user mô tả, nhưng đính chính 1 điểm:** backend single-file
   **đã** auto-save (`main.py:1470` gọi `_persist_output`); lỗi nằm ở frontend báo
   sai "Xong! Bấm Lưu Vào File." (`workspace.js:136`) và không cập nhật
   `_paneSaved`/`listFiles()`. Fix 3 dòng frontend, không đụng backend.
   Phần còn lại của bệnh rườm rà (~7–9 click, dialog bắt buộc khi 1 file,
   2 nút Dịch lại trùng nhau, 2 file-list độc lập, 0 shortcut) vẫn đúng.
5. **Docs đã gọn:** 9 file sống ở mặt tiền, còn lại vào `docs/archive/`
   (không xóa file nào), backlog duy nhất là `docs/BACKLOG.md` (§6).

---

## 2. Backend — chức năng từng module

| File | Vai trò (1 dòng) |
|---|---|
| `main.py` (1.605 dòng) | Stdlib HTTP server + toàn bộ JSON API + SSE translate/merge + static + upload + restart |
| `run.py` (149) | CLI phụ: split → loop `translate_chunk` → atomic write; lỗi 1 chunk là dừng, không lưu dở |
| `core/ai_base.py` (7) | `Protocol AIClient` — quy ước interface, hiện không ai kế thừa tường minh (sẽ là nhà của `BaseAIClient`, §3.3) |
| `core/ai_client.py` (114) | `GeminiClient` qua `httpx`, retry cùng key + xoay key khi 429 |
| `core/openai_client.py` (86) | `OpenAICompatClient`, khung retry y hệt Gemini, khác URL/payload/parse |
| `core/provider_manager.py` (471) | SSOT `providers.json`: migration, CRUD, cache model 5 phút, quota, thinking budget |
| `core/key_rotator.py` (30) | Mỗi key 1 lần/chunk, hết key trả `None` |
| `core/errors.py` (30) | Taxonomy chuẩn duy nhất: `rotate` (429) / `retry_same` (5xx/timeout) / `fatal` |
| `core/config.py` (102) | Prefs `config.json` + tàn dư `keys.json` (SSOT thứ hai, cần dọn) |
| `core/chunker.py` (61) | Cắt đôi đệ quy ở dải 20–80%, ưu tiên `\n\n` → `\n` → cuối câu → whitespace → cắt cứng |
| `core/prompt_engine.py` (67) | Quản lý `prompts/*.txt`, chặn traversal tên, ráp `{{source_text}}`/`{{glossary_terms}}` |
| `core/file_handler.py` (455) | Facade duy nhất cho mọi thao tác `workspace/projects/*` (giữ nguyên 1 class, §3.1) |
| `core/fileops.py` (152) | Helper chuẩn: `guard_name`, `unique_name`, `read_text_strict`, `atomic_write_text`, `resolve_doc`, `slugify` (+ `atomic_write_json` sắp thêm, §3.3) |
| `core/convert.py` (124) | Convert thuần string 6 chiều md/txt/html, best-effort bằng regex — **giữ nguyên**, không thêm lib parse nặng (đúng manifesto §5) |
| `core/quality.py` (34) | Heuristic cảnh báo output (`empty/too_short/mostly_unchanged/md_structure_lost/truncated`) |
| `core/app_db.py` + `schema.sql` | SQLite `app.db` 3 bảng `projects/files/runs`; DDL thiếu `author,description` (vá runtime) |
| `core/log_db.py` (114) | SQLite `logs.db` 1 bảng `events`, never-raise |
| `plugins/` (convert/epub/splitmerge + registry 116 dòng) | 3 plugin hậu kỳ file, đúng mô hình plugin thật (registry tĩnh + allowlist + hot-toggle) — **giữ nguyên từng plugin**, không bọc wrapper chung (§3.3) |

---

## 3. Code smell & trùng lặp

### 3.1. God file / God object / hàm dài

- **`main.py:331-1585` — class `Handler` ~1.250 dòng.** `do_GET` ~315 dòng (18 route),
  `do_POST` ~480 dòng (14 route). Hai handler SSE translate/merge (~170 dòng)
  trùng khung lock → đọc → split → prompt → emit → persist → except → finally.
  Hướng xử lý: hút pipeline dịch ra `core/translate_service.py`, `Handler` chỉ còn
  parse HTTP (D2, §3.3).
- **`SafeFileHandler` (~20 trách nhiệm, 455 dòng) — giữ nguyên 1 facade, không tách
  thành 3 class.** Đề xuất cũ (`ZipImporter`/`Archiver`/`ManifestStore`) là
  over-engineering, vi phạm AGENTS.md ("Avoid speculative abstractions").
  Chỉ trích xuất các pure function (`safe_extract_zip`, `create_project_zip`,
  `archive_slug_of`) sang `core/fileops.py`; `import_package` (80 dòng) được thu gọn
  nhờ đó mà không thêm class mới.
- **`AIProviderManager` (5 vai trong 1 class) — không chuyển phần list-model live
  thành plugin.** Hệ `plugins/` hiện chỉ phục vụ thao tác trên file dự án
  (`sources`/`results`); biến tính năng cấu hình hệ thống thành plugin làm mờ ranh
  giới kiến trúc. Hướng xử lý: tách phần query model live (~140 dòng,
  `provider_manager.py:280-418`) thành module hỗ trợ `core/provider_catalog.py`.
- **Xử lý lỗi ad-hoc:** clients tự dựng message + tự `if status == 429` thay vì gọi
  `errors.classify()` thống nhất; `run.py` + 2 nhánh SSE liệt kê tuple exception
  thủ công thay vì phân loại tập trung. Hướng xử lý: gom vào `BaseAIClient` (D1).

### 3.2. Trùng lặp (ưu tiên gộp theo thứ tự)

| # | Cặp trùng | Vị trí | Kết luận |
|---|---|---|---|
| D1 | `translate_chunk` Gemini vs OpenAI-compat (vòng retry/rotate/parse) | `core/ai_client.py:39-113` ↔ `core/openai_client.py:23-85` | **Gộp trước** — `BaseAIClient` trong `ai_base.py`, subclass chỉ `_build_request()`/`_extract_text()`; giữ nguyên exception type + text tiếng Việt để tương thích `test_ai_client.py`/`test_openai_client.py` |
| D2 | Khung SSE translate vs merge + `emit()` copy 8 dòng | `main.py:1415-1484` ↔ `1487-1585` | **Gộp** — `core/translate_service.py` nhận callback `emit(event, payload)`; giữ hợp đồng callback, `finally: _translate_lock.release()` luôn ở outer block |
| D3 | Skeleton 3 plugin | `plugins/convert.py` ↔ `splitmerge.py` ↔ `epub.py` | **Bỏ đề xuất wrapper** — 3 plugin chỉ 70–156 dòng, logic riêng biệt (xóa nguồn / chia-gộp N-1·1-N / zip nhị phân); ép wrapper chung sinh conditional flags, vi phạm "prefer small functions". Chúng đã dùng chung helper `fileops` — đủ |
| D4 | Atomic-save config 3 bản (2 có backup/verify, 1 không) | `provider_manager.py:139-157` ↔ `plugins/__init__.py:100-115` ↔ `main.py:1301` | **Gộp** — `atomic_write_json(path, data, backup=True, validator=None)` trong `fileops.py`; bản ghi `config.json` được nâng chuẩn miễn phí |
| D5 | Manifest parse 2 bản (file vs bytes zip) | `file_handler.py:107-121` ↔ `267-277` | **Gộp** — 1 hàm nhận bytes |
| D6 | Check tên prompt inline thay vì gọi `_check_name` | `prompt_engine.py:31-36` ↔ `main.py:705-710,1253` | **Gộp** — mọi route gọi `_check_name` (bản inline thiếu `.endswith(".txt")` ở GET) |

### 3.3. Đề xuất hợp nhất (không đổi hành vi, làm từng bước nhỏ)

1. **D1 — `BaseAIClient`** trong `core/ai_base.py`: toàn bộ retry/rotate/`classify`
   về base; `GeminiClient`/`OpenAICompatClient` chỉ override `_build_request()` +
   `_extract_text()`; chuyển `_post_or_abort` sang `ai_base.py`. Ràng buộc: giữ
   nguyên `RuntimeError`/`ConnectionError`/`TimeoutError`/`ValueError` và chuỗi
   tiếng Việt trong message (test khóa text).
2. **D2 — `core/translate_service.py`**: hút resolve/prompt/run-chunks/persist +
   khung lock-emit-cancel khỏi `Handler`; CLI và WebUI dùng chung lõi; `do_POST`
   giảm ~200 dòng. Ràng buộc: giữ hợp đồng `emit(event, payload)`,
   `finally: _translate_lock.release()` ở outer block (ma trận rủi ro §8.2).
3. **D4 — `atomic_write_json()`** trong `fileops.py` (`mkstemp` + `fsync` +
   `os.replace`, `backup=True` tạo `.bak`, `validator` kiểm tra trước replace);
   3 nơi ghi config cùng gọi.
4. **D5 + SSOT config + D6:** `scan_project_files` nhận `max_chars` từ caller
   (xóa import `AppConfig` trong `file_handler`, phá import vòng); xóa
   `get_keys/save_keys` legacy khỏi `config.py`; thống nhất import
   `atomic_write_text` từ `fileops`; đồng bộ `schema.sql` với ALTER runtime;
   mọi route prompt gọi `_check_name`.
5. **Không làm:** wrapper plugin chung (D3 đã bỏ); tách `SafeFileHandler` thành
   nhiều class (chỉ rút pure function); plugin `model-browser` (thay bằng
   `core/provider_catalog.py`); chuyển find-replace/batch-rename thành plugin
   (giữ route REST, tách logic sang `core/project_ops.py` — xem §4).

### 3.4. Vấn đề tiềm ẩn (đã kiểm tra, kết luận)

- **Path traversal: tốt, còn 3 kẽ nhỏ.** `guard_name` + `relative_to` + `safe_extract_zip`
  + `resolve_doc` đều đạt. Fix: dùng chung parser `_parse_multipart` (`main.py:413`)
  thay vì split bytes thủ công ở upload (`main.py:895-901`, dễ hỏng file nhị phân
  chứa bytes trùng boundary); route export dùng `require_project_dir` thay vì
  validate thủ công; mọi route prompt gọi `_check_name` (D6).
- **Atomic write: tốt ở lõi, non ở rìa.** Lõi (`atomic_write_text`, upload `xb`,
  archive build-tmp + `testzip` + replace) đạt. Rìa: `epub build` không fsync/verify,
  `PUT config.json` không tmp/backup (được nâng chuẩn nhờ D4), `PUT prompts`
  không fsync dir entry (chấp nhận được single-user, ghi nhận).
- **Key retry: đúng contract** (mỗi key 1 lần/chunk, hết key dừng, không lưu dở).
  Điểm mờ: `current_idx` không reset giữa chunk (chia tải có chủ ý, chưa ghi tài
  liệu — bổ sung 1 dòng comment khi chạm tới); `MAX_SAME_KEY_ATTEMPTS=2` gộp
  timeout + 5xx vào 1 counter (ghi nhận, không sửa vì chưa gây lỗi thực tế).
- **SSE ordering: đúng thứ tự**, cancel trễ tối đa ~50ms + hết `api_delay` giữa chunk.
  Merge heuristic `_split_output` theo marker `===== FILE:` có thể gán nhầm đoạn
  khi AI làm mất marker — UI vẫn báo `done` như thể chính xác. Fix: gắn cờ
  "gán theo vị trí dự đoán" khi rơi vào nhánh fallback (BACKLOG P1).
- **Unicode/encoding: thống nhất strict + fail-fast.** Đọc nguồn ở translate dùng
  `errors="replace"` (`file_handler.read_source`, `run.py`) biến ký tự lỗi thành
  `` rồi âm thầm gửi AI (tốn token, hỏng bản dịch), trong khi plugin dùng strict
  rồi skip — cùng 1 file cho 2 kết quả khác nhau. Fix: mọi đường đọc dùng
  `read_text_strict()` từ `fileops`, báo lỗi UTF-8 ngay từ đầu.
- **SQLite lock: xem §8.4 (chưa quyết — giữ cả hai chiều).**

---

## 4. Core vs plugin — ma trận quyết định

**Giữ ở lõi (đường send/receive, manifesto §1–2):**
`chunker`, `prompt_engine`, `ai_base` (+ `BaseAIClient` sau D1), `key_rotator`,
`errors`, `fileops`, `config.normalize_prefs`, `app_db.log_run/file_id`,
`translate_service` + `project_ops` + `provider_catalog` (sau khi tách khỏi `main.py`).

**Giữ ở lõi nhưng thu gọn:** `file_handler` giữ 1 facade (guard/CRUD/read/save/
delete/rename), rút pure function sang `fileops`; `provider_manager` chỉ giữ CRUD
+ `get_keys`, phần list-model live sang `core/provider_catalog.py`; `log_db` giữ,
bỏ cột `kind` hằng khi có dịp.

**Đã đúng là plugin, giữ nguyên:** `convert`, `epub`, `splitmerge` (hậu kỳ file,
ngoài đường send/receive; không wrapper chung).

**Giữ nguyên route REST, chỉ tách implementation sang `core/project_ops.py`:**
find-replace (`main.py:1126-1173`), rename-batch (`1026-1089`), docs viewer
(`494-552`), prompt-backup (`976-992`), import/export/archive/restore.
Lý do bắt buộc: frontend gọi trực tiếp `/api/find-replace` và
`/api/projects/{slug}/batch-rename`; chuyển sang `/api/plugins/...` là breaking
change, vi phạm AGENTS.md ("Keep API errors clear and stable"). Tìm/thay và đổi
tên là quản trị workspace cốt lõi, không phải tiện ích mở rộng. `main.py` chỉ còn
là router mỏng. Glossary thành 1 hàm trong `prompt_engine` thay vì nằm rời ở
`main.py:58-74`.

**Không làm (manifesto litmus test):** auth/multi-user, queue phân tán,
checkpoint/resume chunk, cloud sync, marketplace plugin, OCR nhúng lõi,
chấm điểm bằng model thứ hai. Hỏi sát hạch trước mọi tính năng mới:
*"Có giúp gửi chunk và nhận bản dịch nhanh hơn, nhẹ hơn không?"* — không thì loại.

---

## 5. UI — vì sao thấy rườm rà và fix thế nào (giữ vanilla/offline/không build)

### 5.1. Đường đi hiện tại của 1 file (đếm từ tab Dự Án)

1. Click card project → nhảy tab Biên Dịch (hoặc chọn dropdown + bấm "Tải danh sách file" —
   nút này thừa vì `onchange` đã tự load).
2. Click **tên file** để mở (tick checkbox chỉ để chọn batch — không có affordance rõ).
3. Set lại 3 dropdown provider/model/prompt (không nhớ theo project) + tick file.
4. Bấm **Gửi AI** → dialog `sendDlg` bắt buộc **cả khi chỉ 1 file** (radio merge đã
   disable nhưng vẫn phải mở → đọc → Gửi) → theo dõi tiến độ ở block riêng dưới toolbar.
5. **UI báo sai "Xong! Bấm Lưu Vào File."** — backend thực ra **đã lưu**
   (`_persist_output`, `main.py:1470`); message sai + thiếu `_paneSaved`/`listFiles()`
   khiến user tưởng chưa lưu (và `beforeunload` hỏi thừa dù file đã an toàn trên đĩa).
6. Hậu kiểm (preview/diff/tìm-thay/copy/tải) mỗi thứ 1 modal riêng.

Tổng: **~7–9 click + 2 lần chuyển tab + 1 dialog bắt buộc.** 0 keyboard shortcut
toàn app. Đổi tab Nguồn ↔ Kết quả **xóa sạch selection** (`wsTab` clear `_sel`,
`workspace.js:10`). Trang Công Cụ có file-list thứ hai độc lập — sang tab là chọn
lại từ đầu.

### 5.2. Đề xuất theo mức ưu tiên (không đổi API)

**P0 — gộp bước, giảm click (làm trước):**
1. Bỏ nút "Tải danh sách file", auto-load + nút ↻ nhỏ cạnh dropdown.
2. 1 file → **gửi ngay, bỏ dialog**: khi `fs.length === 1`, click "Gửi AI" gọi thẳng
   `wsBulkTranslate(fs, true)` không bật `sendDlg` (đọc provider/model/prompt/extra
   trực tiếp từ toolbar hiện tại — không sợ mất override). Chỉ hiện dialog khi ≥2
   file. Tiết kiệm 2 click/run.
3. Sửa `onDone` của `startTl()` (`workspace.js:136`) — không thêm API, không sửa backend:
   ```javascript
   // Trong onDone của readSSE:
   $('wMsg').textContent = '✅ Xong! Đã lưu vào results/' + _wsSrc + '.';
   _paneSaved['tOut'] = $('tOut').textContent;
   listFiles(); // hiện tick xanh/status 'done'
   ```
   Đồng thời **gỡ lệnh `POST /api/save` thừa trong `wsBulkTranslate`**
   (`workspace.js:230`): server đã persist ở `_persist_output`; gọi lại không chỉ
   ghi đĩa 2 lần mà còn **ghi đè row DB tốt (`chunk_count` thật) bằng row
   `chunk_count=0`** (`/api/save` upsert cứng `0`, `main.py:1188-1190`).
4. Gộp 2 nút ↻ thành 1 nút "Dịch lại" duy nhất: `startTl()` đã xóa trắng `tOut`
   ngay đầu hàm (`workspace.js:122`) nên `clearTl()` trùng `retryTl()` hoàn toàn.
5. Chia sẻ selection Biên Dịch ↔ Công Cụ: xem §8.4 (hướng đi đã thống nhất,
   còn 1 chi tiết implementation để user chốt).

**P1 — mặc định thông minh:** nhớ provider/model/prompt per-project
(`localStorage ct_cfg_<slug>`); filter model đang loại lựa chọn hiện tại thì hiện
badge thay vì reset lặng lẽ; tách `sendInfo` thành 3 dòng (file/chars/chunks ·
provider/model · prompt+extras).

**P2 — keyboard, bắt buộc hỗ trợ macOS (app chạy trên Darwin):**
`(e.metaKey || e.ctrlKey) + Enter` gửi · `+ S` lưu pane đang active
(`e.preventDefault()` — chặn Save Webpage của trình duyệt) · `+ F` mở tìm kiếm ·
`Esc` đóng dialog; `↑/↓` + `Space` + `Enter` trong file-list. Ghi shortcut vào
`title` của nút.

**P3 — layout 1 màn hình + responsive bắt buộc:** 1 sticky toolbar
(project/provider/model/prompt/Gửi) + 3 cột (File 260px | Nguồn | Kết quả) +
terminal thu gọn thành 1 dòng status; Tìm/thay từ dialog thành dải inline; badge
tiến độ cạnh nút Gửi. **Ràng buộc:** 3 cột cần ~1200px; dưới 1024px sidebar file
phải có nút thu gọn (toggle collapse) để không co cụm 2 editor.

Thứ tự làm: **P0 → P2 → P1 → P3.** Toàn bộ bằng DOM API hiện có, không chạm
test vendor-hash, không đổi backend.

### 5.3. Smell frontend ghi nhận

- Mọi hàm global + `onclick` inline (~50 handler): rename 1 hàm phải dò HTML+JS+test.
- 2 tab-state song song (`_sel` ở `workspace.js:6` vs `_toolSel` ở `tools.js:141`):
  2 selection Set, 2 Shift-anchor, 2 cache — `init.js:10` còn phải dọn cả hai khi
  đổi project. `batch.js` đã mở đường với `renderFileRows` dùng chung.
- `esc()` định nghĩa ở `projects.js` nhưng 4 file cùng gọi; logic prompt của workspace
  nằm ở `settings.js`; `init.js` vá thứ tự load bằng tay (đổi thứ tự `<script defer>` là vỡ).
- `app.css` 1.430 dòng: 2 biến không tồn tại (`--bg-hover`, `--bg-input` → rơi về
  transparent), selector giòn (`:nth-of-type`, `:has`), workspace 3 cột không breakpoint
  (màn hẹp tràn — xử lý ở P3), SVG inline lặp ~30 lần.

---

## 6. Tài liệu — tái cấu trúc (đã hoàn tất 18/09/2026)

**Trước:** 29 file ở mặt tiền `docs/` + 12 nháp `wip/`: 9 plan đã xong nằm ngang hàng
contract sống, 2 backlog song song (10 vs 16), 3 lớp spec cùng câu chuyện batch-rename
(13/14 vs 19 vs 15), sitemap thiếu 8 file, đánh số gãy (mất 07).

**Sau (không xóa file nào — toàn bộ `git mv`, giữ history):**

```text
docs/
  README.md                  # sitemap 100% + cột trạng thái
  00_PROJECT_MANIFESTO.md    # contract tối cao (giữ)
  02_* 04_* 06_*             # spec sống (giữ)
  12_*                       # runbook (giữ)
  23_*                       # style guide (giữ)
  ROADMAP.md                 # lịch sử release (giữ)
  BACKLOG.md                 # backlog duy nhất (gộp 10 + 16 + 21)
  25_BAO_CAO_DANH_GIA_TOAN_DIEN.md  # file này
  archive/
    plans-done/              # 03, 08, 09, 11, 15, 17, 18, 20, 22
    reference/               # 01, 05, 13, 14, 19, EDITOR_*
    reports/                 # BAO_CAO_*, 24
    superseded/              # 10, 16, 21 (đã gộp vào BACKLOG.md)
    wip/                     # 12 file del_* cũ
```

Đã xác nhận: endpoint `/api/docs` + `web/js/docs.js` tự phân nhóm theo thư mục con
`archive/...` mà không cần sửa code. Quy ước từ nay: contract sống ở mặt tiền;
plan-done/spec-cũ/báo cáo-phiên xuống `archive/`; backlog duy nhất là `BACKLOG.md`;
file sống mới đánh số tiếp theo (`26_*`).

---

## 7. Việc tiếp theo (thay bằng thứ tự 8 bước đã duyệt ở 26 v2)

Thứ tự §7 bản cũ (D1/D4 trước) đã bị thay bằng thứ tự 8 bước trong
`26_KE_HOACH_THI_CONG_3_GIAI_DOAN.md` v2 (UI auto-save trước, test contract trước
refactor, GĐ3 tách 5 việc độc lập, strict UTF-8 gắn nhãn đổi hành vi). Mục này giữ
lại làm hồ sơ quyết định cũ, không dùng để thi công (danh sách cũ đã chuyển vào
`26_KE_HOACH_THI_CONG_3_GIAI_DOAN.md` v2). Hai việc không thuộc 8 bước vẫn còn hiệu
lực: rà soát bảng endpoint `04_*`, gộp 2 khối `[Unreleased]` trong CHANGELOG,
chuẩn hóa prefix `v`.

---

## 8. Đối chiếu phản biện, rủi ro & kế hoạch triển khai

### 8.1. Bảng trọng tài: phản biện user vs báo cáo gốc (đã kiểm chứng mã nguồn)

| # | Điểm phản biện | Kết quả kiểm chứng | Phán quyết |
|---|---|---|---|
| 1 | Single-file **đã** auto-save ở backend (`main.py:1470-1471`); lỗi là UX báo sai + thiếu `_paneSaved`/`listFiles()` | **Đúng.** `_handle_translate_sse` gọi `_persist_output` (ghi `results/` + upsert `done` + `log_run`); `workspace.js:136` báo "Bấm Lưu Vào File." sai sự thật; `_paneSaved` không cập nhật nên `beforeunload` hỏi thừa | **Tiếp thu** — viết lại §1.4, §5.1.5, §5.2.P0.3. Báo cáo gốc sai ở tầng backend |
| 2 | `wsBulkTranslate` gọi thừa `POST /api/save` sau khi server đã lưu | **Đúng + phát hiện thêm.** Không chỉ ghi đĩa 2 lần: `/api/save` upsert cứng `chunk_count=0` (`main.py:1188-1190`), ghi đè row tốt vừa được `_persist_output` ghi `chunk_count` thật | **Tiếp thu** — gỡ lệnh thừa (P0.3). Merge path (`wsMergeTranslate`) không mắc lỗi này |
| 3 | `clearTl()` trùng `retryTl()` vì `startTl()` đã xóa `tOut` đầu hàm | **Đúng** (`workspace.js:122` vs `:188`) | **Tiếp thu** — gộp 1 nút (P0.4) |
| 4 | Không tách `SafeFileHandler` thành 3 class; chỉ rút pure function sang `fileops` | **Đúng.** 455 dòng chưa tới ngưỡng tách class; 3 class mới là speculative abstraction, trái AGENTS.md | **Tiếp thu** — viết lại §3.1 |
| 5 | Không bọc 3 plugin vào `plugin_action_wrapper`; không plugin hóa list-model live | **Đúng cả hai.** Wrapper sinh conditional flags; plugin boundary là thao tác file dự án, model-fetch là cấu hình hệ thống → `core/provider_catalog.py` | **Tiếp thu** — D3 bỏ, §3.3 rút còn 5 mục không-wrapper |
| 6 | Tuyệt đối không plugin hóa find-replace/batch-rename (vỡ API) | **Đúng.** Frontend gọi `/api/find-replace`, `/api/projects/{slug}/batch-rename`; đổi URL vi phạm "API stable" | **Tiếp thu** — giữ route, tách `core/project_ops.py` (§4) |
| 7 | D1/D2/D4/D5 kèm ràng buộc (giữ text exception, hợp đồng `emit`, `finally` release lock, `backup+validator`) | **Đúng.** Test khóa text exception (`test_ai_client.py`, `test_openai_client.py`); SSE ordering + single-flight lock là điểm vỡ chính của D2 | **Tiếp thu** — ràng buộc thành điều kiện nghiệm thu (§3.3, §8.2) |
| 8 | Encoding strict fail-fast + thống nhất multipart parser | **Đúng.** `errors="replace"` ở `read_source`/`run.py` vs strict ở plugin; split bytes thủ công `main.py:895-901` vs `_parse_multipart:413` | **Tiếp thu** — vào Giai đoạn 3 |
| 9 | P2 metaKey (macOS) + `preventDefault`; P3 responsive <1024px collapse sidebar | **Đúng.** App chạy trên Darwin; 3 cột cần ~1200px | **Tiếp thu** — §5.2 P2/P3 |
| 10 | `convert.py` giữ regex, không lib nặng | **Đúng**, khớp manifesto §5 | **Tiếp thu** — ghi thành nguyên tắc ở §2 |
| 11 | Tái cấu trúc `docs/` đã hoàn tất trên đĩa | **Đúng** (xác nhận `ls docs/archive/`) | **Tiếp thu** — §6 chuyển thì quá khứ |
| 12 | SQLite WAL + `busy_timeout` trong `app_db`/`log_db` | Chưa đủ căn cứ quyết ngay — xem §8.4 | **Chưa quyết** |
| 13 | Shared selection: 1 `_sel` chung trong `app.js` | Hướng đi đúng, còn 1 chi tiết — xem §8.4 | **Chưa quyết chi tiết** |

### 8.2. Ma trận rủi ro & biện pháp giảm thiểu

| Task | Rủi ro | Điểm có thể vỡ | Biện pháp bảo vệ |
|---|---|---|---|
| D1 `BaseAIClient` | Trung bình | Sai exception type/text → đỏ `test_ai_client.py`/`test_openai_client.py` | Giữ nguyên `RuntimeError`/`ConnectionError`/`TimeoutError`/`ValueError` + chuỗi tiếng Việt; chạy 2 file test này trước khi commit |
| D2 `TranslateService` | **Cao** | Sai thứ tự SSE event; lock release sai chỗ → treo single-flight vĩnh viễn | Giữ hợp đồng `emit(event, data)`; `finally: _translate_lock.release()` ở outer block; test tay 1 file + merge 2 file + cancel giữa chừng |
| D4 `atomic_write_json` | Thấp | Race khi ghi config | `mkstemp` + `fsync` + `os.replace`, `.bak` trước replace |
| D5/D6/config | Thấp | Quên caller → `max_chars` sai; route prompt lọt tên xấu | Grep mọi `scan_project_files(`; test traversal tên prompt |
| P0 UI (bỏ dialog 1 file, gỡ `/api/save` thừa, gộp nút) | Thấp | Mất provider/model/prompt override; bulk mất trạng thái `done` | Đọc override trực tiếp từ toolbar; server đã persist nên gỡ save thừa an toàn; mỗi mục 1 commit + test tay browser |
| P2 phím tắt | Thấp | Trùng `Ctrl+S`/`Cmd+S` của trình duyệt | `e.preventDefault()`; hỗ trợ cả `metaKey` + `ctrlKey` |

Cổng nghiệm thu chung mỗi giai đoạn: `pytest tests/ -q` xanh + `node --check` các file
JS chạm tới + test tay browser luồng chính (dịch 1 file, bulk 2 file, cancel).

### 8.3. Kế hoạch triển khai 3 giai đoạn (BẢN CŨ — thay bằng 8 bước ở 26 v2)

> Khung dưới đây giữ lại làm hồ sơ. Thi công theo 26 v2.

```text
GIAI ĐOẠN 1: QUICK WINS UI/UX (P0 + P2, không đụng backend)
 ├── 1. Bỏ sendDlg khi 1 file (Gửi AI → wsBulkTranslate ngay)
 ├── 2. Sửa onDone: message "Đã lưu vào results/", set _paneSaved, listFiles()
 ├── 3. Gỡ POST /api/save thừa trong wsBulkTranslate (giữ chunk_count thật)
 ├── 4. Gộp 2 nút Dịch lại/Xóa trắng thành 1 nút
 ├── 5. Keyboard: Cmd/Ctrl+Enter gửi, Cmd/Ctrl+S lưu, Esc đóng (P2)
 └── 6. Shared selection (theo phán quyết §8.4B)

GIAI ĐOẠN 2: REFACTOR BACKEND AN TOÀN (D1 + D4 + D5 + D6)
 ├── 1. fileops.atomic_write_json(path, data, backup=True, validator=None)
 ├── 2. provider_manager + plugins/__init__ + main.py dùng chung (D4)
 ├── 3. ai_base.BaseAIClient; 2 client kế thừa (D1, giữ text exception)
 ├── 4. scan_project_files nhận max_chars; xóa import AppConfig (D5)
 ├── 5. Mọi route prompt gọi _check_name (D6)
 └── 6. Xóa get_keys/save_keys legacy khỏi config.py (sau kiểm tra migration)

GIAI ĐOẠN 3: TÁCH DỊCH VỤ & BẢO VỆ DỮ LIỆU (D2 + encoding + SQLite)
 ├── 1. core/translate_service.py + core/project_ops.py + core/provider_catalog.py (D2, §4)
 ├── 2. read_source dùng read_text_strict (fail-fast UTF-8)
 ├── 3. Upload dùng chung _parse_multipart
 └── 4. SQLite: busy_timeout ngay; WAL theo phán quyết §8.4A
```

### 8.4. Điểm chưa quyết — giữ cả hai chiều để user review

**A. SQLite WAL (`app_db.py`, `log_db.py`)**

> *Phản biện (user):* Cả hai DB chạy journal mặc định (`DELETE`). Khi SSE ghi `runs`/
> `events` đồng thời UI gọi `reindex`/scan, nguy cơ `OperationalError: database is
> locked` là có thật. Bổ sung `PRAGMA journal_mode=WAL;` + `PRAGMA busy_timeout=5000;`
> ở cả hai module.

> *Ý kiến đối chiếu:* Nguy cơ lock là có thật về mặt kỹ thuật (ThreadingHTTPServer:
> mỗi request 1 thread + 1 connection riêng; `get_db()` mở connection mới mỗi lần
> gọi). Nhưng 3 yếu tố giảm nhẹ: (1) single-flight lock + `_job_blocks` đã chặn
> thao tác project đang dịch; (2) mọi transaction hiện tại đều ngắn (mở → 1-2 câu →
> commit → close), cửa sổ va chạm chỉ vài ms; (3) chưa từng ghi nhận lỗi lock thực tế
> trong log/test. WAL có chi phí thật: file `-wal`/`-shm` kèm theo trong `workspace/`,
> và mọi bản backup copy file DB sống sau này đều phải checkpoint trước (kẻo backup
> thiếu trang). `busy_timeout` thì không có chi phí nào — SQLite tự retry trong
> 5s thay vì ném lỗi ngay.
>
> *Phán quyết tạm:* bổ sung `busy_timeout=5000` ở cả hai module ngay (Giai đoạn 3.4,
> rủi ro ~0); **WAL hoãn** — chỉ bật khi log xuất hiện `database is locked` thực tế.
> **Đã chốt 19/09: đồng ý bổ sung `busy_timeout`, WAL hoãn** (thi công: 26 §GĐ2-T5).

**B. Shared selection — chi tiết implementation (P0.5)**

> *Phản biện (user):* Dùng chung 1 `_sel = new Set()` trong `app.js`, render phản
> ánh sang 2 tab.

> *Ý kiến đối chiếu:* Hướng đi đúng (xóa việc chọn lại + `init.js:10` khỏi phải dọn
> 2 Set). Còn 1 chi tiết: selection workspace có phạm vi theo **side** (tab Nguồn vs
> Kết quả, `workspace.js:26-29` lọc `paired` theo side; `wsTab` clear `_sel` khi đổi
> tab ở `:10`) — Set chung mà không lọc theo side hiện tại sẽ rò lựa chọn sang tab
> không đúng (vd. chọn ở Nguồn, sang Kết quả bấm Gửi vẫn thấy số đã chọn nhưng action
> yêu cầu tab Nguồn). Công cụ cũng có side-tabs riêng (`tools.js:143`).
>
> *Phán quyết tạm:* (1) **quyết ngay:** bỏ `_sel.clear()` trong `wsTab` (giữ selection
> khi đảo tab — 1 dòng, hết 1/2 nỗi đau); (2) **shared Set làm tiếp** với điều kiện
> mọi render/action lọc Set chung theo side đang hiển thị.
> **Đã chốt 19/09: đồng ý phán quyết tạm** — thi công bằng factory `createFileList`
> trong `batch.js` + 1 Set chung (26 §GĐ1-T6); nav 1-project: bỏ dropdown `wProj`,
> sidebar Biên dịch = vào nhanh project đang làm (26 §GĐ1-T5).

---

## Phụ lục — phương pháp

Đọc toàn bộ file liệt kê ở đầu báo cáo; đối chiếu chéo `main.py` ↔ `core/` ↔
`plugins/` ↔ `web/js/` ↔ `tests/` (fake client, không gọi API thật); kiểm tra
quy ước an toàn (traversal/atomic/Unicode/retry/SSE) theo AGENTS.md và manifesto.
Vòng phản biện: user gắn 8 khối 💡 + §8 vào bản 18/09; mình kiểm chứng từng điểm
với mã nguồn (`main.py:1470`, `workspace.js:122,136,188,230`, `main.py:1188-1190`,
`app_db.py`, `log_db.py`, `init.js:10`) rồi trọng tài ở §8.1 — 11 điểm tiếp thu,
2 điểm giữ cả hai chiều (§8.4). Các vị trí `file:dòng` là neo kiểm chứng, có thể
lệch ± vài dòng sau refactor.
