# Why a visible pitch drop can fragment

Independent development diagnostic on Codex commit 651b5c4. The detector
and its defaults are unchanged. The only data are the [archived report and
guides](../../docs/window_field/README.md), including measurements derived from
[PDX Spotting's Portland video](https://commons.wikimedia.org/?curid=189998730)
under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

## Checks of the archived measurements

I recomputed chapter eligibility, visibility, duration rejection and
continuity from recorded trace contacts. The archived 1 s result has 40/41
visible frame centres on each guide. Its longest lower link covers 36 and the
upper covers 12. Neither spans both outer seconds. The 2 s comparison has 19
and 6 on the respective longest links. Only the 1 s run has an eligible
chapter candidate (trace 4). All eight controls together cover 1,482.6265 s
per window with no falls. One wind file accounts for 54.7% of that duration.
No positive recording has independently labelled audible boundaries.
The checks use the saved records. They do not repeat decoding or verify the
source of any sound.

## Controlled replay

Can linking alone break a noise-free curve? Feed the existing tracker one
exact peak per frame on a single, linearly interpolated guide. Bypass peak
estimation and expose all links by removing only the final minimum duration
and fill cuts. Start each track from scratch at the first guide point.
Score the number of original quarter-second centres covered by one link,
out of 41, even when extra artificial frames are used. A separate stress
case switches abruptly from a steady 102 Hz source to a different 100 Hz
source with no silence. A link joining those sources is erroneous by design.

| Frame step | Frequency tolerance | Lower | Upper | Erroneous join in switch case |
|---|---:|---:|---:|---|
| 250 ms | 1 Hz | 35 | 15 | No |
| 125 ms | 1 Hz | 41 | 25 | No |
| 62.5 ms | 1 Hz | 41 | 41 | No |
| 250 ms | 2.5 Hz | 41 | 41 | Yes |

The upper guide moves as much as 2.35 Hz in 250 ms. A new track has no
slope history yet, and a 1 Hz acceptance tolerance can break it even with
perfect peaks. In this replay the upper guide fragments into 21 links at
the default step. Reducing the step can preserve continuity. Simply
widening the tolerance also allowed an incorrect join in the switch case.

The settings were explored after seeing this example. Interpolation creates
extra ideal peaks that real analysis may never find. The guides are subjective,
no nearby competing peaks were included, and the switching control is one
constructed example. There is no real-world sensitivity or source identity
claim. The experiment isolates a possible failure mode without proving it
caused the original miss.

## Reproduce

From the repository root using the existing project requirements, run

    python -m unittest -v tests.test_field_links
    python -m audits.field_links.replay

See [replay.json](replay.json) for the complete record. The replay depends on
the private peak-extraction interface at the pinned commit. To test the
hypothesis on audio, keep the 1 Hz tolerance fixed, compare 250, 125 and
62.5 ms steps on the full development recording, and include sustained
engine changes and crossing tones. Check runtime, spurious joins and false
falls before proposing any default change.
