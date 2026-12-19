"""Independent diagnostic of a pinned forward-only model on synthetic paths."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

from sonictrace.physics import Air, Trajectory, check_velocity, heard, polynomial
from scripts.measure_physics import PATHS, SPAN, window

BASE = "478af3e7edab7cab89c7209c0bc34dcf3567236d"
C = 343.0
F0 = 100.0
GROUND = np.zeros(3)


def arrival(path, te, air=Air(), observer=GROUND):
    return te + air.travel_time(path.position(te), observer)


def independent_emission(path, reception, air=Air(), observer=GROUND):
    """Bisection on the position-only arrival function; no velocity input."""
    t = np.asarray(reception, dtype=float)
    lo = np.full_like(t, path.start)
    hi = np.full_like(t, path.end)
    if np.any(t < arrival(path, lo, air, observer)) or np.any(t > arrival(path, hi, air, observer)):
        raise ValueError("outside arrival interval")
    for _ in range(55):
        mid = (lo + hi) / 2
        before = arrival(path, mid, air, observer) < t
        lo = np.where(before, mid, lo)
        hi = np.where(before, hi, mid)
    return (lo + hi) / 2


def phase_frequency(path, te, air=Air(), observer=GROUND, h=1e-4):
    """Differentiate the arrival time derived solely from source positions."""
    return F0 * (2 * h) / (arrival(path, te + h, air, observer) -
                           arrival(path, te - h, air, observer))


def check_clean():
    result = []
    for name, path in PATHS.items():
        for air in (Air(C), Air(340.3, -.0039)):
            t = window(path, air)
            independent = independent_emission(path, t, air)
            reported = heard(path, GROUND, t, F0, air)
            reference = phase_frequency(path, independent, air)
            result.append(dict(path=name, gradient=air.gradient,
                               max_emission_error_s=float(np.max(abs(independent-reported.t_emit))),
                               max_frequency_error_hz=float(np.max(abs(reference-reported.frequency)))))
    return result


def check_independent_interpolation():
    """Recreate 1 s, independent noise setup and check mathematical consistency."""
    rng = np.random.default_rng(0)
    result = []
    s = np.arange(SPAN[0], SPAN[1]+1, dtype=float)
    for name in ("braking descent", "turn"):
        true_path = PATHS[name]
        t = window(true_path)
        reference = heard(true_path, GROUND, t, F0).frequency
        x, v = true_path.position(s), true_path.velocity(s)
        noisy_positions = [x + rng.normal(0, 10, x.shape) for _ in range(20)]
        for trial, positions in enumerate(noisy_positions):
            position = CubicSpline(s, positions)
            velocity = CubicSpline(s, v + rng.normal(0, .5, v.shape))
            approx = Trajectory(position, velocity, s[0], s[-1])
            pred = heard(approx, GROUND, t, F0)
            te = independent_emission(approx, t)
            derived = phase_frequency(approx, te)
            result.append(dict(path=name, trial=trial,
                               max_frequency_error_vs_clean_hz=float(np.max(abs(pred.frequency-reference))),
                               max_phase_inconsistency_hz=float(np.max(abs(pred.frequency-derived))),
                               rms_phase_inconsistency_hz=float(np.sqrt(np.mean((pred.frequency-derived)**2))),
                               max_emission_error_s=float(np.max(abs(pred.t_emit-te))),
                               max_component_velocity_mismatch_m_s=check_velocity(approx, points=10001)))
    return result


def check_shadow():
    air = Air(340.3, -.0039)
    observer = np.array([0., 0., 600.])
    source = np.array([1000., 0., 500.])
    # Independent circle geometry: in a linear profile g<0, rays lie on
    # a circle centred at height R=c0/|g|. The short lower arc connecting
    # the points has its minimum at the circle's bottom or an endpoint.
    radius0 = air.c0 / abs(air.gradient)
    x0,z0 = observer[[0,2]]
    x1,z1 = source[[0,2]]
    center_x = (x1*x1-x0*x0+(z1-radius0)**2-(z0-radius0)**2)/(2*(x1-x0))
    ray_radius = np.hypot(x0-center_x, z0-radius0)
    min_z = radius0 - ray_radius if x0 <= center_x <= x1 else min(z0,z1)
    return dict(observer_m=observer.tolist(), source_m=source.tolist(),
                minimum_ray_height_m=float(min_z),
                expected_shadow=bool(min_z < 0),
                reported_shadow=bool(air.in_shadow(source, observer)))


def main():
    clean = check_clean()
    noisy = check_independent_interpolation()
    shadow = check_shadow()
    summary = {}
    for name in ("braking descent", "turn"):
        rows = [r for r in noisy if r["path"] == name]
        summary[name] = {k: float(np.median([r[k] for r in rows]))
                         for k in rows[0] if k not in ("path","trial")}
    result = dict(commit=BASE, clean=clean, sampled_paths=noisy,
                  medians=summary, elevated_observer_shadow=shadow)
    Path("audits/physics/results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(dict(clean=clean, medians=summary, elevated_observer_shadow=shadow),indent=2))


if __name__ == "__main__":
    main()
