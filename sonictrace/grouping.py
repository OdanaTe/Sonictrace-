"""Group tonal traces into candidate events (optional; the detector ignores it).

Input is the detector's output, either :class:`~sonictrace.traces.Trace`
objects or a ``traces.csv`` file, and every trace keeps its original ID.
Nothing here changes the detector or its defaults.

Two kinds of link join traces:

``harmonic``
    Two traces that overlap in time and keep a constant frequency ratio close
    to a small integer ratio p/q **while their pitch changes**. For a steady
    source moving in still air every harmonic is multiplied by the same Doppler
    factor, and for a machine changing speed every harmonic follows the shaft
    rate, so in both cases log f_i - log f_j stays fixed. A constant ratio
    between two *steady* tones says nothing about a common origin, so such
    pairs are never linked.

``continuation``
    A trace that starts shortly after another ends, where straight-line
    extrapolations of log frequency from both sides meet in the gap: one
    partial broken into fragments.

Links are accepted strongest first. A merge is refused if it would contradict
the measured ratio of any other pair of traces in the two groups, or need a
harmonic number above ``max_harmonic``.

**A group is one candidate, not an aircraft.** Machines changing speed produce
harmonics that move together exactly as an aircraft's do, so grouping cannot
tell them apart. See ``docs/GROUPING.md`` for the measured error rates.
"""

import csv
import json
import math
import sys
from dataclasses import asdict, dataclass, field
from fractions import Fraction

import numpy as np

from .traces import Trace, implied_speed


@dataclass
class GroupSettings:
    max_harmonic: int = 8          # largest harmonic number p or q in a ratio
    min_overlap_s: float = 4.0     # common time needed for a harmonic link
    min_modulation: float = 0.01   # shared pitch change (log range, ~1%)
    max_ratio_spread: float = 0.004  # robust spread of log(f_j/f_i)
    ratio_tol: float = 0.008       # |log ratio - log(p/q)| allowed
    min_comodulation: float = 5.0  # modulation / spread
    max_join_gap_s: float = 6.0    # longest gap a continuation may bridge
    join_tol: float = 0.012        # log-frequency mismatch allowed in a gap ...
    join_tol_per_s: float = 0.004  # ... plus this much per second of gap
    join_fit_s: float = 4.0        # end of each fragment used to extrapolate
    join_slope_tol: float = 0.002  # slopes of d(log f)/dt either side of a gap
    join_slope_rel: float = 0.5    # may differ by tol + rel x the steeper one
    max_join_overlap_s: float = 0.5  # fragments may overlap this much


@dataclass
class TrackPoints:
    """One detector trace: the points it found, under its original ID."""

    id: int
    times: np.ndarray
    freqs: np.ndarray
    snr_db: np.ndarray

    @property
    def start(self):
        return float(self.times[0])

    @property
    def end(self):
        return float(self.times[-1])


@dataclass
class Link:
    kind: str            # "harmonic" or "continuation"
    a: int               # trace IDs; for harmonic links f_b / f_a = p / q >= 1
    b: int
    accepted: bool
    reason: str
    p: int = 1
    q: int = 1
    measured_ratio: float = float("nan")
    ratio_spread: float = float("nan")
    modulation: float = float("nan")
    overlap_s: float = 0.0
    gap_s: float = float("nan")
    mismatch: float = float("nan")


@dataclass
class Group:
    """One candidate event. ``harmonics`` maps trace ID to harmonic number."""

    id: int
    harmonics: dict
    links: list = field(default_factory=list)
    reasons: list = field(default_factory=list)
    times: np.ndarray = None   # fundamental track, from all members
    f0: np.ndarray = None
    snr_db: np.ndarray = None

    @property
    def trace_ids(self):
        return sorted(self.harmonics)

    @property
    def missing_fundamental(self):
        """True if no member was assigned harmonic 1 (needs two or more members)."""
        return len(self.harmonics) > 1 and 1 not in self.harmonics.values()

    def summary(self):
        shape, speed = "unknown", float("nan")
        if self.times is not None and self.times.size >= 2:
            tr = Trace(self.times, self.f0, self.snr_db, 1.0)
            shape, speed = tr.shape, implied_speed(tr.start_hz, tr.end_hz)
        return {
            "id": self.id,
            "status": "candidate",
            "trace_ids": self.trace_ids,
            "harmonics": {str(k): v for k, v in sorted(self.harmonics.items())},
            "missing_fundamental": self.missing_fundamental,
            "start_s": round(float(self.times[0]), 3),
            "end_s": round(float(self.times[-1]), 3),
            "fundamental_start_hz": round(float(np.median(self.f0[:max(1, len(self.f0) // 7)])), 3),
            "fundamental_end_hz": round(float(np.median(self.f0[-max(1, len(self.f0) // 7):])), 3),
            "shape": shape,
            "implied_speed_m_s": round(speed, 1),
            "reasons": self.reasons,
            "links": [_link_dict(k) for k in self.links],
        }


@dataclass
class Grouping:
    groups: list
    rejected: list   # links considered and refused, with reasons
    settings: GroupSettings
    tracks: dict = field(default_factory=dict, repr=False)  # trace ID -> TrackPoints

    def times_of(self, trace_id):
        return self.tracks[trace_id].times

    def group_of(self, trace_id):
        for g in self.groups:
            if trace_id in g.harmonics:
                return g
        raise KeyError(trace_id)

    def to_dict(self):
        return {
            "note": "Each group is one candidate event, not an aircraft. Harmonic "
                    "numbers are the smallest consistent integers; the true ones "
                    "may be a common multiple.",
            "settings": asdict(self.settings),
            "groups": [g.summary() for g in self.groups],
            "rejected_links": [_link_dict(k) for k in self.rejected],
        }


def _link_dict(link):
    out = {}
    for k, v in asdict(link).items():
        if isinstance(v, float):
            v = None if math.isnan(v) else round(v, 6)
        out[k] = v
    return out


# --- input ---------------------------------------------------------------

def from_traces(traces):
    """Wrap detector traces. IDs are list positions, as in ``report.json``."""
    return [TrackPoints(i, np.asarray(t.times, float), np.asarray(t.freqs, float),
                        np.asarray(t.snr_db, float)) for i, t in enumerate(traces)]


def read_traces_csv(path):
    """Read a detector ``traces.csv`` (trace_id, time_s, frequency_hz, snr_db)."""
    rows = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            rows.setdefault(int(row["trace_id"]), []).append(
                (float(row["time_s"]), float(row["frequency_hz"]), float(row["snr_db"])))
    out = []
    for i, pts in sorted(rows.items()):
        a = np.array(sorted(pts))
        out.append(TrackPoints(i, a[:, 0], a[:, 1], a[:, 2]))
    return out


# --- pair measurements -----------------------------------------------------

def _keys(times):
    return np.round(np.asarray(times) * 1000).astype(np.int64)


def _hop(tracks):
    steps = np.concatenate([np.diff(t.times) for t in tracks if t.times.size > 1] or [[0.25]])
    return float(np.median(steps)) if steps.size else 0.25


def _common(a, b):
    """Log frequencies of a and b at the frame times both contain."""
    _, ia, ib = np.intersect1d(_keys(a.times), _keys(b.times), return_indices=True)
    return np.log(a.freqs[ia]), np.log(b.freqs[ib])


def _best_ratio(log_ratio, max_harmonic):
    """Nearest p/q >= 1 with coprime p, q <= max_harmonic, and its log error."""
    best = None
    for q in range(1, max_harmonic + 1):
        p = int(round(math.exp(log_ratio) * q))
        if 1 <= p <= max_harmonic and math.gcd(p, q) == 1:
            err = abs(math.log(p / q) - log_ratio)
            if best is None or err < best[2] - 1e-12:
                best = (p, q, err)
    return best or (1, 1, abs(log_ratio))


def _pair(a, b, hop, s):
    """Measure a pair that overlaps in time; None if the overlap is too short."""
    la, lb = _common(a, b)
    if la.size < 3:
        return None
    if np.median(lb - la) < 0:
        a, b, la, lb = b, a, lb, la
    lr = lb - la
    m = float(np.median(lr))
    spread = float(1.4826 * np.median(np.abs(lr - m)))
    modulation = float(min(np.subtract(*np.percentile(la, [95, 5])),
                           np.subtract(*np.percentile(lb, [95, 5]))))
    p, q, err = _best_ratio(m, s.max_harmonic)
    return {"a": a.id, "b": b.id, "overlap_s": la.size * hop, "log_ratio": m,
            "spread": spread, "modulation": modulation, "p": p, "q": q, "err": err}


def _harmonic_link(m, s):
    ratio = math.exp(m["log_ratio"])
    kw = dict(p=m["p"], q=m["q"], measured_ratio=ratio, ratio_spread=m["spread"],
              modulation=m["modulation"], overlap_s=m["overlap_s"])
    if m["overlap_s"] < s.min_overlap_s:
        why = f"overlap {m['overlap_s']:.1f} s < {s.min_overlap_s:g} s"
    elif m["p"] == m["q"]:
        why = "ratio 1:1, the same partial twice"
    elif m["modulation"] < s.min_modulation:
        why = (f"common pitch change {100 * m['modulation']:.2f}% < "
               f"{100 * s.min_modulation:g}%: a constant ratio of steady tones "
               "is no evidence of one source")
    elif m["spread"] > s.max_ratio_spread:
        why = (f"ratio not constant: spread {100 * m['spread']:.2f}% > "
               f"{100 * s.max_ratio_spread:g}%")
    elif m["err"] > s.ratio_tol:
        why = (f"ratio {ratio:.4f} is {100 * m['err']:.2f}% from {m['p']}/{m['q']}, "
               f"over {100 * s.ratio_tol:g}%")
    elif m["modulation"] < s.min_comodulation * max(m["spread"], 1e-12):
        why = (f"pitch change only {m['modulation'] / max(m['spread'], 1e-12):.1f}x "
               f"the ratio spread, need {s.min_comodulation:g}x")
    else:
        return Link("harmonic", m["a"], m["b"], True,
                    f"trace {m['b']} = {m['p']}/{m['q']} x trace {m['a']}: ratio "
                    f"{ratio:.4f} (spread {100 * m['spread']:.2f}%) held over "
                    f"{m['overlap_s']:.1f} s while the pitch changed "
                    f"{100 * m['modulation']:.1f}%", **kw)
    return Link("harmonic", m["a"], m["b"], False, why, **kw)


def _edge_fit(track, s, at_end):
    """Line through log f of the first or last ``join_fit_s`` of a track."""
    t, lf = track.times, np.log(track.freqs)
    sel = t >= t[-1] - s.join_fit_s if at_end else t <= t[0] + s.join_fit_s
    if sel.sum() < 3:
        return 0.0, float(lf[-1] if at_end else lf[0]), float(t[-1] if at_end else t[0])
    t0 = float(t[-1] if at_end else t[0])
    slope, level = np.polyfit(t[sel] - t0, lf[sel], 1)
    return float(slope), float(level), t0


def _continuation(a, b, s):
    """Can b continue a, which ends first? None if they are not in sequence."""
    gap = b.start - a.end
    if not (-s.max_join_overlap_s <= gap <= s.max_join_gap_s
            and b.start > a.start and b.end > a.end):
        return None
    sa, la, ta = _edge_fit(a, s, True)
    sb, lb, tb = _edge_fit(b, s, False)
    mid = (a.end + b.start) / 2
    mismatch = abs((la + sa * (mid - ta)) - (lb + sb * (mid - tb)))
    tol = s.join_tol + s.join_tol_per_s * max(gap, 0.0)
    kw = dict(gap_s=gap, mismatch=mismatch)
    slope_limit = s.join_slope_tol + s.join_slope_rel * max(abs(sa), abs(sb))
    if abs(sa - sb) > slope_limit:
        return Link("continuation", a.id, b.id, False,
                    f"slopes differ: {100 * sa:+.2f}%/s before the gap, "
                    f"{100 * sb:+.2f}%/s after (limit {100 * slope_limit:.2f}%/s); "
                    "a tone crossing another can look like a continuation", **kw)
    if mismatch > tol:
        return Link("continuation", a.id, b.id, False,
                    f"extrapolations miss by {100 * mismatch:.2f}% in the "
                    f"{gap:.2f} s gap, over {100 * tol:.2f}%", **kw)
    return Link("continuation", a.id, b.id, True,
                f"trace {b.id} continues trace {a.id}: extrapolations meet within "
                f"{100 * mismatch:.2f}% across a {gap:.2f} s gap", **kw)


# --- grouping ----------------------------------------------------------------

def group_traces(tracks, settings=None):
    """Group traces into candidate events.

    ``tracks`` is a list of :class:`TrackPoints` (see :func:`from_traces` and
    :func:`read_traces_csv`). Every trace ends up in exactly one group;
    ungrouped traces form groups of one.
    """
    s = settings or GroupSettings()
    by_id = {t.id: t for t in tracks}
    if len(by_id) != len(tracks):
        raise ValueError("trace IDs must be unique")
    hop = _hop(tracks)

    pairs, candidates, rejected = {}, [], []
    ordered = sorted(tracks, key=lambda t: t.start)
    for i, a in enumerate(ordered):
        for b in ordered[i + 1:]:
            if b.start > a.end:
                link = _continuation(a, b, s)
                if link is not None:
                    (candidates if link.accepted else rejected).append(link)
                continue
            m = _pair(a, b, hop, s)
            if m is not None:
                pairs[frozenset((a.id, b.id))] = m
                link = _harmonic_link(m, s)
                (candidates if link.accepted else rejected).append(link)
            if b.start >= a.end - s.max_join_overlap_s:  # barely overlapping
                link = _continuation(a, b, s)
                if link is not None:
                    (candidates if link.accepted else rejected).append(link)

    def strength(link):
        if link.kind == "harmonic":
            return (0, -link.modulation / max(link.ratio_spread, 1e-6) * math.sqrt(link.overlap_s))
        return (1, link.mismatch / (s.join_tol + s.join_tol_per_s * max(link.gap_s, 0)))

    number = {t.id: Fraction(1) for t in tracks}     # harmonic number, relative
    members = {t.id: {t.id} for t in tracks}           # group key -> trace IDs
    key = {t.id: t.id for t in tracks}
    links = {t.id: [] for t in tracks}
    successor, predecessor = set(), set()

    def conflicts(ga, gb, scale):
        for x in members[ga]:
            for y in members[gb]:
                m = pairs.get(frozenset((x, y)))
                if m is None:
                    continue
                expected = number[y] * scale / number[x]
                measured = m["log_ratio"] if m["a"] == x else -m["log_ratio"]
                miss = abs(measured - math.log(expected))
                if miss > s.ratio_tol or m["spread"] > 2 * s.max_ratio_spread:
                    return (f"conflicts with traces {x} and {y}: measured ratio "
                            f"{math.exp(measured):.4f}, the merge needs {expected}")
        return None

    for link in sorted(candidates, key=strength):
        if link.kind == "continuation":
            if link.a in successor or link.b in predecessor:
                link.accepted, link.reason = False, (
                    "another continuation was closer: " + link.reason)
                rejected.append(link)
                continue
            ratio = Fraction(1)
        else:
            ratio = Fraction(link.p, link.q)
        ga, gb = key[link.a], key[link.b]
        if ga == gb:
            if number[link.b] / number[link.a] == ratio:
                links[ga].append(link)
            else:
                link.accepted = False
                link.reason = (f"inside one group the numbers give "
                               f"{number[link.b] / number[link.a]}, not {ratio}: " + link.reason)
                rejected.append(link)
            continue
        scale = number[link.a] * ratio / number[link.b]
        why = conflicts(ga, gb, scale)
        if why is None:
            proposed = [number[x] for x in members[ga]] + [number[y] * scale for y in members[gb]]
            lcm = math.lcm(*(f.denominator for f in proposed))
            gcd = math.gcd(*(int(f * lcm) for f in proposed))
            if max(int(f * lcm) for f in proposed) // gcd > s.max_harmonic:
                why = f"harmonic numbers would exceed {s.max_harmonic}"
        if why is not None:
            link.accepted, link.reason = False, why + "; link was: " + link.reason
            rejected.append(link)
            continue
        for y in members[gb]:
            number[y] *= scale
            key[y] = ga
        members[ga] |= members.pop(gb)
        links[ga] += links.pop(gb) + [link]
        if link.kind == "continuation":
            successor.add(link.a)
            predecessor.add(link.b)

    groups = []
    for ga in sorted(members, key=lambda g: min(by_id[t].start for t in members[g])):
        ids = members[ga]
        lcm = math.lcm(*(number[t].denominator for t in ids))
        ints = {t: int(number[t] * lcm) for t in ids}
        gcd = math.gcd(*ints.values())
        g = Group(len(groups), {t: v // gcd for t, v in ints.items()}, links[ga])
        _fundamental(g, by_id)
        g.reasons = [k.reason for k in g.links] or [
            "no harmonic or continuation link to any other trace"]
        if g.missing_fundamental:
            g.reasons.append("no member is harmonic 1: the fundamental is missing "
                             "or the numbering is a multiple of the true one")
        groups.append(g)
    return Grouping(groups, rejected, s, by_id)


def _fundamental(group, by_id):
    """f0(t) from all members, each divided by its harmonic number.

    A partial n has n times the frequency but about the same error in Hz, so its
    estimate of f0 is n times better: weights n^2.
    """
    keys, f, w, snr = [], [], [], []
    for tid, n in group.harmonics.items():
        t = by_id[tid]
        keys.append(_keys(t.times))
        f.append(t.freqs / n)
        w.append(np.full(t.times.size, float(n * n)))
        snr.append(t.snr_db)
    keys, f, w, snr = map(np.concatenate, (keys, f, w, snr))
    uniq, inv = np.unique(keys, return_inverse=True)
    total = np.bincount(inv, w)
    group.times = uniq / 1000.0
    group.f0 = np.bincount(inv, w * f) / total
    group.snr_db = np.bincount(inv, w * snr) / total


def main(argv=None):
    """``python -m sonictrace.grouping traces.csv [--out groups.json]``"""
    import argparse

    p = argparse.ArgumentParser(prog="python -m sonictrace.grouping",
                                description="Group detector traces into candidate events.")
    p.add_argument("traces_csv")
    p.add_argument("--out", help="write groups.json here")
    args = p.parse_args(argv)
    result = group_traces(read_traces_csv(args.traces_csv))
    data = result.to_dict()
    if args.out:
        with open(args.out, "w") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
    for g in data["groups"]:
        nums = ", ".join(f"#{k}:{v}" for k, v in g["harmonics"].items())
        print(f"group {g['id']}: {g['shape']:<10} {g['start_s']:8.1f}-{g['end_s']:.1f} s"
              f"  traces {nums}")
        for r in g["reasons"]:
            print(f"    {r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
