# Changelog

Mọi thay đổi đáng chú ý của dự án được ghi tại đây, theo
[Keep a Changelog](https://keepachangelog.com/vi/1.1.0/) và
[Semantic Versioning](https://semver.org/lang/vi/).

## [Unreleased] — rà soát 33 (kế hoạch 34)

### Added
- Màn hiện tại có `paintDirty()`: tiêu đề cột (`#wSrcName`/`#wOutName`) hiện tên file đang mở kèm dấu `●` khi còn chỉnh sửa chưa lưu; cập nhật sau khi lưu, nạp lại, hoàn tất dịch/gộp.
- `tests/test_send_gate.mjs`, `tests/test_wsopen_guard.mjs`, `tests/test_filetools_guard.mjs`, `tests/test_prompts_settings.mjs`: test hành vi cho single-flight gate, dirty guard `wsOpen`, file tools guard, cảnh báo key + prompt trùng tên.
- `askDirty` nhận `okLabel` (nhãn nút xác nhận, dùng cho "Ghi đè" của prompt).
- `:focus-visible` cho control chính; `role="status"`/`aria-live="polite"` cho `#wMsg`, `#wProg`, toast.

### Changed
- Mọi đường gửi AI (`startTl`, `sendOpen`/`sendGo`, `wsBulkTranslate`, `wsMergeTranslate`) đi qua một cổng single-flight (`reserveSend`/`releaseSend`/`enterRun`/`resetRun`): chiếm slot đồng bộ trước `await` đầu tiên, giữ cổng trong lúc dirty guard và `sendDlg` đang mở, nhả cổng khi hủy/đóng dialog/lỗi/kết thúc; `rejectWhileRunning()` chỉ còn là check UX.
- Dirty guard dùng chung `guardBeforeSend()`: một hộp thoại cho cả hai pane, `Lưu` lưu `sources` rồi `results`; `wsOpen` cũng hỏi trước khi mở file khác nếu pane đang bẩn (bulk/find-replace truyền `skipDirtyGuard:true`).
- `filetools` (`merge/split/convert/epub` Open/Go) gọi `rejectWhileRunning()` đầu hàm; `setRunning` chỉ còn một định nghĩa trong `workspace.js`, bỏ selector `[data-act]`/`[data-run-lock]` (không chặn nhầm nút Export card dự án).
- `newPrompt` hỏi xác nhận khi trùng tên prompt hiện có thay vì ghi đè im lặng; `savePrompt`/`loadPrompt` bắt lỗi và toast.
- OpenAI-compatible vẫn lưu `api_key` = dòng đầu (schema không đổi) nhưng báo rõ "chỉ dùng 1 key — chỉ dòng đầu được lưu" khi nhập nhiều dòng.
- `docs/04_*` đóng băng thành tài liệu tham khảo; `docs/31_*` đánh dấu HUỶ (thay bằng `docs/32_*`).

### Fixed
- Merge: `execute_merge` bỏ qua phần rỗng (cả `failed` lẫn `partial`), không ghi đè bản dịch cũ bằng nội dung rỗng.
- SSE translate/merge: luôn thả `_translate_lock` trong `try/finally` khi `prepare_*` ném lỗi; lỗi đọc file (`OSError`/`UnicodeDecodeError`) trả 400.
- `core/app_db.py` `file_id()` dùng đúng `db_path` truyền vào (`with db(db_path)`) thay vì bỏ qua tham số.
- Cấu hình: `save_config` giữ `ValueError` khi dữ liệu sai (API trả 400 thay vì 500); `update_provider_keys_and_model` validate `api_keys` phải là danh sách chuỗi.
- Cài đặt: đổi `#sProvSel` nạp lại chi tiết provider (thiếu `onchange`).
- Xoay key: gặp 429 không quay lại key đã 429 trong cùng chunk (chỉ tiến chỉ số); timeout retry cùng key tối đa thêm 1 lần (tổng 2 attempt), không đổi model/provider.

## [3.7.0] - 2026-10-02 — An toàn gửi–nhận + textarea + dọn legacy (kế hoạch 32, giữ tabs)

> Hồ sơ: `docs/32_*` v3.2 (§1.1: 8 điểm P0 chặn Bước 1).

### Added
- `tests/test_sse_parser.mjs` (12 test: CRLF, fragmentation, flush `TextDecoder`, cắt giữa byte UTF-8/emoji), `tests/test_workspace_pure.mjs` (10 test pair/filter/selection, nạp từ `batch.js` qua `tests/classic_loader.mjs`), `tests/test_translate_guard.mjs` (6 test khóa preparing/guard dirty/AbortController), `tests/test_textarea_migration.mjs` (6 test textarea), `tests/test_boot_restore.mjs` (refresh giữ project).
- Dialog 3 lựa chọn `#dirtyDlg` (Lưu/Bỏ thay đổi/Hủy, Esc = Hủy an toàn); wrapper `#editorCols` (`#colSrc`/`#colRes`); nút full-view kết quả `#btnFullRes`.

### Changed
- Editor `#tSrc`/`#tOut` chuyển từ `div[contenteditable]` sang `textarea.pane`; đọc/ghi qua `.value` (`paneGet/paneSet`, tương thích fallback); paste plain-text tại caret (giữ undo native); find/replace dùng `setSelectionRange` (bỏ `<mark>`/`execCommand`); sync-scroll theo tỷ lệ + khóa đệ quy.
- `readSSE` giữ nguyên payload `{error, cancelled}` (sửa lỗi rút gọn mất flag hủy), `TextDecoder('utf-8', {stream:true})` + flush EOF, `releaseLock` trong `finally`.
- Luồng gửi đơn: khóa `_runState=preparing` đồng bộ trước mọi `await`; nguồn dirty thì save internal; kết quả dirty thì hỏi Lưu/Bỏ/Hủy; stream gom vào buffer (không xóa/ghi editor giữa chừng, chỉ swap sau `done`); hủy bằng `AbortController` + `POST /api/translate/cancel`, báo “Đã hủy (giữ kết quả cũ)”.
- Batch: `AbortController` per-run, dừng giữa file khi hủy, báo đúng số file đã xong; merge không xóa editor khi stream.
- CSS: hai editor 50/50 + responsive `<1180/<960px` (màn hẹp sidebar tự thu thành icon), nút full-view kết quả (`body.resfull` ẩn cả khối tập tin lẫn cột nguồn), `body.running [data-run-lock]` chỉ là lớp visual (guard thật là JS `rejectWhileRunning`).
- Dialog Tìm kiếm bố cục lại theo hàng (phạm vi → từ khóa + nút Tìm kiếm → thay thế → options → điều hướng): nút `Tìm kiếm` cạnh ô từ khóa (tìm từ đầu), `Tìm lên`/`Tìm xuống`, `Thay thế`; danh sách vị trí `#fHits` (dòng + snippet, click nhảy tới) thay cho highlight toàn văn — rẻ, không overlay, không chạm editor.
- 02/10: dialog modal chuyển thành panel fullwidth `#findPanel` trên nhật ký (toggle từ nút/Ctrl+F/Esc, hàng action 1 dòng, wrap màn hẹp); highlight toàn văn bằng lớp nền backdrop mirror (`.edwrap` + `.hlback`, `<mark>` tối đa 1000, chỉ bật khi tìm kiếm, ẩn khi gõ IME).

### Fixed
- Tưởng lỗi nhưng đĩa đã lưu (02/10): server persist TRƯỚC emit `done`, client lỡ terminal là kết luận sai. Thêm đối chiếu `reconcileAfterRun` (1 GET file có sẵn, so buffer đủ chunk với đĩa): khớp → báo xong + nạp bản mới (kể cả vừa bấm Hủy cũng nói rõ "đã lưu trước đó"), khác → nút "Nạp lại kết quả", 404/lỗi → giữ nguyên báo lỗi. Không thêm API/endpoint/schema. Sửa luôn `reloadResult` dùng `_wsSrc` (bug `_wsDoc` ma, hàm đang chết).
- Refresh (F5) mất project đang làm → file list trắng: `listProjects()` gọi `persistProj()` vô điều kiện, ghi đè `ct_proj` đã lưu thành rỗng trước khi `bootProject()` kịp đọc. Chỉ persist khi `_curProj` khác rỗng (khóa bằng `tests/test_boot_restore.mjs`).
- Batch/gộp lỗi `progPaint is not defined`: hàm này chỉ định nghĩa trong `startTl` ở cả `main` (bug có sẵn — bản cũ chết âm thầm treo nút, bản mới lòi ra nhờ try/catch), đã hoist lên module scope dùng chung single/batch/merge.
- Server in traceback dài khi client ngắt giữa phiên (Hủy/F5): các emit kết thúc (`done`/`error`) chuyển qua `_emit_sse_quiet`, nuốt `TranslateCancelled` khi không còn ai nghe.
- Gửi AI khi kết quả đang chỉnh sửa không còn bị ghi đè ngầm (guard P0-2).
- Hủy giữa chừng không còn báo “Dịch thất bại” (P0-3).
- Thao tác file/upload/đổi tên/xóa/mở file khi AI đang chạy bị chặn ở tầng JS, không chỉ CSS (P0-4).

### Changed (khôi phục khối tập tin cũ theo phản hồi 29/09 — tabs bắt buộc)
- Khôi phục nguyên văn khối tập tin `main`: 2 tab Nguồn/Kết quả (`_wsTab`), xóa theo bên đang xem hoặc cả cặp khi cùng tên, đổi tên 1 file theo bên + hỏi cả cặp / batch rename `rnDlg` đầy đủ, gửi AI theo selection tab Nguồn (1 file gửi ngay, nhiều file chọn gộp/tuần tự), EPUB theo tab Kết quả.
- Điểm mạnh mới được giữ lại (vô hình với thao tác cũ): run guard + `AbortController` + dirty guard `askDirty` + buffer không xóa editor + `readSSE` giữ payload + textarea + fix refresh + full-view kết quả 50/50 + paste giữ undo.
- Logic thuần `pairDocuments`/`selectedSources` sống trong `web/js/batch.js` (single-source, test qua `tests/classic_loader.mjs`), chưa đấu vào UI tabs.

### Changed (Bước 4 — navigation + gỡ legacy, hoàn tất 02/10 theo duyệt)
- Paste plain-text giữ undo: `execCommand('insertText')` (thử `setRangeText` không giữ undo trên Chrome nên chỉ còn fallback).
- Gộp song trùng classic/ESM về một nguồn: xóa `web/js/pure/`, `app.js`/`batch.js` là nguồn duy nhất, test nạp trực tiếp qua `tests/classic_loader.mjs`.
- `goWS()` vào workspace qua `showView()` thay vì giả lập click sidebar.
- 02/10: gỡ nút sidebar "Biên dịch" (vào workspace từ card Dự án) và gỡ trang `#v-tools` + `web/js/tools.js` (công cụ file ở cột Tập tin giữ nguyên); test boot/hygiene viết lại theo.
- 02/10: màn hẹp sidebar thành drawer (nút 3 gạch `#navFab`); xóa CSS chết `#v-tools`; icon mới cho EPUB/merge/wrap/preview theo ảnh duyệt.
- 02/10: nút icon borderless (bỏ viền/hộp, icon 16→20px, hover đủ báo clickable); EPUB icon 100% không viền 28px.

## [3.6.0] - 2026-09-27 — Tên dự án + slug không dấu & gọn header Biên dịch

### Added
- Hồ sơ review mới mặt tiền: `docs/30_*` (đánh giá luồng Dự án → Biên dịch, code tối giản vs UX tối giản), `docs/31_*` (kế hoạch UI mới `wui/` Dự án+ trên branch riêng), `docs/32_*` (kế hoạch cải tạo trực tiếp `web/` trên branch `refactor/webui-unified-workspace`, chốt 5 blocker + mã handoff).

### Changed
- Bỏ nút "Đổi dự án" ở trang Biên dịch (chuyển project bằng sidebar tab Dự Án); tên dự án dời lên cùng hàng với cụm info Prompt (`Prompt chính … ≈ … ký tự/chunk`); nhãn hiện **tên sách** thay vì slug thư mục.
- Cụm info Prompt + file gộp thành 1 khối 2 dòng (mỗi dòng ellipsis, hàng header cho wrap) — tên sách/file dài không còn tràn khung hay che nhau.
- Slug project dạng ASCII không dấu (`Truyện Kiếm Hiệp` → `truyen_kiem_hiep`, trùng tên → `…_2`, `…_3`); đổi tên sách ở dialog Thông tin thì đổi luôn slug thư mục (dời thư mục + cập nhật `projects`/`files`/manifest/nhật ký, trả slug mới; sửa author/mô tả giữ nguyên slug; 409 khi đang dịch).

## [3.5.0] - 2026-09-25 — Tái cấu trúc lõi 8 bước & gộp công cụ file vào cột Tập tin

> Hồ sơ thi công: `docs/26_*` (kế hoạch) → `docs/28_*` (bàn giao + checklist test tay) → `docs/29_*` (gộp file-list).

### Added
- Shift-click chọn dãy file từ trên xuống ở cả 2 danh sách (Biên dịch + Công cụ): click 1 file rồi Shift-click file khác để chọn cả dãy; cả 2 list dùng chung 1 khối render/toggle (`renderFileRows`/`fileListTog`/`fileListSelAll` trong `web/js/batch.js`).
- Pane nguồn (`#tSrc`) thành editor đầy đủ (`contenteditable`, sửa/Ctrl+A/Copy như pane kết quả): paste chặn rich-text + gõ là xả highlight tìm kiếm ở cả 2 pane; nhớ bấm Lưu trước khi Gửi AI vì server dịch file trên đĩa.
- Nhớ dự án đang làm qua F5/restart server (`localStorage ct_proj`; trang Công cụ hưởng ké vì dùng chung selector); project đã mất thì về dòng đầu.
- Hỏi giữ lại khi F5/đóng tab/restart mà pane Nguồn/Kết quả hoặc prompt còn edit chưa lưu (`beforeunload`, chỉ hỏi khi thật sự bẩn).
- Xóa file có lựa chọn rõ: dialog cho chọn chỉ xóa bên đang xem (mặc định, an toàn) hoặc xóa cả cặp cùng tên; API `DELETE .../files` thêm `side=sources|results` optional (vắng = cả cặp như cũ); xóa 1 bên giữ row index.
- Đổi tên 1 file có lựa chọn như xóa: mặc định chỉ bên đang xem, có cặp bên kia thì hỏi cả cặp hay 1 bên; API `POST .../rename` thêm `side` optional (đổi nhiều file vốn đã 1 bên).
- Nút tải về ở cả 2 editor (giữa Copy và Lưu): tải nội dung đang hiển thị về máy client-side; pane còn edit chưa lưu thì hỏi trước (tải bản hiển thị hay hủy để Lưu); header Nguồn có thêm nút Copy.
- Sửa lỗi nghiêm trọng: quản lý dự án trắng trơn sau restart do edit trước xóa nhầm helper `esc()` dùng chung; khóa bằng `node tests/test_boot.mjs` (smoke-test boot-path trình duyệt).
- 4 nút công cụ file ngay tại cột Tập tin (Biên dịch): Ghép/Chia/Đổi dạng mở `<dialog>` riêng, EPUB xác nhận trực tiếp — gom file đã chọn ở tab hiện tại, tên sách + tác giả tự lấy theo dự án (không nhập tay, không còn "trống = cả results/"); dùng chung 1 helper `web/js/filetools.js`, selection trỏ sang file vừa sinh, convert xóa gốc thì gỡ tham chiếu editor kẻo mồ côi; khối bật/tắt plugin (Card E) chuyển sang `settings.js`.
- Khối công cụ file dời cạnh nút Gửi AI (di chuyển cả khối `#wFileTools` được); Ghép/Chuyển đổi dùng radio thay dropdown, Ghép thêm checkbox xóa file gốc (backend `_merge_action` hỗ trợ `delete_source`, chỉ xóa sau khi ghi xong); mỗi dialog có log tiến trình riêng; EPUB mở dialog sửa tiêu đề/tác giả (prefill theo dự án); header cột Tập tin thêm nút tải lại danh sách (trái nút lọc).
- Cờ "gán theo vị trí" khi ghép: file do AI làm mất marker được gắn nhãn `"— gán theo vị trí, kiểm tra lại"` + dòng cảnh báo mở Diff (`split_output` trả `(dict, guessed)`).
- Hồ sơ tài liệu mới mặt tiền: `docs/25_*` (đánh giá toàn diện), `docs/26_*` (kế hoạch 8 bước), `docs/27_*` (đề xuất Workbench — **chưa triển khai**), `docs/28_*` (bàn giao + checklist test tay), `docs/29_*` (gộp file-list); `docs/BACKLOG.md` là backlog duy nhất.

### Fixed
- Bấm tên dự án ở tab Dự án không còn báo oan "Chọn dự án đang làm trước": `goWS` gọi `setProject` trước rồi mới chuyển tab (guard sidebar chỉ cho qua khi project đã set).
- F5/restart server tự mở lại đúng dự án đang làm: boot retry tối đa ~8 giây khi server chưa lên thay vì bỏ cuộc ngay; hết retry mới báo bấm Làm mới.
- Nút tải lại danh sách tập tin dời hẳn vào header cột Tập tin (trái nút lọc), xóa nút `↻` trùng ở hàng tên dự án.

### Changed
- Convert txt/md → html: mỗi dòng không rỗng là 1 `<p>` riêng, bỏ `<br/>` (AI trả về lúc 1 dòng lúc 2 dòng không còn dính khối).
- Preview Markdown tách `\n` đơn thành đoạn trước `marked.parse` để khớp file HTML đã convert.
- **Đổi hành vi có chủ đích:** file nguồn lỗi encoding không còn được dịch với ký tự thay thế `` mà bị từ chối ngay (`read_source` strict UTF-8; API giữ nguyên contract đọc-lỗi → 404, message hướng dẫn lưu lại UTF-8). Cứu dữ liệu cũ: mở file bằng editor (VS Code/Notepad) và lưu lại UTF-8 rồi dịch tiếp; không có convert tự động.
- Gửi AI 1 file không còn mở dialog; kết quả single-file server đã auto-lưu (UI báo đúng, không còn "Bấm Lưu Vào File"); gỡ lệnh lưu thừa sau bulk (giữ `chunk_count` thật trong DB); gộp 2 nút Dịch lại/Xóa trắng thành 1.
- Nav 1-project: bỏ dropdown chọn project ở trang Biên dịch (tên project + nút "Đổi dự án"); sidebar Biên dịch mở đúng project đang làm; đổi tab không xóa selection; selection dùng chung Biên dịch ↔ Công cụ theo project; đổi project luôn xóa selection và hỏi trước khi pane còn nháp chưa lưu.
- Phím tắt trang Biên dịch (Cmd lẫn Ctrl): Enter=Gửi, S=Lưu kết quả, F=Tìm kiếm, Esc=đóng dialog; filter model không còn reset lặng lẽ lựa chọn đang dùng (hiện badge "đang dùng … (ẩn bởi lọc)").
- **Tách lõi:** mới `core/translate_service.py` (đi phối split/prompt/run/persist — `main.py` 1.605 → 1.434 dòng), `core/provider_catalog.py` (đọc model catalog, manager −200 dòng), `core/ai_base.py` (`BaseAIClient` + `AIResponseError(code)` thay check chuỗi); gộp 2 closure `emit()` trùng thành `Handler._emit_sse`.
- **Ghi config an toàn hơn:** `atomic_write_json()` dùng chung cho `providers.json`/`config.json`/`plugins.json` (validator nhận object, giữ mode file, backup `.bak` best-effort); xóa 5 accessor `keys.json` đã chết (giữ `_migrate_legacy` cho máy nâng cấp); cả 2 DB SQLite thêm `PRAGMA busy_timeout=5000` (chờ thay vì ném "database is locked"; WAL hoãn).
- `scan_project_files(slug, max_chars)` thành bắt buộc, `file_handler` không tự đọc config nữa (dứt điểm import vòng `AppConfig`); 3 route import/restore/reindex đọc config 1 lần; upload dùng chung `self._parse_multipart` (bỏ `rsplit` đoán boundary).
- **Dọn tài liệu (không xóa file nào):** 9 plan đã xong → `docs/archive/plans-done/`, spec tham khảo → `archive/reference/`, báo cáo phiên → `archive/reports/`, backlog/proposal cũ → `archive/superseded/`, nháp `del_*` → `archive/wip/`; `docs/wip/` giải thể; `docs/BACKLOG.md` thành nơi duy nhất ghi việc chưa làm.
- Bộ test 237 → **263 passed** (+`test_ai_contract`, `test_translate_service`); thêm smoke-test boot trình duyệt `tests/test_boot.mjs` và `tests/test_sel_range.mjs` (node `.mjs` 4/4, `node --check` toàn bộ JS sạch).

## [3.4.1] - 2026-09-12 — Chuẩn hóa Style Guide & Hiện đại hóa toàn diện giao diện WebUI

### Added
- Đặc tả thiết kế giao diện & Style Guide chuẩn (`docs/23_UI_STYLE_GUIDE.md`): quy chuẩn zero-animation, tokens, typography Inter & JetBrains Mono, kích thước controls 34px và checklist áp dụng.

### Changed
- Thiết kế lại toàn diện giao diện toàn bộ ứng dụng (Cấu hình AI, Biên dịch, Dự án, Công cụ, Prompt, Nhật ký, Tài liệu) theo chuẩn Style Guide mới: tối giản, hiện đại, sắc nét, zero-animation, thuần vanilla CSS.
- Tái cấu trúc layout trang Công cụ plugin (#v-tools): hàng trên cùng full-width chia đôi (trái: Phạm vi & file đã chọn, phải: Kết quả tác vụ), đẩy khối Tập tin xuống dưới ngang hàng với tác vụ và cuộn độc lập, tách plugin Chia/Ghép thành 2 thẻ riêng biệt ("Chia nhỏ file" & "Ghép file") tạo lưới 2x2 cân xứng tuyệt đối với Chuyển đổi và EPUB.
- Nâng cấp chuyên sâu trang Cấu hình AI: đồng bộ chiều cao controls 34px, panel thêm provider hiện đại, textarea API keys monospace, thanh thông số model (#mInfo) dạng chip dashboard, danh sách plugin trực quan.
- Chân Sidebar (`#sideFoot`): chuyển dòng thông tin server/phiên bản (`#srvInfo`) xuống dưới nút Khởi động lại server và căn giữa cân xứng.

## [3.4.0] - 2026-09-12 — Nhật ký vận hành + đánh bóng UI

### Added
- `workspace/logs.db` riêng (1 bảng `events`, cap 1000 dòng, xóa+VACUUM): log tool khi kết thúc action.
- View Nhật Ký riêng trên Sidebar: gộp tool+AI, hiện tất cả, sort chung, khung scroll, lọc client kind/status/từ khóa/ngày, nút Copy từng dòng, xóa log Tool (lịch sử AI giữ lại).
- Khối thông tin 2 biến prompt thật (`{{source_text}}`, `{{glossary_terms}}`) dưới editor Prompt.

### Changed
- Prompt mở ngay khi chọn dropdown (bỏ nút Mở) + hỏi lưu khi editor bẩn.
- Dropdown Biên dịch/Prompt hiện title thay vì slug (value vẫn là slug).
- Icon Sidebar sang SVG đơn sắc, gỡ emoji màu; gỡ nút Công cụ thừa trong Biên dịch.

### Fixed
- Dọn `runs` mồ côi: xóa/archive project và xóa file lẻ kéo theo runs; sync khởi động dọn project mất khỏi đĩa (kèm events theo slug).
- `config/config.json` (prefs local từng máy) gỡ khỏi git + gitignore — app tự tạo mặc định khi thiếu (`core/config.py:_ensure_files`); spec ngoài `23_*` chuyển về `docs/wip/del_` vì không phải đặc tả chuẩn.

## [3.3.0] - 2026-09-11 — Portable Project Package

### Added
- `project.json` là manifest cốt lõi mỗi project (SSOT): ghi manifest trước DB ở create/update/import/restore, đọc ưu tiên trước DB ở list/info.
- `require_project_dir()` cho luồng đọc (hết project ma); `POST .../reindex` quét lại files rows (cặp đủ/done, chỉ-sources/new, chỉ-results/done, binary skip).
- Export/import portable (`GET .../export`, `POST .../import` cancel/rename/replace), archive auto-unique, kho xem/tải/khôi phục/xóa (restore = import).
- Sửa Corrupted Content khi tải file tên tiếng Việt: `Content-Disposition` theo RFC 6266 (filename ASCII đề dấu + `filename*` UTF-8); dialog Kho 75% màn hình, căn giữa.
- Boot migration manifest thiếu + dọn DB rows mồ côi; legacy `_migrate_translated` không chạy ở luồng đọc nữa.

### Removed
- Bảng Lịch sử chạy ở trang Dự Án (endpoint `GET /api/history` + `log_run` giữ nguyên cho debug).

## [3.2.0] - 2026-09-09 — Phase 5 (Plugin công cụ)

### Added
- Cơ chế plugin tối giản (`plugins/__init__.py`): registry tĩnh `_REGISTRY` (allowlist
  built-in, plugin mới mặc định không load), check enabled **trước** import,
  bật/tắt global `config/plugins.json` (đã `.gitignore`, thiếu key/file = bật),
  hot-toggle theo request không restart; `list_status()` trả `{plugins, disabled}`.
- `core/convert.py`: 6 hàm thuần txt/md/html (best-effort, giữ cấu trúc cơ bản —
  heading, bold/italic/code, đoạn văn, xuống dòng ở `br/p/h/li`; link giữ text).
- Plugin convert: đổi ext 6 chiều cạnh file gốc, va chạm `_conflict`, binary skip,
  lỗi per-file trong `errors` (request vẫn 200).
- Plugin EPUB 2.0 (stdlib `zipfile`): mimetype STORED đầu tiên, OPF+NCX, natural sort
  token `(loại, giá trị)`, không trùng `<h1>`, vá `_xml_safe_body`, build qua `.tmp`
  + `os.replace`; title/author frontend prefill từ `GET .../info`, backend fallback slug.
- Route generic (plugin sau khỏi đụng `main.py`): `GET /api/plugins`,
  `PUT /api/plugins/{id}`, `POST /api/plugins/{id}/{action}`
  (`ValueError` → 400, lỗi lạ → 500), `GET .../download` (chỉ `.epub`/`.zip`, chặn traversal).
- UI: nút 🧰 Công cụ (dialog render động theo plugin bật, `web/js/tools.js`) + card
  E. Plugin công cụ ở Cài đặt (render cả nhóm tắt để bật lại).
- Dialog Công cụ (§14): nút ✕ góc phải + dòng scope (số/tên file đã chọn, tối đa 5 tên),
  chặn convert khi chưa chọn file, render kết quả chi tiết từng file trong dialog.
- EPUB tự lấy title/author từ project info khi payload để trống (route enrich `ctx`,
  plugin giữ thuần không chạm DB).
- Convert thêm `delete_source` (checkbox `Xóa file gốc`, mặc định tắt): chỉ xóa sau khi
  ghi xong, lỗi xóa giữ file mới + ghi `errors`, trả thêm `{"deleted": [...]}`.
- `GET /api/plugins` tách nhóm `broken` (bật nhưng import hỏng) khỏi `disabled`;
  PUT/POST plugin từ chối JSON không phải object (400).
- Đợt 2 Công cụ (§17): scope `(+N nữa)` bấm mở rộng; form render theo `fields` khai báo
  trong action meta (plugin sau khỏi đụng UI); nút EPUB `Đóng sách` → `Tạo`;
  khung `toolLog` kiểu Nhật ký hệ thống + frontend gọi 1 POST/file cho action `per_file`.
- Plugin `splitmerge` mới: `split` (chia theo `max_chars`, mặc định = Chunk Size cấu hình,
  ngắt tự nhiên tái dùng `split_text` đã kiểm chứng luôn ≤ max, tên `{stem}_001{ext}`)
  và `merge` (ghép cơ học nối `\n\n`, `order` = thứ tự chọn/A–Z, tên prefill `{stem}_gop{ext}`).
- Trang Công cụ riêng (§18, thay dialog): tab sidebar 🧰, 2 cột (file list độc lập
  + panel tác vụ: phạm vi/scope-toggle, fields theo plugin, kết quả, `toolLog`);
  vào trang/sau tác vụ/đổi project đều nạp lại; nút 🧰 ở Biên Dịch chuyển sang trang.
- `requires_files` generic (convert/split/merge) thay hardcode id; selection stale
  tự lọc theo danh sách thực tế; side tự theo tab; `goTools` hết nạp trùng;
  registry validate tường minh (an toàn `python -O`); runtime test node
  `test_tool_logic.mjs` 8/8.
- Dialog Công cụ gần full màn (`94vw`, khối plugin 2 cột grid, field mỗi dòng),
  chỉ đóng qua nút + hỏi xác nhận (chặn cả Esc).
- Restart server: 1 confirm duy nhất, toast báo tự tải lại sau ~4 giây (bỏ alert thứ hai).

### Added — Phase 4 (Preview + Doc Viewer)
- Vendor offline `web/vendor/` (commit kèm, manifesto §9): `marked.min.js` 18.0.11
  (`lib/marked.umd.js` — v18 không còn bản min; nguồn `https://cdn.jsdelivr.net/npm/marked@18.0.11/lib/marked.umd.js`,
  sha256 `69451c8541c9c1e7a4bf3ffc6f73c4d89633de92bfbe3e484dfe182ef8091f88`)
  + `dompurify.min.js` 3.4.15 (nguồn `https://cdn.jsdelivr.net/npm/dompurify@3.4.15/dist/purify.min.js`,
  sha256 `f263b05369e050fa175d4ecb9c9358eb4253602d510297adfb31df48b2f1c4d5`).
  Không sửa file minified; `.gitignore` exception + verify `git check-ignore`.
- `loadScriptOnce()` trong `web/js/app.js`: vendor chỉ tải khi mở preview/tab Tài liệu.
- Preview editor: nút 👁 2 editor (`web/js/preview.js`, ext → heuristic), Markdown qua `marked` + `DOMPurify`, HTML trong `iframe sandbox=""` + `referrerpolicy="no-referrer"`, modal `<dialog>` có a11y (focus trả về nút gọi).
- Doc Viewer: `GET /api/docs` + `GET /api/docs/content` (whitelist `.md/.txt/.html`, `resolve_doc` symlink-safe + cap 2MB, lỗi đúng shape `{"error"}`: 400/403/404/413) + tab 📚 Tài liệu (viewer chỉ đọc source, không render HTML); tên file dài cuộn ngang cả khối list.
- Diff nguồn ↔ kết quả (`web/js/diff.js`): vendor `diff_match_patch.js` (Google raw build, sha256 `9a79cf03…7e4a3`, Apache-2.0 — cửa manifesto §9-điểm 2b: line-mode + timeout chống blowup khi so 2 ngôn ngữ), render 2 cột (gom cặp -/+) + liền mạch trong `<dialog>`, render DOM + `textContent` từng dòng.
- Toolbar regroup: preview/save per-editor (căn phải header), lọc/đổi tên/xóa vào tiêu đề Tập tin (đúng thứ tự); copy/wrap/find chuyển vào header Kết quả (copy giữa preview–save).
- Tab Tài liệu tự nạp khi mở (app.js gọi `loadDocList()` — onclick inline bị handler tab ghi đè nên không chạy).
- Save 2 chiều: `/api/save` thêm `side` (`sources` → status `new` vì nguồn sửa thì cần dịch lại; `results` → `done` như cũ).
- Batch coverage 3 lớp (logic skip đã có, chỉ thiếu test): API từng file (`test_batch_sequential_stops_at_failed_file`), `batchOnFileError` thuần trong `web/js/batch.js` + `node tests/test_batch_skip.mjs`, manual checklist.
- Workspace UX: header Kết quả Wrap/Preview/Tìm kiếm/Diff/Copy/Save; khối actions căn phải (Gửi AI→/Hủy/Dịch lại/Xóa trắng); `+prompts` dropdown checkbox + info luôn hiện ở info bar góc phải; filter panel restyle + neo dưới nút; 3 cột cao bằng nhau; select-all indeterminate.
- **Gỡ prompt profile** (dropdown + `GET /api/profiles` + 3 JSON) theo yêu cầu user — thừa so với nhu cầu; 2 prompt `qa_*.txt` giữ lại.
- Nút Wrap cho bảng diff (cạnh chọn 2 cột/liền mạch); refresh docs cùng dòng input lọc.

### Fixed (vá theo báo cáo đánh giá Phase 4 — `docs/BAO_CAO_DANH_GIA_CHAT_LUONG_PHASE_4.md` §5)
- F5 đúng tab Tài liệu không nạp list (defer `app.js` chạy trước `docs.js`): nạp bù trong `init.js`.
- Vendor lỗi tải để lại modal/reader trống: fallback `<pre>` + `textContent` ở `preview.js`/`docs.js`.
- File `.txt` chứa HTML bị ép preview Markdown: heuristic thành fallback khi ext không xác định.
- Unified diff bị bó nửa trái (`td width:50%`): mặc định `100%`, chỉ 2 cột mới `50%` (class `diff-side`).
- `read_doc_limited` đọc cả file vào RAM: chuyển stream `f.read(MAX+1)` (chặn OOM).
- Vòng lặp root `/api/docs` liệt kê symlink thoát root: thêm check `relative_to` như vòng `docs/`.

## [3.1.0] - 2026-09-06
### Added
- `core/fileops.py`: `guard_name` (NFC + từ chối rỗng/./..), `unique_name` (`_conflict` chain), `read_text_strict`, `write_bytes_no_overwrite` (`xb` chống race); ranh giới 5 vùng trong `main.py`.
- Upload theo tab, không gate ext, raw bytes, va chạm `_conflict` + trả tên thực.
- Rename đơn va chạm `_conflict` từng bên (trả mapping); batch rename endpoint + dialog preview + auto-detect (không auto-sync, lỗi cô lập).
- Find/replace: binary skip + `skipped`/`errors`, duyệt sorted, all-or-nothing từng file.
- Toolbar SVG + status dot + selection Set + select-all-visible + khóa toolbar khi dịch.
- Find vào `<dialog>`; filter client-side (sort vi-locale, keyword, lifecycle).
- Prompt mặc định (prefs + preselect + ước lượng extras, bất khả xóa/đổi; dropdown hiện ✓ đầu list).
- Gộp 3 nút gửi thành 1 nút **Gửi AI** + dialog 2 chế độ (Gộp-chia-chunk / Tuần tự) kèm provider/model/prompt/chars/chunks; merge **tách đúng về từng file** (marker, fallback file chính, không double-count) + tự lưu `results/`.
- Nhật ký hệ thống ô đen dưới editor (timestamp, cap 200 dòng).
- Hủy **cắt cả request đang bay** (`task.cancel` + `TranslateCancelled`, abort <0.2s đã test).
- Tiêu đề cột Tập tin ngoài card; tabs wrap; tên file dài cuộn ngang khối list; info file canh phải.
- Dòng thông tin file (ký tự/từ/tokens + số file đã chọn); editor wrap mặc định + nút Wrap; link Regex Sigil.
- Prompt/Provider/Model dùng icon SVG; prompt gộp vào toolbar + extras inline.
- Project metadata (title/author/description, slug tự sinh + duy nhất) + endpoint info GET/PUT + migrate cột db; cards mới (click tên mở workspace, icon info/archive/delete, progress bar).
### Fixed (audit 3a++)
- `wBulkBar` null-throw mỗi lần tick checkbox (DOM đã xóa) — thay bằng `updSelUI`.
- Xóa chunks table mồ côi + `loadChunks` + `list_sources` + `ALLOWED_EXTS` + `prMsg` (chết sau refactor).
- Tick checkbox không re-render toàn list nữa (hết giật/mất scroll); model row gom nhóm.
### Changed
- Nguyên tắc ghi đè: tạo/đổi tên không bao giờ đè im lặng; Save/find-replace chủ động được ghi đè atomic.

## [3.1.1] - 2026-09-06 — Phase 3b stabilization (bugfixes & profiles)
### Added
- `core/quality.py`: heuristic warnings (`empty/too_short/mostly_unchanged/md_structure_lost/possibly_truncated`); `done` kèm `warnings`; banner vàng UI (chỉ cảnh báo).
- Batch tuần tự: checkbox "bỏ qua file lỗi" (mặc định TẮT) + progress tổng.
- Prompt profiles: `GET /api/profiles` + dropdown Workspace; 3 mẫu + 2 prompt bổ sung (`qa_polish_tien_hiep.txt`, `qa_proofread.txt`).
- `/api/profiles` endpoint + `wProfile` dropdown nạp preset, `applyProfile` tự c đặt prompt + extras.
### Fixed
- WebUI single translate tự lưu `results/` (P0.1); `run.py` đủ import (P0.2).
- Client parse chuẩn hóa cả 2 provider (JSON non-object, rỗng/whitespace parity, RequestError chung).
- `load_prompt` validate tên; `split_text` từ chối `max_chars` vô hiệu; KeyRotator dedup + message đúng SSOT.
- SSE emit chống đứt kết nối; archive verify zip trước xóa; settings XSS escape + whitelist scheme.
- 1 file + Gửi AI → khóa merge, mặc định tuần tự (không gộp 1 file).
- Dialog Gộp: log phiên (key/provider/model/chunks), progress chunk/attempt/key, timer clearInterval đầy đủ.
- Gộp nhiều file → log total/ngưỡng chunk + mỗi file ký tự, auto-fetch sources size.
## [3.0.0] - 2026-09-05 — Phase 3a: hoàn thiện UI
### Added
- Tách frontend: `web/css/app.css` (tokens + components) + `web/js/` theo trang (app/projects/workspace/findreplace/prompts/settings/init); MIME map css/js + test; `readSSE`/`toast()` dùng chung (xóa 3 bản copy SSE, `alert()` → toast trừ restart).
- Cards/tokens đồng bộ 4 trang (projects grid + settings 5 khối + workspace/prompts/table-minimal).
- Quản lý prompt: đổi tên, xóa, backup 1 endpoint chung vào `assets/prompts/` của dự án.
- Lưu trữ dự án: nén zip vào `workspace/archive/` + xóa gốc + dọn db.
- Hủy phiên dịch giữa chunk (không ghi output dở) + thanh tiến độ (chunk/attempt/key/file/giây chờ).
- Lịch sử chạy: `runs.file_id` + `GET /api/history` + bảng cuối trang Dự Án.
- Tìm/thay thế phạm vi tất cả file (`POST /api/find-replace`, Python re, atomic từng file).
- Nút restart server + version/giờ chạy ở sidebar + nhớ tab sau reload + health `started_at`.
### Changed
- Layout fluid khi thu gọn sidebar (bỏ `max-width`); file workspace dạng tabs Nguồn/Kết quả.
- Manifesto v2.5: chính sách lib local (§9) + restart đúng mọi launcher.
### Fixed
- Crash endpoint find-replace do `import re` cục bộ trong `do_POST` (test khóa).
- Nút restart chết lặng dưới `uv run` do `argv[0]` tương đối (absolutize + kiểm chứng live).



## [2.6.0] - 2026-09-05
### Added
- Atomic write toàn repo (`core/file_handler.atomic_write_text`): output/config/prompt không bao giờ dở dang, crash giữ nguyên file cũ.
- Error taxonomy chuẩn (`core/errors.py` + `docs/02` §5.1): 429 đổi key, timeout/5xx retry cùng key tối đa 2 attempt/chunk, 401/404/rỗng/malformed dừng ngay; SSE thêm event `progress` (chunk/attempt/key).
- Contract prefs duy nhất (`normalize_prefs`): `get_config()` và `PUT /api/settings` cùng 1 nơi validate.
- Thư mục kết quả đổi `translated/` → `results/` (chứa bản dịch, bản dịch lại, bản nâng cao…), tự migrate file cũ sang.
- Trang Dự Án chỉ còn cards dự án (số file nguồn/kết quả, tiến độ, mở workspace, xóa).
- Workspace 3 cột: danh sách file (sources/results, kéo-thả upload, đổi tên, xóa, bulk) + editor nguồn + editor kết quả; click file nguồn tự nạp kết quả cùng tên; lưu vào `results/`.
- Tìm/thay thế kiểu Sigil cho 2 editor: regex, hoa/thường, cả từ, `$1` backref, đếm, trước/tiếp.
- Endpoint file: `GET .../file`, `DELETE .../files`, `POST .../rename`, `DELETE /api/projects/{slug}` (409 khi đang dịch).
- Gộp nhiều file dịch 1 phiên (`POST /api/translate/merge`): nối file với marker `===== FILE`, chia chunk, SSE ghi rõ chunk thuộc file nào, dialog ước lượng chunk + cảnh báo quá 2 chunk; giữ tùy chọn dịch tuần tự từng file.
- Dropzone gộp thẳng vào panel danh sách file (không ô riêng).
- `/api/health` trả `version` để phát hiện server chạy code cũ.
- Nút ↻ khởi động lại server ở sidebar (đúng mọi launcher nhờ argv tuyệt đối) + hiện version/giờ chạy + nhớ tab sau reload.
- Tìm/thay thế phạm vi tất cả file (`POST /api/find-replace`, Python re, atomic write từng file).
- Workspace: tabs Nguồn/Kết quả (nút dùng chung, đổi tab là thao tác mới), layout fluid khi thu gọn sidebar.
- Manifesto v2.5: chính sách lib local (thuần trước, minimal vendor sau, cấm framework/build-chain).
### Changed
- Manifesto v2.4: chốt local-first security (FULL key hiển thị, khỏi đề xuất lại) + điều kiện READ-FIRST + contract runtime SSOT (`config/config.json`, `config/providers.json`).
- Retry giữ nguyên: mỗi key thử 1 lần/chunk với 429 (không fallback model); network/5xx retry cùng key ≤2 attempt/chunk rồi dừng.
### Fixed
- Config/PUT /api/settings không còn ghi đè giá trị sai bằng default — giữ giá trị đang lưu khi input vô hiệu.

## [2.5.0] - 2026-09-04
### Added
- Trang Cấu Hình 5 khối (docs/wip/SETTINGS_REDESIGN_v2.5.md): CRUD provider OpenAI-compatible, model select + lọc Bao gồm/Loại trừ (Settings + Workspace), info panel (input/output/context/quota + link docs), thinking OFF/LOW/MEDIUM/HIGH (chỉ Gemini), prefs Chunk Size/API delay/Response timeout có label.
- Backend: model metadata full object, `GET /api/settings/model-info`, quota OpenRouter (`/auth/key`), `docs_url` mặc định theo host, `api_delay_seconds` (mặc định 2s giữa chunk chống 429), thinkingBudget cho Gemini.
- Quản lý AI động: `config/providers.json` SSOT, `core/provider_manager.py` (atomic write + backup, dynamic model listing cache 5 phút, namespace validation, migration 1 chiều từ `keys.json`), endpoint `GET /api/settings/providers`, `GET /api/settings/models?provider_id=`, `POST /api/settings/save`.
### Changed
- Single-user: trang Cấu Hình hiện FULL key, sửa/xóa trực tiếp trong danh sách; model dùng select nhìn thấy được + ô custom; chưa nhập key vẫn hiện fallback kèm cảnh báo rõ (trước đây gắn nhãn `api` gây nhầm).
- `main.py` làm điểm vào chính (tự bật WebUI server). CLI giữ nguyên, không đầu tư thêm.
### Fixed
- Không còn hardcode model trong code/config — model lấy live từ API nhà cung cấp, khắc phục model cũ ngừng hoạt động.

## [1.0.0] - 2026-09-04
### Added
- Phase 1 CLI working core: chunker `smartHardSplit` (`chunker.py`), prompt engine Unicode (`prompt_engine.py`), xoay key dùng chung (`key_rotator.py`), client Gemini (`ai_client.py`) + OpenAI-compatible (`openai_client.py`) qua interface `AIClient`, cấu hình đa provider (`config.py`), đọc/ghi an toàn (`file_handler.py`), CLI `run.py` (`--provider/--model/--prompt` explicit, dừng-ngay khi lỗi), SQLite index `workspace/app.db` (`app_db.py` + `schema.sql`).
- Phase 2 Lean WebUI: `main.py` stdlib (12 endpoint JSON + SSE `chunk/done/error`, 1 phiên in-flight, lọc `assets/glossary.txt` theo chunk), UI 1 file (`web/index.html`: 4 trang, sidebar thu gọn, dual-pane sync-scroll + inline-edit).
- Tài liệu `docs/` v2.3 (manifesto, spec lõi, kế hoạch 2 phase, API contract, roadmap; OCR tạm hoãn).
