# BÁO CÁO ĐÁNH GIÁ CHẤT LƯỢNG MÃ NGUỒN — PHASE 4
> **Dự án**: Content Translator  
> **Kế hoạch đối chiếu**: [`docs/18_PHASE_4_PLAN.md`](file:///Users/narga/Briefcase/Projects/content-translator/docs/18_PHASE_4_PLAN.md)  
> **Commit thực thi**: `40b00d3` (*🔖 v3.1.1: Hoàn thành Phase 4 (Preview + Doc Viewer + Diff + Toolbar/UX)*)  
> **Ngày đánh giá**: 06/09/2026  
> **Người đánh giá**: Senior AI Code Reviewer  

---

## TỔNG QUAN ĐÁNH GIÁ (EXECUTIVE SUMMARY)

Phase 4 đặt trọng tâm vào việc hoàn thiện các tính năng hiển thị nội dung chuyên sâu và củng cố trải nghiệm người dùng:
1. **Vendor offline**: Tích hợp `marked`, `DOMPurify`, `diff-match-patch` kèm cơ chế xác thực mã băm SHA-256 nghiêm ngặt.
2. **Preview Editor**: Hỗ trợ xem trước Markdown và HTML qua modal `<dialog>`, cô lập bảo mật bằng `iframe sandbox` và `DOMPurify`.
3. **Doc Viewer**: Đọc tài liệu nội bộ dự án (Tab thứ 5) với cơ chế bảo vệ chống Path Traversal và Symlink Escape.
4. **Diff Nguồn ↔ Kết quả**: So sánh từng dòng (line-mode) với 2 chế độ hiển thị (2 cột và liền mạch).
5. **Tái cấu trúc Toolbar & Lưu 2 chiều**: Căn chỉnh UI trực quan, hỗ trợ lưu cả file nguồn (`sources/` -> status `new`) và kết quả (`results/` -> status `done`).
6. **Đóng gói kiểm thử Batch**: Bổ sung kiểm thử ma trận 3 lớp cho cơ chế bỏ qua file lỗi.

### Điểm số chất lượng tổng thể: **8.8 / 10**

| Tiêu chí | Điểm | Nhận xét ngắn gọn |
|---|:---:|---|
| **Tuân thủ Tôn chỉ (Manifesto §9)** | **10/10** | Giữ vững triết lý Zero-npm, Zero-build, thư viện tối giản có whitelist, không framework cồng kềnh. |
| **Bảo mật & Phòng vệ (Security & Safety)** | **9/10** | Rất xuất sắc trong việc chặn XSS (DOMPurify, sandbox iframe cấm script) và chống traversal qua `resolve_doc`. |
| **Kiến trúc & Tính tổ chức (Architecture)** | **8.5/10** | Tách file module rõ ràng (`preview.js`, `docs.js`, `diff.js`, `batch.js`), nạp lười (lazy-load) tiết kiệm tài nguyên. |
| **Độ phủ kiểm thử (Test Coverage & Hygiene)** | **9.5/10** | 155 unit tests Python + Node assertion matrix 5/5 xanh hoàn toàn. Test hygiene khóa chặt hash vendor và chống gán XSS. |
| **Kỷ luật thực thi kế hoạch (Process & Discipline)** | **7/10** | Gộp 7 commit dự kiến thành 1 commit khổng lồ (34 files); chưa tick hoàn thành checkbox trong plan; tồn tại một số lỗi biên giao diện/logic nhỏ. |

---

## 1. ĐÁNH GIÁ CHI TIẾT TỪNG HẠNG MỤC (TASK-BY-TASK AUDIT)

### Task A — Tích Hợp Vendor & Nạp Lười (`web/vendor/`, `app.js`)
- **Điểm mạnh:**
  - Lựa chọn thư viện chuẩn xác theo tôn chỉ (§9-điểm 2b): `marked.min.js` (18.0.11 UMD), `dompurify.min.js` (3.4.15), `diff_match_patch.js` (Google raw build).
  - Khóa chặt tính toàn vẹn bằng SHA-256 thông qua `tests/test_frontend_hygiene.py:test_vendor_integrity`. Nếu file vendor bị sửa đổi dù 1 ký tự, test suite sẽ lập tức báo đỏ.
  - Hàm `loadScriptOnce(src)` trong [`web/js/app.js`](file:///Users/narga/Briefcase/Projects/content-translator/web/js/app.js) cài đặt cơ chế nạp lười thông minh (Promise cache), ngăn ngừa việc tải lãng phí tài nguyên khi người dùng chỉ thao tác dịch thông thường.
  - Cấu hình `.gitignore` chuẩn xác với cơ chế mở ngoại lệ thư mục con (`!web/vendor/`, `!web/vendor/marked.min.js`,...).

---

### Task B — Xem Trước Editor (`web/js/preview.js`, `index.html`)
- **Điểm mạnh:**
  - Xử lý XSS đa tầng: Markdown bắt buộc lọc qua `DOMPurify.sanitize(marked.parse(text))`. HTML được cách ly tuyệt đối trong `<iframe sandbox="" referrerpolicy="no-referrer">`, triệt tiêu hoàn toàn quyền thực thi script lạ hoặc can thiệp cookie/session.
  - Tiếp cận Accessibility (a11y) tốt: Dùng thẻ chuẩn HTML5 `<dialog id="prevDlg">`, tự động gán tiêu đề động qua `.textContent`, chuyển tiêu điểm (focus) vào nút đóng và hoàn trả tiêu điểm về nút gọi ban đầu khi đóng dialog.
- **Vấn đề tồn tại:**
  - Thiếu cơ chế fallback `<pre>` khi vendor gặp lỗi nạp (vi phạm yêu cầu trong plan §2 và §3).
  - Heuristic nhận diện định dạng bị lỗi logic khi file có đuôi mở rộng nhưng không phải `.md` hay `.html` (ví dụ file `.txt` chứa HTML).

---

### Task C — Backend Doc Viewer (`core/fileops.py`, `main.py`)
- **Điểm mạnh:**
  - Hàm `resolve_doc(root, rel)` thiết kế phòng thủ rất chặt chẽ: Phân giải symlink bằng `target = (Path(root) / p).resolve()` **trước khi** kiểm tra `target.relative_to(root.resolve())`. Điều này ngăn chặn triệt để lỗ hổng Symlink Directory Traversal.
  - Định danh lỗi rõ ràng: Phân biệt `ValueError` (400 Bad Request), `DocForbiddenError` (403 Forbidden), `FileNotFoundError` (404 Not Found), và lỗi vượt kích thước (413 Payload Too Large).
  - Bộ test `tests/test_docs_api.py` rất phong phú: Kiểm tra traversal thô, traversal qua URL encoding (`%2e%2e%2f`), backslash Windows, symlink trỏ ra ngoài thư mục dự án, symlink thư mục gốc `docs/`.
- **Vấn đề tồn tại:**
  - Hàm `read_doc_limited(target)` sử dụng `target.read_bytes()[:MAX_DOC_BYTES + 1]`, khiến Python đọc toàn bộ tệp vào bộ nhớ RAM trước khi cắt lát slice.
  - Vòng lặp quét root trong `GET /api/docs` chưa kiểm tra `rp.relative_to(PROJECT_ROOT.resolve())` như vòng lặp trong `docs/`.

---

### Task D — Giao Diện Doc Viewer (`web/js/docs.js`, `index.html`)
- **Điểm mạnh:**
  - Bất biến an ninh (Security Invariant) được giữ vững: Doc viewer chỉ render Markdown, còn các tệp `.txt`, `.html` đều hiển thị text thô trong thẻ `<pre>` với `textContent`, triệt tiêu rủi ro XSS nội bộ khi mở file HTML lạ.
  - Bộ lọc tìm kiếm hoạt động 100% offline trên mảng `_docFiles` cục bộ, không gửi thêm bất kỳ request nào lên server.
  - Phân nhóm tài liệu theo thư mục (`dir`) khoa học, trực quan.
- **Vấn đề tồn tại:**
  - Lỗi bất đồng bộ khi tải lại trang: Nếu người dùng nhấn F5 tại tab "Tài liệu", danh sách tài liệu không được nạp tự động vì `app.js` thực thi trước `docs.js`.

---

### Task F — Diff Nguồn ↔ Kết Quả (`web/js/diff.js`, `app.css`)
- **Điểm mạnh:**
  - Sử dụng thuật toán line-mode `diff_linesToChars_` kết hợp `Diff_Timeout = 2` của `diff-match-patch`, ngăn chặn tình trạng tràn CPU / treo trình duyệt khi so sánh 2 văn bản khác ngữ tộc (vốn có khoảng cách chỉnh sửa LCS rất lớn).
  - Thuật toán gom cụm `paintDiff()` ở chế độ 2 cột (Side-by-side) ghép cặp thông minh các đoạn xóa (-) và thêm (+) liên tiếp thành từng dòng đối xứng song song, tương đồng với trải nghiệm người dùng trên Novel-Translator.
  - Toàn bộ nội dung diff được render an toàn bằng DOM API (`createElement('td')`, `.textContent`), hoàn toàn không dùng chuỗi nối `innerHTML`.
  - Hỗ trợ nút Wrap bật/tắt chống tràn chữ, thao tác mượt mà.
- **Vấn đề tồn tại:**
  - Lỗi CSS ở chế độ Liền mạch (Unified mode): Quy tắc `.diff-tbl td { width: 50% }` làm bảng hiển thị liền mạch bị co cụm sang nửa bên trái màn hình.

---

### Task G & E — Toolbar Regroup, Lưu 2 Chiều & Batch Coverage
- **Điểm mạnh:**
  - Toolbar bố trí tinh tế: Nút xem trước/lưu tách biệt theo từng editor (`saveSrc()` lưu `sources/`, `saveRes()` lưu `results/`).
  - Phân định trạng thái chính xác: Lưu nguồn cập nhật trạng thái `new` (cần dịch lại), lưu kết quả chuyển trạng thái `done`.
  - Khối thao tác (Actions) căn phải gọn gàng; bộ lọc (Filter Panel) được neo cố định ngay dưới nút kích hoạt, có đóng khi click ra ngoài hoặc nhấn phím ESC.
  - Kiểm thử Batch 3 lớp cực kỳ rõ ràng: Kiểm thử API tuần tự trên server, kiểm thử hàm quyết định `batchOnFileError` bằng Node pure assertion (không cần kéo framework nặng), và xác nhận thao tác tay.

---

## 2. CÁC ĐIỂM SAI LỆCH SO VỚI KẾ HOẠCH (PLAN DEVIATIONS)

1. **Gộp Commit Vi Phạm Kế Hoạch Phân Nhánh Bisect (§9):**
   - *Kế hoạch*: Đề ra lộ trình 7 commit nguyên tử (Commit A đến Commit G) theo quy chuẩn của Phase 3b (§11.5) để dễ dàng `git bisect` khi xảy ra lỗi hồi quy.
   - *Thực tế*: Toàn bộ 34 files (+5,277 dòng, -129 dòng) được gộp chung vào duy nhất commit `40b00d3`.
2. **Quy Tắc Đặt Tên Phiên Bản (Version Tag):**
   - *Kế hoạch*: Ghi rõ: *"Phase chỉ là thứ tự thực hiện, KHÔNG phải phiên bản. Chỉ đổi version khi user yêu cầu... Không bump version — phase ≠ version"*.
   - *Thực tế*: Commit `40b00d3` vẫn đặt prefix `🔖 v3.1.1: Hoàn thành Phase 4...`, trong khi tag `v3.1.1` đã được sử dụng từ trước đó ở commit `1e6474f`.
3. **Chưa Cập Nhật Tiến Độ Checkbox Trong File Plan:**
   - Tất cả 25 checkbox `- [ ]` trong [`docs/18_PHASE_4_PLAN.md`](file:///Users/narga/Briefcase/Projects/content-translator/docs/18_PHASE_4_PLAN.md) vẫn đang ở trạng thái chưa đánh dấu, dù mã nguồn và tính năng đã hoàn thành và test suite đã xanh 100%.

---

## 3. PHÂN TÍCH CHUYÊN SÂU CÁC LỖI TIỀM ẨN & ĐỀ XUẤT KHẮC PHỤC

### 🔴 Lỗi 1: Không tự động nạp danh sách tài liệu khi F5 tại Tab "Tài liệu"
- **Vị trí**: [`web/js/app.js:7-8`](file:///Users/narga/Briefcase/Projects/content-translator/web/js/app.js) và [`web/index.html:230-240`](file:///Users/narga/Briefcase/Projects/content-translator/web/index.html).
- **Hiện tượng**:
  Trong `app.js`, logic khôi phục tab ghi nhớ từ `localStorage` thực thi ngay khi file được đọc:
  ```javascript
  const _v0 = localStorage.getItem('ct_view');
  if (_v0) {
      const _t = document.querySelector('#side [data-v="' + _v0 + '"]');
      if (_t) _t.click();
  }
  ```
  Sự kiện click kích hoạt callback:
  ```javascript
  if (b.dataset.v === 'docs' && typeof loadDocList === 'function') loadDocList();
  ```
  Tuy nhiên, trong `index.html`, các thẻ script đều có thuộc tính `defer`:
  `app.js` được thực thi trước `docs.js`. Tại thời điểm `_t.click()` chạy, hàm `loadDocList` **chưa tồn tại** (`typeof loadDocList === 'undefined'`). Kết quả: Giao diện tab Tài liệu hiển thị trống trơn với dòng chữ *"Mở tab để tải…"*.
- **Giải pháp khắc phục**:
  Chuyển lệnh kiểm tra nạp ban đầu vào [`web/js/init.js`](file:///Users/narga/Briefcase/Projects/content-translator/web/js/init.js) (file chạy cuối cùng sau khi toàn bộ module JS đã nạp xong):
  ```javascript
  // web/js/init.js
  if (localStorage.getItem('ct_view') === 'docs' && typeof loadDocList === 'function') {
      loadDocList();
  }
  ```

---

### 🟡 Lỗi 2: Thiếu fallback `<pre>` khi thư viện Vendor gặp sự cố tải
- **Vị trí**: [`web/js/preview.js:23-28`](file:///Users/narga/Briefcase/Projects/content-translator/web/js/preview.js) & [`web/js/docs.js:63-68`](file:///Users/narga/Briefcase/Projects/content-translator/web/js/docs.js).
- **Hiện tượng**:
  Theo đặc tả tại `docs/18_PHASE_4_PLAN.md` §2 & §3:
  > *"lỗi tải → fallback `<pre>` + toast, không crash."*
  > *"Fallback `<pre>` khi vendor lỗi tải."*
  Tuy nhiên, trong code hiện tại:
  ```javascript
  try {
      await loadScriptOnce('vendor/marked.min.js');
      if (format === 'markdown') await loadScriptOnce('vendor/dompurify.min.js');
  } catch (e) {
      toast(e.message, true);
      return; // Dừng luôn, để lại modal hoặc reader trống rỗng!
  }
  ```
- **Giải pháp khắc phục**:
  Khi bắt được lỗi `catch (e)`, hiển thị toast cảnh báo đồng thời render nội dung dạng text thô vào thẻ `<pre>`:
  ```javascript
  } catch (e) {
      toast('Không tải được trình phân giải Markdown, hiển thị văn bản thô: ' + e.message, true);
      const pre = document.createElement('pre');
      pre.style.whiteSpace = 'pre-wrap';
      pre.textContent = text;
      body.appendChild(pre);
  }
  ```

---

### 🟡 Lỗi 3: Lỗi logic Heuristic nhận dạng định dạng khi file có tên nhưng không khớp đuôi
- **Vị trí**: [`web/js/preview.js:10-21`](file:///Users/narga/Briefcase/Projects/content-translator/web/js/preview.js).
- **Hiện tượng**:
  ```javascript
  let format = 'markdown';
  if (fname) {
      const ext = (fname.split('.').pop() || '').toLowerCase();
      if (ext === 'md' || ext === 'markdown') format = 'markdown';
      else if (ext === 'html' || ext === 'htm' || ext === 'xhtml') format = 'html';
  } else {
      const hasDoc = /<!DOCTYPE html>|<html[\s>]|<body[\s>]/i.test(text);
      const nStruct = (text.match(/<(div|p|h[1-6]|section|article|table|ul|ol)[>\s]/gi) || []).length;
      if (hasDoc || nStruct >= 3) format = 'html';
  }
  ```
  Nếu người dùng mở một file có tên `chuong_01.txt` (hoặc không có đuôi) nhưng nội dung bên trong là mã HTML lấy từ webnovel về: Vì `fname` khác rỗng nên nhánh `else` **hoàn toàn bị bỏ qua**. Hệ thống mặc định gán `format = 'markdown'`. Toàn bộ cấu trúc HTML phức tạp sẽ bị trình parser Markdown xử lý sai lệch thay vì đưa vào `iframe sandbox`.
- **Giải pháp khắc phục**:
  Đưa logic heuristic thành phương án dự phòng khi phần mở rộng không thuộc nhóm xác định:
  ```javascript
  let format = 'markdown';
  const ext = fname ? (fname.split('.').pop() || '').toLowerCase() : '';
  if (ext === 'md' || ext === 'markdown') {
      format = 'markdown';
  } else if (['html', 'htm', 'xhtml'].includes(ext)) {
      format = 'html';
  } else {
      // Áp dụng heuristic cho cả file không có tên HOẶC file có đuôi .txt/khác
      const hasDoc = /<!DOCTYPE html>|<html[\s>]|<body[\s>]/i.test(text);
      const nStruct = (text.match(/<(div|p|h[1-6]|section|article|table|ul|ol)[>\s]/gi) || []).length;
      if (hasDoc || nStruct >= 3) format = 'html';
  }
  ```

---

### 🟡 Lỗi 4: Lệch bố cục giao diện bảng Diff ở chế độ Liền mạch (Unified mode)
- **Vị trí**: [`web/css/app.css:216-224`](file:///Users/narga/Briefcase/Projects/content-translator/web/css/app.css).
- **Hiện tượng**:
  CSS quy định:
  ```css
  .diff-tbl td {
      white-space: pre-wrap;
      word-break: break-word;
      font-size: 13px;
      vertical-align: top;
      width: 50%;
  }
  ```
  Ở chế độ 2 cột (Side-by-side), mỗi hàng `<tr>` có 2 thẻ `<td>`, nên `width: 50%` chia đều diện tích hoàn hảo.
  Tuy nhiên, ở chế độ Liền mạch (Unified mode), mỗi hàng `<tr>` chỉ có **1 thẻ `<td>` duy nhất**. Do bị cưỡng ép `width: 50%`, toàn bộ bảng văn bản liền mạch bị bó hẹp trong nửa bên trái của modal dialog, để lại khoảng trống vô nghĩa ở nửa bên phải.
- **Giải pháp khắc phục**:
  Thêm class định danh chế độ hoặc chỉ áp dụng `width: 50%` khi bảng có từ 2 cột:
  ```css
  .diff-tbl td {
      white-space: pre-wrap;
      word-break: break-word;
      font-size: 13px;
      vertical-align: top;
      width: 100%; /* Mặc định 100% cho chế độ 1 cột (liền mạch) */
  }
  .diff-tbl.diff-side td {
      width: 50%; /* 50% cho chế độ 2 cột */
  }
  ```

---

### 🔵 Lỗi 5: Tiềm ẩn nguy cơ cạn kiệt bộ nhớ khi đọc file trong `read_doc_limited`
- **Vị trí**: [`core/fileops.py:124-129`](file:///Users/narga/Briefcase/Projects/content-translator/core/fileops.py).
- **Hiện tượng**:
  ```python
  def read_doc_limited(target: Path) -> str:
      raw = Path(target).read_bytes()[:MAX_DOC_BYTES + 1]
      if len(raw) > MAX_DOC_BYTES:
          raise ValueError(f"Tài liệu quá lớn (> {MAX_DOC_BYTES} bytes)")
      return raw.decode("utf-8", errors="replace")
  ```
  Trong Python, phương thức `Path.read_bytes()` đọc **toàn bộ nội dung file từ đĩa vào RAM** rồi mới thực hiện phép cắt chuỗi `[:MAX_DOC_BYTES + 1]`. Nếu ai đó đặt một file tài liệu khổng lồ (ví dụ 1GB - 2GB) vào thư mục `docs/`, server sẽ lập tức bị chiếm dụng 1-2GB RAM chỉ để đọc rồi vứt đi, dễ gây ra tình trạng Out-Of-Memory (OOM).
- **Giải pháp khắc phục**:
  Chỉ đọc đúng số lượng byte tối đa cho phép từ file stream:
  ```python
  def read_doc_limited(target: Path) -> str:
      with open(target, "rb") as f:
          raw = f.read(MAX_DOC_BYTES + 1)
      if len(raw) > MAX_DOC_BYTES:
          raise ValueError(f"Tài liệu quá lớn (> {MAX_DOC_BYTES} bytes)")
      return raw.decode("utf-8", errors="replace")
  ```

---

### 🔵 Lỗi 6: Quét symlink ngoài vùng root tại API `GET /api/docs`
- **Vị trí**: [`main.py:326-335`](file:///Users/narga/Briefcase/Projects/content-translator/main.py).
- **Hiện tượng**:
  Trong vòng lặp quét thư mục gốc dự án:
  ```python
  for fp in sorted(PROJECT_ROOT.iterdir()):
      if fp.suffix.lower() not in ALLOWED_DOC_EXTS or not fp.is_file():
          continue
      rp = fp.resolve()
      if rp in seen:
          continue
      seen.add(rp)
      files.append({"path": fp.name, "name": fp.name, "ext": fp.suffix.lower(), "dir": ""})
  ```
  Khác với vòng lặp `docs_dir` (có kiểm tra `try: rp.relative_to(PROJECT_ROOT.resolve())`), vòng lặp này quên không kiểm tra xem symlink ở root có trỏ ra ngoài dự án hay không.
  Nếu một file symlink như `PROJECT_ROOT/secret.md -> /etc/passwd` tồn tại, nó vẫn sẽ xuất hiện trong danh sách trả về của `/api/docs` (dù khi người dùng bấm đọc, `resolve_doc` sẽ chặn lại bằng lỗi 403).
- **Giải pháp khắc phục**:
  Bổ sung bộ lọc kiểm tra tương tự như khối `docs_dir`:
  ```python
  try:
      rp.relative_to(PROJECT_ROOT.resolve())
  except ValueError:
      continue  # Bỏ qua nếu symlink trỏ ra ngoài root
  ```

---

## 4. KẾT LUẬN & KIẾN NGHỊ HÀNH ĐỘNG (RECOMMENDED NEXT STEPS)

Mã nguồn Phase 4 được triển khai với **chất lượng kỹ thuật rất cao**, thể hiện sự am hiểu sâu sắc về:
- Lỗ hổng bảo mật web (XSS, Path Traversal, Symlink Escape).
- Tối ưu hóa hiệu năng trình duyệt (Lazy-load vendor, line-mode diff).
- Cơ chế kiểm thử an toàn, tự động hóa vệ sinh mã nguồn (Frontend Hygiene Testing).

### Các bước khuyến nghị thực hiện ngay:
1. **Áp dụng bản vá nhanh cho các lỗi giao diện/logic đã phát hiện**:
   - Khắc phục lỗi nạp tự động tab Tài liệu trong `init.js`.
   - Bổ sung fallback `<pre>` khi vendor lỗi tải.
   - Sửa logic heuristic nhận dạng định dạng trong `preview.js`.
   - Cập nhật CSS cho `.diff-tbl` để bảng unified hiển thị 100% chiều rộng.
   - Tối ưu `read_doc_limited` bằng stream `f.read()`.
2. **Đồng bộ tài liệu dự án**:
   - Đánh dấu hoàn thành toàn bộ checkbox `[x]` trong file [`docs/18_PHASE_4_PLAN.md`](file:///Users/narga/Briefcase/Projects/content-translator/docs/18_PHASE_4_PLAN.md).
   - Duy trì số phiên bản nhất quán theo quy định của người dùng.
3. **Sẵn sàng bước vào Phase 5**:
   - Tiếp tục triển khai tính năng chuyển đổi EPUB theo kế hoạch [`docs/20_PHASE_5_TOOLS_CONVERT_EPUB_PLAN.md`](file:///Users/narga/Briefcase/Projects/content-translator/docs/20_PHASE_5_TOOLS_CONVERT_EPUB_PLAN.md).

---

## 5. PHẢN BIỆN — ĐỐI CHIẾU TỪNG CÁO BUỘC VỚI CODE (người thực thi, 06/09/2026)

> Phương pháp: mở file:dòng được trích dẫn, chạy `git`/test kiểm chứng. Kết luận 4 mức:
> **ĐÚNG** (nhận, sửa) · **ĐÚNG MỘT PHẦN** (nhận lõi, hạ severity hoặc sửa diễn đạt) ·
> **SAI** (bác kèm bằng chứng) · **XUNG ĐỘT QUY TẮC** (2 quy tắc của user đá nhau, rule mới hơn thắng).

### 5.1. Lỗi 1 (F5 tại tab Tài liệu không nạp list) — ĐÚNG, hạ 🟥→🟡
- Kiểm chứng: `index.html:230-240` cả 10 script đều `defer` → giữ đúng thứ tự:
  `app.js` (dòng 1) → … → `docs.js` (dòng 7) → … → `init.js` (cuối).
  `app.js:8-9` restore tab bằng `_t.click()` ngay lúc `app.js` chạy, khi đó
  `loadDocList` chưa tồn tại → `onclick` (`app.js:7`) thấy
  `typeof loadDocList === 'undefined'` → bỏ qua. `init.js` (14 dòng) không hề gọi
  `loadDocList`. Placeholder `index.html:179` ("Mở tab để tải…") nằm lại đúng như mô tả.
- Hạ severity: không mất dữ liệu, workaround = click tab khác rồi click lại
  (1 thao tác); chỉ dính ai F5 đúng lúc đang đứng ở tab 📚. Fix đề xuất (3 dòng vào
  `init.js`) là đúng chỗ — `init.js` chạy cuối cùng nên mọi hàm đã tồn tại.

### 5.2. Lỗi 2 (thiếu fallback `<pre>` khi vendor lỗi tải) — ĐÚNG
- Kiểm chứng: `preview.js:26` và `docs.js:65` đều `catch (e) { toast(...); return; }`
  — modal/reader bỏ trống, đúng là vi phạm plan §2/§3 ("lỗi tải → fallback `<pre>` + toast").
- Ghi chú giảm nhẹ (không xóa nghĩa vụ fix): vendor đã commit kèm vào git
  (`git ls-files web/vendor/` đủ 3 file, `git check-ignore` exit 1) nên đường lỗi này
  gần như không bao giờ xảy ra ngoài trừ khi user xóa tay file vendor. Fix vẫn nên làm
  vì rẻ (~5 dòng mỗi chỗ): render `<pre>` + `textContent` rồi mới `return`.

### 5.3. Lỗi 3 (heuristic bỏ qua file `.txt` chứa HTML) — ĐÚNG
- Kiểm chứng: `preview.js:13-21` — `if (fname)` chặn toàn bộ nhánh heuristic;
  file `chuong_01.txt` chứa HTML → `format` kẹt ở `'markdown'`.
- Ghi chú: hậu quả chỉ là render sai (hiện raw tags), KHÔNG phải lỗ hổng —
  nhánh markdown vẫn đi qua `DOMPurify.sanitize` (`preview.js:36`). Fix đề xuất
  (chuyển heuristic thành fallback khi ext không xác định) đúng, ~6 dòng.

### 5.4. Lỗi 4 (unified mode bị bó 50% chiều rộng) — ĐÚNG
- Kiểm chứng: `app.css:145` `.diff-tbl td { … width: 50% }`; nhánh unified
  (`diff.js:94-101`) mỗi `<tr>` chỉ 1 `<td>` → bị ép nửa trái, nửa phải trống.
  Kết hợp `table-layout: fixed; width: 100%` (`app.css:144`) nên méo thấy rõ.
- Fix đề xuất (default `100%` + `.diff-side td 50%`) đúng; kèm 1 dòng JS gán class
  mode lên `<table>` (hiện `paintDiff` chưa phân biệt class 2 mode).

### 5.5. Lỗi 5 (`read_doc_limited` đọc cả file vào RAM) — ĐÚNG MỘT PHẦN (nhận fix, hạ 🟦→ghi chú)
- Kỹ thuật đúng: `fileops.py:read_doc_limited` dùng `Path.read_bytes()` (đọc toàn bộ)
  rồi mới slice — stream `f.read(MAX+1)` tương đương kết quả, chặn OOM.
- Hạ severity: tool single-user chạy localhost; muốn khai thác phải **ghi được file
  GB vào `docs/`** — kẻ có quyền đó đã sở hữu máy, OOM là mối lo nhỏ nhất.
  Vẫn nhận fix vì chỉ 3 dòng, không rủi ro hồi quy.

### 5.6. Lỗi 6 (vòng lặp root thiếu check symlink thoát) — ĐÚNG MỘT PHẦN (nhận fix, hạ 🟦→ghi chú)
- Kỹ thuật đúng: vòng lặp root (`main.py:327-338`) không có `relative_to` check
  như vòng lặp `docs_dir` (`main.py:346-350`).
- Hạ severity: ảnh hưởng chỉ là **liệt kê tên** symlink trong `/api/docs`;
  đường đọc bị `resolve_doc` chặn 403 (`main.py:362+` gọi `resolve_doc` trước khi đọc).
  Muốn plant symlink cũng cần quyền ghi FS cục bộ (xem 5.5). Fix 3 dòng, nhận làm luôn
  cho đồng đều 2 vòng lặp.

### 5.7. Sai lệch 1 (gộp 7 commit thành 1) — XUNG ĐỘT QUY TẮC, không phải vi phạm kỷ luật
- Sự thật đúng: `40b00d3` = 34 files, +5277/−129, một commit duy nhất.
- Nhưng plan §9 (7 commit bisect) mâu thuẫn trực tiếp với **quy tắc Release Review của
  user** (ban hành sau, vẫn hiệu lực): *"`git add -A && git commit -m …` — 1 commit/release,
  không nhắc dọn `del_*` trong message"*. Người thực thi tuân rule mới hơn.
- Đề xuất chốt (chọn 1, hỏi user nếu cần): (a) giữ 1 commit/release như hiện tại,
  muốn bisect thì commit nháp trên branch riêng trước khi gộp; hoặc (b) sửa quy tắc
  release cho phép N commit nguyên tử + 1 commit release note. Không thể giữ cả hai.

### 5.8. Sai lệch 2 (prefix `🔖 v3.1.1` dùng 2 lần) — ĐÚNG MỘT PHẦN (sửa diễn đạt + đề xuất)
- Sửa diễn đạt: `git tag` trong repo hiện **chỉ có `v1.0.0`** — không tồn tại git tag
  `v3.1.1` nào để "tái sử dụng". Cái bị trùng là **tiền tố message** (`40b00d3` và
  `1e6474f` cùng mở đầu `🔖 v3.1.1:`).
- Vẫn đồng ý gây nhầm: đúng quy tắc user đã chốt (phase ≠ version, `docs/16` +
  ROADMAP §7: "chỉ đổi version khi user yêu cầu") thì commit Phase 4 **không nên mang
  prefix version chút nào**. Đề xuất: từ nay commit release không gắn `vX.Y.Z` trừ khi
  user yêu cầu bump version thật; CHANGELOG `[Unreleased]` đã đủ vai trò gom thay đổi.

### 5.9. Sai lệch 3 (26 checkbox `docs/18` chưa tick) — ĐÚNG, nhận nghi thức
- Kiểm chứng: `grep -c "- [ ]" docs/18_PHASE_4_PLAN.md` = 26, `"- [x]"` = 0.
- Nhận thiếu sót nghi thức; nhưng thông tin không mất: `docs/16` đã tick đóng Phase 4,
  CHANGELOG `[Unreleased]` liệt kê đủ 13 entries + checksum, test 155 xanh là bằng chứng
  thực thi. Tick 26 checkbox là việc 5 phút, làm cùng đợt vá 6 lỗi trên.

### 5.10. Về điểm số 8.8/10 — không tranh cãi số, chỉ ghi nhận 2 chi tiết kỹ thuật
- Task A viết exception là `!web/vendor/marked.min.js` (liệt kê từng file); thực tế
  `.gitignore` dùng `!web/vendor/` + `!web/vendor/*.min.js` — kết quả tương đương
  (cả 3 file tracked, `check-ignore` exit 1). Lỗi diễn đạt, không lỗi thực.
- Điểm Kỷ luật 7/10 gộp chung "1 commit" (thực ra là xung đột quy tắc, xem 5.7) với
  "checkbox chưa tick" (nghi thức 5 phút) — nếu tách riêng, mảng kỹ thuật/bảo mật/test
  của báo cáo vẫn đứng vững và đó mới là phần có giá trị nhất của review này.

### 5.11. Chốt phản biện
| # | Cáo buộc | Kết luận | Hành động |
|---|---|---|---|
| 1 | F5 tab Tài liệu trống | ĐÚNG (🟡) | Vá `init.js` |
| 2 | Thiếu fallback `<pre>` vendor | ĐÚNG | Vá `preview.js` + `docs.js` |
| 3 | Heuristic bỏ qua `.txt` chứa HTML | ĐÚNG | Vá `preview.js` |
| 4 | Unified diff bó 50% | ĐÚNG | Vá `app.css` + `diff.js` |
| 5 | `read_bytes` OOM | ĐÚNG 1 PHẦN (ghi chú) | Vá `fileops.py` (3 dòng) |
| 6 | Root loop thiếu check symlink | ĐÚNG 1 PHẦN (ghi chú) | Vá `main.py` (3 dòng) |
| D1 | 1 commit thay vì 7 | XUNG ĐỘT QUY TẮC | Chờ user chọn 5.7(a)/(b) |
| D2 | Prefix `v3.1.1` trùng | ĐÚNG 1 PHẦN | Bỏ prefix version khỏi commit tới |
| D3 | 26 checkbox chưa tick | ĐÚNG (nghi thức) | Tick cùng đợt vá |

