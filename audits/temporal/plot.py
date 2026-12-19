"""Rebuild the post-run diagnostic figure from the archived measurements."""
import json

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from .report import DOC


def main():
    rows = json.loads((DOC/"gaps.json").read_text())
    fig, axes = plt.subplots(2, 3, sharey="row", figsize=(12, 6))
    for ax, row in zip(axes.T.flat, rows, strict=True):
        lower = row["band"] == "lower"
        frames = row["frames"]
        ax.plot([f["t"] for f in frames], [f["guide_hz"] for f in frames],
                color="#6b7280", lw=1.5, ls="--")
        for f in frames:
            if not f["nearby_hz"]:
                ax.scatter(f["t"], f["guide_hz"], color="#b5392a", marker="x", zorder=4)
            elif not lower:
                ax.scatter([f["t"]]*len(f["nearby_hz"]), f["nearby_hz"],
                           color="#354974", s=28, zorder=3)
        for key, points in row.get("fall_points_at_onset", {}).items():
            times, pitches = zip(*points)
            ax.scatter(times, pitches, color="#354974" if key == "0" else "#00816d",
                       s=28, zorder=3)
        if lower:
            ax.set_title(f'{row["hop_ms"]:g} ms hop', weight="bold")
            ax.set_xticks([440, 440.5, 441, 441.5])
            ax.set_ylim(101.2, 105.6)
            if row["hop_ms"] < 250:
                ax.annotate("Earlier contact", (440.125, 101.9168), (440.27, 102.7),
                            fontsize=9, arrowprops=dict(arrowstyle="->", color="#00816d"))
        else:
            ax.set_xticks([445, 445.25, 445.5, 445.75, 446])
        ax.get_xaxis().get_major_formatter().set_useOffset(False)
        ax.grid(axis="y", alpha=.18)
        ax.spines[["right", "top"]].set_visible(False)
    axes[0, 0].set_ylabel("Lower trace points (Hz)")
    axes[1, 0].set_ylabel("Upper nearby peaks (Hz)")
    fig.supxlabel("Portland recording time (s)", y=.09, fontsize=11)
    fig.legend([Line2D([], [], ls="--", color="#6b7280")] +
               [Line2D([], [], ls="none", marker=m, color=c) for m, c in
                [("o", "#354974"), ("o", "#00816d"), ("x", "#b5392a")]],
               ["Guide", "First trace (top) or peak (bottom)", "Second trace (top)",
                "No peak within 1.5 Hz"], loc="lower center", ncol=4, frameon=False)
    fig.tight_layout(rect=(0, .12, 1, 1))
    fig.savefig("outputs/temporal/gaps.png", dpi=125)


if __name__ == "__main__":
    main()
