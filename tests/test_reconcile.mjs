// Đối chiếu sau khi mất sự kiện terminal: nạp hàm gốc từ workspace.js,
// mock global fetch theo từng kịch bản. Không DOM, không server thật.
// Chạy: node --test tests/test_reconcile.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { loadClassic } from './classic_loader.mjs';

const { reconcileAfterRun } = await loadClassic('web/js/workspace.js', ['reconcileAfterRun']);

function bufOf(n, texts) {
  const b = [];
  texts.forEach((t, i) => { b[i] = t; });
  b._total = n;
  return b;
}
const realFetch = globalThis.fetch;

test('setup: hàm nạp được từ single-source', () => {
  assert.equal(typeof reconcileAfterRun, 'function');
});

test('confirmed: buffer đủ chunk và đĩa khớp từng byte', async () => {
  globalThis.fetch = async () => ({ ok: true, json: async () => ({ content: 'A\n\nB' }) });
  try {
    assert.equal(await reconcileAfterRun('p', 'f.txt', bufOf(2, ['A', 'B'])), 'confirmed');
  } finally { globalThis.fetch = realFetch; }
});

test('stale: đĩa khác buffer (file cũ hoặc dở)', async () => {
  globalThis.fetch = async () => ({ ok: true, json: async () => ({ content: 'OLD' }) });
  try {
    assert.equal(await reconcileAfterRun('p', 'f.txt', bufOf(2, ['A', 'B'])), 'stale');
  } finally { globalThis.fetch = realFetch; }
});

test('stale: buffer thiếu chunk (không đủ cơ sở kết luận)', async () => {
  globalThis.fetch = async () => ({ ok: true, json: async () => ({ content: 'A\n\nB' }) });
  try {
    assert.equal(await reconcileAfterRun('p', 'f.txt', bufOf(2, ['A'])), 'stale');
  } finally { globalThis.fetch = realFetch; }
});

test('missing: đĩa 404', async () => {
  globalThis.fetch = async () => ({ ok: false, status: 404 });
  try {
    assert.equal(await reconcileAfterRun('p', 'f.txt', bufOf(1, ['A'])), 'missing');
  } finally { globalThis.fetch = realFetch; }
});

test('missing: GET lỗi mạng (không thêm nhiễu)', async () => {
  globalThis.fetch = async () => { throw new Error('down'); };
  try {
    assert.equal(await reconcileAfterRun('p', 'f.txt', bufOf(1, ['A'])), 'missing');
  } finally { globalThis.fetch = realFetch; }
});

test('missing: buffer rỗng thì không GET', async () => {
  let called = 0;
  globalThis.fetch = async () => { called++; return { ok: true, json: async () => ({}) }; };
  try {
    assert.equal(await reconcileAfterRun('p', 'f.txt', []), 'missing');
    assert.equal(called, 0);
  } finally { globalThis.fetch = realFetch; }
});
