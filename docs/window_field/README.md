# Field comparison of two Hann windows

**The 1 s window recovered most of the lower Beech pitch drop. Neither
window followed either band across both ends of the drop.** The 1 s run
gained one development chapter candidate. Keep the default unchanged.
No independent positive had documented audible boundaries, so paired
validation gains, losses and misses are **unavailable**.

[Protocol](PROTOCOL.md) and [manifest with credits, licence links, checksums
and labels](sources.json) frozen in `22a1471` before detection. Starting
revision `04db1df`. [Machine-readable measurements](results.json) include
the decoded float sample hashes, software versions, all falls and Beech link
contacts. Both windows used identical complete samples and a 0.25 s hop.
No changes to the detector or grouping of traces.

## Portland Beech C-99 • development only

The guides descend from about 105 to 82 Hz and 211 to 166 Hz over 440–450 s.
Each row covers the same 41 centres. Visible means a refined peak within
1.5 Hz of the guide. A link is one track before the duration and fill cuts.
Several may touch the same guide at once, including incidental matches.

| Window | Band | Visible | Links touching | Most centres on one link | Returned touching | Spans |
|---|---|---:|---:|---:|---|---|
| 2 s | Lower | 41 | 9 | 19 | 0 | No |
| 1 s | Lower | 40 | 2 | 36 | 2 falling | No |
| 2 s | Upper | 32 | 15 | 6 | 0 | No |
| 1 s | Upper | 40 | 18 | 12 | 0 | No |

![Which linked peaks survived the duration and fill cuts](links.png)

Each square is one match. Each row above zero in numbering represents a
different link, ordered by first match within that panel. Shading marks
the two required outer seconds. Derived from PDX Spotting's
[Portland compilation](https://commons.wikimedia.org/?curid=189998730)
([CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)).

* **Lower band.** At 2 s the tracker switches between short fragments
  despite continuous peak availability. The best covers only 445.5–450 s
  inside the drop. All nine fail the 10 s duration cut. At 1 s trace 0
  ends at 440.75 s, there is no matching peak at 441 s, and trace 4 starts
  at 441.25 s. The latter matches every remaining centre, but falls one
  hop short of the first outer second. It clears the 33-point requirement
  alone. The two traces cannot be joined for this test.
* **Upper band.** At 2 s gaps include 443.75–444.25 and 445.5–446.25 s.
  Shortening the window leaves only 445.5 s missing, yet links break
  repeatedly until 447.25 s. All upper links fail duration, two also fail
  fill at 1 s. Classification never sees them. The guide drops 4.7 Hz
  from 443.5 to 444 s, averaging 2.35 Hz per hop. This exceeds the 1 Hz
  gate for a new track before slope prediction starts. That mechanism is
  plausible, not a causal test of the gate.
* **Classification and chapter outcome.** At 2 s there are six returned
  traces across Portland, none falling, hence one chapter miss. At 1 s
  two of six fall. Trace 0 (422.75–440.75 s) starts before the common
  423 s centre cutoff. Only trace 4 (441.25–452.75 s, 100.46 → 82.05 Hz
  by endpoint medians) qualifies. One gain, zero losses, zero short-window
  misses. A timing match does not verify a source.

## Fresh recordings

File counts below are **returned traces / falling traces**. The two
approaches have no independently timed audible interval. Their complete-file
comparison gives one new trigger, no lost trigger and one silent result
from the detector. No event score or attribution follows.

| Exploratory file (Commons ID) | Seconds | 2 s | 1 s |
|---|---:|---:|---:|
| Spitfire 149619576 | 25.70 | 0 / 0 | 1 / 1 |
| An-70 48703797 | 24.81 | 0 / 0 | 0 / 0 |

The short-window Spitfire fall is ID 0, 8.50–23.75 s, 105.13 → 96.36 Hz.

| Presumed negative (Commons ID) | Seconds | 2 s | 1 s |
|---|---:|---:|---:|
| Intersection 36118331 | 112.85 | 4 / 0 | 1 / 0 |
| Street to avenue 82945855 | 161.91 | 5 / 0 | 2 / 0 |
| Windy woods 89875267 | 57.57 | 0 / 0 | 0 / 0 |
| Woodland wind 90069348 | 811.35 | 0 / 0 | 0 / 0 |
| Revving Lexus 8351463 | 17.24 | 0 / 0 | 0 / 0 |
| Stihl saw 38960616 | 55.85 | 0 / 0 | 0 / 0 |
| Druzhba saw 84353818 | 48.70 | 0 / 0 | 0 / 0 |
| Tree cutting 24007196 | 217.16 | 10 / 0 | 9 / 0 |

Both settings triggered **0/8 controls**, with zero gains and losses and
eight negatives in common. Each gave **0 false falling traces per minute**
over 1,482.6265 s (24.71 min), with no per-file change in falls. One wind
recording supplies over half the exposure. The revving clip is short
relative to the duration cutoff. This sample cannot establish a zero
false-alarm rate or rule out the synthetic machinery penalty.

Next, obtain unedited passes with independent listener timestamps and
longer sustained engine slowdowns. Freeze a new test before comparing
windows again. Keep these exploratory recordings out of that holdout.

## Reproduce from the repository root

Python 3.11+, FFmpeg, ffprobe and curl are required. For an offline run
place verified files under their manifest names in `recordings/field/`
and omit `--download`. Respect Commons rate limits. A changed transcode
fails verification. Inputs and extracted audio stay local.

```sh
python -m pip install -r requirements.txt
python -m scripts.window_field --download
diff -u docs/window_field/results.json outputs/window_field/results.json
python -m scripts.plot_window_field
python -m pytest -q
```

The plot reads the committed results. The runner observes the Beech
tracker's local lists at return via Python's profiling hook. This depends
on the implementation at the pinned revision. Tests compare those links
with direct peak extraction and check returned traces against an unobserved
run. For exact comparison use the recorded versions, since decoding and
numerical results can vary.
