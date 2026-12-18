# Real-audio tests

**Status, 18 December 2026: no real recording has been analysed yet.** None
could be downloaded in the development environment. The test is ready to run; the
results table below is empty on purpose.

The detector in `sonictrace/` is unchanged from commit `e77b1f5`.

## What was attempted

| Recording | Outcome |
|---|---|
| Creator's benchmark, [4CxVxuMVkMc](https://youtu.be/4CxVxuMVkMc) | Not downloaded. The page shows no download link or licence, and YouTube's [terms](https://www.youtube.com/t/terms) allow downloads only where the service authorises them or with written permission. The shell could not reach YouTube either. |
| Jet airliner overhead (aircraft) | Not downloaded. The environment's network settings refuse `upload.wikimedia.org` (HTTP 403 from the proxy). Page and licence were read in a browser. |
| Two motorway recordings (traffic) | Same refusal. |

What did run: the automated tests, including the runner's checks on synthetic
audio. They say nothing about real-world performance.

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
python -m scripts.run_real_audio
```

The runner checks each file's SHA-1 against the Commons record and refuses a
file that differs. Results go to `outputs/real_audio/`, which Git ignores, as it
does `.wav` and `.ogg` files.

## How to judge the results

Decided before seeing any results:

- **Aircraft file:** a `falling` trace that overlaps the period after 20 s is a
  candidate detection. Traces entirely before 20 s are not the aircraft.
- **Air conditioner:** steady buzzing should appear as `stationary` traces.
- **Traffic files:** every `falling` trace is a false positive for aircraft.
  Cars do cause real Doppler shifts, so some are likely.

**A miss on the aircraft file would not show that the method fails.** Jets make
mostly broadband noise, while this method relies on the steady tones of
propellers. A propeller recording would be a fairer positive test. With one
aircraft file and two controls, no error rate can be estimated either.

## Results

| Recording | Analysed | Falling | Stationary | Other |
|---|---|---|---|---|
| Jet airliner overhead | no | - | - | - |
| Autobahn 23 | no | - | - | - |
| Highway from bridge | no | - | - | - |

## Next steps

1. Run the commands above on a computer with normal internet access and fill in
   the table from `summary.json`.
2. Add a propeller-aircraft recording with a clear licence.
3. Ask the benchmark's creator for a file or written permission.
