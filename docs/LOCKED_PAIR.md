# Can a predicted pair survive gaps in the audio?

**Research decision, 19 December 2026.** Test physical predictions directly
against the spectrogram while automatic discovery improves in parallel. This
experiment takes no recording, flight data or location as input.

## What comes from the demonstration

The [original method](RESEARCH.md#timing-corrections) uses brightness along
predicted curves, a small event-one timing sweep and separate source pitches.
Event two keeps the predicted interval between heard closest approaches.
The creator [describes a hand trace](https://youtu.be/UytYrhYLOKI?t=1412)
for a different, faint event in the same footage. Treat that as a manual
cross-check. Reserve independent validation for a different recording.

## What we tested

Run from the repository root after installing requirements.

```sh
python -m scripts.score_locked_pair
python -m pytest -q tests/test_locked_pair.py
```

- Generate 80 s of synthetic mono audio at 2 kHz from the independent
  travel-time waveform in `synthetic.flyby`. Use straight passes at 72 and
  90 m/s, slant distances 686 and 1372 m, 343 m/s still air and constant
  source pitches near 100 and 130 Hz. White noise gives 12 dB-Hz at CPA for
  each unmasked fly-by. Reuse seeds 0–63 across scenarios for paired comparisons.
- Geometric CPAs at 16 and 56 s give heard CPAs at 18 and 60 s. The correct
  separation is 42 s. All trials randomise one common clock error within
  ±0.9 s and each pitch within ±1.8 Hz. The scorer knows the nominal geometry.
- Predict frequencies with `physics.heard` at retarded emission times. For
  each event use 81 fixed frame centres spanning 20 s, 1 s Hann windows,
  0.25 s hop. Keep gap frames. Interpolate local SNR in dB at the predicted
  frequencies and average. This is our proxy for brightness. The video's
  display mapping and score units are unknown. Scores are not probabilities.
- Select the first event's best clock (±1 s by 0.25 s) and pitch (±2 Hz by
  0.5 Hz). Hold its clock fixed. Sweep only the second pitch for each proposed
  separation. Compare 42 s with the better of 40 and 44 s. Also report how
  much a free second clock (±3 s from nominal) improves the second score.
- Compare against straight pitch ramps tangent to each prediction at heard
  CPA. Repeat the same first-event clock and separate pitch searches for
  that family. Each family gets its own first-event anchor. The linear control
  audio uses that exact ramp family, an intentionally favourable case for it.

## Measured on synthetic audio only

Each count is out of 64. Margin is the median second-event score difference
in dB between the expected and best incorrect interval. Pair wins compare
the average across the two events against the linear family. The last column
requires the expected interval to win and each event to beat its linear
counterpart separately. Ties count as losses.

| Input | Interval wins | Margin (dB) | Pair wins | Both events + timing |
|---|---:|---:|---:|---:|
| Two passes | 64 | 5.811 | 64 | 64 |
| Both tones muted ±3 s around heard CPA | 61 | 3.401 | 64 | 61 |
| First pass only | 24 | -0.110 | 64 | 16 |
| White noise only | 20 | -0.233 | 31 | 8 |
| Two linear sweeps | 47 | 3.895 | 0 | 0 |

A single strong pass won the pair comparison in **all 64 missing-event
trials**. Even the stricter comparison passed 16 of them. A small advantage
over an alternative can come from noise. Timing alone also favoured 47
linear examples. Never treat these rankings as aircraft detections.

## Limits and next test

This is an exploratory comparison. We added the linear and per-event checks
after inspecting the same seeds. The 320 runs include repeated noise across
conditions. Frames overlap, only two wrong intervals compete, and the exact
path and approximate pitches are supplied. No inference about field accuracy,
real aircraft, wind, ADS-B errors or the creator's benchmark follows.

Next, calibrate a minimum evidence requirement for each event against
off-curve controls using the same search budget. Freeze it before testing
fresh seeds, smooth pitch changes, single events in either position and
authorised machinery recordings. Retain separate results for blind tracking,
manual annotation and supplied predictions.

The [per-event comparison](EVENT_EVIDENCE.md) now reports results on fresh
synthetic trials. Field calibration remains open.
