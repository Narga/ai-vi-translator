# Báo cáo phiên: file-list dùng chung, editor nguồn, an toàn xóa/đổi tên

Ngày: 2026-09-17. Phạm vi: `web/js/batch.js`, `workspace.js`, `tools.js`, `projects.js`,
`findreplace.js`, `init.js`, `index.html`, `app.css`, `core/file_handler.py`, `main.py`,
`docs/04`, `docs/23_UI_STYLE_GUIDE.md`, `CHANGELOG.md` (Unreleased).
Verify cuối phiên: `node tests/test_boot.mjs` OK + 3 file `.mjs` OK + `pytest tests/` 237 passed.

## 1. Shift-click chọn dãy file (cả 2 danh sách)

Vấn đề: checkbox chỉ toggle đơn lẻ, không có `shiftKey`/neo.
Sửa: click 1 file rồi Shift-click file khác để chọn cả dãy theo đúng thứ tự đang hiển thị
(tôn trọng lọc/sắp xếp); Shift-bỏ tick thì gỡ cả dãy; neo giữ để nối dãy; reset khi
đổi tab/project/lọc. Click tên file ở Biên dịch kèm Shift thì chọn dãy thay vì mở file.
File: `web/js/batch.js` (`selRange`), `workspace.js`, `tools.js`, `init.js` (xóa neo khi đổi project).

## 2. Một khối file-list dùng chung (chống bỏ quên khi bảo trì)

Vấn đề: 2 list là 2 khối riêng (render chuỗi `wsRow` vs DOM, toggle/sync/select-all copy đôi).
Sửa: 1 component duy nhất trong `web/js/batch.js` (load đầu tiên):
`renderFileRows` (DOM + `textContent`) + `fileListTog` + `fileListSync` + `fileListSelAll`
+ `selRange` + `fileCheckName`. Hai trang chỉ còn cấu hình khác biệt thật:
Biên dịch truyền `paired` (chấm cặp) + `active` (file mở) + click tên = mở file;
Công cụ không truyền, click tên = toggle. Selection 2 trang vẫn độc lập
(`_sel` vs `_toolSel`). `wsRow()` render chuỗi đã xóa.
Khóa bằng `test_shift_select_shared_helper`: cả 2 cùng gọi khối chung, cấm định
nghĩa lại, cấm trùng định nghĩa + `tests/test_sel_range.mjs` (9/9).

## 3. Pane nguồn thành editor đầy đủ

Vấn đề: `#tSrc` là div read-only (Style Guide cũ), không sửa/Ctrl+A được.
Sửa theo yêu cầu (cần xử lý nội dung nguồn cho prompt riêng):
`contenteditable="true"` cả 2 pane; paste chặn rich-text cả 2 pane; gõ phím xả
highlight tìm kiếm cũ cả 2 pane (`findreplace.js`); focus ring + nền trắng đồng nhất;
nút Copy nguồn mới. Style Guide §D + CHANGELOG cập nhật (nhớ bấm Lưu trước khi
Gửi AI vì server dịch file trên đĩa).
Test: `test_source_pane_is_full_editor`.

## 4. Nhớ project + cảnh báo chưa lưu

Vấn đề: F5/restart quên project đang làm (rớt về dòng đầu, cả trang Công cụ);
form sửa chưa lưu không chỗ nào hỏi (trừ chuyển prompt).
Sửa: `localStorage ct_proj` — lưu khi đổi dropdown/mở workspace/nạp list, khôi phục
nếu còn tồn tại, mất thì xóa neo về dòng đầu (`projects.js` + `init.js`).
`beforeunload` có điều kiện: chỉ hỏi khi pane Nguồn/Kết quả khác baseline
(`_paneSaved`, nạp lúc mở file + sau khi lưu) hoặc prompt khác bản đã mở/lưu.
Test: `test_project_memory_and_dirty_guard`.

## 5. Xóa file có lựa chọn 1 bên / cả cặp

Vấn đề: `delete_file()` xóa cả 2 bên không điều kiện, UI chỉ hỏi 1 câu chung chung —
1 click nhầm mất nguồn + dịch + hiệu đính.
Sửa: dialog `delDlg` — mặc định chỉ xóa bên đang xem (an toàn), opt-in rõ mới xóa
cả cặp; liệt kê file có cặp; nút cặp disable khi không có cặp.
API `DELETE .../files` thêm `side=sources|results` optional (vắng = cả cặp như cũ;
side lạ → 400, bên không có file → 404); xóa 1 bên giữ row index.
Test: `test_file_delete_side` + `test_delete_scope_dialog`. Contract `docs/04` hàng 21.

## 6. Đổi tên 1 file + nút tải về 2 editor

Đổi tên nhiều file (`rename-batch`) vốn đã 1 bên; chỉ đổi 1 file (`rename_paired`)
đổi cả 2 bên → backend thêm `side` optional, UI đơn: mặc định chỉ bên đang xem,
có cặp thì confirm chọn cả cặp hay 1 bên. DB giữ nguyên mọi ca tương thích cũ.
Nút tải về cả 2 editor, thứ tự Copy → Tải → Lưu ở cả 2 header (header Nguồn thêm
nút Copy cho đối xứng); tải client-side (Blob) đúng nội dung đang hiển thị.
Pane bẩn (khác baseline) thì hỏi trước: tải bản hiển thị hay hủy để Lưu.
Test: `test_rename_side` + `test_editor_download_and_rename_scope`.

## 7. Sự cố P0: quản lý dự án trắng trơn sau restart (đã sửa)

Triệu chứng: sau restart, trang Dự án trống, dropdown Biên dịch không có gì,
dù dữ liệu còn nguyên trên đĩa và API trả đủ.
Nguyên nhân: edit mục 4 xóa nhầm dòng `function esc()` dùng chung trong
`projects.js` → `listProjects()` nổ `ReferenceError` → không render.
`node --check` và 237 test pytest đều không bắt được (chỉ kiểm tra cú pháp/chuỗi).
Sửa: khôi phục `esc()` + thêm `tests/test_boot.mjs` — smoke-test nạp 13 file JS
đúng thứ tự `index.html` với stub DOM rồi chạy `listProjects()` thật, kiểm chứng
đỏ khi mất `esc`. Bài học: mọi sửa JS phải chạy `node tests/test_boot.mjs`
chứ không chỉ `node --check`.

## Việc còn để ngỏ (chưa làm, làm khi cần thật)

- Tách `batch.js` thành `filelist.js` riêng khi có list thứ 3.
- Cảnh báo "chưa lưu" riêng trước nút restart (đã phủ bởi `beforeunload`).
- Đổi tên nhiều file có lựa chọn cả cặp (hiện chỉ 1 bên).
