# SonicTrace · 1 video = 1 place

**Research hypothesis, 19 December 2026.** Can the audio of one authorised
video distinguish its known recording site from plausible alternatives?
One video can contain several aircraft events. **No verified site result yet.**

[Offline interactive dashboard](SonicTrace-progress.html) · [Original demonstration](https://youtu.be/UytYrhYLOKI) · [Benchmark](https://youtu.be/4CxVxuMVkMc)

## What has been demonstrated?

| Question | Evidence |
|---|---|
| Can we model a flyover? | Synthetic checks include emission-time radial velocity and sound delay. |
| Can we recover real aircraft signatures? | Unverified. The Beech development guides each had nearby peaks at 40/41 times. No tested hop gave a complete track. |
| Can two events support one model? | Synthetic only. The added evidence check accepted 64/64 nominal pairs, 63/64 with gaps, and 46/64 with speed 5% higher than predicted. |
| Can an absent event fool the scorer? | Yes. It accepted 1/64 second-only clips and 0/64 first-only clips. |
| Did we identify one place from one video? | Untested. No authorised benchmark audio was analysed. No independent validation yet. |

## What would count as success?

1. Use only authorised recordings with known ground truth or deliberately
   published benchmarks with disclosed ground truth. Freeze the comparison
   sites, error tolerance and ambiguity rule before examining scores.
2. Keep the answer separate from scoring. Compare predicted Doppler curves
   directly with the spectrogram. Account for elevation, slant distance,
   propagation delay and radial velocity at emission. Preserve the predicted
   timing between events in the same recording.
3. Report the rank of the true site, distance error, margin over competing
   sites and uncertainty. Return **inconclusive** if the data cannot
   distinguish sites. Winning a small comparison cannot establish uniqueness
   across a wider area.
4. Repeat with a separate authorised recording. The creator's hand-traced
   event in the same footage is a cross-check only.

[Original method](RESEARCH.md) · [Synthetic comparison](EVENT_EVIDENCE.md) · [Codex field measurements](https://github.com/OdanaTe/Sonictrace-/blob/ef95c3354adb6023b6bc505e599725e1be7bf13a/audits/temporal/README.md)
