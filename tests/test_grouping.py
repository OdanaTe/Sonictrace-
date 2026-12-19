"""Grouping of detector traces into candidate events (docs/GROUPING.md).

Most tests use ideal traces with known identities, which isolates the grouping
rules from the detector. A few run the unchanged detector end to end.
"""

import csv
import json

import numpy as np
import pytest

from sonictrace import scenes as S
from sonictrace.grouping import (GroupSettings, TrackPoints, from_traces, group_traces,
                                 main, read_traces_csv)
from sonictrace.spectrogram import compute_spectrogram
from sonictrace.traces import TraceSettings, find_traces


def fly(**kw):
    args = dict(f0=90.0, speed=80.0, distance=1000.0, t_cpa=70.0, harmonics=(1.0, 0.7, 0.5))
    args.update(kw)
    return S.FlyBy(**args)


def groups_by_source(result, identity):
    """{source index: set of group IDs} for traces with a known source."""
    out = {}
    for tid, (src, _) in identity.items():
        out.setdefault(src, set()).add(result.group_of(tid).id)
    return out


def assert_perfect(result, identity):
    report = S.score(result, identity)
    assert report["pairs"]["false_merge"] == 0, report
    assert report["pairs"]["false_split"] == 0, report
    assert report["wrong_harmonic_ratio_pairs"] == 0, report


# --- harmonics -----------------------------------------------------------------

def test_overlapping_harmonics_form_one_group_with_numbers_and_reasons():
    fb = fly()
    tracks, truth = S.ideal_tracks([(fb, 1, 20, 120), (fb, 2, 30, 110), (fb, 3, 40, 100)])
    result = group_traces(tracks)
    assert len(result.groups) == 1
    g = result.groups[0]
    assert g.harmonics == {0: 1, 1: 2, 2: 3}
    assert not g.missing_fundamental
    assert any("2/1" in r for r in g.reasons) and any("3/2" in r or "3/1" in r for r in g.reasons)
    # The combined track is the fundamental, in Hz.
    assert np.sqrt(np.mean((g.f0 - fb.frequency(g.times)) ** 2)) < 0.1  # point noise 0.1 Hz
    assert_perfect(result, truth)


def test_missing_fundamental_is_reported_and_recovered():
    fb = fly(harmonics=(0.0, 1.0, 0.8, 0.6))
    tracks, truth = S.ideal_tracks([(fb, 2, 20, 120), (fb, 3, 25, 115), (fb, 4, 30, 110)])
    result = group_traces(tracks)
    assert len(result.groups) == 1
    g = result.groups[0]
    assert g.harmonics == {0: 2, 1: 3, 2: 4}
    assert g.missing_fundamental
    assert any("fundamental is missing" in r for r in g.reasons)
    assert np.sqrt(np.mean((g.f0 - fb.frequency(g.times)) ** 2)) < 0.1  # point noise 0.1 Hz


def test_harmonic_numbers_are_only_known_up_to_a_common_multiple():
    """Partials 2 and 4 alone are indistinguishable from 1 and 2."""
    fb = fly()
    tracks, _ = S.ideal_tracks([(fb, 2, 20, 120), (fb, 4, 20, 120)])
    g = group_traces(tracks).groups[0]
    assert g.harmonics == {0: 1, 1: 2}
    assert not g.missing_fundamental


def test_steady_tones_in_integer_ratio_are_not_linked():
    hum = S.steady(50.0, (1.0, 0.5))
    tracks, _ = S.ideal_tracks([(hum, 1, 0, 100), (hum, 2, 0, 100)])
    result = group_traces(tracks)
    assert len(result.groups) == 2
    assert any("steady tones" in link.reason for link in result.rejected)


def test_harmonic_numbers_above_the_limit_are_refused():
    """1 : 3/2 : 9/4 needs numbers 4, 6, 9; the default limit is 8."""
    fb = fly()
    tracks = [TrackPoints(i, t.times, t.freqs * m, t.snr_db)
              for i, (t, m) in enumerate(zip(S.ideal_tracks([(fb, 1, 20, 120)] * 3)[0],
                                             (1.0, 1.5, 2.25)))]
    result = group_traces(tracks)
    assert max(len(g.harmonics) for g in result.groups) == 2
    assert any("exceed 8" in link.reason for link in result.rejected)
    loose = group_traces(tracks, GroupSettings(max_harmonic=9))
    assert [sorted(g.harmonics.values()) for g in loose.groups] == [[4, 6, 9]]


# --- fragments ----------------------------------------------------------------

def test_fragments_join_through_a_harmonic_and_by_continuation():
    fb = fly()
    tracks, truth = S.ideal_tracks([
        (fb, 1, 10, 40), (fb, 1, 43, 60), (fb, 1, 90, 115), (fb, 1, 118, 140),  # broken
        (fb, 2, 10, 140),                                                    # whole
        (fb, 3, 100, 125), (fb, 3, 128.5, 150),            # broken, beyond partial 2
    ])
    result = group_traces(tracks)
    assert len(result.groups) == 1
    g = result.groups[0]
    assert [g.harmonics[i] for i in range(7)] == [1, 1, 1, 1, 2, 3, 3]
    kinds = {link.kind for link in g.links}
    assert kinds == {"harmonic", "continuation"}
    assert_perfect(result, truth)


def test_lone_fragments_join_only_across_short_gaps():
    fb = fly(harmonics=(1.0,))
    near, _ = S.ideal_tracks([(fb, 1, 90, 110), (fb, 1, 113, 135)])
    assert len(group_traces(near).groups) == 1
    far, _ = S.ideal_tracks([(fb, 1, 90, 110), (fb, 1, 120, 140)])
    assert len(group_traces(far).groups) == 2


# --- crossings and unrelated sources ----------------------------------------------

def test_crossing_tones_are_not_merged_even_when_both_break_at_the_crossing():
    fb = fly(harmonics=(1.0,))
    rising = S.Machine(lambda t: 70 + 0.3 * t)
    # Find when they cross, then break both tones there, as a tracker would.
    t = np.arange(0, 150, 0.25)
    cross = t[np.argmin(np.abs(fb.frequency(t) - rising.frequency(t)))]
    tracks, truth = S.ideal_tracks([
        (fb, 1, 10, cross - 1.5), (fb, 1, cross + 1.5, 140),
        (rising, 1, 10, cross - 1.5), (rising, 1, cross + 1.5, 140)])
    result = group_traces(tracks)
    assert_perfect(result, truth)
    assert len(result.groups) == 2


def test_continuation_refused_from_a_steady_tone_into_a_falling_one():
    """Detector output seen in testing: hum ends where a fly-by crosses it."""
    fb = fly(harmonics=(1.0,))
    t = np.arange(0, 150, 0.25)
    cross = t[np.argmin(np.abs(fb.frequency(t) - 92.0))]
    hum = S.steady(fb.frequency(np.array([cross]))[0])
    tracks, truth = S.ideal_tracks([(hum, 1, 0, cross - 1), (fb, 1, cross + 1, 140)])
    result = group_traces(tracks)
    assert len(result.groups) == 2
    assert any("slopes differ" in link.reason for link in result.rejected)


def test_unrelated_simultaneous_sources_stay_apart():
    fb = fly(harmonics=(1.0, 0.7))
    machine = S.linear_rundown(140, 105, 40, 100, harmonics=(1.0, 0.6))
    hum = S.steady(50.0, (1.0, 0.5))
    tracks, truth = S.ideal_tracks(
        [(fb, 1, 20, 130), (fb, 2, 20, 130), (machine, 1, 20, 130), (machine, 2, 20, 130),
         (hum, 1, 0, 150), (hum, 2, 0, 150)], sources=[fb, machine, hum])
    result = group_traces(tracks)
    report = S.score(result, truth)
    assert report["pairs"]["false_merge"] == 0
    seen = groups_by_source(result, truth)
    assert len(seen[0]) == 1 and len(seen[1]) == 1
    assert len(seen[2]) == 2  # steady hum harmonics are left apart by design


def test_identical_modulation_cannot_be_separated():
    """Two sources whose pitch changes in exactly the same proportion merge.

    A known limitation: nothing in the frequencies tells them apart.
    """
    a, b = fly(harmonics=(1.0,)), fly(f0=135.0, harmonics=(1.0,))
    tracks, truth = S.ideal_tracks([(a, 1, 20, 120), (b, 1, 20, 120)])
    result = group_traces(tracks)
    assert S.score(result, truth)["pairs"]["false_merge"] == 1


def test_slowing_machinery_with_harmonics_groups_like_an_aircraft():
    """A group is a candidate: a machine's harmonics group just as well."""
    m = S.linear_rundown(120, 90, 40, 80, harmonics=(1.0, 0.6, 0.4))
    tracks, truth = S.ideal_tracks([(m, 1, 20, 100), (m, 2, 20, 100), (m, 3, 20, 100)])
    result = group_traces(tracks)
    assert len(result.groups) == 1
    summary = result.groups[0].summary()
    assert summary["status"] == "candidate" and summary["shape"] == "falling"
    assert_perfect(result, truth)


# --- IDs, files and explanations ------------------------------------------------------

def test_original_trace_ids_are_preserved_and_each_trace_is_grouped_once():
    fb, hum = fly(), S.steady(60.0)
    tracks, _ = S.ideal_tracks([(fb, 1, 20, 120), (fb, 2, 20, 120), (hum, 1, 0, 150)])
    renamed = [TrackPoints(new, t.times, t.freqs, t.snr_db)
               for new, t in zip((42, 7, 1003), tracks)]
    before = [t.freqs.copy() for t in renamed]
    result = group_traces(renamed)
    ids = sorted(i for g in result.groups for i in g.trace_ids)
    assert ids == [7, 42, 1003]
    assert result.group_of(42) is result.group_of(7)
    assert result.group_of(1003).reasons == ["no harmonic or continuation link to any other trace"]
    assert all(np.array_equal(a, t.freqs) for a, t in zip(before, renamed))
    with pytest.raises(ValueError):
        group_traces(renamed + [renamed[0]])


def test_reads_detector_csv_and_writes_explained_json(tmp_path):
    fb = fly()
    tracks, _ = S.ideal_tracks([(fb, 1, 20, 120), (fb, 3, 30, 110)])
    path = tmp_path / "traces.csv"
    with open(path, "w", newline="") as f:  # the format cli.analyze writes
        w = csv.writer(f)
        w.writerow(["trace_id", "time_s", "frequency_hz", "snr_db"])
        for tid, tr in zip((5, 9), tracks):
            w.writerows((tid, f"{t:.3f}", f"{fr:.4f}", f"{s:.2f}")
                        for t, fr, s in zip(tr.times, tr.freqs, tr.snr_db))
    loaded = read_traces_csv(path)
    assert [t.id for t in loaded] == [5, 9]
    out = tmp_path / "groups.json"
    assert main([str(path), "--out", str(out)]) == 0
    data = json.loads(out.read_text())
    assert "not an aircraft" in data["note"]
    (g,) = data["groups"]
    assert g["trace_ids"] == [5, 9] and g["harmonics"] == {"5": 1, "9": 3}
    assert g["status"] == "candidate"
    assert g["links"][0]["kind"] == "harmonic" and g["links"][0]["p"] == 3
    assert "3/1" in g["reasons"][0]


# --- end to end through the unchanged detector ------------------------------------

def detect(sources, seconds=150, cn0=20, seed=0):
    _, x = S.render(sources, seconds, cn0_dbhz=cn0, seed=seed)
    return from_traces(find_traces(compute_spectrogram(x, 2000)))


def test_detector_defaults_are_unchanged():
    assert TraceSettings() == TraceSettings(peak_snr_db=8.0, min_duration_s=10.0, min_fill=0.6,
                                            max_gap_s=1.5, gate_hz=1.0, predict_s=2.5)


def test_detected_flyby_harmonics_group_correctly():
    sources = [fly()]
    tracks = detect(sources)
    identity = S.identify(tracks, sources)
    assert len(tracks) >= 3 and all(isinstance(v, tuple) for v in identity.values())
    result = group_traces(tracks)
    assert_perfect(result, identity)
    assert result.group_of(tracks[0].id).summary()["shape"] == "falling"


def test_detected_flyby_and_slowing_machine_are_not_merged():
    sources = [fly(harmonics=(1.0, 0.7)), S.linear_rundown(140, 110, 40, 100, harmonics=(1.0, 0.6))]
    tracks = detect(sources)
    identity = S.identify(tracks, sources)
    report = S.score(group_traces(tracks), identity)
    assert report["sources_seen"] == 2
    assert report["pairs"]["false_merge"] == 0
    assert report["split_sources"] == 0
