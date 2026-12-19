"""Find tonal traces: spectral peaks that persist and move smoothly.

A trace is a *candidate*. Its ``shape`` describes geometry only: "falling" means
the pitch went down, not that an aircraft was present.
"""

from bisect import bisect_right
from dataclasses import dataclass, field

import numpy as np
from scipy.signal import find_peaks
from scipy.stats import spearmanr


def implied_speed(start_hz, end_hz, c=343.0):
    """Speed (m/s) of a complete straight pass with this pitch change.

    A source at speed v falls from f0 c/(c - v) to f0 c/(c + v), so
    v = c (start - end) / (start + end). A trace that covers only part of a pass
    gives too low a value. It is arithmetic on the trace, not proof of motion.
    """
    return c * (start_hz - end_hz) / (start_hz + end_hz)


@dataclass
class TraceSettings:
    peak_snr_db: float = 8.0      # a cell must beat this to count as a peak
    min_duration_s: float = 10.0  # overlapped frames make noise blobs last ~2 s
    min_fill: float = 0.6         # share of frames with a peak
    max_gap_s: float = 1.5        # silence allowed before a trace ends
    gate_hz: float = 1.0          # allowed miss from the predicted frequency
    predict_s: float = 2.5        # history used to predict the next frequency


@dataclass
class Trace:
    times: np.ndarray
    freqs: np.ndarray
    snr_db: np.ndarray
    fill: float
    shape: str = field(init=False)
    start_hz: float = field(init=False)
    end_hz: float = field(init=False)

    def __post_init__(self):
        k = max(1, len(self.freqs) // 7)
        self.start_hz = float(np.median(self.freqs[:k]))
        self.end_hz = float(np.median(self.freqs[-k:]))
        self.shape = _shape(self.times, self.freqs, self.start_hz, self.end_hz)

    @property
    def duration_s(self):
        return float(self.times[-1] - self.times[0])

    @property
    def steepest(self):
        """(time, slope in Hz/s) where the pitch falls fastest over ~2.5 s."""
        half = 1.25
        best = (float(self.times[0]), 0.0)
        # Finder-produced timestamps are nondecreasing. Search just the
        # local window instead of allocating a full-length mask for each point.
        # Expand the binary-search bounds by one representable float, then
        # reapply the exact original predicate for boundary roundoff.
        if np.all(np.diff(self.times) >= 0):
            left = np.searchsorted(self.times, np.nextafter(self.times - half, -np.inf))
            right = np.searchsorted(self.times, np.nextafter(self.times + half, np.inf), side="right")
            for t, lo, hi in zip(self.times, left, right):
                times = self.times[lo:hi]
                freqs = self.freqs[lo:hi]
                sel = np.abs(times - t) <= half
                if sel.sum() >= 5:
                    slope = np.polyfit(times[sel] - t, freqs[sel], 1)[0]
                    if slope < best[1]:
                        best = (float(t), float(slope))
        else:
            # Preserve the historical behavior for callers that construct
            # Trace objects manually with non-monotonic timestamps.
            for t in self.times:
                sel = np.abs(self.times - t) <= half
                if sel.sum() >= 5:
                    slope = np.polyfit(self.times[sel] - t, self.freqs[sel], 1)[0]
                    if slope < best[1]:
                        best = (float(t), float(slope))
        return best

    def summary(self):
        t, slope = self.steepest
        return {
            "status": "candidate",
            "shape": self.shape,
            "start_s": round(float(self.times[0]), 3),
            "end_s": round(float(self.times[-1]), 3),
            "duration_s": round(self.duration_s, 3),
            "start_hz": round(self.start_hz, 3),
            "end_hz": round(self.end_hz, 3),
            "implied_speed_m_s": round(implied_speed(self.start_hz, self.end_hz), 1),
            "median_snr_db": round(float(np.median(self.snr_db)), 2),
            "peak_snr_db": round(float(self.snr_db.max()), 2),
            "fill": round(self.fill, 3),
            "steepest_fall_s": round(t, 3),
            "steepest_fall_hz_per_s": round(slope, 3),
        }


def _shape(t, f, start, end):
    spread = np.subtract(*np.percentile(f, [95, 5]))
    limit = max(1.0, 0.01 * float(np.median(f)))
    if spread < limit:
        return "stationary"
    rho = spearmanr(t, f).statistic
    if start - end >= limit and rho < -0.8:
        return "falling"
    if end - start >= limit and rho > 0.8:
        return "rising"
    return "irregular"


def _frame_peaks(snr, freqs, threshold, spacing):
    """Peak frequencies and SNRs of one frame, refined by a parabola in dB."""
    idx, _ = find_peaks(snr, height=threshold, distance=spacing)
    if idx.size == 0:
        return idx.astype(float), idx.astype(float)
    a, b, c = snr[idx - 1], snr[idx], snr[idx + 1]
    curve = a - 2 * b + c
    shift = np.where(curve < 0, 0.5 * (a - c) / np.where(curve < 0, curve, -1), 0)
    return freqs[idx] + shift * (freqs[1] - freqs[0]), b.astype(float)


def _predict(track, t, history_s):
    """Extrapolate a track to time ``t`` with a line through its recent points."""
    # Active track timestamps are appended chronologically. Find the recent
    # history in the list before allocating arrays, independent of track age.
    start = bisect_right(track["t"], track["t"][-1] - history_s)
    times = np.asarray(track["t"][start:])
    freqs = np.asarray(track["f"][start:])
    if times.size < 5 or times[-1] - times[0] < 0.5 * history_s:
        return freqs[-1]
    slope, level = np.polyfit(times - t, freqs, 1)
    return level


def find_traces(spec, settings=None):
    """Return candidate :class:`Trace` objects, longest first."""
    s = settings or TraceSettings()
    df = spec.freqs[1] - spec.freqs[0]
    spacing = max(1, int(round(2 / spec.window_s / df)))  # Hann half-width
    active, done = [], []

    for t, frame in zip(spec.times, spec.snr_db):
        peaks, levels = _frame_peaks(frame, spec.freqs, s.peak_snr_db, spacing)
        pairs = []
        for i, track in enumerate(active):
            if peaks.size:
                # A wobbling tone turns before its slope predicts, so being
                # close to the last frequency counts as well as the forecast.
                miss = np.minimum(
                    np.abs(peaks - _predict(track, t, s.predict_s)),
                    np.abs(peaks - track["f"][-1]))
                # A track that has lost its tone must not outbid the track
                # that is still following this one.
                stale = (t - track["t"][-1] - spec.hop_s) / s.max_gap_s
                pairs += [(miss[j] / s.gate_hz + stale, -len(track["t"]), i, j)
                          for j in np.flatnonzero(miss <= s.gate_hz)]
        used_tracks, used_peaks = set(), set()
        for _, _, i, j in sorted(pairs):  # best match first, one-to-one
            if i in used_tracks or j in used_peaks:
                continue
            used_tracks.add(i)
            used_peaks.add(j)
            active[i]["t"].append(t)
            active[i]["f"].append(peaks[j])
            active[i]["s"].append(levels[j])
        still = []
        for track in active:
            (still if t - track["t"][-1] <= s.max_gap_s else done).append(track)
        active = still + [{"t": [t], "f": [peaks[j]], "s": [levels[j]]}
                          for j in range(peaks.size) if j not in used_peaks]

    out = []
    for track in done + active:
        length = track["t"][-1] - track["t"][0]
        fill = len(track["t"]) / (round(length / spec.hop_s) + 1)
        if length >= s.min_duration_s and fill >= s.min_fill:
            out.append(Trace(np.array(track["t"]), np.array(track["f"]),
                             np.array(track["s"]), fill))
    return sorted(out, key=lambda tr: -tr.duration_s)
