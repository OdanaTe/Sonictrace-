import json
from pathlib import Path
import unittest
from evaluate_reports import merged_duration,audit_record,audit_group

def trace(i,a,b,shape="falling"):
    return {"id":i,"start_s":a,"end_s":b,"shape":shape}

class AuditTests(unittest.TestCase):
    def test_union_overlaps(self):
        self.assertEqual(merged_duration([(0,4),(2,6),(9,12),(11,14)]),11)
    def test_union_empty(self):
        self.assertEqual(merged_duration([]),0)
    def test_invalid_interval(self):
        with self.assertRaises(ValueError):
            merged_duration([(3,1)])
    def test_temporal_rules(self):
        r={"file":"fake.wav","role":"aircraft","duration_s":60,"status":"analysed",
           "traces":[trace(1,1,19),trace(2,1,21),trace(3,20,30),trace(4,23,29),
                     trace(5,25,35,"stationary")]}
        a=audit_record(r,20)
        self.assertEqual(a["overlap_rule_candidates"],3)
        self.assertEqual(a["start_at_or_after_onset"],2)
        self.assertEqual(a["cross_label_boundary"],1)
        self.assertEqual(a["entirely_before_onset"],1)
        self.assertIsNone(a["verified_aircraft_events"])
    def test_unanalysed_control_excluded(self):
        group={"sha":"example","records":[{"file":"x","role":"traffic","status":"missing"},
               {"file":"y","role":"traffic","status":"analysed","duration_s":30,
                "traces":[trace(1,0,20)]}]}
        a=audit_group(group,20)
        self.assertEqual(a["control_clips_analysed"],1)
        self.assertEqual(a["control_candidates_per_min"],2)
    def test_out_of_bounds(self):
        with self.assertRaises(ValueError):
            audit_record({"file":"x","role":"traffic","status":"analysed","duration_s":60,
                          "traces":[trace(0,55,65)]},20)
    def test_real_snapshot_regression(self):
        path=Path(__file__).with_name("fixtures.json")
        data=json.loads(path.read_text())
        for group in data.values():
            a=audit_group(group,20)
            self.assertEqual(a["control_falling_candidates"],3)
            self.assertEqual(a["control_clips_analysed"],2)
            self.assertEqual(a["records"][0]["start_at_or_after_onset"],0)
if __name__=="__main__":
    unittest.main()
