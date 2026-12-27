"""Unit core/translate_service: cờ guessed khi merge fallback mất marker (26 v2 B8d)."""

from core import translate_service as svc


def test_full_markers_no_guess():
    text = "===== FILE: a.md =====\nA.\n\n===== FILE: b.md =====\nB."
    out, guessed = svc.split_output([text], [["a.md", "b.md"]], ["a.md", "b.md"])
    assert out == {"a.md": "A.", "b.md": "B."} and guessed == set()


def test_missing_marker_guessed():
    out, guessed = svc.split_output(["A1 không marker", "B1 không marker"],
                                    [["a.md"], ["b.md"]], ["a.md", "b.md"])
    assert out == {"a.md": "A1 không marker", "b.md": "B1 không marker"}
    assert guessed == {"a.md", "b.md"}  # UI phải gắn cờ kiểm tra lại


def test_execute_merge_marks_guessed_per_file():
    calls = []

    def fake_run(client, prompts, segs, delay, nkeys, emit, cancel=None):
        for i, p in enumerate(prompts, 1):
            emit("chunk", {"i": i, "n": len(prompts), "text": p, "file": None, "files": []})
        return list(prompts)

    import core.translate_service as m
    real = m._run
    m._run = fake_run
    try:
        # Không marker cho cả 2 file: nội dung có thật nhưng gán theo vị trí (guessed) vẫn persist.
        plan = {"project": "P", "files": ["a.md", "b.md"],
                "parts": [("a.md", "src A"), ("b.md", "src B")],
                "chunks": ["TA không marker", "TB không marker"],
                "prompts": ["TA không marker", "TB không marker"],
                "seg_names": [["a.md"], ["b.md"]]}
        res = m.execute_merge(plan, client=None, nkeys=1, cfg={},
                              persist=lambda *a: calls.append(a),
                              emit=lambda e, p: None)
    finally:
        m._run = real
    by_file = {x["file"]: x for x in res["files"]}
    assert by_file["a.md"]["guessed"] is True
    assert by_file["b.md"]["guessed"] is True
    assert len(calls) == 2  # persist đủ 2 file


def test_execute_merge_skips_empty_parts():
    calls = []

    def fake_run(client, prompts, segs, delay, nkeys, emit, cancel=None):
        return list(prompts)

    import core.translate_service as m
    real = m._run
    m._run = fake_run
    try:
        plan = {"project": "P", "files": ["a.md", "b.md"],
                "parts": [("a.md", "src A"), ("b.md", "src B")],
                "chunks": ["===== FILE: a.md =====\nTA", "TB"],
                "prompts": ["===== FILE: a.md =====\nTA", "TB"],
                "seg_names": [["a.md"], ["b.md"]]}
        res = m.execute_merge(plan, client=None, nkeys=1, cfg={},
                              persist=lambda *a: calls.append(a),
                              emit=lambda e, p: None)
    finally:
        m._run = real
    assert res["partial"] is True
    assert [f["file"] for f in res["saved"]] == ["a.md"]
    assert [f["file"] for f in res["failed"]] == ["b.md"]
    assert len(calls) == 1 and calls[0][1] == "a.md"  # không persist b.md rỗng
