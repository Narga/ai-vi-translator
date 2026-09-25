// Shift-click chọn dãy file — hàm thuần dùng chung mọi file-list.
// Chạy: node tests/test_sel_range.mjs (stdlib node, không framework).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = path.dirname(fileURLToPath(import.meta.url));
const ctx = {};
vm.createContext(ctx);
vm.runInContext(
    fs.readFileSync(path.join(here, '..', 'web', 'js', 'batch.js'), 'utf8'), ctx);
const t = ctx.selRange;
assert.equal(typeof t, 'function');
const t2 = ctx.fileListTog;
assert.equal(typeof t2, 'function');
const r = (...a) => [...t(...a)]; // trải về realm ngoài (vm array ≠ host array với deepStrictEqual)

const names = ['a.txt', 'b.txt', 'c.txt', 'd.txt'];
assert.deepEqual(r(names, 'a.txt', 'c.txt'), ['a.txt', 'b.txt', 'c.txt']); // xuôi
assert.deepEqual(r(names, 'c.txt', 'a.txt'), ['a.txt', 'b.txt', 'c.txt']); // ngược
assert.deepEqual(r(names, 'b.txt', 'b.txt'), ['b.txt']); // cùng file
assert.deepEqual(r(names, 'xoa.txt', 'c.txt'), ['c.txt']); // neo lạ → chỉ clicked
assert.deepEqual(r(names, null, 'b.txt'), ['b.txt']); // chưa có neo → chỉ clicked

let sel = new Set(); // toggle thường: thêm + neo = file vừa click
assert.equal(t2(sel, names, null, 'b.txt', true, null), 'b.txt');
assert.deepEqual([...sel].sort(), ['b.txt']);
sel = new Set(); // Shift-range: chọn cả dãy, giữ neo cũ để nối dãy
assert.equal(t2(sel, names, 'a.txt', 'c.txt', true, { shiftKey: true }), 'a.txt');
assert.deepEqual([...sel].sort(), ['a.txt', 'b.txt', 'c.txt']);
sel = new Set(['a.txt', 'b.txt', 'c.txt', 'd.txt']); // Shift-bỏ tick: gỡ cả dãy
t2(sel, names, 'a.txt', 'b.txt', false, { shiftKey: true });
assert.deepEqual([...sel].sort(), ['c.txt', 'd.txt']);
sel = new Set(); // Shift nhưng chưa có neo → chọn đơn
assert.equal(t2(sel, names, null, 'c.txt', true, { shiftKey: true }), 'c.txt');
assert.deepEqual([...sel].sort(), ['c.txt']);

console.log('sel range: 9/9 OK');