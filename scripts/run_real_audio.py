"""Run the unchanged Phase 1 detector on the recordings in docs/REAL_AUDIO.md.

Run from the repository root:  python -m scripts.run_real_audio
Put files in recordings/ first. Missing files are reported, never faked. A file
whose SHA-1 differs from the published one is refused, so results always refer
to a known recording.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from sonictrace import SonicTraceError
from sonictrace.cli import analyze

COMMONS = "https://upload.wikimedia.org/wikipedia/commons/"
RECORDINGS = {
    "Jet_airliner_overhead.wav": {
        "role": "aircraft",
        "url": COMMONS + "9/96/Jet_airliner_overhead.wav",
        "sha1": "fc58176f5d01f7d0bf0de2045fe78ba3d03896f1",
    },
    "Autos_auf_der_Bundesautobahn_23_01.ogg": {
        "role": "traffic",
        "url": COMMONS + "b/bb/Autos_auf_der_Bundesautobahn_23_01.ogg",
        "sha1": "aa1176cc281aa5e8700f9a490dfbe5490121de56",
    },
    "Highway_from_bridge_center.ogg": {
        "role": "traffic",
        "url": COMMONS + "5/5c/Highway_from_bridge_center.ogg",
        "sha1": "e7412a76e05a6b485cb6d212761e69478cc33c37",
    },
    "Propeller_plane_and_birds_singing.ogg": {
        "role": "aircraft",
        "url": COMMONS + "6/63/Propeller_plane_and_birds_singing.ogg",
        "sha1": "b3601a034f4caa5273d3d5ebc006b8656f261551",
    },
}


def fragmentation(csv_path):
    """Count trace pairs that look like pieces or copies of one another.

    continued: one ends and another starts within 5 s and 2 Hz.
    parallel:  two run together for 2 s or more, with a median gap under 3 Hz.
    These are indicators. Real sounds can also pause or sit close together.
    """
    tracks = {}
    with open(csv_path, newline="") as f:
        for r in csv.DictReader(f):
            tracks.setdefault(r["trace_id"], {})[float(r["time_s"])] = float(r["frequency_hz"])
    items = list(tracks.values())
    continued = parallel = 0
    for i, a in enumerate(items):
        for j, b in enumerate(items):
            first, last = min(b), max(a)
            if i != j and 0 < first - last <= 5 and abs(b[first] - a[last]) <= 2:
                continued += 1
            shared = sorted(abs(a[t] - b[t]) for t in a.keys() & b.keys())
            if i < j and len(shared) >= 8 and shared[len(shared) // 2] < 3:
                parallel += 1
    return {"continued": continued, "parallel": parallel}


def run(folder, out):
    """Analyse each available file; return one result per known recording."""
    results = []
    for name, info in RECORDINGS.items():
        path = Path(folder) / name
        row = {"file": name, "role": info["role"], "url": info["url"]}
        results.append(row)
        if not path.is_file():
            row["status"] = "not run: file missing"
            continue
        digest = hashlib.sha1(path.read_bytes()).hexdigest()
        if digest != info["sha1"]:
            row["status"] = f"not run: SHA-1 is {digest}, expected {info['sha1']}"
            continue
        try:
            report = analyze(path, Path(out) / path.stem)
        except SonicTraceError as err:
            row["status"] = f"failed: {err}"
            continue
        row["status"] = "analysed"
        row["duration_s"] = report["recording_duration_s"]
        row["traces"] = report["traces"]
        row["fragmentation"] = fragmentation(Path(out) / path.stem / "traces.csv")
    return results


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--recordings", default="recordings")
    p.add_argument("--out", default="outputs/real_audio")
    args = p.parse_args(argv)
    results = run(args.recordings, args.out)
    for row in results:
        print(f"{row['file']} ({row['role']}): {row['status']}")
        if "fragmentation" in row:
            print(f"   fragmentation: {row['fragmentation']}")
        for tr in row.get("traces", []):
            print(f"   {tr['shape']:<10} {tr['start_s']:7.1f}-{tr['end_s']:.1f} s  "
                  f"{tr['start_hz']:.1f} -> {tr['end_hz']:.1f} Hz  "
                  f"implied {tr['implied_speed_m_s']:.1f} m/s  "
                  f"median SNR {tr['median_snr_db']:.1f} dB")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(results, indent=2) + "\n")
    done = sum(r["status"] == "analysed" for r in results)
    print(f"{done} of {len(results)} recordings analysed; details in {out}")
    return 0 if done == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
