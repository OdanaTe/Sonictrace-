# SonicTrace — Project Instructions

## Mission

SonicTrace is a lightweight Python research experiment investigating whether
subtle acoustic signatures, particularly aircraft Doppler signatures, can be
detected in video recordings. The initial hypothesis is that one video may
contain acoustically measurable information. The immediate goal is to prove
the signal-processing technology, not build a commercial product.

## Core research reference

Study the original demonstration and its full transcript:
https://youtu.be/UytYrhYLOKI

Preserve high-resolution spectrogram analysis, faint aircraft signatures,
aircraft Doppler frequency curves, ADS-B trajectory information, closest point
of approach, propagation delay, observer and aircraft elevation, digital
elevation models, retarded emission time, radial velocity and the Doppler
equation, predicted curves versus observed spectrogram energy, multiple
acoustic events and their relative timing, and independent validation.
Do not substitute a simple frequency shift or reception-time approximation
for proper physics.

## Research decision of 19 December 2026

Run automatic trace discovery and direct spectrogram scoring in parallel.
Never require an unbroken linked trace before testing a physical prediction.
For a controlled pair, fit event one's clock offset and pitch, then keep the
predicted heard interval fixed and adjust only event two's pitch. Score both
events separately and test wrong intervals, missing events and competing
sounds. A missed trace alone cannot establish silence.

Label any hand tracing as manual. The video's faint single-event check uses
the same footage. Reserve independent validation for a separate recording
with independent labels. See [the experiment](docs/LOCKED_PAIR.md).

## Development philosophy

- Keep everything simple, modular and Python-first.
- No SaaS, subscriptions, accounts, payments or unnecessary infrastructure.
- Avoid premature optimization and unnecessary dependencies.
- Document scientific assumptions, make experiments reproducible and test
  every important calculation.

## Stages

1. **A: Audio processing.** Extract audio, normalize formats, produce
   spectrograms and inspect frequency patterns.
2. **B: Acoustic detection.** Identify candidate tonal traces, estimate their
   frequency trajectories and quantify confidence.
3. **C: Doppler modelling.** Implement propagation and Doppler equations,
   including retarded emission time.
4. **D: Benchmark validation.** Use an authorized copy of the creator's
   intentionally published recording, https://youtu.be/4CxVxuMVkMc, and compare
   measurements with the published demonstration.
5. **E: Controlled location research.** Investigate only recordings with
   explicit authorization or intentionally published research benchmarks
   whose ground truth is disclosed. Do not build a general-purpose tool for
   pinpointing unsuspecting people's locations from arbitrary videos.

## Scientific integrity

Distinguish measured data, model predictions, hypotheses and validated results.
Never invent measurements or claim successful detection without evidence.
Explain questionable assumptions and uncertainty. A plausible-looking curve
is not proof of aircraft detection; require measurable evidence and independent
validation.

Questions include minimum useful SNR, compression stability, frequency
trajectory accuracy, sensitivity to atmospheric sound speed and representation
of uncertainty. Account for motion, finite propagation speed, emission-time
position, radial velocity, relative altitude and changing speed/direction.

## Repository standards

- Keep README.md and dependency specifications up to date.
- Add automated tests.
- Keep raw recordings and large datasets out of Git.
- Use descriptive commits and feature branches.
- Do not merge into main without the owner's approval.

## Collaboration

ChatGPT independently reviews architecture, scientific reasoning, Doppler
physics and test results. Do not assume another AI's conclusions are correct.
When completing a task, report what changed, why, how to run it, test results,
known limitations and recommended next task.
