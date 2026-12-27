// B2: wsOpen dirty guard + paintDirty (tên file + ●).
// Nạp workspace.js thật trong VM, fetch giả (không server, không network).
// Chạy: node --test tests/test_wsopen_guard.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = path.dirname(fileURLToPath(import.meta.url));
const WS_SRC = fs.readFileSync(path.join(here, '..', 'web', 'js', 'workspace.js'), 'utf8');

function makeCtx(fetchImpl) {
  const els = {};
  const el = (id) => {
    if (!els[id]) {
      els[id] = {
        id, value: '', textContent: '', innerHTML: '', checked: false, disabled: false,
        open: false, style: {}, dataset: {}, className: '', children: [],
        classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
        addEventListener() {}, removeEventListener() {},
        appendChild(c) { this.children.push(c); return c; }, removeChild() {},
        focus() {}, click() {}, showModal() { this.open = true; }, close() { this.open = false; },
        querySelectorAll: () => [],
      };
    }
    return els[id];
  };
  el('wProv').selectedOptions = [{ textContent: 'Prov' }];
  el('wPrompt').value = 'x.txt';
  const ctx = {
    console, setTimeout: () => 0, clearTimeout() {}, setInterval: () => 0, clearInterval() {},
    URL: { createObjectURL: () => '', revokeObjectURL() {} }, Blob: function () {},
    requestAnimationFrame: () => {},
    AbortController: class { constructor() { this.signal = {}; } abort() {} },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    document: {
      addEventListener() {}, removeEventListener() {},
      getElementById: (id) => el(id),
      querySelector: (sel) => (sel.includes('checked') ? { value: 'seq' } : null),
      querySelectorAll: () => [],
      createElement: (t) => el('new<' + t + '>'),
      createTextNode: (t) => ({ textContent: t }),
      execCommand: () => true, body: el('body'),
    },
    getSelection: () => ({ removeAllRanges() {}, addRange() {} }),
    navigator: { clipboard: { writeText: () => Promise.resolve() } },
    location: { reload() {} },
    toast: () => {}, J: (r) => r.json(), esc: (x) => String(x),
    createFileList: () => ({ render() {}, sel: () => [], tog() {}, selAll() {} }),
    curModel: () => 'm1',
    fetch: fetchImpl || (async () => ({ ok: true, json: async () => ({}) })),
  };
  ctx.$ = (id) => el(id);
  ctx.window = ctx; ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(WS_SRC, ctx, { filename: 'workspace.js' });
  ctx.__els = els; ctx.__el = el;
  return ctx;
}

function installAsk(ctx, handler) {
  ctx.__askLog = [];
  vm.runInContext('askDirty = function(opt){ __askLog.push(opt); return window.__askHandler(opt); };', ctx);
  ctx.__askHandler = handler;
}

function dirtySetup(ctx, { both = true } = {}) {
  vm.runInContext(`_curProj="p"; _wsSrc="a.txt"; _wsRes="a.txt"; _paneSaved={tSrc:"A",tOut:${both ? '"O"' : '"A2"'}};
    $("tSrc").value=${both ? '"A-changed"' : '"A"'}; $("tOut").value="O-changed";`, ctx);
}

test('wsOpen: cancel khi dirty → không ghi đè pane, chỉ 1 dialog, giữ nguyên file cũ', async () => {
  const fetched = [];
  const ctx = makeCtx(async (url) => {
    fetched.push(String(url));
    return { ok: true, json: async () => ({ content: 'NEW' }) };
  });
  dirtySetup(ctx);
  installAsk(ctx, () => Promise.resolve('cancel'));
  await vm.runInContext('wsOpen(encodeURIComponent("b.txt"))', ctx);
  assert.equal(ctx.__askLog.length, 1, 'một dialog cho cả 2 pane');
  assert.equal(ctx.__el('tOut').value, 'O-changed', 'không ghi đè pane');
  assert.equal(vm.runInContext('_wsSrc', ctx), 'a.txt', 'giữ file cũ');
  assert.equal(fetched.length, 0, 'không fetch khi cancel');
});

test('wsOpen: discard → mở file mới, không lưu; paintDirty đổi tên sau khi nạp', async () => {
  const saves = [];
  const ctx = makeCtx(async (url, opt) => {
    if (String(url) === '/api/save') { saves.push(JSON.parse(opt.body).side); return { ok: true, json: async () => ({}) }; }
    if (String(url).includes('b.txt')) return { ok: true, json: async () => ({ content: 'B' }) };
    return { ok: true, json: async () => ({}) };
  });
  dirtySetup(ctx);
  installAsk(ctx, () => Promise.resolve('discard'));
  await vm.runInContext('wsOpen(encodeURIComponent("b.txt"))', ctx);
  assert.equal(ctx.__askLog.length, 1);
  assert.deepEqual(saves, [], 'discard không lưu');
  assert.equal(ctx.__el('tSrc').value, 'B');
  assert.equal(ctx.__el('wSrcName').textContent, 'b.txt');
  assert.equal(ctx.__el('wOutName').textContent, 'b.txt');
});

test('wsOpen: save → lưu sources rồi results đúng thứ tự, rồi mở file mới', async () => {
  const saves = [];
  const ctx = makeCtx(async (url, opt) => {
    if (String(url) === '/api/save') { saves.push(JSON.parse(opt.body).side); return { ok: true, json: async () => ({}) }; }
    if (String(url).includes('b.txt')) return { ok: true, json: async () => ({ content: 'B' }) };
    return { ok: true, json: async () => ({}) };
  });
  dirtySetup(ctx);
  installAsk(ctx, () => Promise.resolve('save'));
  await vm.runInContext('wsOpen(encodeURIComponent("b.txt"))', ctx);
  assert.deepEqual(saves, ['sources', 'results']);
  assert.equal(ctx.__els.tSrc.value, 'B');
});

test('wsOpen: skipDirtyGuard bỏ qua dialog dirty (bulk/find-replace đã sync)', async () => {
  const ctx = makeCtx(async () => ({ ok: true, json: async () => ({ content: 'X' }) }));
  dirtySetup(ctx);
  installAsk(ctx, () => Promise.resolve('cancel'));
  await vm.runInContext('wsOpen(encodeURIComponent("b.txt"), {skipDirtyGuard:true})', ctx);
  assert.equal(ctx.__askLog.length, 0, 'không hỏi khi skip');
  assert.equal(ctx.__el('tSrc').value, 'X');
});

test('paintDirty: ● khi dirty, mất ● sau khi lưu; fallback nhãn Nguồn/Kết quả', () => {
  const ctx = makeCtx();
  vm.runInContext('_wsSrc="a.txt"; _wsRes=null; _paneSaved={tSrc:"A",tOut:"O"}; $("tSrc").value="A1"; $("tOut").value="O"; paintDirty();', ctx);
  assert.equal(ctx.__el('wSrcName').textContent, 'a.txt ●');
  assert.equal(ctx.__el('wOutName').textContent, 'Kết quả');
  vm.runInContext('_paneSaved={tSrc:"A1",tOut:"O"}; paintDirty();', ctx);
  assert.equal(ctx.__el('wSrcName').textContent, 'a.txt');
});
