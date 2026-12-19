# When can a pitch drop support a motion hypothesis?

**Decision.** Keep the current defaults. Shorter windows improved continuity on
fast passes, but the same check also accepted stationary sources with changing
pitch. Compare a predicted curve with plausible alternatives and allow an
inconclusive result. These experiments do not calibrate a classifier.

This branch adds synthetic diagnostics only. It leaves the detector, thresholds,
CLI and real recordings unchanged. Base commit 04db1df. The [first protocol](PROTOCOL.md)
was committed at db3fd4d before scoring. A [follow-up protocol](HOLDOUT.md)
was committed at f27a2ad after the first results and before new observations.
No detector training, flight database or geographic input is involved.

## 1. A continuous track can be misleading

We analyzed 320 synthetic clips twice, using the same 0.25 s hop and paired
2 s and 1 s windows. There are 64 independent simulation families, with
correlated cases within each family. Each includes a close pass, a distant
pass, a linear and a smooth stationary pitch change, and noise alone.
The generator uses analytic retarded emission time. A separate forward
solver supplies the expected frequency from position and velocity at
emission. For development, the true trajectory is supplied to the scorer.

| Outcome out of 64 per row | 2 s | 1 s | Gains / losses | Change in percentage points (paired 95% interval) |
|---|---:|---:|---:|---:|
| Close pass, one trace spans the drop | 12 | 51 | 40 / 1 | +60.9 (+48.4 to +73.4) |
| Distant pass, same criterion | 64 | 61 | 0 / 3 | −4.7 (−10.9 to 0) |
| Linear stationary control, any fall | 14 | 56 | 42 / 0 | +65.6 (+53.1 to +76.6) |
| Smooth stationary control, any fall | 59 | 56 | 0 / 3 | −4.7 (−10.9 to 0) |
| Noise alone, any fall | 0 | 0 | 0 / 0 | 0 (degenerate) |
| Linear stationary control matches close prediction | 13 | 36 | 24 / 1 | +35.9 (+23.4 to +48.4) |
| Smooth stationary control matches close prediction | 11 | 50 | 39 / 0 | +60.9 (+48.4 to +73.4) |

A match requires one falling trace within 1.5 Hz of one predicted harmonic
on at least 33 of 41 central frames with support at both ends. In the 1 s
condition, 48 families passed this test for **both** the close pass and its
smooth stationary counterpart. The 2 s window found some falling trace in
62/64 close clips despite spanning the target drop in only 12. A count of
fragments can obscure failure to follow a curve.

The intervals resample whole families 10,000 times. The individual Wilson
interval for 0/64 noise triggers extends to 5.7%. Zero observed changes
cannot guarantee identical future behavior. See [paired trials](trials.csv)
and [summary with intervals](summary.json). Blank match or margin means
the metric was inapplicable. Arrays of two totals or medians use 2 s then 1 s.

## 2. Testing spectrogram evidence against a competing explanation

Following the demonstration's idea of measuring spectrogram energy along
a predicted curve, we used the mean interpolated local SNR in dB on two
harmonics. This is a controlled adaptation. We did not perform the
demonstration's multi-event search. In the first study at 1 s, the physical
prediction beat a straight line for all 64 close passes and 57/64 smooth
stationary controls. A straight-line comparison on its own was too weak.

We then generated 192 new clips from 64 new families. Using only the
outer portions of the drop, we selected the best of one linear and 25 smooth
stationary pitch curves. On 17 held-out central frames, we scored the
supplied physical curve against that competitor. The selection frames
shared no audio samples with the scoring frames. All clips were scored,
including tracker misses. Ties do not count as a physical win.

| Simulated source | Physical wins vs line | Wins vs selected competitor (95% Wilson) | Median advantage vs selected |
|---|---:|---:|---:|
| Moving close pass | 64/64 | 50/64 (66.6–86.5%) | +0.007 dB |
| Stationary linear | 0/64 | 0/64 (0–5.7%) | −2.382 dB |
| Stationary smooth | 58/64 | 2/64 (0.9–10.7%) | −0.909 dB |

The apparent improvement comes at a cost. With the predeclared illustrative
±1 dB uncertainty band, only **one** of 64 moving passes favored motion by
more than 1 dB. The other 63 were inconclusive. No stationary example cleared
+1 dB. Of the 128 stationary clips, 77 favored the alternative by more than
1 dB and 51 were inconclusive. The band is a sensitivity check and has no
calibrated interpretation. A small positive score difference is weak evidence.

Both candidate families get the correct endpoint frequencies. The physical
candidate gets the exact simulated trajectory and source frequency. Smooth
controls come from the same function family as the competitors. Both are
favorable assumptions. Field performance remains unknown. The stationary
controls deliberately match amplitude and endpoint pitch, so their results
cannot estimate ordinary engine false alarms. White and colored noise are
simplified. The nominal level for colored noise is defined at 100 Hz.
See [held-out trials](held_out.csv) and [summary](held_out.json).

## 3. A limit of single-channel observations

Let the moving signal at the microphone be y(t) = A(t) sin(phi(t)) plus
its harmonics. A fixed emitter with constant delay D can emit y(u + D)
at its own time u, compensating for fixed attenuation. At the microphone
its signal is y(t). This holds for any waveform if the source is allowed
arbitrary pitch and amplitude control. Therefore a single channel alone
cannot uniquely establish motion under that unrestricted source model.

[ambiguity.py](ambiguity.py) constructs the fixed emitter with D = 0.5 s
using the closed-form delay equation and checks its instantaneous pitch
against the separate forward solver. Across the 64 close-pass examples,
the maximum absolute waveform difference was below 1.6e-11 in simulation
units. This is a constructed counterexample, excluded from the measured
rates. It makes no claim that ordinary motors reproduce such signals exactly.
[Counterexample summary](ambiguity.json).

## Reproduce

Use Python 3.11+ and the repository's existing requirements. The stored run
used Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0. From the repository root run

    python -m unittest -v tests.test_paired_reliability
    python -m audits.reliability.study --jobs 4
    python -m audits.reliability.holdout
    python -m audits.reliability.ambiguity

Results go to outputs/reliability/. The seed and family ID regenerate every
input without saving audio. No trained parameters or new dependencies.

Next, freeze a real-data comparison on independently timed, authorized
recordings. Include fresh machinery controls. Keep candidate generation,
source attribution and corroboration from genuinely independent events
separate. Evaluate whether the competing explanations remain distinguishable
when timing and source pitch are uncertain.
