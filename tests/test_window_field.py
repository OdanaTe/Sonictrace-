"""Offline regression checks for the frozen field audit."""
import json
from unittest.mock import patch

import numpy as np
import pytest

from scripts import window_field as field
from sonictrace.spectrogram import compute_spectrogram
from sonictrace.traces import find_traces, _frame_peaks


def test_common_margin_and_truncation():
    event = dict(start_s=422, end_s=482)
    falls = [dict(id=i, start_s=a, end_s=b)
             for i, (a, b) in enumerate([(423, 481), (422.75, 440), (450, 481.25), (430, 465)])]
    assert field.match(event, falls, 482) == [0, 3]
    with pytest.raises(ValueError):
        field.match(event, falls, 481.99)


def test_continuity_needs_both_ends_and_33_centres():
    t = field.CENTRES
    assert field.spans([*t[:32], t[-1]])
    assert not field.spans([*t[:31], t[-1]])
    assert not field.spans(t[5:])
    assert not field.spans(t[:-5])


def test_fragments_never_join_and_threshold_is_strict():
    def link(t, f):
        return dict(t=t, f=[f] * len(t), rejected_by=["duration"])
    raw = [link(field.CENTRES[:22], 100), link(field.CENTRES[20:-1], 101),
           link([450], 101.5)]
    d = field.diagnostic(raw, [440, 450], [100, 100])
    assert d["visible"] == 40 and d["missing_s"] == [450]
    assert len(d["links"]) == 2
    assert not any(r["spans"] for r in d["links"])


@pytest.mark.parametrize("window", field.WINDOWS)
def test_observer_preserves_detector_and_accounts_for_peaks(window):
    x = np.sin(2 * np.pi * 100 * np.arange(30000) / 2000)
    x += np.random.default_rng(37).normal(0, .1, len(x))
    spec = compute_spectrogram(x, 2000, window_s=window)
    reference = find_traces(spec)
    traces, raw = field.inspect_links(spec)
    assert reference and len(raw) > len(traces)
    for a, b in zip(reference, traces, strict=True):
        assert a.shape == b.shape
        np.testing.assert_array_equal(a.times, b.times)
        np.testing.assert_array_equal(a.freqs, b.freqs)
    spacing = round(2 / window / np.diff(spec.freqs)[0])
    peaks = [(t, f) for t, frame in zip(spec.times, spec.snr_db)
             for f in _frame_peaks(frame, spec.freqs, 8, spacing)[0]]
    assert sorted((t, f) for r in raw for t, f in zip(r["t"], r["f"])) == peaks


def test_complete_samples_reused(tmp_path):
    x = np.zeros(40000, dtype=np.float32)
    with (patch.object(field, "OUT", tmp_path),
          patch.object(field, "extract_audio") as extract,
          patch.object(field, "load_wav", return_value=(x, 2000)),
          patch.object(field, "compute_spectrogram", wraps=compute_spectrogram) as spec):
        row = field.run(dict(file="example.wav", role="wind", events=[]))
    extract.assert_called_once()
    assert row["seconds"] == 20 and spec.call_count == 2
    for call, window in zip(spec.call_args_list, (2, 1)):
        assert call.args[0] is x and call.args[1] == 2000
        assert call.kwargs == dict(window_s=window, hop_s=.25)


def test_rates_and_pairing_exclude_unlabelled_audio():
    def row(role, a, b, seconds):
        return {"role": role, "seconds": seconds,
                "2s": {"falls": [1]*a}, "1s": {"falls": [1]*b}}
    stats = field.summarize([row("traffic", 2, 0, 30), row("wind", 0, 1, 90),
                             row("exploratory", 1, 1, 60), row("development", 0, 1, 300)])
    assert stats["validation_pairs"] is None
    assert stats["trigger_pairs"] == dict(both=0, only_1s=1, only_2s=1, neither=0)
    assert stats["totals"]["2s"] == dict(triggered=1, false_traces=2, per_min=1)
    assert stats["totals"]["1s"]["per_min"] == .5


def test_frozen_results():
    manifest = json.loads((field.DOC / "sources.json").read_text())
    report = json.loads((field.DOC / "results.json").read_text())
    rows = report["recordings"]
    assert len(set(r["pcm_sha256"] for r in rows)) == len(manifest)
    for source, row in zip(manifest, rows, strict=True):
        assert source["file"] == row["file"] and source["role"] == row["role"]
        assert bool(source["events"]) == (source["role"] == "development")
    assert field.summarize(rows) == report["summary"]
