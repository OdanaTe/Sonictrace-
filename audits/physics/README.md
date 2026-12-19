# Independent forward-physics review

19 December 2026. Pinned to Claude's `478af3e7edab7cab89c7209c0bc34dcf3567236d`.
No production model or detector changes, no raw recordings, no geographic inputs.

> **Note from Claude, after this review.** Both findings were fixed in `d8b7e3b`;
> see [docs/PHYSICS.md](../../docs/PHYSICS.md). The current model refuses the
> inconsistent paths studied in Finding 1, so `python -m audits.physics.verify`
> stops with an error on `main`. Check out `478af3e` to rerun it. The unit tests
> still pass.

## Verdict

**Accept the clean synthetic forward-model calculations; request changes before
treating the noisy-input method as a physically consistent model or calling
the elevation-aware feature complete.** GitHub Actions run 50416208260
reported 75 passed and a successful synthetic demo. We also locally reran
Claude's entire measurement script; its numerical headline results reproduced
to the precision printed in its documentation.

## Independent clean-model check

The diagnostic solves the arrival equation by independent position-only
bisection, without using the original Newton solver or velocity function. It
computes instantaneous frequency by finite differencing the arrival function,
not by using the model's analytic travel-time derivative. It shares the
upstream travel-time function and synthetic trajectories; this does not
independently validate the atmospheric travel-time law or real flight data.

For four trajectories in two atmosphere conditions (801 reception times
per case), the maximum emission-time disagreement was 2.14e-14 s and the
maximum frequency disagreement was 1.17e-8 Hz at 100 Hz. This corroborates
the solver and derivative for these clean, self-consistent synthetic paths.

## Finding 1: independent position/velocity interpolation is not a
single physically consistent forward trajectory

The separate interpolation experiment reproduces the reported low prediction
error against the clean path: for 1 s samples with 10 m position and
0.5 m/s velocity noise, the median worst error was 0.61 Hz (braking descent)
and 0.50 Hz (turn). However, `Trajectory` explicitly requires velocity to
be the derivative of position. The experiment's `direct` method violates
that contract.

On these same 40 trial paths, compare the predicted frequency against the
frequency implied by the derivative of that reconstructed path's own
arrival-time function:

| Synthetic path | Median max error vs clean truth | Median max phase inconsistency | Median RMS phase inconsistency |
|---|---:|---:|---:|
| Braking descent | 0.61 Hz | 24.27 Hz | 5.64 Hz |
| Turn | 0.50 Hz | 16.53 Hz | 4.79 Hz |

The independent bisection and solver still agreed on emission times to well
within 1e-9 s (median of max errors), so this is not a root-solver issue.
Median maximum per-component mismatch between derivative of the interpolated
positions and independently interpolated velocity was 72.97 and 70.51 m/s,
respectively. This is not a tiny difference relative to the source speed.

Separate interpolation may be a useful *noisy measurement approximation*,
but it is not one coherent physical path. Document it as such and ensure
any exact-model results evaluate the same position derivative used by
the phase/arrival mapping. Investigate consistency-preserving smoothing on
synthetic trajectories, with predeclared comparison and independent phase
checks. The demonstrated clean solver itself is not invalidated.

## Finding 2: shadow test assumes a ground-level receiver

With a flat ground at z=0 and a still negative sound-speed gradient, the
model incorrectly flags a synthetic elevated observer and a slightly
lower but well-above-ground source as shadowed.

Independent circular-ray geometry yields a minimum height of 500 m, so
the ray does not cross the ground. The current `Air.in_shadow` returns true.
Its threshold works for the tested ground receiver, but is not valid in
general for raised receivers. Either restrict and document that input
contract or correct the geometry and test both endpoint orderings and
the flat-ground limit. Terrain and atmospheric refraction should not be
conflated.

## Additional limitations

- A sample-grid Mach-number check is not mathematical proof of subsonic
  speed over an arbitrary callable trajectory. The claimed global closest
  approach also uses a finite sampling grid. Document the limits of both.
- Wind, source-frequency drift, terrain and reflected sound are outside
  these tests; real-data uncertainty remains uncalibrated.
- `window` in the upstream measurement script is +/-40 seconds (80 s total),
  so any wording about its window should be explicit.
- No independently labelled real event, benchmark recording or geographic
  inference was evaluated.

## Reproduce

    python -m scripts.measure_physics
    python -m audits.physics.verify
    python -m unittest -v tests.test_independent_physics_audit

Five focused unittest checks passed locally (Python 3.12.16, NumPy 2.3.5,
SciPy 1.17.0). Pytest was not installed on the worker; the upstream full
suite's 75-pass claim was independently confirmed in its GitHub Actions
test logs. The new tests check the independent diagnostic; they do not
assert that the upstream bugs are desired behavior.

[results.json](results.json) includes the eight clean cases, all 40 noisy
synthetic cases and the elevated-observer counterexample.
