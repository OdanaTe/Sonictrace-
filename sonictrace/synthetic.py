"""Synthetic fly-bys with known answers, for tests and demonstrations.

The waveform is built from travel time alone: the sample heard at time t is
whatever the source emitted at the earlier time t_e, where

    t = t_e + r(t_e) / c          (r = slant distance, c = speed of sound)

No Doppler formula is used, so the frequency shift emerges from the geometry and
gives an independent reference for checking a Doppler formula against.
"""

import numpy as np


def emission_time(t, speed, distance, t_cpa=0.0, c=343.0):
    """Solve t = t_e + r(t_e)/c for straight, level, constant-speed flight.

    ``distance`` is the slant distance at closest approach, which happens at
    *emission* time ``t_cpa``; it is heard ``distance / c`` later.
    """
    if not 0 <= speed < c:
        raise ValueError("speed must be non-negative and subsonic")
    s = np.asarray(t, dtype=float) - t_cpa
    k = c**2 - speed**2
    root = np.sqrt((speed * c * s) ** 2 + k * distance**2)
    return t_cpa + (c**2 * s - root) / k


def received_frequency(t, f0, speed, distance, t_cpa=0.0, c=343.0):
    """f0 * dt_e/dt, differentiated numerically from the travel-time equation."""
    h = 1e-3
    t = np.asarray(t, dtype=float)
    later = emission_time(t + h, speed, distance, t_cpa, c)
    earlier = emission_time(t - h, speed, distance, t_cpa, c)
    return f0 * (later - earlier) / (2 * h)


def flyby(t, f0, speed, distance, t_cpa=0.0, c=343.0, harmonics=(1.0,)):
    """Fly-by waveform; unit amplitude for the fundamental at closest approach."""
    te = emission_time(t, speed, distance, t_cpa, c)
    r = np.hypot(distance, speed * (te - t_cpa))
    tone = sum(a * np.sin(2 * np.pi * f0 * n * te)
               for n, a in enumerate(harmonics, start=1))
    return tone * distance / r


def noise_sigma(rate, cn0_dbhz):
    """White-noise RMS that gives a unit-amplitude tone the requested C/N0.

    C/N0 is tone power over noise power per hertz, in dB-Hz. It describes the
    recording itself and does not depend on the FFT settings.
    """
    return float(np.sqrt(0.5 * 10 ** (-cn0_dbhz / 10) * rate / 2))
