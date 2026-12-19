# Fast pitch changes and analysis window length

Exploratory Stage B check on commit `04db1dfdbf84a697027d16a5bb19f4b3fb14f922`.
We used the existing detector and changed only analysis settings in this script.
No real recording, flight track or geographic input was used.

## Findings

| Window / step | Fast drop spanned | Slow drop spanned | Machine files with falls | Noise files with falls |
|---|---:|---:|---:|---:|
| 2 s / 250 ms (default) | 4/16 | 16/16 | 7/16 | 0/16 |
| 1 s / 250 ms | 15/16 | 16/16 | 16/16 | 0/16 |
| 1 s / 125 ms | 15/16 | 16/16 | 16/16 | 0/16 |

All 16 fast-pass clips produced at least one falling fragment even with the
default window. Only four had one trace that followed the pitch drop across
the centre. Counting any fall would hide the problem. At 15 dB-Hz the fast
case moved from 0/8 to 7/8 with a one-second window. At 24 dB-Hz it went
from 4/8 to 8/8. Halving the step again did not improve this count and
increased total machinery falls from 16 to 27.

These results support testing the short window as a development option.
They do not explain the Beech miss on their own. That video produced zero
falling traces, while these synthetic fast cases all produced some. A shorter
window also lets more engine sweeps through, so keep the default unchanged
pending independent validation. No source attribution is possible here.

## Design and scoring

- 64 generated 40-second mono signals at 2 kHz, each reused across all three
  configurations (192 analyses). Eight seeds per type and noise setting.
  Python 3.12.16, NumPy 2.3.5 and SciPy 1.17.0.
- The delay-only generator simulates straight passes with a fundamental
  of 85–105 Hz, an equal-amplitude second harmonic, speed 60–80 m/s, and
  slant distance at closest approach of 500 m (fast) or 3000 m (slow).
  Both components share the same emission time. Source parameters differ
  between cases. Only the three settings within each clip are paired.
- The 10-second interval is centred on the steepest drop for these straight
  passes (20 s, the undelayed closest approach). At least one falling trace
  must match one harmonic to within 1.5 Hz on at least 80% of all frame centres
  in the interval, with matches in both outer seconds. No joining fragments.
  The reference differentiates retarded emission time. This diagnostic uses
  known synthetic truth unavailable to a blind detector.
- The stationary machine changes its own fundamental from 105 to 83 Hz in
  10 s, with a second harmonic. This deliberately difficult control was
  motivated by the reported Beech spectrogram. Its 16 variants differ only
  in noise. It does not represent 16 independent machines. Control results
  count files with any falling trace anywhere, without matching to truth.
- Additive white noise uses 15 or 24 dB-Hz per tone at closest approach or
  at full machine level. On noise-only trials those numbers specify only
  the noise amplitude. All thresholds here are exploratory.
- [Per-case results](results.json) record the seed, inputs, configuration,
  separate fundamental and harmonic success flags, and total falling count.
  The case array is [frequency Hz, speed m/s, slant distance m, emission CPA s].
  Null support indicates a control. The script writes to outputs/ on rerun.

## Reproduce

From the repository root with the existing requirements installed, run

    python -m unittest -v tests.test_window_check
    python -m audits.window_check.compare

Next, inspect the Beech clip as development data and compare the default and
short window on held-out, independently timed passes and fresh engine controls.
Report continuity, event misses and false falls per minute separately.
