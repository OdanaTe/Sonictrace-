"""Checks for the independent continuity and model comparison experiments."""
import unittest
from types import SimpleNamespace

import numpy as np
from audits.reliability import study as s, holdout as h
from audits.reliability.ambiguity import compare_sources
from sonictrace.synthetic import received_frequency


class ReliabilityTests(unittest.TestCase):
    def test_known_frequency_by_differencing_independent_delay(self):
        p, _ = s.parameters(5)
        for kind in ("close", "distant"):
            other = received_frequency(s.GRID, p["f0"], p["speed"], p[kind], s.CPA)
            np.testing.assert_allclose(other, s.predicted(p, kind), rtol=0, atol=2e-6)

    def test_exact_counterexample(self):
        for i in (0, 19, 63):
            check = compare_sources(i)
            self.assertGreater(check["stationary_min_hz"], 0)
            self.assertLess(check["max_abs_sample_error"], 1e-8)
            self.assertLess(check["max_fundamental_error_hz"], 1e-8)

    def test_stationary_integral_and_endpoints(self):
        ref = np.linspace(130., 82., 41)
        curves = h.alternatives(ref)
        for j, tau in enumerate(h.TAUS):
            for kind, row in (("smooth", j+1), ("linear", 0)):
                def phase(dt):
                    return s.stationary_cycles(kind, s.GRID+dt, ref[[0,-1]], tau)
                derivative = (phase(1e-5) - phase(-1e-5)) / 2e-5
                np.testing.assert_allclose(derivative, curves[row], rtol=0, atol=3e-5)
                np.testing.assert_allclose(curves[row, [0, -1]], ref[[0, -1]])

    def test_no_duplicate_frames_or_mixed_harmonics(self):
        ref = np.linspace(120., 80., 41)
        def track(indices, factor):
            return SimpleNamespace(times=s.GRID[indices], shape="falling",
                                   freqs=ref[indices] * factor)
        keep = np.r_[0:16, 24:41]
        self.assertTrue(s.spans(track(keep, 2), ref))
        self.assertFalse(s.spans(track(np.r_[keep[:-2],0,0,0], 1), ref))
        self.assertFalse(s.spans(track(np.arange(41), np.r_[np.ones(21), 2*np.ones(20)]), ref))
        self.assertFalse(s.spans(track(np.arange(5,41), 1), ref))

    def test_paired_change(self):
        d = s.compare([0, 1, 0, 0], [1, 0, 1, 0], np.array([[0,1,2,3]]))
        self.assertEqual((d["gains"], d["losses"]), (2, 1))
        self.assertEqual(d["change"], .25)
        self.assertEqual(d["paired95"], [.25, .25])
        self.assertGreater(s.wilson(0, 64)[1], .05)
        self.assertLess(s.wilson(64, 64)[0], .95)

    def test_invalid_pair_sets(self):
        with self.assertRaises(ValueError):
            s.summarize([])
        with self.assertRaises(ValueError):
            h.summarize([])

    def test_no_audio_overlap_between_fit_and_test(self):
        self.assertGreater(abs(s.GRID[h.FIT, None]-s.GRID[None, h.TEST]).min(), 1.)
        self.assertEqual((h.FIT.sum(), h.TEST.sum()), (14, 17))

    def test_no_choice_leakage_from_scoring_frames(self):
        values = np.zeros((3, 41))
        values[2, h.FIT] = 2
        values[1, h.TEST] = 100
        values[0, h.TEST] = 1
        self.assertEqual(h.compare(values), (2, 1., -99.))
        values[2, h.FIT] = 0
        self.assertEqual(h.compare(values)[0], 1)

    def test_interpolation_and_decibel_mean(self):
        freqs = np.arange(20., 300.)
        spec = SimpleNamespace(times=s.GRID, freqs=freqs,
                               snr_db=np.tile(freqs, (41,1)))
        ref = np.linspace(125.5, 78.4, 41)
        score = h.scores(spec, np.vstack([ref, ref]))
        np.testing.assert_allclose(score[0], 1.5*ref)
        self.assertAlmostEqual(s.energy(spec, ref), score[0].mean())
