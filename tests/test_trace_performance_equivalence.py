"""Keep the fast path numerically equivalent to the original trace calculations."""
import unittest
import numpy as np
from unittest.mock import patch
from sonictrace.traces import Trace, _predict, find_traces
from sonictrace.spectrogram import Spectrogram

def old_steepest(times,freqs):
    best=(float(times[0]),0.0)
    for t in times:
        sel=np.abs(times-t)<=1.25
        if sel.sum()>=5:
            slope=np.polyfit(times[sel]-t,freqs[sel],1)[0]
            if slope<best[1]:
                best=(float(t),float(slope))
    return best

def old_predict(track,t,history_s):
    times,freqs=np.array(track["t"]),np.array(track["f"])
    recent=times>times[-1]-history_s
    times,freqs=times[recent],freqs[recent]
    if times.size<5 or times[-1]-times[0]<0.5*history_s:
        return freqs[-1]
    slope,level=np.polyfit(times-t,freqs,1)
    return level

class PerformanceEquivalenceTests(unittest.TestCase):
    def test_regular_and_gapped_trace_windows(self):
        rng=np.random.default_rng(201)
        for hop in (.25,.1,.3333333333333):
            t=np.arange(0,90,hop)
            for times in [t,t[rng.random(len(t))>.2]]:
                f=103-np.tanh((times-30)/5)*3+.25*np.sin(times*2)
                trace=Trace(times,f,np.full_like(f,12.),1.)
                self.assertEqual(trace.steepest,old_steepest(times,f))
    def test_uniform_constant_tone(self):
        times=np.arange(0,10,.25)
        f=np.ones_like(times)*100
        self.assertEqual(Trace(times,f,f,1.).steepest,old_steepest(times,f))
    def test_short_trace(self):
        times=np.array([0.,.25,.5])
        f=np.array([100.,99.,98.])
        self.assertEqual(Trace(times,f,f,1.).steepest,old_steepest(times,f))
    def test_unsorted_legacy_input(self):
        times=np.array([0,.5,.25,1.,.75,1.5,1.25,2.])
        f=100-times
        self.assertEqual(Trace(times,f,f,1.).steepest,old_steepest(times,f))
    def test_prediction_matches_for_long_and_short_histories(self):
        rng=np.random.default_rng(139)
        for n in (1,4,10,1000,14400):
            t=np.cumsum(rng.uniform(.2,.4,n))
            f=100+np.sin(t)+rng.normal(0,.02,n)
            track={"t":t.tolist(),"f":f.tolist()}
            for history_s in (.5,1.0,2.5,4.0):
                self.assertEqual(_predict(track,t[-1]+.25,history_s),
                                 old_predict(track,t[-1]+.25,history_s))
    def test_finder_output_matches_old_prediction(self):
        t=np.arange(0,120,.25)
        f=np.arange(50.,100.25,.25)
        rng=np.random.default_rng(5)
        curve=75+2*np.sin(t*.1)
        snr=rng.uniform(-20,1,(len(t),len(f)))
        line=20-20*(f[None,:]-curve[:,None])**2
        snr=np.maximum(snr,line)
        snr[(t>45)&(t<46)]=-20
        spec=Spectrogram(t,f,np.ones_like(snr),snr,2.,.25)
        with patch("sonictrace.traces._predict",old_predict):
            old=find_traces(spec)
        updated=find_traces(spec)
        self.assertEqual(len(old),len(updated))
        for a,b in zip(old,updated):
            np.testing.assert_array_equal(a.times,b.times)
            np.testing.assert_array_equal(a.freqs,b.freqs)
            np.testing.assert_array_equal(a.snr_db,b.snr_db)
            self.assertEqual(a.summary(),b.summary())
if __name__=="__main__":
    unittest.main()
