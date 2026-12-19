# Second experiment, fixed after the first experiment and before new cases

The first study showed a high rate of false agreement with a known Doppler
curve when the stationary source changes pitch smoothly. Now compare the
same physical prediction against both linear and smooth stationary drift.
Use fresh families 1000–1063 with the unchanged generator, independent of
the first 64. Only close, linear and smooth inputs, only the 1 s window,
same two harmonics and 0.25 s hop. Score every clip, even if tracking failed.

The physical prediction is supplied exactly, including its two endpoints.
This favors the physical model and is an optimistic diagnostic. Anchor all
stationary alternatives at the same endpoints. Use a linear drift and a
grid of smooth tanh drifts with scale 3 to 9 s by 0.25 s. Choose the best
stationary alternative on frames with centres 3.5–5 s from centre, then
compare against the physical prediction only on frames centred within 2 s.
No shared audio samples between training and test windows. Break ties by
grid order (linear first). Use the mean dB score in PROTOCOL.md.

Report positive physical-minus-alternative margins, median margins,
95% Wilson intervals for the win proportion, and the linear-only reference
on the same held-out frames. Separately count margins above +1 dB, below
−1 dB and otherwise inconclusive for the selected alternative. This band is
an illustrative abstention rule, without calibration. Do not tune it on
these outcomes. No classification or deployment claim.
