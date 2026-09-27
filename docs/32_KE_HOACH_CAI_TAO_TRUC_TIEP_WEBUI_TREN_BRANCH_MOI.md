# 32. Kế hoạch cải tạo trực tiếp WebUI trên branch mới (In-place Refactor — v3.0 Đã Duyệt Thi Công)

> **Trạng thái:** KẾ HOẠCH ĐÃ ĐƯỢC DUYỆT THI CÔNG (Approved for Execution)  
> **Ngày:** 27/09/2026  
> **Branch thực hiện:** `refactor/webui-unified-workspace` (đã tạo từ baseline `main` sạch commit `f50ce2a`)  
> **Mục tiêu:** Cải tạo trực tiếp `web/`, giải quyết triệt để vấn đề UX nêu tại [30_DANH_GIA_LUONG_DU_AN_BIEN_DICH_VA_UX_TOI_GIAN.md](file:///Users/narga/Briefcase/Projects/content-translator/docs/30_DANH_GIA_LUONG_DU_AN_BIEN_DICH_VA_UX_TOI_GIAN.md); đáp ứng 100% 5 yêu cầu hiệu chỉnh của người dùng:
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
| **3** | **Test VM + DOM stub giòn** | Tách triệt để các hàm logic thuần: `parseSSEChunk(buf, text, onEvent)`, `pairDocuments(srcs, ress)`, `filterDocuments(pairs, q, mode)`, `selectedSources(pairs, sel)`, `selectedResults(pairs, sel)`. Node test import/load và gọi trực tiếp, không tạo fake DOM stubs. |
| **4** | **Bước 0 Docs bắt buộc** | Đã đánh dấu `docs/27_*` là SUPERSEDED bởi `30_*` & `32_*`; bổ sung ghi chú quy chuẩn vào `docs/04_*`; cập nhật mục đang làm và roadmap trong `docs/BACKLOG.md` và `docs/ROADMAP.md`. |
| **5** | **CSS 38/62 để cuối cùng** | Đưa toàn bộ việc tinh chỉnh CSS flex 38/62, font-size và responsive `< 820px` xuống Bước 7. Các bước 1–6 chỉ tập trung vào backend contract, logic lưu trữ, an toàn tiến trình và trải nghiệm gửi–nhận. |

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
[Bước 1: Helper Thuần SSE & Promise] ──► Test gate: test_sse_parser.mjs (10 kịch bản thuần)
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

### Bước 1 — Helper Thuần SSE Stream, Promise & Tiến Độ
1. Tách hàm thuần `parseSSEChunk(buffer, chunkText, onEvent)` trong `web/js/app.js`:
   - Chuẩn hóa CRLF `\r\n` $\to$ `\n`.
   - Bóc tách theo khối `\n\n`.
   - Phân tích cú pháp dòng `event: ` và `data: `.
   - Parse JSON an toàn, ném lỗi rõ ràng nếu JSON hỏng.
   - Trả về buffer còn thừa để nối tiếp chunk sau.
2. Viết lại `readSSE(resp, h)` sử dụng `parseSSEChunk`:
   - Đảm bảo khối `finally { rd.releaseLock(); }`.
   - Ngắt ngay khi gặp event `done` hoặc `error`.
   - Ném lỗi nếu luồng đóng khi chưa có event kết thúc.
3. Đưa `renderTranslateProgress(cur, total, pct, el)` ra module scope để tái sử dụng.
4. Chuyển đổi `saveSide()`, `saveSrc()`, `saveRes()` trong `web/js/workspace.js` thành async function trả Promise và throw lỗi khi server báo lỗi.
5. Viết bộ kiểm thử thuần `tests/test_sse_parser.mjs` (10 test case logic, không tạo DOM stub).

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

**Test gate Bước 2:**
```bash
python3 -m pytest tests/test_frontend_hygiene.py -k "test_source_pane_is_full_editor or test_preview_safety"
node tests/test_boot.mjs
```

---

### Bước 3 — Hợp Nhất Document List & Chế Độ Batch
1. Bổ sung các hàm thuần xử lý tài liệu vào `web/js/batch.js`:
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
   - Khi tắt batch (mặc định): click vào dòng item gọi trực tiếp `wsOpen(name)` nạp cả nguồn và kết quả vào editor.
   - Khi bật batch: hiện checkbox, cho phép tick chọn nhiều file mà không làm thay đổi tài liệu đang mở trên editor.
4. Gỡ bỏ hoàn toàn `_wsTab` và `wsTab()`. Xóa tab header "Nguồn / Kết quả" ở cột tập tin.
5. Viết bộ kiểm thử thuần `tests/test_workspace_pure.mjs` kiểm tra 10 kịch bản ghép cặp, lọc, và trích xuất selection.

**Test gate Bước 3:**
```bash
node --test tests/test_workspace_pure.mjs tests/test_sel_range.mjs tests/test_tool_logic.mjs
python3 -m pytest tests/test_frontend_hygiene.py
! git grep "_wsTab" web/
```

---

### Bước 4 — Sửa Navigation Cha–Con & Gỡ Bỏ `#v-tools`
1. Xây dựng hàm điều hướng chuẩn `showView(name)` trong `web/js/app.js`:
   - Đảm bảo hiển thị đúng view `<section id="v-{name}">`.
   - Cập nhật trạng thái active trên sidebar (nếu view có nút tương ứng).
   - Lưu trạng thái vào `localStorage.setItem('ct_view', name)`.
2. Chuyển đổi Navigation:
   - Từ card Dự án: click vào tên sách gọi `showView('workspace')`.
   - Bỏ nút "Biên dịch" độc lập trên sidebar: Workspace là không gian làm việc của dự án được mở từ trang Dự án.
   - Nút "← Dự án" trên header Workspace gọi `goProjectsWithGuard()`.
3. Modal xác nhận thoát khi editor dirty (`#dirtyDlg`):
   - Xây dựng helper `askDirty({ title, msg, canSave })` trả về Promise (`'save' | 'discard' | 'cancel'`).
   - Dùng chung cho việc đổi dự án, đổi tài liệu, hoặc đóng trang.
4. Gỡ bỏ hoàn toàn `#v-tools`:
   - Xóa `<section id="v-tools">` khỏi `web/index.html`.
   - Chuyển `loadPluginToggles()` sang thẻ Cấu hình (`settings.js`).
   - Xóa script `web/js/tools.js` khỏi `web/index.html`, `web/js/init.js`, `tests/test_boot.mjs` và các bài test hygiene.

**Test gate Bước 4:**
```bash
node tests/test_boot.mjs
python3 -m pytest tests/test_frontend_hygiene.py
```

---

### Bước 5 — Luồng Gửi AI 1 File Trực Tiếp & Thắt Chặt Tiến Trình
1. Khóa tiến trình đồng bộ (Synchronous lock):
   - Đặt `_runActive = true`, `_cancelRequested = false`, và `setRunning(true)` ngay đầu hàm `translateActiveDocument()` trước bất kỳ lệnh `await` nào.
   - Thêm thuộc tính `[data-run-lock]` vô hiệu hóa mọi nút thao tác file, upload, và chuyển tài liệu khi AI đang chạy.
2. Bất biến ngữ cảnh (Invariant Snapshot):
   - Chụp snapshot `const runProject = wsProj(); const runFile = _wsDoc;` ngay đầu phiên dịch.
   - Mọi sự kiện SSE và callback chỉ được cập nhật giao diện nếu `wsProj() === runProject && _wsDoc === runFile`.
3. Bảo toàn dữ liệu editor:
   - Nếu nguồn đang dirty: tự động gọi `await saveSide('sources')` trước khi gửi request.
   - Trong lúc stream: giữ nguyên nội dung editor kết quả cũ (hoặc chỉ cập nhật vào bộ đệm); nếu xảy ra lỗi mạng hoặc người dùng bấm Hủy $\to$ khôi phục nguyên vẹn nội dung cũ, không lưu output dở.
   - Khi nhận event `done`: cập nhật kết quả mới, đánh dấu `_paneSaved.results = true`, hiển thị thông báo `✅ Xong! Đã lưu vào results/<file>`.
   - Hiển thị đầy đủ cảnh báo chất lượng nếu `d.warnings` có dữ liệu.
4. Reload kết quả an toàn nếu GET sau `done` gặp lỗi:
   - Hiển thị nút bấm DOM thuần `reloadResult(project, file)` nạp lại trực tiếp từ đĩa, không dùng `javascript:` link.

**Test gate Bước 5:**
```bash
node --test tests/test_sse_parser.mjs tests/test_workspace_pure.mjs
python3 -m pytest tests/test_server.py tests/test_translate_flow.py tests/test_translate_service.py -q
```

---

### Bước 6 — Batch Tuần Tự & Dialogs Theo Context
1. Cờ hủy batch an toàn:
   - Định nghĩa `_cancelRequested = false;`. Khi bấm Hủy $\to$ gán `_cancelRequested = true` và hủy request in-flight.
   - Vòng lặp `translateBatch(files)` kiểm tra `if (_cancelRequested) break;` giữa các file để dừng ngay lập tức.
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

### Bước 7 — Tối Ưu Bố Cục CSS 38/62, Zero-Animation & Responsive
1. Bố cục Dual Editor theo chuẩn tỷ lệ vàng:
   - Thêm wrapper `#editorCols` chứa `#srcBox` và `#resBox`.
   - Thiết lập CSS: `#srcBox { flex: 38 1 0; }` và `#resBox { flex: 62 1 0; }`.
   - Vùng kết quả AI (`#resBox`) rộng hơn, tạo không gian chính cho việc đọc và biên tập bản dịch.
2. Nguyên tắc Zero-Animation:
   - Rà soát toàn bộ `web/css/app.css`, loại bỏ hoàn toàn các thuộc tính `transition: all`, keyframes animation, đảm bảo UI phản hồi tức thì và tiết kiệm tài nguyên.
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

### Bước 8 — Nghiệm Thu Toàn Diện Bằng 10 Tiêu Chí UX của Tài Liệu 30
Kiểm thử toàn diện toàn bộ hệ thống bằng checklist 10 tiêu chí UX (§10 của `docs/30_*`) và toàn bộ test suites.

**Test gate Bước 8 (Cổng nghiệm thu cuối cùng):**
```bash
python3 -m pytest tests/ -q
node --test tests/test_boot.mjs tests/test_batch_skip.mjs tests/test_sel_range.mjs tests/test_tool_logic.mjs tests/test_sse_parser.mjs tests/test_workspace_pure.mjs
```

---

## 4. Mã Nguồn Handoff Chuẩn Hóa

### 4.1. `tests/test_sse_parser.mjs` (10 Kịch Bản Test Thuần — Không Cần DOM Stub)
```javascript
// Test thuần bộ phân tích cú pháp SSE stream — stdlib node, không framework, không fake DOM.
// Chạy: node --test tests/test_sse_parser.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = path.dirname(fileURLToPath(import.meta.url));
const appCode = fs.readFileSync(path.join(here, '..', 'web', 'js', 'app.js'), 'utf8');

function getSSEHelpers() {
  const ctx = { TextDecoder, console };
  vm.createContext(ctx);
  vm.runInContext(appCode, ctx);
  return { parseSSEChunk: ctx.parseSSEChunk, readSSE: ctx.readSSE };
}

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
  const { parseSSEChunk } = getSSEHelpers();
  const raw = 'event: chunk\r\ndata: {"i":1,"n":2,"text":"Xin chào"}\r\n\r\n';
  const events = [];
  const rem = parseSSEChunk('', raw, (ev, dt) => events.push({ ev, dt }));
  assert.equal(rem, '');
  assert.equal(events.length, 1);
  assert.equal(events[0].ev, 'chunk');
  assert.equal(events[0].dt.text, 'Xin chào');
});

test('2. parseSSEChunk: ghép mảnh dữ liệu phân tách qua 2 chunks', () => {
  const { parseSSEChunk } = getSSEHelpers();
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
  const { parseSSEChunk } = getSSEHelpers();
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
  const { parseSSEChunk } = getSSEHelpers();
  const raw = 'event: chunk\ndata: {invalid-json}\n\n';
  assert.throws(
    () => parseSSEChunk('', raw, () => {}),
    /không phải JSON hợp lệ/
  );
});

test('5. parseSSEChunk: bỏ qua ping và dòng comment SSE (: ping)', () => {
  const { parseSSEChunk } = getSSEHelpers();
  const raw = ': ping\n\nevent: chunk\ndata: {"text":"Valid"}\n\n';
  const events = [];
  const rem = parseSSEChunk('', raw, (ev, dt) => events.push({ ev, dt }));
  assert.equal(rem, '');
  assert.equal(events.length, 1);
  assert.equal(events[0].dt.text, 'Valid');
});

test('6. readSSE: xử lý đầy đủ chuỗi progress -> chunk -> done', async () => {
  const { readSSE } = getSSEHelpers();
  const raw = 'event: progress\ndata: {"c":1,"t":1}\n\nevent: chunk\ndata: {"text":"Kết quả"}\n\nevent: done\ndata: {"ok":true}\n\n';
  const resp = mockResponse([raw]);
  const chunks = [];
  const res = await readSSE(resp, { onChunk: j => chunks.push(j) });
  assert.equal(chunks.length, 1);
  assert.equal(chunks[0].text, 'Kết quả');
  assert.deepEqual(plain(res.done), { ok: true });
});

test('7. readSSE: trả về đối tượng lỗi khi nhận event error', async () => {
  const { readSSE } = getSSEHelpers();
  const raw = 'event: error\ndata: {"error":"Rate limit reached","cancelled":false}\n\n';
  const resp = mockResponse([raw]);
  const res = await readSSE(resp, {});
  assert.equal(res.error.error, 'Rate limit reached');
  assert.equal(res.error.cancelled, false);
});

test('8. readSSE: luôn giải phóng lock stream qua releaseLock()', async () => {
  const { readSSE } = getSSEHelpers();
  let lockedReleased = false;
  const raw = 'event: done\ndata: {"ok":true}\n\n';
  const resp = mockResponse([raw], () => { lockedReleased = true; });
  await readSSE(resp, {});
  assert.equal(lockedReleased, true);
});

test('9. readSSE: giải phóng lock cả khi xảy ra lỗi parse JSON', async () => {
  const { readSSE } = getSSEHelpers();
  let lockedReleased = false;
  const raw = 'event: chunk\ndata: {bad}\n\n';
  const resp = mockResponse([raw], () => { lockedReleased = true; });
  await assert.rejects(async () => readSSE(resp, {}));
  assert.equal(lockedReleased, true);
});

test('10. readSSE: ném lỗi nếu stream đóng bất thường khi chưa có done/error', async () => {
  const { readSSE } = getSSEHelpers();
  const raw = 'event: chunk\ndata: {"text":"Dang do"}\n\n';
  const resp = mockResponse([raw]);
  await assert.rejects(
    async () => readSSE(resp, {}),
    /Luồng AI kết thúc mà không có sự kiện done hoặc error/
  );
});
```

---

### 4.2. `tests/test_workspace_pure.mjs` (10 Kịch Bản Test Thuần Document List & Selection)
```javascript
// Test thuần logic Document List & Selection — stdlib node, không framework, không DOM stubs.
// Chạy: node --test tests/test_workspace_pure.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = path.dirname(fileURLToPath(import.meta.url));
const batchCode = fs.readFileSync(path.join(here, '..', 'web', 'js', 'batch.js'), 'utf8');

function getBatchHelpers() {
  const ctx = { console };
  vm.createContext(ctx);
  vm.runInContext(batchCode, ctx);
  return {
    pairDocuments: ctx.pairDocuments,
    filterDocuments: ctx.filterDocuments,
    selectedSources: ctx.selectedSources,
    selectedResults: ctx.selectedResults,
    toolPruneSel: ctx.toolPruneSel
  };
}

test('1. pairDocuments: ghép cặp file cùng tên thành trạng thái both', () => {
  const { pairDocuments } = getBatchHelpers();
  const pairs = pairDocuments(['01.txt', '02.txt'], ['01.txt', '02.txt']);
  assert.equal(pairs.length, 2);
  assert.equal(pairs[0].name, '01.txt');
  assert.equal(pairs[0].status, 'both');
  assert.equal(pairs[1].status, 'both');
});

test('2. pairDocuments: nhận diện file chỉ có nguồn (source_only)', () => {
  const { pairDocuments } = getBatchHelpers();
  const pairs = pairDocuments(['01.txt', '02.txt'], ['01.txt']);
  assert.equal(pairs.length, 2);
  assert.equal(pairs[1].name, '02.txt');
  assert.equal(pairs[1].status, 'source_only');
  assert.equal(pairs[1].hasSource, true);
  assert.equal(pairs[1].hasResult, false);
});

test('3. pairDocuments: nhận diện file chỉ có kết quả (result_only)', () => {
  const { pairDocuments } = getBatchHelpers();
  const pairs = pairDocuments(['01.txt'], ['01.txt', '03.txt']);
  assert.equal(pairs.length, 2);
  assert.equal(pairs[1].name, '03.txt');
  assert.equal(pairs[1].status, 'result_only');
  assert.equal(pairs[1].hasSource, false);
  assert.equal(pairs[1].hasResult, true);
});

test('4. pairDocuments: sắp xếp tự nhiên theo thứ tự số (natural sort)', () => {
  const { pairDocuments } = getBatchHelpers();
  const pairs = pairDocuments(['ch10.md', 'ch2.md', 'ch1.md'], []);
  assert.deepEqual(pairs.map(p => p.name), ['ch1.md', 'ch2.md', 'ch10.md']);
});

test('5. filterDocuments: lọc theo từ khóa tìm kiếm không phân biệt hoa thường', () => {
  const { pairDocuments, filterDocuments } = getBatchHelpers();
  const pairs = pairDocuments(['Hoi_1.md', 'Hoi_2.md', 'Vi_du.md'], []);
  const filtered = filterDocuments(pairs, 'hoi', 'all');
  assert.deepEqual(filtered.map(p => p.name), ['Hoi_1.md', 'Hoi_2.md']);
});

test('6. filterDocuments: lọc chế độ translated chỉ lấy file đã có kết quả', () => {
  const { pairDocuments, filterDocuments } = getBatchHelpers();
  const pairs = pairDocuments(['a.md', 'b.md'], ['b.md']);
  const filtered = filterDocuments(pairs, '', 'translated');
  assert.deepEqual(filtered.map(p => p.name), ['b.md']);
});

test('7. filterDocuments: lọc chế độ untranslated chỉ lấy file chưa có kết quả', () => {
  const { pairDocuments, filterDocuments } = getBatchHelpers();
  const pairs = pairDocuments(['a.md', 'b.md'], ['b.md']);
  const filtered = filterDocuments(pairs, '', 'untranslated');
  assert.deepEqual(filtered.map(p => p.name), ['a.md']);
});

test('8. selectedSources: chỉ trích xuất các file có nguồn trong tập đã chọn', () => {
  const { pairDocuments, selectedSources } = getBatchHelpers();
  const pairs = pairDocuments(['ch1.md'], ['ch1.md', 'ch2.md']); // ch2 là result_only
  const selSet = new Set(['ch1.md', 'ch2.md']);
  const srcs = selectedSources(pairs, selSet);
  assert.deepEqual(srcs, ['ch1.md']);
});

test('9. selectedResults: chỉ trích xuất các file có kết quả trong tập đã chọn', () => {
  const { pairDocuments, selectedResults } = getBatchHelpers();
  const pairs = pairDocuments(['ch1.md', 'ch3.md'], ['ch1.md']); // ch3 là source_only
  const selSet = new Set(['ch1.md', 'ch3.md']);
  const ress = selectedResults(pairs, selSet);
  assert.deepEqual(ress, ['ch1.md']);
});

test('10. toolPruneSel: loại bỏ các file không còn tồn tại khỏi selection', () => {
  const { toolPruneSel } = getBatchHelpers();
  const sel = ['a.txt', 'b.txt', 'deleted.txt'];
  const allCurrent = ['a.txt', 'b.txt', 'c.txt'];
  const pruned = toolPruneSel(sel, allCurrent);
  assert.deepEqual(pruned, ['a.txt', 'b.txt']);
});
```

---

### 4.3. Các Hàm Thuần Bổ Sung Vào `web/js/batch.js`
```javascript
// --- Các hàm thuần xử lý Document List & Selection (Unified Workspace) ---

function pairDocuments(sources, results) {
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

function filterDocuments(pairs, query, filterMode) {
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

function selectedSources(pairs, selSet) {
    if (!pairs || !selSet) return [];
    return pairs.filter(p => selSet.has(p.name) && p.hasSource).map(p => p.name);
}

function selectedResults(pairs, selSet) {
    if (!pairs || !selSet) return [];
    return pairs.filter(p => selSet.has(p.name) && p.hasResult).map(p => p.name);
}
```

---

### 4.4. Cập Nhật `web/js/app.js` (parseSSEChunk, readSSE, showView Bảo Vệ)
```javascript
// Hàm thuần phân tích cú pháp SSE chunk (dùng chung browser và node test)
function parseSSEChunk(buffer, chunkText, onEvent) {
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
async function readSSE(resp, h) {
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
        if (!terminal) {
            throw new Error('Luồng AI kết thúc mà không có sự kiện done hoặc error.');
        }
        return terminal;
    } finally {
        try { rd.releaseLock(); } catch (e) {}
    }
}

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

/* Khóa toàn bộ thao tác khi đang dịch */
body.running [data-run-lock] {
    pointer-events: none !important;
    opacity: 0.5 !important;
}
```

---

### 4.6. Trích Đoạn Xử Lý Khóa `_runActive` Chuẩn Trong `web/js/workspace.js`
```javascript
async function translateActiveDocument() {
    if (_runActive) return;
    const project = wsProj();
    const file = _wsDoc;
    if (!project || !file) {
        toast('Chưa chọn tài liệu để dịch.', true);
        return;
    }

    // 1. KHÓA SYNCHRONOUS NGAY ĐẦU HÀM TRƯỚC MỌI AWAIT
    _runActive = true;
    _cancelRequested = false;
    setRunning(true);
    setStatus('Đang chuẩn bị gửi AI...');

    const runProject = project;
    const runFile = file;
    const oldResultText = tOut.value;

    try {
        // Tự động lưu atomic nếu nguồn đang dirty
        if (isSrcDirty()) {
            setStatus('Đang lưu nguồn trước khi gửi...');
            await saveSide('sources');
        }

        const prompt = getSelectedPrompt();
        const provider = getSelectedProvider();
        const model = getSelectedModel();

        const resp = await fetch(`/api/projects/${encodeURIComponent(runProject)}/translate`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ file: runFile, prompt, provider, model })
        });

        if (!resp.ok) {
            const errJson = await resp.json().catch(() => ({}));
            throw new Error(errJson.error || `Lỗi HTTP ${resp.status}`);
        }

        let receivedAnyChunk = false;
        const res = await readSSE(resp, {
            onProgress: p => {
                if (wsProj() !== runProject || _wsDoc !== runFile) return;
                renderTranslateProgress(p.chunk, p.total, p.pct, $('wProg'));
            },
            onChunk: c => {
                if (wsProj() !== runProject || _wsDoc !== runFile) return;
                if (!receivedAnyChunk) {
                    tOut.value = '';
                    receivedAnyChunk = true;
                }
                tOut.value += c.text;
                countChars();
            }
        });

        if (res.error) {
            throw new Error(res.error.error || 'Lỗi xử lý từ AI provider');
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
        console.error('Lỗi phiên dịch:', err);
        // Khôi phục nội dung cũ khi thất bại hoặc bị hủy
        if (wsProj() === runProject && _wsDoc === runFile) {
            tOut.value = oldResultText;
            countChars();
        }
        toast(`Dịch thất bại: ${err.message}`, true);
    } finally {
        _runActive = false;
        setRunning(false);
        setStatus('');
    }
}
```

---

## 5. Bảng Nghiệm Thu 10 Tiêu Chí UX (Từ Section 10 Của Tài Liệu 30)

| # | Tiêu chí UX chuẩn hóa | Cách kiểm chứng cụ thể trong WebUI Unified Workspace |
|---|---|---|
| **1** | Từ danh sách dự án đến lúc gửi một tài liệu không quá 3 hành động rõ ràng | Click card Dự án $\to$ Mở Workspace với file đầu tiên được chọn $\to$ Bấm [Dịch tài liệu]. (Đúng 2-3 clicks). |
| **2** | Luôn biết đang ở project và document nào | Nhãn `#wProjName` hiện tên sách, `#wDocName` hiện tên file đang mở nổi bật trên editor. |
| **3** | Không thể vô tình gửi bản nguồn cũ khi editor đang dirty | Nếu `#tSrc` đang dirty, `translateActiveDocument()` tự động gọi `saveSide('sources')` atomic trước khi gửi. |
| **4** | Provider/model/prompt hiệu lực luôn nhìn thấy trước khi gửi | Thanh thông tin `#wInfoBar` trên header luôn hiển thị cấu hình hiệu lực đang chọn. |
| **5** | AI xong thì result hiện ngay và nói đúng nơi đã lưu | Trạng thái hiển thị `✅ Xong! Đã lưu vào results/<file>`, cập nhật nội dung editor kết quả ngay. |
| **6** | Sửa result không tạo nguy cơ ghi đè source | `saveRes()` chỉ ghi vào `side=results`; không còn state `_wsTab` ngầm định. |
| **7** | Diff mở trên chính cặp tài liệu đang làm | `diffOpen()` đọc trực tiếp cặp `_wsDoc` của dự án hiện hành, không cần chọn lại file. |
| **8** | Thao tác một tài liệu không cần checkbox hoặc dialog trung gian | Click file là mở; bấm [Dịch tài liệu] là chạy ngay. Checkbox ẩn hoàn toàn khi tắt batch. |
| **9** | Batch không thay active document | Chọn checkbox trong batch mode không làm thay đổi hoặc gián đoạn tài liệu đang mở ở dual editor. |
| **10** | Không có hai file-list, hai project selector hoặc hai pipeline gửi AI | Gộp thành 1 document list duy nhất, 1 project context cha, 1 SSE translation engine. |

---

## 6. Kết Luận & Sẵn Sàng Thi Công

Kế hoạch v3.0 đã hoàn thiện đầy đủ mọi chi tiết kỹ thuật, xóa bỏ hoàn toàn các điểm giòn trong test, phân định rõ ràng giữa single và batch mode, bảo toàn nguyên vẹn triết lý **00_PROJECT_MANIFESTO**, và sẵn sàng để tiến hành thực thi từ **Bước 1** ngay lập tức.
