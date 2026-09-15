# Changelog

Mọi thay đổi đáng chú ý của dự án được ghi tại đây, theo
[Keep a Changelog](https://keepachangelog.com/vi/1.1.0/) và
[Semantic Versioning](https://semver.org/lang/vi/).

## [Unreleased]

### Changed
- Convert txt/md → html: mỗi dòng không rỗng là 1 `<p>` riêng, bỏ `<br/>` (AI trả về lúc 1 dòng lúc 2 dòng không còn dính khối).
- Preview Markdown tách `\n` đơn thành đoạn trước `marked.parse` để khớp file HTML đã convert.

## [3.4.1] - 2026-09-12 — Chuẩn hóa Style Guide & Hiện đại hóa toàn diện giao diện WebUI

### Added
- Đặc tả thiết kế giao diện & Style Guide chuẩn (`docs/23_UI_STYLE_GUIDE.md`): quy chuẩn zero-animation, tokens, typography Inter & JetBrains Mono, kích thước controls 34px và checklist áp dụng.

### Changed
- Thiết kế lại toàn diện giao diện toàn bộ ứng dụng (Cấu hình AI, Biên dịch, Dự án, Công cụ, Prompt, Nhật ký, Tài liệu) theo chuẩn Style Guide mới: tối giản, hiện đại, sắc nét, zero-animation, thuần vanilla CSS.
- Tái cấu trúc layout trang Công cụ plugin (#v-tools): hàng trên cùng full-width chia đôi (trái: Phạm vi & file đã chọn, phải: Kết quả tác vụ), đẩy khối Tập tin xuống dưới ngang hàng với tác vụ và cuộn độc lập, tách plugin Chia/Ghép thành 2 thẻ riêng biệt ("Chia nhỏ file" & "Ghép file") tạo lưới 2x2 cân xứng tuyệt đối với Chuyển đổi và EPUB.
- Nâng cấp chuyên sâu trang Cấu hình AI: đồng bộ chiều cao controls 34px, panel thêm provider hiện đại, textarea API keys monospace, thanh thông số model (#mInfo) dạng chip dashboard, danh sách plugin trực quan.
- Chân Sidebar (`#sideFoot`): chuyển dòng thông tin server/phiên bản (`#srvInfo`) xuống dưới nút Khởi động lại server và căn giữa cân xứng.

## [3.4.0] - 2026-09-12 — Nhật ký vận hành + đánh bóng UI

### Added
- `workspace/logs.db` riêng (1 bảng `events`, cap 1000 dòng, xóa+VACUUM): log tool khi kết thúc action.
- View Nhật Ký riêng trên Sidebar: gộp tool+AI, hiện tất cả, sort chung, khung scroll, lọc client kind/status/từ khóa/ngày, nút Copy từng dòng, xóa log Tool (lịch sử AI giữ lại).
- Khối thông tin 2 biến prompt thật (`{{source_text}}`, `{{glossary_terms}}`) dưới editor Prompt.

### Changed
- Prompt mở ngay khi chọn dropdown (bỏ nút Mở) + hỏi lưu khi editor bẩn.
- Dropdown Biên dịch/Prompt hiện title thay vì slug (value vẫn là slug).
- Icon Sidebar sang SVG đơn sắc, gỡ emoji màu; gỡ nút Công cụ thừa trong Biên dịch.

### Fixed
- Dọn `runs` mồ côi: xóa/archive project và xóa file lẻ kéo theo runs; sync khởi động dọn project mất khỏi đĩa (kèm events theo slug).
- `config/config.json` (prefs local từng máy) gỡ khỏi git + gitignore — app tự tạo mặc định khi thiếu (`core/config.py:_ensure_files`); spec ngoài `23_*` chuyển về `docs/wip/del_` vì không phải đặc tả chuẩn.

## [3.3.0] - 2026-09-11 — Portable Project Package

### Added
- `project.json` là manifest cốt lõi mỗi project (SSOT): ghi manifest trước DB ở create/update/import/restore, đọc ưu tiên trước DB ở list/info.
- `require_project_dir()` cho luồng đọc (hết project ma); `POST .../reindex` quét lại files rows (cặp đủ/done, chỉ-sources/new, chỉ-results/done, binary skip).
- Export/import portable (`GET .../export`, `POST .../import` cancel/rename/replace), archive auto-unique, kho xem/tải/khôi phục/xóa (restore = import).
- Sửa Corrupted Content khi tải file tên tiếng Việt: `Content-Disposition` theo RFC 6266 (filename ASCII đề dấu + `filename*` UTF-8); dialog Kho 75% màn hình, căn giữa.
- Boot migration manifest thiếu + dọn DB rows mồ côi; legacy `_migrate_translated` không chạy ở luồng đọc nữa.

### Removed
- Bảng Lịch sử chạy ở trang Dự Án (endpoint `GET /api/history` + `log_run` giữ nguyên cho debug).

## [3.2.0] - 2026-09-09 — Phase 5 (Plugin công cụ)

### Added
- Cơ chế plugin tối giản (`plugins/__init__.py`): registry tĩnh `_REGISTRY` (allowlist
  built-in, plugin mới mặc định không load), check enabled **trước** import,
  bật/tắt global `config/plugins.json` (đã `.gitignore`, thiếu key/file = bật),
  hot-toggle theo request không restart; `list_status()` trả `{plugins, disabled}`.
- `core/convert.py`: 6 hàm thuần txt/md/html (best-effort, giữ cấu trúc cơ bản —
  heading, bold/italic/code, đoạn văn, xuống dòng ở `br/p/h/li`; link giữ text).
- Plugin convert: đổi ext 6 chiều cạnh file gốc, va chạm `_conflict`, binary skip,
  lỗi per-file trong `errors` (request vẫn 200).
- Plugin EPUB 2.0 (stdlib `zipfile`): mimetype STORED đầu tiên, OPF+NCX, natural sort
  token `(loại, giá trị)`, không trùng `<h1>`, vá `_xml_safe_body`, build qua `.tmp`
  + `os.replace`; title/author frontend prefill từ `GET .../info`, backend fallback slug.
- Route generic (plugin sau khỏi đụng `main.py`): `GET /api/plugins`,
  `PUT /api/plugins/{id}`, `POST /api/plugins/{id}/{action}`
  (`ValueError` → 400, lỗi lạ → 500), `GET .../download` (chỉ `.epub`/`.zip`, chặn traversal).
- UI: nút 🧰 Công cụ (dialog render động theo plugin bật, `web/js/tools.js`) + card
  E. Plugin công cụ ở Cài đặt (render cả nhóm tắt để bật lại).
- Dialog Công cụ (§14): nút ✕ góc phải + dòng scope (số/tên file đã chọn, tối đa 5 tên),
  chặn convert khi chưa chọn file, render kết quả chi tiết từng file trong dialog.
- EPUB tự lấy title/author từ project info khi payload để trống (route enrich `ctx`,
  plugin giữ thuần không chạm DB).
- Convert thêm `delete_source` (checkbox `Xóa file gốc`, mặc định tắt): chỉ xóa sau khi
  ghi xong, lỗi xóa giữ file mới + ghi `errors`, trả thêm `{"deleted": [...]}`.
- `GET /api/plugins` tách nhóm `broken` (bật nhưng import hỏng) khỏi `disabled`;
  PUT/POST plugin từ chối JSON không phải object (400).
- Đợt 2 Công cụ (§17): scope `(+N nữa)` bấm mở rộng; form render theo `fields` khai báo
  trong action meta (plugin sau khỏi đụng UI); nút EPUB `Đóng sách` → `Tạo`;
  khung `toolLog` kiểu Nhật ký hệ thống + frontend gọi 1 POST/file cho action `per_file`.
- Plugin `splitmerge` mới: `split` (chia theo `max_chars`, mặc định = Chunk Size cấu hình,
  ngắt tự nhiên tái dùng `split_text` đã kiểm chứng luôn ≤ max, tên `{stem}_001{ext}`)
  và `merge` (ghép cơ học nối `\n\n`, `order` = thứ tự chọn/A–Z, tên prefill `{stem}_gop{ext}`).
- Trang Công cụ riêng (§18, thay dialog): tab sidebar 🧰, 2 cột (file list độc lập
  + panel tác vụ: phạm vi/scope-toggle, fields theo plugin, kết quả, `toolLog`);
  vào trang/sau tác vụ/đổi project đều nạp lại; nút 🧰 ở Biên Dịch chuyển sang trang.
- `requires_files` generic (convert/split/merge) thay hardcode id; selection stale
  tự lọc theo danh sách thực tế; side tự theo tab; `goTools` hết nạp trùng;
  registry validate tường minh (an toàn `python -O`); runtime test node
  `test_tool_logic.mjs` 8/8.
- Dialog Công cụ gần full màn (`94vw`, khối plugin 2 cột grid, field mỗi dòng),
  chỉ đóng qua nút + hỏi xác nhận (chặn cả Esc).
- Restart server: 1 confirm duy nhất, toast báo tự tải lại sau ~4 giây (bỏ alert thứ hai).

### Added — Phase 4 (Preview + Doc Viewer)
- Vendor offline `web/vendor/` (commit kèm, manifesto §9): `marked.min.js` 18.0.11
  (`lib/marked.umd.js` — v18 không còn bản min; nguồn `https://cdn.jsdelivr.net/npm/marked@18.0.11/lib/marked.umd.js`,
  sha256 `69451c8541c9c1e7a4bf3ffc6f73c4d89633de92bfbe3e484dfe182ef8091f88`)
  + `dompurify.min.js` 3.4.15 (nguồn `https://cdn.jsdelivr.net/npm/dompurify@3.4.15/dist/purify.min.js`,
  sha256 `f263b05369e050fa175d4ecb9c9358eb4253602d510297adfb31df48b2f1c4d5`).
  Không sửa file minified; `.gitignore` exception + verify `git check-ignore`.
- `loadScriptOnce()` trong `web/js/app.js`: vendor chỉ tải khi mở preview/tab Tài liệu.
- Preview editor: nút 👁 2 editor (`web/js/preview.js`, ext → heuristic), Markdown qua `marked` + `DOMPurify`, HTML trong `iframe sandbox=""` + `referrerpolicy="no-referrer"`, modal `<dialog>` có a11y (focus trả về nút gọi).
- Doc Viewer: `GET /api/docs` + `GET /api/docs/content` (whitelist `.md/.txt/.html`, `resolve_doc` symlink-safe + cap 2MB, lỗi đúng shape `{"error"}`: 400/403/404/413) + tab 📚 Tài liệu (viewer chỉ đọc source, không render HTML); tên file dài cuộn ngang cả khối list.
- Diff nguồn ↔ kết quả (`web/js/diff.js`): vendor `diff_match_patch.js` (Google raw build, sha256 `9a79cf03…7e4a3`, Apache-2.0 — cửa manifesto §9-điểm 2b: line-mode + timeout chống blowup khi so 2 ngôn ngữ), render 2 cột (gom cặp -/+) + liền mạch trong `<dialog>`, render DOM + `textContent` từng dòng.
- Toolbar regroup: preview/save per-editor (căn phải header), lọc/đổi tên/xóa vào tiêu đề Tập tin (đúng thứ tự); copy/wrap/find chuyển vào header Kết quả (copy giữa preview–save).
- Tab Tài liệu tự nạp khi mở (app.js gọi `loadDocList()` — onclick inline bị handler tab ghi đè nên không chạy).
- Save 2 chiều: `/api/save` thêm `side` (`sources` → status `new` vì nguồn sửa thì cần dịch lại; `results` → `done` như cũ).
- Batch coverage 3 lớp (logic skip đã có, chỉ thiếu test): API từng file (`test_batch_sequential_stops_at_failed_file`), `batchOnFileError` thuần trong `web/js/batch.js` + `node tests/test_batch_skip.mjs`, manual checklist.
- Workspace UX: header Kết quả Wrap/Preview/Tìm kiếm/Diff/Copy/Save; khối actions căn phải (Gửi AI→/Hủy/Dịch lại/Xóa trắng); `+prompts` dropdown checkbox + info luôn hiện ở info bar góc phải; filter panel restyle + neo dưới nút; 3 cột cao bằng nhau; select-all indeterminate.
- **Gỡ prompt profile** (dropdown + `GET /api/profiles` + 3 JSON) theo yêu cầu user — thừa so với nhu cầu; 2 prompt `qa_*.txt` giữ lại.
- Nút Wrap cho bảng diff (cạnh chọn 2 cột/liền mạch); refresh docs cùng dòng input lọc.

### Fixed (vá theo báo cáo đánh giá Phase 4 — `docs/BAO_CAO_DANH_GIA_CHAT_LUONG_PHASE_4.md` §5)
- F5 đúng tab Tài liệu không nạp list (defer `app.js` chạy trước `docs.js`): nạp bù trong `init.js`.
- Vendor lỗi tải để lại modal/reader trống: fallback `<pre>` + `textContent` ở `preview.js`/`docs.js`.
- File `.txt` chứa HTML bị ép preview Markdown: heuristic thành fallback khi ext không xác định.
- Unified diff bị bó nửa trái (`td width:50%`): mặc định `100%`, chỉ 2 cột mới `50%` (class `diff-side`).
- `read_doc_limited` đọc cả file vào RAM: chuyển stream `f.read(MAX+1)` (chặn OOM).
- Vòng lặp root `/api/docs` liệt kê symlink thoát root: thêm check `relative_to` như vòng `docs/`.

## [Unreleased] — Phase 3b stabilization
### Added
- `core/quality.py`: heuristic warnings (`empty/too_short/mostly_unchanged/md_structure_lost/possibly_truncated`); `done` kèm `warnings`; banner vàng UI (chỉ cảnh báo).
- Batch tuần tự: checkbox "bỏ qua file lỗi" (mặc định TẮT) + progress tổng.
- Prompt profiles: `GET /api/profiles` + dropdown Workspace; 3 mẫu + 2 prompt bổ sung (`qa_polish_tien_hiep.txt`, `qa_proofread.txt`).
### Fixed
- WebUI single translate tự lưu `results/` (P0.1); `run.py` đủ import (P0.2).
- Client parse chuẩn hóa cả 2 provider (JSON non-object, rỗng/whitespace parity, RequestError chung).
- `load_prompt` validate tên; `split_text` từ chối `max_chars` vô hiệu; KeyRotator dedup + message đúng SSOT.
- SSE emit chống đứt kết nối; archive verify zip trước xóa; settings XSS escape + whitelist scheme.

## [v3.1.1] - 2026-09-06 — Phase 3b stabilization (bugfixes & profiles)
### Added
- `core/quality.py`: heuristic warnings (`empty/too_short/mostly_unchanged/md_structure_lost/possibly_truncated`); `done` kèm `warnings`; banner vàng UI (chỉ cảnh báo).
- Batch tuần tự: checkbox "bỏ qua file lỗi" (mặc định TẮT) + progress tổng.
- Prompt profiles: `GET /api/profiles` + dropdown Workspace; 3 mẫu + 2 prompt bổ sung (`qa_polish_tien_hiep.txt`, `qa_proofread.txt`).
- `/api/profiles` endpoint + `wProfile` dropdown nạp preset, `applyProfile` tự c đặt prompt + extras.
### Fixed
- WebUI single translate tự lưu `results/` (P0.1); `run.py` đủ import (P0.2).
- Client parse chuẩn hóa cả 2 provider (JSON non-object, rỗng/whitespace parity, RequestError chung).
- `load_prompt` validate tên; `split_text` từ chối `max_chars` vô hiệu; KeyRotator dedup + message đúng SSOT.
- SSE emit chống đứt kết nối; archive verify zip trước xóa; settings XSS escape + whitelist scheme.
- 1 file + Gửi AI → khóa merge, mặc định tuần tự (không gộp 1 file).
- Dialog Gộp: log phiên (key/provider/model/chunks), progress chunk/attempt/key, timer clearInterval đầy đủ.
- Gộp nhiều file → log total/ngưỡng chunk + mỗi file ký tự, auto-fetch sources size.
## [3.0.0] - 2026-09-05 — Phase 3a: hoàn thiện UI
### Added
- Tách frontend: `web/css/app.css` (tokens + components) + `web/js/` theo trang (app/projects/workspace/findreplace/prompts/settings/init); MIME map css/js + test; `readSSE`/`toast()` dùng chung (xóa 3 bản copy SSE, `alert()` → toast trừ restart).
- Cards/tokens đồng bộ 4 trang (projects grid + settings 5 khối + workspace/prompts/table-minimal).
- Quản lý prompt: đổi tên, xóa, backup 1 endpoint chung vào `assets/prompts/` của dự án.
- Lưu trữ dự án: nén zip vào `workspace/archive/` + xóa gốc + dọn db.
- Hủy phiên dịch giữa chunk (không ghi output dở) + thanh tiến độ (chunk/attempt/key/file/giây chờ).
- Lịch sử chạy: `runs.file_id` + `GET /api/history` + bảng cuối trang Dự Án.
- Tìm/thay thế phạm vi tất cả file (`POST /api/find-replace`, Python re, atomic từng file).
- Nút restart server + version/giờ chạy ở sidebar + nhớ tab sau reload + health `started_at`.
### Changed
- Layout fluid khi thu gọn sidebar (bỏ `max-width`); file workspace dạng tabs Nguồn/Kết quả.
- Manifesto v2.5: chính sách lib local (§9) + restart đúng mọi launcher.
### Fixed
- Crash endpoint find-replace do `import re` cục bộ trong `do_POST` (test khóa).
- Nút restart chết lặng dưới `uv run` do `argv[0]` tương đối (absolutize + kiểm chứng live).

## [2.6.0] - 2026-09-05
### Added
- Atomic write toàn repo (`core/file_handler.atomic_write_text`): output/config/prompt không bao giờ dở dang, crash giữ nguyên file cũ.
- Error taxonomy chuẩn (`core/errors.py` + `docs/02` §5.1): 429 đổi key, timeout/5xx retry cùng key tối đa 2 attempt/chunk, 401/404/rỗng/malformed dừng ngay; SSE thêm event `progress` (chunk/attempt/key).
- Contract prefs duy nhất (`normalize_prefs`): `get_config()` và `PUT /api/settings` cùng 1 nơi validate.
- Thư mục kết quả đổi `translated/` → `results/` (chứa bản dịch, bản dịch lại, bản nâng cao…), tự migrate file cũ sang.
- Trang Dự Án chỉ còn cards dự án (số file nguồn/kết quả, tiến độ, mở workspace, xóa).
- Workspace 3 cột: danh sách file (sources/results, kéo-thả upload, đổi tên, xóa, bulk) + editor nguồn + editor kết quả; click file nguồn tự nạp kết quả cùng tên; lưu vào `results/`.
- Tìm/thay thế kiểu Sigil cho 2 editor: regex, hoa/thường, cả từ, `$1` backref, đếm, trước/tiếp.
- Endpoint file: `GET .../file`, `DELETE .../files`, `POST .../rename`, `DELETE /api/projects/{slug}` (409 khi đang dịch).
- Gộp nhiều file dịch 1 phiên (`POST /api/translate/merge`): nối file với marker `===== FILE`, chia chunk, SSE ghi rõ chunk thuộc file nào, dialog ước lượng chunk + cảnh báo quá 2 chunk; giữ tùy chọn dịch tuần tự từng file.
- Dropzone gộp thẳng vào panel danh sách file (không ô riêng).
- `/api/health` trả `version` để phát hiện server chạy code cũ.
- Nút ↻ khởi động lại server ở sidebar (đúng mọi launcher nhờ argv tuyệt đối) + hiện version/giờ chạy + nhớ tab sau reload.
- Tìm/thay thế phạm vi tất cả file (`POST /api/find-replace`, Python re, atomic write từng file).
- Workspace: tabs Nguồn/Kết quả (nút dùng chung, đổi tab là thao tác mới), layout fluid khi thu gọn sidebar.
- Manifesto v2.5: chính sách lib local (thuần trước, minimal vendor sau, cấm framework/build-chain).
### Changed
- Manifesto v2.4: chốt local-first security (FULL key hiển thị, khỏi đề xuất lại) + điều kiện READ-FIRST + contract runtime SSOT (`config/config.json`, `config/providers.json`).
- Retry giữ nguyên: mỗi key thử 1 lần/chunk với 429 (không fallback model); network/5xx retry cùng key ≤2 attempt/chunk rồi dừng.
### Fixed
- Config/PUT /api/settings không còn ghi đè giá trị sai bằng default — giữ giá trị đang lưu khi input vô hiệu.

## [3.1.0] - 2026-09-06
### Added
- `core/fileops.py`: `guard_name` (NFC + từ chối rỗng/./..), `unique_name` (`_conflict` chain), `read_text_strict`, `write_bytes_no_overwrite` (`xb` chống race); ranh giới 5 vùng trong `main.py`.
- Upload theo tab, không gate ext, raw bytes, va chạm `_conflict` + trả tên thực.
- Rename đơn va chạm `_conflict` từng bên (trả mapping); batch rename endpoint + dialog preview + auto-detect (không auto-sync, lỗi cô lập).
- Find/replace: binary skip + `skipped`/`errors`, duyệt sorted, all-or-nothing từng file.
- Toolbar SVG + status dot + selection Set + select-all-visible + khóa toolbar khi dịch.
- Find vào `<dialog>`; filter client-side (sort vi-locale, keyword, lifecycle).
- Prompt mặc định (prefs + preselect + ước lượng extras, bất khả xóa/đổi; dropdown hiện ✓ đầu list).
- Gộp 3 nút gửi thành 1 nút **Gửi AI** + dialog 2 chế độ (Gộp-chia-chunk / Tuần tự) kèm provider/model/prompt/chars/chunks; merge **tách đúng về từng file** (marker, fallback file chính, không double-count) + tự lưu `results/`.
- Nhật ký hệ thống ô đen dưới editor (timestamp, cap 200 dòng).
- Hủy **cắt cả request đang bay** (`task.cancel` + `TranslateCancelled`, abort <0.2s đã test).
- Tiêu đề cột Tập tin ngoài card; tabs wrap; tên file dài cuộn ngang khối list; info file canh phải.
- Dòng thông tin file (ký tự/từ/tokens + số file đã chọn); editor wrap mặc định + nút Wrap; link Regex Sigil.
- Prompt/Provider/Model dùng icon SVG; prompt gộp vào toolbar + extras inline.
- Project metadata (title/author/description, slug tự sinh + duy nhất) + endpoint info GET/PUT + migrate cột db; cards mới (click tên mở workspace, icon info/archive/delete, progress bar).
### Fixed (audit 3a++)
- `wBulkBar` null-throw mỗi lần tick checkbox (DOM đã xóa) — thay bằng `updSelUI`.
- Xóa chunks table mồ côi + `loadChunks` + `list_sources` + `ALLOWED_EXTS` + `prMsg` (chết sau refactor).
- Tick checkbox không re-render toàn list nữa (hết giật/mất scroll); model row gom nhóm.
### Changed
- Nguyên tắc ghi đè: tạo/đổi tên không bao giờ đè im lặng; Save/find-replace chủ động được ghi đè atomic.

## [2.5.0] - 2026-09-04
### Added
- Trang Cấu Hình 5 khối (docs/wip/SETTINGS_REDESIGN_v2.5.md): CRUD provider OpenAI-compatible, model select + lọc Bao gồm/Loại trừ (Settings + Workspace), info panel (input/output/context/quota + link docs), thinking OFF/LOW/MEDIUM/HIGH (chỉ Gemini), prefs Chunk Size/API delay/Response timeout có label.
- Backend: model metadata full object, `GET /api/settings/model-info`, quota OpenRouter (`/auth/key`), `docs_url` mặc định theo host, `api_delay_seconds` (mặc định 2s giữa chunk chống 429), thinkingBudget cho Gemini.
- Quản lý AI động: `config/providers.json` SSOT, `core/provider_manager.py` (atomic write + backup, dynamic model listing cache 5 phút, namespace validation, migration 1 chiều từ `keys.json`), endpoint `GET /api/settings/providers`, `GET /api/settings/models?provider_id=`, `POST /api/settings/save`.
### Changed
- Single-user: trang Cấu Hình hiện FULL key, sửa/xóa trực tiếp trong danh sách; model dùng select nhìn thấy được + ô custom; chưa nhập key vẫn hiện fallback kèm cảnh báo rõ (trước đây gắn nhãn `api` gây nhầm).
- `main.py` làm điểm vào chính (tự bật WebUI server). CLI giữ nguyên, không đầu tư thêm.
### Fixed
- Không còn hardcode model trong code/config — model lấy live từ API nhà cung cấp, khắc phục model cũ ngừng hoạt động.

## [1.0.0] - 2026-09-04
### Added
- Phase 1 CLI working core: chunker `smartHardSplit` (`chunker.py`), prompt engine Unicode (`prompt_engine.py`), xoay key dùng chung (`key_rotator.py`), client Gemini (`ai_client.py`) + OpenAI-compatible (`openai_client.py`) qua interface `AIClient`, cấu hình đa provider (`config.py`), đọc/ghi an toàn (`file_handler.py`), CLI `run.py` (`--provider/--model/--prompt` explicit, dừng-ngay khi lỗi), SQLite index `workspace/app.db` (`app_db.py` + `schema.sql`).
- Phase 2 Lean WebUI: `main.py` stdlib (12 endpoint JSON + SSE `chunk/done/error`, 1 phiên in-flight, lọc `assets/glossary.txt` theo chunk), UI 1 file (`web/index.html`: 4 trang, sidebar thu gọn, dual-pane sync-scroll + inline-edit).
- Tài liệu `docs/` v2.3 (manifesto, spec lõi, kế hoạch 2 phase, API contract, roadmap; OCR tạm hoãn).
