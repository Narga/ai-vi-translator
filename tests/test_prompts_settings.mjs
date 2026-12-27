// B4 + B3-warning: newPrompt không ghi đè im lặng; savePrompt/loadPrompt bắt lỗi;
// OpenAI-compatible nhiều dòng key → chỉ dòng đầu được lưu + cảnh báo, không đổi schema.
// Chạy: node --test tests/test_prompts_settings.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, '..');
const promptsSrc = fs.readFileSync(path.join(root, 'web', 'js', 'prompts.js'), 'utf8');
const settingsSrc = fs.readFileSync(path.join(root, 'web', 'js', 'settings.js'), 'utf8');

function makeEls(ids) {
  const els = {};
  for (const id of ids) els[id] = { id, value: '', textContent: '', innerHTML: '', options: [], style: {}, dataset: {}, checked: false, addEventListener() {} };
  return new Proxy(els, { get: (t, k) => (k in t ? t[k] : (t[k] = { id: k, value: '', textContent: '', innerHTML: '', options: [], style: {}, dataset: {}, checked: false, addEventListener() {} })) });
}

function loadPrompts(overrides = {}) {
  const els = makeEls(['prNew', 'prList', 'prBody']);
  els.prList.value = 'existing.txt';
  els.prList.options = [{ value: 'existing.txt' }, { value: 'other.txt' }];
  const toasts = [];
  const puts = [];
  const askCalls = [];
  const ctx = {
    console, $: (id) => els[id], J: (r) => r.json(),
    toast: (m, e) => toasts.push({ m, e: !!e }),
    loadMeta: async () => {},
    fetch: async (url, opt) => {
      if (opt && opt.method === 'PUT') puts.push({ url: String(url), body: JSON.parse(opt.body) });
      if (String(url).startsWith('/api/prompts/') && (!opt || opt.method !== 'PUT')) return { ok: true, json: async () => ({ content: 'C' }) };
      return { ok: true, json: async () => ({}) };
    },
    askDirty: async (opt) => { askCalls.push(opt); return (overrides.askResult || 'cancel'); },
  };
  vm.createContext(ctx);
  vm.runInContext(promptsSrc, ctx);
  return { ctx, els, toasts, puts, askCalls };
}

test('B4: newPrompt trùng tên + Hủy → không PUT, không xóa nội dung', async () => {
  const { ctx, els, puts, askCalls } = loadPrompts({ askResult: 'cancel' });
  els.prNew.value = 'existing.txt';
  await vm.runInContext('newPrompt()', ctx);
  assert.equal(askCalls.length, 1, 'hỏi xác nhận');
  assert.equal(askCalls[0].canSave, false);
  assert.equal(askCalls[0].okLabel, 'Ghi đè');
  assert.equal(puts.length, 0, 'không ghi đè khi hủy');
});

test('B4: newPrompt trùng tên + Ghi đè → PUT với nội dung rỗng', async () => {
  const { ctx, els, puts, askCalls } = loadPrompts({ askResult: 'discard' });
  els.prNew.value = 'existing.txt';
  await vm.runInContext('newPrompt()', ctx);
  assert.equal(askCalls.length, 1);
  assert.equal(puts.length, 1);
  assert.equal(puts[0].body.content, '');
});

test('B4: newPrompt tên mới → không hỏi, PUT ngay', async () => {
  const { ctx, els, puts, askCalls } = loadPrompts();
  els.prNew.value = 'brand_new.txt';
  await vm.runInContext('newPrompt()', ctx);
  assert.equal(askCalls.length, 0, 'không hỏi với tên mới');
  assert.equal(puts.length, 1);
});

test('B4: savePrompt/loadPrompt bắt lỗi → toast lỗi, không throw', async () => {
  const { ctx, els, toasts } = loadPrompts();
  ctx.fetch = async () => { throw new Error('mạng lỗi'); };
  await vm.runInContext('savePrompt()', ctx);
  await vm.runInContext('loadPrompt()', ctx);
  assert.ok(toasts.some((t) => t.e && t.m.includes('mạng lỗi')), 'toast lỗi');
});

function loadSettings() {
  const els = makeEls(['sKeys', 'sBase', 'sDocs', 'sThink', 'sMsg', 'sModelSel', 'sModel', 'sProvSel', 'sSrc', 'sWarn']);
  els.sKeys.value = 'key-1\nkey-2\n';
  els.sThink.value = 'OFF';
  els.sModelSel.value = 'model-1';
  els.sProvSel.value = 'p1';
  const saves = [];
  const ctx = {
    console, $: (id) => els[id], J: (r) => r.json(), esc: (x) => String(x), safeHref: () => '#',
    window: { _Models: { p1: { models: [] } }, _PV: { providers: [{ id: 'p1', type: 'openai', name: 'P' }] } },
    _meta: { providers: [{ id: 'p1', type: 'openai', name: 'P' }] },
    _models: {}, _curProv: { id: 'p1', type: 'openai' },
    curProv: () => ({ id: 'p1', type: 'openai' }),
    selOrCustom: () => 'model-1',
    loadMeta: async () => {},
    loadProvDetail: () => {},
    fillModels: async () => {}, _loadedScripts: {},
    fetch: async (url, opt) => {
      if (String(url) === '/api/settings/save') saves.push(JSON.parse(opt.body));
      return { ok: true, json: async () => ({}) };
    },
  };
  vm.createContext(ctx);
  vm.runInContext(settingsSrc, ctx);
  vm.runInContext('loadMeta = async () => {}; loadProvDetail = () => {};', ctx);
  return { ctx, els, saves };
}

test('B3: OpenAI-compatible nhiều dòng key → chỉ lưu dòng đầu + cảnh báo hiển thị', async () => {
  const { ctx, els, saves } = loadSettings();
  await vm.runInContext('saveProvider()', ctx);
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(saves.length, 1);
  assert.ok(!('api_keys' in saves[0]), 'không đổi schema thành api_keys');
  assert.equal(saves[0].api_key, 'key-1', 'chỉ dòng đầu được lưu');
  assert.match(els.sMsg.textContent, /chỉ dùng 1 key — chỉ dòng đầu được lưu/);
});

test('B3: OpenAI-compatible 1 dòng key → không cảnh báo', async () => {
  const { ctx, els, saves } = loadSettings();
  els.sKeys.value = 'key-1';
  await vm.runInContext('saveProvider()', ctx);
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(saves.length, 1);
  assert.equal(els.sMsg.textContent, 'Đã lưu.');
});
