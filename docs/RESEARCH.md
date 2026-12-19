# Research notes: the original demonstration and its replications

Checked on 18 December 2026. No recording was analysed for this document.

Each claim carries one of these labels:

- **[video]** stated in the video's transcript (auto-generated captions) or
  description. Times are positions in the video.
- **[repo]** reported by a replication project, not checked against audio here.
- **[recomputed]** calculated here by `scripts/check_research_numbers.py`.
- **[inference]** our interpretation.

## Main findings

1. **The method has been replicated on the real benchmark by two projects**,
   using free flight data. Both rank the true pair of aircraft first among all
   US flights that day **[repo]**.
2. **Two events alone are weak evidence.** In `dopplertrack`, the correct
   answer had p = 0.23 with two events and about 0.0001 with a third
   **[recomputed]** from its tables.
3. **The video's second test is not an independent recording.** It uses
   another, fainter fly-by that the video presents as an earlier curve from the
   same footage (22:49). The creator describes manual tracing at
   [23:32](https://youtu.be/UytYrhYLOKI?t=1412). Independent validation still
   requires a separate recording.
4. **The single-flight result has not been reproduced.** See
   [Single-flight test](#single-flight-test).
5. **The middle of a heard curve is not the moment closest approach is heard.**
   For straight flight it is earlier by exactly `distance / c`: 17.8 s and
   10.6 s for the two benchmark events **[recomputed]**. A fitting module that
   mixes them up will get timing wrong.
6. **We found no authorised download of the benchmark.** See
   [Getting the recording](#getting-the-recording).

## The original method

Source: [video](https://youtu.be/UytYrhYLOKI) by colsto, 2 November 2026. No
code was released.

| Step | What was done | Where |
|---|---|---|
| Inputs | Recording date (8 September) and "continental US" only | 0:25 |
| Flight data | A full day of US flights, collected over a few hours | 3:04 |
| Aircraft type | Known jets removed with a type-code table; unknown types kept | 3:55 |
| Grid | Points every 200 m, up to 10 km from each flight | 4:25, 5:08 |
| Distance | 3D slant distance, using a terrain model for ground height | 5:56 |
| Time | Closest approach plus sound travel time ("delayed CPA") | 5:40 |
| Measurement | Speed from the size of the pitch drop, distance from its rate | 8:54 |
| Pairing | Two matching flights heard 920 s apart, +/-5 s: about 73,000 points | 7:38, 11:13 |
| Silence | No other flight heard between them: about 15,000 points left | 11:30, 12:47 |
| Model | Exact curve for every point, from the real flight path | 14:34 |
| Score | Sum of spectrogram brightness under the curve | 18:19 |

The speed and distance ranges were read off the screen by
[doppler-locate](https://github.com/digitalis-p/doppler-locate) **[repo]**:
130-154 m/s at 4.3-7.8 km, and 88-110 m/s at 1.39-4.69 km.

### Emission time

For each moment heard, the method finds where the aircraft was when it made
that sound, then uses its radial velocity there (16:49-17:48):

```
t_heard = t_emitted + r(t_emitted) / c
f_heard = f0 * c / (c + v_r(t_emitted))        v_r > 0 when receding
```

The video's example is self-consistent **[recomputed]**. Its numbers imply an
aircraft at 141.0 m/s passing at 1,420 m. That geometry gives the 62.7 m/s and
109.9 Hz shown at 16:32, and 96.07 Hz at t = 25 s with delay against 94.11 Hz
without. (The delayed values are quoted from
[cbonitz/doppler-experiments](https://github.com/cbonitz/doppler-experiments).)

Shifting the simple curve in time does not fix it. For the benchmark's
geometry the error reaches 6.7 Hz for event 1 and 3.3 Hz for event 2
**[recomputed]**.

### Timing corrections

Four separate corrections are involved:

1. **Sound delay.** About 17.75 s for event 1 and 10.60 s for event 2, at
   6,090 m and 3,638 m. The aircraft passed about 925 s apart but were heard
   918 s apart. Ignoring delay would shift the interval by 7.15 s, more than
   the 5 s tolerance **[recomputed]**.
2. **Placing event 1.** The recording's clock time is unknown, so the modelled
   delayed CPA is placed at the measured CPA. A small sweep in time and in f0
   absorbs measurement error (18:35-19:23).
3. **Locking event 2.** Only its f0 is swept. Its position in time follows from
   event 1 and the flight paths, so a wrong interval lowers the score
   (19:28-20:04).
4. **Absolute time.** This falls out of the match. `dopplertrack` puts the start
   of the clip at 20:17:30 UTC **[repo]**.

### Final refinement

- With a 200 m grid the true point can be 141 m from the nearest grid point
  (half the diagonal), far enough to score badly (20:12).
- The remaining points were therefore expanded to 100 m spacing, giving roughly
  30,000-40,000 to score (20:28).
- Only the best point of each flight pair was kept. The winner scored 20.48 and
  the runner-up about 15 (21:22-21:50).
- The winning pair alone was then scored on a finer grid, as one heat map per
  event and one combined (22:23).
- The place was confirmed by eye with Street View (25:27-26:03).

### Single-flight test

One faint curve, a known time (8:37 p.m. UTC) and a US-wide search. The curve
was traced by hand, and candidates were scored by distance from that line
instead of brightness (22:49-23:43).

The two replications looked at **different curves** **[repo]**:

| | doppler-locate | dopplertrack |
|---|---|---|
| Position in the clip | about 1,279 s | about 1,409 s |
| f0 | about 400 Hz | about 81 Hz |
| Result | no matching aircraft in free flight data | Twin Comanche, 1.7 km from the answer, inside a 100 x 150 km box |

The first identifies its curve as the video's. If that is right, the second is a
useful result on another fly-by, not a replication of this test **[inference]**.

## Replications

### mjshiggins/dopplertrack

[Repository](https://github.com/mjshiggins/dopplertrack), commit `2d899bb`, MIT
licence. Source, results and design notes were read. Not run here.

**Method.** The video's approach, plus automatic curve fitting and a search over
pairs of flights instead of a grid over the country. Flight data comes from
adsb.lol.

| Recording (US-wide search) | Rank of true pair | Distance | p |
|---|---|---|---|
| Benchmark, 2 events | 1 of 9,669 | 32 m | 0.23 |
| Benchmark, 3 events | 1 | 32 m | 0.0001 |
| Eagle-nest camera, 2 events | 15 of 13,298 | 972 m | 0.48 (winner wrong) |
| Eagle-nest camera, 5 events | 1 | 627 m | 0.064 |
| Atlanta rail camera | 6 to 32; never first | 173-438 m | negative result |

The p values and margins for the first four rows were **[recomputed]** and agree.
The rail camera row covers its four pairs of real fly-bys, as reported.

**Why p matters.** Every search has a winner, even in a region that cannot hold
the answer (p = 0.88 there). The project compares the winner with the wrong
pairs from the same search: `p = exp(-gap / tail width)`.

**Limitations it reports.** False "located" verdicts occurred (2 of 18 searches
with no right answer). High, overhead passes fix a position only to about 2 km.
Position glitches in flight data put kinks in the predicted curve. Trains were
detected as fly-bys. A stream with 107 s missing broke the timing.

### Bodila51/colsto-leak-and-mask

[Repository](https://github.com/Bodila51/colsto-leak-and-mask): **returned 404
on 18 December 2026**, so it is now private, renamed or deleted. What follows
comes from an automated summary of a cached README (3 November 2026). Code,
results and licence file could not be checked.

- Licence given as MIT.
- Benchmark with hand-measured events: 925 m from the centre of the town. That
  is not distance from the camera.
- Benchmark with automatic detection: wrong state.
- Blind webcam tests: no recording located. One apparent 749 m success failed a
  control test; others missed by 6-27 km.
- Synthetic tests: missed by 3.3 km and 6.2 km.

Its failures are as informative as its success: automatic event measurement was
the weak link.

### digitalis-p/doppler-locate (additional)

[Repository](https://github.com/digitalis-p/doppler-locate), commit `ed84e0f`,
MIT licence. Not on the original list, but it is an independent replication and
credited by the repository above.

- Benchmark: true pair first of 1,060, 67 m from the camera, scoring 3.662
  against 3.504.
- **Wind matters.** Using forecast wind and temperature at altitude cut event 1's
  curve error from 0.55 to 0.21 Hz.
- **Detection errors.** Of 8 confident detections in the hour, 4 matched a
  flight. Its threshold was tuned on this recording, so it calls that optimistic.
- Road vehicles make the same curve shapes. It separates them by fitted speed
  (under 30 m/s) and distance (under 150 m).
- Jets are mostly broadband and were largely missed.

## Benchmark reference values

For testing detection, not location. Times are seconds from the start of the
published 60-minute clip. All values are **[repo]**.

| | Event 1 | Event 2 |
|---|---|---|
| Aircraft | Pilatus PC-12 | King Air 350 |
| Speed in flight data | 137 m/s | 103.5 m/s |
| Slant distance in flight data | 6.1-6.2 km | 3.5-3.6 km |
| Heard CPA, dopplertrack fit | 2156.0 s | 3073.9 s |
| Heard CPA, doppler-locate fit | 2155.8 s | 3072.4 s |
| Fitted f0 | 112.6 / 112.7 Hz | 132.4 / 134.4 Hz |
| Fitted speed | 139.9 / 140.7 m/s | 141.2 / 92.9 m/s |
| Fitted distance | 6.4 / 6.4 km | 5.9 / 2.2 km |

**Straight-line fits are unreliable for event 2.** The aircraft was descending
and slowing. The two fits disagree by a factor of 2.6 in distance, and neither
matches the flight data. `doppler-locate` finds that the true path needs an f0
near 126 Hz. A Phase 2 fit should report ranges, not single values.

**Which interval?** 918.0 s and 916.6 s from these fits, 920 s in the video, and
about 920.6-924 s from flight geometry in `doppler-locate`. They differ in what
is being timed, in fit bias and in wind.

### Where closest approach sits on the curve

For straight, steady flight in still air the heard frequency is

```
f(s) = f0 * c^2/(c^2 - v^2) * [1 - v^2 s / sqrt(v^2 c^2 s^2 + (c^2 - v^2) d^2)]
```

with `s` measured from the true (undelayed) closest approach. It is
point-symmetric about `s = 0`. So the steepest point marks the undelayed time,
at a frequency of `f0 / (1 - (v/c)^2)`, while the delayed closest approach comes
`d / c` later, where the curve crosses f0.

This is tested in `tests/test_curve_centre.py`. It means our own
`steepest_fall_s` output must **not** be compared with the "heard CPA" values
above. Subtract `d / c` from those first: about 2138 s for event 1 and 3063 s
for event 2.

## Reproducible benchmark instructions

### Getting the recording

The only source found is the creator's unlisted video,
[4CxVxuMVkMc](https://youtu.be/4CxVxuMVkMc). It shows no description, licence or
download link, and YouTube's
[terms](https://www.youtube.com/t/terms) allow downloading only where the
service authorises it or with written permission. The creator invites viewers to
try the challenge (0:16), but that is not a licence to copy the file. The
replications used `yt-dlp`; we have not.

There is also a rights question. The creator describes the source as "some random
security camera" (28:20), so he may not own it.

**Recommended:** ask the creator for the file or written permission, and record
the answer here. His channel lists a Discord server and Instagram.

### Tracker-only detection test

Keep the following protocol intact for automatic discovery. Evaluate
[direct scoring](LOCKED_PAIR.md) separately even if no track passes. Manual
annotations must be reported as such and kept separate from automatic results.

With a permitted copy saved as `recordings/benchmark.webm`:

```
python -m sonictrace analyze recordings/benchmark.webm --out outputs/benchmark
```

Set the pass rule before looking at results:

1. A `falling` trace overlaps 2110-2180 s and lies within 80-191 Hz.
2. A `falling` trace overlaps 3040-3100 s and lies within 94-226 Hz.
3. Count every other `falling` trace in the hour as unexplained, not as aircraft.

Expected sensitivity, from **simulated** straight passes with the real speeds
and distances in white noise (10 runs each) **[recomputed]**:

| C/N0 | Event 1 | Event 2 |
|---|---|---|
| 9 dB-Hz | 40% | 30% |
| 12 dB-Hz | 100% | 100% |
| 15 dB-Hz | 100% | 100% |

The real signal strength is unknown to us, so this does not predict success.

### Checking the numbers here

```
git clone https://github.com/mjshiggins/dopplertrack ../dopplertrack
git -C ../dopplertrack checkout 2d899bb
python -m scripts.check_research_numbers --dopplertrack ../dopplertrack
```

### Historical flight data

| Data | Source | Note |
|---|---|---|
| Aircraft tracks | [adsb.lol history](https://github.com/adsblol/globe_history_2026) | free, about 4 GB per day, ODbL licence |
| Aircraft type | ICAO Doc 8643 tables | some common types missing |
| Terrain | AWS Terrain Tiles or Copernicus DEM | free |
| Wind and temperature | NOAA GFS | free |

According to `doppler-locate`, the creator used Flightradar24, a paid service
with more receivers. That may explain the missing single-flight aircraft. None
of this data was downloaded here.

## Privacy

The video shows the camera's position, and `dopplertrack` publishes coordinates.
They are left out here: the camera appears to belong to a third party, and
detection tests do not need them.

## Recommendations

1. In Phase 2, keep undelayed and heard closest approach as separate, named
   values.
2. Report ranges for speed and distance, and flag fits that do not follow the
   trace.
3. Fit harmonics together.
4. Compare any future match with many wrong matches from the same recording.
5. Find a truly independent recording for validation.
6. Add wind only after the still-air model works.

## Open questions

- Will the creator give permission to use the recording?
- Which faint curve did the video's single-flight test use?
- How strong are the two benchmark signals (C/N0)?
- How often does real background sound produce false `falling` traces?
