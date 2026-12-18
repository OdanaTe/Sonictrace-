# SonicTrace — independent validation follow-up

Date: 19 December 2026. An independent review of the actual real-audio reports and the updated generic tonal tracker. Does not identify aircraft or infer recording locations; all location-aware analysis is outside this audit.

## Two pinned snapshots

- Baseline real-recording reports: commit `79136e4e8432886d764c3fbd7245ad0f2c5b6c2c`.
- Updated tracker and reports: commit `1e173015c3a502d2a887f7ec0139d23cdc09badc`.
- Source: https://github.com/OdanaTe/Sonictrace-/tree/claude/real-audio-validation. The exact two snapshots are copied in fixtures.json. Neither Claude's branch nor main has been edited.

## Reproduce

The report evaluator only requires Python 3.11+.

    python -m unittest -v
    python evaluate_reports.py --out evaluation.json

The synthetic stress tests require NumPy, SciPy, and FFmpeg (for AAC). Point them at a checked-out SonicTrace snapshot:

    python robustness.py --repo /path/to/sonictrace --out synthetic-current.json
    python check_gap.py --repo /path/to/sonictrace

The gap diagnostic deliberately returns code 1 when elapsed time between linked peaks exceeds the configured maximum. This is a semantics check, not a production test. Full test suites were not rerun here.

## Real results, baseline vs update

| Metric | Baseline | Updated |
|---|---:|---:|
| Jet falling candidates | 5 | 5 |
| Jet candidates overlapping the approximate post-20s interval | 3 | 4 |
| Jet falling candidates beginning at or after 20s | 0 | 0 |
| Jet falling candidate union duration | 29.5 s | 29.5 s |
| Road control falling candidates | 3 | 3 |
| Road control candidate rate | 0.680/min | 0.680/min |
| Road control recordings with at least one falling candidate | 2/2 | 2/2 |

The source description says the aircraft sound begins a little after 20 seconds. Use 20s only as an approximate, permissive lower bound, not an exact human-annotated event. The earlier declared pass rule is satisfied by both snapshots, but **every qualifying candidate began well before that approximate onset**. A crossing trace might mix different sounds; this is not positive verification. The conditional control candidate count describes falling tracks, not a false-positive probability or independent events.

## Synthetic stress-test comparison

Three deterministic noise seeds per scenario; target is a generic falling tonal glide. Coverage is the fraction of frames captured by matching falling traces (see robustness.py for the exact definition). No source labels or position estimates.

| Condition | Baseline coverage | Updated coverage | Fragments baseline -> updated |
|---|---:|---:|---|
| White noise | 99.6% | 100.0% | 2,1,1 -> 1,1,1 |
| Colored noise | 98.0% | 98.6% | 2,2,1 -> 2,2,2 |
| Gust proxy | 83.0% | 83.0% | 2,2,2 -> 2,2,2 |
| Overlapping tone | 98.7% | 99.1% | 2,1,1 -> 1,1,1 |
| Four-second dropout | 91.0% | 93.7% | 2,2,2 -> 2,2,2 |
| AAC compression | 99.9% | 100.0% | 1,1,1 -> 1,1,1 |

Noise-only and stationary-tone control clips produce zero falling candidates in both trackers. The non-aircraft falling glide produces one per clip (three trials) in both. Small synthetic sample; controlled clips are not representative of all field conditions.

## Code review

- The new association cost includes a stale-track penalty and allows deviations from predicted slope, improving some continuity. The small colored-noise suite now fragments one additional trial. Gust-like noise remains a problem.
- The earlier 1.75s versus 1.5s gap discrepancy still exists: expiration occurs after matching. Decide whether max_gap_s is the elapsed peak-to-peak bound or a missing-frame duration and document/test the boundary.
- The new cost divides by max_gap_s and gate_hz. Validate these settings as strictly positive or explicitly handle zero as a meaningful setting, then add boundary tests.
- The implied speed field assumes a complete constant-tone pass. For unrelated or partial tracks, it must not be interpreted as a measured speed or used as a verified source classification.

## Recommendation

Keep the original and updated reports as independent baselines. Do not tune pass criteria after seeing them. Review the propeller recording with independent event labels and separate actual source evidence from candidate counts. Avoid adding location calculations or other product infrastructure until real tonal detection is validated.

The seven evaluator unit tests pass. The two synthetic audits each have 27 trials.
