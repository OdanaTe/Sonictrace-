# How much evidence is there for each supplied curve?

[Protocol frozen before evaluation](EVIDENCE_PROTOCOL.md) in f8051e7.
Run `python -m scripts.check_pair_evidence` and `python -m pytest -q` from
the repository root. No tracker changes, recordings or new dependencies.

The [earlier rule](LOCKED_PAIR.md) compares each event to a pitch ramp and
checks the locked timing against two wrong intervals. It can win by chance.
We now also compare each curve with equally optimised nearby frequency
bands on the same frames. The reference bands are displaced in observed Hz.
The first event sets the clock. For the second event only the pitch can
move. Its calibration uses the worst possible anchor for each noise clip.

## Synthetic results

The 99 calibration clips gave contrast cutoffs of 1.128056 and 2.002867 dB
(rounded only for display). Each row uses the same 64 fresh seeds across
both rules. Counts are accepted pairs. The seeds differ from the pilot.

| Input | Earlier | With both contrasts |
|---|---:|---:|
| Two passes | 64 | 64 |
| Two central gaps | 63 | 63 |
| First only | 13 | 0 |
| Second only | 13 | 1 |
| White noise | 6 | 0 |
| Linear sweeps | 0 | 0 |
| Smooth stationary oscillators | 0 | 0 |
| True speeds 5% higher | 46 | 46 |
| Second event 2 s late | 0 | 0 |

The screen reduced false accepts on missing events and noise. The old rule
already rejected these particular smooth sweeps. Both rules lost 18 pairs
when both actual speeds were 5% higher than the model. This comparison
cannot tell us whether speed error or pitch drift dominates in real audio.

A fixed-pitch model, nominal geometry, two candidate events and white noise
are favourable conditions. A stationary source can reproduce the same
waveform. Zero accepts out of 64 still permits a non-negligible error rate.
These scores do not identify aircraft. No per-recording or search-wide
error rate has been estimated. Repeated seeds across rows preclude pooling.

Next, keep these thresholds fixed and test speed and pitch errors separately
on fresh seeds. Seek independently timed authorised recordings with real
machinery controls before estimating field performance.
