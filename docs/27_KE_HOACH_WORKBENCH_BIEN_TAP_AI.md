# 27. Kế hoạch Workbench biên tập & xử lý AI

> **Trạng thái:** ĐÃ BỊ THAY THẾ (SUPERSEDED) ngày 27/09/2026 bởi `docs/30_*` và `docs/32_*`.  
> **Lý do:** Kế hoạch xây dựng `/workbench` song song bị bác bỏ để tránh "Hội chứng hệ thống thứ hai" (Second-System Syndrome) và phân mảnh trải nghiệm. Thay vào đó, toàn bộ cải tiến về luồng tài liệu, biên tập kết quả và tối giản giao diện được hợp nhất trực tiếp vào Workspace hiện tại trên branch `refactor/webui-unified-workspace` (theo `docs/32_*`).  
> **Ngày lập:** 19/09/2026 — Lưu trữ làm tài liệu đối chiếu lịch sử thiết kế.

## 1. Kết luận đề xuất

UI hiện tại đang tổ chức theo nhiều tab và nhiều khối chức năng: Dự án, Biên dịch,
Công cụ, Nguồn, Kết quả, các dialog gửi/preview/diff. Người dùng phải nhớ trạng
thái nằm ở đâu và cùng một file có thể được chọn ở nhiều nơi khác nhau.

Đề xuất xây dựng một trang mới có tên tạm là **Workbench**:

~~~text
┌──────────────────────────────────────────────────────────────┐
│ Dự án · Tài liệu · Prompt · Provider · Model · [Xử lý AI]    │
├───────────────┬──────────────────────┬───────────────────────┤
│ Tài liệu       │ Nội dung gốc         │ Kết quả AI             │
│ danh sách file │ editor nguồn         │ editor kết quả         │
├───────────────┴──────────────────────┴───────────────────────┤
│ trạng thái · tiến độ · cảnh báo · [Lưu nguồn] [Lưu kết quả]  │
└──────────────────────────────────────────────────────────────┘
~~~

Một lần chỉ tập trung vào **một tài liệu đang mở**. Batch processing là hành động
riêng từ danh sách, không làm trạng thái của tài liệu đang mở trở nên khó hiểu.

Tên “Kết quả AI” thay cho “Bản dịch” để trang phục vụ cả dịch, viết lại, tóm tắt,
hiệu đính, chuyển phong cách hoặc bất kỳ prompt xử lý văn bản nào.

## 2. Nguyên tắc

Kế hoạch kế thừa 00_PROJECT_MANIFESTO:

- Một người dùng, ưu tiên local; không thêm tài khoản, phân quyền, vault, audit
  bảo mật hoặc cơ chế chống người dùng tự làm sai.
- Không checkpoint, resume ngầm hoặc job nền. Lỗi thì dừng rõ ràng; người dùng
  chủ động gửi lại từ đầu.
- Provider, model và prompt luôn hiển thị rõ, được chọn explicit, không fallback.
- Backend stdlib + httpx, frontend vanilla, offline-capable, không build step,
  không CDN bắt buộc.
- Đợt đầu không đổi API. Trang mới dùng lại API hiện có; endpoint mới chỉ thêm
  khi thật sự cần và phải có contract/test.
- Kết quả AI hoàn tất vẫn auto-save theo hiện tại, nhưng UI phải nói đúng.
  Nút lưu thủ công dành cho nội dung người dùng đang biên tập.
- Không đoán ý định người dùng. Hành động có tác động phải có tên nút, trạng thái
  và thông báo rõ.

## 3. Mô hình đơn giản hóa

### 3.1. Một tài liệu đang làm

Workbench chỉ giữ một state object duy nhất:

~~~text
project hiện tại
  └── document hiện tại
        ├── source: nội dung gốc trên đĩa / bản đang biên tập
        ├── result: nội dung AI xử lý trên đĩa / bản đang biên tập
        ├── prompt + provider + model
        ├── dirty source / dirty result
        └── trạng thái run
~~~

Không duy trì đồng thời các selection và trạng thái tương đương ở nhiều module.
Mỗi trạng thái có một chủ sở hữu.

### 3.2. Source và result

- Source nằm ở sources/; kết quả AI nằm ở results/.
- Cùng tên tương đối là một cặp để xem cạnh nhau.
- File chỉ có source hoặc chỉ có result vẫn mở được; UI báo rõ bên còn thiếu.
- Không dùng kết quả AI để ghi đè source nếu chưa có hành động rõ ràng.

### 3.3. Luồng chính

~~~text
chọn tài liệu
  → đọc/chỉnh source
  → chọn prompt/provider/model
  → Xử lý AI
  → xem tiến độ
  → xem/biên tập result
  → so sánh source/result
  → lưu hoặc xử lý lại
~~~

Không mở dialog bắt buộc cho một file. Diff, preview, find/replace và rename hoạt
động trong context tài liệu hiện tại, không bắt người dùng chuyển sang hệ thống
tab khác.

## 4. Bố cục và hành vi

### 4.1. Thanh trên cùng

Chỉ gồm:

1. project hiện tại và nút Đổi project;
2. tài liệu đang mở;
3. prompt xử lý;
4. provider;
5. model;
6. nút chính Xử lý AI;
7. nút Dừng khi đang chạy.

Không có nút Tải danh sách file. Danh sách tự tải khi project thay đổi, có nút
reload nhỏ khi cần đọc lại từ đĩa.

### 4.2. Cột tài liệu

Có ô lọc tên, filter Tất cả / Có source / Có result / Đang sửa, danh sách file,
trạng thái ngắn (mới, đã xử lý, đã sửa, thiếu source, thiếu result), upload source
và tạo file mới.

Click tên file để mở. Checkbox chỉ xuất hiện khi người dùng bật chế độ xử lý nhiều
file; không dùng checkbox cho thao tác mở.

### 4.3. Hai editor

Hai panel luôn có tiêu đề:

- Nội dung gốc: chỉnh sửa và lưu riêng.
- Kết quả AI: chỉnh sửa và lưu riêng.

Mỗi panel có Lưu, Tải xuống, Làm mới từ đĩa và Xóa nội dung đang sửa khi có dirty
flag. Không có nút Lưu vào file sau khi AI xong nếu server đã auto-save; status ghi
rõ Đã lưu kết quả vào results/<file>.

Ban đầu dùng textarea/contenteditable hiện có. Chỉ thêm CodeMirror hoặc thư viện
tương tự khi test chứng minh textarea gây lỗi thực tế với nội dung dài hoặc IME
tiếng Việt.

### 4.4. So sánh

Nút So sánh chuyển vùng tài liệu giữa:

- Song song: source trái, result phải, cuộn đồng bộ đơn giản;
- Diff: highlight dòng/đoạn khác nhau bằng thư viện diff đã vendor.

Không mở trang diff riêng. Diff là một mode của tài liệu hiện tại. Mặc định so
sánh source/result cùng tên; nếu chọn file khác, tên file đó phải hiện trên tiêu đề.

### 4.5. Xử lý AI

Khi bấm Xử lý AI:

- source dirty: hỏi một lần Lưu và xử lý hoặc Hủy;
- result dirty: không tự ghi đè; yêu cầu Lưu hoặc Bỏ thay đổi;
- hiển thị số chunk, provider, model và prompt trước khi gửi;
- tiến độ và cancel nằm cạnh nút chính;
- hoàn tất thì auto-save result và cập nhật danh sách.

Không có resume. Không tự retry theo ý UI. Chính sách retry/key hiện tại vẫn do
backend thực hiện theo manifesto.

## 5. Quản lý và biên tập

### 5.1. Một tài liệu

Đợt đầu cần: đổi tên, xóa, upload, tải source/result xuống, lưu source, lưu
result, xử lý lại, diff và find/replace trong panel đang chọn.

Dùng endpoint hiện tại nếu có. Không tạo asset manager, version manager hoặc lịch
sử chỉnh sửa mới.

### 5.2. Nhiều file

Batch là chế độ phụ, mở bằng Xử lý nhiều file:

- checkbox xuất hiện;
- hiển thị Đã chọn N file;
- batch không thay đổi editor đang mở;
- từng kết quả auto-save theo chính sách hiện tại;
- danh sách cập nhật trạng thái sau khi xong.

Không dùng selection batch chung với selection của tài liệu đang mở. Đây là hai
ngữ cảnh khác nhau và phải có state riêng, có tên rõ ràng.

### 5.3. Không khóa vào “dịch”

Dùng các nhãn Prompt xử lý, Kết quả AI và Xử lý AI. Prompt mặc định vẫn có thể là
prompt dịch để giữ trải nghiệm hiện tại. Không thêm wizard chọn loại tác vụ; prompt
đã là cơ chế mở rộng đủ đơn giản.

## 6. Chạy song song

### 6.1. Entry point mới

Tạo entry point mới, ví dụ /workbench. Thêm link Workbench (thử nghiệm) vào menu.
Trang hiện tại vẫn là mặc định cho đến khi Workbench vượt qua cổng nghiệm thu.

Trang mới có thể dùng chung CSS, vendor diff/preview, API client và helper an toàn,
nhưng không dùng chung state của workspace.js và tools.js nếu làm hai trang phụ
thuộc lẫn nhau.

### 6.2. Ranh giới code

~~~text
web/workbench.html
web/css/workbench.css
web/js/workbench.js
web/js/workbench_state.js
web/js/workbench_api.js
web/js/workbench_editor.js
web/js/workbench_diff.js
~~~

Giai đoạn đầu không cần translate_service mới để chứng minh UX. Dùng API hiện có.
Nếu thiếu metadata hoặc lưu editor, thêm endpoint nhỏ, giữ contract và viết test.

State tối thiểu gồm project, document, source, result, config (provider/model/prompt),
run (status/progress/cancelable) và batch (enabled/selected). Không lưu bản sao nội
dung ở nhiều module ngoài state và value thực tế của editor.

## 7. Lộ trình

### Giai đoạn 0 — prototype tĩnh

- Tạo workbench.html với dữ liệu giả.
- Kiểm tra laptop và màn hình hẹp.
- Kiểm tra người dùng hiểu source/result, save, process, compare mà không cần hướng dẫn.
- Không gọi AI, không sửa API.

**Cổng:** mở file giả → sửa source → xem result → diff mà không chuyển trang.

### Giai đoạn 1 — đọc và biên tập

- Nối project/file list với API hiện có.
- Mở source/result theo cặp.
- Lưu riêng, dirty flag, reload và download.
- Thêm link vào menu.

**Cổng:** sửa source rồi reload vẫn đúng; sửa result không ghi đè source; xóa/đổi
tên vẫn dùng guard hiện tại.

### Giai đoạn 2 — xử lý một file

- Nối provider/model/prompt.
- Gửi một file không qua dialog bắt buộc.
- Hiển thị tiến độ, cancel, lỗi và auto-save.
- Cập nhật result/editor/file list sau khi hoàn tất.

**Cổng:** test một file, lỗi giữa chunk, cancel giữa request, chạy lại từ đầu; không
có output partial và không mất source.

### Giai đoạn 3 — so sánh và chỉnh sửa

- Diff mode trong cùng trang.
- Preview Markdown khi cần.
- Find/replace trong panel hiện tại.
- Cmd/Ctrl+Enter, Cmd/Ctrl+S, Cmd/Ctrl+F, Esc.

**Cổng:** diff đúng; Cmd+S không mở Save Webpage; Unicode và tiếng Việt giữ nguyên.

### Giai đoạn 4 — batch và quản lý

- Batch riêng.
- Đổi tên, xóa, upload, lọc và trạng thái file.
- Batch selection không ảnh hưởng tài liệu đang mở.

**Cổng:** xử lý 2 file, một lỗi và một thành công; trạng thái từng file đúng;
editor đang mở không đổi ngoài ý muốn.

### Giai đoạn 5 — đánh giá thay thế

Dùng Workbench với tài liệu thật, ghi lại số click, lỗi thao tác, trạng thái gây
nhầm và thời gian hoàn thành. Chỉ sửa điểm cản trở thực tế.

Sau nghiệm thu, chọn: Workbench thay thế hoàn toàn; Workbench thành mặc định còn
trang cũ ở /legacy-workspace; hoặc giữ cả hai nếu không gây nhầm. Không xóa trang
cũ trước quyết định này.

## 8. Tiêu chí thành công

- Mở project, chọn file và bắt đầu xử lý trong tối đa 3 thao tác rõ ràng.
- Source và result luôn trong cùng một context.
- Lưu riêng source/result, không ghi đè nhầm.
- Xử lý được bất kỳ prompt văn bản nào, không bị khóa vào chữ dịch.
- AI xong thì UI nói đúng file đã lưu ở đâu.
- Diff mở ngay trên tài liệu đang làm.
- Batch không làm rối tài liệu đơn.
- Khi lỗi, người dùng biết bước tiếp theo; không có trạng thái treo hoặc thông báo
  mâu thuẫn.
- pytest tests/ -q, node --check các file mới và test browser chính đều xanh.
- Không có checkpoint, auth, multi-user, provider fallback hoặc build dependency mới.

## 9. Không làm

- Không version/history đầy đủ.
- Không lưu từng chunk để resume.
- Không queue nền hoặc tự chạy khi người dùng không bấm.
- Không tự chọn model, đổi prompt hoặc sửa source.
- Không workflow duyệt, xuất bản hoặc CMS.
- Không bảo mật dành cho public multi-user.
- Không chuyển sang framework.
- Không refactor main.py, BaseAIClient hoặc database chỉ vì trang mới tồn tại;
  chỉ refactor khi test chứng minh cần thiết.

## 10. Cần user review

1. Tên và URL: Workbench /workbench hay tên khác.
2. Source/result cạnh nhau mặc định trên laptop hay chuyển mode trên màn hình hẹp.
3. Kết quả AI auto-save ngay như hiện tại hay chỉ lưu sau xác nhận.
4. Sau khi đạt, giữ workspace cũ ở URL legacy hay xóa.

Khuyến nghị: /workbench, cạnh nhau, giữ auto-save kết quả, giữ trang cũ ở URL
legacy ít nhất một vòng test thực tế.

