// Hồi quy: refresh (F5) phải khôi phục project đang làm từ localStorage.
// Vụ việc: listProjects() gọi persistProj() unconditionally, ghi đè ct_proj='demo'
// thành '' trước khi bootProject() kịp đọc → workspace trắng, file list mất.
// Chạy: node --test tests/test_boot_restore.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = path.dirname(fileURLToPath(import.meta.url));
const ORDER = ['app.js', 'projects.js', 'batch.js', 'workspace.js', 'filetools.js', 'preview.js',
  'diff.js', 'docs.js', 'findreplace.js', 'prompts.js', 'tools.js',
  'settings.js', 'history.js', 'init.js'];

function makeEl(id) {
  const el = {
    _id: id, innerHTML: '', textContent: '', value: '', title: '',
    checked: false, indeterminate: false, disabled: false,
    className: '', style: {}, dataset: {}, options: [], children: [],
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    addEventListener() {}, removeEventListener() {},
    appendChild(c) { el.children.push(c); return c; },
    removeChild(c) { return c; },
    querySelector: () => makeEl(`${id}>q`), querySelectorAll: () => [],
    closest: () => null, click() {}, showModal() {}, close() {},
    scrollIntoView() {},
  };
  return el;
}

async function bootWithStore(store) {
  const els = {};
  const calls = [];
  const ctx = {
    console, setTimeout: () => 0, clearTimeout() {}, setInterval: () => 0,
    clearInterval() {}, URL, Blob, requestAnimationFrame: () => {},
    addEventListener() {}, removeEventListener() {},
    localStorage: {
      getItem: (k) => (k in store ? store[k] : null),
      setItem: (k, v) => { store[k] = String(v); },
      removeItem: (k) => { delete store[k]; },
    },
    document: {
      addEventListener() {}, removeEventListener() {},
      getElementById: (id) => (els[id] || (els[id] = makeEl(id))),
      querySelector: () => makeEl('q'),
      querySelectorAll: () => [],
      createElement: (tag) => makeEl(`new<${tag}>`),
      createRange: () => ({ selectNodeContents() {} }),
      head: makeEl('head'), body: makeEl('body'),
      execCommand: () => true,
    },
    getSelection: () => ({ removeAllRanges() {}, addRange() {} }),
    navigator: { clipboard: { writeText: () => Promise.resolve() } },
    location: { reload() {} },
    fetch: async (url) => {
      const u = String(url);
      calls.push(u);
      if (u.endsWith('/api/projects')) {
        return { ok: true, json: async () => ({ projects: [{ slug: 'demo', title: 'Demo', sources: 2, results: 1, done: 1 }] }) };
      }
      if (u.includes('/demo/files')) return { ok: true, json: async () => ({ sources: ['c-01.txt', 'c-02.txt'], results: ['c-01.txt'] }) };
      if (u.endsWith('/api/settings')) {
        return { ok: true, json: async () => ({ max_chunk_chars: 16000, api_delay_seconds: 2, timeout_seconds: 90, thinking_levels: ['OFF'], default_prompt: 'x.txt' }) };
      }
      if (u.endsWith('/api/health')) return { ok: true, json: async () => ({ version: 't', started_at: 'x' }) };
      if (u.endsWith('/api/settings/providers')) return { ok: true, json: async () => ({ providers: [] }) };
      if (u.endsWith('/api/plugins')) return { ok: true, json: async () => ({ plugins: [] }) };
      if (u.endsWith('/api/prompts')) return { ok: true, json: async () => ({ prompts: ['x.txt'] }) };
      return { ok: true, json: async () => ({}) };
    },
  };
  ctx.window = ctx;
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  for (const f of ORDER) {
    vm.runInContext(fs.readFileSync(path.join(here, '..', 'web', 'js', f), 'utf8'), ctx, { filename: f });
  }
  await new Promise((r) => setTimeout(r, 100));
  return { ctx, els, store, calls };
}

test('refresh giữ project đang làm và nạp file list', async () => {
  const store = { ct_proj: 'demo' };
  const { ctx, els, calls } = await bootWithStore(store);
  assert.equal(vm.runInContext('_curProj', ctx), 'demo');
  assert.equal(store.ct_proj, 'demo');
  assert.equal(els.wProjName.textContent, 'Demo');
  assert.ok(calls.some((u) => u.includes('/api/projects/demo/files')), 'không gọi files API');
  assert.ok(els.wFileList.children.length > 0, 'file list trống');
});

test('refresh không project lưu thì về mặc định sạch', async () => {
  const store = {};
  const { ctx, els } = await bootWithStore(store);
  assert.equal(vm.runInContext('_curProj', ctx), '');
  assert.equal(els.wProjName.textContent, 'Chưa chọn dự án');
});
