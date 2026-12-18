import json

import numpy as np
import pytest

from sonictrace import SonicTraceError
from sonictrace.cli import main
from sonictrace.spectrogram import compute_spectrogram
from sonictrace.synthetic import (emission_time, flyby, noise_sigma,
                                  received_frequency)
from sonictrace.traces import find_traces

RATE = 2000


def noise(seconds, sigma=1.0, seed=0):
    return np.random.default_rng(seed).normal(0, sigma, int(seconds * RATE))


# --- synthetic reference -------------------------------------------------

def test_emission_time_satisfies_travel_time_equation():
    t = np.linspace(-60, 60, 241)
    te = emission_time(t, speed=70, distance=1200, t_cpa=5)
    r = np.hypot(1200, 70 * (te - 5))
    assert np.allclose(te + r / 343, t, atol=1e-9)
    assert np.all(te < t)


def test_delay_alone_reproduces_emission_time_doppler():
    """f = f0 c / (c + v_r) holds with v_r at emission time, not reception time."""
    t = np.linspace(-40, 40, 161)
    f0, v, d, c = 100.0, 70.0, 1200.0, 343.0
    heard = received_frequency(t, f0, v, d)

    def doppler(when):
        radial = v**2 * when / np.hypot(d, v * when)  # positive = receding
        return f0 * c / (c + radial)

    assert np.allclose(heard, doppler(emission_time(t, v, d)), atol=1e-4)
    # Sliding the curve by the fixed delay at closest approach is measurably
    # wrong: about 0.94 Hz here, against a tracking error of roughly 0.05 Hz.
    assert np.abs(heard - doppler(t - d / c)).max() > 0.5


# --- spectrogram ---------------------------------------------------------

def test_noise_floor_is_calibrated():
    spec = compute_spectrogram(noise(300), RATE)
    mean_ratio = np.mean(10 ** (spec.snr_db[:, 100:-100] / 10))
    assert mean_ratio == pytest.approx(1.0, abs=0.08)


def test_times_are_window_centres():
    x = noise(20, 1e-4)
    x[10 * RATE] += 100  # a click at 10 s
    spec = compute_spectrogram(x, RATE)
    loudest = spec.times[np.argmax(spec.power.sum(axis=1))]
    assert loudest == pytest.approx(10.0, abs=0.13)


def test_digital_silence_yields_nothing():
    spec = compute_spectrogram(np.zeros(30 * RATE), RATE)
    assert np.all(spec.snr_db == -30) and find_traces(spec) == []


def test_spectrogram_errors():
    with pytest.raises(SonicTraceError, match="shorter than"):
        compute_spectrogram(np.zeros(100), RATE)
    with pytest.raises(SonicTraceError, match="too high"):
        compute_spectrogram(np.zeros(10 * RATE), RATE, fmax=990)


# --- traces --------------------------------------------------------------

def test_steady_tone_is_stationary_and_accurate():
    t = np.arange(60 * RATE) / RATE
    x = np.sin(2 * np.pi * 120.37 * t) + noise(60, noise_sigma(RATE, 18))
    trace, = find_traces(compute_spectrogram(x, RATE))
    assert trace.shape == "stationary"
    assert np.median(trace.freqs) == pytest.approx(120.37, abs=0.03)
    assert trace.duration_s > 55


def test_flyby_trace_follows_known_curve():
    args = dict(f0=100, speed=70, distance=1500, t_cpa=60)
    t = np.arange(120 * RATE) / RATE
    x = flyby(t, **args) + noise(120, noise_sigma(RATE, 18))
    trace = find_traces(compute_spectrogram(x, RATE))[0]
    assert trace.shape == "falling"
    error = trace.freqs - received_frequency(trace.times, **args)
    assert np.sqrt(np.mean(error**2)) < 0.2
    truth = np.gradient(received_frequency(t[::100], **args), t[::100])
    assert trace.steepest[0] == pytest.approx(t[::100][truth.argmin()], abs=3)


def test_noise_gives_no_traces():
    assert find_traces(compute_spectrogram(noise(600), RATE)) == []


def test_traces_may_start_late_and_end_early():
    t = np.arange(60 * RATE) / RATE
    x = np.sin(2 * np.pi * 200 * t) * ((t > 20) & (t < 40))
    trace, = find_traces(compute_spectrogram(x + noise(60, 0.3), RATE))
    assert trace.times[0] == pytest.approx(20, abs=1.1)
    assert trace.times[-1] == pytest.approx(40, abs=1.1)


# --- end to end ----------------------------------------------------------

def test_demo_is_complete_and_reproducible(tmp_path, capsys):
    for name in "ab":
        assert main(["demo", "--out", str(tmp_path / name)]) == 0
        for file in ("audio.wav", "report.json", "traces.csv", "overview.png",
                     "falling.png"):
            assert (tmp_path / name / file).stat().st_size > 0
    a, b = [(tmp_path / n / "report.json").read_text() for n in "ab"]
    assert a == b
    report = json.loads(a)
    assert {t["status"] for t in report["traces"]} == {"candidate"}
    assert "falling" in {t["shape"] for t in report["traces"]}


def test_cli_reports_errors_without_traceback(tmp_path, capsys):
    assert main(["analyze", "nope.mp4", "--out", str(tmp_path)]) == 2
    assert "error: Input file not found" in capsys.readouterr().err
