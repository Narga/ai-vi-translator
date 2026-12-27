// B6: file tools guard khi AI chạy + setRunning một nguồn (không chặn nút Export card dự án).
// Chạy: node --test tests/test_filetools_guard.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, '..');
const ftSrc = fs.readFileSync(path.join(root, 'web', 'js', 'filetools.js'), 'utf8');
const appSrc = fs.readFileSync(path.join(root, 'web', 'js', 'app.js'), 'utf8');
const wsSrc = fs.readFileSync(path.join(root, 'web', 'js', 'workspace.js'), 'utf8');

function loadFiletools(state) {
  const els = {};
  const el = (id) => (els[id] || (els[id] = {
    id, value: '', textContent: '', innerHTML: '', checked: false, disabled: false, open: false,
    style: {}, dataset: {}, children: [], className: '',
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    addEventListener() {}, appendChild(c) { this.children.push(c); return c; },
    removeChild() {}, showModal() { this.open = true; }, close() { this.open = false; },
    appendChild() {}, querySelectorAll: () => [],
  }));
  const calls = [];
  const ctx = {
    console, setTimeout: () => 0, clearTimeout() {}, setInterval: () => 0, clearInterval() {},
    document: {
      getElementById: el,
      querySelector: (sel) => {
        if (sel === 'input[name=mergeOrder]:checked') return { value: 'select' };
        if (sel === 'input[name=convertTarget]:checked') return { value: 'txt' };
        return null;
      },
      createElement: (t) => el('new<' + t + '>'),
    },
    $: el,
    toast: (m, e) => calls.push(['toast', m, !!e]),
    tlog: () => {}, J: (r) => r.json(), esc: (x) => String(x),
    listFiles: () => calls.push(['listFiles']),
    wsSel: () => ['a.txt', 'b.txt'],
    _wsTab: 'sources',
    _lists: { sources: ['a.txt'], results: ['a.txt'] },
    wsProj: () => 'p',
    selEnsure: () => new Set(),
    ftPost: async () => { calls.push(['POST']); return { merged: 'x', parts: 2, converted: [], split: [], deleted: [], errors: {} }; },
    fetch: async () => ({ ok: true, json: async () => ({ title: '', author: '' }) }),
    rejectWhileRunning: () => {
      if (state.running) { calls.push(['rejected']); return true; }
      return false;
    },
  };
  ctx.mergeDlg = el('mergeDlg'); ctx.splitDlg = el('splitDlg'); ctx.convertDlg = el('convertDlg'); ctx.epubDlg = el('epubDlg');
  vm.createContext(ctx);
  vm.runInContext(ftSrc, ctx);
  return { ctx, els, calls, el };
}

test('B6: cả 8 hàm *Open/*Go có rejectWhileRunning()', () => {
  for (const fn of ['mergeOpen', 'mergeGo', 'splitOpen', 'splitGo', 'convertOpen', 'convertGo', 'epubOpen', 'epubGo']) {
    const m = ftSrc.match(new RegExp(`(?:async\\s+)?function\\s+${fn}\\s*\\([^)]*\\)\\s*\\{\\s*\\n\\s*if \\(rejectWhileRunning\\(\\)\\) return;`));
    assert.ok(m, `${fn} thiếu guard rejectWhileRunning()`);
  }
});

test('B6: *Open không mở dialog khi đang chạy; *Go không POST khi đang chạy', async () => {
  const state = { running: true };
  const { ctx, els, calls } = loadFiletools(state);
  vm.runInContext('mergeOpen(); splitOpen(); convertOpen();', ctx);
  await vm.runInContext('mergeGo(); splitGo(); convertGo(); epubGo();', ctx);
  assert.equal(els.mergeDlg.open, false, 'mergeDlg không mở');
  assert.equal(els.splitDlg.open, false, 'splitDlg không mở');
  assert.equal(els.convertDlg.open, false, 'convertDlg không mở');
  assert.ok(!calls.some((c) => c[0] === 'POST'), 'không gọi POST khi đang chạy');
  assert.ok(calls.filter((c) => c[0] === 'rejected').length >= 7, 'các hàm đều bị chặn');
});

test('B6: khi idle các *Open mở dialog bình thường', async () => {
  const { ctx, els } = loadFiletools({ running: false });
  vm.runInContext('mergeOpen();', ctx);
  assert.equal(els.mergeDlg.open, true);
  vm.runInContext('splitOpen();', ctx);
  assert.equal(els.splitDlg.open, true);
  vm.runInContext('convertOpen();', ctx);
  assert.equal(els.convertDlg.open, true);
});

test('B6: setRunning một nguồn trong workspace.js, app.js không còn định nghĩa thứ hai', () => {
  assert.ok(!/function\s+setRunning\s*\(/.test(appSrc), 'app.js còn setRunning thứ hai');
  assert.match(wsSrc, /function setRunning\(b\)/);
  const body = wsSrc.slice(wsSrc.indexOf('function setRunning(b)'), wsSrc.indexOf('function progPaint'));
  assert.ok(!body.includes('[data-act]'), 'setRunning không được chặn [data-act]');
  assert.ok(!body.includes('[data-run-lock]'), 'setRunning không còn selector [data-run-lock] chết');
  assert.match(body, /wSendBtn/);
  const css = fs.readFileSync(path.join(root, 'web', 'css', 'app.css'), 'utf8');
  assert.ok(!css.includes('data-run-lock'), 'CSS còn rule data-run-lock chết');
});
