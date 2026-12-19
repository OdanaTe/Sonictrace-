"""Reproduce a track gap semantics problem in the supplied Phase 1 prototype."""
import argparse
from pathlib import Path
import sys
import numpy as np

parser=argparse.ArgumentParser()
parser.add_argument("--repo",required=True,type=Path)
args=parser.parse_args()
sys.path.insert(0,str(args.repo.resolve()))
from sonictrace.spectrogram import Spectrogram
from sonictrace.traces import find_traces,TraceSettings

times=np.arange(0,25,.25)
freqs=np.arange(95.,105.25,.25)
snr=np.full((len(times),len(freqs)),-30.)
snr[(times<=10)|(times>=11.75),20]=20
spec=Spectrogram(times,freqs,np.ones_like(snr),snr,2.,.25)
traces=find_traces(spec,TraceSettings(max_gap_s=1.5,min_duration_s=1.))
gaps=[float(np.diff(tr.times).max()) for tr in traces if len(tr.times)>1]
print("Maximum permitted peak-to-peak time gap: 1.5 s")
print("Observed maximum peak-to-peak gap:",max(gaps,default=0),"s")
if any(gap>1.5 for gap in gaps):
    print("FAIL: track links across a gap larger than the configured value.")
    sys.exit(1)
print("PASS: track gap bound respected.")
