// B0/B1: single-flight reservation — nạp workspace.js thật trong VM, DOM tối giản,
// fetch giả (không server, không network).
// Chạy: node --test tests/test_send_gate.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = path.dirname(fileURLToPath(import.meta.url));
const WS_SRC = fs.readFileSync(path.join(here, '..', 'web', 'js', 'workspace.js'), 'utf8');

function makeHarness(overrides = {}) {
  const els = {};
  const el = (id) => {
    if (!els[id]) {
      els[id] = {
        id, value: '', textContent: '', innerHTML: '', checked: false, disabled: false,
        open: false, style: {}, dataset: {}, className: '', children: [], _listeners: {},
        classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
        addEventListener(type, fn) { (this._listeners[type] ||= []).push(fn); },
        removeEventListener() {},
        appendChild(c) { this.children.push(c); return c; },
        removeChild(c) { return c; },
        focus() {}, click() {},
        showModal() { this.open = true; },
        close() { this.open = false; },
        querySelectorAll: () => [],
      };
    }
    return els[id];
  };
  const toasts = [];
  const fetched = [];
  el('wProv').selectedOptions = [{ textContent: 'Prov' }];
  el('wPrompt').value = 'x.txt';
  el('wModel').value = 'm1';
  const dialogs = [];
  const ctx = {
    console: console,
    setTimeout: () => 0, clearTimeout() {}, setInterval: () => 0, clearInterval() {},
    URL: { createObjectURL: () => '', revokeObjectURL() {} },
    Blob: function Blob() {},
    requestAnimationFrame: () => {},
    AbortController: class { constructor() { this.signal = { aborted: false }; } abort() { this.signal.aborted = true; } },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    document: {
      addEventListener() {}, removeEventListener() {},
      getElementById: (id) => el(id),
      querySelector: (sel) => {
        if (sel === 'input[name=sendMode]:checked') return overrides.sendMode || { value: 'seq' };
        if (sel === 'input[name=sendMode][value=merge]') return el('sendModeMerge');
        if (sel === 'input[name=sendMode][value=seq]') return el('sendModeSeq');
        if (sel === 'input[name=sendMode]') return { value: 'seq' };
        return null;
      },
      querySelectorAll: () => [],
      createElement: (tag) => el(`new<${tag}>`),
      createTextNode: (t) => ({ textContent: t }),
      execCommand: () => true,
      body: el('body'),
    },
    getSelection: () => ({ removeAllRanges() {}, addRange() {} }),
    navigator: { clipboard: { writeText: () => Promise.resolve() } },
    location: { reload() {} },
    fetch: async () => ({ ok: true, json: async () => ({}) }),
    toast: (m, err) => toasts.push({ m, err: !!err }),
    J: (r) => r.json(),
    esc: (x) => String(x),
    createFileList: () => ({ render() {}, sel: () => [], tog() {}, selAll() {} }),
    $: (id) => el(id),
    curModel: () => 'm1',
    ...overrides,
  };
  // askDirty: gắn vào ctx (workspace.js resolve qua lexical scope, nên ta patch sau khi nạp)
  ctx.window = ctx;
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  ctx.$ = (id) => el(id); // app.js global： gọi trong fetch gỗng vẫn thấy
  ctx.readSSE = async () => ({ done: { files: [] } });
  vm.runInContext(WS_SRC, ctx, { filename: 'workspace.js' });
  ctx.__toasts = toasts;
  ctx.__fetched = fetched;
  ctx.__els = els;
  ctx.__el = el;
  return ctx;
}

// Cung cấp askDirty giả qua câu lệnh chạy trong context (vì hàm định nghĩa let/function trong scope VM).
function installAskDirty(ctx, handler) {
  ctx.__askLog = [];
  vm.runInContext('askDirty = function(opt){ __askLog.push(opt); return (window.__askHandler || (() => Promise.resolve("cancel")))(opt); };', ctx);
  ctx.__askHandler = handler;
}

test('B0: reserveSend chiếm cổng đồng bộ, gọi lần 2 bị chặn + toast', () => {
  const ctx = makeHarness();
  assert.equal(vm.runInContext('reserveSend()', ctx), true);
  assert.equal(vm.runInContext('_runState === "idle"', ctx), true);
  assert.equal(vm.runInContext('reserveSend()', ctx), false);
  assert.equal(ctx.__toasts.length, 1);
  // rejectWhileRunning cũng coi _sendPending là đang chạy
  assert.equal(vm.runInContext('rejectWhileRunning()', ctx), true);
  vm.runInContext('releaseSend()', ctx);
  assert.equal(vm.runInContext('reserveSend()', ctx), true);
});

test('B0: enterRun chỉ promote reservation, không tạo khóa thứ hai', () => {
  const ctx = makeHarness();
  vm.runInContext('reserveSend(); enterRun();', ctx);
  assert.equal(vm.runInContext('_runState', ctx), 'preparing');
  assert.equal(vm.runInContext('_sendPending', ctx), false);
  // internalRun vẫn qua preparing; mutating khác bị chặn
  assert.equal(vm.runInContext('rejectWhileRunning({internalRun:true})', ctx), false);
  vm.runInContext('resetRun()', ctx);
  assert.equal(vm.runInContext('rejectWhileRunning()', ctx), false);
});

test('B1: double-click sendOpen khi askDirty đang mở chỉ tạo 1 dialog dirty', async () => {
  const ctx = makeHarness();
  vm.runInContext('_curProj="p"; _wsSrc="a.txt"; _wsRes="a.txt"; _wsTab="sources"; $("tSrc").value="a"; $("tOut").value="b"; _paneSaved={tSrc:"a",tOut:"0"}; wsSel=()=>["a.txt"];', ctx);
  let release;
  const gate = new Promise((r) => { release = r; });
  installAskDirty(ctx, () => gate);
  vm.runInContext('sendOpen();', ctx); // không await: lần 1 giữ cổng
  const p2 = vm.runInContext('sendOpen()', ctx); // lần 2 phải bị chặn đồng bộ
  assert.equal(vm.runInContext('_runState === "idle"', ctx), true);
  assert.equal(vm.runInContext('_sendPending', ctx), true);
  release('cancel');
  await p2;
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(ctx.__askLog.length, 1, 'chỉ 1 askDirty');
  await vm.runInContext('Promise.resolve()', ctx);
  assert.equal(vm.runInContext('_sendPending', ctx), false, 'cancel release');
  assert.equal(vm.runInContext('rejectWhileRunning()', ctx), false);
});

test('B1: sendOpen nhiều file giữ reservation trong sendDlg; sendGo tiêu thụ đúng token', async () => {
  const ctx = makeHarness();
  vm.runInContext('_curProj="p"; _wsSrc="a.txt"; _wsTab="sources"; _paneSaved={tSrc:"same",tOut:"same"}; $("tSrc").value="same"; $("tOut").value="same"; wsSel=()=>["a.txt","b.txt"]; $("wProv").value="p1";', ctx);
  const fetched = [];
  ctx.fetch = async (url) => {
    fetched.push(String(url));
    if (String(url).includes('/file?')) return { ok: true, json: async () => ({ content: 'x' }) };
    if (String(url).includes('/api/chunks')) return { ok: true, json: async () => ({ chunks: [{ chars: 5 }] }) };
    if (String(url).includes('/api/translate')) return { ok: true, json: async () => ({ ok: true }) };
    if (String(url).includes('/api/settings/providers')) return { ok: true, json: async () => ({ providers: [{ id: 'p1', api_key: 'k' }] }) };
    if (String(url).includes('/api/projects')) return { ok: true, json: async () => ({ sources: [], results: [] }) };
    return { ok: true, json: async () => ({ chunks: [], providers: [] }) };
  };
  installAskDirty(ctx, () => Promise.resolve('discard'));
  vm.runInContext('sendOpen()', ctx);
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(ctx.__el('sendDlg').open, true, 'dialog gửi mở');
  assert.equal(vm.runInContext('_sendPending', ctx), true, 'giữ cổng khi dialog mở');
  assert.equal(vm.runInContext('rejectWhileRunning()', ctx), true);
  // sendGo tiêu thụ token → chạy bulk, cổng không kẹt sau khi xong
  vm.runInContext('sendGo()', ctx);
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(ctx.__el('sendDlg').open, false, 'sendGo đóng dialog');
  assert.equal(vm.runInContext('_runState', ctx), 'idle', 'run kết thúc về idle');
  assert.equal(vm.runInContext('_sendPending', ctx), false, 'cổng không kẹt');
  // token stale: dialog cũ đóng kiểu khác không làm kẹt, gọi sendGo lần 2 không chạy
  const before = fetched.length;
  vm.runInContext('sendGo()', ctx);
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(fetched.length, before, 'token đã dùng không chạy lại');
});

test('B0: đóng sendDlg không bấm Gửi → nhả cổng (onclose/oncancel)', async () => {
  const ctx = makeHarness();
  vm.runInContext('_curProj="p"; _wsSrc="a.txt"; _wsTab="sources"; _paneSaved={tSrc:"same",tOut:"same"}; $("tSrc").value="same"; $("tOut").value="same"; wsSel=()=>["a.txt","b.txt"]; $("wProv").value="p1";', ctx);
  ctx.fetch = async (url) => {
    if (String(url).includes('/file?')) return { ok: true, json: async () => ({ content: 'x' }) };
    return { ok: true, json: async () => ({ chunks: [], providers: [] }) };
  };
  installAskDirty(ctx, () => Promise.resolve('discard'));
  vm.runInContext('sendOpen()', ctx);
  await new Promise((r) => setTimeout(r, 15));
  assert.equal(ctx.__el('sendDlg').open, true);
  assert.equal(vm.runInContext('_sendPending', ctx), true);
  ctx.__el('sendDlg').onclose();
  assert.equal(vm.runInContext('_sendPending', ctx), false, 'onclose nhả cổng');
  assert.equal(vm.runInContext('rejectWhileRunning()', ctx), false);
});

test('B1: cả 2 pane dirty → 1 dialog; save lưu sources trước rồi results', async () => {
  const ctx = makeHarness();
  vm.runInContext('_curProj="p"; _wsSrc="a.txt"; _wsRes="a.txt"; _wsTab="sources"; $("tSrc").value="src-new"; $("tOut").value="res-new"; _paneSaved={tSrc:"src-old",tOut:"res-old"};', ctx);
  const saves = [];
  ctx.fetch = async (url, opt) => {
    const u = String(url);
    if (u === '/api/save') {
      const b = JSON.parse(opt.body);
      saves.push(b.side);
      return { ok: true, json: async () => ({}) };
    }
    return { ok: true, json: async () => ({}) };
  };
  installAskDirty(ctx, () => Promise.resolve('save'));
  const ok = await vm.runInContext('guardBeforeSend()', ctx);
  assert.equal(ok, true);
  assert.deepEqual(saves, ['sources', 'results']);
  assert.equal(ctx.__askLog.length, 1);
});

test('B1: source dirty + result dirty cancel → guard false, không lưu', async () => {
  const ctx = makeHarness();
  vm.runInContext('_curProj="p"; _wsSrc="a.txt"; _wsRes="a.txt"; $("tSrc").value="src-new"; $("tOut").value="res-new"; _paneSaved={tSrc:"src-old",tOut:"res-old"};', ctx);
  installAskDirty(ctx, () => Promise.resolve('cancel'));
  const ok = await vm.runInContext('guardBeforeSend()', ctx);
  assert.equal(ok, false);
  assert.equal(ctx.__askLog.length, 1);
});
