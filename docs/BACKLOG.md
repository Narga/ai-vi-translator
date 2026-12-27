# BACKLOG — việc chưa làm duy nhất (gộp từ 10 + 16 + 21)

> **Quy tắc:** file này là nơi duy nhất ghi việc chưa làm.
> Phase chỉ là thứ tự thực hiện, không phải version. Chỉ bump version khi user yêu cầu
> hoặc thay đổi lớn được duyệt. Hồ sơ việc đã xong: `ROADMAP.md` + `docs/archive/`.
> Litmus test trước mọi mục mới (manifesto §5):
> *"Có giúp gửi chunk và nhận bản dịch nhanh hơn, nhẹ hơn không?"*
> Thứ tự thi công chốt theo `26_KE_HOACH_THI_CONG_3_GIAI_DOAN.md` v2 (8 bước).

---

## ĐÃ XONG 19/09/2026 (chi tiết thi công + checklist tay: báo cáo 28)

> 8 bước dưới đã thực hiện xong, suite 260 passed. Giữ lại làm hồ sơ.

- [x] **1.** UI auto-save: message đúng + `_paneSaved` + `listFiles()`; gỡ `POST /api/save`
  thừa (đang ghi đè `chunk_count` thật thành 0); 1 file gửi ngay không dialog;
  gộp 2 nút ↻ thành 1. Mỗi việc 1 commit.
- [x] **2.** `busy_timeout=5000` cho 2 SQLite (WAL hoãn).
- [x] **3.** Test contract trước: `test_ai_contract.py` (2 client × 7 case) + mở rộng
  SSE ở `test_server.py` (thứ tự event, lock release, no-partial, `chunk_count`) +
  checklist browser tay (rename/xóa project, reload/restart giữa phiên).
- [x] **4.** `atomic_write_json()` (scope chống ghi dở tiến trình, validator nhận
  object, giữ mode file, backup `.bak` best-effort) + dọn accessor `keys.json` chết
  (giữ `_migrate_legacy` vĩnh viễn).
- [x] **5.** `BaseAIClient` sau khi bước 3 xanh (6 điểm mở rộng, `AIResponseError(code)`,
  text cũ nguyên văn; không sửa test cũ).
- [x] **6a.** Shared selection: store trung tâm key = project+side + factory
  `createFileList()`; đổi project luôn clear. Commit riêng.
- [x] **6b.** Nav 1-project: bỏ dropdown `wProj`, sidebar mở đúng project đang làm;
  guard project mất + confirm khi pane bẩn; 5 acceptance criteria. Commit riêng.
- [x] **7.** Tách `translate_service` orchestration (persist là callback); đổi import
  test liên quan trong cùng commit.
- [x] **8.** Cuối cùng, mỗi việc 1 commit: strict UTF-8 (**đổi hành vi có chủ đích**,
  message ổn định + test + hướng dẫn cứu dữ liệu); multipart chung;
  `provider_catalog.py`; cờ merge-guessed + test mới.
- [x] Keyboard Cmd/Ctrl+Enter+S+F/Esc (~20 dòng) + badge filter-model (~5 dòng,
  chống đổi model lặng lẽ). Nhớ config per-project, `sendInfo` 3 dòng, layout
  sticky-toolbar, dark mode: để backlog khi UI hết rối.

## ĐANG THI CÔNG — CẢI TẠO TRỰC TIẾP WEBUI (`docs/32_*` v3.2, cập nhật 01/10/2026)

> Triển khai trên branch `refactor/webui-unified-workspace`. Đã duyệt theo `docs/30_*` & `docs/32_*` (thay thế `docs/27_*`, loại bỏ `docs/31_*`).
> Nghiệm thu bằng 10 tiêu chí UX của `docs/30_*` và 8 test gate kỹ thuật.
> Suite hiện tại: 265 pytest + 42 node xanh.

- [x] **Bước 0**: Khóa baseline `main`, tạo branch, cập nhật docs (`27_*`, `04_*`, `BACKLOG`, `ROADMAP`).
- [x] **Bước 1**: Helper thuần & SSE stream (`parseSSEChunk`, `readSSE`, `saveSide`, `renderTranslateProgress`) + unit test Node.js nạp trực tiếp từ file classic qua `tests/classic_loader.mjs` (single-source, không VM/DOM stub, không tách `pure/`, không `type=module`).
- [x] **Bước 2**: `<textarea class="pane">` thay `contenteditable` (chuẩn hóa `.value`, `findreplace.js` dùng `setSelectionRange`; paste giữ `execCommand('insertText')` để giữ undo — `setRangeText` đã thử, Chrome không hoàn tác).
- [ ] **Bước 3**: ~~Đồng bộ Document List, ẩn checkbox ngoài batch mode~~ → **REVERT 29/09 theo phản hồi người dùng**: giữ nguyên tabs Nguồn/Kết quả (`_wsTab`), xóa/đổi tên riêng từng bên, cùng tên hỏi cả cặp. Logic thuần giữ trong `batch.js` + tests, chưa đấu vào UI.
- [x] **Bước 4**: `goWS()` vào workspace qua `showView()`, dialog dirty 3 lựa chọn `#dirtyDlg`; 02/10 gỡ nút sidebar "Biên dịch" + `#v-tools`/`tools.js` theo duyệt (công cụ file ở cột Tập tin giữ nguyên).
- [x] **Bước 5**: An toàn tiến trình (`_runState` idle→preparing→running→cancelling, khóa trước `await`, snapshot project/file, buffer không xóa editor, `AbortController`, phân biệt cancel/lỗi, `readSSE` giữ payload, `progPaint` hoist module-scope, server emit-quiet chống traceback khi client ngắt).
- [x] **Bước 6 (một phần)**: Batch tuần tự + dừng/hủy đúng số file. ⏸️ Vô hiệu theo quyết định giữ tabs: rename đơn-lẻ, radio `side` trong dialog (đã revert cùng Bước 3).
- [x] **Bước 7**: Hai editor 50/50 + nút full-view `#btnFullRes` (`body.resfull`), responsive `≤959px` (sidebar tự thu icon) và `@media (max-width: 820px)`, sync-scroll theo tỷ lệ.
- [ ] **Bước 8**: Suites tự động xanh; checklist browser thủ công (§Bước 8 mục 1–9 trong `32_*`) — user đã xác nhận IME tốt; còn lại chờ chạy tay (dịch AI thật, EPUB Calibre/Sigil, F5 giữa phiên).

## ĐỂ LẠI / THEO DÕI SAU RÀ SOÁT 33 (27/12/2026 — `docs/34_*` bản 5)

> Đã **không** làm trong đợt 34 theo quyết định người dùng. Giữ đây làm điểm tham chiếu;
> không tự mở lại khi chưa có nhu cầu thực tế.

- [ ] **D5 — TẠM HOÃN `core/project_ops.py`** (không "đóng vĩnh viễn"): `main.py` vẫn là nguồn sự thật HTTP/SSE; không tách module chỉ vì `Handler` dài.
  Lý do: app cá nhân local ít chạy; giảm dòng không cải thiện chất lượng bản dịch/hiệu quả gửi–nhận; tách lúc này chỉ đổi vị trí + tăng chi phí đồng bộ/test.
  **Trigger mở lại:** cần test độc lập, tái sử dụng ngoài HTTP handler, nhóm code cohesion rõ, hoặc `main.py` vượt ngưỡng làm sửa luồng chính khó hơn. Đừng lấy mục tiêu "giảm ≥300 dòng" làm tiêu chí.
- [ ] **A6a** — gộp/dọn helper mask key còn lại (chỉ khi caller/test xác nhận, không mở rộng phạm vi; giữ hiển thị key đầy đủ theo manifesto).
- [ ] **A6b** — các mục key/provider phụ để lại (chỉ mở khi có yêu cầu thực tế).
- [ ] **A7** — để lại theo bản 5 (xem `docs/34_*`).
- [ ] **B4b** — thống nhất `confirm()`/`prompt()` tuỳ biến: **để lại**, giữ native vì app cá nhân local dùng đủ. Chỉ mở lại nếu gặp thao tác xóa không thể hủy, nhãn gây hiểu nhầm hoặc lỗi async thực tế; khi đó chỉ chuyển thao tác phá hủy dữ liệu và dùng lại `askDirty`.
- [ ] **B5** — sidebar thêm lối vào Biên dịch: **theo dõi**; chỉ thêm khi thực sự không tìm được workspace hoặc đi qua quá nhiều bước lặp lại (giữ guard `_curProj`, không thêm navigation framework).
- [ ] **B7-full** — a11y markup rộng (chuyển `<span onclick>`/`<h4 onclick>` thành `<button>`, ~30 `aria-label`, audit toàn trang): **để lại**; chỉ mở khi gặp khó khăn bàn phím/focus thực tế.
- [ ] **D2/D3** — sửa `BACKLOG`/`ROADMAP` mục 30/31/32/#v-tools/Diff Viewer/dead code và mâu thuẫn `docs/32_*`/`docs/23_*`: **theo dõi**, chỉ làm khi dùng docs để lập kế hoạch hoặc trước đợt phát hành.
- [ ] **D7-large** — checklist lớn EPUB/Calibre, 50–100 MB, responsive, archive/import/export: **để lại**, chỉ mở khi có nhu cầu sử dụng thực tế.
- [ ] **Q2 mở rộng** — nhiều key cho OpenAI-compatible: **backlog tương lai**; đợt 34 chỉ cảnh báo (schema `api_key` đơn giữ nguyên).
- [ ] **C1–C6 — hiệu năng (theo dõi, KHÔNG làm đợt 34):**
  - C1 một `AIProviderManager` dùng chung (cache model) — huỷ nếu phải thêm nhiều cơ chế reset hoặc ảnh hưởng fixture `test_server.py`; chỉ làm khi benchmark xác nhận đáng tối ưu.
  - C2 glossary đọc 1 lần trong `build_prompts`.
  - C3 cache migration `get_db()` (ghi chú cần restart khi schema đổi).
  - C4 tái dùng `httpx.AsyncClient` trong một phiên dịch (chỉ khi benchmark cho thấy chi phí đáng kể).
  - C5/C6 xem `docs/34_*`.
- [ ] **B3-debounce lịch sử**: chỉ thêm debounce 200ms nếu lọc lịch sử thực sự chậm hoặc tạo quá nhiều request; khi đó mới thêm `histDebounce` + test số request.

## CHECKLIST SMOKE TEST TAY — LUỒNG CHÍNH (D7-lite, 27/12/2026)

> Ngắn gọn, dùng cho bàn giao/đợt sau. Đánh dấu `[x]` khi đã chạy trên trình duyệt thật + provider thật.
> **Chưa chạy mục nào trong đợt 34** (test tự động xanh 275 pytest + 65 node; không gọi provider thật).

- [ ] Dịch một file (1 file → `Gửi AI →`, thấy tiến độ, kết quả tự lưu `results/`, header có tên file).
- [ ] Timeout → retry cùng key tối đa 1 lần (tổng 2 attempt), không đổi provider/model.
- [ ] 429/limit quota → chuyển sang key kế tiếp, không quay lại key đã 429 trong cùng chunk.
- [ ] Merge thiếu marker → tách về từng file, cảnh báo "gán theo vị trí, kiểm tra lại" hoặc phần rỗng không ghi đè bản dịch cũ.
- [ ] Hủy giữa chừng (nút Hủy hoặc Esc) → giữ kết quả cũ, không ghi output dở, gửi lại được ngay.
- [ ] Mở file khác khi Nguồn/Kết quả đang sửa chưa lưu → hỏi Lưu/Bỏ/Hủy (1 dialog cho cả 2 pane), header hiện `●`.
- [ ] Bấm công cụ file (Ghép/Chia/Đổi dạng/EPUB) khi AI đang dịch → toast "AI đang chạy", không mở dialog; nút Export card dự án vẫn bấm được.
- [ ] Unicode tiếng Việt: nạp file UTF-8 có dấu, dịch, lưu, đối chiếu không mất dấu; file không hợp lệ bị từ chối.

## P3 — Chỉ làm khi cần (hoãn dài hạn)

- Token/chi phí ước tính trong dialog Gửi AI (hiển thị, không cam kết).
- Find-replace: preview số match mỗi file (dry-run) + undo `.bak`.
- Tải 100 chương + script 1-click local; glossary UI; handoff tóm tắt nối tiếp;
  trích xuất thực thể/nhân vật; checkpoint/resume chunk (chỉ khi nhu cầu thật).
- Test tay còn nợ: responsive nhiều độ phân giải; vòng export→import và
  archive→restore trên file thật; `.epub` mở trong Sigil/Calibre.

## Mãi mãi KHÔNG làm (trừ khi manifesto đổi)

Multi-user/auth, queue phân tán, cloud sync, plugin marketplace/framework động,
OCR nhúng lõi, chấm điểm bằng model thứ hai, tối ưu hàng nghìn file trước nhu cầu
thực tế, mask key / secret vault / HTTPS nội bộ (manifesto §7 đã chốt: chống public,
không chống chính người dùng).
