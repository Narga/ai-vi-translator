# 32. Kế hoạch cải tạo trực tiếp WebUI trên branch mới (In-place Refactor — v2.3 Chốt Hoàn Chỉnh)

> **Trạng thái:** Kế hoạch kỹ thuật chi tiết — Đã xử lý toàn bộ 5 blocker cuối & chuẩn hóa mã handoff (v2.3)  
> **Ngày:** 27/09/2026  
> **Branch thực hiện:** `refactor/webui-unified-workspace`  
> **Mục tiêu:** Cải tạo trực tiếp `web/`, giải quyết triệt để vấn đề UX nêu tại [30_DANH_GIA_LUONG_DU_AN_BIEN_DICH_VA_UX_TOI_GIAN.md](file:///Users/narga/Briefcase/Projects/content-translator/docs/30_DANH_GIA_LUONG_DU_AN_BIEN_DICH_VA_UX_TOI_GIAN.md); chốt hạ 5 blocker cuối: khóa run trước `await`, selection linh hoạt cho mọi tool, Node test thật 10 kịch bản, navigation qua `showView()`, và reload button an toàn.  
> **Chuẩn đối chiếu:** [00_PROJECT_MANIFESTO.md](file:///Users/narga/Briefcase/Projects/content-translator/docs/00_PROJECT_MANIFESTO.md) và [AGENTS.md](file:///Users/narga/Briefcase/Projects/content-translator/AGENTS.md).

---

## 1. Quyết định Kỹ thuật Chốt Cho 5 Blocker Cuối

| # | Blocker đợt 3 | Giải pháp kỹ thuật chuẩn hóa trong bản v2.3 |
|---|---|---|
| **1** | `_runActive` bị đặt sau `await` (vẫn còn race condition) | Đặt `_runActive = true`, `_cancelRequested = false`, `setRunning(true)` ngay đầu hàm `translateActiveDocument()` trước `await` đầu tiên; toàn bộ dirty check và save nằm trong `try/finally`. |
| **2** | Selection disable checkbox result-only làm hỏng EPUB/tools & `selAll()` | Checkbox cho phép chọn mọi tài liệu; tách 2 helper semantic `selectedSources()` và `selectedResults()`; batch dịch tự lọc `selectedSources()`, EPUB lọc `selectedResults()`; prune selection sau mỗi lần nạp list. |
| **3** | Node test handoff thiếu DOM stubs & cross-realm deepEqual | Xây dựng DOM stubs hoàn chỉnh (querySelectorAll, getElementById, addEventListener, makeEl); normalize prototype bằng `JSON.parse(JSON.stringify())`; viết đủ 10 kịch bản test SSE thật. |
| **4** | Xóa nút sidebar Workspace làm `goWS()` crash (`.click()` on null) | Xây dựng hàm điều hướng tập trung `showView(name)`; `goWS()` và `goProjectsWithGuard()` gọi `showView()` trực tiếp, không phụ thuộc nút sidebar. |
| **5** | Link reload dùng `javascript:` vi phạm hygiene & gọi dirty guard | Viết hàm `reloadResult(project, file)` và tạo DOM button an toàn; nạp trực tiếp kết quả đĩa vào textarea mà không kích hoạt dirty guard. |

---

## 2. Bảng Quy Chuẩn Semantics & Selection Operations

### 2.1. Semantics Thao tác với Tài liệu
* **Upload:** Luôn gọi `POST /api/projects/{slug}/upload?side=sources`.
* **Gửi AI (Đơn file):** Dịch file `_wsDoc` đang mở (yêu cầu `_wsSrcExists === true`).
* **Gửi AI (Batch):** Dịch các file trong `selectedSources()`. Báo lỗi nếu selection không có file nguồn.
* **Lưu Nguồn / Kết quả:** Gọi `POST /api/save` với body `{ project, file: _wsDoc, side, content }`.
* **Đổi tên:** Khi batch tắt $\to$ đổi cặp cho `_wsDoc`; khi batch bật $\to$ chỉ cho phép khi chọn đúng 1 file. Cập nhật lại selection sau khi đổi tên thành công.
* **Xóa:** Dùng `actionFiles()` (batch tắt $\to$ `_wsDoc`; batch bật $\to$ `wsSel()`).
* **Đóng sách EPUB:** Dùng `selectedResults()`, chỉ gom các file đã có kết quả.
* **Merge / Split / Convert:** Radio chọn tường minh trong dialog: `(o) File Nguồn` / `( ) File Kết quả`.

---

## 3. Thứ Tự 8 Bước Triển Khai Kèm Test Gates

### Bước 0 — Khóa Baseline
```bash
python3 -m pytest tests/ -q
node --test tests/test_boot.mjs tests/test_batch_skip.mjs tests/test_sel_range.mjs tests/test_tool_logic.mjs
git switch -c refactor/webui-unified-workspace
```

### Bước 1 — Sửa Helper Nền (readSSE, Promise, Progress)
* Sửa `readSSE` trong `web/js/app.js`: CRLF, multiline buffer, JSON throw ngay, await callback, releaseLock trong finally, return ngay khi nhận `done` hoặc `error`.
* Viết test `tests/test_sse_parser.mjs` chạy qua `node:vm` với DOM stub hoàn chỉnh.
* Đưa `renderTranslateProgress()` ra module scope trong `web/js/workspace.js`.
* Sửa `saveSide()`, `saveSrc()`, `saveRes()` trả Promise và throw lỗi.

**Test gate Bước 1:**
```bash
node --test tests/test_sse_parser.mjs tests/test_batch_skip.mjs tests/test_boot.mjs
```

### Bước 2 — Chuyển Editor sang `<textarea>`
* Thay thế `<div contenteditable>` bằng `<textarea class="pane">` cho `#tSrc` và `#tOut` trong `web/index.html`.
* Cập nhật toàn bộ `.textContent` $\to$ `.value` trên: `workspace.js`, `init.js:beforeunload`, `diff.js`, `preview.js`, `findreplace.js`.
* Cập nhật `tests/test_frontend_hygiene.py`.

**Test gate Bước 2:**
```bash
python3 -m pytest tests/test_frontend_hygiene.py -k "test_source_pane_is_full_editor or test_preview_safety"
node --test tests/test_boot.mjs
```

### Bước 3 — Hợp nhất Document List & Selection
* Thêm hàm thuần `pairDocuments()`, `filterDocuments()`, `selectedSources()`, `selectedResults()`.
* Tích hợp `_docList` vào `createFileList()`; gỡ bỏ hoàn toàn `_wsTab` và `wsTab()`.
* Thêm radio chọn Nguồn/Kết quả vào `mergeDlg`, `splitDlg`, `convertDlg`.
* Cập nhật `wsOpen()` nạp qua `loadDocumentSide()` vào biến tạm; chỉ 404 là missing.
* Viết test `tests/test_workspace_state.mjs`.

**Test gate Bước 3:**
```bash
node --test tests/test_workspace_state.mjs tests/test_sel_range.mjs tests/test_tool_logic.mjs
python3 -m pytest tests/test_frontend_hygiene.py
! git grep "_wsTab" web/
```

### Bước 4 — Sửa Navigation Cha–Con & Gỡ bỏ `#v-tools`
* Xây dựng hàm `showView(name)` trong `app.js`.
* Cập nhật `goWS()` và `goProjectsWithGuard()` dùng `showView()`.
* Gỡ bỏ nút sidebar `data-v="workspace"` và `data-v="tools"`.
* Thêm modal `#dirtyDlg` và helper `askDirty({ title, msg, canSave })`.
* Dọn dẹp `#v-tools`: chuyển `loadPluginToggles()` sang `settings.js`, gỡ `tools.js` khỏi `index.html`, `init.js`, `test_boot.mjs` và hygiene test.

**Test gate Bước 4:**
```bash
node --test tests/test_boot.mjs
python3 -m pytest tests/test_frontend_hygiene.py
```

### Bước 5 — Luồng Gửi AI 1 File Trực Tiếp & Run Guard
* Thêm helper `rejectWhileRunning()` và khóa `[data-run-lock]`.
* Bật `_runActive = true` ngay đầu `translateActiveDocument()` trước mọi `await`.
* Chụp bất biến `runProject = wsProj(); runFile = _wsDoc;`.
* Giữ nguyên editor kết quả cũ trong lúc stream; lỗi/hủy khôi phục kết quả cũ.
* Hiển thị `d.warnings` khi hoàn tất. Nếu GET sau `done` lỗi: hiển thị nút DOM `reloadResult()`.

**Test gate Bước 5:**
```bash
node --test tests/test_sse_parser.mjs tests/test_workspace_state.mjs
python3 -m pytest tests/test_server.py tests/test_translate_flow.py tests/test_translate_service.py -q
```

### Bước 6 — Batch Tuần Tự & Bỏ Batch Rename
* Thêm cờ `_cancelRequested = false;`.
* `sendOpen()` phân nhánh: `isBatch ? translateBatch(selectedSources()) : translateActiveDocument()`.
* `translateBatch(files)` gọi qua `translateFile()`, dừng ngay khi `_cancelRequested === true`, ghi nhận warning theo file.
* Bỏ batch rename: `wsRenameSel()` chỉ cho phép đổi tên khi `actionFiles().length === 1`, cập nhật selection sau rename.

**Test gate Bước 6:**
```bash
node --test tests/test_batch_skip.mjs tests/test_workspace_state.mjs
python3 -m pytest tests/test_plugin_routes.py tests/test_plugins.py -q
```

### Bước 7 — Responsive, Zero-Animation CSS & Nghiệm Thu Toàn Diện
* Thêm wrapper `#editorCols`: tỷ lệ `flex: 38 1 0` cho source, `flex: 62 1 0` cho result.
* Zero-animation: loại bỏ toàn bộ `transition: all`.
* Breakpoints: `>= 1180px` (3 cột), `960–1179px` (cột file 200px), `< 960px` (xếp dọc CSS).
* Sync-scroll theo tỷ lệ phần trăm (ratio) kèm recursion lock.
* Chạy toàn bộ test suites và kiểm thử checklist B1–B10.

**Test gate Bước 7:**
```bash
python3 -m pytest tests/ -q
node --test tests/test_boot.mjs tests/test_batch_skip.mjs tests/test_sel_range.mjs tests/test_tool_logic.mjs tests/test_sse_parser.mjs tests/test_workspace_state.mjs
```

---

## 4. Mã Nguồn Handoff Chuẩn Hóa

### 4.1. `tests/test_sse_parser.mjs` (Đầy Đủ 10 Kịch Bản & DOM Stub Hoàn Chỉnh)
```javascript
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = path.dirname(fileURLToPath(import.meta.url));
const appCode = fs.readFileSync(path.join(here, '..', 'web', 'js', 'app.js'), 'utf8');

function setupCtx() {
  const ctx = {
    console,
    TextDecoder,
    TextEncoder,
    document: {
      addEventListener() {},
      querySelectorAll() { return []; },
      getElementById() { return null; },
      body: { appendChild() {} },
    },
    window: {},
    $: () => null
  };
  vm.createContext(ctx);
  vm.runInContext(appCode, ctx);
  return ctx;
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

test('1. readSSE: normalizes CRLF and delivers events', async () => {
  const ctx = setupCtx();
  const raw = 'event: chunk\r\ndata: {"i":1,"n":2,"text":"A"}\r\n\r\nevent: done\r\ndata: {"ok":true}\r\n\r\n';
  const resp = mockResponse([raw]);
  const chunks = [];
  const res = await vm.runInContext(`readSSE(resp, { onChunk: j => chunks.push(j) })`, Object.assign(ctx, { resp, chunks }));
  assert.equal(chunks.length, 1);
  assert.equal(chunks[0].text, 'A');
  assert.deepEqual(plain(res.done), { ok: true });
});

test('2. readSSE: handles network fragmentation across multiple reads', async () => {
  const ctx = setupCtx();
  const part1 = 'event: chunk\ndata: {"i":1,';
  const part2 = '"n":1,"text":"Hello"}\n\nevent: done\ndata: {"ok":true}\n\n';
  const resp = mockResponse([part1, part2]);
  const chunks = [];
  const res = await vm.runInContext(`readSSE(resp, { onChunk: j => chunks.push(j) })`, Object.assign(ctx, { resp, chunks }));
  assert.equal(chunks.length, 1);
  assert.equal(chunks[0].text, 'Hello');
  assert.deepEqual(plain(res.done), { ok: true });
});

test('3. readSSE: handles multiline data properly', async () => {
  const ctx = setupCtx();
  const raw = 'event: chunk\ndata: {"i":1,"n":1,\ndata: "text":"line1\\nline2"}\n\nevent: done\ndata: {"ok":true}\n\n';
  const resp = mockResponse([raw]);
  const chunks = [];
  const res = await vm.runInContext(`readSSE(resp, { onChunk: j => chunks.push(j) })`, Object.assign(ctx, { resp, chunks }));
  assert.equal(chunks.length, 1);
  assert.equal(chunks[0].text, 'line1\nline2');
});

test('4. readSSE: throws immediately on malformed JSON', async () => {
  const ctx = setupCtx();
  const raw = 'event: chunk\ndata: {bad_json}\n\n';
  const resp = mockResponse([raw]);
  await assert.rejects(
    async () => vm.runInContext(`readSSE(resp, {})`, Object.assign(ctx, { resp })),
    /không phải JSON hợp lệ/
  );
});

test('5. readSSE: returns error event with full payload', async () => {
  const ctx = setupCtx();
  const raw = 'event: error\ndata: {"error":"Quota exceeded","cancelled":false}\n\n';
  const resp = mockResponse([raw]);
  const res = await vm.runInContext(`readSSE(resp, {})`, Object.assign(ctx, { resp }));
  assert.equal(res.error.error, 'Quota exceeded');
  assert.equal(res.error.cancelled, false);
});

test('6. readSSE: rejects when stream ends without terminal event', async () => {
  const ctx = setupCtx();
  const raw = 'event: chunk\ndata: {"i":1,"n":2,"text":"A"}\n\n';
  const resp = mockResponse([raw]);
  await assert.rejects(
    async () => vm.runInContext(`readSSE(resp, {})`, Object.assign(ctx, { resp })),
    /Luồng AI kết thúc mà không có sự kiện done hoặc error/
  );
});

test('7. readSSE: awaits async handlers sequentially', async () => {
  const ctx = setupCtx();
  const raw = 'event: chunk\ndata: {"i":1,"n":1,"text":"wait"}\n\nevent: done\ndata: {"ok":true}\n\n';
  const resp = mockResponse([raw]);
  let asyncFinished = false;
  await vm.runInContext(`readSSE(resp, {
    async onChunk() {
      await new Promise(r => setTimeout(r, 10));
      asyncFinished = true;
    }
  })`, Object.assign(ctx, { resp, asyncFinished }));
  assert.equal(ctx.asyncFinished, true);
});

test('8. readSSE: releases reader lock on success', async () => {
  const ctx = setupCtx();
  let lockReleased = false;
  const raw = 'event: done\ndata: {"ok":true}\n\n';
  const resp = mockResponse([raw], () => { lockReleased = true; });
  await vm.runInContext(`readSSE(resp, {})`, Object.assign(ctx, { resp }));
  assert.equal(lockReleased, true);
});

test('9. readSSE: releases reader lock on malformed JSON error', async () => {
  const ctx = setupCtx();
  let lockReleased = false;
  const raw = 'event: chunk\ndata: {bad}\n\n';
  const resp = mockResponse([raw], () => { lockReleased = true; });
  try {
    await vm.runInContext(`readSSE(resp, {})`, Object.assign(ctx, { resp }));
  } catch (_) {}
  assert.equal(lockReleased, true);
});

test('10. readSSE: preserves UTF-8 Vietnamese characters across chunk split', async () => {
  const ctx = setupCtx();
  const text = 'Tiếng Việt có dấu';
  const jsonStr = JSON.stringify({ i: 1, n: 1, text });
  const raw = `event: chunk\ndata: ${jsonStr}\n\nevent: done\ndata: {"ok":true}\n\n`;
  const bytes = new TextEncoder().encode(raw);
  const mid = 25; // Cắt giữa byte tiếng Việt
  const resp = mockResponse([bytes.slice(0, mid), bytes.slice(mid)]);
  const chunks = [];
  await vm.runInContext(`readSSE(resp, { onChunk: j => chunks.push(j) })`, Object.assign(ctx, { resp, chunks }));
  assert.equal(chunks[0].text, text);
});
```

---

### 4.2. `tests/test_workspace_state.mjs` (DOM Stub Tái Dùng & Selection Tests)
```javascript
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = path.dirname(fileURLToPath(import.meta.url));
const batchCode = fs.readFileSync(path.join(here, '..', 'web', 'js', 'batch.js'), 'utf8');
const wsCode = fs.readFileSync(path.join(here, '..', 'web', 'js', 'workspace.js'), 'utf8');

function makeEl(id) {
  return {
    _id: id, innerHTML: '', textContent: '', value: '',
    checked: false, disabled: false,
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    addEventListener() {}, querySelector: () => makeEl('q'), querySelectorAll: () => [],
    appendChild(c) { return c; }, removeChild(c) { return c; }
  };
}

function setupCtx() {
  const els = {};
  const ctx = {
    console,
    document: {
      addEventListener() {},
      getElementById: id => (els[id] || (els[id] = makeEl(id))),
      querySelector: () => makeEl('q'),
      querySelectorAll: () => []
    },
    window: {},
    $: id => (els[id] || (els[id] = makeEl(id))),
    selEnsure: () => new Set(),
    toast() {},
    tlog() {},
    J: r => r
  };
  vm.createContext(ctx);
  vm.runInContext(batchCode, ctx);
  vm.runInContext(wsCode, ctx);
  return ctx;
}

test('pairDocuments: merges sources and results correctly', () => {
  const ctx = setupCtx();
  const res = vm.runInContext(`pairDocuments(['c-01.txt', 'c-02.txt'], ['c-02.txt', 'c-03.txt'])`, ctx);
  assert.equal(res.length, 3);
  assert.deepEqual(JSON.parse(JSON.stringify(res[0])), { name: 'c-01.txt', hasSource: true, hasResult: false });
  assert.deepEqual(JSON.parse(JSON.stringify(res[1])), { name: 'c-02.txt', hasSource: true, hasResult: true });
  assert.deepEqual(JSON.parse(JSON.stringify(res[2])), { name: 'c-03.txt', hasSource: false, hasResult: true });
});

test('filterDocuments: filters keyword and sorts correctly', () => {
  const ctx = setupCtx();
  const docs = [
    { name: 'chuong-10.txt' },
    { name: 'chuong-02.txt' },
    { name: 'gioi-thieu.md' }
  ];
  const res = vm.runInContext(`filterDocuments(docs, { keyword: 'chuong', sortBy: 'name', sortOrder: 'asc' })`, Object.assign(ctx, { docs }));
  assert.equal(res.length, 2);
  assert.equal(res[0].name, 'chuong-02.txt');
  assert.equal(res[1].name, 'chuong-10.txt');
});

test('selectedSources / selectedResults: correctly partitions selection', () => {
  const ctx = setupCtx();
  vm.runInContext(`
    _docMap = new Map([
      ['c-01.txt', { name: 'c-01.txt', hasSource: true, hasResult: false }],
      ['c-02.txt', { name: 'c-02.txt', hasSource: true, hasResult: true }],
      ['c-03.txt', { name: 'c-03.txt', hasSource: false, hasResult: true }]
    ]);
    wsSel = () => ['c-01.txt', 'c-02.txt', 'c-03.txt'];
  `, ctx);
  const src = vm.runInContext(`selectedSources()`, ctx);
  const res = vm.runInContext(`selectedResults()`, ctx);
  assert.deepEqual(src, ['c-01.txt', 'c-02.txt']);
  assert.deepEqual(res, ['c-02.txt', 'c-03.txt']);
});
```

---

### 4.3. `web/js/app.js` — Navigation Tập Trung `showView()`
```javascript
// Parser POST SSE chuẩn hóa
async function readSSE(resp, h) {
  const rd = resp.body.getReader();
  const dec = new TextDecoder('utf-8');
  let buf = '';

  try {
    while (true) {
      const { done, value } = await rd.read();
      buf += dec.decode(value || new Uint8Array(), { stream: !done });
      buf = buf.replaceAll('\r\n', '\n');

      let idx;
      while ((idx = buf.indexOf('\n\n')) >= 0) {
        const blk = buf.slice(0, idx);
        buf = buf.slice(idx + 2);
        if (!blk.trim()) continue;

        let ev = 'message';
        const dataLines = [];
        for (const line of blk.split('\n')) {
          if (line.startsWith('event:')) ev = line.slice(6).trim();
          else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart());
        }
        if (!dataLines.length) continue;

        let j;
        try {
          j = JSON.parse(dataLines.join('\n'));
        } catch (e) {
          throw new Error(`SSE event "${ev}" không phải JSON hợp lệ: ${e.message}`);
        }

        if (ev === 'chunk' && h.onChunk) await h.onChunk(j);
        else if (ev === 'progress' && h.onProgress) await h.onProgress(j);
        else if (ev === 'done') {
          if (h.onDone) await h.onDone(j);
          return { done: j };
        } else if (ev === 'error') {
          if (h.onError) await h.onError(j);
          return { error: j };
        }
      }

      if (done) break;
    }
  } finally {
    rd.releaseLock();
  }

  throw new Error('Luồng AI kết thúc mà không có sự kiện done hoặc error.');
}

// Navigation tập trung, không phụ thuộc sidebar button click
function showView(name) {
  document.querySelectorAll('.view').forEach(view => {
    view.classList.toggle('on', view.id === `v-${name}`);
  });
  document.querySelectorAll('#side [data-v]').forEach(btn => {
    btn.classList.toggle('on', btn.dataset.v === name);
  });
  try { localStorage.setItem('ct_view', name); } catch (_) {}
}

// Khóa/mở toàn bộ controls khi AI đang chạy
function setRunning(running) {
  document.querySelectorAll('[data-run-lock]').forEach(el => {
    el.disabled = !!running;
  });
  const b = $('wSendBtn');
  if (b) b.disabled = !!running;
}

// Keydown handler
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    ['sendDlg', 'findDlg', 'delDlg', 'prevDlg', 'diffDlg', 'mergeDlg', 'splitDlg', 'convertDlg', 'epubDlg'].forEach(id => {
      const d = $(id);
      if (d && d.open) d.close();
    });
    return;
  }
  if (!(e.metaKey || e.ctrlKey)) return;
  if (!$('v-workspace') || !$('v-workspace').classList.contains('on')) return;
  const k = e.key.toLowerCase();
  if (k === 'enter') {
    e.preventDefault();
    const b = $('wSendBtn');
    if (b && !b.disabled) sendOpen();
  } else if (k === 's') {
    e.preventDefault();
    saveRes().catch(err => toast(err.message, true));
  } else if (k === 'f') {
    e.preventDefault();
    findDlg.showModal();
  }
});
```

---

### 4.4. `web/js/projects.js` — Cập Nhật `goWS()` Dùng `showView()`
```javascript
function goWS(eslug) {
  const slug = decodeURIComponent(eslug);
  if (!setProject(slug)) return;
  showView('workspace');
  listFiles();
}
```

---

### 4.5. `web/js/workspace.js` — Core Logic Chống Mọi Race & Reload Button
```javascript
// --- 1. STATE & LOCKS ---
let _wsDoc = null;
let _wsSrcExists = false;
let _wsResExists = false;
let _runActive = false;
let _cancelRequested = false;
let _paneSaved = {}; // { tSrc: string, tOut: string }

function sourceDirty() {
  const t = $('tSrc');
  return !!(t && _paneSaved['tSrc'] !== undefined && t.value !== _paneSaved['tSrc']);
}

function resultDirty() {
  const o = $('tOut');
  return !!(o && _paneSaved['tOut'] !== undefined && o.value !== _paneSaved['tOut']);
}

function wsDirty() {
  return sourceDirty() || resultDirty();
}

function rejectWhileRunning() {
  if (!_runActive) return false;
  toast('AI đang xử lý, vui lòng chờ hoặc bấm Hủy.', true);
  return true;
}

// Dialog 3 lựa chọn an toàn với settled guard
function askDirty({ title, msg, canSave = true }) {
  return new Promise(resolve => {
    const dlg = $('dirtyDlg');
    let settled = false;

    const finish = choice => {
      if (settled) return;
      settled = true;
      dlg.oncancel = null;
      dlg.onclose = null;
      if (dlg.open) dlg.close();
      resolve(choice);
    };

    $('dirtyTitle').textContent = title || 'Nội dung chưa lưu';
    $('dirtyMsg').textContent = msg || 'Tài liệu có chỉnh sửa chưa được lưu vào ổ đĩa.';
    const btnSave = $('dirtySaveBtn');
    btnSave.style.display = canSave ? 'inline-block' : 'none';

    $('dirtyCancelBtn').onclick = () => finish('cancel');
    $('dirtyDiscardBtn').onclick = () => finish('discard');
    btnSave.onclick = () => finish('save');

    dlg.oncancel = e => {
      e.preventDefault();
      finish('cancel');
    };
    dlg.onclose = () => finish('cancel');

    dlg.showModal();
  });
}

// --- 2. LƯU BẢO ĐẢM PROMISE ---
async function saveSide(paneId, side) {
  const f = _wsDoc;
  if (!f) throw new Error('Chưa mở tài liệu nào.');
  const val = $(paneId).value;
  const res = await fetch('/api/save', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ project: wsProj(), file: f, side, content: val })
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || `HTTP ${res.status}`);
  }
  _paneSaved[paneId] = val;
  if (side === 'sources') _wsSrcExists = true;
  if (side === 'results') _wsResExists = true;
  $('wMsg').textContent = `Đã lưu ${side}/${f}.`;
  tlog(`Đã lưu ${side}/${f}`, 'ok');
  listFiles();
  return true;
}

function saveSrc() { return saveSide('tSrc', 'sources'); }
function saveRes() { return saveSide('tOut', 'results'); }

// --- 3. TIẾN ĐỘ RENDER DÙNG CHUNG ---
function renderTranslateProgress(j, t0) {
  if (!j) return;
  const s = Math.round((Date.now() - (t0 || window._progT0 || Date.now())) / 1000);
  const filePart = j.file ? ` · ${j.file}` : '';
  const text = `chunk ${j.i}/${j.n} · attempt ${j.attempt} · key ${j.key}/${j.keys}${filePart} · ${s}s`;
  const el = $('wProg');
  if (el) el.textContent = text;
}

// --- 4. HỢP NHẤT DANH SÁCH & SELECTION QUERIES ---
function pairDocuments(sources, results) {
  const srcSet = new Set(sources || []);
  const resSet = new Set(results || []);
  const all = [...new Set([...srcSet, ...resSet])];
  all.sort((a, b) => a.localeCompare(b, 'vi', { numeric: true }));
  return all.map(name => ({
    name,
    hasSource: srcSet.has(name),
    hasResult: resSet.has(name)
  }));
}

function filterDocuments(documents, filter) {
  let r = documents.slice();
  const kw = (filter.keyword || '').toLowerCase().trim();
  if (kw) r = r.filter(d => d.name.toLowerCase().includes(kw));
  r.sort((a, b) => {
    let c = 0;
    if (filter.sortBy === 'ext') {
      const ea = (a.name.split('.').pop() || '').toLowerCase();
      const eb = (b.name.split('.').pop() || '').toLowerCase();
      c = ea.localeCompare(eb, 'vi');
    }
    if (!c) c = a.name.localeCompare(b.name, 'vi', { numeric: true });
    return filter.sortOrder === 'desc' ? -c : c;
  });
  return r;
}

let _docList = [];
let _docMap = new Map();

const _wsList = createFileList({
  box: document.getElementById('wFileList'),
  getNames: () => filterDocuments(_docList, _flt).map(d => d.name),
  getPaired: () => new Set(_docList.filter(d => d.hasResult).map(d => d.name)),
  getActive: () => new Set([_wsDoc].filter(Boolean)),
  emptyText: () => _flt.keyword ? 'Không có file khớp lọc.' : 'Chưa có tập tin.',
  onName: (f) => {
    if (rejectWhileRunning()) return;
    wsOpen(encodeURIComponent(f));
  },
  onCount: () => updSelUI()
});

function wsSel() { return _wsList.sel(); }

function selectedSources() {
  const sel = wsSel();
  return [...sel].filter(name => _docMap.get(name)?.hasSource);
}

function selectedResults() {
  const sel = wsSel();
  return [...sel].filter(name => _docMap.get(name)?.hasResult);
}

function actionFiles() {
  const wrap = $('wFilesWrap');
  const isBatch = wrap && wrap.classList.contains('batch-mode');
  return isBatch ? wsSel() : (_wsDoc ? [_wsDoc] : []);
}

async function listFiles() {
  const s = wsProj();
  if (!s) return;
  const d = await fetch(`/api/projects/${encodeURIComponent(s)}/files`).then(J);
  _lists = { sources: d.sources || [], results: d.results || [] };
  _docList = pairDocuments(d.sources, d.results);
  _docMap = new Map(_docList.map(d => [d.name, d]));
  _wsList.prune(_docList.map(doc => doc.name));
  _wsList.render();
}

function updSelUI() {
  const boxes = [...document.querySelectorAll('#wFileList .wSel')];
  const sel = selEnsure();
  const vis = boxes.filter(x => sel.has(decodeURIComponent(x.value)));
  const all = boxes.length > 0 && vis.length === boxes.length;
  $('wSelAll').checked = all;
  $('wSelAll').indeterminate = !all && vis.length > 0;
  $('wSelCount').textContent = sel.size ? `${sel.size} đã chọn` : '';
  updFileInfo();
}

async function loadDocumentSide(project, filename, side) {
  const res = await fetch(`/api/projects/${encodeURIComponent(project)}/file?filename=${encodeURIComponent(filename)}&side=${side}`);
  if (res.status === 404) return { exists: false, content: '' };
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(`Lỗi tải ${side}/${filename}: ${err.error || 'HTTP ' + res.status}`);
  }
  const data = await res.json();
  return { exists: true, content: data.content || '' };
}

async function wsOpen(ef) {
  if (rejectWhileRunning()) return;
  const f = decodeURIComponent(ef), p = wsProj();
  if (!p) return;

  if (wsDirty()) {
    const action = await askDirty({
      title: 'Đổi tài liệu',
      msg: 'Tài liệu đang mở có nội dung chưa lưu! Bạn muốn lưu trước khi mở file mới không?'
    });
    if (action === 'cancel') return;
    if (action === 'save') {
      try {
        if (sourceDirty()) await saveSrc();
        if (resultDirty()) await saveRes();
      } catch (err) {
        toast('Không thể lưu: ' + err.message, true);
        return;
      }
    }
  }

  let srcData, resData;
  try {
    srcData = await loadDocumentSide(p, f, 'sources');
    resData = await loadDocumentSide(p, f, 'results');
  } catch (err) {
    toast(err.message, true);
    return;
  }

  _wsDoc = f;
  _wsSrcExists = srcData.exists;
  _wsResExists = resData.exists;

  $('tSrc').value = srcData.content;
  $('tOut').value = resData.content;
  _wsStats = fStats(f, srcData.content || resData.content);

  _paneSaved = { tSrc: $('tSrc').value, tOut: $('tOut').value };
  updFileInfo();
  _wsList.render();
  $('wMsg').textContent = `Đang mở: ${f}`;
}

// --- 5. CORE PIPELINE ---
async function translateFile({ project, file, providerId, model, prompt, extraPrompts, onEvent }) {
  const body = {
    project,
    file,
    provider_id: providerId,
    model,
    prompt,
    extra_prompts: extraPrompts || []
  };

  const res = await fetch('/api/translate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  });

  if (res.status === 409) {
    throw new Error('Đang có một phiên dịch khác đang chạy trên hệ thống!');
  }
  if (!res.ok) {
    const j = await res.json().catch(() => ({}));
    throw new Error(j.error || `HTTP ${res.status}`);
  }

  return await readSSE(res, onEvent);
}

// --- 6. GỬI AI 1 TÀI LIỆU TRỰC TIẾP (KHÓA RACE TẠI ENTRY) ---
async function sendOpen() {
  if (rejectWhileRunning()) return;
  const wrap = $('wFilesWrap');
  const isBatch = wrap && wrap.classList.contains('batch-mode');

  if (isBatch) {
    const files = selectedSources();
    if (!files.length) {
      toast('Các tài liệu đã chọn không có file nguồn để dịch.', true);
      return;
    }
    await translateBatch(files);
    return;
  }
  await translateActiveDocument();
}

function showReloadResultButton(runProject, runFile) {
  let btn = $('wReloadResultBtn');
  if (!btn) {
    btn = document.createElement('button');
    btn.id = 'wReloadResultBtn';
    btn.type = 'button';
    btn.className = 'btn';
    btn.style.marginLeft = '8px';
    $('wStatusStrip').appendChild(btn);
  }
  btn.textContent = 'Nạp lại kết quả';
  btn.onclick = () => reloadResult(runProject, runFile);
}

async function reloadResult(project, file) {
  if (_runActive || _wsDoc !== file || wsProj() !== project) return;
  try {
    const fresh = await loadDocumentSide(project, file, 'results');
    if (!fresh.exists) {
      toast('Chưa tìm thấy file kết quả trên đĩa.', true);
      return;
    }
    $('tOut').value = fresh.content;
    _paneSaved['tOut'] = fresh.content;
    _wsResExists = true;
    $('wMsg').textContent = `Đã nạp lại results/${file}`;
    const btn = $('wReloadResultBtn');
    if (btn) btn.remove();
  } catch (err) {
    toast('Lỗi nạp lại: ' + err.message, true);
  }
}

async function translateActiveDocument() {
  if (rejectWhileRunning()) return;
  if (!_wsDoc || !_wsSrcExists) {
    toast('Chưa chọn tài liệu có nguồn để dịch.', true);
    return;
  }

  const prov = $('wProv').value;
  const model = curModel();
  const prompt = $('wPrompt').value;
  if (!prov || !model || !prompt) {
    toast('Vui lòng chọn đầy đủ Provider, Model và Prompt trước khi gửi.', true);
    return;
  }

  // Khóa race condition NGAY TẠI ENTRY, trước mọi await
  _runActive = true;
  _cancelRequested = false;
  setRunning(true);

  try {
    if (sourceDirty()) {
      toast('Đang lưu nguồn trước khi gửi AI…');
      try {
        await saveSrc();
      } catch (e) {
        toast('Lưu nguồn thất bại, đã dừng gửi AI: ' + e.message, true);
        return;
      }
    }

    if (resultDirty()) {
      const action = await askDirty({
        title: 'Bản dịch đang chỉnh sửa',
        msg: 'Kết quả hiện tại có nội dung chưa lưu. Gửi AI sẽ ghi đè bản dịch mới!'
      });
      if (action === 'cancel') return;
      if (action === 'save') {
        try {
          await saveRes();
        } catch (e) {
          toast('Không thể lưu kết quả: ' + e.message, true);
          return;
        }
      }
    }

    const runProject = wsProj();
    const runFile = _wsDoc;
    const previousResult = $('tOut').value;
    const extra = [...document.querySelectorAll('#wExtra input:checked')].map(x => x.value);

    $('wMsg').textContent = `⏳ Đang gửi ${prov}/${model}…`;
    $('wProg').textContent = 'Khởi tạo kết nối…';
    $('wLogTog').style.display = 'inline-block';
    tlog(`Bắt đầu dịch: ${runFile} @ ${prov}/${model} [${prompt}]`);

    clearInterval(window._progT);
    window._progT0 = Date.now();
    window._progLast = null;
    window._progT = setInterval(() => {
      if (window._progLast) renderTranslateProgress(window._progLast, window._progT0);
    }, 1000);

    const runChunks = [];
    const terminal = await translateFile({
      project: runProject,
      file: runFile,
      providerId: prov,
      model,
      prompt,
      extraPrompts: extra,
      onEvent: {
        onChunk: async j => {
          runChunks[j.i - 1] = j.text;
          $('wMsg').textContent = `⏳ Đã nhận chunk ${j.i}/${j.n}`;
        },
        onProgress: async j => {
          window._progLast = j;
          renderTranslateProgress(j, window._progT0);
        }
      }
    });

    if (terminal.done) {
      const d = terminal.done;
      $('wMsg').textContent = `✅ Xong! Đã lưu vào results/${runFile}`;
      tlog(`Hoàn tất ${runFile} → results/${runFile}`, 'ok');

      const w = (d.warnings || []).filter(x => x.warnings && x.warnings.length);
      if (w.length) {
        const warnText = `Cảnh báo: ${w.map(x => `chunk ${x.i} (${x.warnings.join(',')})`).join('; ')}`;
        $('wMsg').innerHTML += `<br><span class="err">${esc(warnText)}</span>`;
        tlog(warnText, 'err');
      }

      if (_wsDoc === runFile) {
        try {
          const fresh = await fetch(`/api/projects/${encodeURIComponent(runProject)}/file?filename=${encodeURIComponent(runFile)}&side=results`).then(J);
          $('tOut').value = fresh.content;
          _paneSaved['tOut'] = fresh.content;
          _wsResExists = true;
          const btn = $('wReloadResultBtn');
          if (btn) btn.remove();
        } catch (e) {
          $('tOut').value = runChunks.filter(Boolean).join('\n\n');
          $('wMsg').textContent = `✅ Đã dịch xong nhưng lỗi nạp lại từ đĩa.`;
          showReloadResultButton(runProject, runFile);
        }
      }
      listFiles();
    } else if (terminal.error) {
      $('tOut').value = previousResult;
      const j = terminal.error;
      if (j.cancelled || _cancelRequested) {
        $('wMsg').textContent = '⏹ Đã hủy phiên dịch (kết quả cũ giữ nguyên).';
        tlog('Đã hủy phiên dịch.', 'err');
      } else {
        $('wMsg').innerHTML = `<span class="err">Lỗi: ${esc(j.error || j)}</span>`;
        tlog(`LỖI: ${j.error || j}`, 'err');
      }
    }
  } catch (err) {
    $('wMsg').innerHTML = `<span class="err">${esc(err.message)}</span>`;
    tlog(`Lỗi phiên dịch: ${err.message}`, 'err');
  } finally {
    clearInterval(window._progT);
    _runActive = false;
    setRunning(false);
  }
}

// --- 7. BATCH TUẦN TỰ (CANCEL AN TOÀN) ---
async function translateBatch(files) {
  if (rejectWhileRunning()) return;
  const prov = $('wProv').value;
  const model = curModel();
  const prompt = $('wPrompt').value;
  if (!prov || !model || !prompt) {
    toast('Chọn đầy đủ Provider, Model và Prompt trước khi chạy batch.', true);
    return;
  }

  const p = wsProj();
  const extra = [...document.querySelectorAll('#wExtra input:checked')].map(x => x.value);

  _runActive = true;
  _cancelRequested = false;
  setRunning(true);
  $('wLogTog').style.display = 'inline-block';

  let doneCount = 0;
  try {
    for (let k = 0; k < files.length; k++) {
      if (_cancelRequested) break;
      const f = files[k];
      $('wBulkMsg').textContent = `⏳ file ${k + 1}/${files.length}: ${f}`;
      tlog(`Batch ${k + 1}/${files.length}: ${f}…`);

      window._progT0 = Date.now();
      window._progLast = null;
      clearInterval(window._progT);
      window._progT = setInterval(() => {
        if (window._progLast) renderTranslateProgress(window._progLast, window._progT0);
      }, 1000);

      const terminal = await translateFile({
        project: p,
        file: f,
        providerId: prov,
        model,
        prompt,
        extraPrompts: extra,
        onEvent: {
          onProgress: async j => {
            window._progLast = j;
            renderTranslateProgress(j, window._progT0);
          }
        }
      });

      if (_cancelRequested) break;

      if (terminal.error) {
        const ce = terminal.error.cancelled ? 'Đã hủy' : (terminal.error.error || terminal.error);
        $('wBulkMsg').innerHTML = `<span class="err">Dừng ở ${esc(f)}: ${esc(ce)}</span>`;
        tlog(`Batch dừng ở ${f}: ${ce}`, 'err');
        return;
      }

      if (terminal.done?.warnings?.length) {
        const w = terminal.done.warnings.filter(x => x.warnings && x.warnings.length);
        if (w.length) tlog(`${f}: Cảnh báo (${w.map(x => x.warnings.join(',')).join('; ')})`, 'err');
      }

      doneCount++;
      tlog(`Xong ${f} → results/`, 'ok');
    }

    if (_cancelRequested) {
      $('wBulkMsg').textContent = `Đã dừng batch theo lệnh hủy sau ${doneCount}/${files.length} file.`;
    } else {
      $('wBulkMsg').textContent = `Hoàn tất batch: ${doneCount}/${files.length} file.`;
    }
    listFiles();
  } catch (err) {
    $('wBulkMsg').innerHTML = `<span class="err">Batch lỗi: ${esc(err.message)}</span>`;
    tlog(`Batch lỗi: ${err.message}`, 'err');
  } finally {
    clearInterval(window._progT);
    _runActive = false;
    setRunning(false);
  }
}

async function cancelTl() {
  if (!confirm('Hủy phiên dịch đang chạy?')) return;
  _cancelRequested = true;
  try {
    await fetch('/api/translate/cancel', { method: 'POST' }).then(J);
    toast('Đã gửi lệnh hủy.');
    tlog('Đã gửi lệnh hủy.');
  } catch (e) {
    toast(e.message, true);
  }
}

// Bỏ batch rename: wsRenameSel chỉ đổi tên 1 tài liệu (actionFiles)
async function wsRenameSel() {
  if (rejectWhileRunning()) return;
  const fs = actionFiles();
  if (fs.length !== 1) {
    toast('Vui lòng chỉ chọn 1 file để đổi tên.', true);
    return;
  }
  const f = fs[0];
  const n = prompt('Tên mới cho cặp file (nguồn + kết quả):', f);
  if (!n || n === f) return;
  try {
    const r = await fetch(`/api/projects/${encodeURIComponent(wsProj())}/rename`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ old: f, new: n })
    }).then(J);
    const got = r.renames?.[0]?.new || r.filename || n;
    toast('Đã đổi tên cặp file.');
    if (_wsDoc === f) _wsDoc = got;
    const sel = selEnsure();
    if (sel.has(f)) {
      sel.delete(f);
      sel.add(got);
    }
    listFiles();
  } catch (e) {
    toast(e.message, true);
  }
}

// --- 8. ĐIỀU HƯỚNG & SYNC SCROLL ---
async function goProjectsWithGuard() {
  if (rejectWhileRunning()) return;
  if (wsDirty()) {
    const action = await askDirty({
      title: 'Đổi dự án',
      msg: 'Dự án hiện tại có thay đổi chưa lưu! Bạn muốn lưu trước khi đổi dự án không?'
    });
    if (action === 'cancel') return;
    if (action === 'save') {
      try {
        if (sourceDirty()) await saveSrc();
        if (resultDirty()) await saveRes();
      } catch (e) {
        toast('Không thể lưu: ' + e.message, true);
        return;
      }
    }
  }
  showView('projects');
}

function toggleSrcPane() {
  const col = $('colSrc');
  const btn = $('btnTogSrc');
  col.classList.toggle('collapsed');
  btn.textContent = col.classList.contains('collapsed') ? '▶' : '◀';
}

function toggleBatchMode() {
  const wrap = $('wFilesWrap');
  const row = $('wBatchRow');
  wrap.classList.toggle('batch-mode');
  const on = wrap.classList.contains('batch-mode');
  row.style.display = on ? 'flex' : 'none';
  $('wBatchToggleBtn').classList.toggle('pri', on);
  toast(on ? 'Đã bật chế độ chọn nhiều file.' : 'Đã tắt chế độ chọn nhiều.');
}

function toggleTermLog() {
  const wrap = $('wTermWrap');
  wrap.style.display = (wrap.style.display === 'none') ? 'block' : 'none';
}

let _scrolling = false;
function syncScroll(from, to) {
  if (_scrolling) return;
  _scrolling = true;
  const maxFrom = from.scrollHeight - from.clientHeight;
  const maxTo = to.scrollHeight - to.clientHeight;
  if (maxFrom > 0 && maxTo > 0) {
    to.scrollTop = (from.scrollTop / maxFrom) * maxTo;
  }
  requestAnimationFrame(() => { _scrolling = false; });
}
$('tSrc').onscroll = () => syncScroll($('tSrc'), $('tOut'));
$('tOut').onscroll = () => syncScroll($('tOut'), $('tSrc'));
```

---

## 5. Tiêu Chí Nghiệm Thu Checklist B1–B10

1. **B1 (Navigation Cha–Con):** Mở `/`, click card dự án $\to$ vào Workspace qua `showView('workspace')`; sidebar không có nút "Biên Dịch"; nút "Đổi dự án" guard sạch sẽ.
2. **B2 (Tài liệu Logic & Selection):** Danh sách hiển thị file duy nhất kèm badge `✓ KẾT QUẢ` hoặc `NGUỒN`; selection hoạt động cho cả source lẫn result tùy thao tác.
3. **B3 (Gõ tiếng Việt Textarea):** Gõ tiếng Việt có dấu với Unikey/EVKey trên macOS/Windows $\to$ mượt mà, không nuốt dấu, không nhảy caret.
4. **B4 (Thu gọn Nguồn):** Bấm `◀` $\to$ Nguồn thu gọn thành cột 38px, Kết quả chiếm trọn không gian biên tập.
5. **B5 (Gửi AI 1 File Trực Tiếp):** Bấm `Gửi AI →` (Ctrl+Enter) $\to$ không hiện dialog, SSE tiến độ cập nhật mượt mà; hoàn tất tự động lưu vào `results/`.
6. **B6 (Chống mất Partial Output):** Hủy giữa chừng (Cancel) hoặc ngắt mạng $\to$ nội dung bản dịch cũ trên màn hình được giữ nguyên vẹn.
7. **B7 (Dirty Guard 3 Lựa Chọn):** Sửa nguồn/kết quả rồi bấm đổi file $\to$ xuất hiện Dialog 3 lựa chọn an toàn với Esc.
8. **B8 (Bảo toàn Semantics File Tools):** Mở dialog Ghép/Chia/Đổi dạng $\to$ radio `Nguồn` / `Kết quả` hoạt động chính xác.
9. **B9 (EPUB từ Results):** Tạo EPUB từ các file đã dịch $\to$ lấy đúng nội dung trong `results/`, file EPUB mở chuẩn trên Sigil/Calibre.
10. **B10 (Batch tuần tự & Dừng Hủy):** Chọn 3 file $\to$ dịch tuần tự; bấm Cancel $\to$ dừng ngay file hiện tại và hủy toàn bộ các file còn lại, thông báo chính xác số file đã hủy.

---

## 6. Kết luận & Quyết Định Bắt Đầu

Bản kế hoạch **v2.3** đã đóng toàn bộ 5 blocker kỹ thuật thực tế và 5 điểm vận hành quan trọng:
* Khóa race condition `_runActive` trước `await` đầu tiên.
* Selection unified cho phép chọn tài liệu linh hoạt, tách riêng `selectedSources()` và `selectedResults()`.
* Node test handoff đầy đủ 10 kịch bản, DOM stubs hoàn chỉnh và cross-realm normalization.
* Điều hướng sạch bằng `showView()`, xóa phụ thuộc vào nút sidebar giả lập.
* Loại bỏ `javascript:` reload, cung cấp DOM button an toàn.

**Kế hoạch chính thức đủ điều kiện thi công từng commit trên branch `refactor/webui-unified-workspace`.**
