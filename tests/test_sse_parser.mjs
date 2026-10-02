// Test thuần SSE — nạp trực tiếp từ web/js/app.js (single-source, không VM/DOM).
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
          },
        };
      },
    },
  };
}

const plain = (v) => JSON.parse(JSON.stringify(v));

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
  assert.throws(() => parseSSEChunk('', raw, () => {}), /không phải JSON hợp lệ/);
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
  const res = await readSSE(resp, { onChunk: (j) => chunks.push(j) });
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
  const resp = mockResponse([raw], () => {
    lockedReleased = true;
  });
  await readSSE(resp, {});
  assert.equal(lockedReleased, true);
});

test('9. readSSE: giải phóng lock cả khi xảy ra lỗi parse JSON', async () => {
  let lockedReleased = false;
  const raw = 'event: chunk\ndata: {bad}\n\n';
  const resp = mockResponse([raw], () => {
    lockedReleased = true;
  });
  await assert.rejects(async () => readSSE(resp, {}));
  assert.equal(lockedReleased, true);
});

test('10. readSSE: ném lỗi nếu stream đóng bất thường khi chưa có done/error', async () => {
  const raw = 'event: chunk\ndata: {"text":"Dang do"}\n\n';
  const resp = mockResponse([raw]);
  await assert.rejects(async () => readSSE(resp, {}), /Luồng AI kết thúc mà không có sự kiện done hoặc error/);
});

test('11. readSSE (P0-5): giữ nguyên UTF-8 khi network chunk cắt giữa byte tiếng Việt/emoji', async () => {
  const text = 'Tiếng Việt ễ — 🎉';
  const payload = `event: chunk\ndata: ${JSON.stringify({ i: 1, n: 1, text })}\n\nevent: done\ndata: {"ok":true}\n\n`;
  const bytes = new TextEncoder().encode(payload);
  for (const cut of [1, 7, 13, 25, bytes.length - 10]) {
    const resp = mockResponse([bytes.slice(0, cut), bytes.slice(cut)]);
    const chunks = [];
    await readSSE(resp, { onChunk: (j) => chunks.push(j) });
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
