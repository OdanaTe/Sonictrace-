# SonicTrace: track dependence diagnostic

19 December 2026 — independent review of the detector's real-audio outputs, pinned to commit `178978ef66b491fc147db1bb0184eb726b0971e6` of OdanaTe/Sonictrace-.

## Finding

All five falling-frequency candidate tracks in the jet recording begin before the approximate aircraft sound onset. Pairwise comparisons across timestamps shared by the five tracks find remarkably similar relative pitch change. All ten pairs have pitch correlation of 0.9653–0.9981, and 0.8857–0.9861 after removing each track's linear trend. RMS relative-pitch mismatch ranges from 1.655 to 4.591 cents. This supports the suspicion that the five traces may reflect common machinery or otherwise related tonal components, not five independent events.

The two road recordings yielded one and two falling tracks, respectively; no pair had enough overlapping frames for this diagnostic. That is not evidence of distinct sources.

## What the diagnostic measures

- Shared timestamps and span (no interpolation across gaps).
- Relative pitch difference, in cents, and Pearson correlation.
- Correlation after separately removing a linear trend, to distinguish a shared trend from additional shared variations.
- No estimates of speed, distance, place, source identity, or statistical confidence.

The regression test with two independently wobbling synthetic tones sharing a trend demonstrates why raw pitch correlation alone is insufficient. Detrending does not establish causality: correlated drift may have coincidental or common environmental causes, tracks may overlap in the spectrogram, and adjacent frames are statistically dependent.

## Reproduce

Requires Python 3.11+ and NumPy. Matplotlib is needed only if regenerating the optional plot.

    python -m unittest -v
    python track_dependency.py --out findings.json
    python plot_jet_tracks.py

Six unit tests pass. These are new diagnostic tests, not the repository's full test suite.

The fixtures consist of six public, derived detector output files, not media. Their Git blob hashes were checked against the pinned repository. Source: https://github.com/OdanaTe/Sonictrace-/tree/178978ef66b491fc147db1bb0184eb726b0971e6/docs/results

## Suggested use

Inspect dependence between candidates and avoid presenting multiple correlated tones as independent evidence. Keep the original traces unchanged and preserve all diagnostic output for review. No automatic grouping threshold was selected or tuned on these three recordings. Evaluate with separate labelled machinery and field recordings before introducing any automated interpretation.

## Follow-up: first real propeller candidate

Codex's separate propeller validation supplied a fourth recording, pinned to commit
`f4e988c1dce9afbce43b8cc2d96a6d4c77ca3695`. The two original detector output files are
included here and their Git blob hashes were verified:

- report.json: 73f05f88500ad74b06a74119944b10a9d8bd1664
- traces.csv: 70bef8c23d14c1f772ad61d766326f396565d9e1

| Recording | Falling traces | Comparable pairs | Detrended pitch correlation | RMS pitch difference (cents) |
|---|---:|---:|---:|---:|
| Jet recording machinery | 5 | 10 | 0.8857–0.9861 | 1.6551–4.5912 |
| Propeller candidate | 5 | 10 | 0.9387–0.9953 | 0.9731–3.8308 |

This independently corroborates the reported dependence of the five propeller
candidate tracks. It also supplies an important negative result: the machine
control exhibits similarly strong co-movement. **Dependence is not a reliable
aircraft classifier.** It is useful for avoiding overcounting repeated evidence,
not identifying its cause. Since the propeller recording has no independent
event timing annotation, the candidate is not verified as a source detection.

Run `python track_dependency.py --out findings-four-recordings.json` for the
updated four-recording report. The additional fixture-based unit test checks
snapshot repeatability; it does not define a classification threshold. Seven
dependency module tests now pass locally.
