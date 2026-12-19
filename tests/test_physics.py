"""Forward Doppler physics against known synthetic ground truth.

Truth comes from closed forms, or from following wave crests one at a time:
crest n leaves at n/f0 and arrives at n/f0 + travel time. Crest counting needs
no Doppler formula and no emission-time solver.
"""

import ast
from pathlib import Path

import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq

from sonictrace import physics
from sonictrace.physics import (Air, Trajectory, check_velocity, closest_approach,
                                emission_time, fit_track, from_samples, heard,
                                polynomial, sound_speed, waveform)
from sonictrace.spectrogram import compute_spectrogram
from sonictrace.synthetic import noise_sigma, received_frequency
from sonictrace.traces import find_traces

C = 343.0
GROUND = np.zeros(3)
STANDARD = Air(340.3, -0.0039)


def turning_descent(start=-60.0, end=60.0):
    """A turn of changing radius and speed, with a wavy descent."""
    def position(t):
        a = 0.02 * t + 1e-4 * t**2
        radius = 4000 + 3 * t
        return np.stack([radius * np.sin(a) - 500,
                         radius * np.cos(a) - 2600,
                         1200 - 4 * t + 30 * np.sin(0.1 * t)], axis=-1)

    def velocity(t):
        a, da = 0.02 * t + 1e-4 * t**2, 0.02 + 2e-4 * t
        radius = 4000 + 3 * t
        return np.stack([3 * np.sin(a) + radius * np.cos(a) * da,
                         3 * np.cos(a) - radius * np.sin(a) * da,
                         -4 + 3 * np.cos(0.1 * t)], axis=-1)

    return Trajectory(position, velocity, start, end)


PATHS = {
    "straight": polynomial([[0, 900, 1000], [70, 0, 0]], -60, 60),
    "climbing": polynomial([[0, 900, 1000], [70, 5, 8]], -60, 60),
    "braking descent": polynomial([[0, 3000, 1200], [105, 0, -8], [-0.5, 0, 0.03]], -60, 60),
    "turning descent": turning_descent(),
}


def crest_frequency(path, observer, f0, air):
    """(arrival time, frequency) from the spacing of successive crest arrivals."""
    emit = np.arange(np.ceil(path.start * f0), np.floor(path.end * f0)) / f0
    arrive = emit + air.travel_time(path.position(emit), observer)
    return (arrive[1:] + arrive[:-1]) / 2, 1 / np.diff(arrive)


# --- emission time -------------------------------------------------------

@pytest.mark.parametrize("air", [Air(C), STANDARD], ids=["uniform", "layered"])
@pytest.mark.parametrize("name", PATHS)
def test_emission_time_satisfies_travel_time_equation(name, air):
    path = PATHS[name]
    t = np.linspace(-30, 60, 401)  # sound from t = -60 s has arrived by then
    te = emission_time(path, GROUND, t, air)
    assert np.all(np.isfinite(te)) and np.all(te < t) and np.all(np.diff(te) > 0)
    assert np.abs(te + air.travel_time(path.position(te), GROUND) - t).max() < 1e-9


def test_accelerating_overhead_climb_has_closed_form():
    """Straight up: t = te + (h + v te + a te^2/2)/c is a quadratic in te."""
    h, v, a, f0 = 500.0, 20.0, 1.5, 100.0
    path = polynomial([[0, 0, h], [0, 0, v], [0, 0, a / 2]], 0, 40)
    t = np.linspace(2, 40, 200)
    b = 1 + v / C
    te = (-b + np.sqrt(b**2 - 2 * a / C * (h / C - t))) / (a / C)
    got = heard(path, GROUND, t, f0, Air(C))
    assert np.allclose(got.t_emit, te, atol=1e-9)
    assert np.allclose(got.radial_velocity, v + a * te, atol=1e-8)
    assert np.allclose(got.frequency, f0 * C / (C + v + a * te), atol=1e-8)


# --- frequency -----------------------------------------------------------

@pytest.mark.parametrize("air", [Air(C), STANDARD], ids=["uniform", "layered"])
@pytest.mark.parametrize("name", PATHS)
def test_frequency_matches_crest_counting(name, air):
    t, truth = crest_frequency(PATHS[name], GROUND, 100.0, air)
    got = heard(PATHS[name], GROUND, t, 100.0, air).frequency
    assert np.abs(got - truth).max() < 1e-6


def test_straight_pass_matches_closed_form_and_older_module():
    v, d, f0 = 70.0, np.hypot(900, 1000), 100.0
    s = np.linspace(-40, 50, 181)
    k = C**2 - v**2
    exact = f0 * C**2 / k * (1 - v**2 * s / np.sqrt(v**2 * C**2 * s**2 + k * d**2))
    got = heard(PATHS["straight"], GROUND, s, f0, Air(C)).frequency
    assert np.allclose(got, exact, atol=1e-9)
    assert np.allclose(got, received_frequency(s, f0, v, d, c=C), atol=1e-5)


def test_circling_the_listener_gives_no_shift_but_full_delay():
    """Total speed is 80 m/s, radial velocity is zero: only v_r matters."""
    w, r, z = 80 / 1500, 1500.0, 800.0
    path = Trajectory(
        lambda t: np.stack([r * np.cos(w * t), r * np.sin(w * t), 0 * t + z], axis=-1),
        lambda t: np.stack([-r * w * np.sin(w * t), r * w * np.cos(w * t), 0 * t], axis=-1),
        0, 100)
    got = heard(path, GROUND, np.linspace(10, 90, 50), 100.0, Air(C))
    assert np.allclose(got.frequency, 100.0, atol=1e-9)
    assert np.allclose(got.delay, np.hypot(r, z) / C, atol=1e-9)


def test_altitude_matters_relative_to_the_observer():
    t = np.linspace(-20, 20, 41)
    path = PATHS["climbing"]
    low = heard(path, GROUND, t, 100.0, Air(C)).frequency
    high = heard(path, [0, 0, 600], t, 100.0, Air(C)).frequency
    lifted = Trajectory(lambda s: path.position(s) + [0, 0, 600], path.velocity, -60, 60)
    same = heard(lifted, [0, 0, 600], t, 100.0, Air(C)).frequency
    assert np.abs(low - high).max() > 1.0
    assert np.allclose(low, same, atol=1e-9)


@pytest.mark.parametrize("name", PATHS)
def test_reception_time_shortcuts_are_wrong(name):
    """Neither the aircraft's state at reception, nor that curve shifted, works."""
    path, t, f0 = PATHS[name], np.linspace(-30, 45, 301), 100.0
    true = heard(path, GROUND, t, f0, Air(C)).frequency

    def shortcut(when):
        x, v = path.position(when), path.velocity(when)
        v_r = np.sum(x * v, axis=-1) / np.linalg.norm(x, axis=-1)
        return f0 * C / (C + v_r)

    cpa = closest_approach(path, GROUND, Air(C))
    assert np.abs(true - shortcut(t)).max() > 1.0
    assert np.abs(true - shortcut(t - (cpa.t_heard - cpa.t_emit))).max() > 0.5


# --- closest approach ----------------------------------------------------

def test_closest_approach_keeps_its_two_times_apart():
    path = polynomial([[-700, 900, 1000], [70, 0, 0]], -60, 60)
    cpa = closest_approach(path, GROUND, Air(C))
    assert cpa.interior
    assert cpa.t_emit == pytest.approx(10.0, abs=1e-9)
    assert cpa.distance == pytest.approx(np.hypot(900, 1000))
    assert cpa.t_heard == pytest.approx(10 + cpa.distance / C)
    at = heard(path, GROUND, cpa.t_heard, 100.0, Air(C))
    assert at.frequency[0] == pytest.approx(100.0, abs=1e-9)
    outbound = polynomial([[500, 0, 1000], [70, 0, 0]], 0, 60)
    assert not closest_approach(outbound, GROUND).interior


# --- waveform, through the unchanged detector ----------------------------

def test_detector_recovers_the_predicted_curve_of_a_manoeuvre():
    """End to end on simulated audio: manoeuvre -> sound -> existing detector."""
    rate, f0 = 2000, 100.0
    path = PATHS["braking descent"]
    t = np.arange(-40 * rate, 60 * rate) / rate
    x = waveform(path, GROUND, t, f0, Air(C))
    x += np.random.default_rng(0).normal(0, noise_sigma(rate, 24), t.size)
    trace = find_traces(compute_spectrogram(x, rate))[0]
    truth = heard(path, GROUND, trace.times - 40, f0, Air(C)).frequency
    assert trace.shape == "falling" and trace.duration_s > 80
    assert np.sqrt(np.mean((trace.freqs - truth) ** 2)) < 0.15


# --- sound speed ---------------------------------------------------------

def test_sound_speed_reference_values():
    assert sound_speed(0) == pytest.approx(331.3)
    assert sound_speed(20) == pytest.approx(343.2, abs=0.1)
    assert (sound_speed(21) - sound_speed(20)) == pytest.approx(0.585, abs=0.01)


@pytest.mark.parametrize("name", PATHS)
def test_scaling_speed_of_sound_and_path_together_changes_nothing(name):
    """So a curve alone cannot tell sound speed from the scale of the path."""
    path, k = PATHS[name], 1.03
    scaled = Trajectory(lambda t: k * path.position(t), lambda t: k * path.velocity(t), -60, 60)
    t = np.linspace(-30, 50, 101)
    a = heard(path, GROUND, t, 100.0, Air(C))
    b = heard(scaled, GROUND, t, 100.0, Air(k * C))
    assert np.allclose(a.frequency, b.frequency, atol=1e-8)
    assert np.allclose(b.distance, k * a.distance)


def test_mirror_and_rotated_paths_sound_identical():
    path, t = PATHS["turning descent"], np.linspace(-30, 50, 101)
    turn, _ = np.linalg.qr(np.random.default_rng(1).normal(size=(3, 3)))
    other = Trajectory(lambda s: path.position(s) @ turn, lambda s: path.velocity(s) @ turn, -60, 60)
    assert np.allclose(heard(path, GROUND, t, 100.0).frequency,
                       heard(other, GROUND, t, 100.0).frequency, atol=1e-8)


def ray_traced_time(source, air):
    """Travel time to the origin by integrating the ray equations numerically."""
    reach, height = np.hypot(source[0], source[1]), source[2]

    def shoot(angle):
        def ray(_, s):  # s = horizontal distance, height, angle
            c = air.c0 + air.gradient * s[1]
            return [c * np.cos(s[2]), c * np.sin(s[2]), -air.gradient * np.cos(s[2])]

        def ground(_, s):
            return s[1]

        ground.terminal, ground.direction = True, -1
        run = solve_ivp(ray, (0, 200), [0, height, angle], events=ground,
                        rtol=1e-11, atol=1e-9)
        return run.y_events[0][0][0] - reach, run.t_events[0][0]

    angle = brentq(lambda a: shoot(a)[0], -np.pi / 2 + 1e-6,
                   -np.arctan2(height, reach) - 0.1, xtol=1e-13) \
        if shoot(-np.arctan2(height, reach) - 0.1)[0] > 0 else \
        brentq(lambda a: shoot(a)[0], -np.arctan2(height, reach) - 0.1,
               -np.arctan2(height, reach) + 0.05, xtol=1e-13)
    return shoot(angle)[1]


@pytest.mark.parametrize("gradient", [-0.0039, -0.01, 0.005])
@pytest.mark.parametrize("source", [(1500, 800, 1200), (3000, 2000, 5000), (200, 0, 600)])
def test_layered_travel_time_matches_numerical_ray_tracing(source, gradient):
    air, source = Air(340.0, gradient), np.array(source, dtype=float)
    assert air.travel_time(source, GROUND) == pytest.approx(
        ray_traced_time(source, air), abs=1e-7)


def test_layered_air_tends_to_uniform_air_and_is_reciprocal():
    a, b = np.array([3000.0, 0, 2000]), np.array([0.0, 500, 100])
    tiny = Air(C, 1e-9).travel_time(a, b)
    assert tiny == pytest.approx(Air(C).travel_time(a, b), abs=1e-7)
    assert STANDARD.travel_time(a, b) == pytest.approx(STANDARD.travel_time(b, a), abs=1e-12)


def test_shadow_zone_edge():
    """At the edge the ray is horizontal at the ground: a circle of radius c0/|g|."""
    radius, height = STANDARD.c0 / -STANDARD.gradient, 300.0
    edge = np.sqrt(radius**2 - (radius - height) ** 2)
    sources = np.array([[0.999 * edge, 0, height], [1.001 * edge, 0, height]])
    assert STANDARD.in_shadow(sources, GROUND).tolist() == [False, True]
    assert not Air(C).in_shadow(sources, GROUND).any()


# --- sampled paths -------------------------------------------------------

def test_sampled_paths_converge_to_the_true_curve():
    path, t = PATHS["turning descent"], np.linspace(-30, 45, 301)
    truth = heard(path, GROUND, t, 100.0).frequency
    worst = []
    for step in (8, 4, 2):
        s = np.arange(-60, 60 + step, step, dtype=float)
        got = heard(from_samples(s, path.position(s), path.velocity(s)), GROUND, t, 100.0)
        worst.append(np.abs(got.frequency - truth).max())
    assert worst[0] > 5 * worst[1] > 25 * worst[2]  # third order: 8x per halving
    assert worst[-1] < 0.001


def test_steepest_fall_is_not_closest_approach_when_manoeuvring():
    """Equal for a straight, steady pass (test_curve_centre.py), not in general."""
    path = polynomial([[0, 3000, 1200], [100, 0, -5], [-0.25, 0, 0]], -90, 90)
    t = np.linspace(-40, 40, 16001)
    steepest = t[np.gradient(heard(path, GROUND, t, 100.0).frequency, t).argmin()]
    assert closest_approach(path, GROUND).t_emit - steepest > 5


def test_range_follows_from_the_curve_only_up_to_a_constant():
    """dt_e = (f/f0) dt gives r(t) + const without assuming any path shape."""
    t = np.linspace(-20, 40, 40001)
    got = heard(PATHS["braking descent"], GROUND, t, 100.0)
    te = np.cumsum((got.frequency[1:] + got.frequency[:-1]) / 200 * np.diff(t))
    offset = C * (t[1:] - te) - got.distance[1:]
    assert np.ptp(offset) < 1e-3


@pytest.mark.parametrize("name", PATHS)
def test_velocity_is_the_derivative_of_position(name):
    assert check_velocity(PATHS[name]) < 1e-5


# --- position, velocity, arrival time and phase must agree ----------------

def noisy_samples(path, step, seed):
    rng, s = np.random.default_rng(seed), np.arange(-60, 60 + step, step, dtype=float)
    return (s, path.position(s) + rng.normal(0, 10, (s.size, 3)),
            path.velocity(s) + rng.normal(0, 0.5, (s.size, 3)))


def arrival_phase(position, t):
    """Reference phase in cycles at 100 Hz: bisection on positions only."""
    low, high = np.full_like(t, -60.0), np.full_like(t, 60.0)
    for _ in range(60):
        mid = (low + high) / 2
        early = mid + np.linalg.norm(position(mid), axis=-1) / C < t
        low, high = np.where(early, mid, low), np.where(early, high, mid)
    return 100.0 * (low + high) / 2


def test_separately_interpolated_position_and_velocity_are_refused():
    """Review finding 1: such a path gives two different sounds at once."""
    s, x, v = noisy_samples(PATHS["braking descent"], 1, 0)
    with pytest.raises(ValueError, match="differs from the slope of position"):
        Trajectory(CubicSpline(s, x), CubicSpline(s, v), -60, 60)


def test_small_steady_velocity_error_is_refused():
    path = PATHS["straight"]
    with pytest.raises(ValueError, match="slope of position"):
        Trajectory(path.position, lambda t: path.velocity(t) + [0.1, 0, 0], -60, 60)


def test_sudden_but_consistent_speed_change_is_accepted():
    def position(t):
        return np.stack([np.where(t < 0.013, 50 * t, 90 * t - 0.52), 0 * t + 900, 0 * t + 800], axis=-1)

    def velocity(t):
        return np.stack([np.where(t < 0.013, 50.0, 90.0), 0 * t, 0 * t], axis=-1)

    assert check_velocity(Trajectory(position, velocity, -60, 60)) < 0.5 * 0.1


@pytest.mark.parametrize("name", PATHS)
@pytest.mark.parametrize("step", [1, 10])
def test_fitted_track_has_one_phase(name, step):
    """Integrated frequency equals phase from arrival times, to 0.001 cycle."""
    path = fit_track(*noisy_samples(PATHS[name], step, 3), 10, 0.5, 20).path
    t = np.linspace(-20, 45, 13001)
    f = heard(path, GROUND, t, 100.0, Air(C)).frequency
    integral = np.concatenate([[0], np.cumsum((f[1:] + f[:-1]) / 2 * np.diff(t))])
    reference = arrival_phase(path.position, t)
    assert np.abs(integral - (reference - reference[0])).max() < 1e-3
    tone = np.sin(2 * np.pi * reference)
    assert np.allclose(waveform(path, GROUND, t, 100.0, Air(C)), tone, atol=1e-6)


@pytest.mark.parametrize("name", PATHS)
def test_fitted_track_beats_a_spline_through_noisy_positions(name):
    t = np.linspace(-20, 45, 601)
    truth = heard(PATHS[name], GROUND, t, 100.0).frequency
    fitted, spline = [], []
    for seed in range(5):
        s, x, v = noisy_samples(PATHS[name], 1, seed)
        fit = fit_track(s, x, v, 10, 0.5, 20)
        assert 0.8 < fit.position_misfit < 1.2 and 0.8 < fit.velocity_misfit < 1.2
        for path, errors in ((fit.path, fitted), (from_samples(s, x), spline)):
            errors.append(np.abs(heard(path, GROUND, t, 100.0).frequency - truth).max())
    assert np.median(fitted) < 0.3 < 5 < np.median(spline)


def test_fitted_track_is_exact_for_noise_free_quadratics_and_clock_times():
    path, s = PATHS["braking descent"], np.arange(-60, 61, 5.0)
    fit = fit_track(s + 1.8e9, path.position(s), path.velocity(s), 10, 0.5, 20)
    assert np.allclose(fit.path.position(s + 1.8e9), path.position(s), atol=1e-6)
    assert np.allclose(fit.path.velocity(s + 1.8e9), path.velocity(s), atol=1e-6)


def test_misfit_exposes_a_track_that_is_too_stiff():
    def position(t):
        return np.stack([70 * t, 900 + 40 * np.sin(t / 2), 0 * t + 1000], axis=-1)

    def velocity(t):
        return np.stack([0 * t + 70, 20 * np.cos(t / 2), 0 * t], axis=-1)

    weaving = Trajectory(position, velocity, -60, 60)
    stiff = fit_track(*noisy_samples(weaving, 1, 0), 10, 0.5, 60)
    flexible = fit_track(*noisy_samples(weaving, 1, 0), 10, 0.5, 2)
    assert stiff.velocity_misfit > 5 and flexible.velocity_misfit < 1.5


def test_fit_track_refuses_bad_input():
    s, x, v = noisy_samples(PATHS["straight"], 20, 0)
    with pytest.raises(ValueError, match="too few samples"):
        fit_track(s, x, v, 10, 0.5, 2)
    with pytest.raises(ValueError, match="must be positive"):
        fit_track(s, x, v, 0, 0.5, 20)


# --- shadow for a listener at any height (review finding 2) ---------------

def test_reported_elevated_listener_case_is_not_shadowed():
    """600 m listener, 500 m source, 1 km apart: the ray never drops below 500 m."""
    a, b = np.array([0.0, 0, 600]), np.array([1000.0, 0, 500])
    assert not STANDARD.in_shadow(b, a) and not STANDARD.in_shadow(a, b)


def ray_heights(height, angle, gradient, duration=60.0):
    """Follow one ray numerically; return horizontal distance and height."""
    def ray(_, s):
        c = 340.3 + gradient * s[1]
        return [c * np.cos(s[2]), c * np.sin(s[2]), -gradient * np.cos(s[2])]

    run = solve_ivp(ray, (0, duration), [0, height, angle], max_step=0.05, rtol=1e-9, atol=1e-6)
    return run.y[0], run.y[1]


def test_shadow_matches_numerically_traced_rays_at_many_heights():
    """Shoot rays from a listener, put the source somewhere along each ray, and
    compare the flag with the lowest height the ray actually reached."""
    rng, seen = np.random.default_rng(0), []
    for _ in range(150):
        height, gradient = rng.choice([0.5, 2, 30, 200, 600]), rng.choice([-0.0039, -0.02])
        x, z = ray_heights(height, rng.uniform(-0.12, 0.08), gradient, 45)
        for i in rng.integers(20, x.size, 4):
            lowest = z[:i + 1].min()
            if z[i] < 1 or abs(lowest) < 0.1:  # source underground, or too close to call
                continue
            source, listener = np.array([x[i], 0, z[i]]), np.array([0, 0, height])
            air = Air(340.3, gradient)
            assert air.in_shadow(source, listener) == (lowest < 0)
            assert air.in_shadow(listener, source) == (lowest < 0)
            seen.append((lowest < 0, height > 10))
    for case in ((True, True), (True, False), (False, True), (False, False)):
        assert seen.count(case) >= 10  # every combination really was tested


def test_shadow_special_cases():
    up, over = np.array([0.0, 0, 50]), np.array([0.0, 0, 900])
    assert not STANDARD.in_shadow(over, up)  # straight up, no horizontal distance
    far = np.array([60000.0, 0, 300])
    assert STANDARD.in_shadow(far, GROUND)
    assert not Air(C).in_shadow(far, GROUND) and not Air(C, 0.0039).in_shadow(far, GROUND)
    buried = np.array([100.0, 0, -5])
    assert Air(C).in_shadow(buried, GROUND) and Air(C).in_shadow(GROUND, buried)


# --- what the sampled checks can miss -------------------------------------

def test_subsonic_check_is_only_a_sample():
    """A 0.01 s burst to Mach 1.6 slips between samples 0.06 s apart.

    This records a known limit. No aircraft can do this (about 5,000 g).
    """
    width, centre, jump = 0.005, 0.03, 500.0

    def position(t):
        return np.stack([50 * t + jump * width * np.tanh((t - centre) / width),
                         0 * t + 900, 0 * t + 800], axis=-1)

    def velocity(t):
        # cosh overflows far from the burst, where the term is zero anyway
        u = np.clip((t - centre) / width, -50, 50)
        return np.stack([50 + jump / np.cosh(u) ** 2, 0 * t, 0 * t], axis=-1)

    path = Trajectory(position, velocity, -60, 60)
    physics._require_subsonic(path, Air(C))  # not caught
    with pytest.raises(ValueError, match="Mach"):
        physics._require_subsonic(path, Air(C), points=200001)


def test_closest_approach_compares_every_dip_and_respects_its_bound():
    """Two dips whose depths differ by less than the sampling error."""
    def position(t):
        return np.stack([400 * np.sin(0.2 * t), 0 * t, 1000 - 0.001 * t], axis=-1)

    def velocity(t):
        return np.stack([80 * np.cos(0.2 * t), 0 * t, 0 * t - 0.001], axis=-1)

    path = Trajectory(position, velocity, 0, 50)
    fine = closest_approach(path, GROUND)
    for points in (37, 60, 101):
        coarse = closest_approach(path, GROUND, points=points)
        assert coarse.distance == pytest.approx(fine.distance, abs=1e-6)
        assert coarse.t_emit == pytest.approx(fine.t_emit, abs=1e-3)
    # Three samples are far too few, but the error stays inside the stated bound.
    rough = closest_approach(path, GROUND, points=3)
    assert 0 <= rough.distance - fine.distance <= 80.01 * 25 / 2


# --- limits --------------------------------------------------------------

def test_sound_from_outside_the_path_is_nan():
    path = polynomial([[0, 900, 1000], [70, 0, 0]], 0, 10)
    got = heard(path, GROUND, [0.0, 1.0, 9.0, 60.0], 100.0)
    assert np.isnan(got.frequency).tolist() == [True, True, False, True]


def test_clock_times_do_not_break_the_solver():
    offset = 1.8e9
    path = PATHS["braking descent"]
    shifted = Trajectory(lambda t: path.position(t - offset),
                         lambda t: path.velocity(t - offset), offset - 60, offset + 60)
    t = np.linspace(-30, 45, 101)
    assert np.allclose(heard(shifted, GROUND, t + offset, 100.0).frequency,
                       heard(path, GROUND, t, 100.0).frequency, atol=1e-5)


def test_invalid_input_is_refused():
    fast = polynomial([[0, 0, 5000], [400, 0, 0]], -10, 10)
    with pytest.raises(ValueError, match="Mach"):
        heard(fast, GROUND, 0.0, 100.0)
    with pytest.raises(ValueError, match="through the observer"):
        heard(polynomial([[0, 0, 0], [50, 0, 0]], -10, 10), GROUND, 0.0, 100.0)
    with pytest.raises(ValueError, match="f0"):
        heard(PATHS["straight"], GROUND, 0.0, 0.0)
    with pytest.raises(ValueError, match="increasing"):
        from_samples([0, 2, 1, 3], np.zeros((4, 3)))
    with pytest.raises(ValueError, match="positive"):
        Air(340, -0.1).travel_time(np.array([0, 0, 5000.0]), GROUND)


def test_physics_has_no_geographic_inputs():
    """Scope guard: the module works in relative metres only."""
    tree = ast.parse(Path(physics.__file__).read_text())
    names = {n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)}
    names |= {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    assert not names & {"lat", "lon", "latitude", "longitude"}
