# 23. ĐẶC TẢ THIẾT KẾ GIAO DIỆN & STYLE GUIDE (UI STYLE GUIDE)

> **Dự án**: Content Translator (Next-Gen)  
> **Áp dụng từ phiên bản**: v3.4.0  
> **Tài liệu SSOT về giao diện**: Hướng dẫn nguyên tắc, quy chuẩn thẩm mỹ, cấu trúc layout, design tokens, components và quy tắc an toàn DOM/CSS cho mọi tính năng hiện tại và phát triển sau này.  
> **Tôn chỉ tối thượng**: **Minimalist — Sắc nét — Phản hồi tức thì (Zero-Animation) — Thuần Vanilla — Không Framework**.

---

## 1. NGUYÊN TẮC CỐT LÕI (CORE PRINCIPLES)

Mọi tính năng giao diện mới được thêm vào hệ thống **bắt buộc** phải tuân thủ 4 nguyên tắc sau:

1. **Build-Free & Offline-First (Không phụ thuộc, không build step)**:
   - Tuyệt đối không dùng npm, Vite, webpack, Tailwind CSS, Bootstrap, React, Vue, Alpine.js hay bất kỳ framework frontend nào.
   - Toàn bộ giao diện viết bằng HTML5 chuẩn, Vanilla CSS trong `web/css/app.css` và Vanilla JavaScript trong `web/js/`.
   - Ứng dụng chạy offline hoàn toàn trên máy người dùng (`python main.py` là hoạt động). Không chèn link CDN CSS/font từ bên ngoài.

2. **Zero-Animation (Phản hồi tức thì, không hiệu ứng chuyển động)**:
   - **Không sử dụng** CSS `transition: all`, `keyframes`, `@keyframes`, `transform` chuyển động lướt (slide, fade, bounce, zoom) hay độ trễ giả tạo.
   - Khi người dùng di chuột (hover), nhấn phím (focus), click chuột (active), trạng thái giao diện thay đổi **tức thì (instant/snappy response)**.
   - *Lý do*: Content Translator là công cụ năng suất cá nhân (productivity tool) cho người dịch sách/truyện. Phản hồi nhanh, dứt khoát giúp tối ưu tốc độ làm việc và không gây mỏi mắt khi sử dụng liên tục nhiều giờ.

3. **Thẩm mỹ Hiện đại & Tối giản (Modern & Crisp Minimalism)**:
   - Sử dụng bảng màu Slate / Zinc trung tính sang trọng, độ tương phản văn bản cao (đạt chuẩn WCAG AA ≥ 4.5:1).
   - Đường nét phẳng, viền sắc sảo (`#cbd5e1`), bo góc tiêu chuẩn (4px / 6px / 8px).
   - Bóng đổ (shadow) dùng cực kỳ hạn chế và nhẹ nhàng (`var(--shadow-sm)`), chỉ để phân tách lớp ngữ cảnh khi cần thiết (modal dialog, dropdown menu).

4. **Bảo toàn DOM & An toàn Frontend Hygiene**:
   - Dữ liệu động đưa vào DOM bắt buộc qua `.textContent` hoặc hàm lọc `esc()` / DOMPurify. Tuyệt đối không nối chuỗi thô vào `innerHTML`.
   - Không được sinh ID mới tùy tiện trong JS nếu chưa có trong HTML tĩnh (luật chống dangling DOM reference).
   - Icon dùng định dạng SVG đơn sắc (`fill="none" stroke="currentColor"`), tuyệt đối không dùng emoji màu sắc trong giao diện (đã có test tự động kiểm tra).

---

## 2. DESIGN TOKENS (HỆ BIẾN CSS `:root`)

Tất cả màu sắc, khoảng cách, bo góc và bóng đổ phải dùng biến từ `:root` trong `web/css/app.css`:

```css
:root {
  /* Bảng màu nền (Backgrounds) */
  --bg-app: #f8fafc;          /* Nền tổng thể toàn ứng dụng (Slate-50) */
  --bg-card: #ffffff;         /* Nền thẻ nội dung, editor, bảng điều khiển */
  --bg-subtle: #f1f5f9;       /* Nền khối phụ, tab bar, header bảng (Slate-100) */

  /* Bảng màu viền (Borders) */
  --border: #cbd5e1;          /* Viền tiêu chuẩn, sắc nét (Slate-300) */
  --border-light: #e2e8f0;    /* Viền ngăn cách phụ, dòng bảng (Slate-200) */
  --border-focus: #2563eb;    /* Viền khi focus vào control */

  /* Bảng màu chữ (Typography) */
  --text-main: #0f172a;       /* Chữ nội dung chính, tiêu đề (Slate-900) */
  --text-muted: #64748b;      /* Chữ thứ cấp, nhãn metadata, chú thích (Slate-500) */
  --text-sub: #94a3b8;        /* Chữ mờ, placeholder, thông tin hệ thống (Slate-400) */

  /* Màu định danh & Trạng thái (Semantic Colors) */
  --primary: #2563eb;         /* Màu nhấn chính (Blue-600) */
  --primary-hover: #1d4ed8;   /* Màu nhấn khi hover (Blue-700) */
  --primary-light: #eff6ff;   /* Nền highlight dòng đang chọn (Blue-50) */

  --success: #15803d;         /* Thành công, file đã có bản dịch (Green-700) */
  --success-bg: #f0fdf4;      /* Nền thông báo thành công (Green-50) */

  --danger: #dc2626;          /* Nút xóa, cảnh báo lỗi nguy hiểm (Red-600) */
  --danger-bg: #fef2f2;       /* Nền lỗi, diff xóa dòng (Red-50) */

  /* Bo góc (Border Radii) */
  --radius-sm: 4px;           /* Bo góc nhỏ: chip, tag, badge, scrollbar */
  --radius-md: 6px;           /* Bo góc vừa: button, input, select, icon-btn */
  --radius-lg: 8px;           /* Bo góc lớn: card, editor pane, modal dialog, terminal */

  /* Bóng đổ (Elevations) */
  --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.05);
  --shadow-md: 0 4px 6px -1px rgba(0, 0, 0, 0.06), 0 2px 4px -1px rgba(0, 0, 0, 0.04);

  /* Phông chữ (Font Stacks) */
  --font-sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
}
```

---

## 3. QUY CHUẨN TYPOGRAPHY & PHÂN CẤP (HIERARCHY)

| Thành phần | Font | Cỡ chữ | Độ đậm | Màu sắc | Quy chuẩn áp dụng |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tiêu đề trang (`h2`)** | Sans | `1.4rem` (22.4px) | 700 | `var(--text-main)` | Căn lề trên cùng của mỗi view, letter-spacing `-0.02em`. |
| **Tiêu đề phần / Dialog (`h3`)** | Sans | `1.15rem` (18.4px) | 700 | `var(--text-main)` | Tiêu đề trong card lớn hoặc đầu dialog. |
| **Tiêu đề cột / Panel (`h4`)** | Sans | `12px - 13px` | 600 | `var(--text-muted)` | In hoa toàn bộ (`uppercase`), `letter-spacing: 0.03em`. |
| **Nhãn trường (`.label-tracked`)** | Sans | `11px` | 600 | `var(--text-muted)` | In hoa (`uppercase`), `letter-spacing: 0.05em`, đặt trước ô nhập liệu. |
| **Văn bản nội dung (`body, p`)** | Sans | `13.5px - 14px` | 400 | `var(--text-main)` | `line-height: 1.5 - 1.6`. |
| **Văn bản trong Editor (`.pane`)** | Sans/Mono | `14px` | 400 | `var(--text-main)` | `line-height: 1.65`, `white-space: pre-wrap`. |
| **Console log / Terminal (`#wTerm`)** | Mono | `12px` | 400 | `#cbd5e1` | `line-height: 1.55`, chữ sắc nét trên nền đen `#090d16`. |

---

## 4. QUY CHUẨN CÁC THÀNH PHẦN (COMPONENTS)

### A. Thanh công cụ & Controls chuẩn (Standard 34px Height)
Mọi control nhập liệu và nút bấm đặt trên thanh công cụ phải có **chiều cao chuẩn 34px** để bảo đảm sự thẳng hàng tuyệt đối:
- Dropdown `<select>`: `height: 34px; padding: 0 10px; border: 1px solid var(--border); border-radius: var(--radius-md);`.
- Ô nhập `<input>`: `height: 34px; padding: 0 10px; border: 1px solid var(--border); border-radius: var(--radius-md);`.
- Focus State: `outline: none; border-color: var(--primary); box-shadow: 0 0 0 1px var(--primary);` (không dùng outline mặc định của trình duyệt).

### B. Hệ thống Nút bấm (Buttons)
1. **Nút thứ cấp (`.btn`)**:
   - Sử dụng cho các hành động thông thường (Làm mới, Tải danh sách, Đóng).
   - `background: #ffffff; border: 1px solid var(--border); color: var(--text-main); font-weight: 500;`.
   - Hover: `background: var(--bg-subtle); border-color: var(--border-focus);`.
2. **Nút chính (`.btn.pri`)**:
   - Sử dụng cho hành động xác nhận, lưu hoặc tạo mới.
   - `background: var(--primary); border: 1px solid var(--primary); color: #ffffff; font-weight: 600;`.
   - Hover: `background: var(--primary-hover); border-color: var(--primary-hover);`.
3. **Nút Gửi AI (`#wSendBtn`)**:
   - Nút đặc thù của luồng dịch thuật AI.
   - `background: #15803d; border-color: #15803d; color: #ffffff; font-weight: 600;`.
   - Hover: `background: #166534; border-color: #166534;`.
4. **Nút nguy hiểm (`.btn-danger`)**:
   - Sử dụng cho thao tác xóa dữ liệu, hủy không thể hoàn tác.
   - `color: var(--danger); border-color: #fecaca; background: #ffffff;`.
   - Hover: `background: var(--danger-bg); border-color: var(--danger);`.
5. **Nút biểu tượng (`.icon-btn`)**:
   - Dùng cho các thao tác nhanh trên header (Preview, Wrap, Diff, Copy, Xóa, Đổi tên).
   - Kích thước: `32x32px` (hoặc `34x34px` trên thanh công cụ chính, `28x28px` trên thanh tiêu đề cột).
   - Chứa SVG kích thước `16x16px`, `fill="none" stroke="currentColor" stroke-width="1.6"`.
   - Hover: `background: var(--bg-subtle); border-color: var(--border-focus);`.

### C. Khung Danh Sách File (`#wFiles`, `.pfile`)
- **Tabs chuyển đổi nguồn / kết quả (`#wTabsRow`)**:
  - Dạng segmented-control nằm trong thanh nền xám `var(--bg-subtle)`, đệm 3px, bo góc 6px.
  - Tab active (`.btn.pri`): Nền trắng `#ffffff`, chữ đậm, có bóng nhẹ `0 1px 2px rgba(0,0,0,0.08)`.
- **Hàng file (`.pfile`)**:
  - Chiều cao `32px`, đệm `6px 10px`, ngăn cách bằng đường kẻ mờ `#f1f5f9`.
  - Tên file (`.fname`): Cắt ngắn tự động bằng dấu `...` (`text-overflow: ellipsis`) khi quá dài.
  - Chấm trạng thái (`.dot`):
    - Đã có file dịch cùng tên: chấm tròn xanh lục `background: var(--success);`.
    - Chưa có cặp: chấm rỗng `border: 1.5px solid var(--border);`.
  - Hàng đang mở (`.pfile.on`): `background: #eff6ff; color: var(--primary); font-weight: 600; border-left: 3px solid var(--primary);`.

### D. Trình Soạn Thảo Hai Cột (`.pane`, `#tSrc`, `#tOut`)
- Khung viền `1px solid var(--border)`, bo góc 8px, đệm lề `14px 16px`.
- Nguồn (`#tSrc`) và Kết quả (`#tOut`): cả 2 đều là editor sửa trực tiếp (`contenteditable=true`), nền trắng `#ffffff` — nguồn sửa được để chạy prompt riêng cần xử lý nội dung nguồn (nhớ bấm Lưu trước khi Gửi AI, vì server dịch file trên đĩa).
- Khi người dùng click gõ phím vào `#tSrc`/`#tOut`: Focus ring xanh dương sắc sảo (`box-shadow: 0 0 0 1px var(--primary)`).
- Thanh cuộn (Scrollbar) đồng bộ giữa 2 khung, thiết kế thanh mảnh `6px` với đầu lăn bo tròn.

### E. Bảng Nhật Ký Hệ Thống (`#wTerm`)
- Nền tối `#090d16` phong cách terminal, viền `#1e293b`, font `var(--font-mono)`, cỡ chữ 12px.
- Định dạng dòng: `[HH:mm:ss] Nội dung log`.
- Dòng thành công (`.ok`): Chữ xanh bạc hà `#4ade80`.
- Dòng lỗi (`.err`): Chữ đỏ cam `#f87171`.
- Dòng thông tin: Chữ xám sáng `#cbd5e1`.

### F. Hộp Thoại (Modal Dialogs)
- Thẻ chuẩn `<dialog>`, hiển thị qua `showModal()` và đóng bằng `.close()` hoặc phím `Esc`.
- Backdrop mờ tối `rgba(15, 23, 42, 0.45)`.
- Tiêu đề `h3` ở trên cùng, các trường nhập liệu có nhãn `.label-tracked`.
- Hàng nút bấm dưới cùng luôn căn phải (`.row` hoặc `.row.spread`), nút chính nằm ngoài cùng bên phải.

---

## 5. BỐ CỤC KHUNG TOÀN CỤC & THANH ĐIỀU HƯỚNG (SIDEBAR)

Ứng dụng chia làm 2 vùng chính:
1. **Sidebar bên trái (`#side`)**:
   - Cố định chiều rộng 250px (khi thu gọn là 64px với `#side.mini`).
   - Nền tối `#0f172a`, viền phải `1px solid #1e293b`.
   - Nút menu: Màu xám `#94a3b8`, khi được chọn (`.on`): nền `#1e293b`, chữ trắng `#ffffff`, viền trái xanh dương `3px solid var(--primary)`.
   - **Chân Sidebar (`#sideFoot`)**:
     - Căn dưới cùng với `margin-top: auto`, đệm `14px 16px`, ngăn cách bởi đường kẻ trên `1px solid #1e293b`.
     - Nút `Khởi động lại server`: Nền `#1e293b`, căn giữa nội dung (`justify-content: center`), chữ `#cbd5e1`.
     - Thông tin phiên bản & thời gian khởi động (`#srvInfo`): **Đặt bên dưới nút Khởi động lại server, căn giữa cân xứng (`text-align: center`)**, font nhỏ 11.5px, màu xám `#94a3b8`.
     - Khi thu gọn (`#side.mini`): Tự động ẩn chữ `.lbl` và ẩn `#srvInfo`, nút restart chỉ hiện icon `↻` căn giữa hoàn hảo.
2. **Vùng nội dung chính (`main`)**:
   - Chiếm toàn bộ không gian còn lại (`flex: 1`), thanh cuộn độc lập, đệm `20px 24px`.
   - Các view chuyển đổi bằng class `.view.on`.

---

## 6. CHECKLIST ÁP DỤNG KHI PHÁT TRIỂN TÍNH NĂNG MỚI

Khi bổ sung giao diện hoặc view mới, lập trình viên cần kiểm tra danh sách sau trước khi hoàn thành:

- [ ] **1. CSS & File đính kèm**:
  - Không thêm file CSS mới hoặc framework; toàn bộ style viết tập trung trong `web/css/app.css`.
  - Mọi màu sắc, viền, font đều lấy từ biến `:root`. Không hardcode mã hex lạ.
- [ ] **2. Không chuyển động (Zero-Animation)**:
  - Xác nhận không có `transition`, `animation`, `transform` nào được thêm vào.
  - Hover / active / focus phản hồi tức thì.
- [ ] **3. Kích thước Controls đồng nhất**:
  - Các ô input, select, button trên cùng một hàng ngang có chiều cao chuẩn (34px).
  - Khoảng cách giữa các control là `8px` hoặc `10px` (dùng `.row`).
- [ ] **4. An toàn DOM & Bảo mật**:
  - Dữ liệu từ API hoặc file không chèn trực tiếp bằng `innerHTML`.
  - Dùng `.textContent` cho văn bản thuần, dùng `DOMPurify.sanitize(marked.parse(...))` nếu là Markdown.
  - Bổ sung `id` vào HTML tĩnh nếu có mã JS truy xuất bằng `$(id)`.
- [ ] **5. Biểu tượng (Icons)**:
  - Chỉ dùng SVG đơn sắc inline (`stroke="currentColor"`). Không chèn icon font ngoài hoặc emoji màu sắc.
- [ ] **6. Kiểm thử tự động**:
  - Chạy `python3 -m pytest tests/test_frontend_hygiene.py -q` và xác nhận xanh 100%.
