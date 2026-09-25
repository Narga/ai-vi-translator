"""Đọc/ghi file an toàn: sanitize tên + relative_to() chống path traversal."""

import datetime
import json
import os
import shutil
import zipfile
from pathlib import Path

from core.fileops import atomic_write_text, guard_name  # helper dùng chung (R2#archi)

_TESTZIP_LIMIT = 100 * 1024 * 1024  # 100MB: dưới thì testzip, trên chỉ check size

MANIFEST_NAME = "project.json"
MANIFEST_VERSION = 1

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WORKSPACE = PROJECT_ROOT / "workspace"

PACKAGE_ROOTS = ("project.json", "sources", "results", "assets")


def safe_extract_zip(zip_path: Path, target_dir: Path) -> None:
    """Bung zip an toàn: fail-fast validate TOÀN BỘ entries trước khi ghi file nào.
    Chặn: traversal (`..`/absolute posix + drive-letter Windows), symlink/special
    qua `external_attr` (zip Windows attr=0 được cho qua), trùng tên sau resolve."""
    import re
    import stat
    target = target_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        seen = set()
        for info in infos:
            name = info.filename
            if (name.startswith("/") or re.match(r"^[A-Za-z]:", name)
                    or ".." in Path(name).parts):
                raise ValueError(f"Tập tin zip không an toàn: {name}")
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000 or (info.external_attr != 0
                                    and mode not in (0o100000, 0o040000, 0)):
                raise ValueError(f"Tập tin zip không an toàn (symlink/special): {name}")
            dest = (target / name).resolve()
            try:
                dest.relative_to(target)
            except ValueError:
                raise ValueError(f"Tập tin zip không an toàn: {name}")
            key = str(dest)
            if key in seen:
                raise ValueError(f"Tập tin zip trùng tên: {name}")
            seen.add(key)
        zf.extractall(target)


def archive_slug_of(filename: str) -> str:
    """'kiem_hiep_20260909_223000_2.zip' -> 'kiem_hiep'. KHÔNG validate tồn tại."""
    import re
    base = filename[:-4] if filename.endswith(".zip") else filename
    return re.sub(r"_\d{8}_\d{6}(_\d+)?$", "", base)


class SafeFileHandler:
    def __init__(self, workspace_dir: Path = DEFAULT_WORKSPACE):
        self.base_dir = Path(workspace_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _sanitize_name(self, name: str) -> str:
        return guard_name(name)  # NFC + từ chối rỗng/./.. /separator, dùng chung mọi endpoint

    def _validate_path(self, target_path: Path) -> Path:
        resolved = target_path.resolve()
        try:
            resolved.relative_to(self.base_dir)
        except ValueError:
            raise ValueError(f"Đường dẫn không an toàn, nằm ngoài workspace: {target_path}")
        return resolved

    def get_project_dir(self, slug: str) -> Path:
        clean_slug = self._sanitize_name(slug)
        p = self._validate_path(self.base_dir / "projects" / clean_slug)
        (p / "sources").mkdir(parents=True, exist_ok=True)
        (p / "results").mkdir(parents=True, exist_ok=True)
        (p / "assets").mkdir(parents=True, exist_ok=True)
        self._migrate_translated(p)  # legacy translated/ -> results/
        return p

    def require_project_dir(self, slug: str) -> Path:
        """Đọc/sửa/xóa: validate + tồn tại, KHÔNG mkdir (khác get_project_dir)."""
        clean = self._sanitize_name(slug)
        pdir = self._validate_path(self.base_dir / "projects" / clean)
        if not pdir.is_dir():
            raise FileNotFoundError(f"Không tìm thấy dự án: {slug}")
        return pdir

    def write_project_manifest(self, slug, title="", author="", description=""):
        """Ghi manifest atomic. Giữ created_at lần đầu, luôn refresh updated_at.
        KHÔNG mkdir — caller create đã tạo khung và dọn ma khi lỗi."""
        clean = self._sanitize_name(slug)
        pdir = self._validate_path(self.base_dir / "projects" / clean)
        prev = self.read_project_manifest(pdir)
        now = datetime.datetime.now().isoformat(timespec="seconds")
        data = {"format_version": MANIFEST_VERSION, "slug": clean,
                "title": title or "", "author": author or "",
                "description": description or "",
                "created_at": prev.get("created_at") or now, "updated_at": now}
        atomic_write_text(pdir / MANIFEST_NAME, json.dumps(data, ensure_ascii=False, indent=2))

    def read_project_manifest(self, pdir):
        """Trả FULL manifest đã validate (giữ slug + timestamps — không làm mất).
        Khoan dung: sai JSON → {}; version lạ → {}; field sai kiểu → default
        (str → "", timestamps chỉ check str, không parse format)."""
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
        """3 field cho UI/listing (title/author/description)."""
        m = self.read_project_manifest(pdir)
        return {"title": m.get("title", ""), "author": m.get("author", ""),
                "description": m.get("description", "")}

    def build_project_zip(self, slug, dest_zip):
        """Nén ra dest_zip theo WHITELIST root: project.json + sources/ + results/ + assets/.
        Bỏ dotfiles; BỎ QUA symlink (không đóng gói dữ liệu ngoài project);
        chỉ file thật. Không đổi project. Trả (count, skipped_links)."""
        pdir = self.require_project_dir(slug)
        if not (pdir / MANIFEST_NAME).is_file():
            self.write_project_manifest(pdir.name)  # legacy: tạo từ rỗng (không đọc DB ở core)
        count, skipped = 0, []
        with zipfile.ZipFile(dest_zip, "w", zipfile.ZIP_DEFLATED) as z:
            names = [MANIFEST_NAME] + sorted(
                str(p.relative_to(pdir)).replace("\\", "/")
                for sub in ("sources", "results", "assets")
                for p in (pdir / sub).rglob("*") if (pdir / sub).is_dir())
            for arc in names:
                src = pdir / arc
                if src.is_symlink():
                    skipped.append(arc)  # không đóng gói dữ liệu ngoài project
                    continue
                if not src.is_file() or src.name.startswith("."):
                    continue
                z.write(src, arc)
                count += 1
        return count, skipped

    def scan_project_files(self, slug, max_chars):
        """Quét filesystem → [(filename, status, chunks, chars)] cho reindex.
        Một row đại diện cặp source/result: cặp đủ → done; chỉ sources → new;
        chỉ results → done; binary/đọc lỗi → BỎ QUA (listing vẫn thấy).
        chunks đếm trên bản results nếu có (bản dùng cuối), else sources.
        max_chars BẮT BUỘC do caller truyền (route HTTP đọc config 1 nơi) —
        layer file không tự đọc AppConfig (phá import vòng, D5)."""
        from core.chunker import split_text  # import muộn, tránh circular
        pdir = self.require_project_dir(slug)
        src = {f.name for f in (pdir / "sources").iterdir() if f.is_file()} \
            if (pdir / "sources").is_dir() else set()
        res = {f.name for f in (pdir / "results").iterdir() if f.is_file()} \
            if (pdir / "results").is_dir() else set()
        out = []
        for name in sorted(src | res):
            text = None
            for side in ("results", "sources"):
                if (name in res if side == "results" else name in src):
                    try:
                        text = (pdir / side / name).read_bytes().decode("utf-8")
                        break
                    except UnicodeDecodeError:
                        text = None
                        break  # binary → skip row (vẫn hiện ở listing)
            if text is None:
                continue
            status = "done" if name in res else "new"
            chunks = len(split_text(text, max_chars)) if text.strip() else 0
            out.append((name, status, chunks, len(text.encode("utf-8"))))
        return out

    def import_package(self, zip_path, slug=None, policy="cancel", *, max_chars):
        """Luồng duy nhất cho import + restore. policy: cancel|rename|replace.
        max_chars BẮT BUỘC (keyword-only) để reindex — route truyền từ config (D5).
        Thứ tự BẮT BUỘC (bảo vệ project cũ): validate manifest → bung vào tmp →
        verify + manifest → MỚI thay thế đích → reindex sau cùng.
        Trả (slug, manifest, file_rows) để route upsert DB."""
        import tempfile
        if policy not in ("cancel", "rename", "replace"):
            raise ValueError(f"policy phải là cancel|rename|replace, nhận được: {policy!r}")
        zp = Path(zip_path)
        if not zp.is_file():
            raise FileNotFoundError(f"Không tìm thấy file ZIP: {zip_path}")
        (self.base_dir / "projects").mkdir(parents=True, exist_ok=True)  # tmp cần parent tồn tại
        # 1. Đọc manifest (không bung): root, hoặc descend 1 cấp duy nhất chứa project.json
        with zipfile.ZipFile(zp, "r") as zf:
            names = zf.namelist()
            prefix = ""
            if MANIFEST_NAME not in names:
                tops = {n.split("/", 1)[0] for n in names if "/" in n}
                cands = [t for t in tops if f"{t}/{MANIFEST_NAME}" in names]
                if len(cands) != 1:
                    # fallback: slug param/stem, manifest rỗng
                    base = Path(str(zip_path)).stem
                    manifest, wanted = {}, slug or base
                else:
                    prefix = cands[0] + "/"
                    manifest = self._parse_manifest_bytes(zf.read(prefix + MANIFEST_NAME))
                    wanted = slug or manifest.get("slug") or cands[0]
            else:
                manifest = self._parse_manifest_bytes(zf.read(MANIFEST_NAME))
                wanted = slug or manifest.get("slug") or Path(str(zip_path)).stem
        # 2.slug đích (param tường minh thắng manifest)
        clean = self._sanitize_name(wanted)
        dest = self._validate_path(self.base_dir / "projects" / clean)
        if dest.exists():
            if policy == "cancel":
                raise FileExistsError(f"Dự án '{clean}' đã tồn tại (policy=cancel)")
            if policy == "rename":
                clean = self._unique_slug(clean)
                dest = self._validate_path(self.base_dir / "projects" / clean)
        # 3+4. bung vào tmp (fail-fast) + xóa dotfiles + verify manifest sau bung
        # 3+4. bung vào tmp qua safe_extract (đủ mọi check) + dồn prefix + xóa dotfiles
        tmp = Path(tempfile.mkdtemp(dir=str(self.base_dir / "projects"), prefix=".import_"))
        try:
            safe_extract_zip(zp, tmp)
            if prefix:  # zip bọc 1 thư mục: dồn nội dung lên root tmp
                sub = tmp / prefix.rstrip("/")
                for child in sorted(sub.iterdir()):
                    target = tmp / child.name
                    if target.exists():
                        raise ValueError(f"Tập tin zip trùng tên sau dồn thư mục: {child.name}")
                    shutil.move(str(child), str(target))
                shutil.rmtree(sub, ignore_errors=True)
            self._drop_dotfiles(tmp)
            got = self.read_project_manifest(tmp)
            if not got:  # legacy/fallback: tạo manifest mới (không từ chối)
                stem_meta = {"title": manifest.get("title", "") if manifest else "",
                             "author": manifest.get("author", "") if manifest else "",
                             "description": manifest.get("description", "") if manifest else ""}
                got = {"format_version": MANIFEST_VERSION, "slug": clean, **stem_meta,
                       "created_at": "", "updated_at": ""}
            # 5. replace: CHỈ rmtree sau khi tmp verified
            if dest.exists():
                if policy != "replace":
                    raise FileExistsError(f"Dự án '{clean}' đã tồn tại (policy={policy})")
                shutil.rmtree(dest)
            os.replace(tmp, dest)  # atomic cùng ổ đĩa
            tmp = None
            for sub in ("sources", "results", "assets"):  # zip không lưu dir rỗng → dựng lại
                (dest / sub).mkdir(parents=True, exist_ok=True)
            # 6. đồng bộ slug manifest theo dirname (dirname thắng) + reindex
            final_meta = dict(got)
            final_meta["slug"] = dest.name
            self.write_project_manifest(dest.name, final_meta.get("title", ""),
                                        final_meta.get("author", ""),
                                        final_meta.get("description", ""))
            rows = self.scan_project_files(dest.name, max_chars)
            return dest.name, self.read_project_manifest(dest), rows
        finally:
            if tmp is not None and Path(tmp).exists():
                shutil.rmtree(tmp, ignore_errors=True)

    def _parse_manifest_bytes(self, raw: bytes) -> dict:
        """Validate manifest từ bytes zip. Sai → {} (fallback tiếp)."""
        try:
            d = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}
        if not isinstance(d, dict) or d.get("format_version") != MANIFEST_VERSION:
            return {}
        s = lambda v: v[:500] if isinstance(v, str) else ""
        return {"slug": s(d.get("slug")), "title": s(d.get("title")),
                "author": s(d.get("author")), "description": s(d.get("description"))}

    def _unique_slug(self, slug: str) -> str:
        i = 2
        while True:
            cand = f"{slug}_{i}"
            if not (self.base_dir / "projects" / cand).exists():
                return cand
            i += 1

    def _drop_dotfiles(self, root: Path) -> None:
        """Xóa dotfiles/dotdirs sau bung (rác macOS) — project.json không dotfile nên an toàn."""
        for p in sorted(root.rglob("*"), reverse=True):
            if p.name.startswith(".") and p.name != ".":
                if p.is_dir() and not p.is_symlink():
                    shutil.rmtree(p, ignore_errors=True)
                else:
                    try:
                        p.unlink()
                    except OSError:
                        pass

    def get_side_dir(self, slug: str, side: str) -> Path:
        """Thư mục sources|results của project (validate cả slug lẫn side)."""
        if side not in ("sources", "results"):
            raise ValueError(f"side phải là sources|results, nhận được: {side!r}")
        return self._validate_path(self.get_project_dir(slug) / side)

    @staticmethod
    def _migrate_translated(proj_dir: Path) -> None:
        """Chuyển file từ translated/ cũ sang results/ (không đè file đã có)."""
        old = proj_dir / "translated"
        new = proj_dir / "results"
        if not old.is_dir():
            return
        for f in old.iterdir():
            if f.is_file() and not (new / f.name).exists():
                f.rename(new / f.name)
        try:
            old.rmdir()  # chỉ xóa khi đã rỗng
        except OSError:
            pass

    def get_source_path(self, slug: str, filename: str) -> Path:
        clean_file = self._sanitize_name(filename)
        return self._validate_path(self.require_project_dir(slug) / "sources" / clean_file)

    def get_output_path(self, slug: str, filename: str) -> Path:
        clean_file = self._sanitize_name(filename)
        return self._validate_path(self.require_project_dir(slug) / "results" / clean_file)

    def read_source(self, slug: str, filename: str) -> str:
        file_path = self.get_source_path(slug, filename)
        if not file_path.exists():
            raise FileNotFoundError(f"Không tìm thấy file nguồn: {file_path}")
        try:
            return file_path.read_text(encoding="utf-8")  # strict: file lỗi encoding bị từ chối (26 v2 B8a)
        except UnicodeDecodeError:
            raise ValueError(
                f"File không phải UTF-8 hợp lệ: {filename}. "
                "Mở bằng editor và lưu lại UTF-8 rồi dịch tiếp.")

    def save_output(self, slug: str, filename: str, content: str):
        clean_file = self._sanitize_name(filename)
        out_path = self._validate_path(self.require_project_dir(slug) / "results" / clean_file)
        out_path.parent.mkdir(parents=True, exist_ok=True)  # luồng ghi tự lo parent
        atomic_write_text(out_path, content)

    def delete_file(self, slug: str, filename: str, side: str | None = None) -> None:
        """Xóa file. side=None (mặc định): cả sources/ và results/ như cũ;
        side=sources|results: chỉ xóa đúng 1 bên. Tồn tại bên nào xóa bên đó."""
        clean = self._sanitize_name(filename)
        subs = (side,) if side else ("sources", "results")
        if side:
            self.get_side_dir(slug, side)  # side lạ -> ValueError (400), chặn traversal
        found = False
        for sub in subs:
            p = self._validate_path(self.get_project_dir(slug) / sub / clean)
            if p.is_file():
                p.unlink()
                found = True
        if not found:
            raise FileNotFoundError(f"Không tìm thấy file: {filename}")

    def rename_paired(self, slug: str, old: str, new: str, side: str | None = None):
        """Đổi tên ở MỌI bên chứa old (sources/results giữ cặp cùng tên).
        side=sources|results: chỉ đổi đúng 1 bên. Va chạm -> _conflict từng bên
        (không ghi đè, không báo lỗi). Trả [(side, newname)]. Không thấy old ở đâu -> FileNotFoundError."""
        from core.fileops import unique_name
        clean_old = self._sanitize_name(old)
        clean_new = self._sanitize_name(new)
        if side:
            self.get_side_dir(slug, side)  # side lạ -> ValueError (400), chặn traversal
        getters = {"sources": self.get_source_path, "results": self.get_output_path}
        subs = (side,) if side else ("sources", "results")
        out = []
        for sub in subs:
            src = getters[sub](slug, clean_old)
            if not src.is_file():
                continue
            dest_name = clean_new if not (src.parent / clean_new).exists() \
                else unique_name(src.parent, clean_new)
            src.rename(src.parent / dest_name)
            out.append((sub, dest_name))
        if not out:
            raise FileNotFoundError(f"Không tìm thấy file: {old}")
        return out

    def delete_project(self, slug: str) -> None:
        clean = self._sanitize_name(slug)
        d = self._validate_path(self.base_dir / "projects" / clean)
        if not d.is_dir():
            raise FileNotFoundError(f"Không tìm thấy dự án: {slug}")
        shutil.rmtree(d)

    def _archive_path(self, filename: str) -> Path:
        """Validate tên zip nằm trong archive/ và là file. Chung cho download/restore/delete."""
        clean = self._sanitize_name(filename)
        if "." not in clean or clean.rsplit(".", 1)[-1].lower() != "zip":
            raise ValueError(f"Chỉ xử lý file .zip: {filename!r}")
        target = (self.base_dir / "archive" / clean).resolve()
        try:
            target.relative_to((self.base_dir / "archive").resolve())
        except ValueError:
            raise ValueError(f"Đường dẫn không an toàn: {filename!r}")
        if not target.is_file():
            raise FileNotFoundError(f"Bản lưu trữ không tồn tại: {filename!r}")
        return target

    def list_archives(self) -> list:
        """Mới nhất trước. Mỗi item: filename/size/mtime (số thô — display để frontend)."""
        adir = self.base_dir / "archive"
        if not adir.is_dir():
            return []
        out = []
        for f in sorted(adir.glob("*.zip"), key=lambda x: x.stat().st_mtime, reverse=True):
            out.append({"filename": f.name, "size": f.stat().st_size, "mtime": f.stat().st_mtime})
        return out

    def delete_archive(self, filename: str) -> bool:
        self._archive_path(filename).unlink()
        return True

    def archive_project(self, slug: str, archive_dir: Path | None = None) -> dict:
        """Nén project thành zip (tên auto-unique) trong archive/, verify rồi xóa gốc.
        Trả {"archive_file", "size"}. Trùng tên → timestamp, trùng giây → _2…"""
        import tempfile
        clean = self._sanitize_name(slug)
        pdir = self.require_project_dir(slug)  # không tạo ma; thiếu → FileNotFoundError
        out_dir = (Path(archive_dir) if archive_dir else self.base_dir / "archive").resolve()
        try:
            out_dir.relative_to(self.base_dir)
        except ValueError:
            raise ValueError(f"archive_dir ngoài workspace: {archive_dir!r}")
        out_dir.mkdir(parents=True, exist_ok=True)
        final = out_dir / f"{clean}.zip"
        if final.exists():
            stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            final = out_dir / f"{clean}_{stamp}.zip"
            i = 2
            while final.exists():
                final = out_dir / f"{clean}_{stamp}_{i}.zip"
                i += 1
        fd, tmp = tempfile.mkstemp(dir=str(out_dir), prefix=".arch_", suffix=".zip")
        os.close(fd)
        tmp_path, moved = Path(tmp), False
        try:
            self.build_project_zip(clean, tmp_path)
            if not tmp_path.is_file() or tmp_path.stat().st_size == 0:
                raise OSError(f"Archive lỗi/không tạo được: {tmp_path}")
            if tmp_path.stat().st_size <= _TESTZIP_LIMIT:
                bad = zipfile.ZipFile(tmp_path).testzip()
                if bad is not None:
                    raise OSError(f"Archive hỏng tại entry: {bad}")
            os.replace(tmp_path, final)  # atomic cùng ổ đĩa
            moved = True
            shutil.rmtree(pdir)  # CHỈ xóa sau khi zip verified + đã vào chỗ
        finally:
            if not moved and tmp_path.exists():
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
        return {"archive_file": final.name, "size": final.stat().st_size}
