"""Paired, synthetic-only audio compression robustness audit."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import tempfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import scipy
from scipy.io import wavfile

from sonictrace.audio import extract_audio, ffmpeg_version, load_wav
from sonictrace.spectrogram import compute_spectrogram
from sonictrace.synthetic import flyby, noise_sigma, received_frequency
from sonictrace.traces import find_traces

BASE = "f4e988c1dce9afbce43b8cc2d96a6d4c77ca3695"
SOURCE_RATE = 16_000
DURATION = 70
CPA = 30.0
C = 343.0
CODECS = {
    "pcm": (".wav", []),
    "aac64": (".m4a", ["-c:a", "aac", "-profile:a", "aac_low", "-b:a", "64k"]),
    "aac32": (".m4a", ["-c:a", "aac", "-profile:a", "aac_low", "-b:a", "32k"]),
    "opus24": (".ogg", ["-c:a", "libopus", "-b:a", "24k"]),
}


def cases():
    """Fixed, explicit experiment design; no selection from measured outcomes."""
    for distance in (500, 1500, 3000):
        for cn0 in (9, 15, 21):
            for trial in range(4):
                seed = [41207, distance, cn0, trial]
                rng = np.random.default_rng(seed)
                yield dict(id=f"flyby-{distance}-{cn0}-{trial}", kind="flyby",
                           seed=seed, distance_m=distance, cn0_dbhz=cn0,
                           f0_hz=float(rng.uniform(70, 130)),
                           speed_m_s=float(rng.uniform(50, 90)))
    for k, kind in enumerate(("noise", "stationary", "machinery")):
        for trial in range(4):
            yield dict(id=f"{kind}-{trial}", kind=kind, seed=[41208, k, trial],
                       cn0_dbhz=None if kind == "noise" else 18)


def waveform(case):
    t = np.arange(SOURCE_RATE * DURATION) / SOURCE_RATE
    rng = np.random.default_rng(case["seed"])
    if case["kind"] == "flyby":
        tone = flyby(t, case["f0_hz"], case["speed_m_s"],
                     case["distance_m"], CPA, C)
    elif case["kind"] == "stationary":
        tone = np.sin(2 * np.pi * (88 + case["seed"][-1] * 2) * t)
    elif case["kind"] == "machinery":
        # Emitted frequency changes intrinsically; no moving source.
        f = np.interp(t, [0, 20, 50, 70], [101, 101, 86, 86])
        tone = np.sin(2 * np.pi * np.cumsum(f) / SOURCE_RATE)
    else:
        tone = np.zeros_like(t)
    sigma = (noise_sigma(SOURCE_RATE, case["cn0_dbhz"])
             if case["cn0_dbhz"] is not None else 1.0)
    x = tone + rng.normal(0, sigma, t.size)
    return (x * (.95 / np.max(np.abs(x)))).astype(np.float32)


def score(traces, frame_times, reference, heard_cpa):
    """Measure unique matching frames, using the original detector time grid."""
    frames = np.asarray(frame_times, dtype=float)
    ref = np.asarray(reference, dtype=float)
    if (frames.ndim != 1 or ref.shape != frames.shape or
            np.any(np.diff(frames) <= 0) or
            not np.isfinite(frames).all() or not np.isfinite(ref).all()):
        raise ValueError("Invalid frame grid or reference")
    relevant = np.abs(frames - heard_cpa) < 20
    denom = int(relevant.sum())
    if not denom:
        raise ValueError("No eligible reference frames")
    # Detector emits original frame centres exactly, not interpolated values.
    best_error = {}
    best_single = 0
    for tr in traces:
        if tr.shape != "falling":
            continue
        matched = {}
        for t, f in zip(tr.times, tr.freqs):
            i = int(np.searchsorted(frames, t))
            if i == len(frames) or frames[i] != t:
                raise ValueError("Trace point is not on detector frame grid")
            err = abs(float(f - ref[i]))
            if relevant[i] and err < 1.5:
                matched[i] = min(matched.get(i, np.inf), err)
        best_single = max(best_single, len(matched))
        for i, err in matched.items():
            best_error[i] = min(best_error.get(i, np.inf), err)
    n = len(best_error)
    return {
        "eligible_frames": denom, "matched_frames": n,
        "coverage": n / denom, "best_single_trace_coverage": best_single / denom,
        "recovered": 2 * n >= denom,
        "matched_frequency_rms_hz": (
            float(np.sqrt(np.mean(np.square(list(best_error.values())))))
            if n else None),
    }


def analyze(case, media, wav):
    stream = extract_audio(media, wav)
    samples, rate = load_wav(wav)
    spec = compute_spectrogram(samples, rate)
    traces = find_traces(spec)
    result = dict(sample_count=len(samples), sample_rate_hz=rate,
                  stream=stream, total_tracks=len(traces),
                  falling_tracks=sum(tr.shape == "falling" for tr in traces))
    if case["kind"] == "flyby":
        ref = received_frequency(spec.times, case["f0_hz"], case["speed_m_s"],
                                 case["distance_m"], CPA, C)
        result.update(score(traces, spec.times, ref, CPA + case["distance_m"] / C))
    return result


def aggregate(records):
    """Summarize paired case-level results, never count codecs as independent."""
    groups = defaultdict(dict)
    for r in records:
        group = groups[r["case"]["id"]]
        if r["variant"] in group:
            raise ValueError("Duplicate case/variant")
        group[r["variant"]] = r
    if any(set(g) != set(CODECS) for g in groups.values()):
        raise ValueError("Incomplete paired variants")
    summary = {}
    for variant in CODECS:
        positives = [g for g in groups.values() if g["pcm"]["case"]["kind"] == "flyby"]
        negatives = [g for g in groups.values() if g["pcm"]["case"]["kind"] != "flyby"]
        changes = [g[variant]["coverage"] - g["pcm"]["coverage"] for g in positives]
        summary[variant] = dict(
            positives=len(positives),
            recovered=sum(g[variant]["recovered"] for g in positives),
            paired_losses=sum(g["pcm"]["recovered"] and not g[variant]["recovered"]
                              for g in positives),
            paired_gains=sum(not g["pcm"]["recovered"] and g[variant]["recovered"]
                             for g in positives),
            median_coverage_change=float(np.median(changes)) if changes else None,
            by_cn0={}, negative_controls={})
        for cn0 in (9, 15, 21):
            subset = [g[variant] for g in positives if g[variant]["case"]["cn0_dbhz"] == cn0]
            if subset:
                summary[variant]["by_cn0"][str(cn0)] = dict(
                    n=len(subset), recovered=sum(r["recovered"] for r in subset),
                    median_coverage=float(np.median([r["coverage"] for r in subset])))
        for kind in ("noise", "stationary", "machinery"):
            subset = [g[variant] for g in negatives if g[variant]["case"]["kind"] == kind]
            summary[variant]["negative_controls"][kind] = dict(
                n=len(subset), cases_with_falling=sum(r["falling_tracks"] > 0 for r in subset),
                falling_tracks=sum(r["falling_tracks"] for r in subset))
    return summary


def run_case(case):
    records = []
    with tempfile.TemporaryDirectory(prefix="sonictrace-compression-") as tmp:
        d = Path(tmp)
        src = d / "source.wav"
        x = waveform(case)
        wavfile.write(src, SOURCE_RATE, x)
        source_hash = hashlib.sha256(x.tobytes()).hexdigest()
        for variant, (ext, flags) in CODECS.items():
            media = src if variant == "pcm" else d / (variant + ext)
            if flags:
                subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i",
                                str(src), *flags, str(media)], check=True)
            result = analyze(case, media, d / "analysis.wav")
            records.append(dict(case=case, variant=variant,
                                source_sha256=source_hash, **result))
    return records


def run(out, jobs=1):
    records = []
    if jobs < 1:
        raise ValueError("jobs must be positive")
    if jobs == 1:
        for group in map(run_case, cases()):
            records.extend(group)
            print(f"Completed {group[0]['case']['id']}", flush=True)
    else:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            # map maintains the predeclared case order regardless of completion.
            for group in pool.map(run_case, cases()):
                records.extend(group)
                print(f"Completed {group[0]['case']['id']}", flush=True)
    import sonictrace.traces as trace_module
    result = dict(protocol="v1", base_commit=BASE,
                  detector_trace_sha256=hashlib.sha256(Path(trace_module.__file__).read_bytes()).hexdigest(),
                  python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                  ffmpeg=ffmpeg_version(), source_rate_hz=SOURCE_RATE, duration_s=DURATION,
                  emission_cpa_s=CPA, sound_speed_m_s=C, codec_flags=CODECS,
                  summary=aggregate(records), records=records)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result["summary"], indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("outputs/compression.json"))
    p.add_argument("--jobs", type=int, default=1)
    args = p.parse_args()
    run(args.out, args.jobs)


if __name__ == "__main__":
    main()
