"""Check field report consistency and replay ideal peaks without changing detection."""
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np

from sonictrace.spectrogram import Spectrogram
from sonictrace.traces import TraceSettings, find_traces

DOC = Path("docs/window_field")
GRID = np.arange(440., 450.01, .25)
CONFIGS = ((.25, 1.), (.125, 1.), (.0625, 1.), (.25, 2.5))


def spans(t):
    return bool(len(set(t)) >= 33 and min(t) <= 441 and max(t) >= 449)


def verify_fields(manifest, rows):
    """Recompute counts directly from records without importing the field runner."""
    if len({r["pcm_sha256"] for r in rows}) != len(rows):
        raise ValueError("duplicate audio")
    controls = []
    contacts = []
    matches = {}
    for source, row in zip(manifest, rows, strict=True):
        if (source["role"], source["file"]) != (row["role"], row["file"]):
            raise ValueError("manifest mismatch")
        if row["role"] in ("traffic", "machinery", "wind"):
            controls.append(row)
        if row["role"] != "development":
            continue
        for w in ("2s", "1s"):
            result = row[w]
            matches[w] = [[f["id"] for f in result["falls"]
                           if e["start_s"]+1 <= f["start_s"] and f["end_s"] <= e["end_s"]-1]
                          for e in source["events"]]
            if matches[w] != result["matches"]:
                raise ValueError("chapter mismatch")
            for band in ("lower", "upper"):
                a = result[band]
                visible = set()
                for link in a["links"]:
                    times = link["matched_s"]
                    if (len(set(times)) != len(times) or not set(times) <= set(GRID)
                            or spans(times) != link["spans"]):
                        raise ValueError("invalid link or continuity")
                    short = link["end_s"] - link["start_s"] < 10
                    if short != ("duration" in link["rejected_by"]):
                        raise ValueError("duration mismatch")
                    visible.update(times)
                if len(visible) != a["visible"] or sorted(set(GRID)-visible) != a["missing_s"]:
                    raise ValueError("visibility mismatch")
                contacts.append(dict(window=w, band=band, visible=len(visible),
                                     longest=max(len(x["matched_s"]) for x in a["links"]),
                                     spanning=sum(x["spans"] for x in a["links"])))
    return dict(controls=len(controls), control_seconds=sum(r["seconds"] for r in controls),
                control_falls={w: sum(len(r[w]["falls"]) for r in controls) for w in ("2s","1s")},
                chapter_matches=matches, contacts=contacts)


def link(times, hz, hop, gate):
    """Supply one perfect peak per frame, bypassing audio and peak estimation."""
    if len(times) != len(hz) or not np.allclose(np.diff(times), hop):
        raise ValueError("inconsistent clock")
    frames = np.asarray(hz)[:, None]
    spec = Spectrogram(times, np.array([0., 1.]), frames, frames, 1., hop)

    def one_peak(frame, *args):
        return frame, np.array([20.])

    # Both cuts occur after association. Expose even one-point tracks.
    settings = TraceSettings(min_duration_s=0, min_fill=0, gate_hz=gate)
    with patch("sonictrace.traces._frame_peaks", one_peak):
        tracks = find_traces(spec, settings)
    if sum(len(tr.times) for tr in tracks) != len(times):
        raise ValueError("peak count changed")
    return tracks


def replay(source, band, hop, gate):
    times = np.arange(440., 450. + hop/2, hop)
    hz = np.interp(times, source["guide_times_s"], source[band + "_hz"])
    tracks = link(times, hz, hop, gate)
    scored = [np.intersect1d(tr.times, GRID) for tr in tracks]
    return dict(band=band, hop_s=hop, gate_hz=gate,
                max_step_hz=round(float(np.max(abs(np.diff(hz)))), 5),
                links=len(tracks), longest=max(map(len, scored)),
                spanning=sum(map(spans, scored)))


def switch_control(hop, gate):
    """Two unrelated sources switch without silence, separated by 2 Hz."""
    times = np.arange(0., 12., hop)
    hz = np.where(times < 6, 102., 100.)
    linked = link(times, hz, hop, gate)
    return dict(hop_s=hop, gate_hz=gate,
                joined=any(tr.times.min() < 6 <= tr.times.max() for tr in linked))


def main():
    manifest = json.loads((DOC/"sources.json").read_text())
    rows = json.loads((DOC/"results.json").read_text())["recordings"]
    src, = [s for s in manifest if s["role"] == "development"]
    report = dict(field=verify_fields(manifest, rows),
                  ideal=[replay(src, b, h, g) for b in ("lower","upper") for h,g in CONFIGS],
                  switch=[switch_control(h, g) for h,g in CONFIGS])
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
