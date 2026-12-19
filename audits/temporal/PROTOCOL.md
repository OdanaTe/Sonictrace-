# Temporal resolution • frozen scoring

Base 651b5c4. Test the hypothesis from chatgpt/field-link-review ec64a2a
on actual audio. No tuning. Run compute_spectrogram and find_traces at
defaults except 1 s Hann and hops 0.25, 0.125, 0.0625 s (500, 250, 125
samples). Keep the 1 Hz gate, duration, fill, prediction and gap settings.
No grouping. All results are descriptive. Retain all trials and failures.

## Frozen samples

* All 11 [window-field files](../../docs/window_field/sources.json),
  all six non-aircraft [labelled files](../../docs/labelled/sources.json)
  and both traffic files in scripts/run_real_audio.py. Also analyse its
  jet file separately as mixed machinery/aircraft, never a clean negative.
  See [original credits](../../docs/REAL_AUDIO.md). Verify manifest SHA-256
  or original SHA-1, record SHA-256. Missing or changed inputs invalidate
  the comparison. Decode each complete first stream once using default
  extract_audio and load_wav. Require identical sample hashes across hops.
* Additional synthetic negatives, separate from field rates. Include the
  32 machine/noise signals in chatgpt/fast-drop-window-check 6b597e0,
  all 12 negative cases × four variants of audits/compression, the nine
  noise/stationary/glide controls in audits/report_validation/robustness.py
  (three default seeds), and scripts/measure_synthetic.py's six 30 min
  noise trials and four look-alikes. Use their seeds and waveform formulas.
  Variants sharing a generator or waveform are dependent.
* Association stress suite below. No historical positive clips, unit-test
  fixtures, ideal peak injection or additional location/flight inputs.

## Field measures

Run on full inputs. Primary clock for every comparison is the shared
quarter-second grid. Use the previous Beech protocol, including the two
frozen guides, 440–450 s, and chapter centre limits 423–481 s for a
falling candidate. Portland only for development. Whole-file counts
outside that chapter do not enter an event score.

For the two exploratory videos also freeze subjective 10 s guides below
from a separate 0.7 s Hann display (20,000-point FFT, 2 kHz mono).
Half-second anchors, linear interpolation. The Spitfire 135–192 Hz
region is particularly ambiguous at 17.5–19 s and the An-70 218–260 Hz
region at 16–17 s. Neither has independent audible boundaries or known
tone identity. Never score a pass or miss in these files.

* Spitfire from 10 s: 189.4 188.2 184.8 183.4 182.6 182.5 182.8 181.7
  180.6 179.7 178.3 175.9 173.7 172.2 169.2 163.4 142 138.6 142.7 144 143.9
* An-70 from 7 s: 244.1 245.5 245.3 245.1 242.3 244.1 244.3 245.7
  244.9 245.4 243.3 242.1 241 238 238.1 236.6 236.2 235.7 233.3 232.2 228.1

Count visible centres with any refined peak strictly within 1.5 Hz.
Count distinct pre-filter links touching each guide, best single-link
coverage, best returned and falling coverage and IDs. A span requires
≥33 of 41 including both outer seconds (inclusive) on one link. Preserve
individual contacts, rejections and shapes. Inspect through the prior
return observer in a separate pass, verify output against timed run.
As a field warning flag, on common centres count links with ≥4 matches
to one guide and ≥4 points at least 3 Hz away inside that same interval.
These can reflect guide errors or actual pitch changes. Never call them
confirmed source switches.

For each field file count all refined peaks on common centres, returned
traces, falls and possible continuations (ordered returned pairs with a
positive gap ≤5 s and endpoint difference ≤2 Hz, as in run_real_audio).
These are descriptive, not labelled fragmentation or incorrect identities.
Controls presume no aircraft. Report files triggered by any fall, gains
and losses versus 250 ms and 60 × all falling traces / total decoded
control seconds, by set and pooled. No deduplication or trace-to-event
conversion. Use the same rate separately on synthetic sets.

## Known-source association errors

At 2 kHz use 24 s signals plus Gaussian noise SD 0.1, independent default_rng
seeds 0–3 per condition, reused across hops. Switch at 12 s from a unit
102 Hz sine to an unrelated unit 100 Hz sine (also 101.25 Hz as close
stress), random second phase uniform [0, 2π). Cross two unit linear chirps
at 120 Hz at 12 s with opposite slopes ±1 or ±3 Hz/s (also second
amplitude 0.5), random second phase as above. Use integrated phase.
On the common quarter-second centres outside the ambiguous middle
(t ≤ 10 or ≥ 14 s), assign points strictly within 0.5 Hz of the unique
active source. A returned trace with ≥4 matches on each side to different
sources counts once as an erroneous join. Report IDs, files affected and
same-source continuations separately. No bridge is not evidence of correct
tracking. These tests measure identity under controlled signals only.

## Cost

One fresh Linux worker per file and setting. Measure wall and process
CPU seconds around spectrogram plus tracker, before extra diagnostics,
excluding I/O, preparation and scoring. Record process peak RSS through
detection in KiB (includes interpreter and input). Serial hops, one trial,
single-thread numerical libraries. Field and synthetic batches may share
the host. Compare summed times and maximum RSS, not summed memory.
Publish versions, per-case measurements, nulls and negative findings.
