# 28. Bàn giao thi công 8 bước (26 v2) — nhật ký + checklist test tay

> Ngày hoàn thành: 19/09/2026. Thực hiện tuần tự bước 1→8 theo
> `26_KE_HOACH_THI_CONG_3_GIAI_DOAN.md` v2. Suite: **260 passed**
> (gốc 237 + 23 test mới), node `.mjs` 4/4 xanh, `node --check` toàn bộ JS chạm tới.
> Tôi không mở browser test — toàn bộ mục §B do bạn test tay.

---

## A. Nhật ký từng bước (để tham chiếu đánh giá)

### Bước 1. UI auto-save (3 commit gộp 1 đợt, không đổi API)
- `web/js/workspace.js`
  - `sendOpen()`: `if(fs.length===1){wsBulkTranslate(fs,true);return;}` — 1 file gửi ngay, không dialog.
  - `startTl().onDone`: message `"✅ Xong! Đã lưu vào results/<file>."` + `_paneSaved['tOut']` + `listFiles()` (hết hỏi `beforeunload` thừa, hiện tick done).
  - `wsBulkTranslate`: xóa `POST /api/save` thừa (giữ `doneOk.push` để mở file cuối + đếm chunk ở log).
  - Xóa `clearTl()` (trùng `retryTl()` 100% vì `startTl()` xóa trắng đầu hàm).
- `web/index.html`: xóa nút Xóa-trắng; `title` nút Dịch lại ghi rõ auto-lưu.
- `tests/test_frontend_hygiene.py`: thứ tự actions còn 3 nút + assert `clearTl` biến mất.
- Lệch kế hoạch: không (khớp 26 v2).

### Bước 1+. Keyboard + badge filter-model
- `web/js/app.js` (+15 dòng): `keydown` toàn cục — `Esc` đóng 6 dialog; `Cmd/Ctrl+Enter` gửi, `+S` lưu (`preventDefault`), `+F` tìm; chỉ khi tab Biên dịch mở.
- `web/index.html`: thêm `<span id="wModelNote">`; `web/js/settings.js`
  `renderWorkspaceModels()`: model bị lọc ẩn được GIỮ (qua `__custom__`) + badge
  `"đang dùng X (ẩn bởi lọc)"` thay vì reset lặng lẽ về default.
- Lệch kế hoạch: không.

### Bước 2. `busy_timeout`
- `core/app_db.py::get_db` + `core/log_db.py::_connect`: +1 dòng mỗi file
  (`PRAGMA busy_timeout=5000`), kèm comment "WAL hoãn". Xác minh đọc lại = 5000.
- WAL không bật theo quyết định.

### Bước 3. Test contract (chỉ thêm test, không sửa code)
- Mới `tests/test_ai_contract.py` (13 test: 2 client × 6 case + safety-block).
- `tests/test_server.py` +3 test: thứ tự event SSE, lỗi thả lock + no-partial,
  `chunk_count` thật sau single. Sửa 1 comment stale (`/api/save` sau bulk).
- Lệch kế hoạch: không.

### Bước 4. `atomic_write_json` + dọn `keys.json`
- `core/fileops.py` +36 dòng: validator nhận **object**, giữ mode file, backup
  `.bak` best-effort, scope "chống ghi dở tiến trình" trong docstring.
- Caller: `provider_manager.save_config` (−11, bỏ `os`/`shutil` import thừa),
  `plugins.set_enabled` (−4), `PUT /api/settings` (được backup/verify miễn phí).
- `core/config.py` −36 dòng: xóa `KEYS_FILE` tạo rỗng + 5 hàm keys chết; **giữ
  `_migrate_legacy`** trong provider_manager (máy cũ nâng cấp vẫn migrate).
- Mới 2 test `test_fileops.py` (backup+mode; validator-hỏng giữ file gốc).
- Lệch kế hoạch: không.

### Bước 5. `BaseAIClient`
- `core/errors.py` +12: `AIResponseError(code)` kế thừa `ValueError`
  (`EMPTY/SAFETY_BLOCK/BAD_SCHEMA`).
- Mới `core/ai_base.py` (122 dòng, gồm `_post_or_abort` chuyển nhà); 2 client còn
  55 + 46 dòng hook, text exception nguyên văn.
- Sửa 1 lần duy nhất sau test đỏ: message JSON-sai-schema đổi thành
  `"Cấu trúc response từ AI không hợp lệ (JSON không phải object)"` để khớp
  `match="không hợp lệ"` của test cũ (không sửa test).
- Lệch kế hoạch: không. Không test cũ nào bị sửa.

### Bước 6a. Shared selection + factory
- `web/js/app.js`: store `_selStore={proj,files}` + `selEnsure()` (reset khi đổi
  project; cùng tên 2 side = cùng 1 tài liệu; action giới hạn theo tab mở).
- `web/js/batch.js` +46: `toolPruneSel` (chuyển từ tools.js) + `createFileList()`
  (bọc đúng 5 hàm test khóa; anchor Shift riêng từng list).
- `workspace.js` −25, `tools.js` −30: xóa 2 Set + 4 hàm toggle/selAll rời;
  `wsTab`/`toolTab` bỏ `.clear()`; `init.js` clear store khi đổi project.
- `index.html`: checkbox Chọn hết gọi `_wsList.selAll()` / `_toolList.selAll()`.
- Test: viết lại `test_shift_select_shared_helper`; `test_tool_logic.mjs` nạp
  batch.js trước + stub document.
- Lệch kế hoạch: nhỏ — `rnExec` dùng `_selStore.files.clear()` thay vì
  `selEnsure().clear()` (tương đương vì project không đổi tại đó).

### Bước 6b. Nav 1-project
- `projects.js`: `_curProj` + `setProject()` (guard pane bẩn qua `wsDirty()` mới
  trong workspace.js) + `goProjects()` + `validCurProj()` (neo stale → rỗng + toast);
  `listProjects()` bỏ rebuild dropdown `wProj`, giữ `prProj`; `persistProj()` ghi `_curProj`.
- `workspace.js`: `wsProj()` trả `_curProj` + `wsDirty()`.
- `tools.js`: 3 chỗ `$('wProj').value` → `wsProj()`.
- `index.html`: dropdown → `<b id="wProjName">` + ↻ + "Đổi dự án".
- `init.js`: boot `listProjects().then(setProject(saved))`; sidebar Biên dịch không
  project → về tab Dự án + toast. Xóa handler `wProj.onchange`.
- `app.css`: `#wProj` → `#wProjName`.
- Test: viết lại `test_project_memory_and_dirty_guard`; `test_boot.mjs` assert nhãn mới.
- **Sự cố đã gặp và sửa:** 1 edit làm mất newline (`openPrompt$('histBtn')` thành lời
  gọi nhầm) + 1 handler trỏ `$('wProj')` null (crash boot) — cả hai đã sửa, boot xanh.
  Ghi lại để bạn soi kỹ vùng này khi test tay (mục B6).
- Lệch kế hoạch: không.

### Bước 7. `translate_service`
- Mới `core/translate_service.py` (229 dòng): 7 hàm chuyển nguyên văn + API 2 pha
  `prepare_*` (trước headers, raise 404) / `execute_*` (sau headers, persist callback).
- `main.py` 1605 → 1434 (−171): 2 handler còn resolve/lock/headers/emit/except/finally;
  xóa 6 hàm đã chuyển + `import asyncio`/`warn_output` thừa; thêm `import ... as svc`.
- **Khác kế hoạch (sửa đúng):** service KHÔNG tự tạo `SafeFileHandler` — nhận `fh`
  do handler truyền vào, vì test patch đúng 1 điểm `server.SafeFileHandler`
  (đã kiểm chứng đỏ → sửa → xanh). `test_translate_flow.py` đổi import cơ học.
- Lệch khác: không.

### Bước 8a. Strict UTF-8 (đổi hành vi có chủ đích)
- `read_source` strict + message ổn định `"File không phải UTF-8 hợp lệ: …"` ;
  contract đọc-lỗi → **404 giữ nguyên** (không đổi 400 để khỏi thêm đổi hành vi).
- `run.py` strict + exit 1 thân thiện; glossary giữ replace + comment lý do.
- Test: unit bytes lỗi + server 404 đúng message. CHANGELOG + runbook (mục file lỗi
  encoding) đã ghi.

### Bước 8b. Multipart dùng chung
- Upload route dùng `self._parse_multipart` (boundary từ header), bỏ `rsplit` mù;
  nhánh raw-bytes (đường nóng `wsUpload`) giữ nguyên. Suite upload xanh.

### Bước 8c. `provider_catalog`
- Mới `core/provider_catalog.py` (154 dòng): 6 hàm chuyển nguyên văn, `self`→`mgr`;
  manager còn 330 dòng + 3 wrapper mỏng. **Sửa 2 lỗi đã gặp:** thiếu `import hashlib`;
  gọi nội bộ `mgr._fetch_*` phải là gọi module trực tiếp (kẻo fail-soft nuốt lỗi).
  Không test cũ nào bị sửa.

### Bước 8d. Cờ merge-guessed
- `split_output` trả `(dict, guessed)`; `execute_merge` gắn `guessed` từng file;
  `test_translate_flow` cập nhật cơ học + mới `test_translate_service.py` (3 test).
- `wsMergeTranslate`: tên file guessed kèm `"— gán theo vị trí, kiểm tra lại"` +
  1 dòng cảnh báo mở Diff.

### Số liệu tổng
- Suite: 237 → **260 passed** (+23), node `.mjs` 4/4, `node --check` sạch.
- Runtime ròng ≈ +100 dòng (module mới + test), nhưng `main.py` −171, trùng lặp
  D1/D2/D4/D5/D6 về 0, hết 2 Set selection + dropdown project + nút/dialog thừa.
  Đúng như 26 v2 đã nói thẳng: tăng nhẹ tổng dòng, giảm độ phức tạp bảo trì.

### Bổ sung sau bàn giao (theo 2 phát hiện của bạn)
- **D5 dứt điểm:** `scan_project_files(slug, max_chars)` thành bắt buộc, xóa import
  `AppConfig` + fallback trong `file_handler.py` (import vòng phá dứt khoát, không
  còn né bằng import muộn); `import_package(..., *, max_chars)` keyword-only;
  `_reindex_project(slug, max_chars)`; 3 route (import/restore/reindex) đọc config
  1 lần; 7 call site test truyền `16000`. Suite vẫn 260 passed.
- **Gộp `emit()`:** 2 closure trùng nguyên văn trong 2 handler SSE thành method
  `Handler._emit_sse(event, payload)`; service nhận `emit=self._emit_sse`.
  −16/+13 dòng `main.py`, hành vi giữ nguyên (test SSE order/lock/no-partial xanh).

---

## B. Checklist test tay (bạn làm, tôi không mở browser)

Chuẩn bị: `python main.py` (nhớ restart server sau pull — nút ↻ cuối sidebar),
1 provider có key thật + 1 project có 3–5 file nguồn (1 file >16k ký tự để ra
nhiều chunk), 1 file ghép từ 2 file nhỏ để test merge.

### B1. Auto-save + gửi 1 file (bước 1)
- [ ] Tick 1 file → Gửi AI → **không hiện dialog**, dịch ngay. Mong đợi: chạy luôn.
- [ ] Dịch xong message là `"✅ Xong! Đã lưu vào results/<tên>"` (không còn
  "Bấm Lưu Vào File"). Tab Kết quả tick xanh/status done sau `listFiles()`.
- [ ] F5 ngay sau done → **không** hỏi "giữ lại" cho pane Kết quả.
- [ ] Sửa tay pane Kết quả → F5 → **có** hỏi giữ lại (baseline còn hoạt động).
- [ ] Bulk 2 file: xong mở DB `workspace/app.db` bảng `files` → `chunk_count` > 0
  (trước fix bị ghi đè thành 0). Lệnh: `sqlite3 workspace/app.db "SELECT filename,chunk_count,status FROM files;"`.

### B2. Nút Dịch lại (bước 1)
- [ ] Khối actions chỉ còn 3 nút: Gửi → Hủy → Dịch lại (không còn nút Xóa-trắng thứ 2).
- [ ] Bấm Dịch lại → editor xóa trắng rồi dịch từ đầu.

### B3. Keyboard + badge (bước 1+)
- [ ] Tab Biên dịch: `Cmd/Ctrl+Enter` gửi, `Cmd/Ctrl+S` lưu (không mở Save Webpage),
  `Cmd/Ctrl+F` mở Tìm kiếm, `Esc` đóng dialog.
- [ ] Gõ filter model loại đúng model đang chọn → badge `"đang dùng X (ẩn bởi lọc)"`
  hiện, model **không** bị đổi lặng lẽ; xóa filter → badge mất.

### B4. Selection dùng chung (bước 6a)
- [ ] Tick 2 file ở Biên dịch-Nguồn → sang Công cụ (tab Nguồn) → còn tick, không
  phải chọn lại; chạy Convert trên lựa chọn đó được luôn.
- [ ] Đảo tab Nguồn↔Kết quả → selection **giữ** (trước đây mất).
- [ ] Đổi project (qua B8) → selection sạch.
- [ ] Shift-click chọn dãy ở cả 2 trang còn đúng.

### B5. Tìm kiếm/lọc sau refactor (hồi quy)
- [ ] Filter keyword + sắp xếp + "Chọn hết" ở Biên dịch đúng như cũ.
- [ ] Scope Công cụ (`Đã chọn N file`, `(+N nữa)`) + prefill tên ghép `_gop` đúng.

### B6. Nav 1-project (bước 6b — soi kỹ, từng crash boot lúc làm)
- [ ] Click tên project ở card → vào Biên dịch, header hiện đúng tên + file load.
- [ ] Nút "Đổi dự án" → về tab Dự án. Nút ↻ tải lại file.
- [ ] Sidebar Biên dịch khi đang ở project → mở đúng project; khi chưa có project
  (xóa `ct_proj` trong DevTools → F5) → về tab Dự án + toast "Chọn dự án…".
- [ ] Xóa/archive project đang mở ở tab khác → quay lại Biên dịch: nhãn về
  "Chưa chọn dự án" + toast (không kẹt tên ma).
- [ ] Đổi tên project (info) → Biên dịch vẫn giữ đúng project.
- [ ] Pane đang sửa dở → bấm card project khác → **hỏi** chuyển/ở lại; Cancel ở lại đúng.
- [ ] F5 ở tab Biên dịch → mở đúng project + đúng tab (nhớ `ct_view`).

### B7. Dịch + merge + cancel (bước 7 — refactor lõi, ưu tiên cao nhất)
- [ ] Dịch 1 file nhiều chunk: tiến độ `chunk i/n · attempt · key` chạy đủ, done,
  file `results/` đúng nội dung.
- [ ] Merge 2 file: tách đúng về từng file; cố tình để AI làm mất marker 1 file
  (hoặc file rất ngắn) → tên file kèm `"— gán theo vị trí, kiểm tra lại"` + dòng
  cảnh báo mở Diff.
- [ ] Cancel giữa phiên (file to): báo hủy, không file dở, phiên sau chạy ngay
  (lock đã thả — thử Gửi lại tức thì, không 409).
- [ ] File bytes lỗi (`printf '\xff\xfe\x80' > sources/xau.md`): Gửi → toast/400-404
  `"File không phải UTF-8 hợp lệ…"`, không phiên dịch nào chạy.

### B8. Cấu hình + provider (bước 4, 5, 8c — hồi quy)
- [ ] Đổi provider/model/prompt rồi dịch: đúng provider đã chọn (không fallback).
- [ ] Cấu hình → "Lấy danh sách mới" (model live) + bật/tắt plugin + Lưu prefs:
  xong F5 vẫn còn; có file `.bak` cạnh `providers.json`/`config.json`/`plugins.json`.
- [ ] Upload file (kéo-thả + nút chọn): tên tiếng Việt lên đúng, trùng tên tự
  `_conflict`, không crash.

### B9. Nhật ký + Tài liệu (hồi quy nhanh)
- [ ] Tab Nhật ký: Lọc → Copy → Xóa log Tool hoạt động.
- [ ] Tab Tài liệu: cây `archive/...` hiện nhóm thư mục (sau dọn docs), mở file đọc được.

Ghi chú khi test: nếu đỏ ở B7, báo đúng mục + chụp terminal server (lỗi backend in
ra console `python main.py`); nếu đỏ UI, báo mục + thao tác click trước đó. Không
cần test lại những gì suite đã khóa (ghi ở §A từng bước).
