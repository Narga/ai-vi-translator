# 30. Đánh giá luồng Dự án → Biên dịch và UX tối giản

> **Trạng thái:** Ý kiến để review, chưa phải contract triển khai  
> **Ngày:** 27/09/2026  
> **Phạm vi:** Đánh giá hệ thống tài liệu hiện hành và lịch sử trong `docs/archive/`; không thay đổi code/API  
> **Chuẩn đối chiếu:** `00_PROJECT_MANIFESTO.md` là contract tối cao

## 1. Kết luận

Nhận định “trang quản lý dự án và trang biên dịch giống hai phần riêng biệt” là đúng.

Mô hình dữ liệu thực tế là quan hệ cha–con:

```text
Dự án
  └── Tài liệu
        ├── Nguồn
        ├── Kết quả AI
        └── Thao tác: gửi AI, biên tập, so sánh, lưu
```

Nhưng kiến trúc thông tin hiện tại biểu diễn gần giống hai khu vực ngang hàng:

```text
Dự án ↔ Biên dịch
```

Vì vậy người dùng phải rời nơi “quản lý dự án” để đến một khu “biên dịch”, rồi tiếp tục giữ trong đầu dự án nào đang được dùng. Đây không phải vấn đề framework hay tốc độ render; đây là vấn đề mental model và quyền sở hữu state.

**Khuyến nghị chính:**

> Không xây thêm trang Workbench chạy song song. Hãy biến Workspace/Biên dịch hiện tại thành **không gian làm việc bên trong dự án**.

Trang Dự án chỉ là cửa vào mỏng để tạo, mở, nhập/xuất và lưu trữ dự án. Sau khi mở một dự án, người dùng ở trong dự án đó để chọn tài liệu, gửi AI, xem và biên tập kết quả. “Biên dịch” là một hành động trên tài liệu, không phải một khu vực sản phẩm độc lập.

## 2. “Code tối giản” không đồng nghĩa “UX tối giản”

Hai mục tiêu này liên quan nhưng không thay thế nhau.

### 2.1. Code tối giản

Trong dự án này, code tối giản nên tiếp tục có nghĩa:

- backend stdlib + `httpx`;
- frontend vanilla, offline, không build step;
- không framework, queue, checkpoint, auth hoặc state server không cần thiết;
- một pipeline gửi–nhận, một error taxonomy, một nguồn config chuẩn;
- native browser và helper hiện có trước khi thêm thư viện;
- chỉ thêm dependency nhỏ khi nó giảm bug thực tế.

Đây là lựa chọn kỹ thuật đúng với ứng dụng local, một người dùng.

### 2.2. UX tối giản

UX tối giản phải được đo bằng:

- người dùng phải nhớ bao nhiêu context;
- phải đưa ra bao nhiêu quyết định lặp lại;
- phải chuyển trang/dialog bao nhiêu lần;
- có bao nhiêu trạng thái ẩn hoặc dễ hiểu sai;
- sau khi AI trả về, đường đến kết quả cần biên tập ngắn đến đâu;
- hệ thống có nói đúng điều vừa xảy ra hay không.

Một giao diện dùng vanilla JS, ít dependency và CSS đẹp vẫn có thể phức tạp nếu có nhiều tab, selection, dialog và cách lưu khác nhau. Ngược lại, thêm vài dòng frontend để luôn hiện dự án/tài liệu/cấu hình đang dùng có thể làm UX đơn giản hơn rất nhiều.

Điểm quan trọng là **không dùng thêm code để che một workflow phức tạp**. Cách tốt hơn là xóa workflow thừa trước:

- bỏ destination “Biên dịch” độc lập;
- không tạo `/workbench` song song;
- không giữ nhiều file-list;
- không bắt xác nhận lại cấu hình trong dialog cho một file;
- không dùng cùng một checkbox cho cả “tài liệu đang mở” và “batch selection”.

## 3. Đối chiếu các tài liệu hiện hành

### 3.1. Điều đã đi đúng hướng

Các thay đổi trong `25_*`, `28_*` và `29_*` đã sửa nhiều ma sát quan trọng:

- một file được gửi ngay, không qua dialog;
- kết quả thành công được auto-save và UI nói đúng nơi lưu;
- bỏ lần `/api/save` thừa;
- một project hiện hành, có guard khi editor còn nháp;
- gộp file-list, đưa công cụ file về cùng ngữ cảnh;
- có phím tắt gửi/lưu/tìm/đóng dialog;
- source/result cùng tên được xem như một cặp;
- provider/model/prompt vẫn explicit;
- không thêm checkpoint, background job hoặc editor framework.

Đây đều là cải tiến đúng vì giảm bước và giảm state, không chỉ “làm giao diện đẹp hơn”.

### 3.2. Điều còn ngược

1. **Dự án và Biên dịch vẫn là hai khái niệm điều hướng ngang hàng.** Trong thực tế mọi lần gửi AI đều thuộc một dự án.
2. **Trang Dự án quản lý vỏ dự án, còn nội dung dự án nằm ở Workspace.** Tên và vị trí khiến người dùng kỳ vọng sai.
3. **Nguồn và kết quả đang được trình bày gần như hai đối tượng ngang nhau**, trong khi nhu cầu thực tế là nguồn khá ổn định, kết quả AI mới là nơi người dùng dành phần lớn thời gian biên tập.
4. **Single-document và batch từng dùng chung selection.** `27_*` đã nhận ra đây là hai context khác nhau, nhưng giải pháp không nên là thêm một trang mới.
5. **Công cụ file từng trở thành khu vực riêng**, dù ghép/chia/convert/EPUB chỉ là hành động phụ trên file của dự án. `29_*` đang sửa đúng bệnh này.
6. **Tài liệu sống chưa hoàn toàn thống nhất.** `04_*` còn contract và endpoint tích lũy qua nhiều phase; `27_*` đề xuất Workbench song song; `29_*` lại tiếp tục thu gọn Workspace hiện có.

### 3.3. Đánh giá đề xuất Workbench trong `27_*`

Phần **mô hình UX** của Workbench là đúng:

- một tài liệu đang mở;
- source/result cùng context;
- cấu hình AI luôn nhìn thấy;
- một file gửi ngay;
- diff/find/preview là mode hoặc thao tác của tài liệu;
- batch là luồng phụ;
- một state owner rõ ràng.

Phần **cách triển khai** lại không tối giản:

- thêm `/workbench` song song;
- giữ UI cũ trong thời gian không xác định;
- tạo lại project list, file list, editor, API adapter, diff và state;
- có nguy cơ tạo hai đường gửi AI và hai nơi sửa cùng một lỗi;
- tăng gánh nặng nghiệm thu, tương thích và dọn legacy.

**Phán quyết:** giữ ý tưởng UX của `27_*`, bỏ ý tưởng tạo subsystem/trang song song. Áp dụng trực tiếp, từng bước nhỏ, vào Workspace hiện tại.

## 4. Mô hình sản phẩm đề xuất

### 4.1. Chỉ có hai cấp điều hướng chính

```text
Dự án
  → Không gian làm việc của dự án
```

**Trang Dự án** chỉ cần:

- tạo/mở dự án;
- metadata ngắn;
- tiến độ suy từ source/result;
- import/export/archive/xóa;
- tìm dự án nếu sau này số lượng thực sự lớn.

**Không gian làm việc của dự án** chứa:

- danh sách tài liệu;
- nguồn tham chiếu;
- kết quả AI để biên tập;
- prompt/provider/model;
- gửi/dừng/gửi lại;
- diff, tìm/thay, lưu và tải xuống;
- công cụ file phụ.

Không cần menu “Biên dịch” ngang hàng với “Dự án”. Có thể giữ implementation SPA và API hiện tại; điều cần đổi trước là nhãn, điều hướng và state ownership, không nhất thiết đổi route backend.

### 4.2. Một tài liệu logic

```text
document = tên tương đối
source   = sources/<tên>   hoặc chưa có
result   = results/<tên>   hoặc chưa có
```

Click tên tài liệu để mở. Checkbox chỉ xuất hiện khi người dùng chủ động bật chế độ nhiều file.

State tối thiểu:

```text
activeProject
activeDocument
sourceText + sourceSavedText
resultText + resultSavedText
provider + model + prompt
runStatus
batchSelection  # chỉ tồn tại khi batch mode bật
```

Không cần state riêng cho Projects, Workspace, Tools và Workbench cùng giữ bản sao của project/file selection.

## 5. Bố cục nên phản ánh nhu cầu thật

Mục tiêu chính không phải quản lý hay trộn nhiều file. Mục tiêu là kiểm tra và biên tập kết quả AI. Vì vậy không nên mặc định chia đều sự chú ý cho mọi khả năng.

```text
┌ Dự án hiện tại / Tài liệu hiện tại ─ Đổi dự án ───────────────┐
│ Danh sách      │ Nguồn tham chiếu │ Kết quả AI — vùng chính   │
│ tài liệu       │                  │                            │
│                │                  │                            │
├────────────────┴──────────────────┴────────────────────────────┤
│ Prompt · Provider · Model · số chunk · [Gửi AI] [Dừng]        │
│ Trạng thái ngắn / cảnh báo chất lượng / nơi đã lưu             │
└────────────────────────────────────────────────────────────────┘
```

Khuyến nghị:

- **Kết quả AI là vùng chính**, rộng hơn hoặc được ưu tiên focus.
- **Nguồn là vùng tham chiếu**, vẫn sửa/lưu được nhưng không chiếm ưu thế vì hiếm thay đổi.
- Khi đã có result, có thể cho phép thu gọn cột nguồn; không cần ẩn nguồn hoặc tạo trang riêng.
- Diff là mode của cặp tài liệu hiện tại, không phải destination mới.
- Terminal dài không cần luôn chiếm chỗ; trạng thái chính ở cạnh nút gửi, log chi tiết mở khi cần.
- Công cụ Ghép/Chia/Đổi dạng/EPUB nằm trong menu hoặc nhóm hành động phụ của danh sách file, không ngang cấp với Gửi AI.

Không nên biến giao diện thành IDE: không multi-tab document, layout kéo-thả, version history, panel framework hoặc command palette.

## 6. Luồng chính đề xuất

```text
Mở dự án
  → chọn tài liệu
  → xem/sửa nguồn nếu cần
  → thấy rõ prompt + provider + model hiệu lực
  → Gửi AI
  → theo dõi tiến độ ngay tại tài liệu
  → kết quả hoàn chỉnh tự lưu vào results/
  → biên tập kết quả
  → lưu thủ công phần đã sửa
```

Các quy tắc:

1. **Một file không mở dialog gửi.** Cấu hình hiệu lực đã hiển thị trên toolbar là xác nhận explicit.
2. **Nguồn đang dirty không được gửi bản cũ trên đĩa.** Cách ít code nhất là dùng endpoint save atomic hiện có trước khi gửi; có thể dùng hành động rõ “Lưu và gửi”, thay vì thêm payload nội dung mới vào API translate.
3. **Result đang dirty không được ghi đè ngầm.** Yêu cầu lưu hoặc bỏ thay đổi trước khi gửi lại.
4. **Thành công toàn bộ mới auto-save result.** Lỗi/hủy không ghi output dở, đúng manifesto.
5. **Sau auto-save, trạng thái phải nói rõ:** `Đã lưu vào results/<file>`.
6. **Sau khi người dùng sửa result**, chỉ còn trạng thái đơn giản `Đã sửa, chưa lưu` và nút `Lưu`.
7. **Batch là chế độ phụ**, không thay đổi tài liệu đang mở và không xuất hiện mặc định nếu không dùng.

## 7. Chất lượng, tốc độ và token

### 7.1. Chất lượng

Ưu tiên pipeline một tài liệu độc lập:

- không trộn nội dung nhiều file trong request mặc định;
- không phụ thuộc AI giữ marker để tách kết quả;
- cặp source/result luôn rõ;
- cảnh báo heuristic chỉ giúp người dùng chú ý, không tự quyết định thay người dùng;
- mở Diff ngay từ cảnh báo output bất thường;
- không thêm model thứ hai để chấm điểm hoặc tóm tắt tự động.

AI merge nhiều file có thể giảm phần prompt lặp lại nhưng làm tăng rủi ro gán sai output. Với nhu cầu nguồn ít thay đổi và không quản lý mix file, lợi ích token này không đáng để đặt ở luồng chính. Nếu giữ, nó nên là batch nâng cao có nhãn rủi ro rõ ràng, không phải lựa chọn mỗi lần gửi.

Cần phân biệt **AI merge mode** với công cụ **ghép file cơ học**. Công cụ ghép file vẫn có ích nhưng là hậu kỳ file, không phải cách dịch mặc định.

### 7.2. Tốc độ

- Giữ một phiên tuần tự và SSE trực tiếp.
- Không queue, worker hoặc concurrency mới.
- Không reload toàn trang/danh sách nếu chỉ cần cập nhật trạng thái một tài liệu; nhưng chỉ tối ưu khi code hiện tại thực sự gây chậm.
- Tốc độ cảm nhận chủ yếu đến từ ít click, không đổi context và progress ở đúng chỗ, không phải từ framework.

### 7.3. Token

Tối ưu token nên tập trung vào token hữu ích, không chỉ giảm token/request:

- chunk đủ lớn theo `max_chunk_chars` hiện có để tránh lặp prompt quá nhiều;
- trước khi gửi chỉ cần hiện số ký tự, số chunk và **ước lượng thô** nếu thật sự hữu ích; không xây hệ thống accounting;
- không tự chạy quality model, summary model hoặc retry ở tầng UI;
- không gửi lại vì người dùng vô tình dịch bản nguồn cũ;
- không trộn file làm kết quả sai rồi phải chạy lại;
- provider/model/prompt luôn hiển thị để tránh dùng nhầm cấu hình tốn tiền.

Ước lượng token là thông tin hỗ trợ, không nên trở thành dialog bắt buộc hay lời hứa về chi phí chính xác.

## 8. Điều nên giữ, bỏ và hoãn

### Giữ

- local, single-user, không auth;
- vanilla/offline/no-build;
- explicit provider/model/prompt, không fallback;
- atomic write, path guard, strict UTF-8;
- fail-fast, không partial output, không checkpoint;
- một project hiện hành và dirty guard;
- source/result cùng tên là một cặp nhưng lưu độc lập;
- auto-save kết quả AI hoàn chỉnh;
- editor native hiện có;
- keyboard shortcuts;
- plugin backend và các công cụ file hiện có;
- filesystem là nội dung chuẩn, SQLite là index/log.

### Bỏ hoặc không triển khai

- `/workbench` chạy song song với Workspace;
- destination “Biên dịch” độc lập với project;
- trang Công cụ và file-list thứ hai;
- generic frontend form engine cho bốn công cụ cố định;
- checkbox mặc định để mở một tài liệu;
- wizard chọn loại tác vụ — prompt đã đủ;
- AI merge nhiều file trong luồng chính;
- nhiều nơi đồng thời báo cùng một progress/log;
- tư duy “zero dependency bằng mọi giá”. Manifesto cho phép lib nhỏ khi giảm bug thật.

### Hoãn đến khi có bằng chứng

- CodeMirror/Monaco;
- checkpoint/resume;
- version history;
- nhiều tài liệu mở đồng thời;
- layout kiểu IDE;
- autosave liên tục nội dung người dùng sửa;
- nhớ cấu hình riêng từng project nếu việc chọn lại chưa thực sự gây phiền;
- token/cost accounting chi tiết;
- progress từng file rất chi tiết cho batch/plugin;
- API mới chỉ để phục vụ cách bố trí UI mới.

## 9. Lộ trình tối giản đề xuất

### Bước 0 — chốt tài liệu

- Quyết định rõ Workspace là không gian làm việc của project.
- Sửa hoặc đánh dấu superseded phần “trang Workbench song song” trong `27_*`.
- Rà `04_*` để loại contract trùng/cũ trước khi lấy làm tiêu chí thi công.
- Hoàn tất dọn `#v-tools` theo `29_*` trước khi mở thêm thay đổi UX.

### Bước 1 — sửa kiến trúc thông tin, chưa đổi API

- Trang Dự án mở thẳng project workspace.
- Bỏ/đổi nhãn menu “Biên dịch” độc lập.
- Luôn hiện project và document hiện tại.
- Dùng một file-list và một active document.

Đây là bước có lợi UX lớn nhất với rủi ro kỹ thuật thấp nhất.

### Bước 2 — ưu tiên biên tập kết quả

- Làm result thành pane chính, source thành pane tham chiếu có thể thu gọn.
- Gom progress/cancel/status cạnh nút gửi.
- Dirty state và nơi đã lưu phải luôn rõ.
- Diff/find/preview hoạt động trong context tài liệu hiện tại.

### Bước 3 — tách single và batch

- Click tên mở tài liệu; không dùng checkbox cho việc này.
- Chỉ hiện checkbox khi bật batch mode.
- Batch selection không thay active document.
- AI merge mode, nếu giữ, đặt trong advanced batch và cảnh báo rủi ro marker.

### Bước 4 — giảm ưu thế của công cụ phụ

- Ghép/Chia/Đổi dạng/EPUB dùng chung file-list nhưng nằm ở nhóm hành động phụ.
- Không thêm engine/plugin UI mới.
- Chỉ giữ dialog khi tác vụ thật sự cần input hoặc xác nhận phá hủy.

Mỗi bước nên được test tay bằng dữ liệu thật trước khi sang bước tiếp theo; không cần dựng prototype ứng dụng thứ hai.

## 10. Tiêu chí nghiệm thu UX

Một thay đổi chỉ được xem là làm UX tối giản hơn nếu đạt phần lớn tiêu chí sau:

- từ danh sách dự án đến lúc gửi một tài liệu không quá 3 hành động rõ ràng;
- luôn biết đang ở project và document nào;
- không thể vô tình gửi bản nguồn cũ khi editor đang dirty;
- provider/model/prompt hiệu lực luôn nhìn thấy trước khi gửi;
- AI xong thì result hiện ngay và nói đúng nơi đã lưu;
- sửa result không tạo nguy cơ ghi đè source;
- Diff mở trên chính cặp tài liệu đang làm;
- thao tác một tài liệu không cần checkbox hoặc dialog trung gian;
- batch không thay active document;
- không có hai file-list, hai project selector hoặc hai pipeline gửi AI;
- không thêm dependency, API hoặc state server nếu chỉ thay đổi bố cục;
- luồng lỗi vẫn đúng: dừng, không partial output, người dùng chủ động gửi lại.

## 11. Quyết định đề xuất để review

1. **Chọn Workspace hiện tại làm đích hợp nhất**, không tạo `/workbench` song song.
2. **Dự án là context cha**, Biên dịch/Gửi AI là hành động của tài liệu.
3. **Kết quả AI là vùng biên tập chính**, nguồn là tham chiếu có thể chỉnh sửa.
4. **Một tài liệu là luồng mặc định; batch là chế độ phụ.**
5. **Không đặt AI merge nhiều file ở luồng chính** vì chất lượng và khả năng kiểm soát quan trọng hơn phần prompt token tiết kiệm được.
6. **Tối giản bằng cách xóa state và chuyển context**, không bằng cách thay framework hoặc dựng thêm một UI mới.

Nếu sáu quyết định này được duyệt, bước tiếp theo hợp lý là sửa `27_*` thành kế hoạch cải tiến Workspace hiện tại, đồng thời cập nhật `04_*`, `BACKLOG.md` và `ROADMAP.md` trước khi thay đổi code.