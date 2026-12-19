"""Measure trace grouping and the fly-by/machine discriminator on synthetic scenes.

Run from the repository root:

    python -m scripts.measure_grouping                 # everything, ~3-4 min
    python -m scripts.measure_grouping --part dev      # discriminator dev set only
    python -m scripts.measure_grouping --out docs/grouping/results.json

Every source's identity and harmonic numbers are known, so false merges and
false splits can be counted. The noise is white, so these are best-case
figures. The detector runs with its defaults; nothing here changes it.

Discriminator protocol: thresholds in ``DiscriminatorSettings`` were chosen by
looking at the development cases only. The held-out cases use different random
seeds and two machine families and one fly-by family that the development set
does not contain. ``PASS_RULE`` was written down before the held-out run.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np

from sonictrace import physics
from sonictrace import scenes as S
from sonictrace.discriminator import DiscriminatorSettings, assess
from sonictrace.grouping import GroupSettings, from_traces, group_traces
from sonictrace.spectrogram import compute_spectrogram
from sonictrace.traces import find_traces

RATE = 2000
SECONDS = 160.0
# Grouping scenes. Stream 7 was the first look and stream 17 was used to diagnose
# failures and choose the continuation slope rule; stream 8 is reported.
SEED_STREAM = 8

# Written before the held-out run; see docs/GROUPING.md.
PASS_RULE = {
    "max_flyby_called_machinery": 0.10,   # in every held-out fly-by family
    "max_machinery_called_flyby": 0.10,   # in every held-out machine family
    "min_flyby_called_flyby": 0.50,       # over all held-out fly-bys
    "min_machinery_called_machinery": 0.50,  # over all held-out machines
}


# --- sources -----------------------------------------------------------------

def _harmonics(rng, missing=False):
    h = (1.0, rng.uniform(0.4, 0.9), rng.uniform(0.3, 0.7))
    return (0.0, 1.0, rng.uniform(0.5, 0.9), rng.uniform(0.4, 0.8)) if missing else h


def flyby(rng, t_cpa=75.0, missing=False):
    return S.FlyBy(rng.uniform(60, 110), rng.uniform(50, 130), rng.uniform(800, 3000),
                   t_cpa, _harmonics(rng, missing))


def braking_descent(rng, t_cpa=75.0):
    """Decelerating, descending pass from the physics module (not straight)."""
    v, a = rng.uniform(80, 120), -rng.uniform(0.1, 0.4)
    vz, h = -rng.uniform(1, 4), rng.uniform(600, 1500)
    y = rng.uniform(300, 2000)
    # x = v s + a s^2 / 2, z = h + vz s with s = t - t_cpa, expanded in t.
    c0 = [-v * t_cpa + 0.5 * a * t_cpa**2, y, h - vz * t_cpa]
    c1 = [v - a * t_cpa, 0.0, vz]
    c2 = [0.5 * a, 0.0, 0.0]
    path = physics.polynomial([c0, c1, c2], -100.0, 260.0)
    return S.PathFlyBy(path, (0.0, 0.0, 1.5), rng.uniform(60, 110), _harmonics(rng))


def machine(rng, family, harmonics=None):
    f1 = rng.uniform(70, 130)
    f2 = f1 * (1 - rng.uniform(0.12, 0.35))
    h = harmonics or _harmonics(rng)
    k = rng.uniform(0, 2)  # louder at higher speed, by (rate / f1)^k

    def by_speed(rate):
        return lambda t: (rate(t) / f1) ** k

    if family == "linear":
        t0 = rng.uniform(40, 80)
        m = S.linear_rundown(f1, f2, t0, t0 + rng.uniform(15, 50), harmonics=h)
    elif family == "exponential":
        m = S.exponential_rundown(f1, f2, rng.uniform(40, 80), rng.uniform(5, 25), harmonics=h)
    elif family in ("smooth", "resonance"):
        mid, width = rng.uniform(60, 100), rng.uniform(3, 12)
        m = S.smooth_rundown(f1, f2, mid, width, harmonics=h)
        if family == "resonance":
            # Run-down through a structural resonance: loudest mid-drop.
            at, spread = mid + rng.uniform(-0.5, 0.5) * width, rng.uniform(1, 3) * width
            m.loudness = lambda t: 0.35 + 0.65 * np.exp(-0.5 * ((t - at) / spread) ** 2)
            return m
    else:
        raise ValueError(family)
    m.loudness = by_speed(m.rate)
    return m


# --- grouping scenes -----------------------------------------------------------

def grouping_scene(family, rng):
    if family == "overlapping_harmonics":
        return [flyby(rng)]
    if family == "missing_fundamental":
        return [flyby(rng, missing=True)]
    if family == "fragmented":
        gaps, t = [], rng.uniform(20, 35)
        while t < 140:
            g = rng.uniform(1.5, 5.0)
            gaps.append((t, t + g))
            t += g + rng.uniform(8, 25)
        return [S.Gated(flyby(rng), tuple(gaps))]
    if family == "crossing_tones":
        fb = flyby(rng)
        lo, hi = fb.frequency(np.array([150.0, 5.0]))
        cross = S.steady(rng.uniform(lo + 2, hi - 2) * rng.choice([1, 2]))
        rising = S.Machine((lambda a, b: lambda t: a + b * t)(lo - 10, rng.uniform(0.15, 0.4)))
        return [fb, cross, rising]
    if family == "unrelated_simultaneous":
        return [flyby(rng), machine(rng, rng.choice(["linear", "exponential", "smooth"]),
                                    harmonics=(1.0, 0.6)),
                S.steady(50.0, (1.0, 0.5))]
    if family == "slowing_machinery":
        return [machine(rng, rng.choice(["linear", "exponential", "smooth"]),
                        harmonics=(1.0, 0.7, 0.5))]
    if family == "two_flybys":
        return [flyby(rng, 60.0), flyby(rng, 60.0 + rng.uniform(15, 40))]
    raise ValueError(family)


GROUPING_FAMILIES = ["overlapping_harmonics", "missing_fundamental", "fragmented",
                     "crossing_tones", "unrelated_simultaneous", "slowing_machinery",
                     "two_flybys"]


def detect(sources, cn0, seed):
    _, x = S.render(sources, SECONDS, RATE, cn0, seed)
    return from_traces(find_traces(compute_spectrogram(x, RATE)))


def _ideal_segments(sources, rng):
    """One trace per audible harmonic in the 20-500 Hz band; gated sources break."""
    segs = []
    t = np.arange(1.0, SECONDS - 1.0, 0.25)
    for src in sources:
        open_ = src.envelope(t) > 0
        for n, amp in enumerate(src.harmonics, start=1):
            if not amp:
                continue
            f = src.frequency(t, n)
            ok = open_ & (f > 25) & (f < 495)
            edges = np.flatnonzero(np.diff(np.concatenate([[0], ok.astype(int), [0]])))
            for a, b in zip(edges[::2], edges[1::2]):
                if t[b - 1] - t[a] >= 10:
                    segs.append((src, n, t[a], t[b - 1]))
    return segs


def _add(total, part):
    for k, v in part.items():
        if isinstance(v, dict):
            _add(total.setdefault(k, {}), v)
        else:
            total[k] = total.get(k, 0) + v


def measure_grouping(trials):
    out = {}
    for mode in ("ideal", "detector"):
        out[mode] = {}
        for fi, family in enumerate(GROUPING_FAMILIES):
            total = {}
            for k in range(trials):
                rng = np.random.default_rng([SEED_STREAM, fi, k])
                sources = grouping_scene(family, rng)
                kinds = {i: s.kind for i, s in enumerate(sources)}
                if mode == "ideal":
                    tracks, identity = S.ideal_tracks(
                        _ideal_segments(sources, rng), seed=k, sources=sources)
                else:
                    tracks = detect(sources, rng.uniform(18, 24), k)
                    identity = S.identify(tracks, sources)
                if not tracks:
                    _add(total, {"scenes": 1, "scenes_without_traces": 1})
                    continue
                result = group_traces(tracks)
                _add(total, {"scenes": 1, **S.score(result, identity, kinds)})
            pairs = total.get("pairs", {})
            linked = pairs.get("same_source_same_group", 0) + pairs.get("false_merge", 0)
            same = pairs.get("same_source_same_group", 0) + pairs.get("false_split", 0)
            total["false_merge_share_of_grouped_pairs"] = round(
                pairs.get("false_merge", 0) / linked, 3) if linked else None
            total["false_split_share_of_same_source_pairs"] = round(
                pairs.get("false_split", 0) / same, 3) if same else None
            out[mode][family] = total
            print(f"{mode:<8} {family:<23} merges {pairs.get('false_merge', 0):>3} pairs "
                  f"/ {total.get('merged_groups', 0):>2} groups | splits "
                  f"{pairs.get('false_split', 0):>3} pairs / {total.get('split_sources', 0):>2} "
                  f"of {total.get('sources_seen', 0):>2} sources {total.get('split_sources_by_kind', {})}"
                  f" ({total.get('split_across_long_gap', 0)} across >6 s gaps)"
                  f" | mixed traces {total.get('mixed_traces', 0)}")
    return out


# --- discriminator -------------------------------------------------------------

DEV = [("flyby", "straight"), ("machine", "linear"), ("machine", "exponential")]
HELD_OUT = DEV + [("flyby", "braking_descent"), ("machine", "smooth"),
                  ("machine", "resonance")]
FAMILY_INDEX = {f: i for i, f in enumerate(
    ["straight", "linear", "exponential", "braking_descent", "smooth", "resonance"])}


def disc_case(kind, family, rng):
    if kind == "flyby":
        return flyby(rng) if family == "straight" else braking_descent(rng)
    return machine(rng, family)


def run_case(kind, family, split, k):
    rng = np.random.default_rng([11, FAMILY_INDEX[family], k, split])
    src = disc_case(kind, family, rng)
    tracks = detect([src], rng.uniform(18, 26), 1000 * split + k)
    if not tracks:
        return {"label": "no falling group"}
    result = group_traces(tracks)
    falling = [g for g in result.groups if g.summary()["shape"] == "falling"]
    if not falling:
        return {"label": "no falling group"}
    g = max(falling, key=lambda g: g.times.size)
    return assess(g, tracks)


def measure_discriminator(split, trials):
    sets = DEV if split == 0 else HELD_OUT
    rows = {}
    for kind, family in sets:
        cases = [run_case(kind, family, split, k) for k in range(trials)]
        rows[f"{kind}/{family}"] = cases
        labels = [c["label"] for c in cases]
        shape = [c["shape_score"] for c in cases if "shape_score" in c]
        env = [c["envelope_gain_db"] for c in cases if "envelope_gain_db" in c]
        print(f"{'dev' if split == 0 else 'held-out':<8} {kind + '/' + family:<24} "
              + " ".join(f"{lab}={labels.count(lab)}" for lab in sorted(set(labels)))
              + (f" | shape median {np.median(shape):+.2f} [{min(shape):+.2f},{max(shape):+.2f}]"
                 f" | envelope median {np.median(env):+.2f} [{min(env):+.2f},{max(env):+.2f}]"
                 if shape else ""))
    return rows


def _auc(pos, neg):
    """Probability that a random fly-by scores above a random machine."""
    if not pos or not neg:
        return None
    wins = sum((p > q) + 0.5 * (p == q) for p in pos for q in neg)
    return round(wins / (len(pos) * len(neg)), 3)


def summarise(rows):
    fam = {}
    for name, cases in rows.items():
        labels = [c["label"] for c in cases]
        assessed = [c for c in cases if c["label"] in ("flyby-like", "machinery-like", "uncertain")]
        fam[name] = {"cases": len(cases), **{lab: labels.count(lab) for lab in sorted(set(labels))},
                     "assessed": len(assessed)}
    flyby = [c for n, cs in rows.items() if n.startswith("flyby") for c in cs]
    mach = [c for n, cs in rows.items() if n.startswith("machine") for c in cs]
    auc = {}
    for feat in ("shape_score", "envelope_gain_db", "implied_speed_m_s"):
        auc[feat] = _auc([c[feat] for c in flyby if feat in c], [c[feat] for c in mach if feat in c])
    return fam, auc


def check_pass_rule(fam):
    def share(name, label):
        f = fam[name]
        return f.get(label, 0) / f["assessed"] if f["assessed"] else math.nan

    failures = []
    for name in fam:
        if name.startswith("flyby") and share(name, "machinery-like") > PASS_RULE["max_flyby_called_machinery"]:
            failures.append(f"{name}: {share(name, 'machinery-like'):.0%} called machinery-like")
        if name.startswith("machine") and share(name, "flyby-like") > PASS_RULE["max_machinery_called_flyby"]:
            failures.append(f"{name}: {share(name, 'flyby-like'):.0%} called flyby-like")
    for prefix, label, key in (("flyby", "flyby-like", "min_flyby_called_flyby"),
                               ("machine", "machinery-like", "min_machinery_called_machinery")):
        n = sum(f["assessed"] for k, f in fam.items() if k.startswith(prefix))
        hit = sum(f.get(label, 0) for k, f in fam.items() if k.startswith(prefix))
        if not n or hit / n < PASS_RULE[key]:
            failures.append(f"only {hit}/{n} {prefix} cases called {label}")
    return failures


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--part", choices=["all", "grouping", "dev", "held-out"], default="all")
    p.add_argument("--trials", type=int, default=12, help="scenes per grouping family")
    p.add_argument("--dev-trials", type=int, default=15, help="cases per development family")
    p.add_argument("--disc-trials", type=int, default=20, help="cases per held-out family")
    p.add_argument("--out", help="write results as JSON")
    args = p.parse_args(argv)
    results = {"settings": {"grouping": GroupSettings().__dict__,
                            "discriminator": DiscriminatorSettings().__dict__,
                            "pass_rule": PASS_RULE, "seconds": SECONDS, "rate_hz": RATE}}
    if args.part in ("all", "grouping"):
        results["grouping"] = measure_grouping(args.trials)
    for split, name in ((0, "dev"), (1, "held-out")):
        if args.part in ("all", name):
            rows = measure_discriminator(split, args.dev_trials if split == 0 else args.disc_trials)
            fam, auc = summarise(rows)
            entry = {"families": fam, "auc_flyby_above_machine": auc}
            if split == 1:
                entry["pass_rule_failures"] = check_pass_rule(fam)
                entry["separates"] = not entry["pass_rule_failures"]
                print("held-out pass rule:", "PASSED" if entry["separates"] else
                      "FAILED: " + "; ".join(entry["pass_rule_failures"]))
            print(f"{name} AUC (fly-by above machine): {auc}")
            entry["cases"] = rows
            results[f"discriminator_{name.replace('-', '_')}"] = entry
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(results, indent=1, default=float) + "\n")


if __name__ == "__main__":
    main()
