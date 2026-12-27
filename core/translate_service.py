"""Orchestration pipeline dịch (không biết HTTP): split -> prompt -> run -> split-output.

Chuyển nguyên văn từ main.py (B7): glossary/build_prompts/split_marked/
split_output/attribute/run_chunks. Persist là callback của caller để service
không phụ thuộc DB layer (tránh circular import run<->main, xem 17 §6.3).

API 2 pha để caller HTTP giữ đúng thứ tự hiện tại:
- prepare_*: đọc nguồn + dựng prompt, raise ValueError/FileNotFoundError
  (caller map 404 TRƯỚC khi mở headers SSE).
- execute_*: chạy chunk + persist, raise TranslateCancelled/Exception
  (caller log + emit error)."""

import asyncio

from core.chunker import split_text
from core.errors import TranslateCancelled
from core.file_handler import SafeFileHandler
from core.prompt_engine import PromptEngine
from core.quality import warn_output


def glossary_for_chunk(slug: str, chunk: str, fh=None) -> str:
    """Lọc assets/glossary.txt chỉ lấy dòng có từ gốc xuất hiện trong chunk."""
    fh = fh or SafeFileHandler()
    try:
        gfile = fh.require_project_dir(slug) / "assets" / "glossary.txt"
    except (ValueError, FileNotFoundError):
        return ""
    if not gfile.exists():
        return ""
    hits = []
    # glossary là phụ trợ: đọc replace fail-soft, hỏng glossary không được giết cả phiên (B8a)
    for line in gfile.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        term = s.split("=", 1)[0].strip()
        if term and term in chunk:
            hits.append("- " + s)
    return "\n".join(hits)


def load_prompt_bundle(prompt_name: str, extra: list) -> tuple:
    """(base_tpl, extras). FileNotFoundError -> caller map 404 trước headers."""
    eng = PromptEngine()
    return eng.load_prompt(prompt_name), [eng.load_prompt(e) for e in extra]


def build_prompts(project: str, chunks: list, base_tpl: str, extras: list, fh=None) -> list:
    """Dựng prompt từng chunk (glossary lọc theo chunk). Dùng chung translate + merge."""
    out = []
    for ch in chunks:
        p = base_tpl.replace("{{source_text}}", ch).replace(
            "{{glossary_terms}}", glossary_for_chunk(project, ch, fh))
        for e in extras:
            p += "\n\n" + e
        out.append(p)
    return out


def split_marked(text: str, files: list):
    """Chia output gộp về từng file theo marker `===== FILE: name =====`.
    Trả ({fname: segment}, [(start, end, fname), ...]). File không có marker
    thì không có key (caller fallback). Marker line không tính vào nội dung."""
    out, regs, cur, buf, seg_start = {}, [], None, [], 0
    pos = 0
    for line in text.split("\n"):
        s = line.strip()
        name = None
        if s.startswith("===== FILE:") and s.endswith("====="):
            mid = s[len("===== FILE:"):-len("=====")].strip()
            if mid in files:
                name = mid
            else:
                for f in files:
                    if f and f in s:
                        name = f
                        break
        if name is not None:
            if cur is not None:
                out[cur] = "\n".join(buf).strip()
                regs.append((seg_start, pos, cur))
            cur, buf = name, []
            seg_start = pos + len(line) + 1
        else:
            buf.append(line)
        pos += len(line) + 1
    if cur is not None:
        out[cur] = "\n".join(buf).strip()
        regs.append((seg_start, pos, cur))
    return out, regs


def split_output(outs: list, seg_names: list, files: list) -> tuple:
    """Gộp output rồi chia về từng file: ưu tiên marker; file thiếu marker chỉ nhận
    chunk chưa nằm trong region của file khác (không double-count). Heuristic —
    AI giữ marker thì chia chính xác.
    Trả ({fname: segment}, guessed): guessed = file không có marker (gán theo vị trí)."""
    full = "\n\n".join(outs)
    marked, regs = split_marked(full, files)
    guessed = set(files) - set(marked)
    if set(marked) >= set(files):
        return {f: marked[f] for f in files}, guessed
    res = dict(marked)
    cur = 0
    for o, segs_ in zip(outs, seg_names):
        at = full.find(o, cur)
        if at < 0:
            continue
        cur = at + len(o)
        f0 = (segs_ or [None])[0]
        if f0 not in files or f0 in res:
            continue
        if any(s <= at and at + len(o) <= e and rf != f0 for s, e, rf in regs):
            continue
        res[f0] = ((res.get(f0, "") + "\n\n" + o).strip() if res.get(f0) else o)
    return {f: res.get(f, "") for f in files}, guessed


def attribute(chunks: list, joined: str, segs: list) -> list:
    """Map mỗi chunk -> danh sách file nó trải qua (thường 1, chunk gộp có thể 2+)."""
    out, cur = [], 0
    for ch in chunks:
        at = joined.find(ch, cur)
        if at < 0:
            out.append([])
            continue
        cur = at + len(ch)
        out.append([f for f, s, e in segs if s < at + len(ch) and at < e])
    return out


async def run_chunks(client, prompts: list, seg_names: list, delay: float,
                     nkeys: int, emit, cancel=None) -> list:
    """Chạy tuần tự từng prompt, emit progress/chunk. Dùng chung translate + merge."""
    outs = []
    for i, p in enumerate(prompts, 1):
        if cancel is not None and cancel.is_set():
            raise TranslateCancelled("Đã hủy bởi người dùng")
        if i > 1 and delay > 0:
            await asyncio.sleep(delay)  # giãn request, tránh 429
        seg = seg_names[i - 1] if seg_names else []

        def _progress(attempt, key_idx, _i=i, _seg=seg):
            emit("progress", {"i": _i, "n": len(prompts), "attempt": attempt,
                              "key": key_idx + 1, "keys": nkeys,
                              "file": (_seg or [None])[0], "files": _seg})

        outs.append(await client.translate_chunk(p, on_attempt=_progress, abort=cancel))
        emit("chunk", {"i": i, "n": len(prompts), "text": outs[-1],
                       "file": (seg or [None])[0], "files": seg})
    return outs


def _run(client, prompts, seg_names, delay, nkeys, emit, cancel):
    return asyncio.run(run_chunks(client, prompts, seg_names, delay, nkeys, emit, cancel=cancel))


def prepare_single(fh, project: str, fname: str, cfg: dict, prompt_name: str, extra: list) -> dict:
    """Pha 1 (trước headers SSE): đọc nguồn + chia chunk + dựng prompt.
    fh do caller tạo (để test patch 1 điểm duy nhất ở caller)."""
    text = fh.read_source(project, fname)
    chunks = split_text(text, max_chars=cfg["max_chunk_chars"])
    if not chunks:
        raise ValueError("File nguồn rỗng")
    base_tpl, extras = load_prompt_bundle(prompt_name, extra)
    prompts = build_prompts(project, chunks, base_tpl, extras, fh)
    return {"project": project, "fname": fname, "chunks": chunks, "prompts": prompts}


def execute_single(plan: dict, *, client, nkeys: int, cfg: dict,
                   persist, emit, cancel=None) -> dict:
    """Pha 2 (sau headers SSE): chạy hết chunk rồi persist một lần (atomic). Trả payload done."""
    outs = _run(client, plan["prompts"], [[plan["fname"]]] * len(plan["prompts"]),
                cfg.get("api_delay_seconds", 2.0), nkeys, emit, cancel=cancel)
    output = "\n\n".join(outs)
    persist(plan["project"], plan["fname"], output, len(plan["chunks"]))
    warns = [{"i": i + 1, "warnings": w}
             for i, (ch, o) in enumerate(zip(plan["chunks"], outs))
             if (w := warn_output(ch, o))]
    return {"chars": len(output.encode("utf-8")), "warnings": warns}


def prepare_merge(fh, project: str, files: list, cfg: dict, prompt_name: str, extra: list) -> dict:
    """Pha 1 merge: đọc từng nguồn + gộp marker + chia chunk + dựng prompt."""
    parts = []
    for f in files:
        parts.append((f, fh.read_source(project, f)))
    pieces, segs, pos = [], [], 0
    for idx, (f, c) in enumerate(parts):
        head = f"===== FILE: {f} =====\n\n"
        if idx:
            pieces.append("\n\n")
            pos += 2
        segs.append((f, pos, pos + len(head) + len(c)))
        pieces.append(head + c)
        pos += len(head) + len(c)
    joined = "".join(pieces)
    chunks = split_text(joined, max_chars=cfg["max_chunk_chars"])
    if not chunks:
        raise ValueError("File nguồn rỗng")
    base_tpl, extras = load_prompt_bundle(prompt_name, extra)
    prompts = build_prompts(project, chunks, base_tpl, extras, fh)
    return {"project": project, "files": files, "parts": parts,
            "chunks": chunks, "prompts": prompts,
            "seg_names": attribute(chunks, joined, segs)}


def execute_merge(plan: dict, *, client, nkeys: int, cfg: dict,
                  persist, emit, cancel=None) -> dict:
    """Pha 2 merge: chạy + tách về từng file + persist từng file.
    Trả {"files": saved} hoặc {"partial": True, "saved":..., "failed":...}."""
    outs = _run(client, plan["prompts"], plan["seg_names"],
                cfg.get("api_delay_seconds", 2.0), nkeys, emit, cancel=cancel)
    parts_out, guessed = split_output(outs, plan["seg_names"], plan["files"])
    src_map = dict(plan["parts"])
    saved, failed = [], []
    for f in plan["files"]:
        content = parts_out.get(f, "")
        if not content.strip():
            failed.append({"file": f, "error": "không tách được phần của file này"})
            continue
        try:
            persist(plan["project"], f, content, 0)
            saved.append({"file": f, "chars": len(content.encode("utf-8")),
                          "warnings": warn_output(src_map.get(f, ""), content),
                          "guessed": f in guessed})
        except OSError as e:
            failed.append({"file": f, "error": str(e)})
    if failed:
        return {"partial": True, "saved": saved, "failed": failed}
    return {"chars": sum(len(o) for o in outs), "chunks": len(outs), "files": saved}
