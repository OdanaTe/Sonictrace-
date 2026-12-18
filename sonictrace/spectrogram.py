"""Narrow-band spectrogram expressed as signal-to-noise ratio (SNR)."""

from dataclasses import dataclass

import numpy as np

from . import SonicTraceError


@dataclass
class Spectrogram:
    times: np.ndarray   # s, centre of each analysis window
    freqs: np.ndarray   # Hz
    power: np.ndarray   # (time, frequency), linear, arbitrary units
    snr_db: np.ndarray  # (time, frequency), relative to the local noise floor
    window_s: float
    hop_s: float


def _noise_floor(power, freqs, width_hz):
    """Mean noise power per cell, from a running median across frequency.

    A median ignores a narrow tone inside the window. For Gaussian noise the
    cell power is exponentially distributed, whose median is ln(2) x its mean,
    hence the division. It is estimated frame by frame, so a broadband gust
    raises the floor rather than appearing as signal.
    """
    centres = np.arange(freqs[0], freqs[-1] + width_hz / 6, width_hz / 6)
    floor = np.empty((power.shape[0], centres.size), dtype=np.float32)
    for i, fc in enumerate(centres):
        lo, hi = np.searchsorted(freqs, [fc - width_hz / 2, fc + width_hz / 2])
        floor[:, i] = np.median(power[:, lo:hi], axis=1)
    pos = np.clip((freqs - centres[0]) / (centres[1] - centres[0]),
                  0, centres.size - 1.000001)
    i = pos.astype(int)
    w = (pos - i).astype(np.float32)
    return (floor[:, i] * (1 - w) + floor[:, i + 1] * w) / np.log(2)


def compute_spectrogram(x, rate, window_s=2.0, hop_s=0.25, fmin=20.0,
                        fmax=500.0, pad=4, floor_width_hz=15.0):
    """Hann-window spectrogram of the ``fmin``-``fmax`` band.

    A longer window separates tones better but blurs one whose pitch is moving:
    the best length is about 1/sqrt(|df/dt|). Two seconds suits slopes around
    0.25 Hz/s, typical of distant aircraft; close ones want a shorter window.
    Zero padding only interpolates the display; it adds no resolution.
    """
    if not 0 <= fmin < fmax:
        raise SonicTraceError("Need 0 <= fmin < fmax.")
    if fmax > 0.45 * rate:
        raise SonicTraceError(
            f"fmax={fmax:g} Hz is too high for {rate} Hz audio; use at most "
            f"{0.45 * rate:g} Hz or raise --rate."
        )
    if fmax - fmin < floor_width_hz:
        raise SonicTraceError(f"The band must be at least {floor_width_hz:g} Hz wide.")
    n = int(round(window_s * rate))
    hop = int(round(hop_s * rate))
    if n < 16 or hop < 1:
        raise SonicTraceError("Window or hop is too short for this sample rate.")
    if len(x) < n:
        raise SonicTraceError(
            f"Recording is {len(x) / rate:.1f} s long, shorter than the "
            f"{window_s:g} s analysis window."
        )
    nfft = 2 ** int(np.ceil(np.log2(n * pad)))
    all_freqs = np.fft.rfftfreq(nfft, 1 / rate)
    band = (all_freqs >= fmin) & (all_freqs <= fmax)
    window = np.hanning(n).astype(np.float32)

    starts = np.arange(0, len(x) - n + 1, hop)
    frames = np.lib.stride_tricks.sliding_window_view(x, n)
    power = np.empty((starts.size, band.sum()), dtype=np.float32)
    for a in range(0, starts.size, 256):  # blocks keep memory use modest
        block = frames[starts[a:a + 256]]
        block = block - block.mean(axis=1, keepdims=True)
        power[a:a + 256] = np.abs(np.fft.rfft(block * window, nfft)[:, band]) ** 2

    freqs = all_freqs[band]
    floor = _noise_floor(power, freqs, floor_width_hz)
    snr_db = np.full_like(power, -30.0)  # digital silence stays at -30 dB
    ok = floor > 0
    snr_db[ok] = 10 * np.log10(np.maximum(power[ok] / floor[ok], 1e-3))
    return Spectrogram((starts + n / 2) / rate, freqs, power, snr_db,
                       n / rate, hop / rate)
