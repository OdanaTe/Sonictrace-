# SonicTrace Phase 1: independent robustness review

**Scope:** The uploaded Phase 1 ZIP only. No Git operations or modifications to Claude's working branches. No real-world recording was available; all tests use synthetic signals and do not identify aircraft or infer locations.

## Baseline
- Archive SHA-256: `bc8b408205a8f0406538940c5eb8c4cf6001844cac0b0ce76c9b3a942ccf825c`
- Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, FFmpeg 7.1.6.
- Existing pytest suite was not rerun because pytest was not installed in this environment. This audit is separate from Claude's reported tests.

## Reproduce
Extract the original Phase 1 archive. From the directory containing these scripts, run:

    python robustness.py --repo /path/to/extracted/Sonictrace--claude-sonictrace-prototype --out results.json
    python check_gap.py --repo /path/to/extracted/Sonictrace--claude-sonictrace-prototype

The second command intentionally exits with code 1 if the peak-to-peak gap bound is violated. NumPy and SciPy are required; FFmpeg is required for the optional AAC case. No internet needed.

## Results
27 total 60-second synthetic trials (three fixed random seeds per scenario). A generic falling tone was embedded in six positive scenarios. A frame counts as covered if a falling track is within 1 Hz of ground truth and at least 80% of that track's samples match the target. This is a tracking-quality measure, NOT an aircraft-detection success rate.

| Condition | Mean target frame coverage | Matching falling fragments, by trial |
|---|---:|---|
| White noise | 99.6% | 2, 1, 1 |
| Colored noise | 98.0% | 2, 2, 1 |
| Gust-like noise | 83.0% | 2, 2, 2 |
| Overlapping rising tone | 98.7% | 2, 1, 1 |
| Four-second target dropout | 91.0% | 2, 2, 2 |
| AAC round trip | 99.9% | 1, 1, 1 |

Nine negative-control clips (three each):
- Colored noise alone: zero falling candidates.
- Steady tone: zero falling candidates.
- Non-aircraft falling-frequency glide: one falling candidate per clip.

## Prioritized findings
1. Falling-trace detection is not source classification. The ordinary pitch glide control generated falling tracks in all three trials, consistent with the current code's explicit candidate-only language. Do not represent these as aircraft evidence.
2. Frame coverage conceals fragmentation. Under gust-like noise, every trial returned two matching tracks and the longest covered only about 42% of frames. The paired coverage and fragment metrics should be maintained independently.
3. `max_gap_s` semantics need clarification. A constructed spectrogram with a 1.75 s peak-to-peak gap yielded a single trace despite `max_gap_s=1.5`. In `find_traces`, matching precedes expiration. If the parameter means maximum elapsed gap between peaks, reject expired tracks before matching and add a regression test. If it measures missing-frame duration instead, rename/document it and add a boundary test. The exact choice should be made explicitly.
4. Continue to require authentic positive and negative recordings with documented permission and labels. Add real environmental noise, diverse devices, and real compression conditions before making claims about field performance.

## Limits
Small synthetic sample; a relatively clear generic tone; simplified colored noise and gust proxy; no true atmospheric noise, real road recordings, reverberation, or independent audio labelers. AAC was tested once at 24 kbit/s and 16 kHz with three noise seeds. Codec delay was not independently calibrated. No evidence here validates aircraft recognition, ADS-B matching, or recording-location accuracy.

## Handoff
Keep this diagnostic separate from the production detector. Review and decide the gap semantics, preserve candidate-only reporting, run the diagnostic against the merged repository, and compare changes with the baseline. Obtain authorized real media before making further accuracy claims.
