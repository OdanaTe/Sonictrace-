# Does denser sampling recover the fast drop?

**No hop recovered a complete Beech drop.** Halving the hop kept more of
the upper band on one link, but that link still failed the duration cut.
Halving it again added no coverage. Both shorter hops increased incorrect
joins on known-source audio and false falling traces on field controls.
Keep the production defaults unchanged.

[Scoring frozen at 8c01557](PROTOCOL.md) before detection, based on
651b5c4. This tests the [ideal-peak replay](https://github.com/OdanaTe/Sonictrace-/tree/ec64a2a/audits/field_links)
on complete waveforms. All comparisons use a 1 s Hann window, the original
1 Hz gate and the same read-only samples. All three use the identical
41 quarter-second centres per guide. Extra frames can aid linking but
cannot increase the denominator. This is a development audit. No recording
has independent audible event boundaries and no sound identity is verified.

## Peak visibility and tracking

Each cell under a hop gives **links touching the guide / most matching
centres on one link** before the detector's duration and fill cuts. Even
a single contact counts. A complete span needs 33 centres and support
in both outer seconds. No guide had a span, even before filtering.

| Guide | Visible at all hops | 250 ms | 125 ms | 62.5 ms |
|---|---:|---:|---:|---:|
| Beech lower | 40/41 | 2 / 36 | 2 / 36 | 2 / 36 |
| Beech upper | 40/41 | 18 / 12 | 8 / 18 | 7 / 18 |
| Spitfire, exploratory | 38/41 | 13 / 16 | 5 / 26 | 4 / 26 |
| An-70, exploratory | 33/41 | 6 / 16 | 5 / 16 | 5 / 16 |

* **Beech lower.** Two falling traces at every hop. The first ends
  before 441 s. The second matches 441.25–450 s on the common grid.
  Only that second trace qualifies for the chapter (IDs 4, 3, 3). One
  candidate per hop, zero paired gains or losses. No continuity gain.
* **Beech upper.** The longest contact improves from 447.25–450 s to
  445.75–450 s at both shorter hops. All contacts fail duration. The
  ideal replay's 41/41 at 62.5 ms on both guides did not transfer.
* **Exploratory files.** Neither guide has any returned contact, including
  the Spitfire's improved 26-point link. The Spitfire instead triggers on
  a different band (about 105 to 96 Hz) at every hop. The An-70 returns
  no trace. No hits or misses assigned. Subjective guides may switch
  between neighbouring tones, particularly late in these clips.

### What happens between the scoring times?

![Extra frames near the two Beech gaps](gaps.png)

This [post-run inspection](gaps.json) looks at the native frame centres.
At 62.5 ms the lower guide has four consecutive centres outside the
strict matching tolerance (440.875–441.0625 s), the upper three
(445.5–445.625 s). At 441.0625 s the second trace is just outside
tolerance, about 1.51 Hz from the guide. The apparent gap depends on
the guide and tolerance. The lower-panel crosses mark missing nearby
peaks, not silence. The upper panel plots actual lower-band trace points
from 440 s and checks nearby peaks from 440.5 s.

The shorter-hop second traces already pick up a point at 440.125 s
near 101.92 Hz while the first trace follows about 104.90 Hz. They then
skip roughly a second before returning near 102 Hz. This possible
association problem would be hidden by comparing trace endpoints alone.
No link meets the frozen four-point off-guide warning rule on the shared
grid. Independent field identities are unavailable. The gate compares
both prediction and last pitch, so these observations alone cannot prove
which matching decision caused a break.

## Negative field recordings

Across **16 controls, 2,284.6595 s (38.08 min)**, both shorter hops
triggered the same two files as 250 ms. Zero file gains and zero losses.
The table counts operational false falling traces, including overlaps.

| Control set | Files | 250 ms | 125 ms | 62.5 ms |
|---|---:|---:|---:|---:|
| Prior field controls | 8 | 0 | 0 | 0 |
| Labelled controls | 6 | 1 | 3 | 2 |
| Original traffic | 2 | 1 | 1 | 1 |
| Total falls | 16 | 2 | 4 | 3 |
| Falls per minute | | 0.05252 | 0.10505 | 0.07879 |

Only tractor 42993603 changed the fall count. Highway from bridge center
had one throughout. The returned-pair continuation heuristic flagged
22, 17 and 16 pairs across the controls. These can include unrelated
sounds. The mixed jet file had two falls starting at 0.5 s at every hop.
That file is excluded from control rates because it contains an aircraft.
Falling traces do not count independent events.

## Incorrect associations on known-source signals

The full audio switch tests include window overlap, unlike the ideal
replay. Each cell gives **erroneous joins / same-source continuations**
on returned traces across four seeds. Unbridged traces score neither.

| Condition | 250 ms | 125 ms | 62.5 ms |
|---|---:|---:|---:|
| 102 → 100 Hz switch | 0 / 0 | 2 / 0 | 2 / 0 |
| 102 → 101.25 Hz switch | 2 / 0 | 3 / 0 | 3 / 0 |
| Crossing ±1 Hz/s, equal | 1 / 4 | 5 / 1 | 4 / 3 |
| Crossing ±1 Hz/s, second half amplitude | 0 / 5 | 0 / 5 | 0 / 5 |
| Crossing ±3 Hz/s, equal | 0 / 4 | 0 / 4 | 2 / 1 |
| Crossing ±3 Hz/s, second half amplitude | 0 / 5 | 0 / 5 | 0 / 3 |
| Total | 3 / 18 | 10 / 15 | 11 / 12 |
| Files with errors (of 24) | 3 | 8 | 8 |
| Files without any supported bridge | 7 | 4 | 6 |

Switches have no correct continuation by design. An unbridged crossing
may reflect fragmentation. These small constructed trials do not estimate
field error probability.

## Synthetic negative controls

| Set | Inputs | Falls at 250 ms | 125 ms | 62.5 ms |
|---|---:|---:|---:|---:|
| 30-minute noise trials | 6 | 0 | 0 | 0 |
| Cars, engine and hum | 4 | 2 | 2 | 3 |
| Fast-drop machine and noise | 32 | 16 | 27 | 28 |
| Noise, stationary and glide | 9 | 3 | 3 | 3 |
| Compression controls, including PCM | 48 | 16 | 16 | 16 |
| Falls per minute over 16,460.384 s | 99 | 0.13487 | 0.17497 | 0.18226 |
| Files triggered | 99 | 37 | 37 | 38 |

The 25 m/s car gained a trigger at 62.5 ms. No synthetic trigger was
lost relative to 250 ms. Most extra traces came from the same machine
sweep under different noise. Long noise dominates synthetic exposure and
codec variants reuse sources. Association probes are scored separately.

## Cost and reproducibility

| Field batch (20 complete files, 3,090.323 s) | 250 ms | 125 ms | 62.5 ms |
|---|---:|---:|---:|
| Wall seconds, sum | 10.079 | 20.628 | 41.435 |
| CPU seconds, sum | 9.902 | 20.446 | 40.605 |
| Peak worker RSS, MiB | 349.55 | 586.45 | 1,024.46 |

For the 123 synthetic inputs including association probes, summed wall
times were 38.566, 77.331 and 152.776 s. Maximum RSS reached 634.35,
1,120.50 and 2,146.26 MiB respectively.

One run per condition on Linux, Xeon Platinum 8573C, a two-CPU quota,
8 GiB memory limit. Field and synthetic runs overlapped. Each forked
worker inherited the same decoded input for that file. RSS includes the
interpreter, inherited buffers and scratch memory. The peak field input
was the 811 s wind recording. Timing covers spectrogram and tracking only,
excluding the separate link observation, which reproduced the timed traces.
Timings depend on the machine and load.

[Field results](field.json) and [synthetic results](synthetic.json) include
all settings compared, per-case timings, memory, trace counts and fall IDs.
IDs are local to each run. Credits, licence links and media URLs are in
the [window field manifest](../../docs/window_field/sources.json),
[labelled manifest](../../docs/labelled/sources.json) and
[original study](../../docs/REAL_AUDIO.md). The figure uses measurements
derived from [PDX Spotting](https://commons.wikimedia.org/?curid=189998730)
under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

Run from the root on Linux, Python 3.11+, with FFmpeg, ffprobe and curl.
Use the recorded software versions for numerical comparison. Timing and
memory will vary. Omit --download to use verified files in recordings/field/.
Inputs, decoded WAVs and generated media stay outside Git.

```sh
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m audits.temporal.report
python -m audits.temporal.run field --download
python -m audits.temporal.run synthetic
python -m audits.temporal.report outputs/temporal
python -m audits.temporal.gaps
python -m audits.temporal.plot
python -m pytest -q
```

The first report and plot read the archived measurements. The second
report reads regenerated files. The gaps command needs the regenerated
field run. For follow-up, test independently annotated overlapping tones
and passes with listener timing. Check identity across dropouts alongside
coverage before adopting a shorter hop.
