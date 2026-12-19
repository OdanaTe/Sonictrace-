"""Audit generic tonal-track reports. Does not classify sources or infer location."""
import argparse
from collections import Counter
import json
from math import isfinite
from pathlib import Path

def merged_duration(intervals):
    """Total covered wall-clock seconds, without counting overlap twice."""
    total=0.0
    end=None
    for start,stop in sorted(intervals):
        if stop<start:
            raise ValueError('Invalid interval')
        if end is None or start>end:
            total+=stop-start
            end=stop
        elif stop>end:
            total+=stop-end
            end=stop
    return total

def audit_record(record,onset):
    if record["status"]!="analysed":
        return {"file":record["file"],"status":record["status"],"role":record["role"]}
    duration=float(record["duration_s"])
    if not isfinite(duration) or duration<=0:
        raise ValueError("Expected positive finite recording duration")
    tracks=record["traces"]
    for trace in tracks:
        start,end=float(trace["start_s"]),float(trace["end_s"])
        if not (isfinite(start) and isfinite(end) and 0<=start<=end<=duration):
            raise ValueError(f"Invalid trace time in {record['file']}")
    f=[tr for tr in tracks if tr["shape"]=="falling"]
    intervals=[(tr["start_s"],tr["end_s"]) for tr in f]
    item={"file":record["file"],"role":record["role"],"status":"analysed",
          "duration_s":duration,"all_candidates":len(tracks),
          "shapes":dict(Counter(tr["shape"] for tr in tracks)),
          "falling_candidates":len(f),
          "falling_candidates_per_min":round(len(f)*60/duration,3),
          "falling_union_s":round(merged_duration(intervals),3),
          "falling_duration_fraction":round(merged_duration(intervals)/duration,4)}
    if record["role"]=="aircraft" and onset is not None:
        if not 0<=onset<duration:
            raise ValueError("Approximate labelled onset must be inside recording")
        after=[tr for tr in f if tr["end_s"]>onset]
        before=[tr for tr in f if tr["end_s"]<=onset]
        starts_after=[tr for tr in after if tr["start_s"]>=onset]
        crossing=[tr for tr in after if tr["start_s"]<onset]
        item.update({"approximate_label_onset_s":onset,
            "overlap_rule_candidates":len(after),
            "overlap_rule_met":bool(after),
            "entirely_before_onset":len(before),
            "start_at_or_after_onset":len(starts_after),
            "cross_label_boundary":len(crossing),
            "overlap_rule_candidate_ids":[tr["id"] for tr in after],
            "verified_aircraft_events":None})
    elif record["role"]=="traffic":
        item["potential_false_aircraft_flags_if_shape_used_as_label"]=len(f)
    return item

def audit_group(group,onset):
    records=[audit_record(rec,onset) for rec in group["records"]]
    controls=[rec for rec in records if rec["role"]=="traffic" and rec["status"]=="analysed"]
    control_seconds=sum(rec["duration_s"] for rec in controls)
    flags=sum(rec["falling_candidates"] for rec in controls)
    return {"sha":group["sha"],"records":records,
        "control_seconds":round(control_seconds,3),
        "control_falling_candidates":flags,
        "control_clips_with_falling":sum(rec["falling_candidates"]>0 for rec in controls),
        "control_clips_analysed":len(controls),
        "control_candidates_per_min":round(60*flags/control_seconds,3) if control_seconds else None}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixtures",type=Path,default=Path(__file__).with_name("fixtures.json"))
    p.add_argument("--approximate-onset",type=float,default=20.0,
                   help="Approximate lower bound on aircraft sound onset in the labelled jet recording")
    p.add_argument("--out",type=Path,default=Path("evaluation.json"))
    args=p.parse_args()
    fixtures=json.loads(args.fixtures.read_text())
    out={"interpretation":"Counts and temporal overlap are candidate-level diagnostics; none establish source identity or statistical error rates.",
         **{label:audit_group(group,args.approximate_onset) for label,group in fixtures.items()}}
    args.out.write_text(json.dumps(out,indent=2)+"\n")
    for label in fixtures:
        group=out[label]
        print(label,group["sha"])
        for row in group["records"]:
            if row["status"]!="analysed": continue
            print(" ",row["file"],row["shapes"],
                  "union seconds",row["falling_union_s"],
                  "overlaps labelled onset",row.get("overlap_rule_candidates","n/a"),
                  "start after",row.get("start_at_or_after_onset","n/a"))
        print("  control candidates/min",group["control_candidates_per_min"])
if __name__=="__main__":
    main()
