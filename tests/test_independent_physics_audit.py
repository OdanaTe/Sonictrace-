"""Tests of the independent synthetic diagnostic, not of a repaired model."""
import unittest
import numpy as np
from sonictrace.physics import Air, polynomial
from audits.physics.verify import (arrival, independent_emission, phase_frequency,
                                   check_clean, check_shadow, F0)


class TestIndependentAudit(unittest.TestCase):
    def test_bisection_stationary_source(self):
        path = polynomial([[0, 0, 343]], 0, 20)
        t = np.array([1., 2., 19., 21.])
        np.testing.assert_allclose(independent_emission(path, t), t-1, atol=1e-12)

    def test_outside_arrival_interval_rejected(self):
        path = polynomial([[0, 0, 343]], 0, 20)
        with self.assertRaises(ValueError):
            independent_emission(path, [0.])

    def test_phase_reference_overhead_receding_source(self):
        path = polynomial([[0, 0, 343], [0, 0, 34.3]], 0, 20)
        te = np.array([1., 2., 10.])
        np.testing.assert_allclose(phase_frequency(path, te), F0/1.1, atol=1e-7)

    def test_clean_numeric_agreement(self):
        rows = check_clean()
        self.assertEqual(len(rows), 8)
        self.assertLess(max(r["max_emission_error_s"] for r in rows), 1e-9)
        self.assertLess(max(r["max_frequency_error_hz"] for r in rows), 1e-6)

    def test_independent_shadow_reference(self):
        result = check_shadow()
        self.assertGreater(result["minimum_ray_height_m"], 0)
        self.assertFalse(result["expected_shadow"])
        # Do not assert the upstream shadow flag: it should be corrected.


if __name__ == "__main__":
    unittest.main()
