import numpy as np
import pytest

from scripts import check_pair_evidence as study
from scripts import score_locked_pair as base


def test_each_control_optimises_its_own_pitch_and_allowed_clock():
    a = np.zeros((5, 9, 9))
    b = np.zeros_like(a)
    for i, value in enumerate([9, 1, 3, 7, 8]):
        a[i, i, i] = value
        b[i, :, i] = value
    b[0, 4, 0] = 17
    first, second = study.contrasts(a, b)
    assert first == 4
    np.testing.assert_array_equal(second, [4]*4 + [12] + [4]*4)


def test_only_locked_evidence_counts_and_ties_fail():
    assert study.passes((True, 3, 4, 99), (1, 2))
    assert not study.passes((False, 3, 4, 99), (1, 2))
    assert not study.passes((True, 1, 4, 99), (1, 2))
    assert not study.passes((True, 3, 2, 99), (1, 2))


def test_complementary_events_have_identical_noise_and_timing():
    def sample(case):
        return study.audio(case, 42)
    np.testing.assert_allclose(sample('first_only') + sample('second_only'),
                               sample('both') + sample('noise'), atol=1e-12)
    with pytest.raises(ValueError):
        sample('bad')


@pytest.mark.parametrize('case', ['noise', 'gaps', 'smooth', 'late'])
def test_cropped_frames_preserve_original_decision(case):
    x = study.audio(case, 42)
    models = study.models()
    s = base.compute_spectrogram(x, base.RATE, window_s=1, hop_s=.25,
                                 fmin=50, fmax=210)
    windows = [(abs(s.times - centre) <= 10, d, line)
               for centre, (_, d, line) in zip((18, 60), models)]
    expected = base.compare(s, windows)[-1]
    assert study.measure(x, models)[0] == expected
