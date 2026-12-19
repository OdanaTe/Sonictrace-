"""Summarise the archived or regenerated per-case JSON files."""
import argparse
import json
from pathlib import Path

DOC = Path("audits/temporal")
NEGATIVE = ("window_field", "labelled", "traffic")


def guide_stats(result):
    contacts = result["links"]
    returned = [link for link in contacts if link["id"] is not None]
    falling = [link for link in returned if link["shape"] == "falling"]

    def best(links):
        return max((len(link["times"]) for link in links), default=0)

    return [result["visible"], len(contacts), best(contacts), best(returned),
            best(falling), sum(link["span"] for link in contacts),
            sum(link["warning"] for link in contacts)]


def rates(rows, index):
    seconds = sum(r["seconds"] for r in rows)
    counts = [len(r["runs"][index]["falls"]) for r in rows]
    before = [bool(r["runs"][0]["falls"]) for r in rows]
    return dict(seconds=round(seconds, 4), triggered=sum(n > 0 for n in counts),
                falls=sum(counts), per_min=round(60*sum(counts)/seconds, 5),
                gained=sum(not a and b > 0 for a, b in zip(before, counts)),
                lost=sum(a and not b for a, b in zip(before, counts)))


def cost(rows, index):
    runs = [r["runs"][index] for r in rows]
    return dict(wall_s=round(sum(r["wall_s"] for r in runs), 3),
                cpu_s=round(sum(r["cpu_s"] for r in runs), 3),
                peak_mib=round(max(r["peak_kib"] for r in runs)/1024, 2))


def errors(rows, index):
    runs = [r["runs"][index] for r in rows]
    return dict(files_wrong=sum(bool(r["wrong"]) for r in runs),
                wrong=sum(len(r["wrong"]) for r in runs),
                same=sum(len(r["same"]) for r in runs),
                no_bridge=sum(not r["wrong"] and not r["same"] for r in runs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=DOC)
    folder = parser.parse_args().directory
    field, synthetic = [json.loads((folder / f"{name}.json").read_text())["rows"]
                        for name in ("field", "synthetic")]
    print("Order throughout: 250 / 125 / 62.5 ms")
    print("Field: traces, falls, continuations, eligible Beech IDs")
    for row in field:
        print(row["name"], row["seconds"], [(r["traces"], len(r["falls"]),
              len(r["continuations"]), r.get("chapter")) for r in row["runs"]])
        for name in row["runs"][0].get("guides", {}):
            print(name, "visible, links, best raw/returned/falling, spans, warnings",
                  [guide_stats(r["guides"][name]) for r in row["runs"]])
    for label, rows in [("field", field), ("synthetic", synthetic)]:
        print(label, len(rows), [cost(rows, i) for i in range(3)])
    controls = [r for r in field if r["set"] in NEGATIVE]
    negatives = [r for r in synthetic if r["set"] != "association"]
    for label, rows in [("field negatives", controls), ("synthetic negatives", negatives)]:
        print(label, len(rows), [rates(rows, i) for i in range(3)])
        for key in sorted({r["set"] for r in rows}):
            group = [r for r in rows if r["set"] == key]
            print(key, len(group), [rates(group, i) for i in range(3)])
    probes = [r for r in synthetic if r["set"] == "association"]
    print("all probes", [errors(probes, i) for i in range(3)])
    for key in sorted({r["name"].rsplit("-", 1)[0] for r in probes}):
        group = [r for r in probes if r["name"].rsplit("-", 1)[0] == key]
        print(key, [errors(group, i) for i in range(3)])


if __name__ == "__main__":
    main()
