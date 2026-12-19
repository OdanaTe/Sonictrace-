# Independent test protocol

Freeze this file and [sources.json](sources.json) before running any test
audio. Use the Phase 1 detector from `684d954` on each complete file using
`sonictrace.cli.analyze` with no overrides. Do not trim to labels, retune,
join fragments or use a different channel. Reject a checksum mismatch.
A missing file, failed run or truncated chapter invalidates the run.

## Reference labels

The unit is a filmed aircraft pass in a creator-indexed airport chapter.
These include approaches, landings and departures with ground roll. They
are a test of timing association in edited footage, not isolated overflights
with known audible onset, offset or closest approach. The two turboprops
are the primary cases. Report jets separately because they can lack tones.

- [Vienna Plane Spotting](https://commons.wikimedia.org/?curid=78234021)
  gives both endpoints for ten aircraft in Ljubljana. Use them literally.
  Leave 5:20–5:47 and everything after 9:59 unscored, even though the
  title mentions a helicopter.
- [PDX Spotting](https://commons.wikimedia.org/?curid=189998730)
  lists twelve aircraft with start times in Portland. Use the next start
  as the scoring boundary and decoded audio end for the final chapter.
  These end boundaries are our convention. Both compilations use Commons'
  240p VP9/Opus copies to limit download size. No YouTube download.
- The time lists are independent of SonicTrace. Muted video sampled every
  ten seconds shows the Saab 2000 passing in profile near 0:40 and the
  Beech C-99 near 7:20. These are visual cross-checks only. No labels
  were inferred from audio. Multiple chapters in one video share conditions.
- Controls are the complete six new Commons recordings described as
  road traffic, working tractor engines or forest wind. Treat each as
  presumptively aircraft-free. The descriptions do not certify absence.

## Scoring

1. Only the default `falling` shape triggers. To avoid counting a pre-existing
   tone or a trace spanning an edit, require the entire trace including its
   two-second analysis windows inside one chapter. Thus first centre ≥
   start + 1 s and last centre ≤ end − 1 s. Keep unmatched falls separate.
   No pitch, speed or harmonic filter.
2. One or more qualifying traces give one **candidate** per chapter. List
   the trace IDs. Zero gives one **miss** under this rule, including when
   the detector only returns other shapes. A coincident motor or other
   aircraft can satisfy the rule. No match establishes attribution.
3. In controls, count every falling trace as an operational false positive.
   Report counts per file, controls with any trigger and total falls per
   minute of decoded control audio. Do not equate traces with events.
4. As a prespecified diagnostic only, count how many matched chapters
   and control falls survive the earlier proposed ≥10 m/s cut on the
   reported implied speed. Partial coverage can bias that number low.
   Do not use the diagnostic to revise the primary classifications.
