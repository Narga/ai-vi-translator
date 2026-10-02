// Nạp hàm thuần từ file classic (browser truth) để test trực tiếp, không VM/DOM.
// Single-source: web/js/*.js là nguồn duy nhất; không mirror, không build.
// Chạy: import { loadClassic } from './classic_loader.mjs'
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, '..');

// Mini-lexer: cắt `function NAME(...) {...}` cân bằng, hiểu string/comment/
// template-${} và regex-literal. Đủ cho các hàm thuần self-contained.
function extractOne(src, name) {
  const head = `function ${name}(`;
  let start = src.indexOf(head);
  if (start < 0) throw new Error(`không thấy ${head}`);
  if (/async\s+$/.test(src.slice(0, start))) start = src.slice(0, start).match(/async\s*$/).index;
  let i = src.indexOf('{', start);
  if (i < 0) throw new Error(`không thấy thân ${name}`);
  let depth = 0;
  let state = 'code'; // code | line | block | sq | dq | tpl
  const tplStack = [];
  const retStack = [];
  for (; i < src.length; i++) {
    const c = src[i];
    const n = src[i + 1];
    if (state === 'line') {
      if (c === '\n') state = retStack.pop() || 'code';
      continue;
    }
    if (state === 'block') {
      if (c === '*' && n === '/') { state = retStack.pop() || 'code'; i++; }
      continue;
    }
    if (state === 'sq') {
      if (c === '\\') i++;
      else if (c === "'") state = retStack.pop() || 'code';
      continue;
    }
    if (state === 'dq') {
      if (c === '\\') i++;
      else if (c === '"') state = retStack.pop() || 'code';
      continue;
    }
    if (state === 'tpl') {
      if (c === '\\') { i++; continue; }
      if (c === '`') { tplStack.pop(); state = 'code'; continue; }
      if (c === '$' && n === '{') { tplStack.push({ t: 'expr', d: depth }); state = 'code'; i++; continue; }
      continue;
    }
    // state === 'code'
    if (c === '/' && n === '/') { retStack.push(state); state = 'line'; i++; continue; }
    if (c === '/' && n === '*') { retStack.push(state); state = 'block'; i++; continue; }
    if (c === "'") { retStack.push(state); state = 'sq'; continue; }
    if (c === '"') { retStack.push(state); state = 'dq'; continue; }
    if (c === '`') { tplStack.push({ t: 'tpl' }); state = 'tpl'; continue; }
    if (c === '/') {
      // regex-literal heuristic: sau (,=:[!&|?{};, return/typeof/case/new...
      const before = src.slice(0, i).replace(/\s+$/, '');
      if (/[(,=:[!&|?{};]$/.test(before) || /(return|typeof|case|new|in|of|do|else)$/.test(before)) {
        i++;
        let cls = false;
        for (; i < src.length; i++) {
          const d = src[i];
          if (d === '\\') { i++; continue; }
          if (d === '[') cls = true;
          else if (d === ']') cls = false;
          else if (d === '/' && !cls) break;
          else if (d === '\n') throw new Error(`regex không đóng trong ${name}`);
        }
        continue;
      }
      continue; // division: bỏ qua
    }
    if (c === '{') { depth++; continue; }
    if (c === '}') {
      const top = tplStack[tplStack.length - 1];
      if (top && top.t === 'expr' && depth === top.d) {
        tplStack.pop();
        state = 'tpl';
        continue;
      }
      depth--;
      if (depth === 0 && !top) return src.slice(start, i + 1);
      continue;
    }
  }
  throw new Error(`không cân bằng ngoặc trong ${name}`);
}

export async function loadClassic(relPath, names) {
  const src = fs.readFileSync(path.join(root, relPath), 'utf8');
  const parts = names.map((n) => extractOne(src, n));
  const body = `${parts.join('\n\n')}\nreturn { ${names.join(', ')} };`;
  const Ctor = names.some((n) => new RegExp(`\\basync\\s+function\\s+${n}\\b`).test(src))
    ? Object.getPrototypeOf(async function () {}).constructor
    : Function;
  return new Ctor(body)();
}
