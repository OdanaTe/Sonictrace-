"""Numerical errors and sensitivities quoted in docs/PHYSICS.md.

Run from the repository root:  python -m scripts.measure_physics
Everything here is a MODEL calculation on synthetic paths. No audio is used.
"""

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import least_squares

from sonictrace.physics import (Air, Trajectory, closest_approach, emission_time,
                                from_samples, heard, polynomial, sound_speed)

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


def sampling():
    print("\n5. Error from sampled paths (worst case over the pass, braking descent "
          "and turn)")
    rng = np.random.default_rng(0)

    def straight_lines(s, x):
        def velocity(t):
            i = np.clip(np.searchsorted(s, t, side="right") - 1, 0, s.size - 2)
            return (x[i + 1] - x[i]) / (s[i + 1] - s[i])[:, None]
        return Trajectory(
            lambda t: np.stack([np.interp(t, s, x[:, k]) for k in range(3)], axis=-1),
            velocity, s[0], s[-1])

    def direct(s, x, v):
        """Position and velocity interpolated separately, so position noise
        never gets differentiated. The two are then slightly inconsistent."""
        return Trajectory(CubicSpline(s, x), CubicSpline(s, v), s[0], s[-1])

    for step in (1, 5, 10, 20):
        result = {}
        for path in (PATHS["braking descent"], PATHS["turn"]):
            t = window(path)
            true = heard(path, GROUND, t, F0).frequency
            s = np.unique(np.append(np.arange(SPAN[0], SPAN[1], step), SPAN[1])).astype(float)
            x, v = path.position(s), path.velocity(s)
            noisy = [x + rng.normal(0, 10, x.shape) for _ in range(20)]
            cases = {"straight lines": [straight_lines(s, x)],
                     "spline": [from_samples(s, x)],
                     "spline, 10 m noise": [from_samples(s, n) for n in noisy],
                     "Hermite, 10 m noise": [from_samples(s, n, v) for n in noisy],
                     "reported velocity used directly, 10 m and 0.5 m/s noise": [
                         direct(s, n, v + rng.normal(0, 0.5, v.shape)) for n in noisy]}
            for label, made in cases.items():
                errors = [np.abs(heard(p, GROUND, t, F0).frequency - true).max()
                          for p in made]
                result[label] = max(result.get(label, 0), np.median(errors))
        print(f"   every {step:>2} s:")
        for label, worst in result.items():
            print(f"      {label:<56} {worst:.2g} Hz")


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
