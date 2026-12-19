# Paired synthetic reliability study (v1)

Baseline 04db1dfdbf84a697027d16a5bb19f4b3fb14f922. Freeze before scoring.
The question is whether shorter windows preserve a rapid pitch drop and
whether the same evidence also appears without motion.

## Sampling and design

Generate 64 independent families, NumPy seeds [190126, i] for i = 0..63.
Within each family share the noise samples, fundamental (uniform 80–120 Hz),
speed (55–85 m/s), first overtone amplitude (0.4–1), random phases and nominal
fundamental C/N0 (12–24 dB-Hz). Mix white noise and first-order low-pass
noise with equal probability. Normalize the latter's theoretical spectral
density at 100 Hz. No codec, wind, multipath or microphone model.
Use 40 seconds at 2 kHz. Use matched 2 s and 1 s Hann windows each at
0.25 s hop. Keep detector settings frozen. Each family has five inputs.

1. Close straight pass, slant distance uniform 350–700 m.
2. Distant straight pass, slant distance uniform 2200–3600 m.
3. Stationary linear pitch change matching the close curve at ±5 s,
   constant outside that interval.
4. Stationary smooth pitch change following a tanh function through those
   endpoints with time scale uniform 3–9 s.
5. Noise alone.

Both stationary oscillators and the close pass use the same amplitude
envelope to isolate the effect of pitch shape. Retarded emission time in
still air, c = 343 m/s, undelayed CPA 20 s. Controls are designed hard
examples. They do not estimate the prevalence of real machines.

## Outcomes

Primary paired outcomes are close-pass recovery and any falling trace on
each stationary pitch control. For recovery, one falling trace must match
one true harmonic within 1.5 Hz on at least 33 of the 41 frame centres in
[15,25] s, including at least one centre in each outer second. Score distant
passes separately. Report any falling trace and counts for all inputs.
Also apply the identical close-pass matching rule to both stationary
controls to measure false agreement with the expected trajectory.

Secondary check of the original spectrogram scoring concept with the exact
synthetic prediction supplied. Average interpolated spectrogram SNR in dB
along the fundamental and its second harmonic equally over those 41 frames.
Compare the physical curve against a linear frequency drift connecting
the same two endpoints, on close, linear and smooth cases. Report how often
the physical curve scores higher and the median margin. No search or fitting.
This is a diagnostic with privileged information, not an operational classifier.

For each binary endpoint report both counts, paired gains and losses, and
the 1 s minus 2 s change with a 95% paired percentile bootstrap interval
(10,000 whole-family resamples, seed 419). Also report Wilson intervals for
individual proportions because a bootstrap can collapse at a boundary.
Use no per-frame independence assumption. Intervals are descriptive for
the stated simulation only. Do not choose thresholds or change the detector
in response. Report the exact stationary phase mimic separately as an
identifiability counterexample and exclude it from trial counts.
