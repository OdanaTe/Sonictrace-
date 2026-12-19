# Frozen synthetic comparison, 19 December 2026

Start from the two-event scorer in 8bfdd2f. Keep its exact geometry, clock
search, ±2 s timing alternatives, pitch budget, noise and baseline decision.
Score each event against controls translated ±8 and ±12 Hz, subtracting the
median of the four best dB scores. Give each control the same clock and pitch
budget as the corresponding event. Event two stays locked to event one.

Use white noise seeds 20000–20098 as calibration. For event one take the
largest of the 99 first-event contrasts. For event two take the largest
contrast across all 99 clips and all nine possible first-event anchors.
Require strict exceedance of both cutoffs AND the earlier rule. This is a
conservative noise screen. It cannot provide an aircraft probability.

Use seeds 30000–30063, paired within each seed, for clean pairs, central
gaps, first only, second only, noise, linear sweeps, a stationary oscillator
with a smooth tanh pitch change, true speeds 5% higher than predicted,
and event two arriving two seconds late. For the oscillator match the
frequency and slope at heard CPA and use asymptotic half-swing f0*v/c.
All cases have the same white background. Count baseline and screened
passes separately for every case. Preserve all failures. No retuning.
