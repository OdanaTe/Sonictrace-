# Synthetic compression robustness

19 December 2026. Candidate-level measurements only, not aircraft identification
or location inference.

## Results

We ran the predeclared [protocol](PROTOCOL.md) on the unchanged detector at
`f4e988c1dce9afbce43b8cc2d96a6d4c77ca3695`. The 48 generated waveforms
(36 fly-by signals, 12 negative controls) were each analysed as uncompressed and
three compressed variants, for 192 analyses. Each paired set used the same
source samples, verified by the source waveform SHA-256.

| Variant | Recovery (union) | Single-track recovery | Lost vs PCM | Gained vs PCM |
|---|---:|---:|---:|---:|
| PCM | 27/36 | 21/36 | 0 | 0 |
| AAC-LC 64 kb/s | 27/36 | 21/36 | 0 | 0 |
| AAC-LC 32 kb/s | 25/36 | 20/36 | 2 | 0 |
| Opus 24 kb/s | 27/36 | 19/36 | 0 | 0 |

Recovery requires >=50% of the central 40 seconds to have falling candidate
trace points within 1.5 Hz of known synthetic instantaneous frequency. Union
coverage allows multiple fragments; single-track coverage does not. Only
matched points contribute to frequency RMS, so that metric cannot be used as
an unconditional accuracy estimate.

| Generated C/N0 | PCM | AAC 64 | AAC 32 | Opus 24 |
|---|---:|---:|---:|---:|
| 9 dB-Hz | 4/12 | 4/12 | 3/12 | 4/12 |
| 15 dB-Hz | 11/12 | 11/12 | 10/12 | 11/12 |
| 21 dB-Hz | 12/12 | 12/12 | 12/12 | 12/12 |

All four codecs recovered the same number of strong cases. Equal recovery
counts do not mean identical traces: relative to PCM, AAC 64 changed coverage
in 13/36 positive cases, AAC 32 in 15/36 and Opus in 15/36. The largest absolute
loss in coverage was 43.1 percentage points (AAC 32). Median paired coverage
change was zero for all three codecs.

| Negative control (4 unique cases each) | PCM | AAC 64 | AAC 32 | Opus 24 |
|---|---:|---:|---:|---:|
| White noise | 0/4 | 0/4 | 0/4 | 0/4 |
| Stationary tone | 0/4 | 0/4 | 0/4 | 0/4 |
| Slowing machinery tone | 4/4 | 4/4 | 4/4 | 4/4 |

Entries count cases yielding at least one falling trace; each machinery
case yielded exactly one. Falling tonal shape is not source identity. The
compression trial reinforces that warning rather than showing improved
aircraft discrimination.

## Reproduce

From the repository root, install the existing requirements and FFmpeg
with the native AAC and libopus encoders, then run:

    python -m unittest -v tests.test_compression_audit
    python -m audits.compression.experiment --jobs 4 --out outputs/compression.json

All seven new unit tests passed on Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0
and FFmpeg 7.1.6. No new dependency. The local worker lacked pytest, so the
existing repository-wide pytest suite was not executed here. The GitHub
workflow can run it separately.

[results.json](results.json) contains every case and variant, version metadata,
source-waveform hashes, unchanged trace-module SHA-256 and aggregate metrics.
The source files were pinned and their original Git blob hashes verified.
Every positive variant had 160 eligible frames; AAC decoding yielded 32 extra
samples at 2 kHz, outside the central scoring interval. No audio is retained
in the result.

## Interpretation and limitations

These are synthetic signal-recovery measurements, not real-world sensitivity,
specificity or validated source detection. Twelve positives per C/N0 is a small
sample; the codecs of each waveform are paired and overlapping frames are not
independent. Noise is white, the microphone is simulated, the signal is a single
constant tone emitted along a straight subsonic path, and the files have just
one encode/decode cycle. Results depend on encoder implementation, settings,
sample rate, background sound and input. They cannot establish whether the
original demonstration's recording is recoverable or whether removal,
masking or other privacy protections work. Further tests should use independent
labelled audio and realistic noise, without location inference.
