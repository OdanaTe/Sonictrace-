"""Paired synthetic reliability check. See PROTOCOL.md for the frozen design."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
import platform

import numpy as np
import scipy
from scipy.signal import lfilter

from sonictrace import physics, synthetic
from sonictrace.spectrogram import compute_spectrogram
from sonictrace.traces import find_traces

RATE = 2000
CPA = 20.
C = 343.
HOP = .25
N = 64
KINDS = ("close", "distant", "linear", "smooth", "noise")
WINDOWS = (2, 1)
GRID = np.arange(15., 25.01, HOP)
CLOCK = np.arange(40 * RATE) / RATE


def parameters(i):
    rng = np.random.default_rng([190126, i])
    p = dict(f0=rng.uniform(80, 120), speed=rng.uniform(55, 85),
             overtone=rng.uniform(.4, 1), phase1=rng.uniform(0, 2*np.pi),
             phase2=rng.uniform(0, 2*np.pi), level=rng.uniform(12, 24),
             colored=bool(rng.integers(2)), close=rng.uniform(350, 700),
             distant=rng.uniform(2200, 3600), tau=rng.uniform(3, 9))
    noise = rng.normal(0, synthetic.noise_sigma(RATE, p["level"]), CLOCK.size)
    if p["colored"]:
        pole = .9
        gain = abs(1 - pole * np.exp(-2j * np.pi * 100 / RATE))
        noise = lfilter([gain], [1, -pole], noise)
    return p, noise


def tone(p, cycles, envelope):
    return envelope * (np.sin(2*np.pi*cycles + p["phase1"]) +
                       p["overtone"] * np.sin(4*np.pi*cycles + p["phase2"]))


def pass_signal(p, kind):
    """Analytic delay-only waveform. Reference uses the separate forward solver."""
    d = p[kind]
    te = synthetic.emission_time(CLOCK, p["speed"], d, CPA, C)
    envelope = d / np.hypot(d, p["speed"] * (te - CPA))
    return tone(p, p["f0"] * te, envelope), envelope


def predicted(p, kind):
    path = physics.polynomial([[-CPA*p["speed"], 0., p[kind]],
                               [p["speed"], 0., 0.]], -60., 60.)
    return physics.heard(path, np.zeros(3), GRID, p["f0"], physics.Air(C)).frequency


def stationary_cycles(kind, t, endpoints, tau):
    """Integral of the oscillator frequency in cycles relative to t=CPA."""
    high, low = endpoints
    mid, half = (high + low) / 2, (high - low) / 2
    u = t - CPA
    if kind == "linear":
        integral = np.where(abs(u) <= 5, u**2 / 10, abs(u) - 2.5)
    elif kind == "smooth":
        integral = tau * np.log(np.cosh(u / tau)) / np.tanh(5 / tau)
    else:
        raise ValueError(kind)
    return mid * u - half * integral


def family(i):
    p, noise = parameters(i)
    close, envelope = pass_signal(p, "close")
    distant, _ = pass_signal(p, "distant")
    reference = predicted(p, "close")
    endpoints = reference[[0, -1]]
    yield "close", close + noise, reference
    yield "distant", distant + noise, predicted(p, "distant")
    for kind in ("linear", "smooth"):
        phase = stationary_cycles(kind, CLOCK, endpoints, p["tau"])
        yield kind, tone(p, phase, envelope) + noise, reference
    yield "noise", noise, None


def spans(trace, ref):
    """Never pool different harmonics or separate fragments."""
    if trace.shape != "falling":
        return False
    inside = (trace.times >= GRID[0]) & (trace.times <= GRID[-1])
    times = trace.times[inside]
    idx = np.searchsorted(GRID, times)
    if not np.array_equal(times, GRID[idx]):
        raise ValueError("unexpected detector time grid")
    for h in (1, 2):
        good = np.unique(idx[abs(trace.freqs[inside] - h * ref[idx]) < 1.5])
        if len(good) >= 33 and good[0] <= 4 and good[-1] >= 36:
            return True
    return False


def energy(spec, ref):
    """Mean local dB above the noise floor along the two harmonic curves."""
    rows = np.searchsorted(spec.times, GRID)
    if not np.array_equal(spec.times[rows], GRID):
        raise ValueError("missing analysis frame")
    if np.min(ref) < spec.freqs[0] or 2 * np.max(ref) > spec.freqs[-1]:
        raise ValueError("reference outside analysis band")
    return float(np.mean([np.interp([f, 2*f], spec.freqs, spec.snr_db[j])
                          for j, f in zip(rows, ref)]))


def measure(i):
    rows = []
    for kind, samples, ref in family(i):
        for window in WINDOWS:
            spec = compute_spectrogram(samples, RATE, window_s=window, hop_s=HOP)
            falls = [tr for tr in find_traces(spec) if tr.shape == "falling"]
            match = None if ref is None else int(any(spans(tr, ref) for tr in falls))
            margin = None
            if kind in ("close", "linear", "smooth"):
                drift = np.linspace(ref[0], ref[-1], GRID.size)
                margin = energy(spec, ref) - energy(spec, drift)
            rows.append(dict(family=i, kind=kind, window=window, falls=len(falls),
                             match=match, margin_db=margin))
    return rows


def wilson(k, n):
    z = 1.95996398454
    den = n + z*z
    center = (k + .5*z*z) / den
    half = z * np.sqrt(k * (1-k/n) + z*z/4) / den
    return [max(0., float(center-half)), min(1., float(center+half))]


def compare(a, b, draws):
    """Same clip with two windows. Resample the paired difference."""
    a, b = np.asarray(a, dtype=int), np.asarray(b, dtype=int)
    if a.shape != b.shape or a.ndim != 1 or not len(a):
        raise ValueError("unpaired observations")
    diff = b - a
    ci = np.percentile(diff[draws].mean(axis=1), [2.5, 97.5])
    return dict(n=len(a), two_s=int(a.sum()), one_s=int(b.sum()),
                two_s_wilson95=wilson(int(a.sum()), len(a)),
                one_s_wilson95=wilson(int(b.sum()), len(b)),
                gains=int((diff == 1).sum()), losses=int((diff == -1).sum()),
                change=float(diff.mean()), paired95=ci.tolist())


def summarize(rows):
    by_key = {(r["family"], r["kind"], r["window"]): r for r in rows}
    keys = {(i, k, w) for i in range(N) for k in KINDS for w in WINDOWS}
    if set(by_key) != keys or len(rows) != len(keys):
        raise ValueError("incomplete or duplicate pairs")
    draws = np.random.default_rng(419).integers(N, size=(10000, N))
    out = {}
    for kind in KINDS:
        groups = [[by_key[i, kind, w] for i in range(N)] for w in WINDOWS]
        entry = dict(any_fall=compare(*[[r["falls"] > 0 for r in g] for g in groups], draws),
                     total_falls=[sum(r["falls"] for r in g) for g in groups])
        if kind != "noise":
            entry["match"] = compare(*[[r["match"] for r in g] for g in groups], draws)
        if kind in ("close", "linear", "smooth"):
            margins = np.array([[r["margin_db"] for r in g] for g in groups])
            entry["physics_wins"] = compare(*(margins > 0), draws)
            entry["median_margin_db"] = np.median(margins, axis=1).tolist()
        out[kind] = entry
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--out", type=Path, default=Path("outputs/reliability"))
    args = parser.parse_args()
    rows = []
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for n, group in enumerate(pool.map(measure, range(N)), 1):
            rows.extend(group)
            if n % 8 == 0:
                print(n, "of", N, "families", flush=True)
    result = dict(python=platform.python_version(), numpy=np.__version__,
                  scipy=scipy.__version__, windows_s=WINDOWS, results=summarize(rows))
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "trials.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (args.out / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
