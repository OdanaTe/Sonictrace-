"""Post-run Beech diagnostic. Inspect intervening peaks at the two known gaps."""
import json

import numpy as np

from sonictrace.audio import load_wav
from sonictrace.spectrogram import compute_spectrogram
from sonictrace.traces import TraceSettings, _frame_peaks, find_traces
from .field import guides
from .run import OUT, HOPS, digest


def inspect(spec, start, values, gap):
    spacing = max(1, round(2/spec.window_s/(spec.freqs[1]-spec.freqs[0])))
    threshold = TraceSettings().peak_snr_db
    frames = []
    for i in np.flatnonzero(abs(spec.times-gap) <= .5):
        t = spec.times[i]
        guide = np.interp(t, start+np.arange(21)/2, values)
        peaks, _ = _frame_peaks(spec.snr_db[i], spec.freqs, threshold, spacing)
        frames.append(dict(t=t, guide_hz=float(guide),
                           nearby_hz=[round(float(f), 4) for f in peaks if abs(f-guide) < 1.5]))
    return frames


def main():
    row, = [r for r in json.loads((OUT/"field.json").read_text())["rows"]
            if r["set"] == "development"]
    x, rate = load_wav(OUT/(row["name"]+".wav"))
    if digest(x) != row["pcm_sha256"]:
        raise ValueError("Wrong Portland samples")
    data = []
    for hop in HOPS:
        spec = compute_spectrogram(x, rate, window_s=1, hop_s=hop)
        traces = find_traces(spec)
        onset = {i: [[float(t), round(float(f), 4)] for t, f in zip(tr.times, tr.freqs)
                     if 440 <= t <= 441.5]
                 for i, tr in enumerate(traces) if tr.shape == "falling"}
        print("Lower-band onset", onset)
        for name, guide in guides(row["file"]).items():
            gap = {"lower": 441, "upper": 445.5}[name]
            frames = inspect(spec, *guide, gap)
            data.append(dict(hop_ms=hop*1000, band=name, frames=frames))
            if name == "lower":
                data[-1]["fall_points_at_onset"] = onset
    (OUT/"gaps.json").write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
