# Forward Doppler physics (Stage C)

`sonictrace/physics.py` predicts the frequency a fixed listener hears from an
aircraft flying a known path. Everything on this page is a **model prediction
checked against synthetic truth**. Nothing here has been compared with a real
recording, so it is verified mathematics, not a validated detection.

```
python -m pytest tests/test_physics.py -q
python -m scripts.measure_physics        # every number below
```

Revised after ChatGPT's review of `478af3e` (branch `chatgpt/physics-review`),
which reproduced the clean results and found two faults. Both are fixed here: see
[One path, one phase](#one-path-one-phase) and
[Shadow for any listener height](#shadow-for-any-listener-height).

## Model

Sound leaving position `x(t_e)` at time `t_e` arrives at

```
t = t_e + T(x(t_e))                                                   (1)
```

where `T` is the travel time. Crests leave every `1/f0` seconds, so

```
f_heard(t) = f0 * dt_e/dt = f0 / (1 + dT/dt_e)                        (2)
```

In uniform air `T = r/c`, and (2) becomes `f0 c / (c + v_r(t_e))`, with `v_r`
positive when receding. The aircraft is never evaluated at the reception time.

| Requirement | Where |
|---|---|
| Retarded emission time | `emission_time` solves (1) |
| Radial velocity at emission | `heard`, checked by `test_circling_the_listener...` |
| Propagation delay | `Heard.delay`; `closest_approach` returns both times separately |
| Variable velocity and altitude | `polynomial`, `from_samples`, `fit_track`, or any matching pair of functions |
| Sound speed | `sound_speed(temperature)`, `Air(c0, gradient)` |

**Solver.** Below Mach 1 the right side of (1) always increases, so there is
exactly one solution. Newton steps are kept inside a bracket, with bisection as a
fallback. Paths found to reach Mach 1 are refused (a [sampled check](#sampled-checks)). Sound from outside the given path is
returned as NaN, never extrapolated.

**Layered air.** If sound speed changes linearly with height, rays are circular
arcs and the travel time is exact:
`T = (2/g) asinh(g r / (2 sqrt(c_source c_observer)))`, with `g` the gradient.

### One path, one phase

Arrival time and phase follow from position; frequency follows from velocity. They
describe the same sound only if velocity is the derivative of position. An earlier
version of `scripts/measure_physics.py` interpolated the two separately. Its
frequency looked accurate, but its velocity differed from the slope of its own
positions by about 70 m/s, and its two phase routes disagreed by up to 22 cycles.

- `Trajectory` now refuses a path whose velocity differs from the slope of its
  position by more than 0.05 m/s (about 0.015 Hz at 100 Hz).
- `fit_track` builds one smooth path from noisy positions **and** velocities by
  weighted least squares. Velocity is the exact derivative of the fitted position.

### Shadow for any listener height

When sound speed falls with height, a ray is an arc that can sag below both ends.
`in_shadow` finds the arc's lowest point and reports True only if that is below
flat ground at z = 0. The earlier formula was right only for a listener on the
ground. Terrain is not modelled.

## Checks against known truth

| Check | Truth | Largest difference |
|---|---|---|
| Emission time equation | residual of (1) | below 1e-9 s (tested) |
| Frequency, 4 paths, 2 kinds of air | counting crest arrivals one by one | 2.5e-7 Hz at 100 Hz |
| Accelerating vertical climb | quadratic solved by hand | below 1e-8 Hz |
| Straight pass | closed form | below 1e-9 Hz |
| Circling the listener at 80 m/s | no shift at all | below 1e-9 Hz |
| Layered travel time, 9 cases | numerical ray tracing | below 1e-7 s |
| Phase of fitted noisy tracks | position-only bisection, then integrated frequency | below 0.001 cycle (tested) |
| Shadow flag, listeners from 0.5 to 600 m | lowest point of numerically traced rays | no disagreement |
| Simulated sound of a braking descent | existing detector, unchanged | under 0.15 Hz RMS |

Crest counting uses no Doppler formula and no solver, so it is independent of
(2). It does share the travel-time function, which ray tracing checks separately.

Clock times such as 1.8e9 s cost precision (about 1e-6 s). Use times relative to
the start of a recording.

## Findings

Values are for f0 = 100 Hz and scale with f0. Test paths: 70 m/s level and
climbing passes, a 75 m/s turn, and a descent braking from 100 m/s at 3.2 km.
Errors are the largest within 40 s of the heard closest approach.

### 1. Shortcuts fail, and fitting does not hide it

| Path | State at reception time | Same, shifted by d/c | Best shift and best f0 |
|---|---|---|---|
| Level | 4.5 Hz | 0.9 Hz | 0.3 Hz |
| Climb | 4.5 Hz | 1.0 Hz | 0.3 Hz |
| Braking descent | 14.1 Hz | 6.4 Hz | 4.2 Hz |
| Turn | 3.5 Hz | 0.6 Hz | 0.2 Hz |

### 2. The steepest fall is not closest approach for a manoeuvring aircraft

For a straight, steady pass it marks the **undelayed** closest approach exactly
(`docs/RESEARCH.md`). That rule does not carry over. The steepest point was
0.3 s late for the turn and **7.2 s early for the braking descent**. Fit the whole
curve; do not read a time off its middle.

### 3. Sound speed cannot be learned from one curve

Multiply the path and the sound speed by the same factor and the curve is
unchanged. An error in assumed sound speed therefore passes straight into fitted
speed and distance: assuming 25 C when it is 15 C inflates both by 1.7%.

If the path is fixed by outside data, the mistake does show. The same 10 C error
changes the curve by 0.35-1.4 Hz, of which 0.25-1.0 Hz remains after the best
time shift and f0.

### 4. Air temperature at height matters for high aircraft

Standard cooling of 6.5 K per km, compared with uniform air (value left after the
best shift and f0 in brackets):

| Path | Using the ground value | Using the mean along the path |
|---|---|---|
| Level, 1 km up | 0.17 Hz (0.12) | 0.01 Hz (0.00) |
| Level, 5 km up, 137 m/s | 2.39 Hz (1.61) | 0.08 Hz (0.07) |
| Climb, 8 m/s | 0.12 Hz (0.10) | 0.15 Hz (0.05) |
| Braking descent | 0.79 Hz (0.51) | 0.20 Hz (0.11) |

A single path-mean sound speed is good enough for level flight. Use the ground
value only for low aircraft.

### 5. Noise in flight data outweighs numerical error

Median over 20 trials of the largest error within 40 s either side of the heard
closest approach (80 s in all). Noise: 10 m in position and 0.5 m/s in velocity,
independent in every sample. The fitted track has knots every 20 s.

| Samples every | 1 s | 5 s | 10 s | 20 s |
|---|---|---|---|---|
| **Braking descent** | | | | |
| Spline through positions | 24.5 Hz | 3.5 Hz | 1.5 Hz | 0.49 Hz |
| Old shortcut (inconsistent) | 0.67 Hz | 0.51 Hz | 0.50 Hz | 0.38 Hz |
| `fit_track` | 0.09 Hz | 0.12 Hz | 0.23 Hz | 0.40 Hz |
| **Turn** | | | | |
| Spline through positions | 18.0 Hz | 2.4 Hz | 1.1 Hz | 0.49 Hz |
| Old shortcut (inconsistent) | 0.53 Hz | 0.46 Hz | 0.34 Hz | 0.31 Hz |
| `fit_track` | 0.05 Hz | 0.12 Hz | 0.14 Hz | 0.28 Hz |

The rule for accepting `fit_track` was written into `sampling()` before its first
run: phase routes within 0.01 cycle, and less error than the spline, in every
case. It passed all eight. Its phase gap was at most 0.000003 cycle, including
against emission times found by position-only bisection. It also beat the shortcut
in seven of eight cases; at 20 s on the braking descent the shortcut's frequency
was slightly closer (0.38 against 0.40 Hz). Arrival times improved too, for
example from 98 to 9 ms at 1 s sampling.

Differentiating noisy positions ruins the prediction, and denser samples make it
worse. Without noise, a spline is off by at most 0.005 Hz at 20 s sampling, and
straight lines between samples by up to 3.2 Hz.

**Knot spacing is a real choice, not a detail.** A path that weaves every 12 s is
smoothed away by 20 s knots, giving errors of about 7 Hz. The returned misfits
expose this: near 1 is healthy, and here the velocity misfit was 16. With few
samples per knot the misfits run low (about 0.6 at 20 s), so they are a warning
light, not a calibrated test. The noise model is simple; real position errors are
often correlated, which the fit does not know about.

### 6. What a curve alone can and cannot tell

- Rotating or mirroring the path about the listener changes nothing (in uniform
  air). Height and sideways distance cannot be told apart.
- With exact f0, the curve gives range as a function of time up to an unknown
  constant, with no assumption about path shape. Finding that constant needs an
  assumption, such as straight flight.
- A 1% error in f0 makes the range drift by 289 m over 80 s. A change in engine
  speed has the same effect as motion.

## Sampled checks

Three safeguards look at a finite number of times. They are not proofs.

| Check | Samples | What it can miss |
|---|---|---|
| Below Mach 1 | 2,001 | A burst shorter than the spacing. Speed between samples can exceed the sampled maximum by at most (top acceleration) x (spacing) / 2 |
| Closest approach | 5,001, then every promising dip is refined | A dip wholly between two samples. The distance is then at most (top speed) x (spacing) / 2 too large |
| Velocity matches position | 2,000 intervals, 5 points each | A mismatch that averages to zero inside every interval |

For a 180 s path at 100 m/s, the closest-approach bound is 1.8 m. Ordinary
aircraft change speed far too slowly to hide from the Mach check: at 10 m/s^2 the
possible excess is 0.45 m/s. The blind spot is real for arbitrary functions, and
`test_subsonic_check_is_only_a_sample` shows one that gets through. The solver
also refuses any solution at which the aircraft approaches faster than sound.
If several approaches are equally close, the earliest found is returned, and at
most the 20 deepest dips are compared.

## Assumptions

1. **No wind.** This is the largest known gap. `doppler-locate` reports that
   adding wind and temperature aloft cut one real curve's error from 0.55 to
   0.21 Hz (its figure, not checked here).
2. Constant source frequency: no change in engine speed.
3. A point source and a fixed listener.
4. Direct sound only: no ground reflection, echoes or scattering.
5. Layered air: sound speed is linear in height, with flat ground at z = 0.
6. Below Mach 1 throughout.

## Limitations

- Only frequency is modelled. `waveform` has constant loudness: no spreading,
  absorption or direction effects.
- `in_shadow` marks where a direct ray would dip below flat ground. Real sound
  leaks into that region; predictions there should not be used.
- The module works in relative metres. It takes no geographic coordinates and
  contains no search.

## Unresolved scientific questions

1. **Wind.** How large is its effect on our paths, and can it be separated from
   aircraft speed?
2. **Engine speed.** How much does a real propeller's frequency vary during a
   pass? Constant-speed propellers should help, but we have no data.
3. **Real flight data.** Are its position errors correlated, and how stale are
   its velocities? The answer decides the weights and knot spacing in `fit_track`.
4. **Identifiability.** With real noise, how wide are the joint ranges of speed,
   distance and f0 from one curve? How much do harmonics help?
5. **Ground reflection.** Can interference between direct and reflected sound
   bias a measured frequency, or only its strength?
6. **Validation.** No test here uses a real aircraft with a known path. That
   needs an authorised recording together with its flight data.
