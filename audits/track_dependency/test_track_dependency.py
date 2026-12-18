import unittest
import numpy as np
from pathlib import Path
from track_dependency import compare_tracks, analyze_folder

def trace(t,f):
    return dict(zip(t,f))

class DependencyTests(unittest.TestCase):
    def setUp(self):
        self.t=np.arange(0,30,.25)
        self.d=.03*self.t/30+.002*np.sin(self.t*1.5)
        self.a=trace(self.t,100*np.exp(self.d))
    def test_scaled_copy(self):
        b=trace(self.t,180*np.exp(self.d))
        r=compare_tracks(self.a,b)
        self.assertAlmostEqual(r["median_frequency_ratio"],1.8,places=5)
        self.assertAlmostEqual(r["relative_pitch_difference_rms_cents"],0,places=4)
        self.assertAlmostEqual(r["detrended_pitch_correlation"],1,places=4)
    def test_similar_trend_different_wobble(self):
        b=trace(self.t,180*np.exp(.03*self.t/30+.002*np.sin(self.t*2.3)))
        r=compare_tracks(self.a,b)
        self.assertGreater(r["pitch_correlation"],.9)
        self.assertLess(abs(r["detrended_pitch_correlation"]),.2)
    def test_stationary(self):
        a=trace(self.t,np.full_like(self.t,100))
        b=trace(self.t,np.full_like(self.t,200))
        self.assertIsNone(compare_tracks(a,b)["pitch_correlation"])
    def test_little_shared_time(self):
        b=trace(self.t+100,180*np.exp(self.d))
        self.assertIsNone(compare_tracks(self.a,b))
    def test_no_interpolation_across_gaps(self):
        b=trace(self.t[::7],180*np.exp(self.d[::7]))
        self.assertIsNone(compare_tracks(self.a,b))
    def test_invalid_freq(self):
        b=trace(self.t,np.zeros_like(self.t))
        with self.assertRaises(ValueError):
            compare_tracks(self.a,b)
    def test_real_positive_candidate_and_machine_control_are_both_dependent(self):
        root=Path(__file__).with_name("fixtures")
        for name in ("Jet_airliner_overhead","Propeller_plane_and_birds_singing"):
            result=analyze_folder(root/name)
            self.assertEqual(result["tracks_selected"],5)
            self.assertEqual(result["pairs_with_sufficient_overlap"],10)
            self.assertTrue(all(pair["detrended_pitch_correlation"]>0.85 for pair in result["pairs"]))
        # This asserts repeatability of the snapshots, not a classification threshold.
if __name__=="__main__":
    unittest.main()
