"""Numerical errors and sensitivities quoted in docs/PHYSICS.md.

Run from the repository root:  python -m scripts.measure_physics
Everything here is a MODEL calculation on synthetic paths. No audio is used.
"""

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import least_squares

from sonictrace.physics import (Air, Trajectory, closest_approach, emission_time,
                                fit_track, from_samples, heard, polynomial,
                                sound_speed)

F0 = 100.0
GROUND = np.zeros(3)
SPAN = (-90, 90)
UNIFORM = Air(343.0)


def turn(t):
    return 0.015 * t


PATHS = {
    "level": polynomial([[0, 900, 1000], [70, 0, 0]], *SPAN),
    "climb": polynomial([[0, 900, 1000], [70, 0, 8]], *SPAN),
    "braking descent": polynomial([[0, 3000, 1200], [100, 0, -5], [-0.25, 0, 0]], *SPAN),
    "turn": Trajectory(
        lambda t: np.stack([5000 * np.sin(turn(t)), 5000 * np.cos(turn(t)) - 3500,
                            0 * t + 1000], axis=-1),
        lambda t: np.stack([75 * np.cos(turn(t)), -75 * np.sin(turn(t)), 0 * t], axis=-1),
        *SPAN),
}


def window(path, air=UNIFORM):
    """Times from 40 s before to 40 s after the heard closest approach."""
    return closest_approach(path, GROUND, air).t_heard + np.linspace(-40, 40, 801)


def best_match(t, target, model):
    """Largest difference left after the best time shift and f0 scale.

    These are the two quantities a recording leaves free, so this is the part of
    an error that cannot be hidden by them. ``model(t)`` is a frequency curve.
    """
    fit = least_squares(lambda p: p[1] * model(t - p[0]) - target, [0.0, 1.0],
                        x_scale=[1.0, 0.01])
    return np.abs(fit.fun).max(), fit.x[0]


def accuracy():
    print("1. Numerical error (uniform and standard layered air)")
    for name, path in PATHS.items():
        worst_time = worst_freq = 0
        for air in (UNIFORM, Air(340.3, -0.0039)):
            t = window(path, air)
            te = emission_time(path, GROUND, t, air)
            worst_time = max(worst_time, np.abs(
                te + air.travel_time(path.position(te), GROUND) - t).max())
            emit = np.arange(SPAN[0] * F0, SPAN[1] * F0 + 1) / F0
            arrive = emit + air.travel_time(path.position(emit), GROUND)
            mid = (arrive[1:] + arrive[:-1]) / 2
            worst_freq = max(worst_freq, np.abs(
                heard(path, GROUND, mid, F0, air).frequency - 1 / np.diff(arrive)).max())
        print(f"   {name:<16} time {worst_time:.1e} s   "
              f"frequency vs crest counting {worst_freq:.1e} Hz")


def shortcuts():
    print("\n2. Error of shortcuts, and where the steepest fall is")
    for name, path in PATHS.items():
        t, cpa = window(path), closest_approach(path, GROUND)
        true = heard(path, GROUND, t, F0).frequency

        def naive(when):
            x, v = path.position(when), path.velocity(when)
            return F0 / (1 + np.sum(x * v, axis=-1) / np.linalg.norm(x, axis=-1) / 343)

        fine = np.linspace(cpa.t_emit - 30, cpa.t_heard + 20, 20001)
        curve = heard(path, GROUND, fine, F0).frequency
        steep = fine[np.nanargmin(np.gradient(curve, fine))]
        shifted = np.abs(naive(t - cpa.t_heard + cpa.t_emit) - true).max()
        refit, _ = best_match(t, true, naive)
        print(f"   {name:<16} reception time {np.abs(naive(t) - true).max():5.2f} Hz, "
              f"shifted by d/c {shifted:5.2f} Hz, best shift and f0 {refit:5.2f} Hz; "
              f"steepest fall {steep - cpa.t_emit:+.2f} s from undelayed closest "
              f"approach (delay {cpa.t_heard - cpa.t_emit:.2f} s)")


def sound_speed_sensitivity():
    print("\n3. Wrong temperature by 10 C (true 15 C, assumed 25 C), same path")
    true_air, wrong_air = Air(float(sound_speed(15))), Air(float(sound_speed(25)))
    ratio = wrong_air.c0 / true_air.c0
    print(f"   c = {true_air.c0:.1f} vs {wrong_air.c0:.1f} m/s; fitted speed and "
          f"distance both change by {ratio - 1:+.2%} with no change in the curve")
    for name, path in PATHS.items():
        t = window(path, true_air)
        a = heard(path, GROUND, t, F0, true_air)
        b = heard(path, GROUND, t, F0, wrong_air)
        left, _ = best_match(t, a.frequency,
                             lambda s: heard(path, GROUND, s, F0, wrong_air).frequency)
        delay = closest_approach(path, GROUND, wrong_air).t_heard \
            - closest_approach(path, GROUND, true_air).t_heard
        print(f"   {name:<16} curve changes by up to "
              f"{np.abs(a.frequency - b.frequency).max():.2f} Hz, {left:.2f} Hz after "
              f"best shift and f0; heard closest approach moves {delay:+.3f} s")


def layered_air():
    print("\n4. Cooling with height (-6.5 K/km) against uniform air")
    layered = Air(float(sound_speed(15)), -0.0039)
    for label, path in (
        ("level, 1 km", PATHS["level"]),
        ("level, 5 km", polynomial([[0, 3400, 5000], [137, 0, 0]], *SPAN)),
        ("climb 8 m/s", PATHS["climb"]),
        ("braking descent", PATHS["braking descent"]),
    ):
        t = window(path, layered)
        true = heard(path, GROUND, t, F0, layered)
        cpa = closest_approach(path, GROUND, layered)
        mean = Air(cpa.distance / (cpa.t_heard - cpa.t_emit))
        row = []
        for air in (Air(layered.c0), mean):
            other = heard(path, GROUND, t, F0, air).frequency
            left, _ = best_match(t, true.frequency,
                                 lambda s: heard(path, GROUND, s, F0, air).frequency)
            row.append(f"{np.abs(other - true.frequency).max():.2f} Hz ({left:.2f})")
        print(f"   {label:<16} ground value {row[0]}, path mean {mean.c0:.1f} m/s "
              f"{row[1]}; shadowed samples {int(true.in_shadow.sum())}/{t.size}")


def phase_gap(position, velocity, t, te):
    """Largest phase disagreement (cycles) between two routes to the same sound.

    Route A: f0 x (change in emission time), which uses positions only.
    Route B: the integral over time of f0 c / (c + v_r), which uses velocity.
    Route B is written out here instead of calling heard().
    """
    x, v = position(te), velocity(te)
    f = F0 * 343 / (343 + np.sum(x * v, axis=-1) / np.linalg.norm(x, axis=-1))
    integral = np.concatenate([[0], np.cumsum((f[1:] + f[:-1]) / 2 * np.diff(t))])
    return np.abs(F0 * (te - te[0]) - integral).max(), f


def emission_by_bisection(position, start, end, t):
    """Emission times from positions alone, independent of sonictrace.physics."""
    low, high = np.full_like(t, start), np.full_like(t, end)
    for _ in range(60):
        mid = (low + high) / 2
        early = mid + np.linalg.norm(position(mid), axis=-1) / 343 < t
        low, high = np.where(early, mid, low), np.where(early, high, mid)
    return (low + high) / 2


def straight_lines(s, x):
    def velocity(t):
        i = np.clip(np.searchsorted(s, t, side="right") - 1, 0, s.size - 2)
        return (x[i + 1] - x[i]) / (s[i + 1] - s[i])[:, None]
    return Trajectory(
        lambda t: np.stack([np.interp(t, s, x[:, k]) for k in range(3)], axis=-1),
        velocity, s[0], s[-1])


def sampling():
    """Compare ways to build a path from noisy samples.

    Rule set before the first run. The fitted track replaces the old shortcut
    (position and velocity interpolated separately) only if, for both paths and
    every sample spacing,
      1. its two phase routes agree within 0.01 cycle, and
      2. its frequency error against the true path is below that of a spline
         through the noisy positions.
    Its error is also reported beside the shortcut's, whichever is smaller.
    Noise: 10 m in position, 0.5 m/s in velocity, independent. 20 trials.
    Knots every 20 s, chosen before seeing results.
    """
    print("\n5. Paths from samples: median over 20 trials of the largest error "
          "within 40 s\n   of the heard closest approach (80 s in all)")
    passed = True
    for name in ("braking descent", "turn"):
        path = PATHS[name]
        mid = closest_approach(path, GROUND).t_heard
        t = np.linspace(mid - 40, mid + 40, 16001)
        te_true = emission_by_bisection(path.position, *SPAN, t)
        _, f_true = phase_gap(path.position, path.velocity, t, te_true)
        print(f"   {name}")
        for step in (1, 5, 10, 20):
            rng = np.random.default_rng([step, len(name)])
            s = np.unique(np.append(np.arange(SPAN[0], SPAN[1], step), SPAN[1])).astype(float)
            x, v = path.position(s), path.velocity(s)
            rows = {}
            for _ in range(20):
                nx, nv = x + rng.normal(0, 10, x.shape), v + rng.normal(0, 0.5, v.shape)
                fit = fit_track(s, nx, nv, 10, 0.5, 20)
                spline = from_samples(s, nx)
                for label, p, q in (
                    ("spline through positions", spline.position, spline.velocity),
                    ("old shortcut", CubicSpline(s, nx), CubicSpline(s, nv)),
                    ("fitted track", fit.path.position, fit.path.velocity),
                ):
                    te = emission_by_bisection(p, *SPAN, t)
                    gap, f = phase_gap(p, q, t, te)
                    if label == "fitted track":
                        own = heard(fit.path, GROUND, t, F0)
                        gap = max(gap, F0 * np.abs(own.t_emit - te).max(),
                                  np.abs(own.frequency - f).max())
                    rows.setdefault(label, []).append(
                        (np.abs(f - f_true).max(), np.abs(te - te_true).max() * 1e3, gap,
                         fit.position_misfit, fit.velocity_misfit))
            clean = [np.abs(heard(made, GROUND, t, F0).frequency - f_true).max()
                     for made in (straight_lines(s, x), from_samples(s, x))]
            print(f"      every {step:>2} s, no noise: straight lines {clean[0]:.2g} Hz, "
                  f"spline {clean[1]:.2g} Hz")
            for label, values in rows.items():
                f_err, t_err, gap, m_x, m_v = np.median(values, axis=0)
                extra = f", misfits {m_x:.2f} {m_v:.2f}" if label == "fitted track" else ""
                print(f"         {label:<25} {f_err:6.2f} Hz, timing {t_err:5.1f} ms, "
                      f"phase gap {np.max(np.array(values)[:, 2]):.2g} cycles{extra}")
            ok = (np.max(np.array(rows["fitted track"])[:, 2]) < 0.01
                  and np.median(np.array(rows["fitted track"])[:, 0])
                  < np.median(np.array(rows["spline through positions"])[:, 0]))
            passed &= bool(ok)
    print(f"   Rule met in every case: {passed}")

    path, t = PATHS["braking descent"], window(PATHS["braking descent"])
    true = heard(path, GROUND, t, F0).frequency
    s = np.arange(SPAN[0], SPAN[1] + 1.0)
    print("   Knot spacing matters (braking descent and a 12 s weave, samples every 1 s)")
    weave = Trajectory(
        lambda q: path.position(q) + np.stack([0 * q, 40 * np.sin(q / 2), 0 * q], axis=-1),
        lambda q: path.velocity(q) + np.stack([0 * q, 20 * np.cos(q / 2), 0 * q], axis=-1),
        *SPAN)
    weave_true = heard(weave, GROUND, t, F0).frequency
    for spacing in (5, 20, 60):
        cells = []
        for target, reference in ((path, true), (weave, weave_true)):
            runs = []
            for k in range(20):
                rng = np.random.default_rng([spacing, k])
                fit = fit_track(s, target.position(s) + rng.normal(0, 10, (s.size, 3)),
                                target.velocity(s) + rng.normal(0, 0.5, (s.size, 3)),
                                10, 0.5, spacing)
                runs.append((np.abs(heard(fit.path, GROUND, t, F0).frequency
                                    - reference).max(), fit.position_misfit,
                             fit.velocity_misfit))
            e, m_x, m_v = np.median(runs, axis=0)
            cells.append(f"{e:.2f} Hz (misfits {m_x:.2f}, {m_v:.2f})")
        print(f"      knots every {spacing:>2} s: smooth {cells[0]}, weaving {cells[1]}")


def ambiguity():
    """Range follows from a curve only up to an unknown constant."""
    print("\n6. Inverting a noise-free curve without assuming a path shape")
    path = PATHS["braking descent"]
    t = np.linspace(*window(path)[[0, -1]], 80001)
    got = heard(path, GROUND, t, F0)
    steps = (got.frequency[1:] + got.frequency[:-1]) / 2 * np.diff(t) / F0
    te = np.concatenate([[0], np.cumsum(steps)])  # dt_e = (f/f0) dt, start unknown
    offset = 343 * (t - te) - got.distance
    print(f"   exact f0: range minus truth is constant to {np.ptp(offset):.2g} m, "
          "but that constant cannot be recovered from the curve")
    te = te / 1.01
    offset = 343 * (t - te) - got.distance
    print(f"   f0 too high by 1%: range error drifts by {np.ptp(offset):.0f} m over "
          f"{t[-1] - t[0]:.0f} s")


if __name__ == "__main__":
    accuracy()
    shortcuts()
    sound_speed_sensitivity()
    layered_air()
    sampling()
    ambiguity()
