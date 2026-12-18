"""Measure misses and false alarms on synthetic recordings.

Run from the repository root:  python -m scripts.measure_synthetic
The noise is white and Gaussian, so these are best-case figures, not field ones.
"""

import numpy as np

from sonictrace.spectrogram import compute_spectrogram
from sonictrace.synthetic import flyby, noise_sigma, received_frequency
from sonictrace.traces import find_traces

RATE = 2000


def match(traces, case):
    """Share of the fly-by's central 40 s covered within 1.5 Hz, and errors."""
    f0, speed, distance, t_cpa = case
    heard = t_cpa + distance / 343.0
    covered, errors = set(), []
    for tr in traces:
        err = tr.freqs - received_frequency(tr.times, f0, speed, distance, t_cpa)
        ok = (np.abs(err) < 1.5) & (np.abs(tr.times - heard) < 20)
        if tr.shape == "falling":
            covered |= set(np.round(tr.times[ok], 3))
            errors += list(err[ok])
    return len(covered) / 160, errors


def main(trials=20):
    print("Detected = a falling trace covers at least half of the 40 s around closest approach")
    print("C/N0 at CPA | distance | detected | median coverage | RMS error")
    for distance in (500, 1500, 3000):
        for cn0 in (6, 9, 12, 15, 18, 24):
            cover, errors = [], []
            for k in range(trials):
                rng = np.random.default_rng([k, cn0, distance])
                case = (rng.uniform(70, 130), rng.uniform(50, 90), distance, 60.0)
                t = np.arange(120 * RATE) / RATE
                x = flyby(t, *case) + rng.normal(0, noise_sigma(RATE, cn0), t.size)
                share, err = match(find_traces(compute_spectrogram(x, RATE)), case)
                cover.append(share)
                errors += err
            rms = f"{np.sqrt(np.mean(np.square(errors))):.2f} Hz" if errors else "-"
            print(f"{cn0:>6} dB-Hz | {distance:>5} m | {np.mean(np.array(cover) >= .5):>7.0%}"
                  f" | {np.median(cover):>7.0%} | {rms}")

    minutes, shapes = 0, []
    for k in range(6):
        x = np.random.default_rng([99, k]).normal(size=1800 * RATE)
        shapes += [tr.shape for tr in find_traces(compute_spectrogram(x, RATE))]
        minutes += 30
    t = np.arange(120 * RATE) / RATE
    engine = 2 * np.pi * np.cumsum(np.interp(t, [40, 80], [95, 75])) / RATE
    sounds = {
        "car, 25 m/s at 15 m": flyby(t, 80, 25, 15, 60.0) * 3,
        "car, 14 m/s at 60 m": flyby(t, 80, 14, 60, 60.0) * 2,
        "engine slowing down": np.sin(engine),
        "mains hum": np.sin(2 * np.pi * 50 * t),
    }
    print("\nLook-alikes (no aircraft present), strong signals:")
    for name, x in sounds.items():
        x = x + np.random.default_rng(5).normal(0, noise_sigma(RATE, 18), t.size)
        found = [tr.shape for tr in find_traces(compute_spectrogram(x, RATE))]
        print(f"  {name:<20} -> {found}")
    print(f"\nNoise only: {len(shapes)} false trace(s) in {minutes} min {shapes}")


if __name__ == "__main__":
    main()
