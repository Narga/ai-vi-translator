# LỘ TRÌNH PHÁT TRIỂN TƯƠNG LAI (FUTURE ROADMAP)
> **Tài liệu**: Lưu trữ các tính năng nâng cao được dời lại từ Phase 1 & Phase 2 nhằm giữ cho lõi gửi–nhận của dự án luôn tinh gọn, nhẹ và không phát sinh lỗi.  
> **Địa chỉ**: `docs/ROADMAP.md`
> **Phiên bản**: v3.6.0 (27/09/2026) — Tên dự án + slug không dấu & gọn header Biên dịch (nhãn hiện tên sách, `PUT .../info` đổi slug theo tên, khối info 2 dòng; hồ sơ review `docs/30_*`, `docs/31_*`, `docs/32_*`); backlog chuẩn ở `docs/BACKLOG.md`; style guide `docs/23_UI_STYLE_GUIDE.md`.

---

## ★ VIỆC CẦN LÀM TIẾP THEO (sống — gộp trùng lặp, cập nhật mỗi release)

> Chi tiết & điều kiện: `docs/BACKLOG.md` (nơi duy nhất ghi việc chưa làm). Litmus test trước mọi mục mới (manifesto §5).

- [ ] **ĐANG THI CÔNG: Cải tạo trực tiếp WebUI (`docs/32_*` v3.2, cập nhật 02/10)**: branch `refactor/webui-unified-workspace`, suites xanh (265 pytest + 42 node). Đã xong: helper thuần + SSE (single-source classic qua `tests/classic_loader.mjs`), `<textarea>`, run guard + dirty guard + `AbortController`, đối chiếu đĩa khi mất sự kiện terminal (`reconcileAfterRun`, không thêm API), layout 50/50 + full-view + responsive, refresh giữ project, `goWS` qua `showView()`. Giữ nguyên theo quyết định người dùng: tabs Nguồn/Kết quả, batch rename, trang `#v-tools`, nút sidebar "Biên dịch". Hoãn: highlight toàn văn tìm kiếm, checklist browser tay, full-ESM. Đã chính thức chọn `32_*`, hủy bỏ `31_*` và đánh dấu superseded `27_*`.
- [ ] **Nợ test tay v3.6.0**: đổi tên sách → slug đổi thật trên trình duyệt (F5 sau rename, đổi project giữa chừng với pane bẩn, tạo trùng tên → `…_2`, project slug Unicode cũ vẫn mở được); header Biên dịch với tên sách/file dài (ellipsis, wrap, không tràn).
- [ ] **Test tay trên trình duyệt thật — checklist B1→B9** (`docs/28_*` §B): auto-save + gửi 1 file, nút Dịch lại, phím tắt Cmd/Ctrl+Enter/S/F/Esc + badge filter-model, selection dùng chung Biên dịch ↔ Công cụ, tìm/lọc hồi quy, nav 1-project (vùng từng crash boot — soi kỹ), dịch nhiều chunk + merge + cancel, cấu hình/provider/upload, tab Nhật ký, tab Tài liệu.
- [ ] **Dọn `#v-tools` — gộp trong Bước 4 của `docs/32_*`**: xóa `<section id="v-tools">`, sidebar `data-v="tools"`, `_toolList` / `loadToolFiles` / `loadToolPanel` trong `web/js/tools.js` + `web/js/init.js`; viết lại test theo UI gộp.
- [x] ~~**Workbench biên tập & xử lý AI** (`docs/27_*`)~~: Đã bị thay thế (superseded) bởi `docs/30_*` và `docs/32_*` (hợp nhất vào Workspace, không làm trang riêng).
- [ ] Rà soát toàn bảng 52 dòng endpoint trong `docs/04_PHASE_2_LEAN_WEBUI_AND_BEYOND.md` với `main.py` hiện tại (3 dòng `side=` của `DELETE .../files` / `POST .../rename` / `GET .../file` đã cập nhật ở 3.5.0; phần còn lại chưa đối chiếu 1:1).
- [ ] Test tay còn nợ từ các phiên trước (nguồn: §14, §13, §12, §4 dưới đây + `docs/BACKLOG.md` P3): responsive nhiều độ phân giải (breakpoint 820px); vòng export→import và archive→restore trên file thật + project 50–100MB; mở `.epub` trong Sigil/Calibre; tab Nhật ký sau F5 + Copy + Xóa.
- [ ] P3 — chỉ làm khi cần (`docs/BACKLOG.md`): token/chi phí ước tính trong dialog Gửi AI; dry-run + undo `.bak` cho find-replace; glossary UI; handoff tóm tắt nối tiếp; trích xuất thực thể/nhân vật.

---

## 16. HOÀN THÀNH v3.6.0 (27/09/2026) — TÊN DỰ ÁN + SLUG KHÔNG DẤU & GỌN HEADER BIÊN DỊCH

- [x] Bỏ nút "Đổi dự án" ở trang Biên dịch (chuyển project bằng sidebar tab Dự Án, gỡ hàm `goProjects()` chết theo); nhãn `#wProjName` dời lên cùng hàng cụm info Prompt, hiện **tên sách** qua map `_projTitles` + `paintProjName()` thay vì slug.
- [x] Slug ASCII không dấu (`core/fileops.slugify`: NFD khử dấu + `đ→d`, chỉ `[a-z0-9_-]`; trùng tên → `…_2`, `…_3` như cũ); `PUT .../info` đổi tên sách thì đổi luôn slug thư mục (dời thư mục + `UPDATE projects/files`/manifest/nhật ký, trả slug mới; sửa author/mô tả giữ slug; 409 khi đang dịch).
- [x] Cụm info Prompt + file gộp 1 khối 2 dòng (`#wInfoBar` column, mỗi dòng ellipsis; header cho wrap, `#wProjName` flex co giãn) — tên sách/file dài không tràn hay che nhau.
- [x] Hồ sơ review mới (chưa thi công, chờ duyệt): `docs/30_*` đánh giá luồng Dự án → Biên dịch, `docs/31_*` kế hoạch UI `wui/`, `docs/32_*` kế hoạch cải tạo trực tiếp `web/` (xem mục ★ đầu file để chốt hướng).
- [x] Test: `test_slugify_ascii_no_diacritics`, `PUT /info` rename e2e trong `test_project_create_info_and_cards`, hygiene khóa layout 1-khối-2-dòng + nhãn tên-sách, `test_boot.mjs` assert `projTitle()`.

---

## 15. HOÀN THÀNH v3.5.0 (25/09/2026) — TÁI CẤU TRÚC LÕI 8 BƯỚC & GỘP CÔNG CỤ FILE VÀO CỘT TẬP TIN (hồ sơ `docs/28_*`, `docs/29_*`)

- [x] **Bước 1** — UI auto-save: 1 file gửi ngay không dialog, message đúng `"✅ Xong! Đã lưu vào results/<file>"`, gỡ `POST /api/save` thừa (trước ghi đè `chunk_count` thật thành 0), gộp 2 nút Dịch lại/Xóa trắng còn 1.
- [x] **Bước 1+** — Phím tắt Cmd/Ctrl+Enter (Gửi) / +S (Lưu) / +F (Tìm) / Esc (đóng dialog) + badge `"đang dùng X (ẩn bởi lọc)"` chống reset model lặng lẽ.
- [x] **Bước 2** — `PRAGMA busy_timeout=5000` cho cả 2 SQLite (`app_db`, `log_db`); WAL hoãn theo quyết định.
- [x] **Bước 3** — Test contract viết trước: `tests/test_ai_contract.py` (2 client × 7 case) + mở rộng `test_server.py` (thứ tự SSE, thả lock, no-partial, `chunk_count` thật).
- [x] **Bước 4** — `atomic_write_json()` (`core/fileops.py`, validator object, giữ mode file, backup `.bak` best-effort) cho `providers.json`/`config.json`/`plugins.json`; xóa 5 accessor `keys.json` chết, **giữ `_migrate_legacy`**.
- [x] **Bước 5** — `BaseAIClient` (`core/ai_base.py`) + `AIResponseError(code)` (`EMPTY/SAFETY_BLOCK/BAD_SCHEMA`) thay check chuỗi; 2 client còn 55 + 46 dòng hook.
- [x] **Bước 6a** — Selection dùng chung: store trung tâm key = project+side (`web/js/app.js`), factory `createFileList()` (`web/js/batch.js`); hết 2 Set song song Biên dịch/Công cụ.
- [x] **Bước 6b** — Nav 1-project: bỏ dropdown `wProj` (đổi thành nhãn + nút "Đổi dự án"), sidebar mở đúng project đang làm, guard project mất + confirm khi pane còn nháp.
- [x] **Bước 7** — Tách `core/translate_service.py` (đi phối split/prompt/run/persist, persist là callback), `main.py` 1.605 → 1.434 dòng; gộp 2 closure `emit()` trùng thành `Handler._emit_sse`.
- [x] **Bước 8a** — Strict UTF-8 (**đổi hành vi có chủ đích**): `read_source` từ chối file lỗi encoding (contract 404 giữ nguyên, message ổn định + hướng dẫn cứu dữ liệu), `run.py` exit 1.
- [x] **Bước 8b** — Upload dùng chung `self._parse_multipart` (boundary từ header), bỏ `rsplit` đoán mò.
- [x] **Bước 8c** — Tách `core/provider_catalog.py` (6 hàm đọc model catalog, `provider_manager` −200 dòng).
- [x] **Bước 8d** — Cờ merge-guessed: `split_output` trả `(dict, guessed)`, file mất marker được gắn `"— gán theo vị trí, kiểm tra lại"` + cảnh báo mở Diff.
- [x] **Gộp file-list** (`docs/29_*` Bước 0→4): `#wFilesWrap` là SSOT; 4 nút Ghép/Chia/Đổi dạng/EPUB + 4 `<dialog>` ngay cột Tập tin, helper chung `web/js/filetools.js`; backend plugin giữ nguyên.
- [x] Tính năng UI người dùng: shift-click chọn dãy 2 list, pane nguồn thành editor `contenteditable`, nút Copy/Tải về ở cả 2 pane, xóa/đổi tên theo `side=sources|results`, nhớ dự án qua F5/restart + hỏi khi còn nháp.
- [x] Sửa lỗi: `esc()` dùng chung bị xóa nhầm làm trắng trang Dự án (khóa bằng `test_boot.mjs`); boot retry ~8s chờ server; `goWS` gọi `setProject` trước.
- [x] **Dọn tài liệu (không xóa file nào)**: `docs/wip/` giải thể → `docs/archive/{plans-done,reference,reports,superseded,wip}`; `docs/BACKLOG.md` thành backlog duy nhất; thêm `docs/25`–`docs/29`.
- [x] Nâng `.gitignore`: `config/*.bak` (chặn `config.json.bak`/`plugins.json.bak` lọt vào git) + cache công cụ/IDE/build artifact.
- [x] Bộ test: bàn giao 260 → nay **263 passed**, node `.mjs` 4/4, `node --check` toàn bộ JS sạch.

---

## 14. HOÀN THÀNH v3.4.1 — CHUẨN HÓA STYLE GUIDE & HIỆN ĐẠI HÓA TOÀN DIỆN WEBUI (hồ sơ `docs/23_UI_STYLE_GUIDE.md`)

- [x] Soạn thảo đặc tả `docs/23_UI_STYLE_GUIDE.md`: chuẩn zero-animation, design tokens, typography Inter/JetBrains Mono, component controls 34px, checklist chuẩn cho các tính năng mới
- [x] Redesign toàn diện giao diện WebUI (Cấu hình AI, Biên dịch, Dự án, Công cụ, Prompt, Nhật ký, Tài liệu) theo chuẩn Style Guide: tối giản, sắc nét, zero-animation, 100% vanilla CSS
- [x] Tái cấu trúc layout trang Công cụ plugin (#v-tools): hàng trên cùng full-width chia đôi (trái: Phạm vi, phải: Kết quả), khối Tập tin cuộn độc lập ngang bằng chiều cao tác vụ, tách Chia/Ghép thành 2 thẻ tạo lưới 2x2 cân xứng
- [x] Cân xứng footer sidebar: di chuyển thông tin server/phiên bản (`#srvInfo`) xuống dưới nút Khởi động lại server và căn giữa
- [ ] **Việc cần làm tiếp (test tay — đã gộp vào mục ★ đầu file)**: Kiểm tra trực quan hiển thị trên nhiều độ phân giải màn hình khác nhau (responsive breakpoint 820px)

---

## 13. HOÀN THÀNH v3.4.0 — NHẬT KÝ VẬN HÀNH + ĐÁNH BÓNG UI (hồ sơ `docs/archive/wip/del_PLAN_LOG_MINIMAL.md`)

- [x] `workspace/logs.db` riêng (`core/log_db.py`, 1 bảng `events`, cap 1000, xóa+VACUUM) + log tool khi kết thúc action
- [x] View Nhật Ký riêng trên Sidebar (gộp tool+AI, hiện tất cả, sort chung, scroll, lọc client, Copy, xóa log Tool)
- [x] Dọn `runs` mồ côi khi xóa/archive/file-lẻ/sync khởi động (không cap `runs`, không VACUUM `app.db`)
- [x] Prompt mở ngay + dirty-check, dropdown hiện title, icon SVG, khối biến prompt (229 tests PASS)
- [ ] **Việc cần làm tiếp (test tay — đã gộp vào mục ★ đầu file)**: tab Nhật Ký sau F5 + Copy + Xóa trên trình duyệt thật; vòng export→import và archive→restore trên file thật (`docs/archive/plans-done/22_*` DoD còn dở từ v3.3.0)

---

## 12. HOÀN THÀNH v3.3.0 — PORTABLE PROJECT PACKAGE (hồ sơ `docs/archive/plans-done/22_*`)

- [x] `project.json` manifest cốt lõi (ghi trước DB, đọc ưu tiên trước DB, validate khoan dung)
- [x] `require_project_dir()` cho luồng đọc (hết project ma); `POST .../reindex` quét lại files rows
- [x] Export/import portable (cancel/rename/replace), archive auto-unique, kho xem/tải/khôi phục/xóa (restore = import)
- [x] Boot migration manifest thiếu + dọn DB rows mồ côi; bảng Lịch sử chạy gỡ khỏi trang Dự Án
- [x] Sửa Corrupted Content khi tải file tên tiếng Việt (RFC 6266); dialog Kho 75% màn hình
- [ ] **Việc cần làm tiếp (test tay — đã gộp vào mục ★ đầu file)**: vòng export→import và archive→restore trên file thật + project 50–100MB (`docs/archive/plans-done/22_*` DoD)

---

## 11. HOÀN THÀNH 3a+ — WORKSPACE REWORK (chi tiết: `docs/archive/plans-done/15_*`, CHANGELOG `[3a+]`)

- [x] `core/fileops.py`: `guard_name`/`unique_name` (`_conflict`)/`read_text_strict`/`write_bytes_no_overwrite` + ranh giới 5 vùng `main.py`
- [x] Upload theo tab (không gate ext, raw bytes) + rename đơn/batch (preview, `{N}` bắt buộc, lỗi cô lập, không auto-sync/ghi đè)
- [x] Find/replace `skipped`/`errors`, binary strict, sorted, all-or-nothing từng file
- [x] Toolbar SVG + tabs + filter + selection Set + `<dialog>` + status dot + khóa toolbar khi dịch
- [x] Prompt mặc định (prefs, ✓ đầu list, bất khả xóa/đổi) + backup vào dự án
- [x] Nút Gửi AI + dialog 2 chế độ; merge tách đúng về từng file + tự lưu; terminal log; abort thật giữa request
- [x] Project metadata + cards mới (progress bar, info dialog, archive icon)
- [x] Tests + docs (92 tests PASS lúc đóng)

---

---

## 10. HOÀN THÀNH 3a — HOÀN THIỆN UI (chi tiết: `docs/archive/plans-done/11_*`)

- [x] Tách frontend: `web/css/app.css` + `web/js/` theo trang, MIME map + test, `readSSE`/`toast` dùng chung
- [x] Cards/tokens đồng bộ 4 trang (grid, chips, table-minimal, tracked-labels)
- [x] Prompt: đổi tên, xóa, backup 1 endpoint chung vào `assets/prompts/`
- [x] Archive dự án (zip + xóa + dọn db)
- [x] Hủy phiên giữa chunk + thanh tiến độ (chunk/attempt/key/file/giây)
- [x] Lịch sử chạy (`runs.file_id` + `GET /api/history` + bảng Projects)
- [x] Find/replace phạm vi tất cả file + tabs Nguồn/Kết quả + layout fluid
- [x] Nút restart + version/health + nhớ tab (manifesto v2.5 §9)
- [x] Tests + docs + CHANGELOG 3.0.0

---

## 9. HOÀN THÀNH v2.6 — Stabilization & File Management

- [x] Atomic write toàn repo (`core/file_handler.atomic_write_text`) cho output/config/prompt
- [x] Error taxonomy chuẩn (`core/errors.py`, `docs/02` §5.1): 429 đổi key / network+5xx retry cùng key ≤2 attempt/chunk / 401/404+rỗng+malformed dừng ngay
- [x] SSE `progress` event (chunk/attempt/key) — UI quan sát tiến độ
- [x] Contract prefs duy nhất (`normalize_prefs`) cho `get_config()` + `PUT /api/settings`
- [x] 4 endpoint file mới: `GET .../file`, `DELETE .../files`, `POST .../rename`, `DELETE /api/projects/{slug}` (409 khi đang dịch)
- [x] Thư mục kết quả `translated/` → `results/` + tự migrate file cũ
- [x] Trang Dự Án chỉ còn cards (số file nguồn/kết quả, tiến độ, mở workspace, xóa)
- [x] Workspace 3 cột: file sources/results + dual editor, click-load cùng tên, lưu `results/`
- [x] Tìm/thay thế kiểu Sigil (regex, hoa/thường, cả từ, `$1`)
- [x] Tests mới (`core/errors.py`, `tests/test_translate_flow.py`, `tests/test_config.py`, `tests/test_file_handler.py` case crash atomic + migration)
- [x] Manifesto v2.4 (READ-FIRST + local-first security + contract runtime SSOT)
- [x] CHANGELOG v2.6.0

---

## 8. HOÀN THÀNH v2.5 — Trang Cấu Hình Redesign

- [x] 5 khối UI (Providers / Model / Thinking / Tuning / Lưu riêng)
- [x] CRUD provider OpenAI-compatible (`POST /api/settings/providers`, `DELETE /api/settings/providers/{id}`)
- [x] Model metadata + `GET /api/settings/model-info` (input/output/context/quota/docs)
- [x] Thinking 4 mức (OFF/LOW/MEDIUM/HIGH) cho Gemini, OpenAI-compatible bỏ qua
- [x] Prefs: `max_chunk_chars`, `api_delay_seconds` (mặc định 2s), `timeout_seconds` có label + đơn vị
- [x] Lọc model Bao gồm/Loại trừ ở cả Settings lẫn Workspace
- [x] Tests + docs + CHANGELOG

---

## 1. PHÂN TÍCH SO SÁNH VỀ TÍNH NĂNG CHECKPOINT (LƯU TẠM TIẾN TRÌNH)

### 1.1. So Sánh Hai Cách Tiếp Cận

| Tiêu chí | **Phương Án Hiện Tại: Không Checkpoint (Minimalist Gửi–Nhận)** | **Phương Án Tương Lai: Có Checkpoint (Lưu Tạm Từng Chunk)** |
| :--- | :--- | :--- |
| **Bản chất** | Một phiên gửi–nhận trực tiếp. AI trả lời chunk nào thì giữ trong RAM, dịch xong toàn bộ chunk của file thì ghép lại và lưu thành file `.md`/`.txt`. | Ghi tạm từng chunk đã dịch vào database SQLite hoặc file JSON tạm. Nếu rớt mạng ở chunk 5, lần sau đọc lại chunk 1–4 và chỉ dịch tiếp từ chunk 5. |
| **Độ phức tạp code** | **Rất thấp (0 dòng code lưu trạng thái)**. Không lo lỗi khóa DB (Database Lock), không lo xung đột ghi file. | **Cao**. Phải thêm logic kiểm tra chunk nào đã dịch, xử lý file dở dang, xóa checkpoint khi xong, phục hồi khi crash. |
| **Giao diện WebUI** | Cực nhẹ, phản hồi tức thì, không có bảng điều khiển Resume / Recovery rườm rà. | Cần thêm UI hiển thị tiến trình phục hồi, nút "Dịch tiếp" hoặc "Dịch lại từ đầu". |
| **Khi gặp lỗi** | Dừng lại, báo lỗi rõ ràng. Người dùng xem lại mạng/key rồi bấm nút **[Gửi lại]** hoặc **[Xóa & gửi lại]**. | Tự động hoặc bán tự động nhảy cóc các chunk đã dịch. |
| **Mức độ phù hợp** | **Phù hợp tuyệt đối với mục tiêu gửi–nhận gọn nhẹ của dự án hiện tại**. | Chỉ cần thiết khi người dùng có nhu cầu dịch những file đơn lẻ khổng lồ (>100.000 từ / file). |

### 1.2. Kết luận
Trong Phase 1 và Phase 2, **loại bỏ hoàn toàn Checkpoint** giúp code giảm hơn 40% độ phức tạp, loại bỏ hoàn toàn các lỗi tiềm ẩn về lưu trạng thái. Tính năng này được bảo lưu tại tài liệu này và chỉ xem xét triển khai nếu người dùng thực sự có nhu cầu dịch các tệp khổng lồ trong tương lai.

---

## 2. KẾ HOẠCH SỬ DỤNG SQLITE CHO TƯƠNG LAI

File `workspace/app.db` **đã được tạo từ Phase 1** (v2.3) với 3 bảng `projects/files/runs` để index + log. Trong tương lai (Phase 3 trở đi), SQLite sẽ được tận dụng thêm cho:

1. **Đánh chỉ mục tìm kiếm toàn văn (SQLite FTS5 Full-Text Search)**:
   * Cho phép người dùng gõ từ khóa để tìm kiếm ngay lập tức xem nhân vật hoặc thuật ngữ xuất hiện ở những chương nào trong hàng trăm chương truyện.
2. **Quản lý danh mục dự án lớn**:
   * Khi người dùng tích lũy hàng chục đầu sách với hàng ngàn chương, SQLite giúp tải danh sách dự án tức thì mà không phải duyệt quét ổ đĩa mỗi lần mở app.
3. **Lưu trữ Checkpoint (Nếu kích hoạt lại)**:
   * Sẵn sàng bảng `checkpoints` để lưu tạm các chunk nếu tính năng Checkpoint được kích hoạt.

---

## 3. CÁC TÍNH NĂNG XỬ LÝ TẬP TIN NÂNG CAO (PHASE 4 + BACKLOG — xem docs/archive/superseded/16_NEXT_PHASES.md + docs/archive/plans-done/18_*)

> **Cập nhật:** Batch Search & Replace phạm vi file đã XONG ở 2.6/3a+ (`POST /api/find-replace` + `skipped`/`errors` + dialog). Preview + Doc Viewer → Phase 4 (`docs/archive/plans-done/18_*`). Dry-run counts + undo `.bak` → backlog khi cần.

1. **Bộ công cụ Tìm kiếm & Thay thế Hàng loạt (Batch Search & Replace)** — ✅ DONE:
   * Cho phép người dùng tìm một từ bị dịch sai (ví dụ: tên riêng dịch gượng gạo) và thay thế đồng loạt trên toàn bộ các file bản dịch trong thư mục `results/`.
   * Hỗ trợ tìm kiếm theo chuỗi văn bản thường hoặc biểu thức chính quy (Regex).
2. **Công cụ So Sánh Chênh Lệch Nâng Cao (Diff Viewer)**:
   * So sánh chi tiết từng câu giữa bản gốc và bản dịch, hoặc giữa 2 lần dịch khác nhau (khi đổi prompt).
   * Đề xuất: vendor `diff-match-patch` (1 file ~30KB) + render DIY 2 cột/inline; CodeMirror 6 (`@codemirror/merge`) nếu cần workflow nhận/bỏ chunk; cửa CM6 chỉ khi IME tiếng Việt tái phát.
- [x] Batch Search & Replace (xong 2.6/3a+)
- [x] Diff Viewer (backlog khi cần — vendor `diff-match-patch` khi có nhu cầu thật) — **Hoàn thành Phase 4**: vendor `diff_match_patch.js` (78KB, sha256 `9a79cf03…7e4a3`, Apache-2.0) commit kèm, render 2 cột/liền mạch `<dialog>`, timeout 2s.

---

## 4. CÔNG CỤ EPUB & CHUYỂN ĐỔI ĐỊNH DẠNG 2 CHIỀU (PHASE 5 — ✅ HOÀN THÀNH v3.2.0, hồ sơ `docs/archive/plans-done/20_*`)

1. **Đóng gói sách EPUB tối giản** (plugin `epub`, artifact trung gian để biên tập tiếp trong Sigil):
   * Chỉ nhận đầu vào là các file text (`.txt`, `.md`, `.html`), tự động ghép thành sách `.epub` tiêu chuẩn có mục lục TOC; title/author từ project info.
2. **Chuyển đổi định dạng văn bản 2 chiều** (plugin `convert`, `core/convert.py`):
   * `Markdown (.md)` $\longleftrightarrow$ `Text thuần (.txt)`.
   * `HTML (.html)` $\longleftrightarrow$ `Markdown (.md)`.
   * Áp dụng cho cả thư mục `sources/` và thư mục `results/`; tùy chọn xóa file gốc.
3. **Chia/Ghép file** (plugin `splitmerge`): chia theo `max_chars` (ngắt tự nhiên, luôn ≤ max) + ghép cơ học (thứ tự chọn/A–Z, nối `\n\n`).
4. **Trang Công cụ riêng** ở sidebar: file list + selection độc lập, form theo `fields` khai báo, `toolLog` per-file.
5. **Việc cần làm tiếp (test tay, `docs/archive/plans-done/20_*` §13 T1–T16 — đã gộp vào mục ★ đầu file)**: mở `.epub` trong Sigil/Calibre, convert/split/merge trên file thật.

---

## 5. HOÃN DÀI HẠN — HIỆU QUẢ THẤP, CHƯA CẦN (quyết định user, như OCR)

> Tóm tắt nối tiếp, trích xuất thực thể, glossary UI: chi phí cao hơn lợi ích đo được.
> Giữ phân tích dưới đây để sau này khỏi nghiên cứu lại; chỉ làm khi có nhu cầu thật.

1. **Tự động tóm tắt chương trước (`previous_chunk_handoff` - Kế thừa từ silaBook)**:
   * Thiết kế đã phân tích: sau mỗi chunk, cùng model đang dịch tóm tắt 3 câu
     (template `prompts/summarize_3sent.txt`), vá vào `{{previous_summary}}` của prompt
     chunk kế; template không có placeholder thì prepend `Bối cảnh đoạn trước: ...`;
     tóm tắt lỗi → fallback 2 câu đầu, **không dừng phiên**; tắt ở merge mode
     (chunk gộp rò bối cảnh giữa các file). Ước lượng ~50 dòng + tests.
   * **Model-riêng-cho-tóm-tắt (+~120 dòng, ~3x):** resolve + build client thứ hai
     (2 rotation state độc lập), dialog thêm 2 select explicit provider/model
     (không fallback ngầm — đúng luật), quy lỗi SSE theo provider, cờ CLI, tests ×2.
     Lý do duy nhất để làm: tiền/tốc độ (model rẻ tóm tắt, model đắt dịch) —
     chỉ đáng khi đo được hóa đơn thật. Seam giữ cửa: helper tóm tắt nhận client bất kỳ.
   * Giá phải trả của cả hai: **~2x request/chunk** (tiền + thời gian + nguy cơ 429).
2. **Công cụ Trích xuất Thực thể & Nhân vật tự động**:
   * Quét các chương truyện nguồn và tự động trích xuất danh sách nhân vật, môn phái,
     địa danh vào file `workspace/projects/{slug}/assets/glossary.txt`
     (đường dẫn chuẩn duy nhất, chốt v2.3). Backend lọc theo chunk đã có
     (`_glossary_for_chunk` trong `main.py`); chỉ thiếu UI sửa — để sau cùng vì
     chất lượng trích xuất tự động thấp, sửa tay tốn công hơn lợi.

---

## 6. OCR — TẠM HOÃN SANG TƯƠNG LAI XA (KHÔNG LÀM PHASE 1–4)

* Giữ chỗ: nếu sau này thực sự cần, triển khai dưới dạng microservice/tool độc lập `tools/ocr_tool.py` gọi qua API, KHÔNG nhúng Tesseract/Poppler vào lõi hay WebUI.
* Tạm thời dùng công cụ ngoài (Preview, Google Lens/Docs, NAPS2, Calibre) rồi nạp txt/md/html vào `sources/`.

---

## 7. QUYẾT ĐỊNH ĐÃ CHỐT v2.5 (KHỎI TRANH LUẬT LẠI)

* OCR: tạm hoãn vào §6 trên, dùng tool ngoài.
* OpenAI-compatible: đã đưa vào Phase 1, chọn explicit `--provider/--model`, không fallback.
* Plugin: plugin thật tối giản (registry tĩnh + bật/tắt global, không marketplace/sandbox); prompt mới = thêm file, provider mới = thêm file theo interface.
* Single-user: FULL key hiển thị, sửa/xóa trực tiếp trong UI; model select nhìn thấy được + custom; thinking chỉ Gemini; lọc model client-side ở cả Settings và Workspace.
* `main.py` là điểm vào chính; `run.py` CLI giữ nguyên là entry point được hỗ trợ (quyết định cuối §10.2 `docs/archive/plans-done/17_*` — đã bác đề xuất loại bỏ).
* `config/providers.json` là SSOT provider; `config/config.json` chỉ chứa prefs app (`max_chunk_chars`, `api_delay_seconds`, `timeout_seconds`, `default_prompt`).
* `api_delay_seconds` mặc định 2.0s giữa các chunk chống 429; `timeout_seconds` mặc định 90s.
* Phase chỉ là thứ tự thực hiện, KHÔNG phải phiên bản — chỉ đổi version khi user yêu cầu hoặc thay đổi lớn được duyệt.
* Minimal CSS/JS lib (Pico/Alpine-class) cho phép theo đề xuất duyệt trước (manifesto §9-điểm 2b); framework vẫn cấm.

---

## 8. ĐỀ XUẤT KỸ THUẬT TẠM GÁC (tham khảo sau, không làm ở 3b)

* **`TranslationError` có cấu trúc** (`category: retry_same_key | rotate_key | stop` + provider/model/status/chunk/message): taxonomy đã tập trung ở `classify()`, SSE đã mang attempt/key — chưa có nhu cầu tiêu thụ nên không tạo class. Quay lại khi UI cần dữ liệu lỗi có cấu trúc. (Nguồn: review ngoài 05/09, phản biện tại `docs/archive/plans-done/17_*` §2.3.)