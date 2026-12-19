"""Linux runner. See PROTOCOL.md. Keep detector calls separate from scoring."""
import argparse
from dataclasses import asdict
import hashlib
import json
import multiprocessing as mp
from pathlib import Path
import platform
import resource
import time

import numpy as np
import scipy

from sonictrace.audio import ffmpeg_version
from sonictrace.spectrogram import compute_spectrogram
from sonictrace.traces import TraceSettings, find_traces

OUT = Path("outputs/temporal")
HOPS = (.25, .125, .0625)
RATE = 2000


def digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def worker(pipe, x, hop, source):
    """Fork after loading one complete recording. No observer in the timed call."""
    wall, cpu = time.perf_counter(), time.process_time()
    spec = compute_spectrogram(x, RATE, window_s=1, hop_s=hop)
    traces = find_traces(spec)
    elapsed = time.perf_counter() - wall
    used = time.process_time() - cpu
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result = dict(hop_ms=1000*hop, wall_s=round(elapsed, 6), cpu_s=round(used, 6),
                  peak_kib=rss, frames=len(spec.times), traces=len(traces),
                  falls=[i for i, tr in enumerate(traces) if tr.shape == "falling"])
    if source["set"] == "association":
        from .signals import associations
        result.update(associations(traces, source))
    elif "file" in source:
        from .field import measure
        result.update(measure(spec, traces, source))
    pipe.send(result)
    pipe.close()


def compare(x, source):
    if TraceSettings().gate_hz != 1 or not np.isfinite(x).all():
        raise ValueError("Settings or samples changed")
    x.setflags(write=False)
    row = dict(**source, seconds=len(x)/RATE, pcm_sha256=digest(x), runs=[])
    context = mp.get_context("fork")
    for hop in HOPS:
        read, write = context.Pipe(duplex=False)
        proc = context.Process(target=worker, args=(write, x, hop, source))
        proc.start()
        write.close()
        try:
            result = read.recv()
        finally:
            read.close()
            proc.join()
        if proc.exitcode or digest(x) != row["pcm_sha256"]:
            raise RuntimeError("Incomplete or unpaired comparison")
        row["runs"].append(result)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", choices=["field", "synthetic"])
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.batch == "field":
        from .field import recordings
        cases = recordings(args.download)
    else:
        from .signals import signals
        cases = signals()
    path = OUT / (args.batch + ".json")
    rows = []
    for metadata, x in cases:
        print(metadata["name"], flush=True)
        rows.append(compare(x, metadata))
        with path.with_suffix(".jsonl").open("w" if len(rows) == 1 else "a") as f:
            print(json.dumps(rows[-1], allow_nan=False), file=f)
    report = dict(python=platform.python_version(), numpy=np.__version__,
                  scipy=scipy.__version__, ffmpeg=ffmpeg_version(),
                  settings=asdict(TraceSettings()), rate=RATE, window_s=1, rows=rows)
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
