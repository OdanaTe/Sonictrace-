"""Describe co-movement of contemporaneous tonal tracks; not source identification.

No locations, aircraft identities or motion parameters are inferred. Results are
diagnostic measurements only: similar pitch movement is not proof of common origin.
"""
import argparse
import csv
from itertools import combinations
import json
from pathlib import Path
import numpy as np

def corr(a,b):
    if len(a)<3 or np.std(a)<1e-9 or np.std(b)<1e-9:
        return None
    return float(np.clip(np.corrcoef(a,b)[0,1],-1,1))

def residual(t,values):
    x=t-t.mean()
    return values-np.polyval(np.polyfit(x,values,1),x)

def compare_tracks(first,second,min_shared_s=5.0,min_points=20):
    """Compare only timestamps present in both traces; no gap interpolation."""
    times=np.array(sorted(set(first)&set(second)),dtype=float)
    if len(times)<min_points or times[-1]-times[0]<min_shared_s:
        return None
    a=np.array([first[t] for t in times],dtype=float)
    b=np.array([second[t] for t in times],dtype=float)
    if np.any(a<=0) or np.any(b<=0) or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        raise ValueError("Frequencies must be positive finite values")
    # Log frequency differences are fractional pitch changes; express as cents.
    cents=1200/np.log(2)
    p=cents*np.log(a/np.median(a));q=cents*np.log(b/np.median(b))
    delta=p-q
    residual_p,residual_q=residual(times,p),residual(times,q)
    span=max(times[-1]-times[0],np.finfo(float).eps)
    c=corr(p,q);d=corr(residual_p,residual_q)
    return {"shared_frames":len(times),
            "shared_span_s":round(float(span),3),
            "median_frequency_ratio":round(float(np.median(b/a)),5),
            "relative_pitch_difference_rms_cents":round(float(np.sqrt(np.mean(delta**2))),4),
            "relative_pitch_difference_mad_cents":round(float(np.median(np.abs(delta-np.median(delta)))),4),
            "pitch_correlation":round(c,4) if c is not None else None,
            "detrended_pitch_correlation":round(d,4) if d is not None else None,
            "pitch_std_cents":[round(float(np.std(p)),4),round(float(np.std(q)),4)],
            "detrended_std_cents":[round(float(np.std(residual_p)),4),round(float(np.std(residual_q)),4)]}

def analyze_folder(folder,shapes=("falling",)):
    report=json.loads((folder/"report.json").read_text())
    selected={int(t["id"]):t for t in report["traces"] if t["shape"] in shapes}
    tracks={k:{} for k in selected}
    with (folder/"traces.csv").open(newline="") as stream:
        for point in csv.DictReader(stream):
            i=int(point["trace_id"])
            if i in tracks:
                t=float(point["time_s"])
                if t in tracks[i]:
                    raise ValueError(f"Duplicate timestamp for trace {i}")
                tracks[i][t]=float(point["frequency_hz"])
    pairs=[]
    for a,b in combinations(sorted(tracks),2):
        row=compare_tracks(tracks[a],tracks[b])
        if row is not None:
            pairs.append({"trace_ids":[a,b],**row})
    return {"file":report["input"]["name"],"selected_shapes":list(shapes),
            "tracks_selected":len(selected),"pairs_possible":len(selected)*(len(selected)-1)//2,
            "pairs_with_sufficient_overlap":len(pairs),
            "pairs":sorted(pairs,key=lambda p:p["relative_pitch_difference_rms_cents"])}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixtures",type=Path,default=Path(__file__).with_name("fixtures"))
    p.add_argument("--out",type=Path,default=Path("report.json"))
    p.add_argument("--shapes",nargs="+",default=["falling"])
    a=p.parse_args()
    reports=[analyze_folder(folder,tuple(a.shapes)) for folder in sorted(a.fixtures.iterdir()) if folder.is_dir()]
    a.out.write_text(json.dumps({"limitation":"Descriptive pitch co-movement metrics, not unique sources, motion, or calibrated confidence. Correlation may arise from unrelated sounds, coincident trends, or overlapping STFT windows.","recordings":reports},indent=2)+"\n")
    for report in reports:
        print(report["file"],report["tracks_selected"],"tracks,",report["pairs_with_sufficient_overlap"],"overlapping pairs")
        for pair in report["pairs"][:10]:
            print(" ",pair["trace_ids"],"RMS difference",pair["relative_pitch_difference_rms_cents"],"cents",
                  "correlation",pair["pitch_correlation"],"detrended",pair["detrended_pitch_correlation"])
if __name__=="__main__":
    main()
