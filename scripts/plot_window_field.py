"""Plot individual Beech links from the saved measurements, without audio."""
import json

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from scripts.window_field import DOC, OUT


def main():
    beech = json.loads((DOC / "results.json").read_text())["recordings"][0]
    fig, axes = plt.subplots(2, 2, figsize=(11, 6), sharex=True, sharey="row")
    for row, band in enumerate(("lower", "upper")):
        for col, window in enumerate(("2s", "1s")):
            ax = axes[row, col]
            data = beech[window][band]
            ax.axvspan(440, 441, color="#eef2f6")
            ax.axvspan(449, 450, color="#eef2f6")
            for i, link in enumerate(data["links"], 1):
                color = "#007a64" if link["shape"] == "falling" else "#435583"
                times = link["matched_s"]
                ax.scatter(times, [i] * len(times), s=19, color=color, marker="s")
            ax.scatter(data["missing_s"], [0] * len(data["missing_s"]),
                       color="#b73e12", marker="x", s=24)
            ax.set_title(f"{window[0]} s Hann   /   {band} band   /   {data['visible']} of 41 visible",
                         loc="left", fontsize=11)
            ax.set_xlim(439.8, 450.2)
            ax.set_ylim((10 if row == 0 else 19), -1)
            ax.set_yticks([0, 1, 5, 9] if row == 0 else [0, 5, 10, 15, 18])
            ax.spines[["right", "top"]].set_visible(False)
            if not col:
                ax.set_ylabel("Link in this panel")
            if row:
                ax.set_xlabel("Recording time (s)")
    fig.legend([Line2D([], [], marker=m, color=c, linestyle="none")
                for m, c in zip("ssx", ["#007a64", "#435583", "#b73e12"])],
               ["Returned falling", "Discarded", "No nearby peak"],
               loc="lower center", ncol=3, frameon=False)
    fig.tight_layout(rect=(0, .07, 1, 1))
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / "links.png", dpi=125)


if __name__ == "__main__":
    main()
