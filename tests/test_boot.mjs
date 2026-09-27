// Smoke-test boot-path trình duyệt: nạp JS theo đúng thứ tự index.html với stub DOM,
// rồi chạy listProjects() với response API mẫu.
// Bắt lỗi runtime (ReferenceError/TypeError lúc tải hoặc boot) mà node --check không thấy.
// Vụ việc: edit xóa nhầm `function esc` → quản lý dự án trắng trơn sau restart (P0).
// Chạy: node tests/test_boot.mjs (stdlib node, không framework).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = path.dirname(fileURLToPath(import.meta.url));
const ORDER = ['app.js', 'projects.js', 'batch.js', 'workspace.js', 'filetools.js', 'preview.js',
    'diff.js', 'docs.js', 'findreplace.js', 'prompts.js', 'tools.js',
    'settings.js', 'history.js', 'init.js'];

function makeEl(id) {
    return {
        _id: id, innerHTML: '', textContent: '', value: '', title: '',
        checked: false, indeterminate: false, disabled: false,
        className: '', style: {}, dataset: {}, options: [],
        classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
        addEventListener() {}, removeEventListener() {},
        appendChild(c) { return c; }, removeChild(c) { return c; },
        querySelector: () => makeEl(id + '>q'), querySelectorAll: () => [],
        closest: () => null, click() {}, showModal() {}, close() {},
        scrollIntoView() {},
    };
}
const els = {};
const store = {};
const ctx = {
    console, setTimeout: () => 0, clearTimeout() {}, setInterval: () => 0,
    clearInterval() {}, URL, Blob,
    addEventListener() {}, removeEventListener() {},
    localStorage: {
        getItem: k => (k in store ? store[k] : null),
        setItem: (k, v) => { store[k] = String(v); },
        removeItem: k => { delete store[k]; },
    },
    document: {
        addEventListener() {}, removeEventListener() {},
        getElementById: id => (els[id] || (els[id] = makeEl(id))),
        querySelector: () => makeEl('q'),
        querySelectorAll: () => [],
        createElement: tag => makeEl('new<' + tag + '>'),
        createRange: () => ({ selectNodeContents() {} }),
        head: makeEl('head'), body: makeEl('body'),
        execCommand: () => true,
    },
    getSelection: () => ({ removeAllRanges() {}, addRange() {} }),
    navigator: { clipboard: { writeText: () => Promise.resolve() } },
    location: { reload() {} },
    fetch: async url => {
        const u = String(url);
        if (u.endsWith('/api/projects')) {
            return { ok: true, json: async () => ({ projects: [
                { slug: 'bi_mat', title: 'Bi Mat', sources: 1, results: 1, done: 1 },
                { slug: 'tam-quoc', title: 'Tam Quoc', sources: 30, results: 40, done: 29 },
            ] }) };
        }
        if (u.endsWith('/api/settings')) {
            return { ok: true, json: async () => ({ max_chunk_chars: 16000,
                api_delay_seconds: 2, timeout_seconds: 90,
                thinking_levels: ['OFF', 'LOW', 'MEDIUM', 'HIGH'],
                default_prompt: 'default_translation.txt' }) };
        }
        if (u.endsWith('/api/health')) {
            return { ok: true, json: async () => ({ version: 't', started_at: '2026-01-01T00:00:00' }) };
        }
        if (u.endsWith('/api/settings/providers')) {
            return { ok: true, json: async () => ({ providers: [] }) };
        }
        if (u.endsWith('/api/plugins')) {
            return { ok: true, json: async () => ({ plugins: [] }) };
        }
        if (u.endsWith('/api/prompts')) {
            return { ok: true, json: async () => ({ prompts: ['default_translation.txt'] }) };
        }
        return { ok: true, json: async () => ({}) };
    },
};
ctx.window = ctx;
ctx.globalThis = ctx;
vm.createContext(ctx);
for (const f of ORDER) {
    vm.runInContext(fs.readFileSync(path.join(here, '..', 'web', 'js', f), 'utf8'), ctx, { filename: f });
}
const g = name => vm.runInContext(`typeof ${name}`, ctx);
assert.equal(g('esc'), 'function'); // helper escape dùng chung, từng bị xóa nhầm
assert.equal(g('listProjects'), 'function');
assert.equal(g('setProject'), 'function'); // nav 1-project
assert.equal(g('renderFileRows'), 'function');
assert.equal(g('bootProject'), 'function'); // F5/restart: retry khi server chưa lên
assert.equal(g('mergeGo'), 'function'); // khối công cụ file cạnh Gửi AI
assert.equal(g('epubOpen'), 'function');
await vm.runInContext(`listProjects().then(() => {
    if (!$('pCards').innerHTML.includes('tam-quoc')) throw new Error('cards trống');
    if ($('wProjName').textContent !== 'Chưa chọn dự án') throw new Error('nhãn project sai mặc định');
    if (typeof goWS !== 'function') throw new Error('thiếu goWS');
    if (typeof projTitle !== 'function') throw new Error('thiếu projTitle');
    if (projTitle('tam-quoc') !== 'Tam Quoc') throw new Error('nhãn phải hiện tên sách, không hiện slug');
})`, ctx);

console.log('boot smoke: OK (14 file tải được, listProjects render đủ 2 project)');
