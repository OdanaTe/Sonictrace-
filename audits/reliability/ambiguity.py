"""Counterexample for one receiver. No recordings, search or inverse fit."""
from pathlib import Path
import json
import numpy as np

from .study import C, CLOCK, CPA, GRID, RATE, parameters, pass_signal, predicted, tone


def compare_sources(index):
    """Construct an adjustable stationary emitter with the same received phase."""
    p, _ = parameters(index)
    d, v, f0 = p["close"], p["speed"], p["f0"]
    moving, _ = pass_signal(p, "close")
    # A fixed source at c/2 metres has a constant 0.5-second propagation delay.
    # Express its intrinsic phase using its own emission clock. Fold constant
    # propagation loss into the adjustable amplitude of the stationary source.
    delay = .5
    u = CLOCK - delay
    s = u + delay - CPA
    k = 1 - (v/C)**2
    root = np.sqrt((v*s/C)**2 + k*(d/C)**2)
    clock = CPA + (s - root) / k
    envelope = d / np.hypot(d, v*(clock-CPA))
    stationary = tone(p, f0*clock, envelope)
    pitch = f0 * (1 - (v/C)**2 * s / root) / k
    # Check the stationary oscillator against the forward solver independently.
    f_error = np.max(abs(pitch[(GRID*RATE).astype(int)] - predicted(p, "close")))
    diff = moving - stationary
    return dict(family=index, max_abs_sample_error=float(abs(diff).max()),
                rms_sample_error=float(np.sqrt(np.mean(diff**2))),
                max_fundamental_error_hz=float(f_error),
                stationary_min_hz=float(pitch.min()), stationary_max_hz=float(pitch.max()))


if __name__ == "__main__":
    rows = [compare_sources(i) for i in range(64)]
    out = Path("outputs/reliability")
    out.mkdir(parents=True, exist_ok=True)
    summary = {key: max(r[key] for r in rows) for key in
               ("max_abs_sample_error", "rms_sample_error", "max_fundamental_error_hz")}
    print(summary)
    (out / "ambiguity.json").write_text(json.dumps(summary, indent=2)+"\n")
