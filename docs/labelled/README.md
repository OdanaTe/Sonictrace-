# Independent test on aircraft chapters and background sound

**No candidate in 22 aircraft chapters. Four false-positive traces in six
control files, all from one tractor.** These are results for eight new
recordings with a frozen rule. Keep them separate from the earlier exploratory
sample in [REAL_AUDIO.md](../REAL_AUDIO.md).

The [protocol](PROTOCOL.md) and [source manifest](sources.json) were committed
in `d3b8d96` before any detector run on these files. The detector is unchanged
from `684d954`. The [results](results.json) give every scoring interval, aircraft
label, outcome, falling trace, detector setting and software version.

## Aircraft

The creators' chapter lists document when the filmed planes pass through
the scene. They do **not** establish exact acoustic fly-by times. Both
videos include runway movements. The unit below is one chapter, even if
the aircraft was audible for only part of it.

| Commons source and credit | Scored chapters | All traces in file | Candidates | Misses |
|---|---:|---:|---:|---:|
| [Ljubljana, Vienna Plane Spotting](https://commons.wikimedia.org/?curid=78234021), CC BY 3.0 | 10 | 0 | 0 | 10 |
| [Portland, PDX Spotting](https://commons.wikimedia.org/?curid=189998730), CC BY 3.0 | 12 | 6 | 0 | 12 |

- **Both turboprops missed.** The Saab 2000 occupies 0:00–0:50 in Ljubljana.
  The Beech C-99 landing starts at 7:02 in Portland and the next chapter
  starts at 8:02.
- **All 20 jet chapters missed.** Portland produced five stationary traces
  and one irregular trace. Neither video produced a single `falling` trace,
  even outside the scored intervals. The chapter boundary rule therefore
  excluded no falls. There are no verified aircraft detections.
- This measures performance on two edited, compressed recordings. Chapter
  counts do not represent independent trials or establish a general miss rate.
  Wind, other engines, changing power and recording conditions can all affect
  the result. No independent labels establish which individual tones belong
  to a particular aircraft.

### Why inspect the Beech miss next?

![Spectrograms of the two turboprop chapters](turboprops.png)

**Post-run observation.** In the Portland panel, two bands descend together.
At 440 s peaks are near 105 and 210 Hz. At 450 s peaks are near 83 and
166 Hz. The only nearby reported trace (ID 1, irregular, 419.50–435.75 s)
ends before this drop. These peaks are visual and spectral observations,
not new event annotations or an additional candidate. The upper panel
shows no comparably clear pair by inspection.

**Next experiment.** On new uninterrupted turboprop passes, obtain independent
audible start and end annotations plus a visual pass time. Before opening the
test set, freeze a comparison of the same tracker with 2 s and 1 s windows.
Measure how often one falling trace spans the steep part of a manually
marked ridge, alongside event misses and control falls per minute. Include
fresh recordings of engines changing speed. This tests whether rapid sweeps
break tracking and whether shorter windows increase false alarms. Use the
Beech example for development only.

## Negative controls

| Commons source and credit | Role | Duration (s) | Traces | Falling |
|---|---|---:|---:|---:|
| [Porthacourt, ElemePodcast](https://commons.wikimedia.org/?curid=187347012), CC BY 4.0 | Road traffic | 24.427 | 0 | 0 |
| [Traffic and sellers, Ready Street](https://commons.wikimedia.org/?curid=147599242), CC BY-SA 4.0 | Road traffic | 303.625 | 109 | 0 |
| [Ursus C 328, Work With Sounds / Museum of Municipal Engineering](https://commons.wikimedia.org/?curid=42993603), CC BY 4.0 | Machinery | 63.770 | 57 | 4 |
| [Ursus C 342, same museum](https://commons.wikimedia.org/?curid=42996760), CC BY 4.0 | Machinery | 32.906 | 18 | 0 |
| [Swedish pine forest, W.carter](https://commons.wikimedia.org/?curid=154780700), CC BY-SA 4.0 | Wind | 60.480 | 0 | 0 |
| [Wind in forest, Gravity Sound](https://commons.wikimedia.org/?curid=85708982), CC BY 4.0 | Wind | 52.000 | 0 | 0 |

The six presumptive controls cover 537.208 s. One file triggered,
giving **0.447 false-positive traces per minute** pooled across controls.
All four overlap the sound of the same running engine according to the
source description. Three overlap one another, so these are not four
independent events. See the [tractor close-ups](tractor.png).

| Trace ID | Time (s) | Pitch (Hz) | Implied speed (m/s) |
|---|---|---|---:|
| 23 | 1.75–17.50 | 207.0 → 203.5 | 2.9 |
| 25 | 2.75–17.25 | 247.3 → 242.8 | 3.2 |
| 27 | 3.00–17.00 | 126.9 → 124.7 | 3.1 |
| 44 | 17.75–28.50 | 140.1 → 138.6 | 1.9 |

The predeclared ≥10 m/s diagnostic removes all four control falls.
With no aircraft candidates to retain, this cannot validate a speed filter.

## Reproduce

From this branch with Python 3.11+, FFmpeg, ffprobe and curl on PATH, run

```bash
python -m pip install -r requirements.txt
python -m scripts.run_labelled_audio --download
python -m scripts.plot_labelled_audio
python -m pytest -q
```

The manifest includes the original titles, credit, licence links, Commons
record URLs, original SHA-1 values and SHA-256 of each exact input. For
the videos the original SHA-1 is for provenance only. The runner verifies
the SHA-256 of the smaller Commons transcode actually analysed. If Commons
regenerates it, a mismatch stops the run. Do not silently update the hash.

To rerun offline, keep the verified inputs in `recordings/labelled/` under
the listed numeric filenames and omit `--download`. Check
`outputs/labelled/results.json` against [the saved run](results.json).
Each numeric output directory includes the original detector report, CSV,
plots and locally extracted WAV. The two-panel figure reuses the default
spectrogram on chapter excerpts for display only. The tractor figure comes
from `outputs/labelled/42993603/falling.png`. Figures are derived from the
credited recordings above under their respective CC BY licences. All input
recordings and extracted audio stay out of Git.
