"""Diagnostic plots (PNG files; no display needed)."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

INK, MUTED = "#191919", "#666666"
# Fixed colour and line style per shape, so identity never rests on hue alone.
STYLE = {
    "falling": ("#f47230", "-", "falling pitch"),
    "stationary": ("#257de0", "--", "steady pitch (hum, machinery)"),
    "other": ("#00b894", ":", "rising or irregular"),
}


def _style(trace):
    return STYLE.get(trace.shape, STYLE["other"])


def _show(ax, spec, t0=None, t1=None, f0=None, f1=None):
    t0 = spec.times[0] if t0 is None else t0
    t1 = spec.times[-1] if t1 is None else t1
    f0 = spec.freqs[0] if f0 is None else f0
    f1 = spec.freqs[-1] if f1 is None else f1
    ti = slice(*np.searchsorted(spec.times, [t0, t1 + 1e-9]))
    fi = slice(*np.searchsorted(spec.freqs, [f0, f1 + 1e-9]))
    block = spec.snr_db[ti, fi]
    # Keep the maximum when shrinking, so thin faint lines survive.
    kt, kf = max(1, block.shape[0] // 1500), max(1, block.shape[1] // 700)
    nt, nf = block.shape[0] // kt, block.shape[1] // kf
    block = block[:nt * kt, :nf * kf].reshape(nt, kt, nf, kf).max(axis=(1, 3))
    image = ax.imshow(
        block.T, origin="lower", aspect="auto", cmap="Greys", vmin=0, vmax=25,
        interpolation="nearest",
        extent=(spec.times[ti][0], spec.times[ti][-1],
                spec.freqs[fi][0], spec.freqs[fi][-1]),
    )
    ax.tick_params(colors=MUTED, labelsize=9)
    for side in ax.spines.values():
        side.set_visible(False)
    return image


def plot_overview(spec, traces, path, title):
    """Untouched spectrogram above, the same one with candidate traces below."""
    fig, axes = plt.subplots(2, 1, figsize=(12, 9), sharex=True, sharey=True,
                             layout="constrained")
    for ax, name in zip(axes, ("Spectrogram", "Candidate traces")):
        image = _show(ax, spec)
        ax.set_title(name, loc="left", fontsize=11, color=INK)
        ax.set_ylabel("Frequency (Hz)", color=MUTED)
    seen = {}
    for tr in traces:
        color, dash, label = _style(tr)
        line, = axes[1].plot(tr.times, tr.freqs, dash, color=color, lw=2)
        seen.setdefault(label, line)
    if seen:
        axes[1].legend(seen.values(), seen.keys(), loc="upper right",
                       fontsize=9, framealpha=0.95, edgecolor="none")
    else:
        axes[1].text(0.5, 0.5, "No candidate traces found", ha="center",
                     transform=axes[1].transAxes, color=INK,
                     bbox={"facecolor": "white", "edgecolor": "none"})
    axes[1].set_xlabel("Time in recording (s)", color=MUTED)
    fig.colorbar(image, ax=axes, label="SNR above local noise floor (dB)",
                 shrink=0.6, pad=0.01)
    fig.suptitle(title, x=0.01, ha="left", color=INK, fontsize=13)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def plot_falling(spec, traces, path, limit=6):
    """Close-ups of the longest falling traces. Returns False if there are none."""
    chosen = [tr for tr in traces if tr.shape == "falling"][:limit]
    if not chosen:
        return False
    rows = (len(chosen) + 1) // 2
    cols = min(2, len(chosen))
    fig, axes = plt.subplots(rows, cols, figsize=(6 * cols, 3.6 * rows),
                             squeeze=False, layout="constrained")
    for ax, tr in zip(axes.flat, chosen):
        pad = 0.15 * tr.duration_s
        _show(ax, spec, tr.times[0] - pad, tr.times[-1] + pad,
              max(spec.freqs[0], tr.freqs.min() - 10),
              min(spec.freqs[-1], tr.freqs.max() + 10))
        ax.plot(tr.times, tr.freqs, ".", color=STYLE["falling"][0], ms=3)
        t, slope = tr.steepest
        ax.set_title(f"{tr.start_hz:.1f} to {tr.end_hz:.1f} Hz, steepest "
                     f"{slope:.2f} Hz/s at {t:.0f} s",
                     loc="left", fontsize=10, color=INK)
        ax.set_xlabel("Time in recording (s)", color=MUTED)
        ax.set_ylabel("Frequency (Hz)", color=MUTED)
    for ax in list(axes.flat)[len(chosen):]:
        ax.set_visible(False)
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return True
