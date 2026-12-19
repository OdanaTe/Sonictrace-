"""Offline checks. No downloaded media or numerical fit is needed."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import unittest
import numpy as np

from audits.field_links import replay as r


class FieldLinkTests(unittest.TestCase):
    def test_continuity_requires_distinct_centres_at_both_ends(self):
        self.assertTrue(r.spans([*r.GRID[:32], 450.]))
        self.assertFalse(r.spans([*r.GRID[:31], 450., 450.]))
        self.assertFalse(r.spans(r.GRID[5:]))

    def test_uniform_tone_is_one_link(self):
        links = r.link(r.GRID, np.full(41, 115.), .25, 1.)
        self.assertEqual(len(links), 1)
        np.testing.assert_array_equal(links[0].times, r.GRID)

    def test_different_sources_can_be_joined(self):
        self.assertFalse(r.switch_control(.25, 1.)["joined"])
        self.assertTrue(r.switch_control(.25, 2.5)["joined"])

    def test_duplicate_contact_is_rejected(self):
        sources = json.loads((r.DOC/"sources.json").read_text())
        rows = json.loads((r.DOC/"results.json").read_text())["recordings"]
        dev = next(row for row in rows if row["role"] == "development")
        hits = dev["1s"]["lower"]["links"][0]["matched_s"]
        hits.append(hits[-1])
        with self.assertRaisesRegex(ValueError, "invalid link"):
            r.verify_fields(sources, rows)

    def test_archive_reproduces(self):
        output = StringIO()
        with redirect_stdout(output):
            r.main()
        archive = Path("audits/field_links/replay.json")
        self.assertEqual(json.loads(output.getvalue()), json.loads(archive.read_text()))
