"""Controlled simulation only. See docs/EVIDENCE_PROTOCOL.md for the frozen rule."""

import numpy as np

from scripts import score_locked_pair as pair
from sonictrace import synthetic
from sonictrace.spectrogram import compute_spectrogram

CLOCK = np.flatnonzero(abs(pair.OFFSETS) <= 1)
CASES = (*pair.CASES, 'second_only', 'smooth', 'speed_error', 'late')


def audio(case, seed):
    if case in pair.CASES:
        return pair.recording(case, seed)[0]
    if case not in CASES:
        raise ValueError('unknown case')
    # Use exactly the same background, pitch errors and clock as the baseline.
    x, clock = pair.recording('noise', seed)
    rng = np.random.default_rng(seed)
    rng.uniform(-.9, .9)
    pitches = rng.uniform(-1.8, 1.8, 2)
    t = np.arange(len(x)) / pair.RATE - clock
    for i, (cpa, speed, distance, pitch) in enumerate(pair.EVENTS):
        if not i and case == 'second_only':
            continue
        if i and case == 'late':
            cpa += 2
        f0 = pitch + pitches[i]
        u = t - (cpa + distance / 343)
        if case == 'smooth':
            # Analytic integral of f0 * (1 - v/c * tanh(v*u/d)).
            phase = f0 * (u - distance / 343 * np.log(np.cosh(speed * u / distance)))
            tone = np.sin(2 * np.pi * phase)
        else:
            v = speed * 1.05 if case == 'speed_error' else speed
            tone = synthetic.flyby(t, f0, v, distance, cpa)
        x += tone * (abs(u) < 16)
    return x


def models():
    result = []
    for event in pair.EVENTS:
        centre = event[0] + event[2] / 343
        start = int((centre - 10.5) * pair.RATE)
        times = centre + np.arange(-10, 10.01, .25)
        result.append((slice(start, start + 21 * pair.RATE),
                       pair.templates(event, times), pair.linear_templates(event, times)))
    return result


def contrasts(first, second):
    """Rows are target and four controls. Last axes are allowed clock and pitch."""
    a = first.max(axis=(1, 2))
    b = second.max(axis=2)
    return a[0] - np.median(a[1:]), b[0] - np.median(b[1:], axis=0)


def measure(x, windows):
    doppler, linear, bands = [], [], []
    for region, curves, ramp in windows:
        s = compute_spectrogram(x[region], pair.RATE, window_s=1, hop_s=.25,
                                fmin=50, fmax=210)
        def read(model):
            return pair.scores(s.freqs, s.snr_db, model)
        target = read(curves)
        doppler.append(target)
        linear.append(read(ramp))
        bands.append(np.stack([target[CLOCK]] + [
            read(curves[CLOCK] + hz) for hz in (-12, -8, 8, 12)]))
    offset, a, b, wrong, _ = pair.locked(*doppler)
    _, la, lb, _, _ = pair.locked(*linear)
    anchor = np.searchsorted(pair.OFFSETS[CLOCK], offset)
    da, db = contrasts(*bands)
    return bool(a > la and b > lb and b > wrong), da, db[anchor], db.max()


def passes(row, limits):
    old, first, second, _ = row
    return bool(old and first > limits[0] and second > limits[1])


def run():
    windows = models()
    null = [measure(audio('noise', seed), windows) for seed in range(20000, 20099)]
    limits = np.max(np.array(null)[:, [1, 3]], axis=0)
    print('limits_dB', *limits, flush=True)
    for case in CASES:
        rows = [measure(audio(case, seed), windows) for seed in range(30000, 30064)]
        print(case, sum(r[0] for r in rows), sum(passes(r, limits) for r in rows), flush=True)


if __name__ == '__main__':
    run()
