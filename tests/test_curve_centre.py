"""Where is closest approach on a heard Doppler curve? (see docs/RESEARCH.md)"""

import numpy as np
import pytest

from sonictrace.synthetic import received_frequency

C = 343.0


@pytest.mark.parametrize("f0, v, d", [(112.6, 136.8, 6089.6), (126.0, 103.5, 3637.5)])
def test_steepest_point_is_emission_time_not_heard_time(f0, v, d):
    t = np.linspace(-60, 60, 12001)  # t = 0 is closest approach at the aircraft
    heard = received_frequency(t, f0, v, d, c=C)
    steepest = t[np.gradient(heard, t).argmin()]
    assert steepest == pytest.approx(0.0, abs=0.05)
    # The sound made at closest approach arrives d/c later, at exactly f0.
    assert received_frequency(d / C, f0, v, d, c=C) == pytest.approx(f0, abs=1e-3)
    # The curve is point-symmetric about t = 0, where f = f0 / (1 - M^2).
    centre = f0 / (1 - (v / C) ** 2)
    assert np.allclose(heard + heard[::-1], 2 * centre, atol=1e-3)
