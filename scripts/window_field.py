"""Paired whole-file field audit. See docs/window_field/PROTOCOL.md."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np
import scipy

from scripts.run_labelled_audio import verify
from sonictrace.audio import extract_audio, ffmpeg_version, load_wav
from sonictrace.spectrogram import compute_spectrogram
from sonictrace.traces import TraceSettings, find_traces

DOC = Path("docs/window_field")
MEDIA = Path("recordings/field")
OUT = Path("outputs/window_field")
WINDOWS = (2, 1)
HOP = .25
CENTRES = np.arange(440, 450 + HOP, HOP)
CONTROLS = ("traffic", "wind", "machinery")


def inspect_links(spec):
    """Observe discarded Beech links at function return without changing settings."""
    raw = []

    def capture(frame, event, arg):
        if frame.f_code is find_traces.__code__ and event == "return":
            local = frame.f_locals
            raw.extend(local["done"] + local["active"])

    previous = sys.getprofile()
    try:
        sys.setprofile(capture)
        traces = find_traces(spec)
    finally:
        sys.setprofile(previous)
    # In 04db1df every refined peak is appended to exactly one raw track.
    # Cross-check the return order before assigning any shapes or IDs.
    settings = TraceSettings()
    kept = []
    for track in raw:
        length = track["t"][-1] - track["t"][0]
        fill = len(track["t"]) / (round(length / spec.hop_s) + 1)
        reasons = []
        if length < settings.min_duration_s:
            reasons.append("duration")
        if fill < settings.min_fill:
            reasons.append("fill")
        if not reasons:
            kept.append(track)
        track["rejected_by"] = reasons
    kept.sort(key=lambda r: r["t"][0] - r["t"][-1])
    for i, (r, tr) in enumerate(zip(kept, traces, strict=True)):
        if not (np.array_equal(r["t"], tr.times) and np.array_equal(r["f"], tr.freqs)):
            raise ValueError("Unexpected tracker internals")
        r.update(id=i, shape=tr.shape)
    return traces, raw


def spans(times):
    return len(times) >= .8 * len(CENTRES) and min(times) <= 441 and max(times) >= 449


def diagnostic(raw, guide_times, guide_hz):
    guide = dict(zip(CENTRES, np.interp(CENTRES, guide_times, guide_hz)))
    visible = set()
    links = []
    for track in raw:
        times = [float(t) for t, f in zip(track["t"], track["f"])
                 if t in guide and abs(f - guide[t]) < 1.5]
        if not times:
            continue
        visible.update(times)
        links.append(dict(start_s=float(track["t"][0]), end_s=float(track["t"][-1]),
                          matched_s=times, spans=spans(times),
                          rejected_by=track["rejected_by"], id=track.get("id"),
                          shape=track.get("shape")))
    links.sort(key=lambda r: r["matched_s"][0])
    return dict(visible=len(visible), missing_s=sorted(guide.keys() - visible), links=links)


def match(event, falls, duration):
    start, end = event["start_s"], event["end_s"]
    if not 0 <= start < end <= duration:
        raise ValueError("Invalid or truncated label")
    return [f["id"] for f in falls if start + 1 <= f["start_s"] and f["end_s"] <= end - 1]


def analyze(x, rate, window, source):
    spec = compute_spectrogram(x, rate, window_s=window, hop_s=HOP)
    result = {}
    if source["role"] == "development":
        traces, raw = inspect_links(spec)
        for band in ("lower", "upper"):
            result[band] = diagnostic(raw, source["guide_times_s"], source[band + "_hz"])
    else:
        traces = find_traces(spec)
    falls = [dict(id=i, **tr.summary()) for i, tr in enumerate(traces) if tr.shape == "falling"]
    result.update(trace_count=len(traces), falls=falls)
    if source["events"]:
        result["matches"] = [match(e, falls, len(x) / rate) for e in source["events"]]
    return result


def paired(flags):
    counts = dict(both=0, only_1s=0, only_2s=0, neither=0)
    for old, new in flags:
        key = ("both" if old else "only_1s") if new else ("only_2s" if old else "neither")
        counts[key] += 1
    return counts


def summarize(rows):
    controls = [r for r in rows if r["role"] in CONTROLS]
    seconds = sum(r["seconds"] for r in controls)
    totals = {}
    for w in WINDOWS:
        counts = [len(r[f"{w}s"]["falls"]) for r in controls]
        totals[f"{w}s"] = dict(triggered=sum(n > 0 for n in counts),
                               false_traces=sum(counts), per_min=60 * sum(counts) / seconds)
    pairs = paired((r["2s"]["falls"], r["1s"]["falls"]) for r in controls)
    events = [pair for r in rows if r["role"] == "validation"
              for pair in zip(r["2s"]["matches"], r["1s"]["matches"], strict=True)]
    return dict(validation_events=len(events), validation_pairs=paired(events) if events else None,
                controls=len(controls), seconds=seconds, trigger_pairs=pairs, totals=totals)


def run(source):
    path = MEDIA / source["file"]
    print(path, flush=True)
    wav = OUT / (path.stem + ".wav")
    extract_audio(path, wav)
    x, rate = load_wav(wav)
    x.setflags(write=False)
    row = dict(file=path.name, role=source["role"], seconds=len(x) / rate,
               rate=rate, pcm_sha256=hashlib.sha256(x.tobytes()).hexdigest())
    for w in WINDOWS:
        row[f"{w}s"] = analyze(x, rate, w, source)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    sources = json.loads((DOC / "sources.json").read_text())
    MEDIA.mkdir(parents=True, exist_ok=True)
    for source in sources:
        path = MEDIA / source["file"]
        if args.download and not path.exists():
            tmp = path.with_suffix(".part")
            subprocess.run(["curl", "-fsSL", "--retry", "3", "-A", "SonicTrace research",
                            "-o", str(tmp), source["url"]], check=True)
            verify(tmp, source["sha256"])
            tmp.replace(path)
        verify(path, source["sha256"])
    rows = [run(s) for s in sources]
    report = dict(versions=dict(python=platform.python_version(), numpy=np.__version__,
                                scipy=scipy.__version__, ffmpeg=ffmpeg_version()),
                  settings=asdict(TraceSettings()), hop_s=HOP,
                  summary=summarize(rows), recordings=rows)
    (OUT / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(report["summary"])


if __name__ == "__main__":
    main()
