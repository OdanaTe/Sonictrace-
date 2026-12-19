"""Forward model: what a fixed listener hears from a moving steady tone.

Sound emitted at t_e from position x(t_e) is heard at

    t = t_e + T(x(t_e))                         T = travel time          (1)

Wave crests leave every 1/f0 seconds, so differentiating (1) gives

    f_heard(t) = f0 * dt_e/dt = f0 / (1 + dT/dt_e)                       (2)

In uniform air T = r/c and (2) is the familiar f0 c / (c + v_r), with the range
r and radial velocity v_r (positive = receding) taken AT THE EMISSION TIME.
This module never evaluates the aircraft at the reception time.

Coordinates are local metres (x, y, z up), with flat ground at z = 0. They are
relative: nothing here uses or produces a geographic position. Assumptions, errors and limits are in
docs/PHYSICS.md.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.interpolate import BSpline, CubicHermiteSpline, CubicSpline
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
        """True where the direct ray would pass below flat ground at z = 0.

        Holds for a listener at any height. With sound speed falling with height
        the ray is an arc of a circle centred at the height where c would reach
        zero, so it can sag below both of its ends. Its lowest point is under the
        centre, and only counts if the centre lies between the two ends.
        Otherwise the ray is lowest at an end. A source or listener below z = 0
        is also reported as True.

        Flat ground only: no terrain. Real sound leaks into a shadow, so read
        True as "this model does not apply", not as silence.
        """
        below = (source[..., 2] < 0) | (observer[2] < 0)
        if self.gradient >= 0:
            return np.broadcast_to(below, source.shape[:-1]).copy()
        x2 = np.sum((source - observer)[..., :2] ** 2, axis=-1)
        # Squared distances of listener, source and ground below the centre.
        d_o, d_s, d_g = (np.square(self.speed(z) / self.gradient)
                         for z in (observer[2], source[..., 2], 0.0))
        # Centre at horizontal distance u from the listener: 2 x u = x2 + d_s - d_o
        twice_xu = x2 + d_s - d_o
        between = (twice_xu > 0) & (twice_xu < 2 * x2)
        # Radius^2 = u^2 + d_o exceeds d_g exactly when the arc dips below ground.
        dips = twice_xu**2 > 4 * x2 * (d_g - d_o)
        return below | (between & dips)


# --- aircraft paths ------------------------------------------------------

# Largest accepted disagreement between velocity and the slope of position.
# It limits the resulting error to about 0.015 Hz at 100 Hz.
VELOCITY_TOLERANCE = 0.05  # m/s


@dataclass(frozen=True)
class Trajectory:
    """Position (m) and velocity (m/s) as functions of time, on [start, end].

    Both functions take an array of shape (n,) and return (n, 3). ``velocity``
    must be the derivative of ``position``. Arrival time and phase follow from
    position, frequency from velocity, so a mismatch would make them describe
    different sounds. Such a path is refused here (see :func:`check_velocity`).
    """

    position: Callable
    velocity: Callable
    start: float
    end: float

    def __post_init__(self):
        if not self.end > self.start:
            raise ValueError("a trajectory must end after it starts")
        mismatch = check_velocity(self)
        if not mismatch <= VELOCITY_TOLERANCE:
            raise ValueError(
                f"velocity differs from the slope of position by {mismatch:.3g} m/s. "
                "Do not interpolate the two separately; use fit_track for noisy "
                "position and velocity samples.")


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


@dataclass(frozen=True)
class FittedTrack:
    """A smooth path and how well it explains the samples it came from.

    The misfits are RMS residuals divided by the stated noise: near 1 is what
    noise alone gives. Well above 1 means the path is too stiff (knots too far
    apart) or the noise is underestimated; well below 1 means the reverse.
    """

    path: Trajectory
    position_misfit: float
    velocity_misfit: float


def fit_track(times, positions, velocities, position_sigma, velocity_sigma,
              knot_spacing):
    """One smooth path fitted to noisy positions and velocities together.

    Weighted least squares on a cubic spline. The reported velocity is the exact
    derivative of the fitted position, so position, velocity, arrival time and
    phase all describe the same motion. ``knot_spacing`` (s) sets the shortest
    manoeuvre the path can follow; check the returned misfits.
    """
    t, x = np.asarray(times, dtype=float), np.asarray(positions, dtype=float)
    v = np.asarray(velocities, dtype=float)
    if t.ndim != 1 or x.shape != (t.size, 3) or v.shape != x.shape:
        raise ValueError("need times (n,), positions (n, 3) and velocities (n, 3)")
    if t.size < 4 or np.any(np.diff(t) <= 0):
        raise ValueError("need at least 4 samples in increasing time order")
    if not (position_sigma > 0 and velocity_sigma > 0 and knot_spacing > 0):
        raise ValueError("noise levels and knot spacing must be positive")
    origin, span = t[0], t[-1] - t[0]
    s = t - origin
    pieces = max(1, int(round(span / knot_spacing)))
    knots = np.concatenate([[0.0] * 3, np.linspace(0, span, pieces + 1), [span] * 3])
    basis = BSpline(knots, np.eye(pieces + 3), 3)
    rows = np.vstack([basis(s) / position_sigma,
                      basis.derivative()(s) / velocity_sigma])
    data = np.vstack([x / position_sigma, v / velocity_sigma])
    coefficients, _, rank, _ = np.linalg.lstsq(rows, data, rcond=None)
    if rank < pieces + 3:
        raise ValueError("too few samples for this knot spacing; increase it")
    curve = BSpline(knots, coefficients, 3)
    rate = curve.derivative()
    residual = rows @ coefficients - data
    return FittedTrack(
        Trajectory(lambda q: curve(np.atleast_1d(q) - origin),
                   lambda q: rate(np.atleast_1d(q) - origin), float(t[0]), float(t[-1])),
        float(np.sqrt(np.mean(residual[:t.size] ** 2))),
        float(np.sqrt(np.mean(residual[t.size:] ** 2))))


def check_velocity(path, points=2000):
    """Largest gap (m/s) between ``velocity`` and the slope of ``position``.

    The path is cut into ``points`` intervals. In each, the distance covered is
    compared with the integral of velocity (5-point Gauss rule). Intervals that
    disagree are integrated again in 64 parts, so a sudden but genuine change of
    speed is not mistaken for an inconsistency.

    This is a sampled check: a mismatch that averages out inside every interval,
    such as a very fast wiggle, can escape it.
    """
    nodes, weights = np.polynomial.legendre.leggauss(5)

    def gap(a, b):
        middle, half = (a + b) / 2, (b - a) / 2
        when = middle[:, None] + half[:, None] * nodes
        v = np.asarray(path.velocity(when.ravel())).reshape(len(a), 5, 3)
        mean = np.einsum("j,ijk->ik", weights, v) / 2
        return (path.position(b) - path.position(a)) / (b - a)[:, None] - mean

    edges = np.linspace(path.start, path.end, points + 1)
    a, b = edges[:-1], edges[1:]
    worst = np.abs(gap(a, b)).max(axis=1)
    if not np.all(np.isfinite(worst)):
        raise ValueError("position or velocity is not finite everywhere on the path")
    for i in np.flatnonzero(worst > VELOCITY_TOLERANCE / 2):
        fine = np.linspace(a[i], b[i], 65)
        worst[i] = np.abs(gap(fine[:-1], fine[1:]).mean(axis=0)).max()
        if worst[i] > VELOCITY_TOLERANCE:
            break  # already refused; no need to refine the rest
    return float(worst.max())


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
    """Refuse paths that reach Mach 1 at any of ``points`` sampled times.

    This is a sample, not a proof: a burst of speed shorter than the spacing can
    pass unseen. Between samples speed can exceed the sampled maximum by at most
    (top acceleration) x (spacing) / 2, so ordinary aircraft have ample margin.
    """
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
    if np.any(1 + air.travel_time_rate(path.position(te), path.velocity(te), o) <= 0):
        raise ValueError("the aircraft approaches faster than sound at a solution")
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
    """Smallest straight-line distance, with both of its times.

    Distance is sampled at ``points`` times, then every promising dip is refined.
    A dip that falls entirely between two samples is missed. Distance cannot
    change faster than the aircraft moves, so the result is at most
    (top speed) x (sample spacing) / 2 too large. If several approaches are
    equally close, the earliest one found is returned.
    """
    o = _observer(observer)

    def distance(t):
        return np.linalg.norm(path.position(np.atleast_1d(t)) - o, axis=-1)

    def range_rate(t):
        t = np.atleast_1d(t)
        return float(np.sum((path.position(t) - o) * path.velocity(t)))

    t = np.linspace(path.start, path.end, points)
    r = distance(t)
    padded = np.concatenate([[np.inf], r, [np.inf]])
    dips = np.flatnonzero((r <= padded[:-2]) & (r <= padded[2:]))
    dips = np.sort(dips[np.argsort(r[dips], kind="stable")][:20])
    best = None
    for i in dips:
        a, b = t[max(i - 1, 0)], t[min(i + 1, points - 1)]
        interior = range_rate(a) < 0 < range_rate(b)
        te = brentq(range_rate, a, b, xtol=1e-12) if interior else float(t[i])
        d = float(distance(te)[0])
        if best is None or d < best[0] - 1e-9:
            best = (d, te, interior)
    d, te, interior = best
    x = path.position(np.array([te]))
    return ClosestApproach(te, te + float(air.travel_time(x, o)[0]), d, interior)


def waveform(path, observer, t_heard, f0, air=Air()):
    """Unit-amplitude tone as heard: sin(2 pi f0 t_e). NaN where not heard.

    Uses only arrival times, not equation (2), so its measured frequency is a
    check on :func:`heard`.
    """
    return np.sin(2 * np.pi * f0 * emission_time(path, observer, t_heard, air))
