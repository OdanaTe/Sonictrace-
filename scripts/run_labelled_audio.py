"""Run with python -m scripts.run_labelled_audio [--download] from the repo root."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from sonictrace.cli import analyze

MANIFEST = Path("docs/labelled/sources.json")
RECORDINGS = Path("recordings/labelled")
OUT = Path("outputs/labelled")


def verify(path, expected):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != expected:
        raise ValueError(f"{path}: expected SHA-256 {expected}, got {digest}")


def prepare(sources, download):
    RECORDINGS.mkdir(parents=True, exist_ok=True)
    for source in sources:
        path = RECORDINGS / source["file"]
        if download and not path.exists():
            subprocess.run(["curl", "-fL", "--retry", "3", "-A", "SonicTrace research",
                            "-o", str(path), source["url"]], check=True)
        verify(path, source["sha256"])


def score(source, report):
    """Match complete falling traces to disjoint chapter windows (PROTOCOL.md)."""
    duration = report["recording_duration_s"]
    falls = [t for t in report["traces"] if t["shape"] == "falling"]
    result = {"file": source["file"], "role": source["role"], "duration_s": duration,
              "traces": len(report["traces"]), "falls": falls}
    if source["role"] != "aircraft":
        result["false_positives"] = len(falls)
        result["false_positives_ge10"] = sum(t["implied_speed_m_s"] >= 10 for t in falls)
        return result

    events = []
    matched = set()
    previous_end = 0
    for event in source["events"]:
        start = event["start_s"]
        end = duration if event["end_s"] is None else event["end_s"]
        if not previous_end <= start < end <= duration:
            raise ValueError(f"Invalid chapter or truncated recording: {event}")
        previous_end = end
        hits = [t for t in falls if start + 1 <= t["start_s"] and t["end_s"] <= end - 1]
        ids = [t["id"] for t in hits]
        matched.update(ids)
        events.append({**event, "end_s": end, "outcome": "candidate" if hits else "miss",
                       "trace_ids": ids, "any_ge10": any(t["implied_speed_m_s"] >= 10 for t in hits)})
    result["events"] = events
    result["unmatched_ids"] = [t["id"] for t in falls if t["id"] not in matched]
    return result


def summarize(rows):
    events = [e for r in rows for e in r.get("events", [])]
    controls = [r for r in rows if r["role"] != "aircraft"]
    seconds = sum(r["duration_s"] for r in controls)
    fp = sum(r["false_positives"] for r in controls)
    return {
        "candidates": sum(e["outcome"] == "candidate" for e in events),
        "misses": sum(e["outcome"] == "miss" for e in events),
        "candidates_ge10": sum(e["any_ge10"] for e in events),
        "controls": len(controls),
        "controls_with_falls": sum(r["false_positives"] > 0 for r in controls),
        "control_seconds": round(seconds, 3),
        "false_positives": fp,
        "false_positives_per_min": round(60 * fp / seconds, 3) if seconds else None,
        "false_positives_ge10": sum(r["false_positives_ge10"] for r in controls),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Fetch missing files from Commons")
    args = parser.parse_args()
    sources = json.loads(MANIFEST.read_text())
    prepare(sources, args.download)
    rows = []
    for source in sources:
        path = RECORDINGS / source["file"]
        print(f"Analysing {path}", flush=True)
        report = analyze(path, OUT / path.stem)
        rows.append(score(source, report))
    totals = summarize(rows)
    results = {"totals": totals, "recordings": rows,
               "settings": report["settings"], "versions": report["versions"]}
    (OUT / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(totals, indent=2))


if __name__ == "__main__":
    main()
