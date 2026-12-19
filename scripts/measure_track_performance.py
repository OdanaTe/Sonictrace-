"""Compare the legacy and updated trace-only routines on generic synthetic tones."""
import argparse
import csv,json
from pathlib import Path
from time import perf_counter
from statistics import median
from collections import defaultdict
import importlib.util,sys
import numpy as np

def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m)
    return m

def time_call(fn,reps=3):
    values=[]; ans=None
    for _ in range(reps):
        start=perf_counter();ans=fn();values.append(perf_counter()-start)
    return median(values),ans

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--updated",type=Path,required=True)
    p.add_argument("--fixtures",type=Path,required=True)
    p.add_argument("--out",type=Path,default=Path("performance.json"))
    a=p.parse_args()
    old=module("old_traces",a.baseline);new=module("new_traces",a.updated)
    checks=0
    for file in sorted(a.fixtures.glob("*/traces.csv")):
        tracks=defaultdict(list)
        with file.open(newline="") as fd:
            for row in csv.DictReader(fd):
                tracks[int(row["trace_id"])].append((float(row["time_s"]),float(row["frequency_hz"]),float(row["snr_db"])))
        for points in tracks.values():
            t,f,s=np.array(points).T
            assert old.Trace(t,f,s,1.).summary()==new.Trace(t,f,s,1.).summary(),(file,points[0])
            checks+=1
    rows=[]
    for n in (240,14400,28800):
        t=np.arange(n)*.25
        f=105+np.sin(t*.14)*1.5+.1*np.sin(t*2)
        x=old.Trace(t,f,np.zeros_like(t),1.);y=new.Trace(t,f,np.zeros_like(t),1.)
        old_time,old_result=time_call(lambda:x.steepest,3)
        new_time,new_result=time_call(lambda:y.steepest,3)
        assert old_result==new_result
        track={"t":t.tolist(),"f":f.tolist()}
        def predicts(fn):
            return [fn(track,t[-1]+.25,2.5) for _ in range(200)]
        op,aa=time_call(lambda:predicts(old._predict),3);np_,bb=time_call(lambda:predicts(new._predict),3)
        assert aa==bb
        rows.append({"points":n,"seconds_of_trace":n*.25,
                     "steepest_baseline_s":old_time,"steepest_updated_s":new_time,
                     "steepest_speedup":old_time/new_time,
                     "predict_200_baseline_s":op,"predict_200_updated_s":np_,
                     "predict_speedup":op/np_})
        print(n,"points: steepest",round(old_time,3),"->",round(new_time,3),
              "s; predictor",round(op,3),"->",round(np_,3),"s",flush=True)
    out={"real_trace_summaries_exactly_equal":checks,
          "timings":"3-run median on this worker; predictor uses 200 calls; not end-to-end processing time",
          "results":rows}
    a.out.write_text(json.dumps(out,indent=2)+"\n")
    print("Exact match of",checks,"real trace summaries",flush=True)
if __name__=="__main__":
    main()
