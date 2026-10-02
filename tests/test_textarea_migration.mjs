// Gate Bước 2: textarea migration — kiểm tra tĩnh HTML/JS (không browser).
// Chạy: node --test tests/test_textarea_migration.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, '..');
const html = fs.readFileSync(path.join(root, 'web', 'index.html'), 'utf8');
const ws = fs.readFileSync(path.join(root, 'web', 'js', 'workspace.js'), 'utf8');
const init = fs.readFileSync(path.join(root, 'web', 'js', 'init.js'), 'utf8');
const diff = fs.readFileSync(path.join(root, 'web', 'js', 'diff.js'), 'utf8');
const preview = fs.readFileSync(path.join(root, 'web', 'js', 'preview.js'), 'utf8');
const fr = fs.readFileSync(path.join(root, 'web', 'js', 'findreplace.js'), 'utf8');

test('editor là textarea, không còn contenteditable', () => {
  assert.match(html, /<textarea[^>]*id="tSrc"[^>]*>/);
  assert.match(html, /<textarea[^>]*id="tOut"[^>]*>/);
  assert.ok(!html.includes('id="tSrc" contenteditable'), 'tSrc còn contenteditable');
  assert.ok(!html.includes('id="tOut" contenteditable'), 'tOut còn contenteditable');
});

test('workspace đọc/ghi pane qua .value (không .textContent cho tSrc/tOut)', () => {
  assert.ok(/\$\('tSrc'\)\.value|\$\('tOut'\)\.value|paneGet\('tSrc'\)|paneGet\('tOut'\)|paneSet\('tSrc'|paneSet\('tOut'/.test(ws), 'workspace chưa dùng .value/pane accessor');
  assert.ok(!/\$\('tSrc'\)\.textContent\s*=\s*s\.content/.test(ws), 'wsOpen còn gán textContent trực tiếp');
  assert.ok(!/\$\('tOut'\)\.textContent\s*=\s*r\.content/.test(ws), 'wsOpen còn gán textContent trực tiếp');
});

test('beforeunload dirty-check dùng .value', () => {
  assert.match(init, /beforeunload/);
  assert.ok(!/\$\(id\)&&\$\(id\)\.textContent!==_paneSaved/.test(init), 'init còn textContent dirty check');
});

test('diff/preview đọc pane qua .value', () => {
  assert.ok(/\.value/.test(diff), 'diff chưa dùng .value');
  assert.ok(/\.value \?\?/.test(diff), 'diff chưa ưu tiên .value với fallback');
  assert.ok(/\.value/.test(preview), 'preview chưa dùng .value');
  assert.ok(!/pane\.textContent \|\|/.test(preview), 'preview còn textContent làm nguồn chính');
});

test('find dialog: nút Tìm kiếm + tên nút rõ + danh sách vị trí', () => {
  const html = fs.readFileSync(path.join(root, 'web', 'index.html'), 'utf8');
  assert.ok(!html.includes('id="findDlg"'), 'còn dialog modal cũ (che màn hình)');
  assert.ok(html.includes('id="findPanel"'), 'thiếu panel fullwidth trên nhật ký');
  assert.ok(html.includes('onclick="fSearch()"'), 'thiếu nút Tìm kiếm cạnh ô từ khóa');
  assert.ok(html.includes('Tìm lên') && html.includes('Tìm xuống'), 'nút Trước/Tiếp chưa đổi tên rõ');
  assert.ok(html.includes('Thay thế'), 'nút Thay chưa đổi tên');
  assert.ok(html.includes('id="fHits"'), 'thiếu vùng danh sách vị trí');
  assert.ok(html.includes('id="findActions"'), '5 nút action chưa gom 1 dòng');
  assert.ok(html.includes('id="tSrcHl"') && html.includes('id="tOutHl"'), 'thiếu lớp nền highlight');
  assert.match(fr, /function toggleFindPanel\(/);
  assert.match(fr, /function fSearch\(\)/);
  assert.match(fr, /function fHitsRender\(\)/);
  assert.match(fr, /function hlRender\(/);
  assert.match(fr, /compositionstart/);
});

test('find/replace dùng setSelectionRange, không execCommand/mark trên textarea', () => {
  assert.match(fr, /setSelectionRange/);
  assert.ok(!/execCommand\('insertText'/.test(fr) || /textarea/i.test(fr), 'findreplace còn execCommand cũ');
  assert.ok(!/pane\.innerHTML=html/.test(fr), 'findreplace còn innerHTML highlight trên pane');
});

test('paste plain-text giữ undo qua execCommand (setRangeText đã thử: Chrome không hoàn tác)', () => {
  assert.match(ws, /execCommand\('insertText'/);
  assert.ok(!/el\.value\s*=\s*el\.value\.slice/.test(ws), 'paste còn gán value trực tiếp (mất undo)');
});
