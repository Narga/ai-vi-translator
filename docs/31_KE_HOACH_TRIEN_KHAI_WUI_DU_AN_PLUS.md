# 31. Kế hoạch triển khai `wui/` — Dự án+ và không gian biên tập AI

> **HỦY — không triển khai; `wui/` không tồn tại.** (cập nhật 27/12/2026)  
> Thay thế bởi `docs/32_KE_HOACH_CAI_TAO_TRUC_TIEP_WEBUI_TREN_BRANCH_MOI.md` (cải tạo trực tiếp `web/`, đã hoàn tất trong v3.7.0). Giữ file làm hồ sơ lịch sử.
>
> **Trạng thái gốc:** Kế hoạch để review, chưa thi công  
> **Ngày:** 27/09/2026  
> **Mục tiêu:** Tạo UI mới hoàn toàn trong `wui/`, dùng nguyên backend/API hiện tại; thử nghiệm trên branch riêng, chỉ thay UI cũ sau khi qua đủ cổng nghiệm thu  
> **Chuẩn đối chiếu:** `00_PROJECT_MANIFESTO.md` và đánh giá `30_DANH_GIA_LUONG_DU_AN_BIEN_DICH_VA_UX_TOI_GIAN.md`

---

## 1. Quyết định kiến trúc

### 1.1. Tên sản phẩm trong UI

Tên tạm trong kế hoạch: **Dự án+**.

Không tạo một trang “Biên dịch+” ngang hàng. Sau khi mở dự án, người dùng vào **không gian làm việc của dự án**, nơi gửi AI chỉ là một thao tác của tài liệu.

```text
Dự án+
  └── Không gian làm việc
        ├── Danh sách tài liệu
        ├── Nguồn tham chiếu
        ├── Kết quả AI để biên tập
        └── Prompt · Provider · Model · Gửi AI
```

### 1.2. Backend

- Giữ nguyên toàn bộ API nghiệp vụ hiện có.
- Không đổi schema config, DB, error taxonomy, SSE event hoặc path workspace.
- Không tạo backend mới, API version mới, proxy hoặc framework.
- Chỉ cho phép thay đổi nhỏ trong `main.py` để phục vụ static file `wui/` cùng origin trong thời gian thử nghiệm.
- UI mới không gọi API chưa tồn tại.
- Nếu trong thi công phát hiện cần API mới, dừng tại cổng review; không tự mở rộng scope.

### 1.3. Frontend

- Toàn bộ HTML/CSS/JS mới nằm trong `wui/`.
- Không import, symlink hoặc đọc runtime từ `web/`.
- Vanilla HTML/CSS/ES modules.
- Không npm, bundler, TypeScript, framework hoặc CDN.
- MVP không dùng thư viện vendor.
- Dùng `<textarea>` cho source/result; không dùng `contenteditable`, CodeMirror hoặc Monaco.
- Dựng dữ liệu động bằng DOM API và `textContent`; không dùng inline `onclick`.
- Một object state; không event bus, store framework hoặc class hierarchy.

### 1.4. Chiến lược thay thế an toàn

Trong branch thử nghiệm:

```text
/       → UI cũ trong web/
/wui/   → UI mới trong wui/
/api/*  → backend hiện tại, dùng chung cho cả hai
```

Chỉ khi UI mới qua cổng nghiệm thu cuối:

```text
/       → UI mới trong wui/
web/    → xóa
/wui/   → có thể redirect về / hoặc bỏ alias sau một release
```

Không giữ hai UI lâu dài sau merge. Giai đoạn chạy song song chỉ là cơ chế test và rollback trên branch.

---

## 2. Phạm vi tính năng

## 2.1. P0 — Bắt buộc trước khi dùng thử

### Dự án

- Liệt kê dự án dạng card hoặc danh sách gọn.
- Hiện tên, tác giả, mô tả ngắn và tiến độ `done/sources`.
- Tạo dự án.
- Mở dự án.
- Sửa metadata; xử lý đúng trường hợp backend trả slug mới.
- Xóa dự án với xác nhận rõ.
- Ghi nhớ dự án cuối bằng namespace `wui.project`.
- Project stale phải đưa người dùng về danh sách dự án, không giữ state ma.

### Tài liệu

- Một danh sách tài liệu logic, hợp từ `sources[] ∪ results[]`.
- Mỗi dòng cho biết: có nguồn, có kết quả, đang mở, đang sửa.
- Click tên để mở; không cần checkbox.
- Upload một hoặc nhiều file vào `sources/`.
- Mở source/result cùng tên, kể cả khi thiếu một phía.
- Lưu source và result độc lập qua `/api/save`.
- Đổi tên cả cặp source/result theo mặc định.
- Xóa cả cặp theo mặc định, có xác nhận.
- Copy và tải nội dung source/result đang mở.
- Dirty guard khi đổi tài liệu, đổi dự án, reload hoặc đóng tab.

### Gửi AI

- Chọn provider rõ ràng.
- Chọn model rõ ràng; cho nhập custom model nếu API trả fallback/thiếu model mong muốn.
- Chọn prompt.
- Hiện số ký tự, số chunk và token ước lượng thô từ `/api/chunks`.
- Một tài liệu gửi ngay, không dialog.
- Source dirty: nút chính đổi nghĩa thành **Lưu và gửi** hoặc tự chạy chuỗi save → translate sau một xác nhận rõ; tuyệt đối không gửi bản cũ trên đĩa.
- Result dirty: không ghi đè ngầm; yêu cầu Lưu hoặc Bỏ thay đổi trước khi gửi lại.
- Đọc POST SSE đầy đủ: `progress`, `chunk`, `done`, `error`.
- Dừng request bằng `/api/translate/cancel`.
- Chỉ event `done` mới được coi là thành công.
- Sau `done`, đọc lại result từ server; không gọi `/api/save` lần nữa.
- Lỗi/hủy: giữ result đang sửa, không giả báo đã lưu.
- Hiện warning chất lượng backend trả về; không tự sửa output.

### Cấu hình đủ để app tự sử dụng được

- Xem provider hiện có.
- Sửa full API key đúng contract local single-user.
- Chọn default model và thinking level khi phù hợp.
- Sửa `max_chunk_chars`, `api_delay_seconds`, `timeout_seconds`, `default_prompt`.
- Thêm provider OpenAI-compatible tối thiểu.
- Không cần model-info/quota dashboard trong P0.

### Phím tắt

- `Cmd/Ctrl+Enter`: Gửi AI.
- `Cmd/Ctrl+S`: lưu pane đang focus.
- `Esc`: đóng dialog hiện tại.
- Không chiếm `Cmd/Ctrl+F` trong P0; để tìm kiếm native của trình duyệt cho tới khi có find UI thật.

## 2.2. P1 — Bắt buộc trước khi thay UI cũ

### Portability dự án

- Import ZIP với policy `cancel`, sau conflict mới cho chọn `rename` hoặc `replace`.
- Export ZIP.
- Archive project với thông báo rõ: tạo ZIP nội bộ rồi xóa project đang hoạt động.
- Danh sách archive, tải, restore và xóa archive.

### Prompt tối thiểu

- Danh sách prompt.
- Xem/sửa/lưu prompt.
- Tạo, đổi tên và xóa prompt.
- Không xóa/đổi tên prompt mặc định.
- Dirty guard khi đổi prompt.
- Không port prompt backup vào project ở vòng đầu.

### Biên tập kết quả

- Tìm/thay trong tài liệu đang mở bằng code browser nhỏ, không gọi backend.
- Hỗ trợ chuỗi thường; regex chỉ thêm nếu test đầy đủ.
- Hiện số ký tự/từ/token ước lượng cho result.
- Pane result rộng hơn source; source có thể thu gọn.
- Trạng thái rõ: `Đã lưu`, `Đã sửa, chưa lưu`, `AI đang xử lý`, `AI đã lưu vào results/<file>`.

### Batch tuần tự tối thiểu

- Nút **Xử lý nhiều file** mới làm checkbox xuất hiện.
- Selection batch chỉ chứa source file và không thay active document.
- Gọi `/api/translate` tuần tự từng file.
- Mặc định dừng ở file lỗi.
- Không có tùy chọn skip-error trong vòng đầu.
- Cancel luôn dừng cả batch.
- Không dùng `/api/translate/merge`.

### Công cụ file cố định

Chỉ giữ bốn action hiện có trong menu phụ, không dựng generic plugin UI:

- Ghép file cơ học.
- Chia file.
- Đổi định dạng.
- Tạo EPUB.

Mỗi action có form tĩnh nhỏ, gọi đúng endpoint plugin hiện hành. Không có trang Công cụ riêng.

## 2.3. P2 — Chỉ làm nếu test thực tế chứng minh cần

- Diff source/result.
- Preview Markdown/HTML.
- Find/replace toàn project.
- Batch rename.
- Nhật ký AI/tool.
- Model metadata/quota chi tiết.
- Bật/tắt plugin trong UI.
- Restart server trong UI.
- Trang đọc tài liệu nội bộ.
- Prompt bổ sung nhiều file.
- AI merge nhiều file.

P2 không chặn việc thay UI cũ trừ khi người dùng xác nhận một mục là bắt buộc trong công việc thực tế.

## 2.4. Không làm

- Auth, multi-user, cloud sync.
- Checkpoint/resume.
- Queue hoặc background worker.
- Autosave liên tục nội dung đang biên tập.
- Version history.
- Multi-document tabs.
- Layout kéo-thả kiểu IDE.
- Generic plugin form engine.
- Generic router/store/component framework.
- Model thứ hai để chấm điểm/tóm tắt.
- Tự fallback provider/model/prompt.
- Tự trộn nhiều file để “tối ưu token”.

---

## 3. Cấu trúc file đích

Chỉ tạo module khi giai đoạn tương ứng bắt đầu.

```text
wui/
├── index.html
├── css/
│   └── app.css
└── js/
    ├── api.js          # JSON request + upload + POST SSE
    ├── state.js        # state duy nhất + dirty helpers
    ├── projects.js     # project list/CRUD/import/archive
    ├── workspace.js    # document/editor/translate/batch
    ├── settings.js     # provider/key/prefs
    ├── prompts.js      # chỉ thêm ở P1
    ├── filetools.js    # chỉ thêm ở P1
    └── app.js          # boot, bind event, view switch, shortcuts
```

Test mới:

```text
tests/
├── test_wui_static.py
├── test_wui_hygiene.py
├── test_wui_boot.mjs
├── test_wui_state.mjs
├── test_wui_api.mjs
└── test_wui_sse.mjs
```

Không copy `web/css/app.css` hoặc các file `web/js/*.js` nguyên khối. Chỉ tham khảo hành vi và port phần thật sự còn dùng.

---

## 4. Mô hình màn hình

## 4.1. View Dự án+

```text
┌ Dự án+ ───────────────────────────── [+ Tạo] [Nhập ZIP] [Kho] ┐
│ Tìm theo tên (chỉ thêm nếu project thực tế đủ nhiều)          │
│                                                               │
│ Tên dự án        Tác giả       12/20       [Mở] [⋯]           │
│ Tên dự án khác   —              3/3        [Mở] [⋯]           │
└───────────────────────────────────────────────────────────────┘
```

Menu `⋯` chứa sửa metadata, export, archive và xóa. Hành động phá hủy luôn có dialog xác nhận mô tả hậu quả.

## 4.2. Không gian làm việc

```text
┌ Dự án+ / Tên dự án ─ [Đổi dự án] [Thông tin] [Cài đặt] ──────┐
│ Prompt      Provider      Model          3 chunk · ~4.2k token│
│                                      [Gửi AI] [Dừng]          │
├───────────────┬───────────────────┬────────────────────────────┤
│ Tài liệu      │ Nguồn             │ Kết quả AI                 │
│ + Tải nguồn   │ [Lưu] [Thu gọn]   │ [Lưu] [Copy] [Tải]        │
│               │                   │                            │
│ chương-01.md  │ textarea          │ textarea                   │
│ chương-02.md  │                   │                            │
│               │                   │                            │
├───────────────┴───────────────────┴────────────────────────────┤
│ Chunk 2/3 · attempt 1 · key 1/2 · Đang nhận…                  │
└───────────────────────────────────────────────────────────────┘
```

### Responsive

- `>= 1180px`: ba cột, result rộng nhất.
- `820–1179px`: file list thu gọn được; source/result vẫn cạnh nhau.
- `< 820px`: file list thành drawer; editor chuyển tab `Nguồn | Kết quả` nhưng vẫn cùng document context.
- Không thêm JS resize framework; dùng CSS media query và một nút toggle nhỏ.

---

## 5. State contract

`state.js` giữ đúng một object có shape ổn định:

```js
export const state = {
  view: "projects",                    // projects | workspace
  projects: [],
  project: null,                        // {slug,title,author,description}
  documents: [],                        // [{name,hasSource,hasResult}]
  activeDocument: null,                 // name hoặc null
  source: { value: "", saved: "", exists: false },
  result: { value: "", saved: "", exists: false },
  config: {
    providers: [],
    providerId: "",
    models: [],
    model: "",
    prompts: [],
    prompt: "",
  },
  estimate: { chars: 0, chunks: 0, tokens: 0 },
  run: {
    status: "idle",                    // idle | starting | running | cancelling | error
    file: null,
    chunk: 0,
    chunks: 0,
    attempt: 0,
    key: 0,
    keys: 0,
    message: "",
  },
  batch: { enabled: false, selected: new Set(), index: 0, total: 0 },
};

export const sourceDirty = () => state.source.value !== state.source.saved;
export const resultDirty = () => state.result.value !== state.result.saved;
export const anyDirty = () => sourceDirty() || resultDirty();
```

### Bất biến

1. Đổi project luôn clear document/editor/batch/run state.
2. Đổi document chỉ xảy ra sau khi dirty guard đã xử lý.
3. `activeDocument` không phụ thuộc batch selection.
4. `run.status !== "idle"` khóa thao tác đổi tên/xóa/upload/save xung đột.
5. `done` mới cập nhật `result.saved` từ dữ liệu đọc lại trên server.
6. `error`/cancel không thay baseline đã lưu.
7. Provider/model/prompt gửi đi phải đúng giá trị đang hiển thị.
8. Local storage chỉ giữ slug project và preference giao diện, không lưu nội dung editor hoặc API key.

---

## 6. API contract UI sẽ dùng

## 6.1. P0

| Tính năng | Endpoint |
|---|---|
| Health | `GET /api/health` |
| List/create project | `GET/POST /api/projects` |
| Project info | `GET/PUT /api/projects/{slug}/info` |
| Delete project | `DELETE /api/projects/{slug}` |
| List documents | `GET /api/projects/{slug}/files` |
| Read source/result | `GET /api/projects/{slug}/file?filename=&side=` |
| Upload source | `POST /api/projects/{slug}/upload?side=sources` |
| Save source/result | `POST /api/save` |
| Rename document pair | `POST /api/projects/{slug}/rename` không truyền `side` |
| Delete document pair | `DELETE /api/projects/{slug}/files?filename=` không truyền `side` |
| Chunk estimate | `GET /api/chunks?project=&file=` |
| Prompt list | `GET /api/prompts` |
| App prefs | `GET/PUT /api/settings` |
| Providers | `GET /api/settings/providers` |
| Models | `GET /api/settings/models?provider_id=` |
| Save provider/key/model | `POST /api/settings/save` |
| Add provider | `POST /api/settings/providers` |
| Translate | `POST /api/translate` |
| Cancel | `POST /api/translate/cancel` |

## 6.2. P1

| Tính năng | Endpoint |
|---|---|
| Import/export | `POST /api/projects/import`, `GET /api/projects/{slug}/export` |
| Archive | `POST /api/projects/{slug}/archive` |
| Archive store | `GET /api/archives`, `GET /api/archives/download`, `POST /api/archives/restore`, `DELETE /api/archives` |
| Prompt CRUD | `GET/PUT/DELETE /api/prompts/{name}`, `POST /api/prompts/rename` |
| Plugins fixed UI | `GET /api/plugins`, `POST /api/plugins/{id}/{action}`, plugin download |

### Không dùng trong luồng chính

- `/api/translate/merge`.
- `/api/projects/{slug}/rename-batch`.
- `/api/find-replace` cho đến khi có UX preview/confirm phù hợp.
- `/api/projects/{slug}/reindex`.
- `/api/history`, `/api/docs`, `/api/restart`.

---

## 7. Mã handoff cho phần dễ sai

Các đoạn dưới là khung triển khai, không phải contract mới. Khi thi công phải điều chỉnh theo test thực tế nhưng không được đổi semantics.

## 7.1. Phục vụ `wui/` trong branch thử nghiệm

Thay helper static hiện tại bằng helper nhận root rõ ràng; không nối path thủ công ngoài helper.

```python
WUI_DIR = PROJECT_ROOT / "wui"


def _serve_static_from(self, path: str, root: Path):
    rel = "index.html" if path in ("/", "") else path.lstrip("/")
    if ".." in rel or rel.startswith("/"):
        return self._err("Đường dẫn không hợp lệ", 404)
    root = root.resolve()
    target = (root / rel).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return self._err("Đường dẫn không hợp lệ", 404)
    if target.is_dir():
        target = target / "index.html"
    if not target.is_file():
        return self._err("Không tìm thấy", 404)
    ctype = self.MIME_MAP.get(target.suffix.lower(), "application/octet-stream")
    body = target.read_bytes()
    self.send_response(200)
    self.send_header("Content-Type", ctype)
    self.send_header("Content-Length", str(len(body)))
    self.end_headers()
    self.wfile.write(body)
```

Cuối `do_GET`, trước fallback UI cũ:

```python
if u.path == "/wui":
    self.send_response(302)
    self.send_header("Location", "/wui/")
    self.end_headers()
    return
if u.path.startswith("/wui/"):
    return self._serve_static_from(u.path[len("/wui"):], WUI_DIR)
return self._serve_static_from(u.path, WEB_DIR)
```

Test bắt buộc:

- `/wui/` trả `wui/index.html`.
- `/wui/js/app.js` có MIME JavaScript.
- `/wui/../main.py`, URL-encoded traversal và file ngoài `wui/` trả 404.
- `/` vẫn trả UI cũ trong giai đoạn thử nghiệm.

Khi cutover, fallback `/` đổi sang `WUI_DIR`; sau một vòng xác minh mới xóa nhánh `/wui/` hoặc redirect nó về `/`.

## 7.2. JSON request helper

```js
export async function requestJSON(url, options = {}) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.error || `HTTP ${response.status}`);
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return data;
}

export function jsonOptions(method, body) {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}
```

Mọi path segment và query value phải đi qua `encodeURIComponent` hoặc `URLSearchParams`.

## 7.3. Parser POST SSE

Không dùng `EventSource` vì endpoint là POST. Không port parser cũ nguyên trạng.

```js
export async function postSSE(url, body, onEvent, signal) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });

  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw Object.assign(new Error(data.error || `HTTP ${response.status}`), {
      status: response.status,
      data,
    });
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let terminal = null;

  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    buffer = buffer.replaceAll("\r\n", "\n");

    let boundary;
    while ((boundary = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      if (!block.trim()) continue;

      let type = "message";
      const dataLines = [];
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) type = line.slice(6).trim();
        else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
      }
      if (!dataLines.length) continue;
      const data = JSON.parse(dataLines.join("\n"));
      onEvent(type, data);
      if (type === "done" || type === "error") terminal = { type, data };
    }

    if (done) break;
  }

  if (!terminal) throw new Error("Luồng AI kết thúc mà không có event done/error.");
  return terminal;
}
```

Test bắt buộc:

- event bị chia giữa nhiều network chunk;
- nhiều event trong một chunk;
- CRLF và LF;
- Unicode tiếng Việt;
- nhiều dòng `data:`;
- JSON lỗi;
- stream đóng trước terminal event;
- giữ nguyên payload `{error, cancelled, saved, failed}`;
- cancel không bị coi là lỗi có thể tiếp tục batch.

## 7.4. Dirty guard

Không dùng `confirm()` rải ở nhiều caller. Một helper duy nhất trả quyết định.

```js
export async function guardDirty({ sourceDirty, resultDirty, ask }) {
  if (!sourceDirty && !resultDirty) return "continue";
  return ask({ sourceDirty, resultDirty }); // "save" | "discard" | "cancel"
}
```

Caller chịu trách nhiệm:

```js
const decision = await guardDirty(currentDirtyState());
if (decision === "cancel") return false;
if (decision === "save") await saveDirtyPanes();
if (decision === "discard") restoreSavedPanes();
return true;
```

Không dùng boolean mơ hồ kiểu `true = save hay continue`.

## 7.5. Luồng gửi một tài liệu

```js
export async function translateActiveDocument() {
  if (!state.project || !state.activeDocument || state.run.status !== "idle") return;
  requireExplicitAIConfig();

  if (resultDirty()) {
    const choice = await askResultBeforeOverwrite();
    if (choice === "cancel") return;
    if (choice === "save") await saveResult();
    if (choice === "discard") restoreResult();
  }
  if (sourceDirty()) await saveSource();

  state.run = { ...state.run, status: "starting", file: state.activeDocument };
  renderRun();
  try {
    const terminal = await postSSE("/api/translate", {
      project: state.project.slug,
      file: state.activeDocument,
      provider_id: state.config.providerId,
      model: state.config.model,
      prompt: state.config.prompt,
    }, handleTranslateEvent);

    if (terminal.type === "error") {
      throw Object.assign(new Error(terminal.data.error), { data: terminal.data });
    }
    await reloadResultFromServer();
    await refreshDocuments();
    showSavedPath(`results/${state.activeDocument}`);
  } catch (error) {
    showRunError(error);
  } finally {
    state.run.status = "idle";
    renderRun();
  }
}
```

Không append chunk trực tiếp vào baseline đã lưu. Chunk text có thể hiển thị tạm ở vùng progress/preview, nhưng source of truth sau `done` là file result đọc lại từ server.

## 7.6. Danh sách tài liệu logic

```js
export function pairDocuments({ sources, results }) {
  const sourceSet = new Set(sources);
  const resultSet = new Set(results);
  return [...new Set([...sources, ...results])]
    .sort((a, b) => a.localeCompare(b, "vi", { numeric: true }))
    .map(name => ({
      name,
      hasSource: sourceSet.has(name),
      hasResult: resultSet.has(name),
    }));
}
```

Không suy trạng thái hoàn thành từ DB trong frontend. Có result cùng tên là trạng thái hiện hành; DB chỉ là index/log.

---

## 8. Kế hoạch thi công theo commit nhỏ

Tên branch đề xuất:

```bash
git switch -c feat/wui-project-plus
```

Trước khi tạo branch:

```bash
git --no-optional-locks status --short
python -m pytest tests/ -q
```

Nếu worktree đang có thay đổi, không stash/reset tự động. Ghi nhận rõ file nào là thay đổi có sẵn và chỉ chạm file thuộc kế hoạch.

## Giai đoạn 0 — Khóa baseline và contract

### Việc làm

1. Chạy full suite hiện tại.
2. Ghi số test và lỗi có sẵn vào nhật ký triển khai.
3. Thêm `tests/test_wui_static.py` ở trạng thái test-first.
4. Thêm `WUI_DIR` và route static `/wui/` trong `main.py`.
5. Tạo `wui/index.html` tối thiểu chỉ để test static.

### File được chạm

- `main.py`
- `wui/index.html`
- `tests/test_wui_static.py`

### Cổng

```bash
python -m pytest tests/test_wui_static.py tests/test_server.py -q
python -m pytest tests/ -q
```

- `/` UI cũ vẫn hoạt động.
- `/wui/` tải được.
- Traversal bị chặn.

### Commit gợi ý

`feat(wui): serve isolated UI at /wui/`

## Giai đoạn 1 — Shell, state và API client

### Việc làm

1. Tạo shell hai view `projects` và `workspace`.
2. Tạo CSS tokens tối thiểu từ style guide, không copy toàn bộ CSS cũ.
3. Viết `state.js`, `api.js`, `app.js`.
4. Boot health + project list.
5. Local storage chỉ dùng `wui.project`.
6. Render project bằng DOM API.
7. Viết test boot, state, API và SSE trước khi nối translation thật.

### File được chạm

- `wui/index.html`
- `wui/css/app.css`
- `wui/js/api.js`
- `wui/js/state.js`
- `wui/js/app.js`
- `wui/js/projects.js`
- `tests/test_wui_hygiene.py`
- `tests/test_wui_boot.mjs`
- `tests/test_wui_state.mjs`
- `tests/test_wui_api.mjs`
- `tests/test_wui_sse.mjs`

### Cổng

```bash
python -m pytest tests/test_wui_hygiene.py tests/test_wui_static.py -q
node --test tests/test_wui_boot.mjs tests/test_wui_state.mjs tests/test_wui_api.mjs tests/test_wui_sse.mjs
```

Test tay:

- server chưa lên → lỗi rõ, không trắng trang;
- project rỗng;
- localStorage chứa slug stale;
- tên/tác giả Unicode;
- refresh `/wui/` vẫn boot đúng.

### Commit gợi ý

`feat(wui): add project shell and tested client core`

## Giai đoạn 2 — Dự án+ hoàn chỉnh P0

### Việc làm

1. Tạo project.
2. Mở project vào workspace.
3. Sửa metadata và tiếp nhận slug mới.
4. Xóa project với confirm.
5. Guard đổi project khi editor dirty.
6. Hiện tiến độ project.
7. Empty/loading/error states.

### Rủi ro

- Rename title có thể đổi slug; mọi URL/state/localStorage phải cập nhật từ response.
- Xóa project đang dịch trả `409`; không tự retry.
- Manifest là SSOT; không giữ metadata cũ trong state sau save.

### Cổng

- Tạo → mở → sửa title làm đổi slug → reload vẫn mở đúng.
- Xóa project hiện tại → state sạch, quay về danh sách.
- Project `409` hiện message backend nguyên nghĩa.
- Không có raw project field đi vào `innerHTML`.

### Commit gợi ý

`feat(wui): complete minimal project management`

## Giai đoạn 3 — Tài liệu và editor

### Việc làm

1. Tải `sources/results`, ghép thành document list.
2. Upload source bằng `FormData` hoặc raw body; ưu tiên `FormData` để giữ filename Unicode.
3. Mở hai phía song song.
4. Hai `<textarea>`, result rộng hơn source.
5. Dirty baseline, save riêng từng pane.
6. Copy/download client-side.
7. Rename/delete pair.
8. Keyboard save theo pane focus.
9. Responsive ba mức.

### Rủi ro

- File chỉ có source hoặc chỉ có result phải mở được.
- Upload trùng có thể được backend đổi tên; UI phải dùng filename response.
- Rename conflict có thể tạo `_conflict`; dùng filename response, không đoán.
- Không dùng `errors="replace"` của endpoint làm lý do chấp nhận dữ liệu hỏng trong UI; backend contract hiện tại giữ nguyên.

### Cổng

- Unicode tiếng Việt và tên file Unicode giữ nguyên.
- Đổi file/project khi dirty có Save/Discard/Cancel.
- Save source không ghi vào result và ngược lại.
- Rename/delete không để active document mồ côi.
- Mobile mode không mất nội dung khi đổi pane.

### Commit gợi ý

`feat(wui): add document list and plain-text editors`

## Giai đoạn 4 — Cấu hình AI tối thiểu

### Việc làm

1. Nạp provider + full keys.
2. Nạp model theo provider, có loading/error/fallback state.
3. Cho custom model rõ ràng, không tự đổi model đang dùng vì filter.
4. Prompt dropdown.
5. Settings dialog cho key/model/thinking/prefs.
6. Add OpenAI-compatible provider.
7. Gọi chunks estimate khi active document hoặc chunk config đổi.

### Rủi ro

- `GET /api/settings/providers` chứa full key: không log response, không lưu localStorage.
- Model list có dữ liệu từ API ngoài: tạo `<option>` bằng DOM.
- Danh sách model fallback không được hiểu là model fallback runtime; model gửi vẫn là lựa chọn explicit.
- Provider/model/prompt thiếu phải khóa nút Gửi với lý do cụ thể.

### Cổng

- Provider đổi → model cũ không bị gửi nhầm.
- Key rỗng/lỗi hiển thị đúng.
- Model custom được gửi nguyên văn.
- Config save xong reload phản ánh đúng.
- Không request model liên tục do mỗi render.

### Commit gợi ý

`feat(wui): add explicit AI configuration`

## Giai đoạn 5 — Gửi AI một tài liệu

### Việc làm

1. Tích hợp parser POST SSE đã có test.
2. Gửi explicit project/file/provider/model/prompt.
3. Save source dirty trước translate.
4. Guard result dirty.
5. Progress gần nút Gửi.
6. Dừng request.
7. Sau done đọc lại result + refresh document list.
8. Warning quality thành badge/message có thể mở chi tiết.
9. Error 400/404/409/500 và stream error đều về một vùng trạng thái.
10. `try/finally` luôn trả run về idle.

### Không làm

- Không `/api/save` sau `done`.
- Không `/api/translate/merge`.
- Không auto retry ở UI.
- Không ghi chunk partial vào file.
- Không chạy AI thật trong tests.

### Cổng tự động

```bash
python -m pytest tests/test_server.py tests/test_translate_flow.py tests/test_translate_service.py -q
node --test tests/test_wui_sse.mjs tests/test_wui_state.mjs tests/test_wui_api.mjs
```

### Checklist tay với fake/test provider nếu có

1. Một chunk thành công.
2. Nhiều chunk thành công đúng thứ tự.
3. Source dirty → lưu rồi mới gửi.
4. Result dirty → không bị ghi đè ngầm.
5. Cancel giữa request → UI idle, không result partial.
6. Timeout/network/provider error → message rõ, nút dùng lại được.
7. Một run khác đang hoạt động → `409`, không treo UI.
8. F5 sau done → result vẫn có vì server đã lưu.

### Commit gợi ý

`feat(wui): add single-document AI workflow`

## Giai đoạn 6 — Portability và prompt P1

Tách thành hai commit độc lập.

### 6A. Portability

- Import/export.
- Archive/store/restore/delete.
- Dialog conflict import.
- Không gộp export và archive thành cùng một nhãn.

Cổng:

```bash
python -m pytest tests/test_portable.py tests/test_server.py -q
```

### 6B. Prompt CRUD

- Tạo/sửa/đổi tên/xóa.
- Dirty guard.
- Default prompt guard.
- Workspace prompt list refresh sau CRUD.

Cổng:

```bash
python -m pytest tests/test_prompt_engine.py tests/test_server.py -q
```

### Commit gợi ý

- `feat(wui): add project portability`
- `feat(wui): add minimal prompt editor`

## Giai đoạn 7 — Batch tuần tự và công cụ file P1

### 7A. Batch tuần tự

- Mode phải được bật rõ.
- Checkbox chỉ hiện trong batch mode.
- Chỉ chọn source file.
- Dùng cùng hàm single translate, không viết pipeline SSE thứ hai.
- Dừng ở lỗi đầu.
- Cancel dừng toàn batch.
- Active document không tự đổi theo batch.

### 7B. Công cụ file

- Bốn dialog/form tĩnh.
- Không generic metadata renderer.
- Gọi plugin endpoint hiện có.
- Refresh document list sau action.
- Kết quả sinh/xóa phải cập nhật active document an toàn.

Cổng:

```bash
python -m pytest tests/test_plugin_routes.py tests/test_plugins.py -q
node --test tests/test_wui_state.mjs tests/test_wui_api.mjs
```

### Commit gợi ý

- `feat(wui): add explicit sequential batch mode`
- `feat(wui): add fixed file tools`

## Giai đoạn 8 — Dùng thử và cắt UI cũ

### 8.1. Không sửa code trong vòng dùng thử đầu

Dùng `/wui/` với dữ liệu thật, ghi lại:

- số thao tác từ project list đến Gửi AI;
- chỗ nào phải quay lại hoặc mở dialog không cần thiết;
- nhầm project/document/provider/model/prompt;
- dirty state gây bất ngờ;
- thời gian mở project 10, 100 và nếu có 1.000 file;
- textarea với file dài thực tế và IME tiếng Việt;
- responsive ở các chiều rộng thật;
- token/chunk estimate có hữu ích hay chỉ gây nhiễu.

Chỉ sửa vấn đề quan sát được.

### 8.2. Cổng thay thế

Phải đạt tất cả:

- P0 hoàn chỉnh.
- Các mục P1 được user xác nhận cần thiết đã hoàn chỉnh.
- Full pytest xanh.
- Toàn bộ Node tests xanh.
- Không network trong test.
- Checklist browser B1–B12 dưới đây xanh.
- Không có API/schema/path contract mới.
- Không đọc hoặc import file trong `web/`.
- Có một commit ngay trước cutover để rollback dễ.

### 8.3. Cutover

1. Đổi `/` sang serve `WUI_DIR`.
2. Chạy full suite.
3. Test tay lại từ URL `/`, không chỉ `/wui/`.
4. Xóa `web/`.
5. Xóa hoặc viết lại test chỉ khóa markup/JS của `web/`.
6. Giữ toàn bộ backend tests.
7. Cập nhật `README.md`, `CHANGELOG.md`, `docs/04_*`, `docs/23_*`, `docs/27_*`, `docs/30_*`, `ROADMAP.md`, `BACKLOG.md` và `docs/README.md`.
8. Sau xóa `web/`, grep repo để không còn đường dẫn/script cũ ngoài archive/history.

### Commit gợi ý

- `feat(wui): make project workspace the default UI`
- `chore(web): remove superseded legacy UI`

Không squash hai commit này trước khi review; cần có điểm rollback giữa đổi default và xóa legacy.

---

## 9. Test plan

## 9.1. Unit/source tests frontend

### `test_wui_hygiene.py`

- Không import `web/`.
- Không CDN/npm/build artifact.
- Không inline event handler.
- Mọi module path tồn tại.
- DOM ID JS dùng đều tồn tại.
- Không chèn project/provider/model/file/error raw vào `innerHTML`.
- Không lưu key/content vào localStorage.
- Không dùng `eval`, `new Function` hoặc URL `javascript:`.

### `test_wui_state.mjs`

- Đổi project reset document/editor/batch.
- Đổi document qua dirty decision.
- Save cập nhật đúng baseline.
- Error/cancel không cập nhật baseline.
- Run luôn trở về idle.
- Batch selection độc lập active document.
- Rename/delete cập nhật active state.

### `test_wui_api.mjs`

- JSON success/error/non-JSON error.
- URL encoding Unicode/path characters.
- Request body create/save/translate/cancel đúng.
- Provider/model/prompt luôn explicit.
- API key không vào log/localStorage.

### `test_wui_sse.mjs`

- Fragmentation, CRLF, multiline data, Unicode.
- Progress/chunk/done/error ordering.
- Cancel payload giữ nguyên.
- Terminal event thiếu.
- Malformed JSON.
- Fetch HTTP error trước stream.
- Cleanup sau exception.

### `test_wui_boot.mjs`

- Project list rỗng.
- Một project.
- Slug stale.
- Health lỗi.
- Provider/model load lỗi.
- Không unhandled exception.

## 9.2. Backend regression tests

Mỗi giai đoạn chạy narrow tests trước, cuối giai đoạn chạy:

```bash
python -m pytest tests/ -q
```

Không sửa assertion backend chỉ để UI mới chạy. Nếu API thật khác inventory, sửa kế hoạch/UI theo API hoặc mở review contract; không vá backend ad-hoc.

## 9.3. Checklist trình duyệt B1–B12

1. **B1 Project:** tạo, mở, sửa metadata làm đổi slug, reload.
2. **B2 Document:** upload Unicode, mở source/result, file thiếu một phía.
3. **B3 Dirty:** đổi file/project/F5 với source dirty và result dirty.
4. **B4 Save:** lưu source/result đúng phía, atomic backend giữ nguyên.
5. **B5 AI one chunk:** explicit provider/model/prompt, done và auto-save.
6. **B6 AI multi chunk:** progress đúng thứ tự, result hoàn chỉnh.
7. **B7 Cancel/error:** không partial output, UI không mắc running state.
8. **B8 Conflict:** rename/upload/import conflict không ghi đè ngầm.
9. **B9 Portable:** export/import và archive/restore trên dữ liệu thật.
10. **B10 Settings:** full key, custom model, thinking, prefs sau reload.
11. **B11 Responsive/IME:** macOS, gõ tiếng Việt, 820/1024/1440px.
12. **B12 Batch/tools:** batch dừng ở lỗi; EPUB mở được bằng Sigil/Calibre nếu tính năng này nằm trong release.

---

## 10. Ma trận rủi ro

| Rủi ro | Mức | Phòng ngừa |
|---|---:|---|
| Hai UI cùng sửa dữ liệu trong lúc test | Cao | Chỉ mở một UI tại một thời điểm; backend single-flight; dùng project test riêng |
| Parser SSE sai khi network fragment | Cao | Module riêng + test fragmentation/terminal/cancel |
| Gửi source cũ khi editor dirty | Cao | Save source trước translate; test thứ tự call |
| Ghi đè result người dùng đang sửa | Cao | Result dirty guard bắt buộc |
| Hiểu `done` là chưa lưu rồi gọi save lần nữa | Cao | Sau done chỉ GET result; test cấm POST save hậu done |
| API key lộ qua log/localStorage | Cao | Không log provider response; hygiene test storage |
| Static route traversal | Cao | `resolve` + `relative_to`; test encoded traversal |
| Rename project đổi slug làm state stale | Trung bình | Luôn dùng slug từ response; reset URL/localStorage |
| Model bị đổi ngầm do filter/load | Trung bình | Giá trị hiệu lực tách khỏi list hiển thị; badge/custom option |
| Batch tạo pipeline thứ hai | Trung bình | Batch gọi lại hàm single-document; không copy SSE logic |
| Port tất cả legacy làm UI mới phình | Cao | P0/P1/P2 gate; P2 cần bằng chứng |
| Xóa UI cũ quá sớm | Cao | Cutover và delete thành hai commit; full gate trước delete |
| Test frontend chỉ kiểm tra chuỗi | Trung bình | Thêm Node behavior tests cho state/API/SSE |
| `<textarea>` không đủ cho file thật | Thấp/Chưa biết | Test dữ liệu thật; chỉ xét editor lib khi có lỗi đo được |

---

## 11. Rollback

### Trước cutover

- `/` vẫn là UI cũ.
- Nếu `/wui/` lỗi, ngừng dùng; không cần rollback backend data vì API và path không đổi.
- Mỗi giai đoạn là commit nhỏ, có thể revert độc lập.

### Sau đổi default nhưng trước xóa `web/`

- Revert commit đổi static root là đủ.
- Không migration dữ liệu nên không có rollback DB/config.

### Sau xóa `web/`

- Revert commit xóa legacy nếu thật sự cần.
- Không giữ feature flag hoặc config chọn UI lâu dài; đó chỉ là nợ trạng thái.

---

## 12. Definition of Done

UI mới được xem là hoàn thành khi:

- mở project → chọn tài liệu → gửi AI trong tối đa ba hành động rõ ràng;
- project/document/provider/model/prompt đang dùng luôn nhìn thấy;
- source/result cùng context, result là vùng chính;
- source dirty không thể bị gửi bản cũ;
- result dirty không thể bị ghi đè ngầm;
- SSE, cancel, failure và auto-save đúng contract;
- không partial output;
- không fallback ngầm;
- không phụ thuộc `web/`, npm, CDN hoặc build step;
- `python main.py` chạy offline như cũ;
- full tests và checklist B1–B12 xanh;
- tài liệu sống và changelog đã cập nhật;
- `web/` chỉ bị xóa sau khi UI mới đạt cổng thay thế.

---

## 13. Thứ tự khuyến nghị để bắt đầu

1. Review và chốt P0/P1/P2 trong tài liệu này.
2. Chốt branch `feat/wui-project-plus`.
3. Chạy baseline tests.
4. Thi công Giai đoạn 0–5 để có luồng một tài liệu hoàn chỉnh.
5. Dùng thử thực tế trước khi port portability/prompt/batch/tools.
6. Chỉ port mục người dùng thật sự cần để thay UI cũ.
7. Cutover và xóa legacy theo hai commit riêng.

**Điểm dừng review quan trọng nhất:** sau Giai đoạn 5. Lúc đó Dự án+ đã làm được chu trình cốt lõi end-to-end; mọi tính năng tiếp theo phải chứng minh rằng nó cần thiết để thay UI cũ, không phải chỉ vì UI cũ từng có.