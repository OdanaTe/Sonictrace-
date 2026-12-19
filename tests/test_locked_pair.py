"""Checks for the synthetic two-event experiment, independent of peak linking."""

import numpy as np
import pytest

from scripts.score_locked_pair import (
    EVENTS, OFFSETS, PITCH_ERRORS, linear_templates, locked, scores, templates,
)
from sonictrace.synthetic import received_frequency


@pytest.mark.parametrize("event", EVENTS)
def test_arrival_clock_pitch_and_retarded_frequency(event):
    cpa, speed, distance, pitch = event
    heard_cpa = cpa + distance / 343
    times = heard_cpa + np.array([-5., 0., 4.])
    curves = templates(event, times)
    i, j = 15, 2
    expected = received_frequency(times - OFFSETS[i], pitch + PITCH_ERRORS[j],
                                  speed, distance, cpa)
    np.testing.assert_allclose(curves[i, j], expected, atol=1e-6, rtol=0)
    for predict in (templates, linear_templates):
        centre = predict(event, times)[OFFSETS == 0, :, 1]
        np.testing.assert_allclose(centre[0], pitch + PITCH_ERRORS)


def test_locked_clock_and_separate_pitches():
    a = np.zeros((len(OFFSETS), 9))
    b = np.zeros_like(a)
    a[OFFSETS == .5, 2] = 4
    b[OFFSETS == .5, 7] = 5
    b[OFFSETS == -1.5, 4] = 7
    b[OFFSETS == 2.5, 5] = 6
    b[OFFSETS == 0, 3] = 100  # Would win if event two moved the anchor.
    assert locked(a, b) == (.5, 4, 5, 7, 100)


def test_interpolate_and_keep_quiet_frames():
    data = np.array([[2., 6.], [-2., -2.], [3., 10.]])
    result = scores(np.array([10., 12.]), data, np.array([[11., 10., 12.]]))
    assert result[0] == pytest.approx((4 - 2 + 10) / 3)


@pytest.mark.parametrize("curve", [[9., 11.], [10., 13.], [np.nan, 11.], [10.]])
def test_reject_incomplete_support(curve):
    with pytest.raises(ValueError):
        scores(np.array([10., 12.]), np.ones((2, 2)), np.array([curve]))


def test_pair_ranking_with_a_gap_and_a_linear_control(capsys):
    from scripts.score_locked_pair import run

    run(1)
    rows = {line.split()[0]: line.split()
            for line in capsys.readouterr().out.splitlines()[1:]}
    assert rows["both"][-1] == "1/1"
    # Seed zero loses the timing comparison despite beating the linear model.
    assert rows["gaps"][-2:] == ["1/1", "0/1"]
    assert rows["linear"][-1] == "0/1"
