"""Development diagnostic for fast pitch changes. Run from the repository root."""
import json
from pathlib import Path

import numpy as np

from sonictrace.spectrogram import compute_spectrogram
from sonictrace.synthetic import flyby, noise_sigma, received_frequency
from sonictrace.traces import find_traces

RATE = 2000
CENTRE = 20.0
CONFIGS = ((2, .25), (1, .25), (1, .125))
KINDS = ("fast", "slow", "machine", "noise")


def signal(kind, level, seed):
    """Both harmonics have the same source amplitude. Each variant reuses samples."""
    rng = np.random.default_rng([812, KINDS.index(kind), level, seed])
    t = np.arange(40 * RATE) / RATE
    if kind in ("fast", "slow"):
        # Slant distances in a controlled simulation, unrelated to any real path.
        case = (rng.uniform(85, 105), rng.uniform(60, 80),
                500 if kind == "fast" else 3000, CENTRE)
        tone = flyby(t, *case, harmonics=(1., 1.))
    elif kind == "machine":
        case = None
        pitch = np.interp(t, [15, 25], [105., 83.])
        phase = 2 * np.pi * np.cumsum(pitch) / RATE
        tone = np.sin(phase) + np.sin(2 * phase)
    elif kind == "noise":
        case, tone = None, 0.
    else:
        raise ValueError(kind)
    return tone + rng.normal(0., noise_sigma(RATE, level), len(t)), case


def spans(trace, case, harmonic, hop):
    """One falling trace must follow the same harmonic across the central drop."""
    if trace.shape != "falling":
        return False
    error = trace.freqs - harmonic * received_frequency(trace.times, *case)
    dt = trace.times - CENTRE
    good = dt[(abs(dt) <= 5) & (abs(error) < 1.5)]
    return (len(good) >= .8 * (round(10 / hop) + 1)
            and bool(good.min() <= -4 and good.max() >= 4))


def run():
    rows = []
    for kind in KINDS:
        for level in (15, 24):
            for seed in range(8):
                x, case = signal(kind, level, seed)
                for window, hop in CONFIGS:
                    spec = compute_spectrogram(x, RATE, window_s=window, hop_s=hop)
                    traces = find_traces(spec)
                    support = [any(spans(tr, case, h, hop) for tr in traces)
                               for h in (1, 2)] if case else None
                    rows.append(dict(kind=kind, level=level, seed=seed, case=case,
                                     window=window, hop=hop, support=support,
                                     falls=sum(tr.shape == "falling" for tr in traces)))
    return rows


def summary(rows):
    for kind in KINDS:
        for level in (15, 24):
            for window, hop in CONFIGS:
                group = [r for r in rows if (r["kind"], r["level"], r["window"], r["hop"])
                         == (kind, level, window, hop)]
                hits = [r["support"] for r in group if r["support"] is not None]
                print(kind, level, window, hop, len(group),
                      sum(h[0] for h in hits), sum(h[1] for h in hits),
                      sum(any(h) for h in hits), sum(r["falls"] > 0 for r in group),
                      sum(r["falls"] for r in group))


if __name__ == "__main__":
    rows = run()
    path = Path("outputs/window_check.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")
    print("kind level window hop cases fundamental harmonic either any_fall total_falls")
    summary(rows)
