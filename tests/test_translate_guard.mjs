// Gate Bước 5: run guard — kiểm tra tĩnh workspace.js (không DOM, không network).
// Chạy: node --test tests/test_translate_guard.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const ws = fs.readFileSync(path.join(here, '..', 'web', 'js', 'workspace.js'), 'utf8');
const app = fs.readFileSync(path.join(here, '..', 'web', 'js', 'app.js'), 'utf8');

test('click kép chỉ tạo một phiên (khóa preparing đồng bộ)', () => {
  assert.match(ws, /_runState\s*=\s*['"]preparing['"]/);
  assert.match(ws, /rejectWhileRunning\(\)/);
  // Khóa phải đặt trước await đầu tiên trong translateActiveDocument.
  const body = ws.slice(ws.indexOf('async function translateActiveDocument'));
  assert.ok(body.indexOf("_runState = 'preparing'") < body.indexOf('await'), 'khóa sau await');
});

test('source dirty được save internal trong preparing', () => {
  assert.match(ws, /sourceDirty\(\)/);
  assert.match(ws, /saveSide\('tSrc',\s*'sources',\s*\{\s*internalRun:\s*true\s*\}\)/);
});

test('result dirty có đủ ba nhánh Save/Discard/Cancel', () => {
  assert.match(ws, /resultDirty\(\)/);
  assert.match(ws, /askDirty\(/);
  assert.match(ws, /choice\s*===\s*['"]cancel['"]/);
  assert.match(ws, /choice\s*===\s*['"]save['"]/);
});

test('saveSide bị chặn khi running nhưng cho phép internalRun khi preparing', () => {
  assert.match(ws, /async function saveSide\(.*internalRun/);
  assert.match(ws, /internalRun/);
});

test('cancel phân biệt với lỗi provider và không ghi output dở', () => {
  assert.match(ws, /AbortController/);
  assert.match(ws, /_runAbort/);
  assert.match(ws, /Đã hủy/);
  assert.match(ws, /cancelled/);
  // Không xóa tOut khi nhận chunk đầu — gom buffer, swap sau done.
  assert.match(ws, /runChunks/);
  assert.ok(!/receivedAnyChunk[\s\S]{0,200}tOut\.value\s*=\s*['"]{2}/.test(ws), 'vẫn xóa tOut ở chunk đầu');
});

test('đối chiếu đĩa sau khi mất sự kiện terminal (không thêm API)', () => {
  assert.match(ws, /async function reconcileAfterRun\(runProject,runFile,buf\)/);
  // Chỉ dùng endpoint GET file có sẵn.
  assert.match(ws, /\/file\?filename=.*&side=results/);
  assert.ok(!/api\/translate\/(state|status|receipt)/.test(ws), 'thêm endpoint mới');
  // Ba trạng thái đủ.
  assert.match(ws, /'confirmed'/);
  assert.match(ws, /'stale'/);
  assert.match(ws, /'missing'/);
  // Buffer đủ chunk mới dám confirm (dựa _total từng chunk).
  assert.match(ws, /runChunks\._total=j\.n/);
  assert.match(ws, /textsB\._total=j\.n/);
  // Đấu nối: luồng đơn (onError + catch) và bulk (resB.error + catch file hiện tại).
  assert.match(ws, /finishRunError\(runProject,runFile,runChunks/);
  assert.match(ws, /reconcileAfterRun\(p,f,textsB\)/);
  assert.match(ws, /reconcileAfterRun\(p,curF,curTexts/);
  // reloadResult sửa bug _wsDoc (tabs dùng _wsSrc/_wsRes), nút nạp lại cho trường hợp stale.
  assert.ok(!/_wsDoc/.test(ws), 'còn _wsDoc ma');
  assert.match(ws, /function showReloadButton\(/);
});

test('readSSE giữ nguyên payload error (không rút gọn mất cancelled)', () => {
  assert.ok(!/return\s*\{\s*error\s*:\s*j\.error\s*\}/.test(app), 'app.js rút gọn error');
  assert.match(app, /terminal\s*=\s*\{\s*error:\s*j\s*\}/);
});
