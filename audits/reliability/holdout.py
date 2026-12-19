"""Fixed follow-up on new source families. See HOLDOUT.md."""
import csv
import json
from pathlib import Path

import numpy as np

from sonictrace.spectrogram import compute_spectrogram
from .study import CPA, GRID, HOP, RATE, family, wilson

FIT = abs(GRID - CPA) >= 3.5
TEST = abs(GRID - CPA) <= 2.
TAUS = np.arange(3., 9.01, .25)


def alternatives(ref):
    high, low = ref[0], ref[-1]
    midpoint = .5 * (high + low)
    half = .5 * (high - low)
    u = GRID - CPA
    smooth = midpoint - half * np.tanh(u / TAUS[:, None]) / np.tanh(5. / TAUS[:, None])
    return np.vstack([np.linspace(high, low, len(u)), smooth])


def scores(spec, curves):
    """Per-frame score in dB, one row per hypothesis."""
    idx = np.searchsorted(spec.times, GRID)
    if not np.array_equal(spec.times[idx], GRID):
        raise ValueError("missing frames")
    if curves.min() < spec.freqs[0] or 2*curves.max() > spec.freqs[-1]:
        raise ValueError("curves outside analysis band")
    out = np.empty_like(curves, dtype=float)
    for col, frame in enumerate(idx):
        f = curves[:, col]
        out[:, col] = np.interp(np.vstack((f, 2*f)), spec.freqs,
                                spec.snr_db[frame]).mean(axis=0)
    return out


def compare(score):
    # Row zero is the supplied physical prediction. Row one is linear.
    chosen = 1 + int(np.argmax(score[1:, FIT].mean(axis=1)))
    test = score[:, TEST].mean(axis=1)
    return chosen, float(test[0] - test[chosen]), float(test[0] - test[1])


def measure(i):
    for kind, x, ref in family(i):
        if kind not in ("close", "linear", "smooth"):
            continue
        spec = compute_spectrogram(x, RATE, window_s=1, hop_s=HOP)
        curves = np.vstack((ref, alternatives(ref)))
        choice, margin, baseline = compare(scores(spec, curves))
        yield dict(family=i, kind=kind, selected="linear" if choice == 1
                   else f"tanh_{TAUS[choice-2]:.2f}", margin_db=margin,
                   linear_margin_db=baseline)


def count(margins):
    wins = int((margins > 0).sum())
    return dict(wins=wins, n=len(margins), wilson95=wilson(wins, len(margins)),
                median_db=float(np.median(margins)))


def summarize(rows):
    out = {}
    for k in ("close", "linear", "smooth"):
        group = [r for r in rows if r["kind"] == k]
        if sorted(r["family"] for r in group) != list(range(1000, 1064)):
            raise ValueError("missing or duplicate family")
        m = np.array([r["margin_db"] for r in group])
        out[k] = dict(physical_vs_selected=count(m),
                      physical_vs_linear=count(np.array([r["linear_margin_db"] for r in group])),
                      above_one=int((m > 1).sum()), below_minus_one=int((m < -1).sum()),
                      inconclusive=int((abs(m) <= 1).sum()))
    return out


if __name__ == "__main__":
    rows = [r for i in range(1000, 1064) for r in measure(i)]
    out = Path("outputs/reliability")
    out.mkdir(parents=True, exist_ok=True)
    with (out / "held_out.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    report = json.dumps(summarize(rows), indent=2, allow_nan=False)
    (out / "held_out.json").write_text(report + "\n")
    print(report)
