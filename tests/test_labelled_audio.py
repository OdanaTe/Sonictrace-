import hashlib
import json

import pytest

from scripts.run_labelled_audio import MANIFEST, score, summarize, verify


def trace(index, start, end, speed=10, shape="falling"):
    return {"id": index, "start_s": start, "end_s": end,
            "implied_speed_m_s": speed, "shape": shape}


def test_complete_windows_and_event_grouping():
    source = {"file": "clip", "role": "aircraft", "events": [
        {"start_s": 0, "end_s": 20}, {"start_s": 35, "end_s": None}]}
    report = {"recording_duration_s": 60, "traces": [
        trace(0, 1, 19, 9.9), trace(1, 4, 18), trace(2, 5, 19.25),
        trace(3, 21, 34), trace(4, 35.75, 50), trace(5, 40, 59, shape="stationary")]}
    row = score(source, report)
    first, last = row["events"]
    assert first["trace_ids"] == [0, 1] and first["any_ge10"]
    assert last["end_s"] == 60 and last["outcome"] == "miss"
    assert row["unmatched_ids"] == [2, 3, 4]
    totals = summarize([row])
    assert totals["candidates"] == totals["misses"] == totals["candidates_ge10"] == 1
    assert totals["false_positives_per_min"] is None


def test_control_rate_uses_all_seconds_and_counts_overlapping_falls():
    source = {"file": "motor", "role": "machinery"}
    positive = score(source, {"recording_duration_s": 30,
                              "traces": [trace(0, 1, 15, 9.9), trace(1, 2, 16)]})
    quiet = score({"file": "trees", "role": "wind"},
                  {"recording_duration_s": 90, "traces": []})
    totals = summarize([positive, quiet])
    assert totals["false_positives"] == totals["controls"] == 2
    assert totals["controls_with_falls"] == totals["false_positives_ge10"] == 1
    assert totals["false_positives_per_min"] == 1


@pytest.mark.parametrize("end", [10, 31])
def test_reject_overlapping_or_truncated_chapters(end):
    source = {"file": "clip", "role": "aircraft", "events": [
        {"start_s": 0, "end_s": end}, {"start_s": 9, "end_s": None}]}
    with pytest.raises(ValueError, match="chapter"):
        score(source, {"recording_duration_s": 30, "traces": []})


def test_checksum(tmp_path):
    path = tmp_path / "clip"
    path.write_bytes(b"test")
    digest = hashlib.sha256(b"test").hexdigest()
    verify(path, digest)
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="SHA-256"):
        verify(path, digest)


def test_frozen_sources():
    sources = json.loads(MANIFEST.read_text())
    assert len({s["sha256"] for s in sources}) == len(sources) == 8
    assert sum(len(s["events"]) for s in sources) == 22
    for role in ("aircraft", "traffic", "machinery", "wind"):
        assert sum(s["role"] == role for s in sources) == 2
