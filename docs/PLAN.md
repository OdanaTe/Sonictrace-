# Plan and review notes

## Phases

1. **Audio pipeline** (done): extraction, spectrogram, candidate traces, plots.
2. **Signal analysis:** group harmonics and join fragments, fit Doppler-shaped
   curves, estimate uncertainty, and compare each fit with simpler explanations
   (steady tone, straight-line drift). Keep detections and hypotheses in
   separate report fields.
3. **Physics:** a forward model for arbitrary flight paths that solves
   `t = t_e + r(t_e)/c` for each reception time, then uses position and radial
   velocity at `t_e`: `f = f0 * c / (c + v_r(t_e))`, `v_r > 0` when receding.
   Study the effect of temperature and wind.
4. **Benchmark:** run on the creator's raw recording and compare with the
   published demonstration.
5. **Validation:** false positives and negatives on real, labelled audio.

## Sources, and what has not been checked

- Reference video: https://youtu.be/UytYrhYLOKI
- Benchmark recording: https://youtu.be/4CxVxuMVkMc

YouTube asked for a sign-in from the development environment. **Neither video
nor its transcript has been reviewed.** Only the reference video's written
description was read. It states that the method used:

- emission-time radial velocity from interpolated ADS-B tracks;
- sound delay from 3D slant distance, with a terrain model;
- two fly-bys 920 s apart, scored together so that their spacing stays fixed.

The 920 s spacing is the one published number Phase 4 can test so far. The
fly-by times and frequencies still need to be read from the video.

## Questions for the reviewer

1. **Window length.** 2 s suits slopes near 0.25 Hz/s. The steepest slope of a
   fly-by is roughly `f0 * v^2 / (c * d)`, so close passes exceed this. Should
   Phase 2 run several window lengths?
2. **Sensitivity.** Peaks are thresholded per frame (8 dB) before linking. A
   track-before-detect method, such as Viterbi, should find fainter signals.
   Is the extra complexity justified?
3. **Noise floor.** The median-to-mean factor `ln 2` assumes Gaussian noise.
   How far off is it for wind and for audio compressed with AAC or Opus?
4. **Delay.** For f0 = 100 Hz, 70 m/s and 1200 m, replacing the emission-time
   calculation with a fixed shift gives errors up to 0.94 Hz. A curve fit could
   absorb part of that into wrong speed or distance values. How much?
5. **Look-alikes.** Which features separate slow vehicles from aircraft without
   outside data? Fitted speed and distance are the obvious first candidates.
