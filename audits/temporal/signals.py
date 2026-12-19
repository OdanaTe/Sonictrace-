"""Known-identity probes and reproductions of earlier negative suites."""
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

from audits.compression import experiment
from sonictrace.audio import extract_audio, load_wav
from sonictrace.synthetic import flyby, noise_sigma

RATE = 2000


def associations(traces, source):
    """Classify only supported bridges across the ambiguous interval."""
    wrong, correct = [], []
    for i, tr in enumerate(traces):
        t = tr.times
        early = (t % .25 == 0) & (t <= 10)
        late = (t % .25 == 0) & (t >= 14)
        if "switch_to" in source:
            first = [102, None]
            last = [None, source["switch_to"]]
        else:
            d = source["slope"] * (t - 12)
            first = last = [120 + d, 120 - d]

        def supported(mask, freqs):
            return {k for k, f in enumerate(freqs) if f is not None and
                    np.sum(mask & (abs(tr.freqs - f) < .5)) >= 4}

        a, b = supported(early, first), supported(late, last)
        if any(j != k for j in a for k in b):
            wrong.append(i)
        elif a & b:
            correct.append(i)
    return dict(wrong=wrong, same=correct)


def probes():
    t = np.arange(24 * RATE) / RATE
    for params in ([dict(switch_to=f) for f in (100, 101.25)] +
                   [dict(slope=s, amplitude=a) for s in (1, 3) for a in (1, .5)]):
        for seed in range(4):
            rng = np.random.default_rng(seed)
            phase = rng.uniform(0, 2*np.pi)
            if "switch_to" in params:
                f = params["switch_to"]
                x = np.where(t < 12, np.sin(2*np.pi*102*t),
                             np.sin(2*np.pi*f*t + phase))
                kind = f"switch-{f}"
            else:
                s, a = params["slope"], params["amplitude"]
                drift = .5*s*(t-12)**2
                x = (np.sin(2*np.pi*(120*t + drift)) +
                     a*np.sin(2*np.pi*(120*t - drift) + phase))
                kind = f"cross-{s}-{a}"
            yield dict(set="association", name=f"{kind}-{seed}", **params), x + rng.normal(0, .1, len(t))


def compression():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        src = folder / "source.wav"
        for case in experiment.cases():
            if case["kind"] == "flyby":
                continue
            wavfile.write(src, experiment.SOURCE_RATE, experiment.waveform(case))
            for variant, (ext, flags) in experiment.CODECS.items():
                media = src
                if flags:
                    media = folder / ("coded" + ext)
                    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i",
                                    str(src), *flags, str(media)], check=True)
                wav = folder / "decoded.wav"
                extract_audio(media, wav)
                yield dict(set="compression", name=case["id"]+"-"+variant), load_wav(wav)[0]


def signals():
    # scripts/measure_synthetic.py
    for k in range(6):
        yield dict(set="long_noise", name=f"noise-{k}"), np.random.default_rng([99, k]).normal(size=1800*RATE)
    t = np.arange(120*RATE)/RATE
    engine = 2*np.pi*np.cumsum(np.interp(t, [40, 80], [95, 75]))/RATE
    for name, x in [("car25", flyby(t, 80, 25, 15, 60.)*3),
                    ("car14", flyby(t, 80, 14, 60, 60.)*2),
                    ("engine", np.sin(engine)), ("hum", np.sin(2*np.pi*50*t))]:
        yield dict(set="lookalike", name=name), x + np.random.default_rng(5).normal(0, noise_sigma(RATE, 18), t.size)
    yield from probes()
    # audits/window_check/compare.py at 6b597e0
    t = np.arange(40*RATE)/RATE
    phase = 2*np.pi*np.cumsum(np.interp(t, [15, 25], [105., 83.]))/RATE
    for k, kind in enumerate(("machine", "noise"), 2):
        tone = np.sin(phase) + np.sin(2*phase) if k == 2 else 0.
        for level in (15, 24):
            for seed in range(8):
                rng = np.random.default_rng([812, k, level, seed])
                yield (dict(set="window", name=f"{kind}-{level}-{seed}"),
                       tone + rng.normal(0, noise_sigma(RATE, level), t.size))
    # audits/report_validation/robustness.py
    t = np.arange(60*RATE)/RATE
    for seed in range(3):
        white = np.random.default_rng(seed+729).normal(size=t.size)
        white /= np.std(white)
        colored = sosfilt(butter(2, 180, fs=RATE, output="sos"), white)
        for name, x in [("colored", colored/np.std(colored)*2),
                        ("stationary", np.sin(2*np.pi*100*t)+white*2),
                        ("glide", np.sin(2*np.pi*np.cumsum(140-.6*t)/RATE)+white*2)]:
            yield dict(set="robustness", name=f"{name}-{seed}"), x
    yield from compression()
