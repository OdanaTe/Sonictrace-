# Grouping traces into candidate events

`sonictrace/grouping.py` is an optional step after the detector. It reads the
detector's traces, keeps their original IDs, and groups traces that seem to come
from one source: harmonics of one tone, and fragments of one partial.
`sonictrace/discriminator.py` is an experimental check on a falling group:
is it more like a fly-by or a machine? **That check failed its held-out test**
(see [Discriminator](#discriminator-machinery-or-fly-by)).

Everything on this page is measured on **synthetic** audio in white noise. Nothing
here has been tried on a real recording.

**A group is one candidate, not an aircraft.** A machine changing speed moves
all its harmonics together, exactly as an aircraft's Doppler shift does.

The detector, its defaults, `cli.py` and the evaluation scripts are unchanged.

```
python -m sonictrace analyze FILE --out outputs/run1        # detector, as before
python -m sonictrace.grouping outputs/run1/traces.csv --out outputs/run1/groups.json
python -m pytest tests/test_grouping.py tests/test_discriminator.py -q
python -m scripts.measure_grouping --out docs/grouping/results.json   # ~3-4 min
```

## How traces are linked

Two kinds of link, both with every number recorded in `groups.json`:

| Link | Rule (defaults in `GroupSettings`) |
|---|---|
| harmonic | Traces share at least 4 s. Over the shared frames, `log(f_b/f_a)` has a robust spread of at most 0.4% and lies within 0.8% of `log(p/q)`, with p, q at most 8. Both traces change pitch by at least 1% over that time, and by at least 5 times the spread. |
| continuation | One trace starts at most 6 s after another ends (or overlaps it by at most 0.5 s). Lines fitted to the last and first 4 s of log frequency meet within 1.2% + 0.4% per second of gap. Their slopes differ by no more than 0.2%/s + half the steeper slope. |

**Why a ratio must hold while the pitch changes.** For a steady source in still
air every harmonic is multiplied by the same factor `c / (c + v_r(t_e))`. For a
machine every harmonic follows the shaft rate. Either way `log f_i - log f_j`
is constant. Two steady tones, however, keep a constant ratio whether or not they
are related. That is why mains hum at 50 and 100 Hz is left as two groups.

**The integer test alone is weak.** About 16% of arbitrary ratios between 1.05
and 8 fall within 0.8% of some p/q with p, q ≤ 8, and 24% between 1 and 2
**[computed]**. Most of the evidence comes from the ratio staying constant while
the pitch changes.

**Merging.** Harmonic links are applied strongest first, then continuations
(best first, at most one before and one after each trace). A merge is refused if
it contradicts the measured ratio of any other overlapping pair in the two groups,
or if it would need a harmonic number above 8. Refused links are kept, with
reasons, in `rejected_links`.

**Harmonic numbers** are the smallest consistent integers. Partials 2 and 4 alone
look exactly like 1 and 2, so the true numbers may be a common multiple. A group
with no member numbered 1 is flagged `missing_fundamental`.

**The slope rule** was added after testing. A steady 100 Hz hum trace ended where
a falling fly-by tone crossed it, and the fly-by's next fragment extrapolated
backwards onto 100 Hz. On the diagnostic scenes it cut merged groups from 3 to 1
in the crossing family and from 1 to 0 in the unrelated-sources family, and it
added no splits there.

Every group in `groups.json` has `status: candidate`, its `trace_ids`, each
member's harmonic number, the fundamental's start and end frequency, its shape,
implied speed, and `reasons`, one line per link. For example:

```
trace 2 = 3/2 x trace 1: ratio 1.4998 (spread 0.06%) held over 55.2 s while the pitch changed 42.2%
trace 9 continues trace 6: extrapolations meet within 0.05% across a 3.75 s gap
no harmonic or continuation link to any other trace
```

## False merges and false splits

`scripts/measure_grouping.py`, 12 scenes per family, 160 s each, C/N0 18-24 dB-Hz
for a unit tone. Every source's identity and harmonic numbers are known.

- **ideal**: traces drawn straight from the true curves with 0.1 Hz noise, as a
  perfect detector would give them (pieces under 10 s dropped). This tests the
  grouping rules alone.
- **detector**: rendered audio through the unchanged detector.

A trace counts only if at least 80% of its points match one source within 1.5 Hz.
Otherwise it is "mixed" (it swapped sources at a crossing) or noise. Counts:

- **False-merge pairs** are pairs of traces from different sources put in one group.
- **False-split pairs** are pairs from one source left in different groups.
- **Merged groups** is the number of groups that hold more than one source.
- **Split sources** is the number of sources spread over more than one group.
  The figure in brackets counts those whose pieces are everywhere more than 6 s
  apart, where no link could join them.

| Family | Mode | Traces (mixed) | False-merge pairs | Merged groups | False-split pairs | Split sources |
|---|---|---|---|---|---|---|
| Overlapping harmonics | ideal | 36 | 0 | 0 | 0 | 0 of 12 |
| | detector | 55 | 0 | 0 | 8 | 3 of 12 (3) |
| Missing fundamental | ideal | 36 | 0 | 0 | 0 | 0 of 12 |
| | detector | 62 | 0 | 0 | 34 | 4 of 12 (4) |
| Fragmented (1.5-5 s dropouts) | ideal | 235 | 0 | 0 | 423 | 5 of 12 (2) |
| | detector | 157 | 0 | 0 | 152 | 7 of 12 (3) |
| Crossing tones | ideal | 60 | 0 | 0 | 0 | 0 of 36 |
| | detector | 83 (2) | 1 | 1 | 12 | 4 of 36 (2) |
| Unrelated simultaneous | ideal | 84 | 0 | 0 | 12 | 12 of 36 (all hum) |
| | detector | 137 (4) | 2 | 1 | 123 | 24 of 36 (3) |
| Slowing machinery | ideal | 36 | 0 | 0 | 0 | 0 of 12 |
| | detector | 62 | 0 | 0 | 86 | 10 of 12 (0) |
| Two fly-bys, 15-40 s apart | ideal | 72 | 0 | 0 | 0 | 0 of 24 |
| | detector | 128 (6) | 11 | 3 | 79 | 12 of 24 (7) |

In total, the detector runs merged sources in **5 of 84 scenes** and split **64
of 144 sources**, 22 of them across gaps no link could bridge. No group gave two
members of one source the wrong harmonic ratio. The source families are:

- crossing tones: one fly-by, one steady tone that it crosses, one rising tone;
- unrelated simultaneous: a fly-by, a slowing machine with harmonics, and
  50/100 Hz hum;
- slowing machinery: a linear, coasting or tanh run-down with three harmonics.

### What causes the errors

- **Splits at closest approach.** The detector loses fast pitch drops
  (HANDOVER), so a fly-by often comes out as an approach half and a recession half
  10-40 s apart. No link spans that. Grouping across such a gap would need the
  physics model, and could merge two fly-bys passing in turn. That is better fixed
  in the detector.
- **Steady parts are not linked.** A machine's steady running before or after its
  run-down, and the flat tails of a distant fly-by, change pitch by less than 1%.
  Their harmonics are therefore deliberately left unlinked. This causes most
  machinery splits (36 of 49 refused links) and all hum splits.
- **Kinks.** A machine whose power is cut changes slope abruptly, which the
  continuation slope rule refuses (10 refused links).
- **Continuations into a steady tone.** Grouping itself caused two of the five
  merged groups. Each was a continuation onto a steady tone at the same frequency:
  - crossing family: a rising tone gaining 0.15-0.4%/s reached a steady tone. The
    slopes differed too little for the slope rule to refuse the link.
  - unrelated family: a fly-by's nearly flat tail ended 5.5 s before a 100 Hz hum
    line started at the same frequency.
- **Detector swaps.** The other three merged groups, all in the two-fly-by family,
  each contain one trace that switched from one fly-by to the other part-way.
  That trace is scored as mixed. Grouping linked each part of it to the right
  fly-by's harmonics, so the swapped trace bridged the two sources.

  With a 60% purity rule, swapped traces that were 60-64% one source counted as
  pure. That scored 16 false-merge pairs in 4 groups for two fly-bys, and 4 in 3
  for crossings. The table uses 80%.
- **Identical modulation cannot be separated.** Two sources whose pitch changes
  in exactly the same proportion merge
  (`test_identical_modulation_cannot_be_separated`). Two fly-bys with the same
  geometry, or two machines on one shaft, look like one source.

**Seeds.** Stream 7 was the first look. Stream 17 was used to diagnose
failures and choose the slope rule. Stream 8, reported above, was not used for
any choice. The other defaults were set by hand before any measurement.

## Discriminator: machinery or fly-by?

**Result: on held-out synthetic cases it failed the pass rule set before the run.
It cannot be relied on to separate machinery from fly-bys, and its label stays
advisory. `uncertain` is an expected outcome.**

### Features

- `shape_score = ln(RMS_tanh / RMS_straight)`. Two four-parameter fits are made
  to the group's fundamental, each partial weighted by its harmonic number. One is
  the straight, steady-flight emission-time curve from `synthetic.py` (f0, speed,
  distance, emission time of closest approach). The other is a tanh, a smooth
  speed change. Positive favours the fly-by.
- `envelope_gain_db`: the RMS improvement in trace SNR from modelling loudness
  as `20 log10(d / r(t_e))`, using the geometry fitted above, instead of as
  constant. Both models get one free level per trace and nothing else.

Rule: `machinery-like` if shape ≤ -0.5 or envelope ≤ -0.5 dB. Otherwise
`flyby-like` if shape ≥ 0.5 and envelope ≥ 0.3 dB. Otherwise `uncertain`.
Groups that do not fall are `not assessed`.

### Protocol

1. Development set (15 cases per family): straight fly-bys, linear run-downs, and
   coasting (exponential) run-downs. Machine loudness follows `(rate/f_start)^k`
   with k from 0 to 2. Thresholds were moved into the gaps seen here, and
   committed as `d366b00` before the held-out run.
2. Pass rule, written before the held-out run (`PASS_RULE`):
   - at most 10% of any fly-by family called machinery-like;
   - at most 10% of any machine family called fly-by-like;
   - at least 50% of all fly-bys called fly-by-like, and at least 50% of all
     machines called machinery-like.
3. Held-out set (20 per family): new seeds, plus three families the development
   set never saw:
   - braking, descending fly-bys from `physics.py`, which are not straight;
   - tanh throttle-downs;
   - run-downs through a structural resonance, loudest in mid-drop.

### Results

| Family | Cases | fly-by-like | uncertain | machinery-like | no falling group |
|---|---|---|---|---|---|
| Dev: straight fly-by | 15 | 15 | 0 | 0 | 0 |
| Dev: linear run-down | 15 | 0 | 1 | 11 | 3 |
| Dev: coasting run-down | 15 | 0 | 0 | 14 | 1 |
| Held-out: straight fly-by | 20 | 18 | 2 | 0 | 0 |
| Held-out: braking descent (new) | 20 | **0** | 17 | **2** | 1 |
| Held-out: linear run-down | 20 | 0 | 0 | 19 | 1 |
| Held-out: coasting run-down | 20 | 0 | 0 | 20 | 0 |
| Held-out: tanh throttle-down (new) | 20 | 0 | 0 | 16 | 4 |
| Held-out: resonance run-down (new) | 20 | 0 | 0 | 18 | 2 |

**Pass rule: failed.** 2 of 19 braking descents (11%) were called
machinery-like, and only 18 of 39 fly-bys overall were called fly-by-like. No
machine was called fly-by-like (0 of 73 assessed). These numbers come from the
final code. The first held-out run, at `d366b00` before the slope rule, failed in
the same way; its only difference was 20 linear run-downs called machinery-like
instead of 19 plus one with no falling group.

The probability that a random held-out fly-by scores above a random machine
(AUC):

| Feature | AUC |
|---|---|
| shape | 0.906 |
| envelope | 0.999 |
| implied speed (the existing 10 m/s idea) | 0.830 |

### What this does and does not show

- **The shape test assumes straight flight.** A braking, descending aircraft fits
  it no better than a tanh does (median shape score -0.13), so real approaches and
  departures would mostly come out uncertain, or wrong.
- **Machines were never called fly-bys here, but that is synthetic.** The
  envelope feature did the work, and the resonance family narrowed its margin:
  its highest machine score was -0.28 dB, while the lowest fly-by scored
  -0.35 dB. The two ranges already overlap.
- **Untested hypothesis:** an envelope-only rule might separate these families.
  It would need a new held-out set to test. Real loudness is shaped by things
  absent here: source directivity, ground reflections, wind, and especially a
  camera's automatic gain control, which can flatten or invert the envelope.
- **A machine can copy both features.** One whose pitch and loudness follow a
  fly-by exactly is called fly-by-like
  (`test_machine_with_doppler_shaped_pitch_and_loudness_is_not_rejected`). A
  label is never evidence of an aircraft without independent data such as flight
  tracks.

## Limitations

- White noise and steady sources only. Real backgrounds and unsteady engines are
  not modelled.
- Fragments are joined only across 6 s, so a fly-by split at closest approach
  stays split.
- Steady tones are never grouped, even true hum harmonics.
- Harmonic numbers are known only up to a common multiple.
- Tolerances assume roughly 0.1 Hz frequency error. Noisier traces will split
  more.
- The tolerances were set by hand. Only the discriminator thresholds were
  chosen on a development set.
- 12-20 scenes per cell: one case in 20 is 5 percentage points.
