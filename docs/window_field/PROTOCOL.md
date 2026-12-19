# Paired window comparison • frozen design

Use only [these sources and labels](sources.json). Start from 04db1df.
Verify all input SHA-256s, extract each complete first audio stream once
(default FFmpeg mono 2 kHz, aligned to file zero) and reuse the same samples
for both runs. Reject the comparison on missing, changed or failed input,
truncated labels or failed analysis. No cropping, channel selection,
post-selection, new grouping, retuning or speed cut. Run compute_spectrogram
with Hann duration 2 then 1 s and hop 0.25 s, all else default, then
find_traces with defaults. Resolution and peak spacing follow the existing
window-dependent code. IDs are zero-based within each file and configuration.

## Units and exclusions

* Validation requires a fresh open recording of an uninterrupted propeller
  pass with independently documented audible start and end. Exclude visual
  timing alone, descriptions without acoustic endpoints, compilations,
  previously used recordings and self-inferred intervals. Exploratory files
  get whole-file fall counts and trigger flags only, never hits or misses.
* For each eligible interval require at least one returned **falling** trace
  with first and last centres inside [start + 1, end − 1] seconds inclusive.
  This common margin covers the longer window and avoids giving the short
  window extra scoring time. Count one candidate or one miss per interval.
  Report both, gain (only 1 s), loss (only 2 s), neither and misses per
  setting. No eligible intervals means these statistics are unavailable.
  Temporal coincidence alone cannot establish attribution.
* For each traffic, wind or machinery control assume no target throughout.
  Count every returned fall as operationally false, including overlaps.
  Compare file triggers (any fall) in pairs as above and report trace counts
  separately, including per-file changes and pooled 60 × falls / total decoded
  seconds per setting. No trace pairing across windows. No inference of
  independent events, aircraft absence, RPM or location.
* Portland is development only. Score only the Beech chapter (422–482 s)
  with the common margin. No other chapters or files from previous experiments.

## Beech diagnostic

Before running SonicTrace, mark the two visible bands every half second
440–450 s on a separate power display (0.7 s Hann, 2 kHz mono, 20000-point
FFT). Take local maxima around the descending bands in 78–110 and 156–220 Hz.
At 441 s the lower band is ambiguous, use 104.1 Hz for continuity.
These subjective guides are neither ground truth nor independent labels.
Interpolate linearly to 41 quarter-second centres. Analyse each band separately.

1. Count frames with any default refined peak strictly within 1.5 Hz of
   the guide, including those lost later. Record gaps.
2. Inspect individual linked tracks before the duration/fill cut, including
   rejects. Count tracks touching each guide, record coverage and timing,
   duration and fill failures. Even a single nearby point counts as contact
   and can be accidental. Never join tracks. Record returned shapes separately.
3. Following [the synthetic experiment](https://github.com/OdanaTe/Sonictrace-/tree/6b597e0c9a4a7652d9a6e988f2862223f16af569/audits/window_check),
   require one track with ≥33 matching centres including one at or before
   441 s and one at or after 449 s within the interval for continuity.
   Report whether such a track survives and is classified falling. A chapter
   trigger need not span the drop.

## Source screen and locked exclusions

Convenience sample from Wikimedia Commons. Searched aircraft flyby, propeller
plane, flypast, Spitfire and Antonov, among others. Some searches returned
busy or rate-limit errors. No exhaustive coverage. In the records checked,
no eligible audible intervals. The steady-plane sound effect (92243814)
doesn't document a pass. Paine Field start-up and formation clips (e.g.
20213430, 20894874) don't isolate a single pass. The Duxford download
(38676504) was rate limited. Keep just the complete Spitfire and An-70
landing videos listed in the manifest as exploratory. Muted visual samples
every three seconds are consistent with single approaches and passages
(Spitfire near 16.5 s, An-70 around 12–15 s). They cannot establish
uninterrupted audio, sound provenance or audible boundaries. Empty events
means no positive label. **Zero independent positives** in this freeze.

Take both street recordings, both windy woodland files (same author),
the explicitly revving engine and three working chainsaws as controls.
Changing dominant pitches in the engine/saw recordings were checked before
analysis using the largest FFT bin from 40 to 516 Hz in successive 250 ms
Hann blocks of the first 16 s at 4 kHz mono. For instance the Stihl sound
moves from 92 through 112, 140 to 156 Hz starting at 6.5 s. Pitch variation
is a proxy only. All controls retained regardless of trigger or duration.
