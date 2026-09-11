# Portable Project Package & Archive/Backup Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Biến mỗi project thành package portable tự chứa (`project.json` + sources/results/assets), SQLite chỉ là index tái tạo được; export/import/archive/restore dùng chung một package format và một hàm import duy nhất.

**Architecture:** `project.json` là manifest cốt lõi (ghi ở create/update, đọc ưu tiên trước DB); `app.db` là derived index (listing đọc filesystem + manifest, DB chỉ fallback legacy); package ZIP chứa file ở root (không wrapper); import = validate → tmp → atomic move → reindex; restore archive = import từ file trong kho.

**Tech Stack:** Python stdlib (`zipfile`, `shutil`, `tempfile`, `threading`, `sqlite3` qua `app_db`) + `fetch`/DOM thuần (không dep mới, không build-step, không queue/worker — single-user local).

**Định hướng khóa (user duyệt):** project là đơn vị dữ liệu độc lập; copy thư mục project sang máy khác dùng được ngay; sửa tay trong `results/` được bảo toàn tự nhiên; `runs` ở lại máy cũ (chủ đích, không phải thiếu sót).

---

## Contract portable (bất biến cho cả 3 luồng)

```
workspace/projects/{slug}/
├── project.json      # manifest cốt lõi (KHÔNG secret)
├── sources/          # file nguồn (upload)
├── results/         # kết quả AI + sửa tay (save)
└── assets/           # glossary, prompt backup, EPUB, file công cụ
```

`project.json` (ghi atomic, validate khi đọc):
```json
{"format_version": 1, "slug": "kiem_hiep", "title": "Kiếm Hiệp",
 "author": "Tác giả", "description": "Mô tả",
 "created_at": "2026-09-11T10:00:00", "updated_at": "2026-09-11T12:30:00"}
```

CẤM trong manifest/ZIP: API key, `providers.json`, config hệ thống, đường dẫn tuyệt đối, `app.db`, log hệ thống.

Vai trò SQLite (derived index): listing đếm file từ filesystem; `projects` row tự tạo lại khi import (từ manifest) và khi migration; `files` rows quét lại thư mục (sources→`new`, results→`done`, đếm chunk bằng `split_text` có sẵn); `runs` chỉ là log local, không đóng gói, không khôi phục.

Package ZIP: entries ở root (`project.json`, `sources/...`, `results/...`, `assets/...`), không thư mục bọc ngoài. Slug = param tường minh (nếu có) → `manifest.slug` đã validate (`guard_name`) → stem tên file; manifest thiếu/sai → bỏ qua manifest. Mismatch manifest-vs-dir → lấy slug theo thư mục đích, meta theo manifest.

---

## File map

| File | Trách nhiệm |
|---|---|
| `core/file_handler.py` (sửa) | `project.json` write/read/validate; `build_project_zip()`; `import_package()` duy nhất (dùng cho cả import + restore); `safe_extract_zip()` cơ bản (traversal + symlink reject); `reindex_project()` quét files |
| `main.py` (sửa) | Manifest-first ở GET list/info; ghi manifest ở create/update; migration khi khởi động; routes export/import/archive/kho (restore gọi chung hàm import) |
| `web/js/projects.js` + `web/index.html` (sửa) | Nút Import (file picker) / Export / Archive / Kho; dialog kho (giữ thiết kế cũ) |
| `tests/test_portable.py` (mới) | ~20 tests: unit manifest/extract/reindex + route export/import + conflict + concurrent + ghost-dir |
| `tests/test_server.py` (sửa nếu cần) | Giữ xanh các assert meta (create viết cả 2 nơi nên không vỡ) |
| `docs/04_*`, `CHANGELOG.md` (sửa) | Endpoint import + semantics manifest-first |

**KHÔNG làm:** lock 9 route (chỉ lock hẹp 5 route admin: archive/export/import/restore/delete-archive — lock giữ `[200,404]` đúng định cho double-archive vì request sau thấy project đã mất; auto-unique chỉ xử trùng tên zip theo thời gian, KHÔNG xử race xóa-nguồn); strategy check/overwrite/copy + confirm 3-bước (archive: 1 confirm + tên auto-unique); giới hạn zip-bomb nhiều tầng (giữ traversal + symlink + fail-fast, đủ cho local); suy luận slug bằng regex timestamp (slug lấy từ manifest); restore implementation riêng; đóng gói `runs`; tab sidebar mới.

---

## Phase 1: Portable core — manifest là sự thật, DB là index

> CỔNG CANARY (bắt buộc): Task 0 phải xanh FULL suite (`python3 -m pytest tests/ -q`)
> trước khi sang Task 1. Task 0 là phép đo rủi ro rẻ nhất — 15 call sites mà đỏ lung
> tung nghĩa là giả định phạm vi sai → DỪNG, báo lại, không code tiếp.

### Task 0: Tách `require_project_dir` (đọc) khỏi `get_project_dir` (tạo)

**Files:**
- Modify: `core/file_handler.py` (thêm method), `main.py` (đổi các luồng ĐỌC sang require)
- Test: `tests/test_portable.py` (mới — viết trước cả Task 1)

Bối cảnh (code smell hiện hữu, không chỉ Phase 22): `get_project_dir()` vừa đọc vừa `mkdir sources/results/assets`. Các luồng đọc đang gọi nó: GET files, GET info, đọc file/chunks, ctx plugin, export. Hệ quả: slug lạ tạo project ma.

- [ ] **Step 1: Write the failing tests**

```python
def test_require_dir_never_creates(tmp_path):
    from core.file_handler import SafeFileHandler
    fh = SafeFileHandler(tmp_path / "ws")
    with pytest.raises(FileNotFoundError):
        fh.require_project_dir("khongco")
    assert not (tmp_path / "ws" / "projects" / "khongco").exists()


def test_read_routes_do_not_create_ghost(app, tmp_path):
    for method, path in [("GET", "/api/projects/Ma/files"),
                         ("GET", "/api/projects/Ma/file?filename=a.md&side=sources"),
                         ("GET", "/api/projects/Ma/info")]:
        assert call(app, method, path)[0] in (400, 404)
    assert not (tmp_path / "workspace" / "projects" / "Ma").exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_portable.py -q -k "require_dir or ghost"`
Expected: FAIL (no attribute `require_project_dir`; ghost dir được tạo)

- [ ] **Step 3: Write minimal implementation**

```python
def require_project_dir(self, slug: str) -> Path:
    """Đọc/sửa/xóa: validate + tồn tại, KHÔNG mkdir (khác get_project_dir)."""
    clean = self._sanitize_name(slug)
    pdir = self._validate_path(self.base_dir / "projects" / clean)
    if not pdir.is_dir():
        raise FileNotFoundError(f"Không tìm thấy dự án: {slug}")
    return pdir
```

`main.py`: `grep -n get_project_dir main.py` rồi đổi sang `require_project_dir` ở mọi luồng ĐỌC (GET files/file/info/chunks, ctx plugin POST, prompt/info đọc). GIỮ `get_project_dir` ở luồng TẠO: upload, save/translate output, create, import/restore/migration (ghi mới).
Mở rộng xuống core (CLI dùng chung, không chỉ main.py): `get_source_path()` / `get_output_path()` / `read_source()` chuyển sang `require_project_dir` (read-only, không mkdir); `save_output()` tự `mkdir(parents=True)` trước khi ghi (2 dòng) vì `atomic_write_text` cần parent tồn tại. Worker kiểm tra lại luồng `run.py` (đọc thiếu → `FileNotFoundError` đã có message rõ — giữ).
Tương tác với `_migrate_translated` (legacy `translated/` → `results/`): migration này hiện chạy trong `get_project_dir` — sau tách, luồng đọc KHÔNG migrate nữa. Chấp nhận có chủ đích (legacy pre-v2.6, cực hiếm) + ghi CHANGELOG 1 dòng; KHÔNG nhân bản migrate sang require (giữ require thuần đọc).
Behavioral change (đúng, cần ghi rõ): GET info slug lạ đổi từ "tạo rỗng + 200" sang 404 → cập nhật test cũ chạm case này + UI khi project bị xóa ở tab khác + plugin gọi project không tồn tại (400 thay vì tạo ma).

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_portable.py tests/test_server.py -q` rồi FULL suite:
`python3 -m pytest tests/ -q` (kỳ vọng: PASS hết trừ 1 đỏ có sẵn do `config.json` local — xem `docs/20_*` §16.6)
Expected: PASS — đây là cổng canary, không đạt thì dừng toàn bộ Phase.

- [ ] **Step 5: Commit**

```bash
git add core/file_handler.py main.py tests/test_portable.py
git commit -m "feat: require_project_dir, hết project ma ở luồng đọc"
```

### Task 1: Manifest write/read/validate + hooks create/update

**Files:**
- Modify: `core/file_handler.py` (helpers), `main.py` (POST `/api/projects` ~611, PUT `.../info` ~960)
- Test: `tests/test_portable.py` (mới)

- [ ] **Step 1: Write the failing test**

```python
def test_manifest_write_read_roundtrip(tmp_path):
    from core.file_handler import SafeFileHandler
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("sach")
    fh.write_project_manifest("sach", title="Truyện", author="TG", description="Mô tả")
    import json
    d = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
    assert d["format_version"] == 1 and d["slug"] == "sach"
    assert d["title"] == "Truyện" and "created_at" in d and "updated_at" in d
    assert fh.read_project_manifest(pdir)["author"] == "TG"


def test_manifest_invalid_falls_back(tmp_path):
    from core.file_handler import SafeFileHandler
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("sach")
    (pdir / "project.json").write_text("{{{", encoding="utf-8")
    assert fh.read_project_manifest(pdir) == {}
    (pdir / "project.json").write_text('{"format_version": 99, "title": 123}', encoding="utf-8")
    assert fh.read_project_manifest(pdir) == {}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_portable.py -q`
Expected: FAIL with "has no attribute 'write_project_manifest'"

- [ ] **Step 3: Write minimal implementation**

```python
MANIFEST_NAME = "project.json"
MANIFEST_VERSION = 1


def write_project_manifest(self, slug, title="", author="", description=""):
    """Ghi manifest atomic. Giữ created_at lần đầu, luôn refresh updated_at."""
    clean = self._sanitize_name(slug)
    pdir = self._validate_path(self.base_dir / "projects" / clean)
    pdir.mkdir(parents=True, exist_ok=True)
    prev = self.read_project_manifest(pdir)
    now = datetime.now().isoformat(timespec="seconds")
    data = {"format_version": MANIFEST_VERSION, "slug": clean,
            "title": title or "", "author": author or "",
            "description": description or "",
            "created_at": prev.get("created_at") or now, "updated_at": now}
    atomic_write_text(pdir / MANIFEST_NAME, json.dumps(data, ensure_ascii=False, indent=2))


def read_project_manifest(self, pdir):
    """Trả FULL manifest đã validate (giữ slug + timestamps — không làm mất).
    Validate khoan dung (zip làm tay/zip cũ phải đọc được): sai JSON → {};
    version lạ → {}; field sai kiểu → default (str→"", timestamps chỉ check str,
    KHÔNG parse format)."""
    try:
        d = json.loads((Path(pdir) / MANIFEST_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict) or d.get("format_version") != MANIFEST_VERSION:
        return {}
    s = lambda v: v[:500] if isinstance(v, str) else ""
    t = lambda v: v if isinstance(v, str) else ""
    return {"slug": s(d.get("slug")), "title": s(d.get("title")),
            "author": s(d.get("author")), "description": s(d.get("description")),
            "created_at": t(d.get("created_at")), "updated_at": t(d.get("updated_at"))}


def project_meta(self, pdir):
    """3 field cho UI/listing (title/author/description). Logic hiển thị đọc hàm này."""
    m = self.read_project_manifest(pdir)
    return {"title": m.get("title", ""), "author": m.get("author", ""),
            "description": m.get("description", "")}
```

Hooks `main.py` — MỌI chỗ ghi metadata (POST create, PUT info, import, restore) gọi DUY NHẤT helper này, không viết lẻ tẻ:
```python
def _save_project_meta(slug, title, author, description):
    """Một nơi ghi metadata: manifest TRƯỚC (SSOT), DB SAU (index).
    Manifest lỗi → raise OSError, caller map 400, KHÔNG commit DB."""
    SafeFileHandler().write_project_manifest(slug, title, author, description)
    con = get_db()
    now = datetime.datetime.now().isoformat(timespec="seconds")
    con.execute("INSERT OR IGNORE INTO projects(slug, created_at) VALUES (?,?)", (slug, now))
    con.execute("UPDATE projects SET title=?, author=?, description=? WHERE slug=?",
                (title, author, description, slug))
    con.commit()
    con.close()
```
> Route create/update: `try: _save_project_meta(...) except OSError as e: return self._err(f"Không ghi được manifest: {e}", 500)`. OSError đĩa đầy là lỗi server (500), không phải lỗi client (400). Thứ tự bắt buộc: manifest (dữ liệu chính) → DB (index rebuild được). Không `except: pass` ở đây.
> Create-route dọn ma: `write_project_manifest` KHÔNG tự mkdir parents (caller create đã `get_project_dir` trước? KHÔNG — manifest-first nên chưa có thư mục). Quy tắc: helper nhận `mkdir_ok=False` mặc định → thiếu dir là lỗi luôn, không tạo nửa vời; route create: `get_project_dir` trước (tạo khung) → manifest → DB, nếu manifest/DB lỗi thì `rmtree` slug MỚI TẠO (chỉ khi dir do chính request này tạo — check `created` flag, KHÔNG bao giờ rmtree ở route update). Tránh project ma sau lỗi ghi.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_portable.py -q`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add core/file_handler.py main.py tests/test_portable.py
git commit -m "feat: manifest project.json + hooks create/update"
```

### Task 2: Manifest-first reads + migration khởi động + reindex

**Files:**
- Modify: `main.py` (GET `/api/projects` ~425, GET `.../info`, startup), `core/file_handler.py` (`reindex_project`)
- Test: `tests/test_portable.py`, `tests/test_server.py` (giữ xanh — create viết cả 2 nơi)

- [ ] **Step 1: Write the failing tests**

```python
def test_list_prefers_manifest_over_db(tmp_path):
    """DB cũ title=X nhưng manifest title=Y → API trả Y (manifest thắng)."""
    ...  # setup: tạo project qua API, sửa manifest tay thành Y, GET list → Y


def test_reindex_rebuilds_files_rows(tmp_path):
    """Xóa rows files trong DB → reindex → rows đủ lại theo bảng ngữ nghĩa dưới."""
    ...


def test_reindex_semantics_pair_only_results_binary(tmp_path):
    """Schema files unique (slug,filename), KHÔNG side — chốt từng trường hợp:
    cặp đủ → done; chỉ sources → new; chỉ results → done (artifact hoàn chỉnh);
    binary → KHÔNG index (listing filesystem vẫn thấy, chunk không đếm được)."""
    from core.file_handler import SafeFileHandler
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("sach")
    (pdir / "sources" / "cap.md").write_text("nguồn", encoding="utf-8")
    (pdir / "results" / "cap.md").write_text("dịch", encoding="utf-8")
    (pdir / "sources" / "moi.md").write_text("mới", encoding="utf-8")
    (pdir / "results" / "le.md").write_text("lẻ", encoding="utf-8")
    (pdir / "sources" / "anh.png").write_bytes(b"\x89PNG-binary")
    rows = {r[0]: r[1] for r in fh.scan_project_files("sach")}  # {filename: status}
    assert rows == {"cap.md": "done", "moi.md": "new", "le.md": "done"}
    assert "anh.png" not in rows  # binary: listing thấy, index bỏ qua (ghi rõ, không âm thầm)


def test_copied_dir_with_renamed_folder_uses_dirname(tmp_path):
    """Copy thư mục + đổi tên tay: slug runtime = tên thư mục, manifest.slug đồng bộ theo."""
    from core.file_handler import SafeFileHandler
    import shutil
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("goc")
    (pdir / "sources" / "c1.md").write_text("x", encoding="utf-8")
    fh.write_project_manifest("goc", title="T")
    shutil.copytree(pdir, fh.base_dir / "projects" / "doi_ten")
    ...boot-scan (gọi hàm migration)...  # sau scan:
    assert (fh.base_dir / "projects" / "doi_ten" / "project.json").exists()
    import json
    assert json.loads((fh.base_dir / "projects" / "doi_ten" / "project.json").read_text())["slug"] == "doi_ten"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_portable.py -q -k "prefers_manifest or reindex"`
Expected: FAIL (API trả DB, chưa có reindex)

- [ ] **Step 3: Write minimal implementation**

(a) GET `/api/projects` (`main.py:425-436`): meta mỗi project = `read_project_manifest()` trước, thiếu field nào mới lấy DB:
```python
m = meta.get(d.name, {"title": "", "author": "", "description": ""})
disk = fh.project_meta(d)  # fh đã có trong handler; chỉ 3 field UI
m = {"title": disk.get("title") or m["title"], ...}
```
Áp dụng tương tự cho GET `.../info` (merge thay vì thay hẳn — project chưa có manifest vẫn hiện DB cũ).

(b) `scan_project_files(slug)` trong `SafeFileHandler` — MỘT row cho cặp source/result
(schema unique `(project_slug, filename)`, không side):
```python
def scan_project_files(self, slug, max_chars=None):
    """Trả [(filename, status, chunks)] theo bảng ngữ nghĩa (khóa):
    cặp đủ → done; chỉ sources → new; chỉ results → done (artifact hoàn chỉnh);
    binary/đọc lỗi → BỎ QUA (listing filesystem vẫn thấy — ghi rõ trong docs)."""
    from core.chunker import split_text  # import muộn, tránh circular
    from core.config import AppConfig  # import muộn; max_chars LIVE từ config (không cứng 16000)
    if not max_chars:
        max_chars = AppConfig().get_config()["max_chunk_chars"]
    ...src = {tên trong sources/}; res = {tên trong results/};
    for name in src | res:
        đọc text strict từng bên còn tồn tại → chunks = len(split_text(bản results nếu có, else sources, max_chars))
```
> Quy tắc chunks khi cặp lệch nội dung: đếm trên bản results (bản dùng cuối); cặp trùng tên nhưng results thiếu → đếm sources. Binary cả hai bên → skip row.
> Lệch với upload-time (`"new"` mọi bên): chấp nhận — reindex là heuristic khôi phục, DB chỉ là cache (mục D).

(c) Endpoint tường minh `POST /api/projects/{slug}/reindex` (mới — mục D): gọi scan + upsert rows, trả
`{"files": n}`. Route import/restore TỰ GỌI sau move (không trông chờ caller).
KHÔNG reindex trong GET (side-effect trên đọc) và KHÔNG boot-scan files toàn workspace (đắt).
DB status không bao giờ là nguồn tuyệt đối — UI/counts đọc filesystem (đã đúng từ trước).

(d) Migration + startup scan — trong `main.py` trước `serve_forever` (tìm dòng tạo server),
tách hàm thuần `ensure_portable_projects()` để test được (không code inline trong main):
```python
def ensure_portable_projects(fh, db):
    """db là connection (hoặc get_db) — hàm cần cả ĐỌC rows và GHI stub + DỌN orphan, nên nhận DB tường minh.
    Mỗi thư mục con projects/: thiếu manifest → ghi từ DB row (hoặc rỗng);
    manifest.slug lệch tên thư mục → ghi lại manifest theo tên thư mục (dirname thắng);
    thiếu DB project row → INSERT stub. Idempotent, chỉ stat + ghi file thiếu.
    Cuối cùng: XÓA DB rows (projects + files) của slug không còn thư mục — dọn row mồ côi
    (archive xóa đĩa trước\DB sau có thể sót; DB là cache nên dọn an toàn)."""
```
Quy tắc identity (khóa): **tên thư mục là slug runtime**; `manifest.slug` đồng bộ theo khi import/migration; mismatch → dùng tên thư mục, không giữ slug cũ. (Copy + đổi tên tay không tạo identity mơ hồ.)
Boot KHÔNG reindex files rows toàn workspace (đắt — đọc + split_text mọi file); files rows rebuild ở import + các luồng ghi hiện có (upload/translate upsert). Listing file đọc thẳng filesystem nên copy sang là thấy ngay.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_portable.py tests/test_server.py -q -k "project or manifest or reindex"`
Expected: PASS (không vỡ assert meta cũ vì create viết cả 2 nơi)

- [ ] **Step 5: Commit**

```bash
git add main.py core/file_handler.py tests/test_portable.py
git commit -m "feat: manifest-first reads + migration + reindex"
```

### Task 3: Package builder + import duy nhất (dùng chung cho restore)

**Files:**
- Modify: `core/file_handler.py` (`build_project_zip`, `import_package`, `safe_extract_zip` cơ bản)
- Test: `tests/test_portable.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_package_export_import_roundtrip_across_workspaces(tmp_path):
    """Export ở ws1 → import sang ws2 TRỐNG (không app.db) → mở được ngay + đủ meta."""
    from core.file_handler import SafeFileHandler
    fh1 = SafeFileHandler(tmp_path / "ws1")
    p1 = fh1.get_project_dir("sach")
    (p1 / "sources" / "c1.md").write_text("nguồn", encoding="utf-8")
    (p1 / "results" / "c1.md").write_text("dịch tay sửa", encoding="utf-8")  # sửa thủ công
    fh1.write_project_manifest("sach", title="Truyện", author="TG", description="Mô tả")
    fh1.build_project_zip("sach", tmp_path / "sach.zip")
    import shutil
    shutil.rmtree(tmp_path / "ws1")  # giả lập mất máy cũ hoàn toàn (kể cả app.db)
    fh2 = SafeFileHandler(tmp_path / "ws2")  # ws2 trống, không DB
    slug, meta, rows = fh2.import_package(tmp_path / "sach.zip", policy="cancel")
    assert slug == "sach" and meta["title"] == "Truyện"
    p2 = fh2.base_dir / "projects" / "sach"
    assert (p2 / "results" / "c1.md").read_text(encoding="utf-8") == "dịch tay sửa"
    assert (p2 / "project.json").is_file()
    assert {r[0] for r in rows} == {"c1.md"}  # reindex đủ 1 row cặp


def test_import_conflict_policies(tmp_path):
    """cancel → FileExistsError + đích nguyên; rename → slug mới + manifest mới; replace → đè."""
    from core.file_handler import SafeFileHandler
    import json
    import zipfile
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("sach")
    (pdir / "sources" / "cu.md").write_text("cũ", encoding="utf-8")
    zp = tmp_path / "new.zip"
    with zipfile.ZipFile(zp, "w") as z:
        z.writestr("project.json", json.dumps({"format_version": 1, "slug": "sach",
            "title": "Mới", "author": "", "description": "",
            "created_at": "", "updated_at": ""}))
        z.writestr("sources/moi.md", "mới")
    with pytest.raises(FileExistsError):
        fh.import_package(zp, policy="cancel")
    assert (pdir / "sources" / "cu.md").is_file()  # cancel không đụng đích
    slug, _, _ = fh.import_package(zp, policy="rename")
    assert slug != "sach" and (fh.base_dir / "projects" / slug / "sources" / "moi.md").is_file()
    assert json.loads((fh.base_dir / "projects" / slug / "project.json").read_text())["slug"] == slug
    slug2, meta2, _ = fh.import_package(zp, policy="replace")
    assert slug2 == "sach" and meta2["title"] == "Mới"
    assert not (fh.base_dir / "projects" / "sach" / "sources" / "cu.md").exists()  # replace đè thật


def test_import_rejects_traversal_and_keeps_originals(tmp_path):
    """ZIP chứa ../evil + ZIP hỏng giữa chừng → từ chối, project gốc còn nguyên
    CẢ KHI policy=replace (extract+verify xong mới được đụng đích)."""
    import zipfile
    from core.file_handler import SafeFileHandler
    fh = SafeFileHandler(tmp_path / "ws")
    pdir = fh.get_project_dir("sach")
    (pdir / "sources" / "cu.md").write_text("cũ", encoding="utf-8")
    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("project.json", '{"format_version": 1, "slug": "sach"}')
        z.writestr("../../poc.txt", "x")
    with pytest.raises(ValueError, match="không an toàn"):
        fh.import_package(evil, policy="replace")
    assert (pdir / "sources" / "cu.md").read_text(encoding="utf-8") == "cũ"  # replace cũng không mất
    assert not (tmp_path / "poc.txt").exists()
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("project.json", '{"format_version": 1, "slug": "sach"}')
        z.writestr("sources/ok.md", "ok")
    bad.write_bytes(bad.read_bytes()[:20])  # cắt cụt → hỏng giữa chừng
    with pytest.raises(Exception):
        fh.import_package(bad, policy="replace")
    assert (pdir / "sources" / "cu.md").is_file()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_portable.py -q -k "roundtrip or conflict or traversal"`
Expected: FAIL (no attribute)

- [ ] **Step 3: Write minimal implementation**

```python
def build_project_zip(self, slug, dest_zip):
    """Nén ra dest_zip, WHITELIST root: project.json + sources/ + results/ + assets/.
    Bỏ dotfiles; BỎ QUA symlink (không đóng gói dữ liệu ngoài project — mục E);
    chỉ file thật (is_file và không is_symlink). Không đổi project. Trả (count, skipped_links)."""
    ...duyệt từng root cho phép, sorted, z.write...
    # Test: symlink assets/link → ngoài project → assert nội dung đích KHÔNG trong zip.


def import_package(self, zip_path, slug=None, policy="cancel"):
    """Luồng duy nhất cho import + restore. policy: cancel|rename|replace.
    Thứ tự BẮT BUỘC (bảo vệ project cũ): validate manifest → bung vào tmp →
    verify cấu trúc + manifest → MỚI thay thế đích → reindex sau cùng.
    cancel khi trùng → FileExistsError; rename → slug unique + update manifest.slug.
    Trả (slug, manifest, file_rows) để route upsert DB."""
    1. Đọc + validate manifest từ zip (không bung): thử `project.json` ở root, nếu không có mà zip chỉ chứa ĐÚNG 1 thư mục con có `project.json` bên trong → descend vào đó (zip từ thao tác "nén thư mục" ngoài OS — case thực tế phổ biến, không từ chối vô lý). Sai → fallback slug param/stem, manifest {}
    1b. Khi bung: BỎ QUA dotfiles (`.DS_Store`, `__MACOSX/...`) — không nhập rác vào project.
    2. slug = guard_name(slug or manifest.slug or stem); dest = projects/slug
       (param tường minh THẮNG manifest — UI rename gửi slug do user nhập; manifest chỉ là gợi ý.
       Mismatch manifest-vs-dir sau rename: ghi lại manifest theo slug đã chọn, xem bước 7)
    3. dest tồn tại? cancel→FileExistsError / rename→slug unique (chưa đụng đích)
    3. dest tồn tại? cancel→FileExistsError / rename→slug unique (chưa đụng đích)
    4. safe_extract_zip vào tmp (traversal + symlink reject, fail-fast); sau extract, xóa dotfiles/dotdirs trong tmp (`__MACOSX`, `.DS_Store`) — hiện thực: filter `infolist()` trước `extractall`, hoặc rmtree dotdirs + unlink dotfiles sau bung
    5. verify tmp: `project.json` đọc lại sau bung phải hợp lệ (validate như Task 1 — manifest là dấu hiệu project thật, KHÔNG đếm file). Project rỗng (đủ 3 dir trống, manifest ok — đúng trạng thái project mới tạo) VẪN ĐƯỢC import. Legacy KHÔNG manifest: chấp nhận nếu có fallback slug (param tường minh → stem tên file), sau move HỆ THỐNG TỰ TẠO manifest mới (slug + meta rỗng + created_at=now) — không từ chối, không để project không-manifest tồn tại sau import. Chỉ từ chối khi cả manifest lẫn fallback đều không cho slug hợp lệ.
    6. replace + dest tồn tại → rmtree dest (CHỈ tại đây, sau khi tmp đã verified)
    7. os.rename tmp → dest (atomic cùng ổ đĩa); sau move DỰNG LẠI sources/results/assets rỗng (zip không lưu dir rỗng — giữ bất biến project luôn đủ 3 thư mục con, phát hiện khi GET files 404 sau restore); rename → gọi `write_project_manifest(slug_mới, title_cũ, author_cũ, desc_cũ)` lấy từ manifest vừa bung (giữ created_at + meta, chỉ đổi slug — CẤM gọi với chuỗi rỗng làm mất meta)
    8. reindex (scan files) → trả (slug, manifest, file_rows)
```

`safe_extract_zip` cơ bản: resolve + `relative_to` check, reject symlink qua `external_attr`, fail-fast trước khi ghi (giữ từ bản plan cũ, BỎ ma trận limits nhiều tầng).

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_portable.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add core/file_handler.py tests/test_portable.py
git commit -m "feat: package build + import duy nhất"
```

### Task 4: Routes export/import (Phase 1) + UI nút

**Files:**
- Modify: `main.py` (GET export dùng builder + tmp đĩa stream; POST `/api/projects/import` multipart + policy), `web/js/projects.js` + `web/index.html` (nút Import file-picker / Export)
- Test: `tests/test_portable.py` (route), `tests/test_frontend_hygiene.py` (wiring)

- [ ] **Step 1: Write the failing tests**

```python
def test_export_import_via_routes(app, tmp_path):
    """POST project → upload sources + save results sửa tay → export → xóa project → import → đủ hết."""
    call(app, "POST", "/api/projects", {"slug": "Sach", "title": "T"})
    _upload(app, "Sach", "sources", "c1.md", "nguồn")
    s, _, b = call(app, "POST", "/api/save",
                   {"project": "Sach", "file": "c1.md", "content": "dịch tay", "side": "results"})
    assert s == 200
    s, h, zb = call(app, "GET", "/api/projects/Sach/export")
    assert s == 200 and zb[:2] == b"PK"
    import zipfile as _zf, io as _io
    zf = _zf.ZipFile(_io.BytesIO(zb))
    assert "project.json" in zf.namelist() and "results/c1.md" in zf.namelist()
    assert zf.read("results/c1.md").decode("utf-8") == "dịch tay"  # sửa tay bảo toàn
    assert call(app, "DELETE", "/api/projects/Sach")[0] == 200
    # import lại từ bytes vừa tải (multipart file field — pattern upload hiện có)
    boundary = "----PlanTestBoundary"
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"sach.zip\"\r\n"
            f"Content-Type: application/zip\r\n\r\n").encode() + zb + f"\r\n--{boundary}--\r\n".encode()
    import urllib.request
    req = urllib.request.Request(app + "/api/projects/import?policy=cancel", data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req) as r:
        d = json.loads(r.read())
    assert d["slug"] == "Sach"
    assert "c1.md" in json.loads(call(app, "GET", "/api/projects/Sach/files")[2])["results"]


def test_import_missing_db_rebuilds_index(app, tmp_path):
    """Xóa app.db → import zip → project hiện cards + files đủ (index tự tạo)."""
    ...


def test_manifest_failure_blocks_db_commit(app, tmp_path, monkeypatch):
    """SSOT: ghi manifest lỗi → 400, KHÔNG có DB row nửa vời (Task 1 hook manifest-first)."""
    import core.file_handler as fhmod
    def boom(self, *a, **k):
        raise OSError("disk đầy (giả lập)")
    monkeypatch.setattr(fhmod.SafeFileHandler, "write_project_manifest", boom)
    s, _, b = call(app, "POST", "/api/projects", {"slug": "Sach", "title": "T"})
    assert s == 500 and "manifest" in json.loads(b)["error"]  # lỗi server (đĩa), KHÔNG phải 400 client
    import sqlite3
    db = tmp_path / "app.db"  # path theo fixture (tra cứu đúng khi code)
    rows = sqlite3.connect(db).execute("SELECT slug FROM projects WHERE slug='Sach'").fetchall()
    assert rows == []


def test_concurrent_double_archive_serialized(app, tmp_path):
    """Double-click archive cùng project → đúng 1 ZIP hợp lệ, project gốc sạch (lock hẹp)."""
    import threading
    import zipfile
    call(app, "POST", "/api/projects", {"slug": "Sach"})
    ...upload 1 file (helper Task 4)...
    codes = []
    ts = [threading.Thread(target=lambda: codes.append(
        call(app, "POST", "/api/projects/Sach/archive", {})[0])) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(codes) == [200, 404]  # serialize: một thắng + xóa gốc, một hết project (KHÔNG [200,200] — project đã mất sau request đầu)
    zdir = tmp_path / "workspace" / "archive"  # dir archive theo fixture (tra cứu đúng khi code)
    assert zipfile.is_zipfile(zdir / "Sach.zip")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_portable.py -q -k "via_routes or missing_db"`
Expected: FAIL (404 — route chưa có)

- [ ] **Step 3: Write minimal implementation**

Lock hẹp (khai báo cạnh `_translate_lock` trong `main.py`):
```python
_archive_lock = threading.Lock()  # serialize archive/export/import/restore/delete-archive (double-click an toàn)
```
Bọc `with _archive_lock:` quanh body 5 route admin (archive, export, import, restore, delete-archive). Upload/rename/xóa-file KHÔNG bọc (atomic từng file, benign).
Rủi ro dư CHẤP NHẬN có ghi rõ: check `_job_blocks` rồi mới lấy lock — phiên dịch khởi động chen giữa 2 bước vẫn lọt (TOCTOU cũ, có từ trước plan này). Single-user double-click đúng 2 nút đó cùng lúc ~0; không thêm lock chung với translate (tránh serialize cả luồng dịch nặng).
NGOẠI LỆ export: lock CHỈ giữ lúc tạo snapshot ZIP (nén vào tmp), RELEASE trước `_send_file` — client tải chậm không được giữ lock filesystem (stream xong → `finally` unlink tmp).

Thứ tự route (tránh nuốt path): `POST /api/projects/import` đặt TRƯỚC mọi route `/api/projects/{slug}...`; `DELETE /api/projects/{slug}` dùng regex `[^/]+` nên không nhầm `import` thành slug — worker verify bằng test route 404/405 khi code. `POST .../reindex` route riêng, không gộp.

Export: tmp đĩa + `_send_file`, resolve trực tiếp KHÔNG `get_project_dir` để tránh thư mục ma. KHÔNG refresh/ghi lại `project.json` khi export — export là luồng đọc, `exported_at` giữ nguyên thời điểm sửa metadata gần nhất (tránh side-effect đổi mtime project + đỡ 1 write; ai cần freshness xem mtime zip). Test assert `project.json` trong zip KHỚP NGUYÊN file trên đĩa.
Import: parse multipart theo pattern upload hiện có — NHƯNG không dùng `rsplit(b"\r\n--")` (binary zip có thể chứa sequence đó → cắt sai file). Bóc đúng closing boundary (`--boundary--`) từ Content-Type header, content = giữa header-đầu và boundary-cuối. MVP CHẤP NHẬN đọc raw body vào RAM (local-only). Do đó DoD KHÔNG tuyên bố "RAM đứng yên" cho chiều import; chỉ export (nén + stream từ tmp đĩa) giữ cam kết nhẹ RAM. Streaming upload theo chunk là follow-up riêng khi đo được vấn đề. Lưu tmp → `import_package(tmp, slug?, policy)` → `_save_project_meta` + reindex rows → 409 khi cancel-trùng (FileExistsError), 400 manifest/zip hỏng.
UI: nút Import (input file ẩn + POST FormData kèm `policy=cancel` mặc định) / Export (`location.href`) trên card + trang Dự Án; khi server trả 409 trùng slug → `confirm("Đã tồn tại. Ghi đè toàn bộ?")` → có: gửi lại `policy=replace` (confirm rõ vì thay toàn bộ nội dung) → không: `prompt("Nhập slug mới (để trống = hủy):")` → có chữ: gửi lại `policy=rename&slug=...` → trống: toast hủy. Native confirm/prompt, zero-dependency (đúng quy ước repo). Hygiene assert wiring + DOM-textContent + chuỗi policy đủ 3 nhánh.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/test_portable.py tests/test_frontend_hygiene.py -q && node --check web/js/projects.js && echo JS-OK`
Expected: PASS + JS-OK

- [ ] **Step 5: Commit**

```bash
git add main.py web/js/projects.js web/index.html tests/test_portable.py tests/test_frontend_hygiene.py
git commit -m "feat: routes export/import + UI"
```

---

## Phase 2: Archive/Backup/Restore trên nền portable

### Task 5: Archive = export + xóa + tên auto-unique

**Files:**
- Modify: `main.py` (POST `.../archive` viết lại gọn), `core/file_handler.py` (bỏ strategy check/copy — chỉ auto-unique)
- Test: `tests/test_portable.py`

Thay thế route archive cũ (strategy check/overwrite/copy + confirm 3-bước): **1 confirm UI** + backend `build_project_zip` → `testzip` → `os.replace` vào `archive/{slug}.zip` (trùng → `{slug}_{YYYYMMDD_HHMMSS}.zip`, trùng giây → `_2…`) → `rmtree` gốc + xóa rows. Test cũ `test_project_archive` cập nhật shape mới (giữ tương thích ở mức: vẫn 200 + zip hợp lệ + gốc bị xóa).

### Task 6: Kho (list/download/delete) + restore là import

**Files:**
- Modify: `main.py` (`GET /api/archives`, download, `DELETE`, `POST .../restore` gọi `import_package` với nguồn là file kho; conflict → 409 kèm slug để user tự đổi tên/xóa rồi thử lại, KHÔNG tự rename lén), `core/file_handler.py` (không có `restore_archive` riêng — chỉ import)
- Test: route round-trip archive→restore đủ metadata; 409 trùng; kho CRUD.

### Task 7: UI kho + archive 1-confirm + docs đóng

**Files:**
- Modify: `web/js/projects.js` + `web/index.html` (`archDlg` giữ thiết kế cũ: `tbody#archRows`), `docs/04_*` (bảng endpoint 45–51 dưới đây), `CHANGELOG.md`, `docs/16_*` (tick backlog archive)
- Test: hygiene + full suite + manual 50–100MB (export RAM nhẹ nhờ tmp đĩa; tmp sạch).

Bảng endpoint thêm sau row 44 của `docs/04_*` (8 route thực tế — download và delete là 2 route):

```
| 45 | `GET /api/projects/{slug}/export` | — | zip stream `application/zip` | Project giữ nguyên; whitelist root + bỏ symlink/dotfiles; tmp đĩa; 404 không tạo thư mục ma; manifest giữ nguyên (chỉ tạo từ DB nếu legacy thiếu) |
| 46 | `POST /api/projects/import` (multipart) | file zip + `slug?` + `policy=cancel\|rename\|replace` | `{success,slug}` / 409 trùng (cancel) | Validate → tmp → verify → thay thế → reindex; MVP đọc raw-RAM |
| 47 | `POST /api/projects/{slug}/archive` | `{}` (1 confirm UI) | `{success,archive_file,size,path}` | Tên auto-unique; testzip trước xóa; 409 khi đang dịch; lock hẹp |
| 48 | `GET /api/archives` | — | `{archives:[{filename,size,mtime}]}` | Mới nhất trước; số thô, display ở frontend |
| 49 | `GET /api/archives/download?file=` | — | zip stream | `.zip` + traversal check; project giữ nguyên |
| 50 | `DELETE /api/archives?filename=` | — | `{success:true}` | Xóa vĩnh viễn (1 confirm rõ ràng ở UI) |
| 51 | `POST /api/archives/restore` | `{"filename"}` | `{success,slug}` / 409 slug tồn tại | Alias của import (nguồn = file kho); giữ zip; manifest → meta |
| 52 | `POST /api/projects/{slug}/reindex` | — | `{"files": n}` | Quét lại rows từ filesystem; import/restore tự gọi |
```

---

## DoD + test portable (checklist tay sau code)

- [ ] Tạo project → `project.json` tồn tại. Sửa metadata → manifest cập nhật.
- [ ] Upload source + result + sửa result tay → export giữ nguyên toàn bộ.
- [ ] Export sang workspace khác (xóa `app.db` trước) → import mở được ngay, đủ meta.
- [ ] Import conflict → cancel giữ nguyên / rename slug+mới manifest / replace đè đúng.
- [ ] Archive rồi restore → metadata + nội dung đầy đủ (khác bản cũ: title/author còn).
- [ ] Project cũ không manifest → boot migration ghi từ SQLite; import zip cũ → fallback.
- [ ] ZIP traversal/symlink → từ chối, không file lọt, project gốc còn nguyên.
- [ ] ZIP hỏng giữa chừng → không mất project/ZIP gốc, tmp dọn sạch.
- [ ] 50–100MB vòng đầy đủ: export stream nhẹ RAM (tmp đĩa), import chấp nhận raw-RAM theo MVP (ghi rõ, không tuyên bố ngược lại), tmp dọn sạch.
- [ ] Full pytest xanh (trừ đỏ local có sẵn), node check + `.mjs` xanh.

---

## Quyết định khóa (vòng 3 — portable)

| Quyết định | Lý do (ý kiến maintainer) |
|---|---|
| Manifest là contract chính, DB là index tái tạo | Đồng ý — đây là thay đổi đúng nhất: "backup" phải khôi phục đầy đủ, copy thư mục là dùng được |
| Single package format, restore = import | Đồng ý — xóa `restore_archive` riêng, một hàm một test-suite, không trôi 2 luồng |
| Bỏ strategy 3-mode, confirm 3-bước, limits nhiều tầng | Đồng ý — 1 confirm + auto-unique đủ cho local |
| Lock HẸP (archive/export/import/restore/delete-archive), không lock upload/rename | Đồng ý một phần — double-click archive/import đồng thời là race thật; 1 `threading.Lock` bọc 5 route admin là đủ, không queue/worker. Upload/rename giữ nguyên (atomic từng file, benign) |
| GIỮ symlink-reject (3 dòng, cùng hàm traversal) | Không đồng ý bỏ hẳn — symlink trong zip thoát ra ngoài qua file-serving sau này; cost ~0, giữ lại |
| Slug từ manifest, fallback param → stem file | Đồng ý; mismatch → slug theo thư mục đích, meta theo manifest |
| Migration ở boot (idempotent, chỉ file thiếu) | Đồng ý thay vì endpoint riêng — không thêm API, chạy rẻ |
| Upload zip lớn đọc raw theo pattern cũ | Đồng ý tạm — nhất quán codebase; streaming upload là follow-up riêng nếu đo được RAM vấn đề |
| `runs` ở lại máy cũ | Đồng ý, ghi rõ trong docs để không bị gọi là thiếu |

## Quyết định khóa (vòng 4 — review code hiện tại)

| Quyết định | Lý do |
|---|---|
| Task 0: `require_project_dir` cho mọi luồng đọc, `get_project_dir` chỉ luồng tạo | Đồng ý — `mkdir` trong getter là code smell hiện hữu; slug lạ không được sinh project ma (export/info/files/plugin-ctx) |
| Helper `_save_project_meta` duy nhất (manifest→DB) | Đồng ý — metadata một nơi ghi, 5 callers gọi chung; tránh 5 bản drift nhau |
| Reindex: cặp đủ/done, chỉ-sources/new, chỉ-results/done, binary skip | Schema không side nên một row đại diện cặp; results-only là artifact hoàn chỉnh → done; binary không đếm chunk được → skip có ghi rõ |
| Endpoint `reindex` tường minh + import/restore tự gọi | Đồng ý — không side-effect trong GET, không boot-scan đắt; DB status không bao giờ tuyệt đối |
| Export whitelist root + bỏ symlink | Đồng ý — builder không được đóng gói dữ liệu ngoài project qua `rglob` mù + symlink |
| MVP raw-RAM cho import, sửa DoD tương ứng | Đồng ý — không tuyên bố "RAM đứng yên" trong khi đọc raw body; export giữ cam kết nhẹ RAM |
| Triage giữ nguyên: không audit trail, không backup đa-phiên bản tự động, không runs, không quotas, không streaming | Đồng ý toàn bộ — đúng tinh thần single-user local |

## Quyết định khóa (vòng 5 — đo bằng manifesto)

> Thước đo duy nhất: single-user + local + đơn giản hữu dụng (§5 litmus, §7 "kẻ tấn công ở đâu"). User tự ý thức thao tác của mình (đã confirm) — không dự trù quá nhiều tình huống, không phức tạp hóa.

| Quyết định | Lý do |
|---|---|
| BÁC múa backup-rename (đổi tên cũ→backup→đổi tmp vào→xóa backup→khôi phục khi lỗi) | Sau tmp verified, `rmtree + rename` cùng ổ đĩa hỏng gần như không thể; bước khôi phục cũng hỏng y vậy. 4 bước thêm không giảm rủi ro thực — vi phạm "không phức tạp hóa". Giữ verify-xong-mới-đụng-đích + test corrupt/replace |
| Validate manifest KHOAN DUNG (sai kiểu→default, version lạ→{}, timestamp chỉ check str) | Zip làm tay/zip cũ phải đọc được (portable); validate cứng phá đúng mục tiêu copy-dùng-ngay. Tách `read_` (full) vs `project_meta` (3 field UI) thì rẻ và rõ — chấp nhận |
| `get_source/output_path` + `read_source` → require; `save_output` tự mkdir parent | Đồng ý mở rộng Task 0 xuống core (CLI dùng chung) — đọc không bao giờ tạo; ghi tự lo parent (2 dòng). Worker kiểm tra lại `run.py` |
| GET info slug lạ: "tạo rỗng + 200" → 404 (+ cập nhật test/UI/plugin) | Behavioral change đúng nhưng phải ghi rõ — không phải breaking xấu, là hết project ma. Đã ghi trong Task 0 |
| `scan` lấy `max_chunk_chars` LIVE từ config, không cứng 16000 | Đồng ý — reindex sau đổi config không được lệch chunk_count lúc dịch thật (1 dòng `AppConfig`) |
| UI conflict: 409 → confirm replace → prompt() slug rename / để trống cancel | Đồng ý — native, zero-dep, đủ 3 policy tới được tay user (không để 2 policy chết trên backend) |
| Lock TRỪ stream export (release trước `_send_file`) | Đồng ý — client chậm không được giữ lock filesystem; archive/import/restore/delete giữ xuyên suốt (đổi trạng thái) |
| Migration dọn DB rows mồ côi (slug mất thư mục) | Đồng ý — DB là cache nên dọn an toàn; archive xóa đĩa-trước-DB-sau có thể sót row |
| Thứ tự route: import trước slug-routes; verify `import` không bị nuốt | Đồng ý — ghi explicit trong Task 4, worker test 404/405 khi code |

## Phản biện vòng 6 — Review theo manifesto (11/09/2026)

### Kết luận tổng thể

Bản kế hoạch hiện tại đã đi đúng hướng: project là package portable độc lập,
`project.json` là nguồn sự thật, `app.db` chỉ là index tái tạo được. Phạm vi này
phù hợp với app local, một người dùng, không public và không cần queue/checkpoint.

Không cần bổ sung thêm lớp bảo vệ hoặc hệ thống backup phức tạp. Tuy nhiên, trước
khi triển khai cần chốt các điểm logic dưới đây để tránh mất dữ liệu hoặc làm sai
ý nghĩa portable.

### Các điểm bắt buộc phải sửa trước khi code

1. **Mâu thuẫn manifest thiếu/sai:** Contract cho phép ZIP cũ/ZIP thủ công thiếu
   manifest fallback bằng `slug` request hoặc stem tên file, nhưng Task 3 lại yêu
   cầu `project.json` hợp lệ sau khi bung. Chốt: package mới phải có manifest;
   package legacy thiếu/sai manifest được import nếu có fallback slug, sau đó hệ
   thống tạo manifest mới. Version không hỗ trợ không được làm crash toàn luồng.

2. **Ưu tiên slug khi rename import:** UI gửi `policy=rename&slug=...`, nhưng
   công thức `manifest.slug or slug or stem` sẽ bỏ qua slug người dùng. Chốt thứ
   tự: slug tường minh từ request → `manifest.slug` → stem file. Sau rename phải
   cập nhật `project.json.slug`.

3. **Không làm mất project khi `replace`:** Chỉ xóa project cũ sau khi ZIP đã
   được bung vào thư mục tạm và validate thành công. ZIP hỏng, traversal hoặc
   manifest lỗi phải giữ nguyên project cũ.

4. **Không refresh manifest hợp lệ từ DB khi export:** `project.json` là SSOT.
   Export dùng manifest hiện tại trên filesystem; chỉ tạo manifest từ DB cho
   project legacy chưa có manifest. Không để DB cũ ghi đè chỉnh sửa metadata trên
   đĩa.

5. **Không nuốt lỗi khi ghi manifest:** `_save_project_meta()` phải ghi manifest
   trước rồi mới cập nhật DB. Nếu ghi manifest thất bại, request báo lỗi và không
   commit DB. Route create cũng phải dọn thư mục mới nếu tạo thư mục xong nhưng
   ghi manifest thất bại, tránh project ma.

6. **`require_project_dir` phải áp dụng xuống core:**
   `get_source_path()`, `get_output_path()` và `read_source()` phải là luồng đọc
   không tạo thư mục. `save_output()` tự tạo parent trước khi ghi. Kiểm tra cả
   `_glossary_for_chunk()`, plugin context và CLI `run.py`, không chỉ các route
   trong `main.py`.

7. **Cho phép project rỗng hợp lệ:** Project có manifest hợp lệ và ba thư mục
   chuẩn rỗng vẫn được export/import. Không dùng điều kiện “phải có file” để phân
   biệt project thật với project ma.

8. **Lock chỉ giữ trong lúc thay đổi trạng thái:** Lock hẹp cho archive/import/
   restore/delete là chấp nhận được để chống double-click. Với export, chỉ giữ
   lock lúc tạo ZIP tạm; release trước `_send_file()` để client tải chậm không
   chặn thao tác filesystem khác.

### Các điểm cần ghi rõ nhưng không phải blocker

- Tên thư mục là slug runtime; manifest luôn đồng bộ theo tên thư mục sau import
  hoặc migration. Mismatch không tạo identity thứ hai.
- Reindex là heuristic khôi phục cache. Schema `files` không có `side`, nên giữ
  semantics: source+result=`done`, chỉ source=`new`, chỉ result=`done`, binary
  không index nhưng vẫn hiện trên filesystem.
- `chunk_count` khi reindex phải dùng `max_chunk_chars` hiện tại từ config.
- UI import phải có đủ ba nhánh `cancel/replace/rename`; native confirm/prompt là
  đủ, không cần dialog framework.
- Import hiện đọc ZIP raw vào RAM là giới hạn MVP đã chấp nhận; không đồng thời
  tuyên bố import 50–100MB là “RAM đứng yên”. Chỉ export giữ cam kết stream nhẹ.
- Export chỉ whitelist `project.json`, `sources/`, `results/`, `assets/`; bỏ
  dotfile và symlink để không đóng gói dữ liệu ngoài project.
- Bảng endpoint có 8 route thực tế, không phải 7, vì download và delete là hai
  route dù đang trình bày chung một dòng.
- Số test portable thực tế nhiều hơn con số “10 test”; cập nhật mô tả cho khớp
  khi viết test thật.

### Đánh giá theo manifesto

Giữ các tính năng sau: `project.json`, export/import portable, archive/restore
dùng chung package, reindex thủ công, và bảo toàn kết quả chỉnh sửa tay.

Không mở rộng thêm trong phase này: audit trail, đóng gói `runs`, backup nhiều
phiên bản, quota zip nhiều tầng, queue/worker, checkpoint, hoặc streaming upload.

Sau khi chốt tám điểm bắt buộc ở trên, kế hoạch không làm phình kiến trúc và có
thể triển khai mà không phá luồng dịch hiện tại, CLI, project cũ hoặc archive
route tương thích (`path` vẫn được giữ trong response cũ).

## Phản biện vòng 7 — Tự review sau khi áp dụng (11/09/2026)

1. **Suýt đưa sai test concurrent:** tôi từng sửa expectation `[200,404]` thành `[200,200]` với lý do "auto-unique benign" — SAI. Với lock, request thứ hai thấy project đã bị xóa nên 404 mới đúng; auto-unique chỉ xử trùng tên zip theo thời gian. Đã revert + sửa luôn dòng lý do trong mục KHÔNG-làm (lock mới là thứ giữ test đúng, không phải unique-name).
2. **Rename mất meta:** spec cũ ghi "ghi lại manifest.slug" nhưng `write_project_manifest(newslug)` rỗng sẽ xóa title/author. Chốt: truyền meta cũ vào, chỉ đổi slug (created_at giữ qua prev).
3. **Export refresh manifest là side-effect trên luồng đọc**, mâu thuẫn "project không bị thay đổi": bỏ refresh; `exported_at` = lần sửa metadata gần nhất; chỉ tạo manifest từ DB khi legacy thiếu.
4. **Slug param tường minh thắng manifest** (UI rename gửi slug user nhập) — đã đảo thứ tự trong contract và Task 3.
5. **ZIP bọc 1 thư mục + dotfiles:** chấp nhận descend 1 cấp nếu chứa `project.json`; xóa dotfiles sau bung (ghi explicit, không để worker tự đoán).
6. **OSError → 500** thay vì 400 (lỗi server, không phải lỗi client) — đã sửa test + hook.
7. **Multipart binary:** cấm `rsplit(b"\r\n--")` (ZIP chứa sequence đó sẽ bị cắt sai) — bóc đúng closing boundary từ header.
8. **`ensure_portable_projects` thiếu DB handle** trong signature — đã sửa thành `(fh, db)`.
9. **Legacy `_migrate_translated`:** sau tách require, luồng đọc không migrate nữa — chấp nhận có ghi rõ (pre-v2.6, cực hiếm) + 1 dòng CHANGELOG, không nhân bản migrate.
10. **Create-route dọn ma:** `write_project_manifest` không mkdir; route create track `created` flag, lỗi → chỉ rmtree khi dir do chính request tạo (không bao giờ rmtree ở update).
11. **Endpoint đếm lại = 8 route** (download/delete tách dòng), test count `~20`, residue TOCTOU job-check-vs-lock ghi chấp nhận (single-user, có từ trước).
