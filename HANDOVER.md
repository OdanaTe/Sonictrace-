# SonicTrace handover

Start here for the current validation results and remaining work.

## Status

| Phase | State |
|---|---|
| 1. Audio pipeline | Done; run on four real recordings |
| 2. Signal analysis and curve fitting | Not in this repository. The owner says ChatGPT has written a Doppler fitting module; it had not been pushed when this was written |
| 3. Physics | Straight-flight delay model and tests only; no arbitrary flight paths |
| 4. Benchmark | **Not run.** No authorised copy of the recording |
| 5. Validation on real audio | 4 files, one candidate propeller fly-by, 8 false `falling` traces |

**The first propeller recording passed the candidate rule.** Its five
falling tones appear to belong to one event. Independent confirmation is
still missing. The jet was missed. See [docs/REAL_AUDIO.md](docs/REAL_AUDIO.md).

`main` contains the former branches `claude/sonictrace-prototype`,
`claude/research-notes` and `claude/real-audio-tests`. The original three results, two
tracker fixes and the notebook check are on `claude/real-audio-validation`, which
needs the owner's approval to merge. The fourth recording is on
`codex/propeller-validation`, based on that branch.

## Map

| Path | Purpose |
|---|---|
| `sonictrace/audio.py` | FFmpeg extraction to 2 kHz mono float WAV |
| `sonictrace/spectrogram.py` | 2 s Hann windows, 0.25 s step, local noise floor |
| `sonictrace/traces.py` | Links spectral peaks into candidate traces |
| `sonictrace/synthetic.py` | Fly-bys built from sound travel time, for tests |
| `sonictrace/plots.py`, `cli.py` | Plots and commands |
| `scripts/measure_synthetic.py` | Miss and false-alarm rates on synthetic audio |
| `scripts/check_research_numbers.py` | Recomputes figures in the research notes |
| `scripts/run_real_audio.py` | Analyses four checksum-verified recordings |
| `notebooks/SonicTrace_Colab.ipynb` | Phone-friendly upload and analysis |
| `docs/RESEARCH.md` | Full research findings with evidence labels |
| `docs/REAL_AUDIO.md` | Recordings, licences and pass rules |
| `docs/PLAN.md` | Phases and review questions |

## Run it

```
pip install -r requirements.txt      # also needs FFmpeg and Python 3.11+
python -m pytest -q                  # 25 tests expected
python -m sonictrace demo
python -m sonictrace analyze FILE --out outputs/run1
```

**Without a computer:** tests run on every push (GitHub, Actions tab). The manual
"Real audio" workflow downloads the four licensed files and analyses them;
results appear as an artifact on the run page. The Colab notebook needs a
read-only GitHub token because the repository is private.

The notebook's cells run in CI with Google's secret, upload and download functions
replaced by stand-ins, including the private clone. It has **not** been opened in
Colab itself.

## Research findings

Details and evidence labels: [docs/RESEARCH.md](docs/RESEARCH.md).

1. Two open projects report ranking the correct aircraft pair first on the real
   benchmark, searching the whole US. We did not rerun them.
2. Two fly-bys are weak proof. From `dopplertrack`'s tables we recomputed a
   false-match probability of 0.23 with two and about 0.0001 with three.
3. Every search has a "winner", even where the answer cannot be (p = 0.88).
   Always compare with wrong matches from the same recording.
4. The video's second test used the same footage, so it is **not** independent
   validation. No replication of its single-flight result was found.
5. Straight-line fits can be badly wrong: for event 2 two projects got 5.9 km
   and 2.2 km, against about 3.6 km in flight data.
6. Cars, trains and slowing engines make similar falling curves.
7. Jets are mostly broadband; propeller aircraft suit this method.
8. `Bodila51/colsto-leak-and-mask` returned 404 on 18 December 2026. Only a
   summary of its cached README was seen: 925 m from the town centre with manual
   events, wrong state with automatic detection.

### Transcript findings (video times)

- 4:25-6:25: 200 m grid, 3D slant distance, terrain height, delayed closest
  approach.
- 7:38: 920 s between events, +/-5 s.
- 11:13, 12:47: about 73,000 points, cut to 15,000 by the silence filter.
- 16:45-17:48: velocity must be taken at emission time; delaying the simple
  curve gives a different, wrong curve.
- 18:19-20:04: score is brightness under the curve. Event 1 is swept in time and
  f0; event 2 only in f0, its timing locked to the flight paths.
- 20:12-20:28: grid refined from 200 m to 100 m.
- 21:38: best pair 20.48, next about 15.
- 28:20: the source is "some random security camera".

### Sources

- Original video: https://youtu.be/UytYrhYLOKI
- Benchmark recording: https://youtu.be/4CxVxuMVkMc
- https://github.com/mjshiggins/dopplertrack (MIT, commit `2d899bb`)
- https://github.com/digitalis-p/doppler-locate (MIT, commit `ed84e0f`)
- https://github.com/Bodila51/colsto-leak-and-mask (404)
- https://github.com/cbonitz/doppler-experiments
- YouTube terms: https://www.youtube.com/t/terms
- Flight history: https://github.com/adsblol/globe_history_2026

## Mathematics and timing

```
t_heard = t_e + r(t_e) / c
f_heard = f0 * c / (c + v_r(t_e))       v_r > 0 when receding
```

Assumptions: c = 343 m/s, still and uniform air, a fixed observer, constant f0.
`synthetic.py` also assumes a straight path at constant, subsonic speed.

- Never use position or velocity at `t_heard`, and never just shift the curve.
  For the benchmark geometry a shift is wrong by up to 6.7 Hz and 3.3 Hz.
- **The steepest point of a heard curve is the undelayed closest approach**, at
  `f0 / (1 - (v/c)^2)`. The delayed one is heard `d/c` later, where the curve
  crosses f0. Exact for straight flight; see `tests/test_curve_centre.py`.
- So `steepest_fall_s` in our reports is **not** the heard closest approach.
- Benchmark delays are about 17.75 s and 10.60 s. Heard 918 s apart, the
  aircraft passed about 925 s apart.
- Noise floor: median divided by ln 2, valid for Gaussian noise.
- Best window is about `1 / sqrt(|df/dt|)`.

## Real-audio results so far

- Propeller file: manual review grouped all five falling traces as one
  candidate. The tracker misses much of the pitch drop. Only the longest
  trace reaches 10 m/s implied speed (11.8 m/s).
- Jet file: aircraft missed. Five `falling` traces come from a machine that was
  running before the aircraft arrived.
- Traffic files: 3 `falling` traces in 264.8 s, all false positives.
- All 8 false positives imply 5.8 m/s or less. In simulation, 169 of 170 fly-bys
  with a `falling` trace had one at 10 m/s or more. Not yet used as a filter.
- Two tracker faults fixed: loss of wobbling tones and track stealing.

## Known bugs and limitations

- `falling` does not mean aircraft. Cars, trucks and drifting machines trigger it.
- Fragmentation is reduced, not solved. Strongly wobbling tones still break, and
  one fly-by can still give several traces. Harmonics are not grouped.
- Track stealing still occurs in about 1% of stress-test cases.
- Broadband aircraft noise is not detected at all; only tones are.
- No calibrated uncertainty per point.
- Faint signals are missed: in simulation, detection is unreliable below about
  12 dB-Hz, and close passes (500 m) need about 18 dB-Hz.
- Noise-floor estimates are weaker within about 7 Hz of the band edges.
- White-noise error rates are best-case; real false alarms are far more common.

## Next steps, in order

1. Review and merge `claude/real-audio-validation`.
2. Review the propeller results and repeat on independently timed fly-bys.
   Set pass rules before running and keep fresh negative controls.
3. Bring in ChatGPT's fitting module on a feature branch. Before merging, check
   that it uses emission time, reports undelayed and heard closest approach
   separately, gives ranges for speed and distance, and recovers known values
   from `synthetic.flyby`.
4. Join trace fragments and group harmonics.
5. Compare each Doppler fit with a steady tone and a straight-line drift.
6. Test a minimum implied speed on recordings not used so far.
7. Ask the video's creator for the benchmark file or written permission. Only
   then follow the benchmark steps in `docs/RESEARCH.md`.
8. Extend the model to real flight paths, then add wind.

## Rules for the next agent

1. Read this file, `README.md` and `docs/RESEARCH.md`, then run the tests.
2. Work on a feature branch. Do not merge to `main` without the owner's approval.
3. Scope is controlled benchmarks, acoustic signature detection and privacy
   auditing. Do not build a tool that locates arbitrary recordings or people.
4. Never invent results. Label measurements, predictions, hypotheses and
   validated results separately.
5. Do not bypass download restrictions. Keep recordings out of Git.
6. Keep the benchmark camera's coordinates out; it may belong to a third party.
7. Keep it small: Python, few dependencies, a test for each calculation.
8. Verify other agents' claims, including these.
