"""Synthetic scenes with known source identities, for testing trace grouping.

Each source knows the frequency of each of its harmonics at every moment, so a
detected trace can be traced back to the source that made it.

Fly-bys use the emission-time physics already in the project: straight passes
come from :mod:`sonictrace.synthetic` (travel time only, no Doppler formula) and
curved, braking or descending ones from :mod:`sonictrace.physics`. Machines are
sources at rest whose shaft rate changes; their harmonics move together in the
same proportion, exactly like an aircraft's.
"""

from dataclasses import dataclass, field

import numpy as np

from . import physics
from .grouping import TrackPoints
from .synthetic import emission_time, received_frequency


@dataclass
class FlyBy:
    """Straight, level, constant-speed pass (``synthetic`` module)."""

    f0: float
    speed: float
    distance: float
    t_cpa: float
    harmonics: tuple = (1.0,)
    level: float = 1.0
    kind: str = field(default="flyby", init=False)

    def frequency(self, t, n=1):
        return n * received_frequency(t, self.f0, self.speed, self.distance, self.t_cpa)

    def envelope(self, t):
        te = emission_time(t, self.speed, self.distance, self.t_cpa)
        return self.level * self.distance / np.hypot(self.distance, self.speed * (te - self.t_cpa))

    def render(self, t):
        te = emission_time(t, self.speed, self.distance, self.t_cpa)
        tone = sum(a * np.sin(2 * np.pi * self.f0 * n * te)
                   for n, a in enumerate(self.harmonics, start=1) if a)
        return tone * self.envelope(t)


@dataclass
class PathFlyBy:
    """Any subsonic path from :mod:`sonictrace.physics` (e.g. braking descent).

    Loudness falls as 1/distance at emission, scaled to ``level`` at the closest
    approach.
    """

    path: physics.Trajectory
    observer: tuple
    f0: float
    harmonics: tuple = (1.0,)
    level: float = 1.0
    kind: str = field(default="flyby", init=False)

    def __post_init__(self):
        self._closest = physics.closest_approach(self.path, self.observer).distance
        self._cache = None

    def _heard(self, t):
        t = np.asarray(t, float)
        if self._cache is None or self._cache[0].shape != t.shape or not np.array_equal(self._cache[0], t):
            self._cache = (t.copy(), physics.heard(self.path, self.observer, t, self.f0))
        return self._cache[1]

    def frequency(self, t, n=1):
        return n * self._heard(t).frequency

    def envelope(self, t):
        h = self._heard(t)
        return np.nan_to_num(self.level * self._closest / h.distance)

    def render(self, t):
        # Emission time is smooth, so solve it every 10 ms and interpolate.
        t = np.asarray(t, float)
        coarse = np.arange(t[0], t[-1] + 0.02, 0.01)
        h = physics.heard(self.path, self.observer, coarse, self.f0)
        ok = np.isfinite(h.t_emit)
        te = np.interp(t, coarse[ok], h.t_emit[ok], left=np.nan, right=np.nan)
        amp = np.interp(t, coarse[ok], self.level * self._closest / h.distance[ok], left=0, right=0)
        tone = sum(a * np.sin(2 * np.pi * self.f0 * n * te)
                   for n, a in enumerate(self.harmonics, start=1) if a)
        return np.nan_to_num(tone * amp)


@dataclass
class Machine:
    """A source at rest whose rate follows ``rate(t)`` (Hz, fundamental).

    ``loudness(t)`` scales the amplitude, e.g. louder at higher speed or a peak
    when the run-down passes a structural resonance. ``on`` limits when it runs.
    """

    rate: callable
    harmonics: tuple = (1.0,)
    loudness: callable = None
    on: tuple = (-np.inf, np.inf)
    level: float = 1.0
    kind: str = field(default="machine", init=False)

    def frequency(self, t, n=1):
        return n * np.asarray(self.rate(np.asarray(t, float)), float)

    def envelope(self, t):
        t = np.asarray(t, float)
        amp = np.full(t.shape, self.level)
        if self.loudness is not None:
            amp = amp * self.loudness(t)
        return np.where((t >= self.on[0]) & (t <= self.on[1]), amp, 0.0)

    def render(self, t):
        t = np.asarray(t, float)
        dt = t[1] - t[0]
        phase = 2 * np.pi * np.cumsum(self.rate(t)) * dt
        tone = sum(a * np.sin(n * phase) for n, a in enumerate(self.harmonics, start=1) if a)
        return tone * self.envelope(t)


def steady(freq, harmonics=(1.0,), level=1.0):
    """A constant tone, such as mains hum (kind "steady")."""
    m = Machine(lambda t: np.full(np.shape(t), float(freq)), harmonics, level=level)
    m.kind = "steady"
    return m


def linear_rundown(f_start, f_end, t0, t1, **kw):
    """Rate held at f_start, falling linearly to f_end between t0 and t1."""
    return Machine(lambda t: np.interp(t, [t0, t1], [f_start, f_end]), **kw)


def exponential_rundown(f_start, f_end, t0, tau, **kw):
    """Coasting after power is cut: exponential approach to f_end from t0."""
    def rate(t):
        return f_end + (f_start - f_end) * np.exp(-np.clip(t - t0, 0, None) / tau)
    return Machine(rate, **kw)


def smooth_rundown(f_start, f_end, t_mid, width, **kw):
    """Throttling back along a tanh curve centred on t_mid."""
    def rate(t):
        return f_end + (f_start - f_end) * 0.5 * (1 - np.tanh((t - t_mid) / width))
    return Machine(rate, **kw)


@dataclass
class Gated:
    """Another source, silent during ``gaps`` [(start, end), ...]: fragments it."""

    source: object
    gaps: tuple = ()

    @property
    def kind(self):
        return self.source.kind

    @property
    def harmonics(self):
        return self.source.harmonics

    def frequency(self, t, n=1):
        return self.source.frequency(t, n)

    def _open(self, t):
        t = np.asarray(t, float)
        shut = np.zeros(t.shape, bool)
        for a, b in self.gaps:
            shut |= (t >= a) & (t <= b)
        return ~shut

    def envelope(self, t):
        return self.source.envelope(t) * self._open(t)

    def render(self, t):
        return self.source.render(t) * self._open(t)


def render(sources, seconds, rate=2000, cn0_dbhz=20.0, seed=0):
    """Sum of sources plus white noise; C/N0 is relative to a unit tone."""
    from .synthetic import noise_sigma

    t = np.arange(int(seconds * rate)) / rate
    x = sum(s.render(t) for s in sources)
    x = x + np.random.default_rng(seed).normal(0, noise_sigma(rate, cn0_dbhz), t.size)
    return t, x


def ideal_tracks(segments, hop=0.25, noise_hz=0.1, seed=0, sources=None):
    """Traces as a perfect detector would give them, plus frequency noise.

    SNR is 20 dB for a unit tone, following the source's loudness, with 0.5 dB
    of noise.

    ``segments`` is a list of (source, harmonic, start_s, end_s). Each becomes
    one trace, numbered in order. Returns the traces and their true identities
    as {trace_id: (source index, harmonic)}. Sources are indexed by their
    position in ``sources`` if given, otherwise in order of first appearance.
    """
    rng = np.random.default_rng(seed)
    sources = list(sources) if sources is not None else []
    tracks, truth = [], {}
    for i, (src, n, a, b) in enumerate(segments):
        if not any(src is s for s in sources):
            sources.append(src)
        t = np.round(np.arange(np.ceil(a / hop) * hop, b + 1e-9, hop), 3)
        f = src.frequency(t, n) + rng.normal(0, noise_hz, t.size)
        amp = src.envelope(t) * (src.harmonics[n - 1] if n <= len(src.harmonics) else 1.0)
        snr = 20 + 20 * np.log10(np.maximum(amp, 1e-3)) + rng.normal(0, 0.5, t.size)
        tracks.append(TrackPoints(i, t, f, snr))
        truth[i] = (next(k for k, s in enumerate(sources) if s is src), n)
    return tracks, truth


def identify(tracks, sources, tol_hz=1.5, min_share=0.8):
    """Which source and harmonic made each trace, judged point by point.

    A point is credited to the audible (source, harmonic) whose true frequency is
    nearest, if within ``tol_hz``. A trace belongs to a source if at least
    ``min_share`` of its points are credited to it; otherwise it is "mixed"
    (credited to two or more sources, e.g. after a swap at a crossing) or
    "unmatched" (noise). Returns {trace_id: (source index, harmonic) | str}.

    With ``min_share`` at 0.6, traces that swapped sources part-way (60-64%
    one source) counted as pure, and grouping their genuine part with the
    other source was scored as a false merge; hence 0.8.
    """
    out = {}
    for tr in tracks:
        best = np.full(tr.times.size, np.inf)
        who = np.full(tr.times.size, -1)
        harm = np.zeros(tr.times.size, int)
        for k, s in enumerate(sources):
            audible = s.envelope(tr.times) > 0
            for n, amp in enumerate(s.harmonics, start=1):
                if not amp:
                    continue
                err = np.abs(tr.freqs - s.frequency(tr.times, n))
                err = np.where(audible & np.isfinite(err), err, np.inf)
                better = err < best
                best[better], who[better], harm[better] = err[better], k, n
        credited = best <= tol_hz
        ids, counts = np.unique(who[credited], return_counts=True)
        if ids.size and counts.max() >= min_share * tr.times.size:
            k = int(ids[counts.argmax()])
            sel = credited & (who == k)
            n = int(np.bincount(harm[sel]).argmax())
            out[tr.id] = (k, n)
        elif ids.size > 1:
            out[tr.id] = "mixed"
        else:
            out[tr.id] = "unmatched"
    return out


def score(grouping, identity, kinds=None, long_gap_s=6.0):
    """False merges and false splits against known sources.

    Only traces with a single known source count. Pairwise: a *false merge* is a
    pair from different sources in one group, a *false split* a pair from one
    source in different groups. Per event: groups holding more than one source,
    and sources spread over more than one group. ``kinds`` (source index ->
    label) lets splits of moving and steady sources be reported apart.
    Harmonic numbers are checked too: within a group, members from one source
    must have the ratio of their true harmonic numbers.

    A split source counts as ``split_across_long_gap`` when its pieces are
    separated in time by more than ``long_gap_s`` everywhere (the continuation
    limit), so no link could have joined them.
    """
    known = {t: v for t, v in identity.items() if isinstance(v, tuple)}
    gid = {t: grouping.group_of(t).id for t in known}
    ids = sorted(known)
    pairs = {"same_source_same_group": 0, "false_merge": 0, "false_split": 0,
             "different_source_apart": 0}
    wrong_numbers = 0
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            same_src = known[a][0] == known[b][0]
            same_grp = gid[a] == gid[b]
            key = ("same_source_same_group" if same_grp else "false_split") if same_src \
                else ("false_merge" if same_grp else "different_source_apart")
            pairs[key] += 1
            if same_src and same_grp:
                g = grouping.group_of(a)
                if g.harmonics[a] * known[b][1] != g.harmonics[b] * known[a][1]:
                    wrong_numbers += 1
    groups_sources = {}
    for t in ids:
        groups_sources.setdefault(gid[t], set()).add(known[t][0])
    source_groups = {}
    for t in ids:
        source_groups.setdefault(known[t][0], set()).add(gid[t])
    split_sources = [k for k, g in source_groups.items() if len(g) > 1]
    long_gap = 0
    for k in split_sources:
        spans = {}
        for t in ids:
            if known[t][0] == k:
                g = gid[t]
                tr_times = grouping.times_of(t)
                lo, hi = spans.get(g, (np.inf, -np.inf))
                spans[g] = (min(lo, tr_times[0]), max(hi, tr_times[-1]))
        ordered = sorted(spans.values())
        reach = ordered[0][1]
        apart = True
        for lo, hi in ordered[1:]:
            apart &= lo - reach > long_gap_s
            reach = max(reach, hi)
        long_gap += int(apart)
    return {
        "traces": len(identity),
        "traces_with_one_source": len(known),
        "mixed_traces": sum(v == "mixed" for v in identity.values()),
        "unmatched_traces": sum(v == "unmatched" for v in identity.values()),
        "pairs": pairs,
        "wrong_harmonic_ratio_pairs": wrong_numbers,
        "merged_groups": sum(len(v) > 1 for v in groups_sources.values()),
        "sources_seen": len(source_groups),
        "split_sources": len(split_sources),
        "split_across_long_gap": long_gap,
        "split_sources_by_kind": {
            label: sum(1 for k in split_sources if (kinds or {}).get(k, "source") == label)
            for label in sorted(set((kinds or {}).values()) or {"source"})},
    }
