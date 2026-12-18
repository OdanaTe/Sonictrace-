"""Recompute the numbers quoted in docs/RESEARCH.md.

Run from the repository root:
    python -m scripts.check_research_numbers
    python -m scripts.check_research_numbers --dopplertrack PATH_TO_CLONE

No recording is used. Section 5 analyses SIMULATED audio.
"""

import argparse
import csv
from pathlib import Path

import numpy as np

from sonictrace.spectrogram import compute_spectrogram
from sonictrace.synthetic import (flyby, noise_sigma,
                                  received_frequency)
from sonictrace.traces import find_traces

C = 343.0


def creators_example():
    """Two radial velocities shown in the video fix v and d; test a third value.

    v_r(5 s) = 62.7 m/s without delay (video, 16:32). With delay, a sound heard
    at 25.00 s left at 16.910 s from 2775 m with v_r = 121.16 m/s (quoted by
    cbonitz/doppler-experiments).
    """
    te, r, vr = 16.910, 2775.0, 121.16
    v = np.sqrt(vr * r / te)
    d = np.sqrt(r**2 - (v * te) ** 2)
    print("1. The creator's worked example")
    print(f"   speed {v:.1f} m/s, closest distance {d:.0f} m")
    print(f"   travel time {r / C:.3f} s; heard at {te + r / C:.3f} s (expected 25.00)")
    early = v**2 * 5 / np.hypot(d, v * 5)
    print(f"   predicted v_r at 5 s: {early:.1f} m/s (video: 62.7)")
    print(f"   130 Hz at 62.7 m/s: {130 * C / (C + 62.7):.1f} Hz (video: 109.9)")
    wrong = v**2 * 25 / np.hypot(d, v * 25)
    print(f"   heard at 25 s: {130 * C / (C + vr):.2f} Hz with delay, "
          f"{130 * C / (C + wrong):.2f} Hz without")


def timing():
    """Distances are from dopplertrack's oyster_bay_known_point.csv."""
    d1, d2, heard = 6089.6, 3637.5, 3073.94 - 2155.96
    print("\n2. Timing of the two benchmark events")
    print(f"   sound delays: {d1 / C:.2f} s and {d2 / C:.2f} s")
    print(f"   heard interval {heard:.2f} s -> flown interval "
          f"{heard + (d1 - d2) / C:.2f} s")
    print(f"   ignoring delay would shift the interval by {(d1 - d2) / C:.2f} s; "
          "the video allows +/-5 s")


def delay_error():
    print("\n3. Error of a fixed time shift instead of emission time")
    t = np.linspace(-60, 90, 1501)
    for name, f0, v, d in (("event 1", 112.6, 136.8, 6089.6),
                           ("event 2", 126.0, 103.5, 3637.5)):
        true = received_frequency(t, f0, v, d)
        tau = t - d / C
        shifted = f0 * C / (C + v**2 * tau / np.hypot(d, v * tau))
        fall = np.gradient(true, t)
        slope = -fall.min()
        early = d / C - t[fall.argmin()]
        print(f"   {name}: up to {np.abs(true - shifted).max():.1f} Hz; "
              f"steepest fall {slope:.2f} Hz/s, {early:.1f} s before the heard "
              "closest approach")


def verdicts(root):
    """Re-derive p = exp(-gap / m) from the published best-per-pair tables."""
    print("\n4. dopplertrack verdicts, recomputed from its tables")
    for label, name, total in (
        ("Oyster Bay, 2 events", "oyster_bay_wide_best_per_pair.csv", 9669),
        ("Oyster Bay, 3 events", "oyster_bay_wide_extra_best_per_pair.csv", None),
        ("eagle cam, 2 events", "swfl_wide_best_per_pair.csv", 13298),
        ("eagle cam, 5 events", "swfl_wide_extra_best_per_pair.csv", None),
        ("wrong region", "oyster_bay_moved_box_best_per_pair.csv", None),
    ):
        with open(Path(root) / "docs/results" / name) as f:
            rows = sorted(csv.DictReader(f), key=lambda r: -float(r["score"]))
        top = rows[0]
        null = np.array([float(r["score"]) for r in rows[1:]
                         if r["icao1"] != top["icao1"] and r["icao2"] != top["icao2"]])
        k = int(np.clip(round(0.05 * (total or len(null))), 15, 100))
        gap = float(top["score"]) - null[0]
        m = np.mean(null[:k] - null[k])
        margin = float(top["score"]) / float(rows[1]["score"]) - 1
        print(f"   {label:<21} margin {margin:5.1%}  p = {np.exp(-gap / m):.2g}")


def simulated_detection(trials=10):
    print("\n5. SIMULATED benchmark events, unchanged Phase 1 detector")
    rate = 2000
    t = np.arange(240 * rate) / rate
    for name, f0, v, d in (("event 1", 112.6, 136.8, 6089.6),
                           ("event 2", 126.0, 103.5, 3637.5)):
        clean = flyby(t, f0, v, d, 110.0)
        heard = 110.0 + d / C
        for cn0 in (9, 12, 15):
            cover = []
            for k in range(trials):
                x = clean + np.random.default_rng([k, cn0]).normal(
                    0, noise_sigma(rate, cn0), t.size)
                found = set()
                for tr in find_traces(compute_spectrogram(x, rate)):
                    err = tr.freqs - received_frequency(tr.times, f0, v, d, 110.0)
                    ok = (np.abs(err) < 1.5) & (np.abs(tr.times - heard) < 20)
                    if tr.shape == "falling":
                        found |= set(np.round(tr.times[ok], 3))
                cover.append(len(found) / 160)
            print(f"   {name}, {cn0:>2} dB-Hz: detected "
                  f"{np.mean(np.array(cover) >= 0.5):.0%} of {trials}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--dopplertrack", help="path to a clone of mjshiggins/dopplertrack")
    args = p.parse_args()
    creators_example()
    timing()
    delay_error()
    if args.dopplertrack:
        verdicts(args.dopplertrack)
    else:
        print("\n4. Skipped (pass --dopplertrack PATH)")
    simulated_detection()
