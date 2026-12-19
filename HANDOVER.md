# SonicTrace handover

Start here for the current validation results and remaining work.

Last updated 19 December 2026, when all reviewed branches were merged into `main`.
Branch `claude/harmonic-grouping` (not merged) adds optional grouping.

## Status

| Stage | State |
|---|---|
| A. Audio processing | Working |
| B. Acoustic detection | **The weak point.** Works on synthetic audio; no verified real detection |
| C. Doppler physics | Forward model done for any subsonic path in still air; synthetic checks only. No curve fitting yet |
| D. Benchmark | **Not run.** No authorised copy of the recording |
| E. Location research | Not started, and restricted by [AGENTS.md](AGENTS.md) |

**There is no verified aircraft detection.** One propeller recording gave a
candidate that nobody could confirm independently. In a separate labelled test,
0 of 22 aircraft chapters were detected, including both turboprops.

## Map

| Path | Purpose |
|---|---|
| `sonictrace/audio.py` | FFmpeg extraction to 2 kHz mono float WAV |
| `sonictrace/spectrogram.py` | 2 s Hann windows, 0.25 s step, local noise floor |
| `sonictrace/traces.py` | Links spectral peaks into candidate traces |
| `sonictrace/synthetic.py` | Fly-bys built from sound travel time, for tests |
| `sonictrace/physics.py` | Forward Doppler model; not used by the detector |
| `sonictrace/grouping.py` | Optional: groups traces into candidate events, keeping trace IDs |
| `sonictrace/discriminator.py` | Experimental fly-by/machine check; **failed its held-out test** |
| `sonictrace/scenes.py` | Synthetic scenes with known sources, for grouping tests |
| `scripts/measure_grouping.py` | False merges, false splits, discriminator dev/held-out |
| `docs/GROUPING.md` | Grouping rules, error rates and the discriminator result |
| `sonictrace/plots.py`, `cli.py` | Plots and commands |
| `scripts/measure_synthetic.py` | Miss and false-alarm rates on synthetic audio |
| `scripts/check_research_numbers.py` | Recomputes figures in the research notes |
| `scripts/run_real_audio.py` | Analyses four checksum-verified recordings |
| `notebooks/SonicTrace_Colab.ipynb` | Phone-friendly upload and analysis |
| `docs/RESEARCH.md` | Full research findings with evidence labels |
| `docs/REAL_AUDIO.md` | Recordings, licences and pass rules |
| `scripts/run_labelled_audio.py` | Labelled chapters and controls (about 22 aircraft) |
| `scripts/measure_physics.py` | Physics errors and sensitivities |
| `docs/labelled/` | Protocol and results of the labelled test |
| `docs/PHYSICS.md` | Model, assumptions, errors and open questions |
| `audits/` | Independent checks by ChatGPT |
| `docs/PLAN.md` | Original phases and review questions |

## Run it

```
pip install -r requirements.txt      # also needs FFmpeg and Python 3.11+
python -m pytest -q                  # 162 tests expected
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
  crosses f0. This holds **only for straight, steady flight**. For a braking
  descent the steepest point came 7 s early (`docs/PHYSICS.md`).
- Position and velocity must describe the same path. Use `fit_track` for noisy
  samples; never interpolate the two separately.
- One curve cannot reveal the sound speed: an error there scales the fitted speed
  and distance.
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

- Labelled test (frozen rule, unchanged detector): 0 candidates in 22 aircraft
  chapters; 4 false `falling` traces in 537 s of controls, all from one tractor.
- In the missed Beech C-99 chapter, two tones visibly fall together, from about
  105 to 83 Hz and 210 to 166 Hz, between 440 and 450 s. The tracker lost them.
- Simulated compression (AAC 64 and Opus 24 kb/s) did not reduce recovery.

## Known bugs and limitations

- **Fast pitch drops are lost.** This is the main suspected cause of the turboprop
  miss and of the partial propeller trace. Not yet proven.
- `falling` does not mean aircraft. Machines changing speed look the same, and
  their harmonics move together just as an aircraft's do.
- Optional grouping (`docs/GROUPING.md`, synthetic only): harmonics and gaps up
  to 6 s are joined. In detector runs it merged sources in 5 of 84 scenes and split
  64 of 144 sources, 22 across gaps no link can bridge (mostly the lost drop at
  closest approach). Steady tones are never grouped.
- The fly-by/machine discriminator failed its pre-set held-out rule. It called
  no machine fly-by-like, but 2 of 19 braking descents machinery-like, and it
  called only 18 of 39 fly-bys fly-by-like. Its straight-flight shape test does not
  suit non-straight paths.
- `max_gap_s` allows slightly longer gaps than its name says: matching happens
  before expiry, so a 1.75 s gap passed a 1.5 s limit
  (`audits/phase1/REVIEW.md`). Decide the meaning, then fix or rename it.
- Track stealing still occurs in about 1% of stress-test cases.
- Broadband aircraft noise is not detected at all; only tones are.
- No calibrated uncertainty per point.
- In simulation, detection is unreliable below about 12 dB-Hz, and close passes
  (500 m) need about 18 dB-Hz.
- Noise-floor estimates are weaker within about 7 Hz of the band edges.
- Physics: no wind, constant source pitch, flat ground, no reflections.

## Next steps, in order

1. **Fix the loss of fast drops.** Compare 2 s and 1 s windows, then consider
   following harmonics together. Use the Beech chapter for development only.
2. **Test on fresh recordings.** Find uninterrupted propeller passes with
   independently noted times, plus new machinery controls. Fix the rule first. The
   design is in `docs/labelled/README.md`.
3. Decide what `max_gap_s` means and add a test.
4. Grouping exists (`docs/GROUPING.md`). Next: try it on the detector's real
   outputs in `docs/results/` and `docs/labelled/`, and only then consider
   bridging the closest-approach gap with the physics model, testing against
   two fly-bys passing in turn.
5. Only once real detections work: fit the physics model to traces, starting with
   synthetic ones. Report ranges, and compare with a steady tone and a slow drift.
6. Ask the video's creator for the benchmark file or written permission.
7. Later: wind.

## Rules for the next agent

1. Read `AGENTS.md`, this file and `docs/RESEARCH.md`, then run the tests.
2. Work on a feature branch. Do not merge to `main` without the owner's approval.
3. Scope is controlled benchmarks, acoustic signature detection and privacy
   auditing. Do not build a tool that locates arbitrary recordings or people.
4. Never invent results. Label measurements, predictions, hypotheses and
   validated results separately.
5. Do not bypass download restrictions. Keep recordings out of Git.
6. Keep the benchmark camera's coordinates out; it may belong to a third party.
7. Keep it small: Python, few dependencies, a test for each calculation.
8. Verify other agents' claims, including these.
