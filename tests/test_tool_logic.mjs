// Logic thuần trang Công cụ: chặn files rỗng + lọc selection stale.
// Chạy: node tests/test_tool_logic.mjs (stdlib node, không framework).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = path.dirname(fileURLToPath(import.meta.url));
const ctx = { document: { getElementById: () => null } }; // factory tạo ở top-level cần document stub
vm.createContext(ctx);
vm.runInContext( // toolPruneSel sống trong batch.js (factory dùng chung)
    fs.readFileSync(path.join(here, '..', 'web', 'js', 'batch.js'), 'utf8'), ctx);
vm.runInContext(
    fs.readFileSync(path.join(here, '..', 'web', 'js', 'tools.js'), 'utf8'), ctx);
const { toolNeedsFiles, toolPruneSel } = ctx;
assert.equal(typeof toolNeedsFiles, 'function');
assert.equal(typeof toolPruneSel, 'function');

assert.equal(toolNeedsFiles({ requires_files: true }, []), true);  // split rỗng → chặn
assert.equal(toolNeedsFiles({ requires_files: true }, null), true);
assert.equal(toolNeedsFiles({ requires_files: true }, ['a.md']), false);
assert.equal(toolNeedsFiles({}, []), false);  // epub rỗng = cả results/, cho qua
assert.equal(toolNeedsFiles(null, []), false);
assert.deepEqual(toolPruneSel(['a.md', 'xoa.md'], ['a.md', 'b.md']), ['a.md']);
assert.deepEqual(toolPruneSel([], ['a.md']), []);
assert.deepEqual(toolPruneSel(['a.md'], []), []);  // refresh trống → sạch selection

console.log('tool logic: 8/8 OK');
