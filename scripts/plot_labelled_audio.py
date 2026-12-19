"""Reproduce the turboprop comparison after running scripts.run_labelled_audio."""

import json

from sonictrace.audio import load_wav
from sonictrace.plots import _show, plt
from sonictrace.spectrogram import compute_spectrogram

from .run_labelled_audio import MANIFEST, OUT


def main():
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharey=True, layout="constrained")
    sources = json.loads(MANIFEST.read_text())
    for ax, label in zip(axes, ["Saab 2000", "Beech C-99 landing"]):
        source, event = next((s, e) for s in sources for e in s["events"] if e["label"] == label)
        x, rate = load_wav(OUT / source["file"].split(".")[0] / "audio.wav")
        start, end = event["start_s"], event["end_s"]
        spec = compute_spectrogram(x[start * rate:end * rate], rate)
        spec.times += start
        image = _show(ax, spec)
        ax.set_title(label, loc="left")
        ax.set_title(source["author"] + "  ·  " + source["license"], loc="right", fontsize=9)
        ax.set_ylabel("Frequency (Hz)")
        ax.set_xlim(start, end)
    axes[-1].set_xlabel("Seconds from the start of each video")
    fig.colorbar(image, ax=axes, label="Local SNR (dB)", shrink=0.85)
    fig.savefig(OUT / "turboprops.png", dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
