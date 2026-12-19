# Trace computation performance audit

The detector association and shape classification are intentionally unchanged.
This branch optimizes two generic operations on temporally ordered traces. It
does not add location inference or change source identification behavior.

## Changes

- Prediction finds the short recent history window by binary search on the
  ordered timestamp list, then converts only that slice to arrays.
- The steepest-slope summary uses bounded local windows with the exact old
  inclusion predicate and the same numerical fit. Nonmonotonic input retains
  the original fallback for compatibility.

## Equivalence checks

Six new unit tests passed locally, including regular and irregular sampling,
short and stationary traces, unsorted legacy input, long prediction histories,
and a synthetic finder regression. All 52 trace summaries reconstructed from
the four real-recording CSV reports exactly matched the unmodified reference
version when re-evaluated on this worker. This comparison is between algorithm
versions on the same machine, not a claim that other environments reproduce
floating-point output byte-for-byte.

## Measured trace-operation speed

3-run medians; generated generic tone samples, not a full media-processing benchmark.
Predictor timings are for 200 calls on an existing track.

| Trace duration | Steepest summary before | After | Predictor before | After |
|---|---:|---:|---:|---:|
| 60 sec | 0.0068 s | 0.0066 s | 0.0108 s | 0.0060 s |
| 1 hour | 0.7155 s | 0.3494 s | 0.2307 s | 0.0062 s |
| 2 hours | 2.0989 s | 0.7409 s | 0.4273 s | 0.0045 s |

Rerun on 19 December 2026: the long-track predictor microbenchmark improved
roughly 37–94x, and the long-track steepest summary roughly 2–2.8x.
Short-summary timings were essentially unchanged. Full recording throughput
has not been measured.

The six focused unittest checks and all 52 archived-summary comparisons
passed locally. The worker lacks pytest; the complete existing test suite
was not run here. See the raw timing values in [performance.json](performance.json).

## Reproduce

From the repository root:

    git show f4e988c1dce9afbce43b8cc2d96a6d4c77ca3695:sonictrace/traces.py > /tmp/sonictrace-baseline.py
    python scripts/measure_track_performance.py --baseline /tmp/sonictrace-baseline.py --updated sonictrace/traces.py --fixtures docs/results --out /tmp/performance.json
    python -m unittest -v tests.test_trace_performance_equivalence

The benchmark reads derived trace CSVs only. It compares equal-length
calculations on the same machine and asserts exact parity. It may report
different wall-clock timings on slower or faster hardware. Its source is
the pinned Codex snapshot; the changes do not require Claude's or Codex's
branches to be modified.
