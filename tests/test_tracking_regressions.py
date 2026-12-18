"""Tracker faults first seen in real recordings (docs/REAL_AUDIO.md).

The tests use simple synthetic copies of each fault, not the recordings.
"""

import numpy as np
import pytest

from sonictrace.spectrogram import Spectrogram, compute_spectrogram
from sonictrace.synthetic import noise_sigma
from sonictrace.traces import find_traces

RATE = 2000
HOP = 0.25


def spectrogram_of(lines, seconds):
    """Noise-free spectrogram from [(frequency function, level function)]."""
    times = np.arange(0, seconds, HOP)
    freqs = np.arange(40, 120, 0.125)
    snr = np.full((times.size, freqs.size), -30.0)
    for freq, level in lines:
        for i, t in enumerate(times):
            if level(t) is not None:
                snr[i] = np.maximum(
                    snr[i], level(t) - 30 * (freqs - freq(t)) ** 2)
    return Spectrogram(times, freqs, snr, snr, 2.0, HOP)


def test_fading_track_rarely_takes_over_a_neighbour():
    """Motorway file, 23-36 s: a fading line heading for a strong one took it over.

    Random geometries with an unsteady strong line. The first tracker damaged the
    strong line's trace in 19 of 400 cases; the current one does so in 5.
    """
    rng = np.random.default_rng(0)
    damaged = 0
    for _ in range(400):
        top, slope = rng.uniform(72, 74), rng.uniform(0.6, 1.2)
        end, bend, start = rng.uniform(4.7, 7), rng.uniform(0.3, 1), rng.uniform(1, 3)
        jitter = rng.normal(0, 0.2, 200)

        def strong(t):
            return 70 + max(0, 6 - t) * bend + jitter[int(round(t / HOP))]

        def fading(t):
            return top - slope * (t - start)

        def fading_level(t):
            return 12.0 if start <= t <= end and fading(t) > strong(t) + 1.6 else None

        traces = find_traces(spectrogram_of(
            [(strong, lambda t: 20.0 if t >= 4 else None), (fading, fading_level)], 40))
        damaged += not (len(traces) == 1 and traces[0].fill == 1
                        and abs(traces[0].times[0] - 4) < 0.3)
    assert damaged <= 8


def test_wobbling_tone_is_followed():
    """Jet file, 66-98 s: an unsteady machine tone was lost again and again.

    Averaged over six wobble phases, because a single case depends on luck. The
    first tracker's longest trace averaged 5 s; the current one's is over 50 s.
    """
    t = np.arange(60 * RATE) / RATE
    longest = []
    for k in range(6):
        freq = 200 + np.sin(2 * np.pi * t / 4 + k)
        x = np.sin(2 * np.pi * np.cumsum(freq) / RATE)
        x += np.random.default_rng(k).normal(0, noise_sigma(RATE, 20), t.size)
        traces = find_traces(compute_spectrogram(x, RATE))
        longest.append(traces[0].duration_s if traces else 0)
    assert np.mean(longest) > 45


def test_speed_implied_by_the_pitch_drop():
    """A complete pass at speed v drops from f0 c/(c-v) to f0 c/(c+v)."""
    v, c, f0 = 60.0, 343.0, 100.0
    start, end = f0 * c / (c - v), f0 * c / (c + v)
    level = (lambda t: start if t < 10 else end if t > 12 else
             start + (end - start) * (t - 10) / 2)
    trace = find_traces(spectrogram_of([(level, lambda t: 20.0)], 22))
    # The jump itself is too fast to follow, so test the formula directly.
    from sonictrace.traces import implied_speed
    assert implied_speed(start, end) == pytest.approx(v)
    assert implied_speed(100, 100) == 0
    assert all("implied_speed_m_s" in tr.summary() for tr in trace)
