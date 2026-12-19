"""Experimental check: does a falling group look more like a fly-by or a machine?

**Status: not validated as a discriminator.** On held-out synthetic cases it
failed the pass rule set before the run (``docs/GROUPING.md``). Its label is
therefore advisory, and ``uncertain`` is an expected, honest outcome. It never
says "aircraft".

Two features, both from a group's traces (the detector itself is unchanged):

``shape_score``
    ln(RMS of a tanh fit / RMS of a straight-flight fit). Both models have
    four parameters. The straight-flight curve is the emission-time solution
    of :mod:`sonictrace.synthetic` (f0, speed, distance at closest approach,
    time of closest approach), not a shifted simple curve. Positive favours
    the fly-by shape, whose tails approach their limits slowly (as 1/t^2),
    against the quick, exponential tails of a tanh speed change.

``envelope_gain_db``
    How much better the loudness along the traces is explained by spreading,
    20 log10(d / r(t_e)) with r taken at emission time from the *fitted*
    geometry, than by constant loudness. One level per trace is free in both
    models, nothing else. A machine has no reason to be loudest where its
    pitch falls fastest, but one running down through a resonance can be.

Both features assume steady, straight flight in still air and a steady
source. Turning, braking or climbing aircraft, directional sources, ground
reflections and wind all bend these assumptions.
"""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares

from .synthetic import emission_time, received_frequency
from .traces import Trace, implied_speed

C = 343.0


@dataclass
class DiscriminatorSettings:
    """Thresholds chosen on the development cases only (docs/GROUPING.md)."""

    sigma_hz: float = 0.1          # assumed per-point frequency error
    flyby_shape: float = 0.5       # shape_score at or above: fly-by shape
    machine_shape: float = -0.5    # at or below: machine shape
    flyby_envelope_db: float = 0.3   # envelope_gain_db at or above: fly-by loudness
    machine_envelope_db: float = -0.5  # at or below: machine loudness


def _points(group, tracks):
    by_id = {t.id: t for t in tracks}
    t, f, n, snr, member = [], [], [], [], []
    for k, (tid, h) in enumerate(sorted(group.harmonics.items())):
        tr = by_id[tid]
        t.append(tr.times)
        f.append(tr.freqs / h)
        n.append(np.full(tr.times.size, float(h)))
        snr.append(tr.snr_db)
        member.append(np.full(tr.times.size, k))
    return tuple(map(np.concatenate, (t, f, n, snr, member)))


def _doppler(p, t):
    f0, v, log_d, tc = p
    return received_frequency(t, f0, v, np.exp(log_d), tc)


def _tanh(p, t):
    a, b, t0, log_w = p
    return a + b * np.tanh((t - t0) / np.exp(log_w))


def _fit(model, starts, lower, upper, t, f, w):
    best = None
    for p0 in starts:
        p0 = np.clip(p0, np.asarray(lower) + 1e-9, np.asarray(upper) - 1e-9)
        try:
            r = least_squares(lambda p: (model(p, t) - f) * w, p0,
                              bounds=(lower, upper), x_scale="jac", max_nfev=400)
        except ValueError:
            continue
        if np.all(np.isfinite(r.fun)) and (best is None or r.cost < best.cost):
            best = r
    return best


def assess(group, tracks, settings=None):
    """Features and an advisory label for one group.

    Labels: ``flyby-like``, ``machinery-like``, ``uncertain``, or
    ``not assessed`` when the group's fundamental track is not falling (a steady
    source in straight, level flight is only ever heard falling).
    """
    s = settings or DiscriminatorSettings()
    t, f, n, snr, member = _points(group, tracks)
    order = np.argsort(t)
    t, f, n, snr, member = t[order], f[order], n[order], snr[order], member[order]
    track = Trace(group.times, group.f0, group.snr_db, 1.0)
    shape = track.shape
    out = {"group_id": group.id, "shape": shape,
           "implied_speed_m_s": round(float(implied_speed(track.start_hz, track.end_hz)), 1)}
    if shape != "falling" or t.size < 12:
        out.update(label="not assessed", reasons=["fundamental track is not falling"
                                                  if shape != "falling" else "too few points"])
        return out

    w = n / s.sigma_hz
    k = max(1, t.size // 7)
    hi, lo = float(np.median(f[:k])), float(np.median(f[-k:]))
    span = t[-1] - t[0]
    slope_t = group.times[np.argmin(np.gradient(group.f0, group.times))]
    slope = max(abs(float(np.min(np.gradient(group.f0, group.times)))), 1e-3)

    v0 = float(np.clip(C * (hi - lo) / (hi + lo), 5, 300))
    f00 = 2 * hi * lo / (hi + lo)
    amp = f00 * C**2 / (C**2 - v0**2)
    d0 = float(np.clip(amp * v0**2 / (np.sqrt(C**2 - v0**2) * slope), 50, 20000))
    starts = [(f00, v, np.log(d), tc) for v in (v0, 0.6 * v0 + 2, min(1.5 * v0, 320))
              for d in (d0, d0 / 3, d0 * 3) for tc in (slope_t, (t[0] + t[-1]) / 2)]
    doppler = _fit(_doppler, starts, [0.3 * lo, 1.0, np.log(10.0), t[0] - span - 60],
                   [3 * hi, 330.0, np.log(50000.0), t[-1] + span + 60], t, f, w)
    w0 = (hi - lo) / 2 / slope
    tanh_starts = [((hi + lo) / 2, (lo - hi) / 2, tc, np.log(max(ww, 0.2)))
                   for tc in (slope_t, (t[0] + t[-1]) / 2) for ww in (w0, w0 / 3, w0 * 3)]
    tanh = _fit(_tanh, tanh_starts, [0.3 * lo, -3 * hi, t[0] - span - 60, np.log(0.05)],
                [3 * hi, 0.0, t[-1] + span + 60, np.log(10 * span + 10)], t, f, w)
    if doppler is None or tanh is None:
        out.update(label="uncertain", reasons=["a model fit failed"])
        return out

    rms_d = float(np.sqrt(np.mean(doppler.fun ** 2)))
    rms_t = float(np.sqrt(np.mean(tanh.fun ** 2)))
    shape_score = float(np.log(max(rms_t, 1e-9) / max(rms_d, 1e-9)))

    f0, v, log_d, tc = doppler.x
    d = float(np.exp(log_d))
    te = emission_time(t, v, d, tc)
    geo = -20 * np.log10(np.hypot(d, v * (te - tc)) / d)
    res_geo, res_flat = snr - geo, snr.copy()
    for m in np.unique(member):
        sel = member == m
        res_geo[sel] -= res_geo[sel].mean()
        res_flat[sel] -= res_flat[sel].mean()
    gain = float(np.sqrt(np.mean(res_flat ** 2)) - np.sqrt(np.mean(res_geo ** 2)))

    out.update(
        shape_score=round(shape_score, 3),
        envelope_gain_db=round(gain, 3),
        straight_flight_fit={"f0_hz": round(float(f0), 3), "speed_m_s": round(float(v), 1),
                             "distance_m": round(d, 0), "t_cpa_emit_s": round(float(tc), 2),
                             "rms_sigma": round(rms_d, 2)},
        tanh_fit_rms_sigma=round(rms_t, 2),
    )
    reasons = [f"straight-flight fit RMS {rms_d:.2f} sigma, tanh {rms_t:.2f} sigma "
               f"(shape score {shape_score:+.2f})",
               f"spreading loss explains loudness {gain:+.2f} dB better than constant"]
    if shape_score <= s.machine_shape or gain <= s.machine_envelope_db:
        label = "machinery-like"
    elif shape_score >= s.flyby_shape and gain >= s.flyby_envelope_db:
        label = "flyby-like"
    else:
        label = "uncertain"
    out.update(label=label, reasons=reasons)
    return out
