# Real-audio tests

**Status, 19 December 2026: three real recordings analysed. No aircraft was
detected. Eight `falling` traces were found and none is credible evidence of an
aircraft.** The creator's benchmark has still not been run.

The recordings were downloaded and analysed by the "Real audio" GitHub workflow.
Plots, reports and trace points are in [results/](results/) (current detector)
and [results-v1/](results-v1/) (first detector).

## Access

| Recording | Outcome |
|---|---|
| Creator's benchmark, [4CxVxuMVkMc](https://youtu.be/4CxVxuMVkMc) | Not downloaded. The page shows no download link or licence, and YouTube's [terms](https://www.youtube.com/t/terms) allow downloads only where the service authorises them or with written permission. |
| Three Wikimedia Commons files | Downloaded under their licences; SHA-1 checked |

## Recordings

All three are on Wikimedia Commons. Details come from its file records.

| | Role | Length | Author | Licence |
|---|---|---|---|---|
| [Jet airliner overhead.wav](https://commons.wikimedia.org/wiki/File:Jet_airliner_overhead.wav) | aircraft | 99.8 s | Jud McCranie, 2022 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) |
| [Autos auf der Bundesautobahn 23 01.ogg](https://commons.wikimedia.org/wiki/File:Autos_auf_der_Bundesautobahn_23_01.ogg) | traffic control | 70.2 s | Huhu Uet, 2012 | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0) |
| [Highway from bridge center.ogg](https://commons.wikimedia.org/wiki/File:Highway_from_bridge_center.ogg) | traffic control | 194.6 s | stephan (PDSounds), 2007 | Public domain |

The WAV version of the aircraft file is used because the OGG version is
compressed. Known timestamp: its author says the aircraft starts a little after
20 s, and that an air conditioner causes the buzzing. No timestamps are published
for the traffic files.

## Run it

From the repository root, with the README setup done. Use a Bash terminal (Git
Bash on Windows).

```
mkdir -p recordings
BASE=https://upload.wikimedia.org/wikipedia/commons
curl -fL -A "SonicTrace research" -o recordings/Jet_airliner_overhead.wav "$BASE/9/96/Jet_airliner_overhead.wav"
curl -fL -A "SonicTrace research" -o recordings/Autos_auf_der_Bundesautobahn_23_01.ogg "$BASE/b/bb/Autos_auf_der_Bundesautobahn_23_01.ogg"
curl -fL -A "SonicTrace research" -o recordings/Highway_from_bridge_center.ogg "$BASE/5/5c/Highway_from_bridge_center.ogg"
curl -fL -A "SonicTrace research" -o recordings/Propeller_plane_and_birds_singing.ogg "$BASE/6/63/Propeller_plane_and_birds_singing.ogg"
python -m scripts.run_real_audio
```

The runner checks each file's SHA-1 against the Commons record and refuses a
file that differs. Results go to `outputs/real_audio/`, which Git ignores, as it
does `.wav` and `.ogg` files.

The workflow does the same on GitHub. On `claude/` branches it also commits the
results, without audio.

## Rules fixed before the first run

- **Jet file:** a `falling` trace that overlaps the period after 20 s is a
  candidate detection. Traces entirely before 20 s are not the aircraft.
- **Air conditioner:** steady buzzing should appear as `stationary` traces.
- **Traffic files:** every `falling` trace is a false positive for aircraft.

**The first rule was badly written.** Four traces in the current run meet it, but
all start at 1 s, about 20 s before the aircraft is heard. They were there
already, so we count them as false positives. A better rule for future files: the
trace must also *start* after the sound does.

### Propeller rule fixed before analysing the fourth file

The author describes one fly-by with birdsong but gives no times. Use the
unchanged detector over the whole recording. Require a `falling` trace with
a second visible tone following the same fall at a harmonic ratio for at least
5 s. Check the spectrogram for unrelated sounds and pre-existing steady tones.
Count related harmonics or fragments as one candidate event. Count clear
background matches as false positives and list ambiguous falls separately.
No qualifying group means a miss. Report implied speed without filtering on it.
Without independent timing, even a pass is only a candidate.

## Results

| Recording | Length | Traces | Falling | Stationary | Other |
|---|---|---|---|---|---|
| Jet airliner overhead | 99.8 s | 20 | 5 | 11 | 4 |
| Autobahn 23 | 70.2 s | 1 | 1 | 0 | 0 |
| Highway from bridge | 194.6 s | 13 | 2 | 7 | 4 |

### Aircraft file: missed

- No trace follows the aircraft. What can be seen is indirect: the machine tones
  fade at about 30 s and return after about 60 s, which fits broadband jet noise
  covering them (an interpretation, not a measurement).
- The five `falling` traces drift down by similar proportions and wobble
  together. That points to one machine changing speed, probably the air
  conditioner the author mentions.
- A miss was expected, since jets make mostly broadband noise. It says little
  about propeller aircraft.

### False positives

- **Traffic:** 3 `falling` traces in 264.8 s, or 0.7 per minute.
- **All files:** 8 in 364.6 s, or 1.3 per minute.

Three short files cannot give a reliable rate. They do show that white-noise
tests (none in 180 minutes) are far too optimistic.

**A promising separator.** Each report now gives `implied_speed_m_s`: the speed a
complete straight pass would need for that drop in pitch.

| Source | Implied speed |
|---|---|
| All 8 false positives here | 2.5-5.8 m/s |
| Simulated fly-bys (50-90 m/s, 12-24 dB-Hz) | 169 of the 170 that gave a `falling` trace had one at 10 m/s or more |

It is reported, not used as a filter. A threshold chosen on these files would
need testing on others, fragments of real passes also score low, and fast road
traffic can exceed it.

### Fragmentation

Counted by `scripts/run_real_audio.py`: *continued* pairs (one trace ends, another
starts within 5 s and 2 Hz) and *parallel* pairs (two run together under 3 Hz
apart).

| Recording | First detector | Current detector |
|---|---|---|
| Jet airliner overhead | 1 continued, 6 parallel | 0 continued, 3 parallel |
| Autobahn 23 | 0, 0 | 0, 0 |
| Highway from bridge | 0 continued, 1 parallel | 0 continued, 1 parallel |

The unsteady 200 Hz tone between 66 and 98 s is still only partly followed
(75-91 s), so fragmentation is reduced, not solved.

## Faults found and fixed

Both were seen in these files, then reproduced with synthetic signals in
`tests/test_tracking_regressions.py`.

1. **Wobbling tones were dropped.** The tracker extrapolated the recent slope and
   overshot at each turn. It now also accepts a peak close to the last frequency.
   For a +/-1 Hz wobble every 4 s, the longest trace in 60 s rose from about 5 s
   to 52 s.
2. **A fading track could take over a neighbour** (motorway file, 23-36 s). Tracks
   that have lost their tone now have lower priority. In 400 random cases this
   fell from 19 to 5.

**Cost:** very faint signals may be found slightly less often. In the simulated
benchmark events at 9 dB-Hz, detections fell from 5 to 4 and from 4 to 3 out of 10.
In the larger test (20 cases per setting) no rate moved by more than one case, up
or down. White noise still gives no false traces in 180 minutes.

The number of `falling` false positives did **not** change (8 before, 8 after).

## Next steps

1. Add openly licensed propeller recordings, the fair positive test.
2. Add more traffic, wind and machinery files, kept separate from any used to
   choose thresholds.
3. Ask the benchmark's creator for a file or written permission.
