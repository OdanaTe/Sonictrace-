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
