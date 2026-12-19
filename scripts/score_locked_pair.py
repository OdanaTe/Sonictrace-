"""Synthetic experiment only. Compare event timing without extracting tracks."""

import numpy as np

from sonictrace import physics, synthetic
from sonictrace.spectrogram import compute_spectrogram

RATE = 2000
# Emission CPA (s), speed (m/s), slant distance (m), nominal pitch (Hz).
EVENTS = ((16, 72, 686, 100), (56, 90, 1372, 130))
OFFSETS = np.arange(-3, 3.01, .25)
PITCH_ERRORS = np.arange(-2, 2.01, .5)
CASES = ("both", "gaps", "first_only", "noise", "linear")


def templates(event, times):
    """Frequency[clock correction, source pitch, frame] in Hz."""
    cpa, speed, distance, pitch = event
    path = physics.polynomial([[-speed * cpa, 0, distance], [speed, 0, 0]], -30, 100)
    # Shift the observation clock, keeping the trajectory in its own time.
    t = times[None, :] - OFFSETS[:, None]
    scale = physics.heard(path, (0, 0, 0), t.ravel(), 1.).frequency.reshape(t.shape)
    return scale[:, None, :] * (pitch + PITCH_ERRORS)[None, :, None]


def linear_templates(event, times):
    """Tangent at heard CPA with the same pitch and clock search budget."""
    cpa, speed, distance, pitch = event
    u = times[None, :] - OFFSETS[:, None] - (cpa + distance / 343)
    scale = 1 - u * speed**2 / (343 * distance)
    return scale[:, None, :] * (pitch + PITCH_ERRORS)[None, :, None]


def scores(freqs, snr_db, curves):
    """Mean interpolated local dB along each curve, on identical frame support."""
    if not np.isfinite(curves).all() or curves.min() < freqs[0] or curves.max() > freqs[-1]:
        raise ValueError("prediction outside available spectrogram")
    if curves.shape[-1] != len(snr_db):
        raise ValueError("every prediction must cover every frame")
    hi = np.searchsorted(freqs, curves).clip(1, len(freqs) - 1)
    weight = (curves - freqs[hi - 1]) / (freqs[hi] - freqs[hi - 1])
    frames = np.arange(len(snr_db))
    return ((1 - weight) * snr_db[frames, hi - 1]
            + weight * snr_db[frames, hi]).mean(axis=-1)


def locked(first, second):
    """Fit clock from event one alone. Profile pitch separately in both events."""
    # Restrict the first fit so all three interval hypotheses have full support.
    allowed = np.flatnonzero(abs(OFFSETS) <= 1)
    anchor = allowed[first[allowed].max(axis=1).argmax()]
    # Two seconds is the difference between the two propagation delays here.
    rows = np.searchsorted(OFFSETS, OFFSETS[anchor] + np.array([-2, 0, 2]))
    early, fixed, late = second[rows].max(axis=1)
    return OFFSETS[anchor], first[anchor].max(), fixed, max(early, late), second.max()


def recording(case, seed):
    """Generate sound from travel time independently of the predictor."""
    if case not in CASES:
        raise ValueError("unknown scenario")
    rng = np.random.default_rng(seed)
    clock = rng.uniform(-.9, .9)
    pitches = rng.uniform(-1.8, 1.8, 2)
    t = np.arange(80 * RATE) / RATE - clock
    x = rng.normal(0, synthetic.noise_sigma(RATE, 12), len(t))
    for i, (cpa, speed, distance, pitch) in enumerate(EVENTS):
        if case == "noise" or (i and case == "first_only"):
            break
        u = t - (cpa + distance / 343)
        f0 = pitch + pitches[i]
        if case == "linear":
            slope = -f0 * speed**2 / (343 * distance)
            tone = np.sin(2 * np.pi * (f0 * u + .5 * slope * u**2))
        else:
            tone = synthetic.flyby(t, f0, speed, distance, cpa)
        mask = abs(u) < 16
        if case == "gaps":
            mask &= abs(u) >= 3
        x += tone * mask
    return x, clock


def compare(s, windows):
    """Compare both shapes with identical timing constraints and frames."""
    def fit(index):
        return locked(*(scores(s.freqs, s.snr_db[use], models[index])
                        for use, *models in windows))

    shift, first, fixed, wrong, free = fit(0)
    _, line_first, line_second, _, _ = fit(1)
    advantage = (first + fixed - line_first - line_second) / 2
    both_win = first > line_first and fixed > line_second and fixed > wrong
    return shift, fixed - wrong, free - fixed, advantage, both_win


def run(trials=64):
    # Fixed 20 s windows about predicted heard CPA, independent of injected clock.
    times = np.arange(.5, 79.51, .25)
    windows = []
    for event in EVENTS:
        centre = event[0] + event[2] / 343
        use = abs(times - centre) <= 10
        windows.append((use, templates(event, times[use]), linear_templates(event, times[use])))
    print("case        clock<=0.25s  locked wins  median margin dB  median free gain dB  pair beats linear  both + timing")
    for case in CASES:
        results = []
        for seed in range(trials):
            x, clock = recording(case, seed)
            s = compute_spectrogram(x, RATE, window_s=1, hop_s=.25, fmin=50, fmax=210)
            np.testing.assert_allclose(s.times, times)
            shift, margin, gain, advantage, both_win = compare(s, windows)
            results.append((abs(shift - clock), margin, gain, advantage, both_win))
        error, margin, gain, advantage, both_win = np.array(results).T
        timing = "n/a" if case == "noise" else f"{sum(error <= .25)}/{trials}"
        print(f"{case:12} {timing:>8} {sum(margin > 0):9}/{trials} "
              f"{np.median(margin):15.3f} {np.median(gain):20.3f} {sum(advantage > 0):11}/{trials} {int(both_win.sum()):12}/{trials}")


if __name__ == "__main__":
    run()
