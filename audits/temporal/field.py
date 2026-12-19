"""Read complete field files and inspect links after the timed comparison."""
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from scripts.run_real_audio import RECORDINGS
from scripts.window_field import inspect_links, match
from sonictrace.audio import extract_audio, load_wav
from sonictrace.traces import TraceSettings, _frame_peaks

MEDIA = Path("recordings/field")
EXTRA = {
    "149619576.webm": (10, [189.4, 188.2, 184.8, 183.4, 182.6, 182.5, 182.8,
                           181.7, 180.6, 179.7, 178.3, 175.9, 173.7, 172.2, 169.2,
                           163.4, 142, 138.6, 142.7, 144, 143.9]),
    "48703797.ogv": (7, [244.1, 245.5, 245.3, 245.1, 242.3, 244.1, 244.3, 245.7,
                         244.9, 245.4, 243.3, 242.1, 241, 238, 238.1, 236.6, 236.2,
                         235.7, 233.3, 232.2, 228.1]),
}


def sources():
    for study in ("window_field", "labelled"):
        for s in json.loads(Path(f"docs/{study}/sources.json").read_text()):
            if s["role"] != "aircraft":
                yield dict(s, set=study if s["role"] in ("machinery", "traffic", "wind") else s["role"])
    for name, info in RECORDINGS.items():
        if info["role"] == "traffic" or name == "Jet_airliner_overhead.wav":
            yield dict(info, file=name, set="traffic" if info["role"] == "traffic" else "mixed")


def recordings(download):
    MEDIA.mkdir(parents=True, exist_ok=True)
    for s in sources():
        path = MEDIA / s["file"]
        if download and not path.exists():
            subprocess.run(["curl", "-fsSL", "--retry", "3", "-A", "SonicTrace research",
                            "-o", str(path), s["url"]], check=True)
        data = path.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        if "sha256" in s:
            valid = sha == s["sha256"]
        else:
            valid = hashlib.sha1(data).hexdigest() == s["sha1"]
        if not valid:
            raise ValueError(f"Checksum mismatch: {path}")
        wav = Path("outputs/temporal") / (path.stem + ".wav")
        extract_audio(path, wav)
        x, rate = load_wav(wav)
        if rate != 2000:
            raise ValueError("Unexpected sample rate")
        yield dict(name=path.stem, file=path.name, sha256=sha, role=s["role"], set=s["set"]), x


def guides(name):
    if name in EXTRA:
        start, values = EXTRA[name]
        return {"exploratory": (start, values)}
    for s in sources():
        if s["file"] == name and s["role"] == "development":
            return {band: (440, s[band + "_hz"]) for band in ("lower", "upper")}
    return {}


def score_links(raw, start, values):
    grid = start + np.arange(41)/4
    ref = np.interp(grid, start + np.arange(21)/2, values)
    contacts = []
    visible = set()
    for track in raw:
        if track["t"][-1] < start or track["t"][0] > start+10:
            continue
        near, far = [], []
        for t, f in zip(track["t"], track["f"]):
            if start <= t <= start+10 and t % .25 == 0:
                err = abs(f - ref[int(4*(t-start))])
                if err < 1.5:
                    near.append(float(t))
                elif err >= 3:
                    far.append(float(t))
        if near:
            visible.update(near)
            contacts.append(dict(times=near, off_guide=far, id=track.get("id"),
                                 shape=track.get("shape"), rejected=track["rejected_by"],
                                 warning=len(near) >= 4 and len(far) >= 4,
                                 span=len(near) >= 33 and near[0] <= start+1 and near[-1] >= start+9))
    contacts.sort(key=lambda c: c["times"][0])
    return dict(visible=len(visible), missing=sorted(set(grid)-visible), links=contacts)


def continuations(traces):
    return [[i, j] for i, a in enumerate(traces) for j, b in enumerate(traces)
            if 0 < b.times[0] - a.times[-1] <= 5 and abs(b.freqs[0] - a.freqs[-1]) <= 2]


def measure(spec, traces, source):
    step = round(.25/spec.hop_s)
    spacing = max(1, round(2/spec.window_s/(spec.freqs[1]-spec.freqs[0])))
    threshold = TraceSettings().peak_snr_db
    count = sum(len(_frame_peaks(frame, spec.freqs, threshold, spacing)[0])
                for frame in spec.snr_db[::step])
    falls = [dict(id=i, start_s=float(t.times[0]), end_s=float(t.times[-1]),
                  start_hz=t.start_hz, end_hz=t.end_hz)
             for i, t in enumerate(traces) if t.shape == "falling"]
    result = dict(common_peaks=count, continuations=continuations(traces), details=falls)
    if source["role"] == "development":
        result["chapter"] = match(dict(start_s=422, end_s=482), falls, spec.times[-1]+.5)
    bands = guides(source["file"])
    if bands:
        repeat, raw = inspect_links(spec)
        for a, b in zip(repeat, traces, strict=True):
            if not (a.shape == b.shape and np.array_equal(a.times, b.times)
                    and np.array_equal(a.freqs, b.freqs)):
                raise ValueError("Observed and timed runs differ")
        result["guides"] = {band: score_links(raw, *guide) for band, guide in bands.items()}
    return result
