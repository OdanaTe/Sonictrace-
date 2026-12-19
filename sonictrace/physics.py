"""Forward model: what a fixed listener hears from a moving steady tone.

Sound emitted at t_e from position x(t_e) is heard at

    t = t_e + T(x(t_e))                         T = travel time          (1)

Wave crests leave every 1/f0 seconds, so differentiating (1) gives

    f_heard(t) = f0 * dt_e/dt = f0 / (1 + dT/dt_e)                       (2)

In uniform air T = r/c and (2) is the familiar f0 c / (c + v_r), with the range
r and radial velocity v_r (positive = receding) taken AT THE EMISSION TIME.
This module never evaluates the aircraft at the reception time.

Coordinates are local metres (x, y, z up). They are relative: nothing here uses
or produces a geographic position. Assumptions, errors and limits are in
docs/PHYSICS.md.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.interpolate import CubicHermiteSpline, CubicSpline
from scipy.optimize import brentq


def sound_speed(temperature_c):
    """Speed of sound in dry air (m/s), ideal-gas form."""
    t = np.asarray(temperature_c, dtype=float)
    if np.any(t <= -273.15):
        raise ValueError("temperature is below absolute zero")
    return 331.3 * np.sqrt(1 + t / 273.15)


# --- air -----------------------------------------------------------------

@dataclass(frozen=True)
class Air:
    """Still air whose sound speed changes linearly with height.

    c(z) = c0 + gradient * z. A gradient of 0 is uniform air. The standard
    atmosphere cools by 6.5 K/km, about -0.0039 (m/s)/m.
    """

    c0: float = 343.0
    gradient: float = 0.0

    def speed(self, z):
        c = self.c0 + self.gradient * np.asarray(z, dtype=float)
        if not np.all(c > 0):
            raise ValueError("sound speed must be positive at every height used")
        return c

    def travel_time(self, source, observer):
        """Exact direct-ray travel time.

        Rays in a linear profile are circular arcs, which gives
        T = (2/g) asinh(g r / (2 sqrt(c_source c_observer))), and r/c for g = 0.
        """
        r = np.linalg.norm(source - observer, axis=-1)
        q = r / (2 * np.sqrt(self.speed(source[..., 2]) * self.speed(observer[2])))
        g = self.gradient
        return 2 * q if g == 0 else 2 * np.arcsinh(g * q) / g

    def travel_time_rate(self, source, velocity, observer):
        """dT/dt_e for a source moving with ``velocity``; v_r / c in uniform air."""
        offset = source - observer
        r = np.linalg.norm(offset, axis=-1)
        if np.any(r == 0):
            raise ValueError("the aircraft passes through the observer")
        v_r = np.sum(offset * velocity, axis=-1) / r
        c_s = self.speed(source[..., 2])
        root = np.sqrt(c_s * self.speed(observer[2]))
        g = self.gradient
        q_rate = v_r / (2 * root) - g * velocity[..., 2] * r / (4 * c_s * root)
        return 2 * q_rate / np.sqrt(1 + (g * r / (2 * root)) ** 2)

    def in_shadow(self, source, observer):
        """True where the direct ray would have to pass below a flat ground.

        Only possible when sound speed falls with height. Real sound still leaks
        into this region, so treat it as "this model does not apply".
        """
        if self.gradient >= 0:
            return np.zeros(source.shape[:-1], dtype=bool)
        horizontal2 = np.sum((source - observer)[..., :2] ** 2, axis=-1)
        c_o, c_s = self.speed(observer[2]), self.speed(source[..., 2])
        return horizontal2 > (c_o**2 - c_s**2) / self.gradient**2


# --- aircraft paths ------------------------------------------------------

@dataclass(frozen=True)
class Trajectory:
    """Position (m) and velocity (m/s) as functions of time, on [start, end].

    Both functions take an array of shape (n,) and return (n, 3). ``velocity``
    must be the true derivative of ``position``; :func:`check_velocity` tests it.
    """

    position: Callable
    velocity: Callable
    start: float
    end: float

    def __post_init__(self):
        if not self.end > self.start:
            raise ValueError("a trajectory must end after it starts")


def polynomial(coefficients, start, end):
    """Path x(t) = a0 + a1 t + a2 t^2 + ..., one 3-vector per power of t.

    Covers constant velocity (2 rows), climbing or braking (3 rows) and more.
    """
    a = np.atleast_2d(np.asarray(coefficients, dtype=float))
    if a.shape[1] != 3:
        raise ValueError("each coefficient must be a 3-vector")
    d = a[1:] * np.arange(1, len(a))[:, None] if len(a) > 1 else np.zeros((1, 3))

    def evaluate(rows):
        return lambda t: np.vander(np.atleast_1d(t), len(rows), increasing=True) @ rows

    return Trajectory(evaluate(a), evaluate(d), start, end)


def from_samples(times, positions, velocities=None):
    """Smooth path through samples, such as a track reported every few seconds.

    With measured velocities it uses a Hermite cubic; otherwise a cubic spline.
    Both have continuous velocity. Joining samples with straight lines does not,
    and puts steps in the predicted frequency.
    """
    t, x = np.asarray(times, dtype=float), np.asarray(positions, dtype=float)
    if t.ndim != 1 or x.shape != (t.size, 3):
        raise ValueError("need times (n,) and positions (n, 3)")
    if t.size < 4 or np.any(np.diff(t) <= 0):
        raise ValueError("need at least 4 samples in increasing time order")
    if velocities is None:
        path = CubicSpline(t, x)
    else:
        v = np.asarray(velocities, dtype=float)
        if v.shape != x.shape:
            raise ValueError("velocities must have the same shape as positions")
        path = CubicHermiteSpline(t, x, v)
    rate = path.derivative()
    return Trajectory(lambda s: path(np.atleast_1d(s)),
                      lambda s: rate(np.atleast_1d(s)), float(t[0]), float(t[-1]))


def check_velocity(path, points=200, step=1e-3):
    """Largest mismatch (m/s) between ``velocity`` and the slope of ``position``."""
    t = np.linspace(path.start + step, path.end - step, points)
    slope = (path.position(t + step) - path.position(t - step)) / (2 * step)
    return float(np.abs(slope - path.velocity(t)).max())


# --- what is heard -------------------------------------------------------

@dataclass(frozen=True)
class Heard:
    """All arrays match ``t_heard``. NaN = not heard within the given path."""

    t_heard: np.ndarray
    t_emit: np.ndarray
    delay: np.ndarray            # s, t_heard - t_emit
    distance: np.ndarray         # m, straight line, at emission
    radial_velocity: np.ndarray  # m/s, positive = receding, at emission
    frequency: np.ndarray        # Hz
    in_shadow: np.ndarray        # True where the direct-ray model does not apply


@dataclass(frozen=True)
class ClosestApproach:
    """The two times must not be confused; they differ by the travel time."""

    t_emit: float    # when the aircraft is closest
    t_heard: float   # when the sound from that moment arrives
    distance: float
    interior: bool   # False if closest at the start or end of the path


def _observer(observer):
    o = np.asarray(observer, dtype=float)
    if o.shape != (3,):
        raise ValueError("observer must be a 3-vector in metres")
    return o


def _require_subsonic(path, air, points=2001):
    t = np.linspace(path.start, path.end, points)
    mach = np.linalg.norm(path.velocity(t), axis=-1) / air.speed(path.position(t)[:, 2])
    if not mach.max() < 1:
        raise ValueError(
            f"path reaches Mach {mach.max():.2f}. At or above Mach 1 several "
            "emission times can share one arrival time, so the model does not apply.")


def emission_time(path, observer, t_heard, air=Air(), tolerance=1e-10):
    """Solve t_heard = t_e + T(x(t_e)) for t_e.

    For a subsonic source the right side always increases, so there is exactly
    one solution. Newton steps are used while they stay inside a bracket that
    is known to hold it, and bisection otherwise. Returns NaN for sound emitted
    outside the path.
    """
    o = _observer(observer)
    _require_subsonic(path, air)
    t = np.atleast_1d(np.asarray(t_heard, dtype=float))

    def arrival(te):
        return te + air.travel_time(path.position(te), o)

    first, last = arrival(np.array([path.start, path.end]))
    result = np.full(t.shape, np.nan)
    ok = (t >= first) & (t <= last)
    target = t[ok]
    low, high = np.full(target.shape, path.start), np.full(target.shape, path.end)
    te = low + (high - low) * (target - first) / (last - first)
    # Clock times like 1.8e9 s cannot be resolved to 1e-10 s in double precision.
    limit = max(tolerance, 8 * np.spacing(max(abs(first), abs(last))))
    for _ in range(100):
        error = arrival(te) - target
        if np.all(np.abs(error) <= limit):
            break
        low, high = np.where(error < 0, te, low), np.where(error > 0, te, high)
        slope = 1 + air.travel_time_rate(path.position(te), path.velocity(te), o)
        step = te - error / slope
        te = np.where((step >= low) & (step <= high), step, (low + high) / 2)
    else:
        raise RuntimeError("emission time did not converge; check the path for jumps")
    result[ok] = te
    return result


def heard(path, observer, t_heard, f0, air=Air()):
    """Frequency and geometry of the sound arriving at each ``t_heard``."""
    if not f0 > 0:
        raise ValueError("f0 must be positive")
    o = _observer(observer)
    t = np.atleast_1d(np.asarray(t_heard, dtype=float))
    te = emission_time(path, o, t, air)
    ok = np.isfinite(te)
    distance, v_r, freq = (np.full(t.shape, np.nan) for _ in range(3))
    shadow = np.zeros(t.shape, dtype=bool)
    if ok.any():
        x, v = path.position(te[ok]), path.velocity(te[ok])
        freq[ok] = f0 / (1 + air.travel_time_rate(x, v, o))
        distance[ok] = np.linalg.norm(x - o, axis=-1)
        v_r[ok] = np.sum((x - o) * v, axis=-1) / distance[ok]
        shadow[ok] = air.in_shadow(x, o)
    return Heard(t, te, t - te, distance, v_r, freq, shadow)


def closest_approach(path, observer, air=Air(), points=5001):
    """Global minimum of straight-line distance, with both of its times."""
    o = _observer(observer)

    def range_rate(t):
        t = np.atleast_1d(t)
        return float(np.sum((path.position(t) - o) * path.velocity(t)))

    t = np.linspace(path.start, path.end, points)
    i = int(np.argmin(np.linalg.norm(path.position(t) - o, axis=-1)))
    a, b = t[max(i - 1, 0)], t[min(i + 1, points - 1)]
    interior = range_rate(a) < 0 < range_rate(b)
    te = brentq(range_rate, a, b, xtol=1e-12) if interior else float(t[i])
    x = path.position(np.array([te]))
    return ClosestApproach(te, te + float(air.travel_time(x, o)[0]),
                           float(np.linalg.norm(x - o)), interior)


def waveform(path, observer, t_heard, f0, air=Air()):
    """Unit-amplitude tone as heard: sin(2 pi f0 t_e). NaN where not heard.

    Uses only arrival times, not equation (2), so its measured frequency is a
    check on :func:`heard`.
    """
    return np.sin(2 * np.pi * f0 * emission_time(path, observer, t_heard, air))
