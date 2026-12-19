"""The experimental fly-by/machine check (docs/GROUPING.md).

These tests check the calculations on clean, ideal traces. They do not show
that the check works: on held-out synthetic cases it failed its pass rule.
"""

import numpy as np
import pytest

from sonictrace import scenes as S
from sonictrace.discriminator import assess
from sonictrace.grouping import group_traces


def assessed(segments):
    tracks, _ = S.ideal_tracks(segments, noise_hz=0.05)
    result = group_traces(tracks)
    assert len(result.groups) == 1
    return assess(result.groups[0], tracks)


def test_clean_straight_flyby_is_flyby_like_and_its_geometry_is_recovered():
    fb = S.FlyBy(95.0, 90.0, 1500.0, 70.0, (1.0, 0.6))
    out = assessed([(fb, 1, 20, 130), (fb, 2, 20, 130)])
    assert out["label"] == "flyby-like"
    fit = out["straight_flight_fit"]
    assert fit["f0_hz"] == pytest.approx(95.0, rel=0.01)
    assert fit["speed_m_s"] == pytest.approx(90.0, rel=0.05)
    assert fit["distance_m"] == pytest.approx(1500.0, rel=0.10)
    # The fitted closest approach is at emission time, not when it is heard.
    assert fit["t_cpa_emit_s"] == pytest.approx(70.0, abs=1.0)
    assert out["envelope_gain_db"] > 0.3


def test_machine_slowing_and_quietening_is_machinery_like():
    m = S.linear_rundown(120.0, 90.0, 40.0, 80.0, harmonics=(1.0, 0.6))
    m.loudness = lambda t: m.rate(t) / 120.0
    out = assessed([(m, 1, 20, 110), (m, 2, 20, 110)])
    assert out["label"] == "machinery-like"
    assert out["envelope_gain_db"] < 0


def test_machine_with_doppler_shaped_pitch_and_loudness_is_not_rejected():
    """The check's blind spot: a machine that copies both features passes.

    Its pitch and loudness follow a fly-by exactly, so it must not be called
    machinery-like. This is why a label is never proof.
    """
    fb = S.FlyBy(95.0, 90.0, 1500.0, 70.0)
    mimic = S.Machine(fb.frequency, loudness=fb.envelope)
    out = assessed([(mimic, 1, 20, 130)])
    assert out["label"] == "flyby-like"


def test_groups_that_do_not_fall_are_not_assessed():
    rising = S.Machine(lambda t: 80.0 + 0.2 * t)
    assert assessed([(rising, 1, 10, 100)])["label"] == "not assessed"
    hum_tracks, _ = S.ideal_tracks([(S.steady(60.0), 1, 0, 100)])
    g = group_traces(hum_tracks).groups[0]
    assert assess(g, hum_tracks)["label"] == "not assessed"


def test_features_are_finite_and_reasons_given():
    fb = S.FlyBy(70.0, 60.0, 2500.0, 75.0)
    out = assessed([(fb, 1, 20, 140)])
    assert np.isfinite(out["shape_score"]) and np.isfinite(out["envelope_gain_db"])
    assert len(out["reasons"]) == 2
