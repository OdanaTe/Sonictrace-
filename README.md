# SonicTrace

**[1 video = 1 place](docs/PROGRESS.md)** is the research hypothesis. Can one authorised video distinguish its known recording site from alternatives? This remains unverified.

A small research prototype that asks: can aircraft Doppler signatures be found
in the sound of ordinary video recordings?

**Status: research prototype; no verified aircraft detection yet.** It finds tonal
traces and describes their shape. On real recordings so far it gave one
unconfirmed propeller candidate, missed all 22 labelled aircraft chapters (20 jets
and 2 turboprops), and mistook machinery and traffic for falling tones. A forward
physics model is included and checked on synthetic paths. The creator's benchmark
has **not** been run.

**Taking over this project? Start with [HANDOVER.md](HANDOVER.md).**

We now test two questions in parallel. Can the tracker discover an event?
Does the spectrogram support a supplied physical prediction, even across gaps?
Run `python -m scripts.score_locked_pair` for the [synthetic two-event
experiment](docs/LOCKED_PAIR.md). A strong first event can mask a missing
second one. No detection threshold has been validated.

The [per-event evidence test](docs/EVENT_EVIDENCE.md) checks nearby
frequencies and missing events. Run `python -m scripts.check_pair_evidence`.
Both rules accepted only 46/64 simulated pairs with a 5% speed mismatch.

## Setup

Needs Python 3.11+ and [FFmpeg](https://ffmpeg.org) on your PATH.

```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Use

```
python -m sonictrace demo                                  # synthetic example
python -m sonictrace analyze video.mp4 --out outputs/run1  # your own file
python -m pytest                                           # tests
python -m scripts.measure_synthetic                        # error rates, ~2 min
```

| Output | Content |
|---|---|
| `overview.png` | spectrogram, without and with the candidate traces |
| `falling.png` | close-ups of up to six falling traces, if there are any |
| `traces.csv` | time, frequency and SNR of every trace point |
| `report.json` | trace summaries, settings, versions, SHA-256 of the input |
| `audio.wav` | the extracted audio |

Useful options: `--window 1` for close, fast passes, `--channel 0` for one
stereo channel, `--peak-snr 7` for fainter signals at the cost of more false
traces. `python -m sonictrace analyze -h` lists them all.

## How it works

1. **`audio.py`**: FFmpeg converts the first audio stream to mono float WAV at
   2 kHz. Gaps are padded so that audio time equals video time.
2. **`spectrogram.py`**: 2 s Hann windows every 0.25 s, 20-500 Hz. Each cell is
   divided by a local noise floor (running median over 15 Hz).
3. **`traces.py`**: peaks above 8 dB are linked when they continue a track's
   recent slope. Traces must last 10 s with peaks in 60% of frames.
4. **`plots.py`**, **`cli.py`**: diagnostics and commands.
5. **`physics.py`**: predicts the heard frequency for a given path. The detector
   does not use it.

`synthetic.py` makes test fly-bys from sound travel time alone, without using a
Doppler formula, so it can serve as an independent check on one.

### What a trace means

Every trace is a *candidate*. Its shape (`falling`, `stationary`, `rising` or
`irregular`) is measured; calling it an aircraft would be a hypothesis that
this phase does not test.

## Measured performance (synthetic)

A single tone in white noise, 20 random fly-bys per cell. C/N0 is tone power
over noise density at closest approach. "Detected" means a falling trace covers
at least half of the 40 s around closest approach.

| C/N0 | 500 m | 1500 m | 3000 m |
|---|---|---|---|
| 6 dB-Hz | 0% | 0% | 0% |
| 9 dB-Hz | 0% | 25% | 90% |
| 12 dB-Hz | 10% | 95% | 100% |
| 15 dB-Hz | 40% | 100% | 100% |
| 18 dB-Hz | 95% | 100% | 100% |
| 24 dB-Hz | 100% | 100% | 100% |

Distance looks helpful only because C/N0 is fixed at closest approach: a close
aircraft fades faster either side of it and its pitch changes faster. In
reality a distant aircraft is also quieter.

- **Frequency error:** 0.02-0.15 Hz RMS, counting only points already within
  1.5 Hz of the true curve.
- **False traces in noise:** none in 180 minutes of white noise.
- **Look-alikes:** a car passing at 14 m/s, 60 m away, and an engine slowing
  down **both produce `falling` traces**. These are real false positives.

## Limitations

- Real background sound is not white. Three real files already gave 1.3 false
  `falling` traces per minute, against none in white noise.
- One fly-by can be split into several traces; harmonics are not yet grouped.
- The 2 s window blurs fast pitch changes, which costs sensitivity near the
  closest approach of nearby aircraft.
- Noise-floor estimates are less reliable within about 7 Hz of the band edges.
- There is no calibrated per-point uncertainty yet (Phase 2).

## Evidence

| Topic | Where |
|---|---|
| First four real recordings | [docs/REAL_AUDIO.md](docs/REAL_AUDIO.md) |
| 22 labelled aircraft chapters, 6 controls | [docs/labelled/](docs/labelled/README.md) |
| Forward Doppler physics (synthetic) | [docs/PHYSICS.md](docs/PHYSICS.md), [independent review](audits/physics/README.md) |
| Compression (synthetic) | [audits/compression/](audits/compression/README.md) |
| Independent audio audits | [audits/](audits/README.md) |
| Tracker speed and equivalence | [docs/TRACK_PERFORMANCE.md](docs/TRACK_PERFORMANCE.md) |
| Original method and replications | [docs/RESEARCH.md](docs/RESEARCH.md) |

## Scope and privacy

This project detects signals. It does not calculate where a recording was made,
and that should not be added for arbitrary recordings. The only location-aware
comparison planned is against the benchmark its creator disclosed.

Recordings stay out of Git: `.gitignore` excludes common media formats.

Project rules are in [AGENTS.md](AGENTS.md); next steps are in [HANDOVER.md](HANDOVER.md).
