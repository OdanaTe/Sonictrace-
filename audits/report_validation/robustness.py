"""Independent synthetic tonal-tracking stress tests (no location inference).

Usage: python robustness.py --repo /path/to/extracted/sonictrace --out results.json
Requires numpy, scipy, ffmpeg (AAC case optional). All clips are synthetic.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--out",type=Path,default=Path("results.json"))
    p.add_argument("--trials",type=int,default=3)
    args=p.parse_args()
    sys.path.insert(0,str(args.repo.resolve()))
    from sonictrace.spectrogram import compute_spectrogram
    from sonictrace.traces import find_traces
    from scipy.io.wavfile import read,write

    rate=2000
    t=np.arange(60*rate)/rate
    # Generic falling tone, not a physical aircraft/observer model.
    f=115-18*np.tanh((t-30)/10)
    tone=np.sin(2*np.pi*np.cumsum(f)/rate)
    envelope=np.ones(t.size)
    envelope[(t>27)&(t<31)]=0
    truth= f
    cases=["white noise","colored noise","gusts","overlapping tone",
           "dropout","AAC compression","noise only","stationary tone only",
           "non-aircraft pitch glide only"]
    results=[]
    for case in cases:
        for seed in range(args.trials):
            rng=np.random.default_rng(seed+729)
            white=rng.normal(size=t.size)
            white=white/np.std(white)
            noise=white*2
            colored=sosfilt(butter(2,180,fs=rate,output="sos"),white)
            colored=colored/np.std(colored)*2
            has_target=case in cases[:6]
            x=tone+noise
            if case=="colored noise":
                x=tone+colored
            elif case=="gusts":
                x=tone+colored*(1+4*np.exp(-((t-30)/4)**2))
            elif case=="overlapping tone":
                interference=np.sin(2*np.pi*np.cumsum(90+0.8*t)/rate)
                x=tone+interference*1.4+noise
            elif case=="dropout":
                x=tone*envelope+noise
            elif case=="noise only":
                x=colored
            elif case=="stationary tone only":
                x=np.sin(2*np.pi*100*t)+noise
            elif case=="non-aircraft pitch glide only":
                x=np.sin(2*np.pi*np.cumsum(140-0.6*t)/rate)+noise
            if case=="AAC compression":
                if not shutil.which("ffmpeg"):
                    results.append(dict(case=case,seed=seed,skipped="ffmpeg not found"))
                    continue
                with tempfile.TemporaryDirectory(dir=args.out.resolve().parent) as folder:
                    inp=Path(folder)/"in.wav"; enc=Path(folder)/"encoded.m4a"; dec=Path(folder)/"dec.wav"
                    write(inp,rate,(x/max(np.max(np.abs(x)),1)).astype(np.float32))
                    cmd=["ffmpeg","-v","error","-y"]
                    subprocess.run(cmd+["-i",str(inp),"-ar","16000","-c:a","aac","-b:a","24k",str(enc)],check=True)
                    subprocess.run(cmd+["-i",str(enc),"-ac","1","-ar",str(rate),"-c:a","pcm_f32le",str(dec)],check=True)
                    _,x=read(dec)
            start=time.perf_counter()
            spec=compute_spectrogram(x,rate)
            traces=find_traces(spec)
            matched_frames=set()
            matching_lengths=[]
            false_falling=0
            for tr in traces:
                indices=np.rint((tr.times-spec.times[0])/spec.hop_s).astype(int)
                actual=np.interp(tr.times,t,truth)
                good=(np.abs(tr.freqs-actual)<=1.0)
                if has_target and tr.shape=="falling" and good.mean()>=0.8:
                    matched_frames.update(indices[good].tolist())
                    matching_lengths.append(int(sum(good)))
                elif tr.shape=="falling":
                    false_falling+=1
            results.append(dict(case=case,seed=seed,target_present=has_target,
                 trace_count=len(traces),falling_count=sum(tr.shape=="falling" for tr in traces),
                 target_coverage=round(len(matched_frames)/len(spec.times),3) if has_target else None,
                 target_fragments=len(matching_lengths) if has_target else None,
                 longest_fragment_share=round(max(matching_lengths,default=0)/len(spec.times),3) if has_target else None,
                 additional_falling_candidates=false_falling,
                 seconds=round(time.perf_counter()-start,3)))
    args.out.write_text(json.dumps({"trials":args.trials,"rate":rate,"duration_s":60,"notes":"Synthetic generic tone only. No source identification or location inference. Coverage: share of frames matched by falling traces within 1 Hz, traces must be >=80% matched. AAC round-trip 24 kbps at 16 kHz; codec delay not separately calibrated. No confidence interpretation.","results":results},indent=2)+"\n")
    for case in cases:
        rows=[r for r in results if r["case"]==case and "skipped" not in r]
        if not rows: continue
        cov=[r["target_coverage"] for r in rows if r["target_coverage"] is not None]
        frag=[r["target_fragments"] for r in rows if r["target_fragments"] is not None]
        print(f"{case:30} coverage={np.mean(cov):.1%}" if cov else f"{case:30} coverage=n/a",f" fragments={frag or 'n/a'}  additional falling={sum(r['additional_falling_candidates'] for r in rows)}",flush=True)

if __name__=="__main__": main()
