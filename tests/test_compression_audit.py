"""Tests of the synthetic evaluation rule and paired aggregation."""
import unittest
from types import SimpleNamespace

import numpy as np

from audits.compression.experiment import CODECS, aggregate, cases, score, waveform


def track(times, freqs, shape="falling"):
    return SimpleNamespace(times=np.asarray(times), freqs=np.asarray(freqs), shape=shape)


class CompressionAuditTests(unittest.TestCase):
    def test_design_has_unique_cases_and_fixed_cells(self):
        design = list(cases())
        self.assertEqual(len(design), 48)
        self.assertEqual(len({c["id"] for c in design}), 48)
        for distance in (500, 1500, 3000):
            for cn0 in (9, 15, 21):
                self.assertEqual(sum(c.get("distance_m") == distance and
                                     c.get("cn0_dbhz") == cn0 for c in design), 4)
        for kind in ("noise", "stationary", "machinery"):
            self.assertEqual(sum(c["kind"] == kind for c in design), 4)

    def test_waveform_repeatability_and_normalization(self):
        case = next(cases())
        x = waveform(case)
        np.testing.assert_array_equal(x, waveform(case))
        self.assertEqual(x.size, 70 * 16000)
        self.assertTrue(np.isfinite(x).all())
        self.assertAlmostEqual(float(np.max(abs(x))), 0.95, places=6)

    def test_duplicate_frames_count_once_and_choose_closest_frequency(self):
        result = score([track([1, 2], [100.5, 101]),
                        track([1, 3], [100.1, 101.2]),
                        track([4], [100], "stationary")],
                       np.arange(5), np.full(5, 100), 2)
        self.assertEqual(result["matched_frames"], 3)
        self.assertEqual(result["coverage"], .6)
        self.assertEqual(result["best_single_trace_coverage"], .4)
        self.assertTrue(result["recovered"])
        self.assertAlmostEqual(result["matched_frequency_rms_hz"],
                               np.sqrt((.1**2 + 1**2 + 1.2**2) / 3))

    def test_strict_window_and_tolerance(self):
        frames = np.arange(41)
        matched = track([0, 1, 2, 40], [100, 101.5, 98.51, 100])
        result = score([matched], frames, np.full(frames.size, 100), 20)
        self.assertEqual(result["eligible_frames"], 39)
        self.assertEqual(result["matched_frames"], 1)
        self.assertFalse(result["recovered"])

    def test_empty_match_has_undefined_error_not_zero(self):
        result = score([], np.arange(5), np.full(5, 100), 2)
        self.assertEqual(result["coverage"], 0)
        self.assertIsNone(result["matched_frequency_rms_hz"])

    def test_not_on_grid_fails(self):
        with self.assertRaises(ValueError):
            score([track([1.1], [100])], np.arange(5), np.full(5, 100), 2)

    def test_aggregate_paired_gains_and_losses(self):
        records = []
        for variant in CODECS:
            for case, pcm_ok, codec_ok in (
                (dict(id="lost", kind="flyby", cn0_dbhz=9), True, False),
                (dict(id="gained", kind="flyby", cn0_dbhz=9), False, True),
            ):
                ok = pcm_ok if variant == "pcm" else codec_ok
                records.append(dict(case=case, variant=variant,
                                    coverage=float(ok), recovered=ok))
            records.append(dict(case=dict(id="noise", kind="noise"),
                                variant=variant, falling_tracks=int(variant != "pcm")))
        result = aggregate(records)
        self.assertEqual(result["aac64"]["paired_losses"], 1)
        self.assertEqual(result["aac64"]["paired_gains"], 1)
        self.assertEqual(result["pcm"]["paired_gains"], 0)
        self.assertEqual(result["opus24"]["negative_controls"]["noise"]["falling_tracks"], 1)
        with self.assertRaises(ValueError):
            aggregate(records[:-1])


if __name__ == "__main__":
    unittest.main()
