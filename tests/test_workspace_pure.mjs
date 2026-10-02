// Test thuần Document List — nạp trực tiếp từ web/js/batch.js (single-source).
// Chạy: node --test tests/test_workspace_pure.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { loadClassic } from './classic_loader.mjs';

const { pairDocuments, filterDocuments, selectedSources, selectedResults, toolPruneSel } =
  await loadClassic('web/js/batch.js', ['pairDocuments', 'filterDocuments', 'selectedSources', 'selectedResults', 'toolPruneSel']);

test('1. pairDocuments: ghép cặp file cùng tên thành trạng thái both', () => {
  const pairs = pairDocuments(['01.txt', '02.txt'], ['01.txt', '02.txt']);
  assert.equal(pairs.length, 2);
  assert.equal(pairs[0].name, '01.txt');
  assert.equal(pairs[0].status, 'both');
  assert.equal(pairs[1].status, 'both');
});

test('2. pairDocuments: nhận diện file chỉ có nguồn (source_only)', () => {
  const pairs = pairDocuments(['01.txt', '02.txt'], ['01.txt']);
  assert.equal(pairs.length, 2);
  assert.equal(pairs[1].name, '02.txt');
  assert.equal(pairs[1].status, 'source_only');
  assert.equal(pairs[1].hasSource, true);
  assert.equal(pairs[1].hasResult, false);
});

test('3. pairDocuments: nhận diện file chỉ có kết quả (result_only)', () => {
  const pairs = pairDocuments(['01.txt'], ['01.txt', '03.txt']);
  assert.equal(pairs.length, 2);
  assert.equal(pairs[1].name, '03.txt');
  assert.equal(pairs[1].status, 'result_only');
  assert.equal(pairs[1].hasSource, false);
  assert.equal(pairs[1].hasResult, true);
});

test('4. pairDocuments: sắp xếp tự nhiên theo thứ tự số (natural sort)', () => {
  const pairs = pairDocuments(['ch10.md', 'ch2.md', 'ch1.md'], []);
  assert.deepEqual(
    pairs.map((p) => p.name),
    ['ch1.md', 'ch2.md', 'ch10.md'],
  );
});

test('5. filterDocuments: lọc theo từ khóa tìm kiếm không phân biệt hoa thường', () => {
  const pairs = pairDocuments(['Hoi_1.md', 'Hoi_2.md', 'Vi_du.md'], []);
  const filtered = filterDocuments(pairs, 'hoi', 'all');
  assert.deepEqual(
    filtered.map((p) => p.name),
    ['Hoi_1.md', 'Hoi_2.md'],
  );
});

test('6. filterDocuments: lọc chế độ translated chỉ lấy file đã có kết quả', () => {
  const pairs = pairDocuments(['a.md', 'b.md'], ['b.md']);
  const filtered = filterDocuments(pairs, '', 'translated');
  assert.deepEqual(
    filtered.map((p) => p.name),
    ['b.md'],
  );
});

test('7. filterDocuments: lọc chế độ untranslated chỉ lấy file chưa có kết quả', () => {
  const pairs = pairDocuments(['a.md', 'b.md'], ['b.md']);
  const filtered = filterDocuments(pairs, '', 'untranslated');
  assert.deepEqual(
    filtered.map((p) => p.name),
    ['a.md'],
  );
});

test('8. selectedSources: chỉ trích xuất các file có nguồn trong tập đã chọn', () => {
  const pairs = pairDocuments(['ch1.md'], ['ch1.md', 'ch2.md']);
  const selSet = new Set(['ch1.md', 'ch2.md']);
  assert.deepEqual(selectedSources(pairs, selSet), ['ch1.md']);
});

test('9. selectedResults: chỉ trích xuất các file có kết quả trong tập đã chọn', () => {
  const pairs = pairDocuments(['ch1.md', 'ch3.md'], ['ch1.md']);
  const selSet = new Set(['ch1.md', 'ch3.md']);
  assert.deepEqual(selectedResults(pairs, selSet), ['ch1.md']);
});

test('10. toolPruneSel: loại bỏ các file không còn tồn tại khỏi selection', () => {
  const pruned = toolPruneSel(['a.txt', 'b.txt', 'deleted.txt'], ['a.txt', 'b.txt', 'c.txt']);
  assert.deepEqual(pruned, ['a.txt', 'b.txt']);
});
