# Paired synthetic compression experiment — protocol v1

Predeclared on 19 December 2026 before running the experiment. This measures
candidate tonal-trace recovery under one encode/decode round trip. It does not
identify sources, match flights, or infer locations.

- Pin the unchanged detector to commit `f4e988c1dce9afbce43b8cc2d96a6d4c77ca3695`.
- 70-second, mono, 16 kHz floating-point synthetic waveforms. Three slant
  distance settings (500, 1500, 3000 m), three generated C/N0 values (9, 15,
  21 dB-Hz), four distinct deterministic noise/parameter seeds per cell;
  36 positive cases. Tones are 70–130 Hz, source speeds 50–90 m/s, emission
  closest approach 30 s, sound speed 343 m/s. Use the delay-only waveform
  generator and its numerical instantaneous-frequency reference.
- 12 negatives: four white-noise, four stationary tones, four slowing
  synthetic machinery tones. Tone controls use 18 dB-Hz, noise-only controls
  unit variance. These are deliberately simple look-alikes, not field audio.
- Peak-normalize the waveform once before splitting it into four variants:
  uncompressed PCM, AAC-LC at 64 and 32 kb/s, and libopus at 24 kb/s.
  Each variant uses the repository's audio extraction/resampling to 2 kHz and
  the unchanged spectrogram and trace detector with default settings.
- For a positive case, score all unique spectrogram frame centres in the
  strict +/-20 s interval around the known *reception* time of closest
  approach. A point counts only if on a falling trace and within 1.5 Hz of
  the numerical reference at that same time. Do not interpolate gaps or
  count duplicated frame matches twice. If multiple points match one frame,
  retain the closest one for conditional frequency error. Recovery means
  union coverage >= 50%; also disclose best single-trace coverage and RMS
  conditional on matched frames. This is a synthetic recovery rule, not an
  aircraft detector. Record total falling traces independently.
- For negatives, count falling tracks and cases with any falling tracks.
  Report each codec's paired gains/losses against its PCM parent and median
  coverage by C/N0; no codec tuning or post-hoc threshold selection.
- Record software versions, exact sample lengths, every case's parameters
  and metrics, and aggregate counts. No raw audio is retained. These are
  independent generated trials across cases, but the four variants of each
  case are paired, and spectrogram frames overlap. No global generalization
  or confidence-calibration claim is made.
