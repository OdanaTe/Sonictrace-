"""Offline checks of clock, association truth, scoring and archived complete runs."""
import json
from collections import Counter
from types import SimpleNamespace

import numpy as np
import pytest

from audits.temporal.field import continuations, score_links, sources
from audits.temporal.report import DOC, NEGATIVE, cost, guide_stats, rates
from audits.temporal.run import HOPS
from audits.temporal.signals import associations, probes


def track(t, f):
    return dict(t=t, f=f, rejected_by=["duration"])


@pytest.mark.parametrize("hop", HOPS)
def test_common_clock_visibility_without_joining(hop):
    t = np.arange(7, 17+hop, hop)
    raw = [track(t[t < 12], [99]*(t < 12).sum()),
           track(t[t >= 12], [101]*(t >= 12).sum()),
           track([7], [101.5])]
    g = score_links(raw, 7, [100]*21)
    assert guide_stats(g) == [41, 2, 21, 0, 0, 0, 0]
    assert not g["missing"]


def test_span_warning_and_cutoffs():
    t = np.arange(41)/4+10
    link = track(t, np.where((t >= 11) & (t <= 19), 100, 103))
    link.update(id=0, shape="falling", rejected_by=[])
    assert guide_stats(score_links([link], 10, [100]*21)) == [33, 1, 33, 33, 33, 1, 1]
    link["f"][4] = 103
    link["f"][-4] = 100
    assert not score_links([link], 10, [100]*21)["links"][0]["span"]


def test_known_identity_and_unbridged_cases():
    t = np.arange(0, 24, .0625)
    def tr(f):
        return SimpleNamespace(times=t, freqs=f)
    mixed = tr(np.where(t < 12, 102, 100))
    assert associations([mixed], dict(switch_to=100)) == dict(wrong=[0], same=[])
    d = t - 12
    traces = [tr(120+d), tr(120+abs(d)), tr(np.where(t < 12, 120-d, 140))]
    assert associations(traces, dict(slope=1)) == dict(wrong=[1], same=[0])
    near = tr(np.where(t < 12, 102, 100.5))
    assert associations([near], dict(switch_to=100))["wrong"] == []
    assert len(list(probes())) == 24


def test_continuation_excludes_overlaps():
    def tone(start, f):
        return SimpleNamespace(times=[start, start+10], freqs=[f, f])
    assert continuations([tone(0, 100), tone(15, 102), tone(10, 100)]) == [[0, 1]]


def test_time_memory_and_rates():
    def trial(seconds, counts):
        return dict(seconds=seconds, runs=[dict(falls=list(range(n)), peak_kib=1024*n,
                                               wall_s=1, cpu_s=.9) for n in counts])
    rows = [trial(10, [0, 2]), trial(110, [1, 0])]
    assert rates(rows, 1) == dict(seconds=120, triggered=1, falls=2, per_min=1, gained=1, lost=1)
    assert cost(rows, 1) == dict(wall_s=2, cpu_s=1.8, peak_mib=2)


def test_complete_archive_and_baseline():
    field, synthetic = [json.loads((DOC / f"{name}.json").read_text())["rows"]
                        for name in ("field", "synthetic")]
    assert [r["file"] for r in field] == [s["file"] for s in sources()]
    assert sum(r["set"] in NEGATIVE for r in field) == 16
    assert Counter(r["set"] for r in synthetic) == dict(
        long_noise=6, lookalike=4, association=24, window=32, robustness=9, compression=48)
    for row in field+synthetic:
        assert [run["hop_ms"] for run in row["runs"]] == [1000*h for h in HOPS]
        for run in row["runs"]:
            samples = round(2000*row["seconds"])
            assert run["frames"] == 1+(samples-2000)//int(2*run["hop_ms"])
            assert run["wall_s"] > 0 and run["peak_kib"] > 0
    previous = json.loads((DOC.parents[1]/"docs/window_field/results.json").read_text())
    for old, new in zip(previous["recordings"], field[:11], strict=True):
        assert old["pcm_sha256"] == new["pcm_sha256"]
        baseline = new["runs"][0]
        assert baseline["falls"] == [tr["id"] for tr in old["1s"]["falls"]]
        assert baseline["traces"] == old["1s"]["trace_count"]
        if old["role"] == "development":
            assert old["1s"]["matches"] == [baseline["chapter"]]
            for band in ("lower", "upper"):
                links = baseline["guides"][band]["links"]
                assert [r["times"] for r in links] == [r["matched_s"] for r in old["1s"][band]["links"]]


def test_field_contacts_and_actual_sampling():
    rows = json.loads((DOC/"field.json").read_text())["rows"]
    for row in rows:
        assert len({r["common_peaks"] for r in row["runs"]}) == 1
        for run in row["runs"]:
            assert run["falls"] == [d["id"] for d in run["details"]]
            for guide in run.get("guides", {}).values():
                visible = {t for link in guide["links"] for t in link["times"]}
                assert all(t % .25 == 0 for t in visible)
                assert len(visible) == guide["visible"] == 41-len(guide["missing"])
                assert visible.isdisjoint(guide["missing"])
    gaps = json.loads((DOC/"gaps.json").read_text())
    for row in gaps:
        times = [p["t"] for p in row["frames"]]
        np.testing.assert_array_equal(np.diff(times), row["hop_ms"]/1000)
        assert times[-1]-times[0] == 1
