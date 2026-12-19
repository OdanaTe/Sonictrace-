"""Regression checks for the paired window experiment's scoring rule."""
import unittest
from types import SimpleNamespace

import numpy as np

from audits.window_check.compare import CENTRE, signal, spans
from sonictrace.synthetic import received_frequency


class WindowCheckTests(unittest.TestCase):
    def setUp(self):
        self.case = (95., 70., 500., CENTRE)

    def trace(self, dt, factor=1., shape="falling"):
        t = dt + CENTRE
        return SimpleNamespace(times=t, freqs=factor*received_frequency(t, *self.case),
                               shape=shape)

    def test_both_hops_and_separate_harmonics(self):
        for hop in (.25, .125):
            tr = self.trace(np.arange(-5, 5 + hop, hop), 2)
            self.assertTrue(spans(tr, self.case, 2, hop))
            self.assertFalse(spans(tr, self.case, 1, hop))

    def test_coverage_boundary(self):
        t = np.linspace(-5., 5., 41)
        self.assertTrue(spans(self.trace(np.delete(t, np.arange(10, 18))), self.case, 1, .25))
        self.assertFalse(spans(self.trace(np.delete(t, np.arange(10, 19))), self.case, 1, .25))

    def test_edges_required(self):
        self.assertFalse(spans(self.trace(np.arange(-3.75, 5.25, .25)), self.case, 1, .25))

    def test_shape_and_missing_support(self):
        tr = self.trace(np.linspace(-5, 5, 41), shape="irregular")
        self.assertFalse(spans(tr, self.case, 1, .25))
        self.assertFalse(spans(self.trace(np.arange(7., 12., .25)), self.case, 1, .25))

    def test_reproducible_inputs(self):
        x, a = signal("fast", 15, 3)
        y, b = signal("fast", 15, 3)
        self.assertEqual(a, b)
        np.testing.assert_array_equal(x, y)
        self.assertIsNone(signal("machine", 15, 3)[1])
