# 29. Báo cáo gộp file-list + chuyển Công cụ sang nút/Dialog

> Ngày: 2026-09-22. Nguồn: phân tích của người dùng + đối chiếu mã nguồn.
> Quyết định: giữ **1 danh sách file duy nhất tại Biên dịch** (`#wFilesWrap` là SSOT),
> mỗi tính năng là 1 nút + `<dialog>` (mẫu `sendDlg`/`rnDlg`/`delDlg`).
> Plugin backend (`plugins/`) **để yên**, chỉ xóa frontend `#v-tools` sau khi 4 nút xong.

## 1. Hiện trạng (root cause)

- 2 DOM song song: `#wFileList` (`web/js/workspace.js:12` `_wsList`) vs `#toolFileList`
  (`web/js/tools.js:138` `_toolList`). Logic render đã chung
  (`web/js/batch.js:29` `createFileList`), nhưng vẫn 2 hàm nạp (`listFiles` /
  `loadToolFiles`), 2 biến tab (`_wsTab` / `_toolTab`).
- Selection chung `_selStore` (`web/js/app.js:6`) chỉ lưu tên file, không lưu
  `sources|results` → phải vá bằng `toolPruneSel`, `syncSideFields`,
  hiển thị `(N ẩn bởi filter/tab khác)`.
- Luồng UX đứt gãy: Biên dịch → Công cụ → tìm card → chạy → quay về Biên dịch.
- Trang Công cụ là engine generic (`renderToolField`, `per_file` loop) — thêm 1
  loại field là ảnh hưởng cả dàn. 4 nghiệp vụ thực tế chỉ cần form cố định:
  merge / split / convert / epub.

## 2. Vì sao không tách File Explorer riêng

- Dual-pane Biên dịch cần list ở cột trái để đổi file không mất ngữ cảnh.
  Tách ra trang riêng = thêm 1 lần nhảy trang mỗi lần đổi file.
- Giữ list ở cả 2 nơi = vẫn 2 mã nguồn (vấn đề gốc còn nguyên).
- Sidebar cây thư mục toàn app = phình CSS, mất diện tích ở Cấu hình/Prompt/
  Nhật ký, ngược manifesto tối giản (`docs/00_PROJECT_MANIFESTO.md`).

## 3. Phương án chốt (Hướng B)

- `#wFilesWrap` là SSOT. Xóa `_toolList`, `loadToolFiles`, `toolTab`,
  `#toolFileList`, view `#v-tools` (sau cùng).
- Thêm 4 nút vào hàng tiêu đề Tập tin (cạnh `fltToggle`/`wsRenameSel`/`wsDelSel`):
  `Ghép` → `mergeDlg`, `Chia` → `splitDlg`, `Đổi dạng` → `convertDlg`,
  `EPUB` → confirm trực tiếp (không dialog nhập liệu).
- Ràng buộc hygiene: **cấm emoji màu** trong HTML/JS
  (`tests/test_frontend_hygiene.py::test_sidebar_svg_no_color_emoji` quét toàn app).
  Dùng chữ gọn hoặc SVG `stroke="currentColor"` như sidebar hiện tại.
- Backend giữ nguyên: `POST /api/plugins/{id}/{action}` (`main.py:693`),
  ctx đã enrich `project_title/project_author` từ DB (`main.py:707-715`),
  epub fallback `payload → ctx → slug` (`plugins/epub.py:124-125`).

## 4. EPUB không tùy chọn (theo yêu cầu)

- Frontend **không gửi** `title/author` → backend tự lấy tên dự án + tác giả.
- Frontend **luôn gửi** `files[]` = selection hiện tại ∩ `results/`.
  Không còn nhánh "trống = cả results/" ở UI (nhánh đó vẫn nằm trong backend
  cho an toàn, nhưng UI không bao giờ gọi trống: rỗng → toast).
- Nếu `_wsTab === 'sources'`: lọc giao với `_lists.results`; rỗng → toast
  "Chuyển tab Kết quả / chọn file kết quả trước", không tự nhảy tab.

## 5. Chống trùng mã (1 helper dùng chung, mở rộng được)

- 1 file mới `web/js/filetools.js`: `ftSel()`, `ftPost()`, `ftAfter()`.
  4 tính năng chỉ khác: tên dialog + body JSON. Không copy vòng lặp fetch/log.
- Mỗi dialog là HTML tĩnh trong `index.html` (dễ test dangling-ID),
  JS chỉ thu giá trị + gọi `ftPost`. Thêm plugin mới = thêm 1 dialog + ~15 dòng.
- Xóa `per_file` loop ở UI mới: gửi **1 POST gộp** (backend đã lặp trong
  `convert.py:20`, `splitmerge.py:8/51`). Bớt log tiến trình từng file,
  đổi lại gọn ~60 dòng. Nếu cần progress từng file sau này, thêm lại ở
  `ftPost` một chỗ duy nhất.

## 6. Kế hoạch lần lượt (plugin để yên, xóa sau cùng)

1. **Bước 0 — hạ tầng chung**: thêm `web/js/filetools.js` + 4 `<dialog>` rỗng +
   4 nút header. Chưa xóa gì cũ. Chạy `pytest tests/test_frontend_hygiene.py -q`.
2. **Bước 1 — Ghép (mẫu)**: đấu `mergeDlg` vào `POST splitmerge/merge`.
3. **Bước 2 — Chia**: đấu `splitDlg` (`max_chars` prefill từ `#sMax`).
4. **Bước 3 — Chuyển đổi**: đấu `convertDlg` (`target` + `delete_source`).
5. **Bước 4 — EPUB**: nút confirm trực tiếp, không dialog.
6. **Bước 5 — dọn**: xóa `#v-tools`, sidebar `data-v="tools"`, `_toolList` và
   `loadToolFiles/loadToolPanel` trong `tools.js`/`init.js:8`; viết lại
   `test_tools_wiring_and_safety` + `test_shift_select_shared_helper` theo UI mới.
   Lúc này mới đụng tới plugin config/docs.

## 7. Mã mẫu để review (chưa đấu vào source)

### 7.1 HTML — 4 nút + 3 dialog (EPUB không cần dialog)

```html
<!-- đặt trong #wFilesWrap, cùng hàng fltToggle / wsRenameSel / wsDelSel -->
<button class="btn" onclick="mergeOpen()" title="Ghép các file đã chọn thành một file">Ghép</button>
<button class="btn" onclick="splitOpen()" title="Chia file đã chọn theo số ký tự">Chia</button>
<button class="btn" onclick="convertOpen()" title="Đổi định dạng txt/md/html">Đổi dạng</button>
<button class="btn" onclick="epubBuild()" title="Gom file kết quả đã chọn thành .epub (tên + tác giả tự lấy theo dự án)">EPUB</button>

<dialog id="mergeDlg" aria-labelledby="mergeTitle">
  <h3 id="mergeTitle">Ghép file — <span id="mergeCount"></span></h3>
  <p id="mergeInfo" class="f7"></p>
  <label>Thứ tự
    <select id="mergeOrder">
      <option value="select">Thứ tự đã chọn</option>
      <option value="name">Tên A–Z</option>
    </select>
  </label>
  <label>Tên file ghép <input id="mergeName" size="30"></label>
  <div class="row"><button class="btn" onclick="mergeDlg.close()">Hủy bỏ</button>
  <button class="btn pri" onclick="mergeGo()">Ghép</button></div>
</dialog>

<dialog id="splitDlg" aria-labelledby="splitTitle">
  <h3 id="splitTitle">Chia file — <span id="splitCount"></span></h3>
  <p id="splitInfo" class="f7"></p>
  <label>Ký tự/phần <input id="splitMax" inputmode="numeric"></label>
  <div class="row"><button class="btn" onclick="splitDlg.close()">Hủy bỏ</button>
  <button class="btn pri" onclick="splitGo()">Chia</button></div>
</dialog>

<dialog id="convertDlg" aria-labelledby="convertTitle">
  <h3 id="convertTitle">Đổi định dạng — <span id="convertCount"></span></h3>
  <p id="convertInfo" class="f7"></p>
  <label>Sang
    <select id="convertTarget">
      <option value="txt">TXT</option>
      <option value="md">Markdown</option>
      <option value="html">HTML</option>
    </select>
  </label>
  <label><input type="checkbox" id="convertWipe"> Xóa file gốc</label>
  <div class="row"><button class="btn" onclick="convertDlg.close()">Hủy bỏ</button>
  <button class="btn pri" onclick="convertGo()">Chuyển đổi</button></div>
</dialog>
```

### 7.2 JS chung — `web/js/filetools.js` (tái dùng cả 4 nút)

```js
// Helper chung cho 4 nút file-tools. Không copy fetch/log ra từng tính năng.
function ftSel() {
  const files = wsSel(); // SSOT duy nhất từ _wsList
  return { files, side: _wsTab };
}
async function ftPost(pid, act, body) {
  const r = await fetch(`/api/plugins/${encodeURIComponent(pid)}/${encodeURIComponent(act)}`,
    { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(J);
  return r;
}
// Sau mỗi action: 1 dòng log terminal + toast + refresh list tại chỗ.
function ftAfter(msg, isErr) {
  tlog(msg, isErr ? 'err' : 'ok');
  toast(msg, isErr);
  listFiles();
}
```

### 7.3 Ghép — mẫu cho 3 dialog còn lại

```js
function mergeOpen() {
  const { files } = ftSel();
  if (files.length < 2) { toast('Chọn ít nhất 2 file để ghép.', true); return; }
  $('mergeCount').textContent = `${files.length} file`;
  $('mergeInfo').textContent = files.join(', ');
  const f0 = files[0], dot = f0.lastIndexOf('.');
  $('mergeName').value = (dot > 0 ? f0.slice(0, dot) : f0) + '_gop' + (dot > 0 ? f0.slice(dot) : '.txt');
  mergeDlg.showModal();
}
async function mergeGo() {
  const { files, side } = ftSel();
  mergeDlg.close();
  try {
    const r = await ftPost('splitmerge', 'merge',
      { project: wsProj(), files, side, order: $('mergeOrder').value, name: $('mergeName').value.trim() });
    ftAfter(`Đã ghép ${r.parts} file → ${r.merged}.`);
  } catch (e) { ftAfter(`Ghép lỗi: ${e.message}`, true); }
}
```

### 7.4 Chia

```js
function splitOpen() {
  const { files } = ftSel();
  if (!files.length) { toast('Chọn file trước khi chia.', true); return; }
  $('splitCount').textContent = `${files.length} file`;
  $('splitInfo').textContent = files.join(', ');
  if (!$('splitMax').value) $('splitMax').value = ($('sMax') && $('sMax').value) || 16000;
  splitDlg.showModal();
}
async function splitGo() {
  const { files, side } = ftSel();
  const max_chars = parseInt($('splitMax').value, 10);
  splitDlg.close();
  try {
    const r = await ftPost('splitmerge', 'split', { project: wsProj(), files, side, max_chars });
    const nErr = Object.keys(r.errors || {}).length;
    ftAfter(`Chia xong ${r.split.length} file${r.skipped.length ? `, bỏ qua ${r.skipped.length}` : ''}.`, nErr > 0);
  } catch (e) { ftAfter(`Chia lỗi: ${e.message}`, true); }
}
```

### 7.5 Chuyển đổi

```js
function convertOpen() {
  const { files } = ftSel();
  if (!files.length) { toast('Chọn file trước khi chuyển đổi.', true); return; }
  $('convertCount').textContent = `${files.length} file`;
  $('convertInfo').textContent = files.join(', ');
  convertDlg.showModal();
}
async function convertGo() {
  const { files, side } = ftSel();
  const body = { project: wsProj(), files, side,
    target: $('convertTarget').value, delete_source: $('convertWipe').checked };
  convertDlg.close();
  try {
    const r = await ftPost('convert', 'convert', body);
    const nErr = Object.keys(r.errors || {}).length;
    ftAfter(`Chuyển xong ${r.converted.length} file.`, nErr > 0);
  } catch (e) { ftAfter(`Chuyển đổi lỗi: ${e.message}`, true); }
}
```

### 7.6 EPUB — không dialog, không gửi title/author

```js
async function epubBuild() {
  // EPUB luôn lấy từ results/; giao selection với results để không dính file nguồn.
  const sel = new Set(wsSel());
  const files = _lists.results.filter(f => sel.has(f));
  if (!files.length) { toast('Chọn ít nhất 1 file ở tab Kết quả để đóng EPUB.', true); return; }
  if (!confirm(`Đóng EPUB từ ${files.length} file đã chọn?\nTên sách + tác giả tự lấy theo dự án.`)) return;
  try {
    // Không gửi title/author: backend tự lấy từ DB dự án (main.py enrich ctx),
    // thiếu thì fallback slug (plugins/epub.py). Không còn chế độ "trống = cả results/".
    const r = await ftPost('epub', 'build', { project: wsProj(), files });
    const a = document.createElement('a');
    a.href = `/api/plugins/epub/download?project=${encodeURIComponent(wsProj())}&file=${encodeURIComponent(r.path.split('/').pop())}`;
    a.textContent = 'Tải ' + r.path.split('/').pop() + ` (${r.chapters} chương)`;
    a.className = 'btn pri';
    tlog(`EPUB xong: ${r.path} (${r.chapters} chương).`, 'ok');
    toast(`EPUB xong (${r.chapters} chương) — bấm để tải.`);
    a.onclick = () => setTimeout(listFiles, 1000);
    $('wBulkMsg').innerHTML = '';
    $('wBulkMsg').appendChild(a);
    listFiles();
  } catch (e) { ftAfter(`EPUB lỗi: ${e.message}`, true); }
}
```

## 8. Kiểm thử sau từng bước

- `python -m pytest tests/test_frontend_hygiene.py -q` (ID dialog mới phải tồn tại,
  không emoji màu, không `innerHTML` với chuỗi động).
- `python -m pytest tests/test_plugin_routes.py tests/test_plugins.py -q`
  (backend không đổi, phải xanh suốt quá trình).
- Tay: merge/split/convert ở cả 2 tab; EPUB ở tab Kết quả; xóa/xếp chồng tên
  (`unique_name` đã lo); F5 giữa chừng không mất selection ngoài ý muốn.
- Bước 5 mới sửa `tests/test_frontend_hygiene.py` (xóa assert `#v-tools`,
  `_toolList`) — không sửa sớm để test cũ giữ vai trò khóa chống vỡ UI cũ.

## 9. Phản hồi review (4 điểm) + điều chỉnh khi triển khai

### A. Vỡ layout cột Tập tin (`#wFilesWrap` 260px)

Đúng: `.hrow` hiện đã có 3 icon + chữ "Tập tin"; nhét thêm 4 nút text
(7 nút tổng) sẽ tràn. Chốt: **4 nút mới là `icon-btn` SVG đơn sắc**
(`stroke="currentColor"`, cùng họ icon sidebar), đặt ở **hàng riêng**
`#wFileTools` ngay dưới `.hrow` thay vì chen vào `.acts`. Mỗi nút có
`title` tiếng Việt (tooltip thay cho nhãn text). Vừa tránh overflow 260px,
vừa tuân thủ luật cấm emoji màu của `test_sidebar_svg_no_color_emoji`.

### B. Convert tick "Xóa file gốc" làm editor mồ côi

Đúng: file trên đĩa mất nhưng `_wsSrc`/`_wsRes` còn giữ tên cũ.
Chốt: trong `convertGo()`, sau khi có `r.deleted`, chạy đúng logic
`wsDelOne()` — gỡ tên khỏi `selEnsure()`, `_wsSrc`/`_wsRes` trùng thì gán
`null`. Không xóa trắng nội dung editor (giữ nháp để user copy; bấm Lưu
lúc này sẽ báo "Chưa mở file" thay vì lặng lẽ tạo lại file đã xóa).

### C. `loadPluginToggles()` sống trong `tools.js`

Đúng: Card E trang Cài đặt phụ thuộc hàm này, `init.js:2` gọi lúc boot.
Chốt: **chuyển `loadPluginToggles()` sang `settings.js` ngay trong đợt này**
(an toàn vì trang Công cụ cũ không dùng hàm đó), xóa khỏi `tools.js`.
`test_tools_wiring_and_safety` cập nhật tương ứng: assert nhóm
`disabled`/`broken` và `function loadPluginToggles` trong `settings.js`,
khóa `loadPluginToggles` không còn trong `tools.js`. Bước 5 dọn
`tools.js` sau đó không còn vướng.

### D. Selection sau tác vụ

Chốt (trước `listFiles()` trong mỗi hàm `*Go`):
- Ghép: `clear()` rồi `add(r.merged)` — selection trỏ đúng file vừa sinh.
- Chia: `clear()` rồi add toàn bộ `r.split[].new[]`.
- Chuyển đổi: `delete(c.old)` + `add(c.new)` từng cặp (giữ các chọn khác);
  cộng với vòng dọn ở mục B khi `delete_source` bật.
- EPUB: giữ nguyên selection (không sinh file trong `sources|results`).

## 10. Vòng 2 (2026-09-22): radio, log trong dialog, EPUB có dialog, dời khối nút

1. **Ghép**: dropdown thứ tự → radio (`select|name`); thêm checkbox
   `Xóa file gốc sau khi ghép xong` → backend `_merge_action` hỗ trợ
   `delete_source` (chỉ xóa file đọc thành công, sau khi ghi xong;
   lỗi xóa → giữ file mới + ghi `errors`), trả thêm `deleted[]`;
   khai báo field vào PLUGIN meta để trang Công cụ cũ cũng hiện.
2. **Chuyển đổi**: dropdown đích → radio (`txt|md|html`, mặc định `md`).
3. **Log trong dialog**: mỗi dialog có `div.dlgLog` (textContent + autoscroll,
   cap 100); dialog ở lại mở khi xong (nút primary chạy, nút Đóng thoát);
   helper chung `ftDlgLog` + `ftDlgResult` (convert/chia/ghép 1 dạng).
   Terminal `#wTerm` + toast vẫn giữ (log 2 nơi: dialog xem tại chỗ,
   terminal tra cứu sau).
4. **EPUB**: nút sách mở `epubDlg` — sửa được tiêu đề/tác giả, prefill từ
   `GET .../info` mỗi lần mở; gửi kèm `title/author` (trống → backend
   fallback DB/slug như cũ).
5. **Vị trí nút**: khối 4 icon dời khỏi cột Tập tin → `<span id="wFileTools">`
   cạnh nút Gửi AI (di chuyển cả khối được); cột Tập tin về nguyên 260px.
6. **Reload list**: nút icon `Tải lại danh sách tập tin` nằm trái nút lọc trong
   header cột Tập tin (DỜI hẳn, xóa nút `↻` cũ ở hàng tên dự án);
   tooltip lọc chuẩn hóa `Lọc / Sắp xếp danh sách tập tin`.

## 11. Vòng 3 (2026-09-22): sửa chọn dự án + reload trùng

- `goWS` bấm tab trước → guard sidebar nổ toast oan + bật ngược về tab Dự án.
  Sửa: `setProject(slug)` trước, chỉ chuyển tab khi trả về true.
- Boot sau restart không mở lại dự án đang làm: `listProjects()` lỗi 1 lần
  (server chưa lên) là cả chuỗi restore bị bỏ. Sửa: `bootProject()` retry
  ~8s rồi mới báo bấm Làm mới.
- `test_boot.mjs` nạp thêm `filetools.js` đúng thứ tự `index.html`.
