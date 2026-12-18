"""Command line: ``python -m sonictrace analyze FILE`` or ``... demo``."""

import argparse
import csv
import hashlib
import json
import platform
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import scipy
from scipy.io import wavfile

from . import SonicTraceError, __version__
from .audio import DEFAULT_RATE, extract_audio, ffmpeg_version, load_wav
from .plots import plot_falling, plot_overview
from .spectrogram import compute_spectrogram
from .synthetic import flyby, noise_sigma
from .traces import TraceSettings, find_traces


def _sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def analyze(path, out, rate=DEFAULT_RATE, channel=None, settings=None, **spec_args):
    """Run the whole Phase 1 pipeline and write the results to ``out``."""
    path, out = Path(path), Path(out)
    settings = settings or TraceSettings()
    source = extract_audio(path, out / "audio.wav", rate, channel)
    x, rate = load_wav(out / "audio.wav")
    spec = compute_spectrogram(x, rate, **spec_args)
    traces = find_traces(spec, settings)

    report = {
        "note": "Traces are candidates. Shape describes geometry and does not "
                "identify an aircraft.",
        "input": {"name": path.name, "sha256": _sha256(path), **source},
        "settings": {
            "rate_hz": rate, "channel": channel, "window_s": spec.window_s,
            "hop_s": spec.hop_s, "band_hz": [float(spec.freqs[0]), float(spec.freqs[-1])],
            "traces": asdict(settings),
        },
        "versions": {"sonictrace": __version__, "python": platform.python_version(),
                     "numpy": np.__version__, "scipy": scipy.__version__, "ffmpeg": ffmpeg_version()},
        "recording_duration_s": round(len(x) / rate, 3),
        "traces": [{"id": i, **tr.summary()} for i, tr in enumerate(traces)],
    }
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    with open(out / "traces.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["trace_id", "time_s", "frequency_hz", "snr_db"])
        for i, tr in enumerate(traces):
            w.writerows((i, f"{t:.3f}", f"{fr:.4f}", f"{s:.2f}")
                        for t, fr, s in zip(tr.times, tr.freqs, tr.snr_db))
    plot_overview(spec, traces, out / "overview.png", path.name)
    (out / "falling.png").unlink(missing_ok=True)  # never leave a stale plot
    plot_falling(spec, traces, out / "falling.png")
    return report


def write_demo(path, rate=8000, seconds=180, seed=1):
    """Synthetic recording: one fly-by with a harmonic, 50 Hz hum and noise."""
    t = np.arange(seconds * rate) / rate
    x = flyby(t, f0=90, speed=65, distance=900, t_cpa=85, harmonics=(1, 0.6))
    x += 0.3 * np.sin(2 * np.pi * 50 * t)
    x += np.random.default_rng(seed).normal(0, noise_sigma(rate, 18), t.size)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, rate, (0.1 * x / np.abs(x).max()).astype(np.float32))


def _parser():
    p = argparse.ArgumentParser(prog="sonictrace", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("analyze", help="analyse a video or audio file")
    a.add_argument("input")
    a.add_argument("--out", default="outputs/run", help="results folder")
    a.add_argument("--rate", type=int, default=DEFAULT_RATE, help="sample rate in Hz")
    a.add_argument("--channel", type=int, help="use one channel (from 0), not the mean")
    a.add_argument("--fmin", type=float, default=20.0)
    a.add_argument("--fmax", type=float, default=500.0)
    a.add_argument("--window", type=float, default=2.0, help="analysis window in s")
    a.add_argument("--hop", type=float, default=0.25, help="step between windows in s")
    a.add_argument("--peak-snr", type=float, default=TraceSettings.peak_snr_db,
                   help="peak threshold in dB")
    a.add_argument("--min-duration", type=float,
                   default=TraceSettings.min_duration_s, help="shortest trace in s")
    d = sub.add_parser("demo", help="make and analyse a synthetic recording")
    d.add_argument("--out", default="outputs/demo")
    return p


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        if args.command == "demo":
            source = Path(args.out) / "synthetic_input.wav"
            write_demo(source)
            report = analyze(source, args.out)
        else:
            report = analyze(
                args.input, args.out, args.rate, args.channel,
                TraceSettings(peak_snr_db=args.peak_snr,
                              min_duration_s=args.min_duration),
                window_s=args.window, hop_s=args.hop, fmin=args.fmin, fmax=args.fmax,
            )
    except SonicTraceError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    found = report["traces"]
    print(f"{len(found)} candidate trace(s) in {report['recording_duration_s']:.0f} s")
    for tr in found:
        print(f"  #{tr['id']} {tr['shape']:<10} {tr['start_s']:8.1f}-{tr['end_s']:.1f} s"
              f"  {tr['start_hz']:.1f} -> {tr['end_hz']:.1f} Hz"
              f"  median SNR {tr['median_snr_db']:.1f} dB")
    print(f"Results written to {args.out}")
    return 0
