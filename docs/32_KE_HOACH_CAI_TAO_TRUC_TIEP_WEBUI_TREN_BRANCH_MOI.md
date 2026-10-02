# 32. Kế hoạch cải tạo trực tiếp WebUI trên branch mới (In-place Refactor — HOÀN TẤT, merge vào `main` thành v3.7.0 ngày 02/10/2026)

> **Trạng thái:** HOÀN TẤT — đã thi công, nghiệm thu suites (265 pytest + 49 node xanh) + checklist browser tay, merge vào `main`, tag `v3.7.0`
> **Ngày:** 02/10/2026 (hoàn tất từ v3.2 ngày 28/09/2026)
> **Branch thực hiện:** `refactor/webui-unified-workspace`
> **Mục tiêu:** Cải tạo trực tiếp `web/`, xử lý các vấn đề UX nêu tại [30_DANH_GIA_LUONG_DU_AN_BIEN_DICH_VA_UX_TOI_GIAN.md](file:///Users/narga/Briefcase/Projects/content-translator/docs/30_DANH_GIA_LUONG_DU_AN_BIEN_DICH_VA_UX_TOI_GIAN.md) theo phạm vi Bước 1–8; đáp ứng 100% 5 yêu cầu hiệu chỉnh của người dùng:
> 1. Baseline `main` đã commit sạch, tạo branch riêng biệt.
> 2. Checkbox ẩn hoàn toàn bằng CSS khi tắt batch mode; single mode click mở thẳng tài liệu.
> 3. Tách các hàm thuần (`parseSSEChunk`, `pairDocuments`, `filterDocuments`) để Node test chạy trực tiếp, không phụ thuộc DOM stub hay VM giòn.
> 4. Hoàn tất Bước 0 docs: đánh dấu superseded `27_*`, đối chiếu `04_*`, cập nhật `BACKLOG.md` & `ROADMAP.md`.
> 5. Đưa bố cục CSS 38/62 và responsive `< 820px` về Bước 7, tập trung logic B1–B6 trước.
> **Tiêu chuẩn nghiệm thu:** Vượt qua toàn bộ 8 technical test gates VÀ đạt trọn vẹn 10 tiêu chí UX của tài liệu 30 (§10).  
> **Chuẩn đối chiếu:** [00_PROJECT_MANIFESTO.md](file:///Users/narga/Briefcase/Projects/content-translator/docs/00_PROJECT_MANIFESTO.md) và [AGENTS.md](file:///Users/narga/Briefcase/Projects/content-translator/AGENTS.md).

---

## 1. Xử Lý 5 Điều Kiện Hiệu Chỉnh Trước Khi Thi Công

| # | Yêu cầu hiệu chỉnh | Hiện trạng xử lý & Thiết kế kỹ thuật |
|---|---|---|
| **1** | **Baseline chưa sạch** | Đã commit toàn bộ 13 file dirty trên `main` (`f50ce2a: 🔖 v3.6.0`), working tree sạch 100%. Đã tạo và switch sang branch `refactor/webui-unified-workspace`. |
| **2** | **Selection nửa vời** | Bổ sung CSS `#wFilesWrap:not(.batch-mode) .wSel, #wFilesWrap:not(.batch-mode) #wSelAll { display: none !important; }`. Khi tắt batch: danh sách tài liệu chỉ click để mở (`_wsDoc`), không có bất kỳ checkbox nào. Nút `#wBatchToggle` bật/tắt `.batch-mode`. |
| **3** | **Test VM + DOM stub giòn** | Đạt 29/09 theo hướng single-source classic: giữ `app.js`/`batch.js` làm nguồn duy nhất, test nạp trực tiếp qua `tests/classic_loader.mjs`, không VM/DOM stub cho hàm thuần (boot test VM giữ lại cho smoke load). |
| **4** | **Bước 0 Docs bắt buộc** | Đã đánh dấu `docs/27_*` là SUPERSEDED bởi `30_*` & `32_*`; bổ sung ghi chú quy chuẩn vào `docs/04_*`; cập nhật mục đang làm và roadmap trong `docs/BACKLOG.md` và `docs/ROADMAP.md`. |
| **5** | **CSS 38/62 để cuối cùng** | Đưa toàn bộ việc tinh chỉnh CSS flex 38/62, font-size và responsive `< 820px` xuống Bước 7. Các bước 1–6 chỉ tập trung vào backend contract, logic lưu trữ, an toàn tiến trình và trải nghiệm gửi–nhận. |

### 1.1. 8 điểm P0 chặn Bước 1 (review 28/09/2026 — đã bổ sung phương án xử lý, còn chờ nghiệm chứng bằng code/test)

| # | Điểm chặn | Sửa bắt buộc trong kế hoạch này |
|---|---|---|
| **P0-1** | Test vẫn dùng `vm.runInContext(app.js/batch.js)` — giòn | Chốt 29/09: single-source = file classic (`app.js`: `parseSSEChunk`/`readSSE`; `batch.js`: `pairDocuments`/`filterDocuments`/`selectedSources/Results`/`toolPruneSel`), test nạp trực tiếp qua `tests/classic_loader.mjs` (trích hàm + `new Function`, không VM/DOM). Không tách `pure/`, không `type=module` (tránh rủi ro thứ tự load và boot test). Xem Bước 1 + §4.1/§4.2. |
| **P0-2** | Nguy cơ ghi đè result dirty (quan trọng nhất, trái `30 §6.3`) | `translateActiveDocument()` dùng state `idle → preparing → running → cancelling`; khóa chống chạy kép ngay khi vào `preparing`, nhưng cho phép internal save trong bước chuẩn bị. Check `resultDirty()` → `askDirty(Lưu/Bỏ/Hủy)` → chỉ chạy tiếp khi chọn rõ. Giữ `oldResultText`, KHÔNG xóa `tOut` khi nhận chunk đầu (chỉ render vào buffer, swap sau `done`). Khôi phục sau lỗi không thay thế guard trước chạy. Xem Bước 5 + §4.6. |
| **P0-3** | Hủy SSE chưa thiết kế đủ | Dùng `AbortController`, truyền `signal` vào `fetch('/api/translate')`. Bấm Hủy → `abort()` + `_cancelRequested=true` + `POST /api/translate/cancel`. Phân biệt `cancel ≠ provider error ≠ network error`: hủy thì báo “Đã hủy”, không báo “Dịch thất bại”. Giữ nguyên payload `{error, cancelled}` từ server (cấm `return {error:j.error}` làm mất flag). Xem Bước 5/6 + §4.6. |
| **P0-4** | Khóa CSS chưa đủ | `pointer-events:none` chỉ chặn chuột. Mọi hàm mutating (`wsOpen`, `wsUpload`, `saveSide`, `wsRenameSel`, `wsDelGo`, `goProjectsWithGuard`, `sendOpen`) đều cần guard JS theo `_runState`; `saveSide(..., {internalRun:true})` là ngoại lệ duy nhất trong `preparing`. `[data-run-lock]` chỉ là lớp visual. Xem Bước 5. |
| **P0-5** | Thiếu test UTF-8 chia giữa byte | Bổ sung test cắt giữa byte ký tự `ế/ễ` và emoji qua 2 `read()` (byte-level, không chỉ ranh giới JSON). `TextDecoder({stream:true})` là bắt buộc và phải gọi `dec.decode()` flush trước khi kết luận stream kết thúc. Xem §4.1 test 11–12. |
| **P0-6** | Ranh giới “done = đã lưu” chưa ghi rõ | Contract: `dịch xong toàn bộ → _persist_output (atomic save + upsert done + log ok) → emit done`. UI chỉ báo “Đã lưu vào results/” sau `done`; merge partial thì `emit error + {saved, failed}`. Xem Bước 5 §5. |
| **P0-7** | Bước 2 lớn hơn mô tả | `contenteditable → textarea` đụng sync-scroll, find/replace (`setSelectionRange`), preview, paste, wrap. Bổ sung test riêng: Unicode TV, newline, find/replace nhiều hit, selection sau replace, dirty state, scroll lệch độ dài. Xem Bước 2. |
| **P0-8** | Tuyên bố tuyệt đối | Đổi “xóa hoàn toàn animation / giải quyết triệt để” thành tiêu chí có phạm vi: không animation ở workflow gửi–nhận chính; các chỗ khác giữ nếu có lợi UX đo được. Xem Bước 7 + §6. |

---

## 2. Quy Chuẩn Semantics & Selection Operations

### 2.1. Thao Tác Với Tài Liệu & Luồng Gửi AI
* **Upload:** Luôn gọi `POST /api/projects/{slug}/upload?side=sources`.
* **Gửi AI (Đơn file — mặc định):**
  - Không cần chọn checkbox.
  - Dịch tài liệu `_wsDoc` đang mở trong editor.
  - Bấm nút **[Dịch tài liệu]** $\to$ kiểm tra dirty: nếu nguồn dirty $\to$ tự lưu atomic vào `sources/` trước khi gửi $\to$ khóa `_runActive = true` synchronous $\to$ gửi request SSE $\to$ nhận stream $\to$ thành công thì tự động lưu vào `results/` và nạp bản mới nhất vào editor kết quả.
* **Gửi AI (Batch — luồng phụ):**
  - Bật nút `#wBatchToggle` trên toolbar cột tập tin $\to$ hiện checkbox.
  - Chọn các file cần dịch qua checkbox hoặc shift-click.
  - Nút chuyển thành **[Dịch hàng loạt (N)]** $\to$ gọi `translateBatch(selectedSources())`.
   - Luồng batch dịch tuần tự từng file, kiểm tra cờ `_cancelRequested` giữa các file để dừng an toàn, không ghi đè kết quả file đang mở nếu người dùng không chọn nó.
* **Lưu Nguồn / Kết quả:**
  - Nút **[Lưu nguồn]**: gọi `saveSide('sources')`.
  - Nút **[Lưu kết quả]**: gọi `saveSide('results')`.
  - Không còn khái niệm `_wsTab` ngầm định.
* **Đổi tên:**
  - Khi tắt batch $\to$ đổi tên cho tài liệu đang mở `_wsDoc` (đổi đồng thời cả nguồn và kết quả nếu có).
  - Khi bật batch $\to$ chỉ cho phép khi checkbox chọn đúng 1 file.
* **Xóa:**
  - Khi tắt batch $\to$ xóa tài liệu đang mở (có dialog chọn xóa nguồn, xóa kết quả, hoặc xóa cả hai).
  - Khi bật batch $\to$ xóa danh sách file đã chọn (`actionFiles()`).
* **Đóng sách EPUB:**
  - Sử dụng helper thuần `selectedResults()` (khi bật batch) hoặc lấy tất cả file có kết quả.
* **Các công cụ file (Ghép, Chia, Đổi định dạng):**
  - Trong mỗi dialog, có radio chọn tường minh: `(o) File Nguồn` / `( ) File Kết quả`.

---

## 3. Thứ Tự 8 Bước Triển Khai Kèm Test Gates Chi Tiết

```text
[Bước 0: Baseline & Docs] (ĐÃ HOÀN TẤT)
          │
          ▼
[Bước 1: Helper Thuần SSE & Promise] ──► Test gate: test_sse_parser.mjs (12 kịch bản thuần)
          │
          ▼
[Bước 2: Editor Textarea Migration]  ──► Test gate: hygiene + boot smoke test
          │
          ▼
[Bước 3: Unified Document List]     ──► Test gate: test_workspace_pure.mjs + CSS batch hide
          │
          ▼
[Bước 4: Navigation Cha–Con]         ──► Test gate: showView() + dọn #v-tools + modal dirty
          │
          ▼
[Bước 5: Luồng Gửi AI & Run Guard]  ──► Test gate: _runActive sync lock + atomic save
          │
          ▼
[Bước 6: Batch Tuần Tự & Dialogs]   ──► Test gate: _cancelRequested + radio side
          │
          ▼
[Bước 7: CSS 38/62 & Responsive]     ──► Test gate: layout 38/62 + media query < 820px
          │
          ▼
[Bước 8: Nghiệm Thu 10 Tiêu Chí UX]  ──► Test gate: Toàn bộ pytest + node tests + 10 UX criteria
```

---

### Bước 0 — Khóa Baseline & Tài Liệu (ĐÃ XONG)
1. Commit sạch `main`: commit `f50ce2a: 🔖 v3.6.0: Tên dự án + slug không dấu & gọn header Biên dịch`.
2. Tạo branch thi công: `git checkout -b refactor/webui-unified-workspace`.
3. Đánh dấu `docs/27_*` là SUPERSEDED.
4. Ghi chú quy chuẩn Unified Workspace vào `docs/04_*`.
5. Cập nhật `docs/BACKLOG.md` và `docs/ROADMAP.md`.

---

### Bước 1 — Helper Thuần SSE Stream, Promise & Tiến Độ (single-source classic + classic_loader, cấm VM cho hàm thuần)
1. Viết `parseSSEChunk(buffer, chunkText, onEvent)` + `readSSE(resp, h)` ngay trong `web/js/app.js` (single-source classic) (CRLF → `\n`, bóc `\n\n`, parse `event:/data:`, JSON hỏng ném lỗi rõ, `finally { releaseLock }`, flush `TextDecoder` ở EOF, thiếu terminal thì throw). `web/js/app.js` chỉ import/re-export/gắn `window` để dùng chung, không chứa logic parse.
2. Viết `pairDocuments`, `filterDocuments`, `selectedSources`, `selectedResults`, `toolPruneSel` ngay trong `web/js/batch.js` (single-source classic).
3. Chốt cơ chế browser là ES module, không dùng hai cơ chế song song: `app.js` và `batch.js` giữ classic (không `type=module` để tránh rủi ro thứ tự load); các hàm được gọi bởi inline handler hoặc module legacy phải gắn rõ lên `window`. Các script phụ thuộc phải được import từ entrypoint hoặc giữ classic theo thứ tự hiện hữu, không dựa vào thứ tự ngẫu nhiên giữa module và `defer`. Không npm, không bundler, vẫn offline. Node test nạp trực tiếp qua `tests/classic_loader.mjs`, cấm VM/DOM stub cho hàm thuần.
4. Đưa `renderTranslateProgress(cur, total, pct, el)` ra module scope để tái sử dụng.
5. Chuyển đổi `saveSide()`, `saveSrc()`, `saveRes()` trong `web/js/workspace.js` thành async function trả Promise và throw lỗi khi server báo lỗi.
6. Viết bộ kiểm thử thuần `tests/test_sse_parser.mjs` (12 test: 10 cũ + 1 cắt giữa byte UTF-8 + 1 flush decoder ở EOF, xem §4.1).

**Test gate Bước 1:**
```bash
node --test tests/test_sse_parser.mjs tests/test_batch_skip.mjs tests/test_boot.mjs
```

---

### Bước 2 — Chuyển Đổi Editor Sang `<textarea class="pane">`
1. Sửa `web/index.html`:
   - Thay `<div id="tSrc" contenteditable="true" class="pane"></div>` bằng `<textarea id="tSrc" class="pane" placeholder="Nội dung nguồn..."></textarea>`.
   - Thay `<div id="tOut" contenteditable="true" class="pane"></div>` bằng `<textarea id="tOut" class="pane" placeholder="Kết quả AI..."></textarea>`.
2. Cập nhật mã JavaScript từ `.textContent` sang `.value`:
   - `web/js/workspace.js`: các hàm đọc/ghi nội dung editor (`tSrc.value`, `tOut.value`, `countChars()`, dirty check).
   - `web/js/init.js`: hàm `beforeunload` kiểm tra dirty dùng `.value`.
   - `web/js/diff.js`: hàm đọc văn bản nguồn/kết quả dùng `.value`.
   - `web/js/preview.js`: hàm lấy markdown render dùng `.value`.
   - `web/js/findreplace.js`: bỏ cơ chế `<mark>` và `execCommand`; sử dụng API chuẩn `textarea.setSelectionRange(start, end)` và `textarea.focus()`.
3. Cập nhật `tests/test_frontend_hygiene.py`: cập nhật các assertion kiểm tra `textarea.pane` thay cho `contenteditable`.
4. Bổ sung test riêng cho migration (Bước 2 lớn hơn mô tả): Unicode tiếng Việt (Unikey/EVKey, không nuốt dấu/nhảy caret), newline `\n` vs `\n\n`, find/replace nhiều hit + selection sau replace (`setSelectionRange`), dirty state `tSrc/tOut`, đồng bộ cuộn khi hai pane lệch độ dài, paste plain-text **giữ undo** (`setRangeText`, `execCommand` chỉ fallback — gán `value` trực tiếp làm mất lịch sử undo). Các test này phải được gọi trực tiếp trong test gate, không chỉ ghi trong checklist.
5. **Điểm còn thiếu đã biết, 29/09 (chưa làm): highlight toàn văn tìm kiếm.** Bản cũ dùng `<mark>`/innerHTML hiện toàn bộ kết quả một lượt để quét mắt; bản textarea chỉ hiện số lượng + nhảy từng cái (`setSelectionRange`). Textarea không có DOM con nên không thể `<mark>` trực tiếp — muốn lại phải dựng lớp overlay đồng bộ scroll (việc riêng, chưa duyệt).
6. **Highlight nền backdrop (xong 02/10):** mỗi textarea bọc trong `.edwrap` + `<div class="pane hlback">` đè sau; khi tìm kiếm, textarea trong suốt chữ (`color:transparent`, caret giữ nguyên), backdrop hiện cùng text kèm `<mark>` (`.cur` cho match hiện tại, cap 1000 marks). Chỉ bật khi có matches ở pane đó — gõ thường tắt hẳn, editor nguyên vẹn. Đang gõ IME (`compositionstart`) thì ẩn lớp nền để chữ soạn luôn thấy. Scroll/caret/selection thật vẫn của textarea. Giới hạn đã biết: scrollbar textarea làm lệch bề rộng wrap vài px ở dòng biên; wrap toggle đồng bộ class sang backdrop.

**Test gate Bước 2:**
```bash
python3 -m pytest tests/test_frontend_hygiene.py -k "test_source_pane_is_full_editor or test_preview_safety"
node tests/test_boot.mjs
node --test tests/test_textarea_migration.mjs
```

---

### Bước 3 — Hợp Nhất Document List & Chế Độ Batch
1. Các hàm thuần xử lý tài liệu sống sẵn trong `web/js/batch.js` (single-source, test qua `classic_loader.mjs`):
   - `pairDocuments(sources, results)`: gom nhóm file nguồn và file kết quả cùng tên thành danh sách cặp `{ name, hasSource, hasResult, status }`.
   - `filterDocuments(pairs, query, filterMode)`: lọc theo từ khóa và trạng thái (`'all' | 'translated' | 'untranslated'`).
   - `selectedSources(pairs, selSet)`: trích xuất mảng tên file có nguồn trong tập đã chọn.
   - `selectedResults(pairs, selSet)`: trích xuất mảng tên file có kết quả trong tập đã chọn.
2. CSS ẩn triệt để checkbox khi không bật batch:
   - Thêm vào `web/css/app.css`:
     ```css
     #wFilesWrap:not(.batch-mode) .wSel,
     #wFilesWrap:not(.batch-mode) #wSelAll {
         display: none !important;
     }
     #wFilesWrap:not(.batch-mode) .w-doc-item {
         cursor: pointer;
     }
     ```
3. Cột Tập tin và Nút Batch Toggle:
   - Thêm nút `#wBatchToggle` trên toolbar cột tập tin.
   - Hiển thị tách 2 khối **Nguồn** (`#wSrcList`) / **Kết quả** (`#wResList`, kèm đếm từng khối) vì phía kết quả lẫn draft/backup — dữ liệu vẫn hợp nhất (`_docList`), selection dùng chung.
   - Khi tắt batch (mặc định): click vào dòng item gọi trực tiếp `wsOpen(name)` nạp cả nguồn và kết quả vào editor.
   - Khi bật batch: hiện checkbox, cho phép tick chọn nhiều file mà không làm thay đổi tài liệu đang mở trên editor.
4. GIỮ NGUYÊN tabs `_wsTab`/`wsTab()` và tab header "Nguồn / Kết quả" (quyết định 29/09/2026 theo phản hồi người dùng: file nguồn và kết quả khác nhau, đều quan trọng; gộp chung gây rối và dễ thao tác nhầm; đổi/xóa riêng từng bên, cùng tên thì hỏi cả cặp). Logic thuần `pairDocuments`/`selectedSources` giữ lại ở `web/js/batch.js` + tests để dùng sau, không đấu vào UI tabs.
5. Viết bộ kiểm thử thuần `tests/test_workspace_pure.mjs` kiểm tra 10 kịch bản ghép cặp, lọc, và trích xuất selection.

**Test gate Bước 3:**
```bash
node --test tests/test_workspace_pure.mjs tests/test_sel_range.mjs tests/test_tool_logic.mjs
python3 -m pytest tests/test_frontend_hygiene.py
! git grep "_wsTab" web/
```

---

### Bước 4 — Navigation Cha–Con (xong 02/10: gỡ nút sidebar + #v-tools theo duyệt)
1. ✅ Hàm điều hướng chuẩn `showView(name)` trong `web/js/app.js` (hiện đúng view, active sidebar, lưu `ct_view`).
2. ✅ Từ card Dự án: `goWS()` gọi `setProject()` rồi `showView('workspace')`, không phụ thuộc nút sidebar.
3. ✅ Modal `askDirty()` + `#dirtyDlg` (Lưu/Bỏ/Hủy) dùng cho đổi tài liệu và gửi AI khi kết quả dirty.
4. ⏸️ CHƯA LÀM (xóa tính năng — chờ duyệt): gỡ nút sidebar "Biên dịch"; gỡ `#v-tools` + `tools.js`. Lý do dừng: bài học Bước 3 — không xóa UI đang có người dùng trước khi được duyệt rõ.

**Test gate Bước 4:**
```bash
node tests/test_boot.mjs
python3 -m pytest tests/test_frontend_hygiene.py
```

---

### Bước 5 — Luồng Gửi AI 1 File Trực Tiếp & Thắt Chặt Tiến Trình
1. Khóa tiến trình đồng bộ (Synchronous lock) + guard JS (CSS không đủ):
   - Dùng state `_runState`: `idle`, `preparing`, `running`, `cancelling`. Vào `preparing` đồng bộ ngay đầu `translateActiveDocument()` trước mọi `await`, để click kép không tạo hai phiên.
   - `[data-run-lock]` + `body.running` chỉ là lớp visual. Mọi hàm mutating (`wsOpen`, `wsUpload`, `saveSide`, `wsRenameSel`, `wsDelGo`, `goProjectsWithGuard`, `sendOpen`) đều phải có guard JS. Khi `_runState === 'running'` hoặc `'cancelling'`, từ chối thao tác; khi `'preparing'`, chỉ cho phép các thao tác save nội bộ của chính phiên hiện tại.
2. Guard result dirty trước chạy (P0-2, theo `30 §6.3`):
   - Khi `_runState === 'preparing'`, nếu `sourceDirty()` → gọi `saveSide('sources', { internalRun: true })` atomic trước khi gửi.
   - Nếu `resultDirty()` → `askDirty({Lưu/Bỏ/Hủy})`, chỉ chạy tiếp khi chọn `save` (gọi `saveSide('results', { internalRun: true })`) hoặc `discard`; `cancel` thì chuyển về `idle`, giữ nguyên editor.
   - Không dùng khôi phục `oldResultText` sau lỗi để thay thế guard này.
3. Bất biến ngữ cảnh (Invariant Snapshot):
   - Chụp snapshot `const runProject = wsProj(); const runFile = _wsDoc;` ngay đầu phiên dịch.
   - Mọi sự kiện SSE và callback chỉ được cập nhật giao diện nếu `wsProj() === runProject && _wsDoc === runFile`.
4. Bảo toàn dữ liệu editor + contract done (P0-6):
   - Giữ `oldResultText`, KHÔNG xóa `tOut` khi nhận chunk đầu — stream render vào buffer `runChunks`, chỉ swap vào editor sau `done` + GET đĩa thành công. Hủy/lỗi mạng → khôi phục nguyên vẹn, không lưu output dở (đúng manifesto fail-fast).
   - Contract server: `dịch xong toàn bộ → _persist_output (atomic save + upsert done + log ok) → emit done`. UI chỉ báo `✅ Xong! Đã lưu vào results/<file>` sau `done`. Merge partial → `emit error + {saved, failed}`, UI báo từng file.
   - Khi nhận event `done`: cập nhật kết quả mới, đánh dấu `_paneSaved.results = true`, hiển thị thông báo `✅ Xong! Đã lưu vào results/<file>`.
   - Hiển thị đầy đủ cảnh báo chất lượng nếu `d.warnings` có dữ liệu.
5. Hủy SSE bằng AbortController (P0-3):
   - `translateActiveDocument()` tạo `AbortController`, truyền `signal` vào `fetch('/api/translate')`. Bấm Hủy → `controller.abort()` + `_cancelRequested=true` + `POST /api/translate/cancel`.
   - Giữ nguyên payload server `{error, cancelled}` (cấm rút gọn thành `{error:j.error}`). Phân biệt hiển thị: `cancel` → “⏹ Đã hủy (giữ kết quả cũ)”; `provider error` → “Lỗi: …”; `network error` → “Mất kết nối: …”.
6. Reload kết quả an toàn nếu GET sau `done` gặp lỗi:
   - Hiển thị nút bấm DOM thuần `reloadResult(project, file)` nạp lại trực tiếp từ đĩa, không dùng `javascript:` link.

**Test gate Bước 5:**
```bash
node --test tests/test_sse_parser.mjs tests/test_workspace_pure.mjs
node --test tests/test_translate_guard.mjs
python3 -m pytest tests/test_server.py tests/test_translate_flow.py tests/test_translate_service.py -q
```

`tests/test_translate_guard.mjs` bắt buộc kiểm tra: click kép chỉ tạo một phiên; source dirty được save trong `preparing`; result dirty có đủ ba nhánh Save/Discard/Cancel; `saveSide()` bị chặn khi `running` nhưng được phép với `internalRun` khi `preparing`; cancel phân biệt với lỗi provider và không ghi output dở.

---

### Bước 6 — Batch Tuần Tự & Dialogs Theo Context
1. Cờ hủy batch an toàn + AbortController per-file:
   - Định nghĩa `_cancelRequested = false;`. Khi bấm Hủy $\to$ gán `_cancelRequested = true`, `abort()` request in-flight hiện tại và `POST /api/translate/cancel`.
   - Vòng lặp `translateBatch(files)` kiểm tra `if (_cancelRequested) break;` giữa các file để dừng ngay lập tức. Báo đúng `Đã dừng sau k/n file`, phân biệt hủy vs lỗi provider.
2. Xử lý selection trong batch:
   - Nút gửi AI phân nhánh: nếu batch mode bật $\to$ dịch `selectedSources()`; nếu batch mode tắt $\to$ dịch `_wsDoc`.
   - Sau khi hoàn thành hoặc hủy: làm mới danh sách tài liệu và prune selection (`toolPruneSel`).
3. Chuẩn hóa dialogs theo ngữ cảnh:
   - Trong các dialog Ghép (`mergeDlg`), Chia (`splitDlg`), Đổi định dạng (`convertDlg`): thêm radio tường minh: `(o) File Nguồn` / `( ) File Kết quả`.
   - Đổi tên: bỏ batch rename phức tạp; chỉ cho phép đổi tên đơn lẻ khi chọn đúng 1 file (`actionFiles().length === 1`).

**Test gate Bước 6:**
```bash
node --test tests/test_batch_skip.mjs tests/test_workspace_pure.mjs
python3 -m pytest tests/test_plugin_routes.py tests/test_plugins.py -q
```

---

### Bước 7 — Bố Cục 50/50, Full-view Kết Quả & Responsive (phạm vi hẹp, không tuyệt đối)
1. Bố cục Dual Editor hai pane bằng nhau:
   - Wrapper `#editorCols` chứa `#colSrc` và `#colRes`, mỗi cột `flex: 1 1 0`.
   - Hai pane bằng nhau để số dòng wrap khớp nhau, cuộn đồng bộ theo tỷ lệ không bị lệch (bản 38/62 cũ làm dòng wrap sai khác nhau, kéo xuống là lệch hoàn toàn).
2. Nút full-view kết quả `#btnFullRes` trên header Kết quả:
   - Bật `body.resfull` → ẩn cả khối tập tin (`#wFilesWrap`) lẫn cột nguồn (`#colSrc`), kể cả các nút của chúng; editor kết quả chiếm toàn bộ chiều rộng.
   - Không dùng kiểu thu gọn cột nguồn (để lại header/nút đè lên nhau).
3. Nguyên tắc animation có phạm vi (P0-8):
   - Không dùng animation/transition cho workflow gửi–nhận chính (nút Gửi/Dừng, progress, editor swap) để phản hồi tức thì.
   - Các hiệu ứng trang trí khác chỉ giữ nếu có lợi UX đo được, không biến thành luật cấm toàn bộ CSS.
3. Responsive & Breakpoints:
   - Màn hình rộng ($\ge 1180\text{px}$): 3 cột đầy đủ (Tập tin: 240px, Nguồn: 38%, Kết quả: 62%).
   - Màn hình vừa ($960\text{px} - 1179\text{px}$): cột tập tin thu gọn 200px.
   - Màn hình nhỏ ($< 820\text{px}$): cột tập tin và 2 pane editor chuyển sang xếp dọc (flex-direction: column) đảm bảo khả dụng trên tablet/laptop nhỏ.
4. Sync-scroll mượt mà:
   - Đồng bộ cuộn giữa `#tSrc` và `#tOut` theo tỷ lệ phần trăm (percentage ratio) kèm cờ khóa đệ quy (`_syncLock`).

**Test gate Bước 7:**
```bash
python3 -m pytest tests/test_frontend_hygiene.py
node --test tests/test_boot.mjs
```

---

### Bước 8 — Nghiệm Thu: suites tự động + checklist browser thủ công
Suites tự động (đã xanh): `python3 -m pytest tests/ -q` + toàn bộ `node --test tests/*.mjs`.

Checklist browser thủ công (chưa ai chạy — cần người dùng kiểm trên Chrome/Firefox, macOS/Windows):
1. Gõ tiếng Việt IME (Unikey/EVKey) trong 2 textarea: không nuốt dấu, không nhảy caret; Ctrl+Z sau paste vẫn hoàn tác được.
2. Layout 50/50: 2 pane bằng nhau, cuộn đồng bộ không lệch khi 2 bên dài khác nhau; nút full-view `⛶` ẩn/hiện đúng cả khối tập tin + cột nguồn.
3. Dirty guard: sửa nguồn → Gửi AI tự lưu nguồn; sửa kết quả → dialog Lưu/Bỏ/Hủy; Hủy thì giữ nguyên bản.
4. Hủy giữa chừng: báo “Đã hủy (giữ kết quả cũ)”, không báo thất bại; editor không mất chữ.
5. Batch 3 file → Hủy giữa chừng: dừng đúng, báo đúng số file đã xong.
6. Dịch AI thật 1 file end-to-end: tiến độ chunk, auto-save `results/`, cảnh báo quality nếu có.
7. EPUB từ results mở chuẩn trên Calibre/Sigil; Diff 2 cột đúng cặp đang mở.
8. Refresh (F5) giữa chừng: project + file list được khôi phục, không hỏi thừa. Giới hạn đã biết: file đang mở trước đó không tự mở lại (chỉ nhớ project).
9. Responsive `< 960px`: cột tập tin + 2 editor xếp dọc, không tràn.

**Test gate Bước 8 (Cổng nghiệm thu cuối cùng):**
```bash
python3 -m pytest tests/ -q
node --test tests/test_boot.mjs tests/test_batch_skip.mjs tests/test_sel_range.mjs tests/test_tool_logic.mjs tests/test_sse_parser.mjs tests/test_workspace_pure.mjs
```

---

## 4. Mã Nguồn Handoff Chuẩn Hóa

### 4.1. `tests/test_sse_parser.mjs` (12 Kịch Bản Test Thuần — nạp từ `web/js/app.js`, cấm VM/DOM)
```javascript
// Test thuần SSE — nạp trực tiếp từ web/js/app.js (single-source), không vm, không DOM.
// Chạy: node --test tests/test_sse_parser.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { loadClassic } from './classic_loader.mjs';

const { parseSSEChunk, readSSE } = await loadClassic('web/js/app.js', ['parseSSEChunk', '_sseHandle', 'readSSE']);

function mockResponse(chunks, onReleaseLock) {
  let idx = 0;
  return {
    body: {
      getReader() {
        return {
          async read() {
            if (idx >= chunks.length) return { done: true, value: undefined };
            const val = typeof chunks[idx] === 'string' ? new TextEncoder().encode(chunks[idx]) : chunks[idx];
            idx++;
            return { done: false, value: val };
          },
          releaseLock() {
            if (onReleaseLock) onReleaseLock();
          }
        };
      }
    }
  };
}

const plain = v => JSON.parse(JSON.stringify(v));

test('1. parseSSEChunk: bóc tách sự kiện đơn lẻ kèm CRLF', () => {
  const raw = 'event: chunk\r\ndata: {"i":1,"n":2,"text":"Xin chào"}\r\n\r\n';
  const events = [];
  const rem = parseSSEChunk('', raw, (ev, dt) => events.push({ ev, dt }));
  assert.equal(rem, '');
  assert.equal(events.length, 1);
  assert.equal(events[0].ev, 'chunk');
  assert.equal(events[0].dt.text, 'Xin chào');
});

test('2. parseSSEChunk: ghép mảnh dữ liệu phân tách qua 2 chunks', () => {
  const events = [];
  const rem1 = parseSSEChunk('', 'event: chunk\ndata: {"i":1,', (ev, dt) => events.push({ ev, dt }));
  assert.equal(rem1, 'event: chunk\ndata: {"i":1,');
  assert.equal(events.length, 0);

  const rem2 = parseSSEChunk(rem1, '"text":"Hoàn tất"}\n\n', (ev, dt) => events.push({ ev, dt }));
  assert.equal(rem2, '');
  assert.equal(events.length, 1);
  assert.equal(events[0].dt.text, 'Hoàn tất');
});

test('3. parseSSEChunk: xử lý nhiều sự kiện trong cùng 1 chunk', () => {
  const raw = 'event: progress\ndata: {"c":1,"t":2}\n\nevent: chunk\ndata: {"text":"A"}\n\nevent: done\ndata: {"ok":true}\n\n';
  const events = [];
  const rem = parseSSEChunk('', raw, (ev, dt) => events.push({ ev, dt }));
  assert.equal(rem, '');
  assert.equal(events.length, 3);
  assert.equal(events[0].ev, 'progress');
  assert.equal(events[1].ev, 'chunk');
  assert.equal(events[2].ev, 'done');
});

test('4. parseSSEChunk: ném lỗi lập tức khi gặp dữ liệu JSON hỏng', () => {
  const raw = 'event: chunk\ndata: {invalid-json}\n\n';
  assert.throws(
    () => parseSSEChunk('', raw, () => {}),
    /không phải JSON hợp lệ/
  );
});

test('5. parseSSEChunk: bỏ qua ping và dòng comment SSE (: ping)', () => {
  const raw = ': ping\n\nevent: chunk\ndata: {"text":"Valid"}\n\n';
  const events = [];
  const rem = parseSSEChunk('', raw, (ev, dt) => events.push({ ev, dt }));
  assert.equal(rem, '');
  assert.equal(events.length, 1);
  assert.equal(events[0].dt.text, 'Valid');
});

test('6. readSSE: xử lý đầy đủ chuỗi progress -> chunk -> done', async () => {
  const raw = 'event: progress\ndata: {"c":1,"t":1}\n\nevent: chunk\ndata: {"text":"Kết quả"}\n\nevent: done\ndata: {"ok":true}\n\n';
  const resp = mockResponse([raw]);
  const chunks = [];
  const res = await readSSE(resp, { onChunk: j => chunks.push(j) });
  assert.equal(chunks.length, 1);
  assert.equal(chunks[0].text, 'Kết quả');
  assert.deepEqual(plain(res.done), { ok: true });
});

test('7. readSSE: trả về đối tượng lỗi khi nhận event error', async () => {
  const raw = 'event: error\ndata: {"error":"Rate limit reached","cancelled":false}\n\n';
  const resp = mockResponse([raw]);
  const res = await readSSE(resp, {});
  assert.equal(res.error.error, 'Rate limit reached');
  assert.equal(res.error.cancelled, false);
});

test('8. readSSE: luôn giải phóng lock stream qua releaseLock()', async () => {
  let lockedReleased = false;
  const raw = 'event: done\ndata: {"ok":true}\n\n';
  const resp = mockResponse([raw], () => { lockedReleased = true; });
  await readSSE(resp, {});
  assert.equal(lockedReleased, true);
});

test('9. readSSE: giải phóng lock cả khi xảy ra lỗi parse JSON', async () => {
  let lockedReleased = false;
  const raw = 'event: chunk\ndata: {bad}\n\n';
  const resp = mockResponse([raw], () => { lockedReleased = true; });
  await assert.rejects(async () => readSSE(resp, {}));
  assert.equal(lockedReleased, true);
});

test('10. readSSE: ném lỗi nếu stream đóng bất thường khi chưa có done/error', async () => {
  const raw = 'event: chunk\ndata: {"text":"Dang do"}\n\n';
  const resp = mockResponse([raw]);
  await assert.rejects(
    async () => readSSE(resp, {}),
    /Luồng AI kết thúc mà không có sự kiện done hoặc error/
  );
});

test('11. readSSE (P0-5): giữ nguyên UTF-8 khi network chunk cắt giữa byte tiếng Việt/emoji', async () => {
  const text = 'Tiếng Việt ễ — 🎉';
  const payload = `event: chunk\ndata: ${JSON.stringify({ i: 1, n: 1, text })}\n\nevent: done\ndata: {"ok":true}\n\n`;
  const bytes = new TextEncoder().encode(payload);
  // Cắt ở mọi vị trí byte để mô phỏng chia gói mạng xấu nhất, kể cả giữa byte UTF-8.
  for (const cut of [1, 7, 13, 25, bytes.length - 10]) {
    const resp = mockResponse([bytes.slice(0, cut), bytes.slice(cut)]);
    const chunks = [];
    await readSSE(resp, { onChunk: j => chunks.push(j) });
    assert.equal(chunks[0].text, text, `sai ở cut=${cut}`);
  }
});

test('12. readSSE (P0-5): flush TextDecoder ở EOF trước khi kết luận stream', async () => {
  const raw = 'event: done\ndata: {"ok":true}\n\n';
  const bytes = new TextEncoder().encode(raw);
  const resp = mockResponse([bytes.slice(0, -1), bytes.slice(-1)]);
  const res = await readSSE(resp, {});
  assert.deepEqual(plain(res.done), { ok: true });
});
```

---

### 4.2. `tests/test_workspace_pure.mjs` (10 Kịch Bản — nạp từ `web/js/batch.js`, cấm VM)
```javascript
// Test thuần Document List — nạp trực tiếp từ web/js/batch.js (single-source), không vm, không DOM.
// Chạy: node --test tests/test_workspace_pure.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { loadClassic } from './classic_loader.mjs';

const { pairDocuments, filterDocuments, selectedSources, selectedResults, toolPruneSel } =
  await loadClassic('web/js/batch.js', ['pairDocuments', 'filterDocuments', 'selectedSources', 'selectedResults', 'toolPruneSel']);

test('1. pairDocuments: ghép cặp file cùng tên thành trạng thái both', () => {
  const pairs = pairDocuments(['01.txt', '02.txt'], ['01.txt', '02.txt']);
  assert.equal(pairs.length, 2);
  assert.equal(pairs[0].name, '01.txt');
  assert.equal(pairs[0].status, 'both');
  assert.equal(pairs[1].status, 'both');
});

test('2. pairDocuments: nhận diện file chỉ có nguồn (source_only)', () => {
  const pairs = pairDocuments(['01.txt', '02.txt'], ['01.txt']);
  assert.equal(pairs.length, 2);
  assert.equal(pairs[1].name, '02.txt');
  assert.equal(pairs[1].status, 'source_only');
  assert.equal(pairs[1].hasSource, true);
  assert.equal(pairs[1].hasResult, false);
});

test('3. pairDocuments: nhận diện file chỉ có kết quả (result_only)', () => {
  const pairs = pairDocuments(['01.txt'], ['01.txt', '03.txt']);
  assert.equal(pairs.length, 2);
  assert.equal(pairs[1].name, '03.txt');
  assert.equal(pairs[1].status, 'result_only');
  assert.equal(pairs[1].hasSource, false);
  assert.equal(pairs[1].hasResult, true);
});

test('4. pairDocuments: sắp xếp tự nhiên theo thứ tự số (natural sort)', () => {
  const pairs = pairDocuments(['ch10.md', 'ch2.md', 'ch1.md'], []);
  assert.deepEqual(pairs.map(p => p.name), ['ch1.md', 'ch2.md', 'ch10.md']);
});

test('5. filterDocuments: lọc theo từ khóa tìm kiếm không phân biệt hoa thường', () => {
  const pairs = pairDocuments(['Hoi_1.md', 'Hoi_2.md', 'Vi_du.md'], []);
  const filtered = filterDocuments(pairs, 'hoi', 'all');
  assert.deepEqual(filtered.map(p => p.name), ['Hoi_1.md', 'Hoi_2.md']);
});

test('6. filterDocuments: lọc chế độ translated chỉ lấy file đã có kết quả', () => {
  const pairs = pairDocuments(['a.md', 'b.md'], ['b.md']);
  const filtered = filterDocuments(pairs, '', 'translated');
  assert.deepEqual(filtered.map(p => p.name), ['b.md']);
});

test('7. filterDocuments: lọc chế độ untranslated chỉ lấy file chưa có kết quả', () => {
  const pairs = pairDocuments(['a.md', 'b.md'], ['b.md']);
  const filtered = filterDocuments(pairs, '', 'untranslated');
  assert.deepEqual(filtered.map(p => p.name), ['a.md']);
});

test('8. selectedSources: chỉ trích xuất các file có nguồn trong tập đã chọn', () => {
  const pairs = pairDocuments(['ch1.md'], ['ch1.md', 'ch2.md']); // ch2 là result_only
  const selSet = new Set(['ch1.md', 'ch2.md']);
  const srcs = selectedSources(pairs, selSet);
  assert.deepEqual(srcs, ['ch1.md']);
});

test('9. selectedResults: chỉ trích xuất các file có kết quả trong tập đã chọn', () => {
  const pairs = pairDocuments(['ch1.md', 'ch3.md'], ['ch1.md']); // ch3 là source_only
  const selSet = new Set(['ch1.md', 'ch3.md']);
  const ress = selectedResults(pairs, selSet);
  assert.deepEqual(ress, ['ch1.md']);
});

test('10. toolPruneSel: loại bỏ các file không còn tồn tại khỏi selection', () => {
  const sel = ['a.txt', 'b.txt', 'deleted.txt'];
  const allCurrent = ['a.txt', 'b.txt', 'c.txt'];
  const pruned = toolPruneSel(sel, allCurrent);
  assert.deepEqual(pruned, ['a.txt', 'b.txt']);
});
```

---

### 4.3. Logic thuần sống trong `app.js`/`batch.js` (single-source, test qua `classic_loader.mjs`)
```javascript
// web/js/batch.js — các hàm thuần, browser chạy trực tiếp, test nạp qua classic_loader.
export function pairDocuments(sources, results) {
    const srcSet = new Set(sources || []);
    const resSet = new Set(results || []);
    const allNames = Array.from(new Set([...srcSet, ...resSet])).sort((a, b) =>
        a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' })
    );
    return allNames.map(name => {
        const hasSource = srcSet.has(name);
        const hasResult = resSet.has(name);
        let status = 'both';
        if (hasSource && !hasResult) status = 'source_only';
        else if (!hasSource && hasResult) status = 'result_only';
        return { name, hasSource, hasResult, status };
    });
}

export function filterDocuments(pairs, query, filterMode) {
    if (!pairs) return [];
    let list = pairs;
    if (query && query.trim()) {
        const q = query.trim().toLowerCase();
        list = list.filter(p => p.name.toLowerCase().includes(q));
    }
    if (filterMode === 'translated') {
        list = list.filter(p => p.hasResult);
    } else if (filterMode === 'untranslated') {
        list = list.filter(p => p.hasSource && !p.hasResult);
    }
    return list;
}

export function selectedSources(pairs, selSet) {
    if (!pairs || !selSet) return [];
    return pairs.filter(p => selSet.has(p.name) && p.hasSource).map(p => p.name);
}

export function selectedResults(pairs, selSet) {
    if (!pairs || !selSet) return [];
    return pairs.filter(p => selSet.has(p.name) && p.hasResult).map(p => p.name);
}

export function toolPruneSel(sel, allCurrent) {
    const keep = new Set(allCurrent || []);
    return (sel || []).filter(n => keep.has(n));
}
```

> `web/js/app.js` chứa `parseSSEChunk` + `readSSE` (single-source) với `TextDecoder('utf-8', {stream:true})`, giữ nguyên payload `error` gồm `{error, cancelled, saved?, failed?}`.

---

### 4.4. `web/js/app.js` (parseSSEChunk, readSSE, showView, setRunning)
```javascript
// web/js/app.js — nguồn duy nhất, chạy trực tiếp, test nạp qua classic_loader.
export function parseSSEChunk(buffer, chunkText, onEvent) {
    buffer = (buffer || '') + (chunkText || '').replace(/\r\n/g, '\n');
    let idx;
    while ((idx = buffer.indexOf('\n\n')) >= 0) {
        const blk = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        if (!blk.trim() || blk.startsWith(':')) continue;
        const evMatch = blk.match(/^event:\s*(\w+)/m);
        const ev = evMatch ? evMatch[1] : 'message';
        const dtMatches = [...blk.matchAll(/^data:\s*(.*)$/gm)].map(m => m[1]);
        if (!dtMatches.length) continue;
        const dtStr = dtMatches.join('\n');
        let j;
        try {
            j = JSON.parse(dtStr);
        } catch (e) {
            throw new Error(`Dữ liệu SSE sự kiện "${ev}" không phải JSON hợp lệ: ${dtStr}`);
        }
        if (onEvent) onEvent(ev, j);
    }
    return buffer;
}

// SSE reader chuẩn hóa với cơ chế releaseLock và xử lý đóng bất thường
// LƯU Ý: giữ nguyên object error `{error, cancelled, saved?, failed?}` — cấm rút gọn.
export async function readSSE(resp, h) {
    if (!resp || !resp.body) throw new Error('Response không có body stream.');
    const rd = resp.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    let terminal = null;
    try {
        while (true) {
            const { done, value } = await rd.read();
            if (done) break;
            const text = dec.decode(value, { stream: true });
            buf = parseSSEChunk(buf, text, (ev, j) => {
                if (ev === 'chunk' && h.onChunk) h.onChunk(j);
                else if (ev === 'progress' && h.onProgress) h.onProgress(j);
                else if (ev === 'done') {
                    if (h.onDone) h.onDone(j);
                    terminal = { done: j };
                } else if (ev === 'error') {
                    if (h.onError) h.onError(j);
                    terminal = { error: j };
                }
            });
            if (terminal) return terminal;
        }
        // Flush byte UTF-8 còn treo trong decoder trước khi kiểm tra terminal.
        const tail = dec.decode();
        if (tail) {
            buf = parseSSEChunk(buf, tail, (ev, j) => {
                if (ev === 'chunk' && h.onChunk) h.onChunk(j);
                else if (ev === 'progress' && h.onProgress) h.onProgress(j);
                else if (ev === 'done') {
                    if (h.onDone) h.onDone(j);
                    terminal = { done: j };
                } else if (ev === 'error') {
                    if (h.onError) h.onError(j);
                    terminal = { error: j };
                }
            });
        }
        if (!terminal) {
            throw new Error('Luồng AI kết thúc mà không có sự kiện done hoặc error.');
        }
        return terminal;
    } finally {
        try { rd.releaseLock(); } catch (e) {}
    }
}

// Hết phần SSE thuần (dưới đây là code app.js dùng DOM).
// Phần dưới đây thuộc web/js/app.js — không đặt trong pure module vì dùng DOM.
// Điều hướng view trung tâm an toàn
function showView(name) {
    if (typeof document === 'undefined') return;
    document.querySelectorAll('.view').forEach(v => v.classList.remove('on'));
    const target = document.getElementById('v-' + name);
    if (target) target.classList.add('on');
    document.querySelectorAll('#side [data-v]').forEach(b => {
        b.classList.toggle('on', b.dataset.v === name);
    });
    try { localStorage.setItem('ct_view', name); } catch (e) {}
    if (name === 'docs' && typeof loadDocList === 'function') loadDocList();
}
```

---

### 4.5. CSS Quy Định Ẩn Checkbox Ngoài Batch Mode Trong `web/css/app.css`
```css
/* --- Document List & Selection Quy Chuẩn --- */

/* Ẩn checkbox hoàn toàn khi không bật batch-mode */
#wFilesWrap:not(.batch-mode) .wSel,
#wFilesWrap:not(.batch-mode) #wSelAll {
    display: none !important;
}

#wFilesWrap:not(.batch-mode) .w-doc-item {
    cursor: pointer;
}

#wFilesWrap.batch-mode .wSel {
    display: inline-block !important;
    margin-right: 6px;
}

#wBatchToggle.active {
    background: var(--bg-hover);
    color: var(--accent);
}

/* Khóa visual khi đang dịch — KHÔNG thay guard JS (xem Bước 5 P0-4) */
body.running [data-run-lock] {
    pointer-events: none !important;
    opacity: 0.5 !important;
}
```

---

### 4.6. `translateActiveDocument()` + guard JS + AbortController Trong `web/js/workspace.js`
```javascript
let _runState = 'idle'; // idle | preparing | running | cancelling
function rejectWhileRunning({ internalRun = false } = {}) {
    if (internalRun && _runState === 'preparing') return false;
    if (_runState === 'idle') return false;
    toast('AI đang chạy — chờ xong hoặc bấm Hủy.', true);
    return true;
}
// Mọi hàm mutating đều gọi guard này đầu hàm:
// wsOpen, wsUpload, saveSide, wsRenameSel, wsDelGo, goProjectsWithGuard, sendOpen.
// saveSide(paneId, side, { internalRun = false } = {}) gọi
// rejectWhileRunning({ internalRun }); chỉ internalRun=true trong preparing mới được save.
let _runAbort = null;

async function translateActiveDocument() {
    if (rejectWhileRunning()) return;
    const project = wsProj();
    const file = _wsDoc;
    if (!project || !file) {
        toast('Chưa chọn tài liệu để dịch.', true);
        return;
    }

    // 1. KHÓA SYNCHRONOUS NGAY ĐẦU HÀM TRƯỚC MỌI AWAIT
    // preparing chặn chạy kép nhưng vẫn cho phép internal save bên dưới.
    _runState = 'preparing';
    _runActive = true;
    _cancelRequested = false;
    _runAbort = new AbortController();
    setRunning(true);
    setStatus('Đang chuẩn bị gửi AI...');

    const runProject = project;
    const runFile = file;
    const oldResultText = $('tOut').value;

    try {
        // P0-2: guard result dirty TRƯỚC khi gửi — khôi phục sau lỗi không thay thế.
        if (sourceDirty()) {
            setStatus('Đang lưu nguồn trước khi gửi...');
            await saveSide('sources', { internalRun: true });
        }
        if (resultDirty()) {
            const choice = await askDirty({
                title: 'Kết quả đang chỉnh sửa',
                msg: 'Kết quả có thay đổi chưa lưu. Gửi AI sẽ thay bản mới. Lưu / Bỏ thay đổi / Hủy?'
            });
            if (choice === 'cancel') return;
            if (choice === 'save') await saveSide('results', { internalRun: true });
            // 'discard' → chạy tiếp, bản nháp bị thay thế có chủ đích.
        }

        const prompt = getSelectedPrompt();
        const provider = getSelectedProvider();
        const model = getSelectedModel();

        const resp = await fetch('/api/translate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            signal: _runAbort.signal,
            body: JSON.stringify({ project: runProject, file: runFile, prompt, provider_id: provider, model })
        });

        if (!resp.ok) {
            const errJson = await resp.json().catch(() => ({}));
            throw new Error(errJson.error || `Lỗi HTTP ${resp.status}`);
        }

        _runState = 'running';

        // P0-2: KHÔNG xóa tOut khi nhận chunk đầu — gom vào buffer, swap sau done.
        const runChunks = [];
        const res = await readSSE(resp, {
            onProgress: p => {
                if (wsProj() !== runProject || _wsDoc !== runFile) return;
                renderTranslateProgress(p.chunk, p.total, p.pct, $('wProg'));
            },
            onChunk: c => {
                if (wsProj() !== runProject || _wsDoc !== runFile) return;
                runChunks[c.i - 1] = c.text;
                setStatus(`Đã nhận chunk ${c.i}/${c.n} (chưa ghi vào editor)…`);
            }
        });

        // P0-3/P0-6: giữ nguyên payload, phân biệt cancel vs lỗi. done = server đã persist.
        if (res.error) {
            const j = res.error; // {error, cancelled, saved?, failed?}
            if (j.cancelled || _cancelRequested) {
                setStatus('⏹ Đã hủy (giữ kết quả cũ).');
                return;
            }
            throw new Error(j.error || 'Lỗi xử lý từ AI provider');
        }

        // Hoàn tất: nạp bản dịch chuẩn từ đĩa và báo thành công
        if (wsProj() === runProject && _wsDoc === runFile) {
            _paneSaved.results = true;
            markResClean();
            await loadDocumentSide(runProject, runFile, 'results');
            toast(`✅ Xong! Đã lưu vào results/${runFile}`);
            if (res.done && res.done.warnings && res.done.warnings.length) {
                showWarnings(res.done.warnings);
            }
        }
        await listFiles();
    } catch (err) {
        if (err && err.name === 'AbortError') {
            setStatus('⏹ Đã hủy (giữ kết quả cũ).');
            return;
        }
        console.error('Lỗi phiên dịch:', err);
        // Khôi phục nội dung cũ khi thất bại (không dùng thay guard P0-2)
        if (wsProj() === runProject && _wsDoc === runFile) {
            $('tOut').value = oldResultText;
            countChars();
        }
        toast(`Dịch thất bại: ${err.message}`, true);
    } finally {
        _runState = 'idle';
        _runActive = false;
        _runAbort = null;
        setRunning(false);
        setStatus('');
    }
}

async function cancelTl() {
    if (_runState !== 'preparing' && _runState !== 'running') return;
    if (!confirm('Hủy phiên dịch đang chạy? Kết quả cũ giữ nguyên.')) return;
    _cancelRequested = true;
    _runState = 'cancelling';
    try { _runAbort && _runAbort.abort(); } catch (_) {}
    try { await fetch('/api/translate/cancel', { method: 'POST' }); } catch (_) {}
}
```

---

### 4.7. Cơ Chế `tests/classic_loader.mjs` — Single-Source Classic (chốt 29/09)

**Vấn đề.** Logic thuần (`parseSSEChunk`/`readSSE` trong `app.js`, `pairDocuments`… trong `batch.js`) cần được test trực tiếp. Ba phương án đã cân nhắc:

| Phương án | Cách làm | Kết quả cân nhắc |
|---|---|---|
| A. Tách `web/js/pure/*.js` ESM + `import` trong test | Sạch về lý thuyết | **Loại.** Browser classic không `import` được → hoặc duplicate code, hoặc chuyển toàn bộ sang `type=module` (rủi ro thứ tự load + viết lại boot test + nguy cơ trắng trang). Đã thử rồi xóa (`pure/` không còn tồn tại). |
| B. Full-ESM toàn frontend | Một file thật sự | **Hoãn.** Đòi mọi script `type=module`, gắn `window.*` cho hàng chục inline handler, viết lại `test_boot.mjs` (vm không parse được `import`). Lợi ích thẩm mỹ, rủi ro hồi quy cao — sai thời điểm khi vừa phải khôi phục tabs. |
| C. Classic làm chuẩn + trích hàm trong test (đã chọn) | `app.js`/`batch.js` là nguồn duy nhất; test tự cắt hàm gốc ra chạy | **Chốt.** Không đổi 1 byte browser, không build, không VM/DOM. |

**Cách loader hoạt động** (`tests/classic_loader.mjs`, ~100 dòng, stdlib):

1. `loadClassic('web/js/app.js', ['parseSSEChunk', '_sseHandle', 'readSSE'])` đọc file text.
2. `extractOne(src, name)` tìm `function NAME(`, lùi lại lấy tiền tố `async` nếu có, rồi quét từ `{` đầu tiên với **mini-lexer** theo dõi:
   - `//`, `/* */`, string `' "`, template `` ` `` với `${}` lồng nhau (ghi nhớ depth của từng `${` để phân biệt `}` đóng-expression với `}` đóng-block);
   - regex-literal (nhận diện bằng heuristic ký tự trước `/`: `( , = : [ ! & | ? { } ;` hoặc từ khóa `return/typeof/...`) để không nhầm với phép chia;
   - đếm depth `{}`, cắt đúng dấu đóng cân bằng của hàm.
3. Nối các hàm đã trích + `return { ... }`, dựng bằng `Function` (hoặc AsyncFunction nếu có hàm async) và gọi ngay — kết quả là các hàm gốc chạy được trong Node (chỉ dùng `TextDecoder`/`TextEncoder` global, không chạm DOM).
4. Sai là nổ ngay: trích lệch → `SyntaxError` hoặc test hành vi đỏ. Lexer từng bắt được 3 bug của chính nó trong quá trình viết (off-by-one `${}`, mất tiền tố `async`, factory sync bọc hàm async).

**Giới hạn đã biết.** Lexer là heuristic cho code style hiện tại, không phải parser JS đầy đủ: nếu hàm thuần sau này chứa regex “lạ” (vd. `/` trong class `[...]`) hoặc `}` trong comment không đóng đúng, trích có thể lệch — nhưng lệch là test đỏ ngay, không bao giờ âm thầm sai. Quy tắc: hàm thuần mới phải self-contained (không đọc DOM/globals ngoài `Text*`) thì loader mới nạp được.

---

## 5. Bảng Nghiệm Thu 10 Tiêu Chí UX (Từ Section 10 Của Tài Liệu 30)

| # | Tiêu chí UX chuẩn hóa | Cách kiểm chứng cụ thể trong WebUI Unified Workspace |
|---|---|---|
| **1** | Từ danh sách dự án đến lúc gửi một tài liệu không quá 3 hành động rõ ràng | Click card Dự án $\to$ Mở Workspace với file đầu tiên được chọn $\to$ Bấm [Dịch tài liệu]. (Đúng 2-3 clicks). |
| **2** | Luôn biết đang ở project và document nào | Nhãn `#wProjName` hiện tên sách, `#wDocName` hiện tên file đang mở nổi bật trên editor. |
| **3** | Không thể vô tình gửi bản nguồn cũ khi editor đang dirty | Nguồn dirty → `saveSide('sources')` atomic trước gửi. Kết quả dirty → `askDirty(Lưu/Bỏ/Hủy)`, chỉ chạy khi chọn rõ (P0-2). |
| **4** | Provider/model/prompt hiệu lực luôn nhìn thấy trước khi gửi | Thanh thông tin `#wInfoBar` trên header luôn hiển thị cấu hình hiệu lực đang chọn. |
| **5** | AI xong thì result hiện ngay và nói đúng nơi đã lưu | Chỉ báo `✅ Xong! Đã lưu vào results/<file>` sau event `done` (server đã `_persist_output` xong — P0-6). Hủy thì báo “Đã hủy”, không báo thất bại. |
| **6** | Sửa result không tạo nguy cơ ghi đè source | `saveRes()` chỉ ghi vào `side=results`; xóa/đổi tên theo tab đang đứng, cùng tên thì hỏi cả cặp. |
| **7** | Diff mở trên chính cặp tài liệu đang làm | `diffOpen()` đọc trực tiếp cặp tài liệu đang mở, không cần chọn lại file. |
| **8** | Thao tác một tài liệu không cần dialog trung gian | Tab Nguồn: tick 1 file → bấm Gửi là chạy ngay, không dialog. |
| **9** | Đổi tab/mở file không mất selection | Selection giữ theo project; mở tài liệu không xóa tick đã chọn. |
| **10** | Không có hai pipeline gửi AI | Một file-list (`_wsList`), một project context cha, một SSE engine; 2 tab chỉ là 2 mặt hiển thị của cùng store. |

---

## 6. Kết Luận & Điều Kiện Thi Công

Kế hoạch v3.2 giữ nguyên hướng UX đã chốt (Workspace là không gian làm việc trong dự án, result là vùng chính, batch là luồng phụ) và bảo toàn triết lý **00_PROJECT_MANIFESTO**. Tám điểm P0 đã được chuyển thành yêu cầu triển khai và test cụ thể; chỉ duyệt thi công Bước 1 sau khi các test gate mới pass, đặc biệt là `test_translate_guard.mjs`, test migration textarea và test SSE UTF-8/EOF.

---

## 7. Sổ Quyết Định (Decision Log — cập nhật 30/09, mới nhất ở trên)

| Ngày | Quyết định | Lý do / bằng chứng |
|---|---|---|
| 02/10 | **Đối chiếu đĩa khi mất sự kiện terminal** (`reconcileAfterRun` + `finishRunError`, không thêm API/endpoint/schema). | Bug báo 01/10: phiên tưởng lỗi nhưng đĩa đã lưu — server persist TRƯỚC emit `done`, client lỡ terminal là kết luận sai. Đối chiếu 1 GET file có sẵn + so buffer: khớp → confirm, khác → nút Nạp lại, 404/lỗi → giữ nguyên báo lỗi. Áp dụng luồng đơn + bulk; merge bỏ qua (cần tách file, phức tạp). |
| 02/10 | **Gỡ nút sidebar Biên dịch + trang `#v-tools`/`tools.js`** (mở khóa 2 mục hoãn Bước 4). | Người dùng duyệt sau khi giữ tabs; vào workspace từ card Dự án (`goWS` → `showView`), công cụ file ở cột Tập tin. `test_boot`/`test_tool_logic`/hygiene viết lại theo. |
| 02/10 | **Panel tìm kiếm fullwidth + highlight backdrop** (thay modal `findDlg`). | Modal che màn hình, không tương tác được nội dung; panel nằm trên nhật ký, toggle từ nút/Ctrl+F/Esc, hàng action 1 dòng wrap được màn hẹp. Highlight: backdrop mirror + `<mark>`, chỉ khi tìm kiếm, ẩn khi gõ IME. |
| 02/10 | **Drawer mobile + icon nút mới.** | Màn `≤959px`: sidebar trượt ngoài màn hình, nút 3 gạch `#navFab` mở drawer, chọn menu/Esc đóng. Xóa ~250 dòng CSS chết của `#v-tools`. Icon EPUB xanh + chữ trắng, merge 4 góc + 2 chiều, wrap vòng, preview mắt theo ảnh người dùng. |
| 02/10 | **Nút icon borderless.** | Bỏ border/hộp trắng (thừa trong toolbar dày, icon 16px khó nhận biết) → icon 20px + hover báo clickable; EPUB 28px không viền/background, hover mờ nhẹ. |
| 30/09 | **Giữ tabs Nguồn/Kết quả, hủy unified list.** Khôi phục nguyên văn khối tập tin `main`; logic thuần giữ trong `batch.js` + test, chưa đấu vào UI. | Phản hồi người dùng: nguồn/kết quả (kể cả draft/backup) đều quan trọng và khác nhau; gộp gây rối + nguy cơ thao tác nhầm. File block cũ đã tốt. |
| 30/09 | **Single-source = classic, xóa `pure/`.** Test nạp hàm gốc qua `tests/classic_loader.mjs` (§4.7). | Tránh duplicate âm thầm mà không trả giá full-ESM (trắng trang, viết lại boot test). |
| 30/09 | **Paste giữ undo** bằng `setRangeText` (`execCommand` fallback). | Gán `value` trực tiếp phá lịch sử undo — regression có bằng chứng suy luận từ spec, sửa trước khi ai đó mất bài. |
| 30/09 | **Backend đóng băng** (chỉ sửa 1 docstring `execute_single`). | Mọi ứng viên (cancel trong `api_delay` sleep, `chunk_count=0` của merge, upsert `/api/save`) đều thua litmus test hoặc cosmetic — xem báo cáo 30/09. |
| 29/09 | **Hoãn 2 mục xóa**: nút sidebar “Biên dịch”, trang `#v-tools` + `tools.js`. | Xóa tính năng đang có người dùng = đúng kiểu sự cố Bước 3. Chờ duyệt rõ. |
| 29/09 | Bố cục editor 50/50 + nút full-view `#btnFullRes`, bỏ tỉ lệ 38/62 và nút thu gọn nguồn. | 38/62 làm wrap lệch dòng → sync-scroll trôi; nút thu gọn để lại header/nút đè nhau. |
| 29/09 | Sửa refresh mất project (`persistProj` chỉ khi `_curProj` khác rỗng) + `test_boot_restore.mjs`. | Bug thật: `listProjects()` ghi đè `ct_proj` thành rỗng trước khi boot đọc. |

**Việc còn mở (chưa duyệt/khó):**
1. Highlight toàn văn tìm kiếm (§Bước 2 mục 5) — cần lớp overlay đồng bộ scroll, việc riêng.
2. Checklist browser thủ công (§Bước 8 mục 1–9) — cần người chạy tay, chưa ai chạy.
3. Full-ESM (§4.7 phương án B) — khi nào chịu được rủi ro trắng trang + viết lại boot test.
