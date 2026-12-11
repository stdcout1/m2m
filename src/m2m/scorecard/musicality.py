"""The scorecard's musicality family: does the chart follow the music, and is it consistent
(docs/tracks/H/scorecard.md, family 5; report docs/tracks/H/musicality.md).

**The mix's level** (measured on the canonical audio alone, loaded once per song). The mono
mixdown is K-weighted (ITU-R BS.1770-4: a high shelf and a high pass; coefficients derived per
sample rate as libebur128 does, MIT, which reproduce the standard's 48 kHz table) and its mean
power taken in 10 ms blocks. From those:
- *momentary loudness* at each block: BS.1770's 400 ms window, here from 100 ms before the
  block to 300 ms after it, so a note's value covers the sound it starts;
- *integrated loudness*: BS.1770's gated loudness of the whole audio (400 ms blocks, 75 %
  overlap, absolute gate -70 LUFS, relative gate -10 LU);
- *loud*: momentary loudness above its median over the audio (the plan's "above its median
  level");
- *near silent*: momentary loudness more than `SILENCE_LU` (30 LU) under the integrated
  loudness, or under the absolute gate. EBU Tech 3342 already treats material 20 LU under the
  programme's loudness as outside its loudness range; 30 LU is 10 LU further, so a quiet
  passage that is still music (a soft intro, a breakdown) is not counted, while gaps, fades
  and room tone are. The human charts' notes set it (docs/tracks/H/musicality.md, "Near
  silent"): almost none of their notes fall under it.

**Keys.**
- `coverage_gap_s` (I, down): the most loud time inside one stretch with no note, in seconds.
  A note covers its start, a hold its whole length; stretches run from the audio's start to the
  first note, between notes, and from the last note to the audio's end. Loud time inside a
  stretch, not the stretch's length, so a long gap over a quiet bridge costs nothing.
- `notes_in_silence` (I, down): the share of notes whose momentary loudness is near silent.
- `loudness_corr` (I, up): Spearman correlation, over windows, of onsets per second (notes
  within 20 ms are one onset, m2m.closeness) with the mix's loudness (mean K-weighted power).
  Windows are our tempo map's bars where the song has one, else 2 s windows; ours and the human
  charts of a song use the same windows. ChartGenEval's density-energy response (MIT,
  JacobLinCool/ChartGenEval@6863285, `metrics/coupling.py`: at least 8 windows, and None when
  the loudness's p90-p10 range is under 5 % of its median), with loudness in place of mel
  power. A chart whose onset rate never changes gets 0 (it follows nothing), where
  ChartGenEval returns NaN.
- `loop_rate` (B, band): ChartGenEval's 4-gram repetition rate, (M-U)/M over the M 4-grams
  of a token stream with U distinct ones (`metrics/common.py`, `compute_chart_features`,
  `repeat_4gram_rate`). Tokens are the onsets' inter-onset intervals in beats, binned as
  ChartGenEval's `snap_ioi_bin` (its 13 bins, 18 % relative tolerance, the first token
  "start"). Its tokens also carry Taiko's colour and size; ours do not, since our whole-song
  tiers have one lane and no chords. Beats are grid beats on our tempo map where the song has
  one (ours and the human charts alike: "Beats on our grid" below; measured times would jitter
  past the bins' tolerance), else the chart's own beats (StepMania, BMS); None without either.
- `repeat_consistency` (S, up, guarded): stage 6's `metrics.repeat_consistency` (sections of
  one repeat cluster of our analysis charted alike). It rises when a chart loops one bar, so
  it is reported only beside `loop_rate`: `GUARDS` names the rule the runner applies (flagged
  where loop_rate is above the human band's 90th percentile). The same guard holds for
  `loop_rate`'s own band score, which a loop raises (our charts sit under the human band), and
  for `close_repeat_agreement`.
- `close_repeat_agreement` (H, up): over the pairs of sections in one repeat cluster of our
  analysis, compared over their common length, 1 - |J_ours - J_human|, where J is the pair's
  repeat_consistency for one chart. Ours repeats where the human's does, and varies where
  theirs varies; a loop that repeats where the human varies loses.
- `pacing_corr` (S, up), `downbeat_coverage` (S, band), `layer_purity` (I, band):
  m2m.chartmetrics, called on a chart document built from the Notes (`_doc`).
- `supported_notes` (I, check), `subset_consistency` (I, check): stage 6's invariant checks,
  1 when they hold (supported share at least 0.8, stage 6's warning line; every easier tier's
  notes in the next harder tier), with the shares beside them (`*_share`, info).

**Beats on our grid.** The chartmetrics keys need each note's beat on our tempo map. Our notes
keep their own exact beats. Notes without one (a human chart's, or ones a corruption moved)
first lose their median residual against our quarter-beat grid (a charter's constant offset:
13.6 ms on one StepMania song, past the lattice's 12 ms tolerance), then take the beat the
lattice would snap them to (`lattice.Snapper`: the coarsest allowed divisor within tau, 12 ms),
or their exact off-grid beat when none fits. This is for scoring only: no chart is written,
and no time moves.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from scipy.signal import lfilter
from scipy.stats import spearmanr

from m2m import chartmetrics, closeness, metrics
from m2m.scorecard import core
from m2m.scorecard.core import Notes, Song
from m2m.timebase import BarGrid, TempoMap, fraction_to_beat

FAMILY = "musicality"
VERSION = "0.1.0"

HOP_S = 0.01  # level blocks
MOMENTARY_BEFORE_S, MOMENTARY_AFTER_S = 0.1, 0.3  # BS.1770's 400 ms momentary window
ABS_GATE_LUFS = -70.0  # BS.1770-4's absolute gate
REL_GATE_LU = 10.0  # BS.1770-4's relative gate
SILENCE_LU = 30.0  # near silent: this far under the integrated loudness
WINDOW_S = 2.0  # loudness_corr's windows where the song has no tempo map
MIN_WINDOWS = 8  # ChartGenEval's density_energy_response
MIN_DYNRANGE = 0.05  # ChartGenEval's MIN_ENERGY_DYNRANGE
SUPPORTED_MIN = 0.8  # stage 6's warning line for supported_notes

# ChartGenEval's IOI_BEAT_BINS and tolerance (metrics/common.py, snap_ioi_bin), and its
# repeat_4gram_rate below: JacobLinCool/ChartGenEval@686328524b4f59080f3fd1a53e3c64063a5a8792,
# MIT License, Copyright (c) 2026 Jhen-Ke (Jacob) Lin.
IOI_BEAT_BINS = (1 / 12, 1 / 8, 1 / 6, 1 / 4, 1 / 3, 1 / 2, 2 / 3, 3 / 4, 1.0, 1.5, 2.0, 3.0, 4.0)
IOI_REL_TOL = 0.18

# Keys that a loop raises (docs/tracks/H/musicality.md, "Guards"), reported only beside
# `partner`: the runner flags `key` (keeps its value, never ranks on it) when our chart's
# `partner` is above the human band's `percentile` for the tier. loop_rate guards itself too:
# our charts sit under the human band, so a loop moves its band score up, toward the band.
GUARDS = {
    k: {"partner": "loop_rate", "percentile": 90.0}
    for k in ("repeat_consistency", "close_repeat_agreement", "loop_rate")
}

_LEVEL = "musicality.level"  # Song.extra cache keys
_SNAP = "musicality.snapper"


# ------------------------------------------------------------------------------------ #
# The mix's level
# ------------------------------------------------------------------------------------ #


def k_weighting(sample_rate: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """BS.1770's K-weighting as two biquads (b, a) for this rate: the high shelf (stage 1)
    and the RLB high pass (stage 2), designed as libebur128 does (bilinear transform with
    prewarping of the analog prototypes the standard's 48 kHz coefficients come from)."""
    f0, gain_db, q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    k = math.tan(math.pi * f0 / sample_rate)
    vh = 10.0 ** (gain_db / 20.0)
    vb = vh**0.4996667741545416
    a0 = 1.0 + k / q + k * k
    shelf = (
        np.array([vh + vb * k / q + k * k, 2.0 * (k * k - vh), vh - vb * k / q + k * k]) / a0,
        np.array([1.0, 2.0 * (k * k - 1.0) / a0, (1.0 - k / q + k * k) / a0]),
    )
    f0, q = 38.13547087602444, 0.5003270373238773
    k = math.tan(math.pi * f0 / sample_rate)
    a0 = 1.0 + k / q + k * k
    highpass = (
        np.array([1.0, -2.0, 1.0]),
        np.array([1.0, 2.0 * (k * k - 1.0) / a0, (1.0 - k / q + k * k) / a0]),
    )
    return [shelf, highpass]


def _lufs(power) -> np.ndarray:
    with np.errstate(divide="ignore"):
        return -0.691 + 10.0 * np.log10(np.asarray(power, dtype=np.float64))


@dataclass
class Level:
    sample_rate: int
    hop: int  # samples per block
    power: np.ndarray  # mean K-weighted power per block
    momentary: np.ndarray  # LUFS per block
    integrated: float  # LUFS, gated (-inf when nothing passes the absolute gate)
    median: float  # median momentary loudness
    loud: np.ndarray  # bool per block
    silent: np.ndarray  # bool per block

    def block(self, samples) -> np.ndarray:
        """Block index of each sample, clipped to the audio."""
        b = np.asarray(samples, dtype=np.int64) // self.hop
        return np.clip(b, 0, len(self.power) - 1)


def level_of(mono: np.ndarray, sample_rate: int) -> Level:
    """The level curves of one mono signal (module docstring)."""
    x = np.asarray(mono, dtype=np.float64)
    for b, a in k_weighting(sample_rate):
        x = lfilter(b, a, x)
    hop = int(round(HOP_S * sample_rate))
    n = max(1, -(-len(x) // hop))
    sq = np.zeros(n * hop)
    sq[: len(x)] = x * x
    counts = np.full(n, hop, dtype=np.float64)
    counts[-1] = len(x) - (n - 1) * hop or hop
    power = sq.reshape(n, hop).sum(axis=1) / counts
    # Momentary: mean block power over [k - before, k + after), clipped at the edges.
    before = int(round(MOMENTARY_BEFORE_S / HOP_S))
    after = int(round(MOMENTARY_AFTER_S / HOP_S))
    c = np.concatenate([[0.0], np.cumsum(power)])
    lo = np.clip(np.arange(n) - before, 0, n)
    hi = np.clip(np.arange(n) + after, 0, n)
    momentary = _lufs((c[hi] - c[lo]) / np.maximum(hi - lo, 1))
    # Integrated (BS.1770-4): 400 ms gating blocks every 100 ms.
    blk, step = before + after, before
    starts = np.arange(0, max(n - blk, 0) + 1, step)
    z = (c[np.minimum(starts + blk, n)] - c[starts]) / np.maximum(np.minimum(blk, n - starts), 1)
    lz = _lufs(z)
    absolute = z[lz > ABS_GATE_LUFS]
    if len(absolute):
        rel = float(_lufs(absolute.mean())) - REL_GATE_LU
        gated = z[lz > max(ABS_GATE_LUFS, rel)]
        integrated = float(_lufs(gated.mean()))
    else:
        integrated = -math.inf
    median = float(np.median(momentary))
    floor = max(ABS_GATE_LUFS, integrated - SILENCE_LU)
    return Level(
        sample_rate=sample_rate,
        hop=hop,
        power=power,
        momentary=momentary,
        integrated=integrated,
        median=median,
        loud=momentary > median,
        silent=momentary < floor,
    )


def level(song: Song) -> Level:
    """The song's level, computed once (cached in song.extra)."""
    lv = song.extra.get(_LEVEL)
    if lv is None:
        lv = song.extra[_LEVEL] = level_of(song.mono(), song.sample_rate)
    return lv


# ------------------------------------------------------------------------------------ #
# Helpers
# ------------------------------------------------------------------------------------ #


def _onsets(notes: Notes) -> np.ndarray:
    return closeness.onsets(notes.start, None, notes.sample_rate)[0]


def windows(song: Song) -> list[tuple[int, int]]:
    """loudness_corr's windows in samples: the full bars of our tempo map inside the audio, or
    consecutive 2 s windows when the song has no tempo map of ours."""
    if song.tempo_map:
        tm = TempoMap(song.tempo_map["anchors"])
        bars = BarGrid(song.tempo_map["time_signatures"])
        lines = bars.bar_lines(tm.beat_exact(0), tm.beat_exact(song.num_samples))
        s = [tm.grid_sample(b) for b in lines]
        return [(a, b) for a, b in zip(s, s[1:], strict=False) if a >= 0 and b <= song.num_samples]
    w = int(round(WINDOW_S * song.sample_rate))
    return [(k * w, (k + 1) * w) for k in range(song.num_samples // w)]


def snap_ioi_bin(ioi_beats: float) -> str:
    """ChartGenEval's IOI bin label for an inter-onset interval in beats."""
    if not np.isfinite(ioi_beats) or ioi_beats <= 0:
        return "bad"
    rel = [abs(ioi_beats - b) / b for b in IOI_BEAT_BINS]
    j = int(np.argmin(rel))
    if rel[j] <= IOI_REL_TOL:
        return f"b{j:02d}"
    if ioi_beats < IOI_BEAT_BINS[0]:
        return "short"
    if ioi_beats > IOI_BEAT_BINS[-1]:
        return "long"
    return "off"


def _onset_beats(notes: Notes, song: Song) -> list[Fraction] | None:
    """Each onset's beat (the first note of the onset's): on our grid where the song has our
    tempo map (`grid_beats`: ours their own, others snapped), else on the chart's own grid;
    None without either. Grid beats, not measured times: a measured time sits up to tau (12 ms)
    off its grid position, which at 200 BPM moves a 1/4-beat interval past the bins' 18 %."""
    if song.tempo_map:
        beats = grid_beats(notes, song)
    elif notes.beat is not None:
        beats = notes.beat
    else:
        return None
    first: dict[int, Fraction | None] = {}
    for s, b in zip(notes.start.tolist(), beats, strict=True):
        first.setdefault(s, b)
    out = [first.get(int(s)) for s in _onsets(notes)]
    return None if any(b is None for b in out) else out


def ioi_tokens(notes: Notes, song: Song) -> list[str] | None:
    beats = _onset_beats(notes, song)
    if beats is None:
        return None
    return ["start"] + [snap_ioi_bin(float(b - a)) for a, b in zip(beats, beats[1:], strict=False)]


def repeat_4gram_rate(tokens: list[str]) -> float | None:
    """(M - U) / M over the M 4-grams with U distinct (ChartGenEval's repeat_4gram_rate)."""
    if len(tokens) < 4:
        return None
    grams = [tuple(tokens[i : i + 4]) for i in range(len(tokens) - 3)]
    repeated = sum(c - 1 for c in Counter(grams).values() if c > 1)
    return repeated / len(grams)


def _snapper(song: Song):
    from m2m import lattice

    sn = song.extra.get(_SNAP)
    if sn is None:
        sn = song.extra[_SNAP] = lattice.Snapper(
            song.tempo_map, song.sample_rate, lattice.settings(None), song.num_samples
        )
    return sn


def grid_offset(samples: list[int], song: Song) -> int:
    """The median residual (samples) of these notes against our quarter-beat grid: a chart's
    constant offset from our grid (a charter's, up to 14 ms on the StepMania set)."""
    if not samples:
        return 0
    tm = _snapper(song).tm
    return int(np.median([tm.snap(int(s), 4)[1] for s in samples]))


def grid_beats(notes: Notes, song: Song) -> list[Fraction]:
    """Each note's beat on our tempo map: its own where it is ours and has one; else, with a
    human chart's constant offset from our grid (`grid_offset`) taken out, the lattice's snap
    (the coarsest allowed divisor within tau), or the exact off-grid beat where none fits.
    For scoring only: the notes' times are not changed."""
    sn = _snapper(song)
    own = notes.beat if notes.source == "ours" and notes.beat is not None else None
    starts = notes.start.tolist()
    free = [i for i in range(len(starts)) if own is None or own[i] is None]
    # Ours are measured against our grid: no constant offset to take out.
    shift = 0 if notes.source == "ours" else grid_offset([starts[i] for i in free], song)
    out: list[Fraction | None] = list(own) if own is not None else [None] * len(starts)
    for i in free:
        s = int(starts[i]) - shift
        fits = sn.fits(s)
        out[i] = fits[min(fits)][0] if fits else sn.tm.beat_exact(s)
    return out


def _doc(notes: Notes, song: Song, beats: list[Fraction] | None = None) -> tuple[dict, dict]:
    """(chart, events by id): a chart document's pieces for m2m.chartmetrics and stage 6's
    metrics. Event ids are note indices; stems are the notes' parts ("?" where unknown)."""
    beats = grid_beats(notes, song) if beats is None else beats
    parts = notes.part or [None] * len(notes)
    by_id = {
        f"n{i}": {"beat": fraction_to_beat(b), "sample": int(s), "stem": p or "?"}
        for i, (b, s, p) in enumerate(zip(beats, notes.start.tolist(), parts, strict=True))
    }
    chart = {"id": notes.id, "time_basis": "measured", "notes": [{"event": k} for k in by_id]}
    return chart, by_id


def _window_power(song: Song) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(window starts, ends, mean K-weighted power) of loudness_corr's windows, once per song."""
    key = "musicality.windows"
    if key not in song.extra:
        lv = level(song)
        w = windows(song)
        a = np.array([x for x, _ in w], dtype=np.int64)
        b = np.array([y for _, y in w], dtype=np.int64)
        c = np.concatenate([[0.0], np.cumsum(lv.power)])
        ka = np.clip(-(-a // lv.hop), 0, len(lv.power))
        kb = np.clip(-(-b // lv.hop), 0, len(lv.power))
        p = (c[kb] - c[ka]) / np.maximum(kb - ka, 1)
        song.extra[key] = (a, b, p)
    return song.extra[key]


def _cluster_pairs(sections: list[dict] | None) -> list[tuple[Fraction, Fraction, Fraction]]:
    """(start i, start j, common length) in beats for every pair of sections in one repeat
    cluster of our analysis."""
    from m2m.timebase import beat_to_fraction

    by: dict[str, list[tuple[Fraction, Fraction]]] = {}
    for s in sections or []:
        if s.get("repeat_cluster"):
            a, z = beat_to_fraction(s["start_beat"]), beat_to_fraction(s["end_beat"])
            by.setdefault(s["repeat_cluster"], []).append((a, z - a))
    out = []
    for spans in by.values():
        for i in range(len(spans)):
            for j in range(i + 1, len(spans)):
                length = min(spans[i][1], spans[j][1])
                if length > 0:
                    out.append((spans[i][0], spans[j][0], length))
    return out


def _events(song: Song) -> list[dict] | None:
    """Our chart document's events, where the runner put them on the Song (`extra["events"]`
    or `extra["chart_doc"]`): proposed for core.song in docs/tracks/H/musicality.md."""
    ev = song.extra.get("events")
    if ev is None and song.extra.get("chart_doc") is not None:
        ev = song.extra["chart_doc"]["events"]
    return ev


def _support_threshold(song: Song, chart_id: str) -> float:
    doc = song.extra.get("chart_doc")
    for c in (doc or {}).get("charts", []):
        if c["id"] == chart_id:
            return float(c.get("stats", {}).get("support_threshold", 0.5))
    return 0.5


def flagged(key: str, partner_value: float | None, partner_band: tuple | None) -> bool | None:
    """GUARDS' rule: True when `key`'s partner (loop_rate) is above the human band's upper edge
    (its 90th percentile, core.band) for the tier; None when either is missing, or the key has
    no guard."""
    g = GUARDS.get(key)
    if g is None or partner_value is None or partner_band is None:
        return None
    return bool(partner_value > partner_band[1])


# ------------------------------------------------------------------------------------ #
# The scores
# ------------------------------------------------------------------------------------ #


@core.metric(
    FAMILY,
    "chart",
    {
        "coverage_gap_s": (
            "down",
            "I",
            True,
            "the most loud time (s) inside one stretch with no note",
        ),
        "notes_in_silence": (
            "down",
            "I",
            True,
            f"share of notes where the mix is near silent ({SILENCE_LU:g} LU under its loudness)",
        ),
    },
    needs=("audio",),
    corruption="drop, into_silence",
)
def coverage(notes: Notes, song: Song) -> dict:
    lv = level(song)
    n = song.num_samples
    loud = np.concatenate([[0], np.cumsum(lv.loud)])
    nb = len(lv.loud)
    if len(notes) == 0:
        return {"coverage_gap_s": float(loud[-1] * HOP_S), "notes_in_silence": None}
    s = np.asarray(notes.start, dtype=np.int64)
    e = np.maximum(np.asarray(notes.end, dtype=np.int64), s)
    order = np.argsort(s, kind="stable")
    s, e = s[order], e[order]
    gap_a = np.clip(np.concatenate([[0], np.maximum.accumulate(e)]), 0, n)
    gap_b = np.clip(np.concatenate([s, [n]]), 0, n)
    ka = np.clip(-(-gap_a // lv.hop), 0, nb)
    kb = np.clip(-(-gap_b // lv.hop), 0, nb)
    loud_blocks = np.where(kb > ka, loud[kb] - loud[ka], 0)
    return {
        "coverage_gap_s": float(loud_blocks.max() * HOP_S),
        "notes_in_silence": float(lv.silent[lv.block(notes.start)].mean()),
    }


@core.metric(
    FAMILY,
    "chart",
    {
        "loudness_corr": (
            "up",
            "I",
            False,
            "Spearman of onsets per second with the mix's loudness, per bar (or 2 s window)",
        )
    },
    needs=("audio",),
    corruption="reverse_density, loop_bar",
)
def loudness(notes: Notes, song: Song) -> dict:
    a, b, p = _window_power(song)
    if len(a) < MIN_WINDOWS or len(notes) == 0:
        return {"loudness_corr": None}
    med = float(np.median(p))
    if med <= 0 or (np.percentile(p, 90) - np.percentile(p, 10)) / med < MIN_DYNRANGE:
        return {"loudness_corr": None}
    on = _onsets(notes)
    dens = (np.searchsorted(on, b) - np.searchsorted(on, a)) / ((b - a) / song.sample_rate)
    if np.all(dens == dens[0]):
        return {"loudness_corr": 0.0}
    return {"loudness_corr": float(spearmanr(dens, p).statistic)}


@core.metric(
    FAMILY,
    "chart",
    {
        "loop_rate": (
            "band",
            "B",
            False,
            "ChartGenEval's 4-gram repetition rate of inter-onset intervals in beats; "
            "above the human band's 90th percentile: a loop (GUARDS)",
        )
    },
    corruption="loop_bar",
)
def loops(notes: Notes, song: Song) -> dict:
    tokens = ioi_tokens(notes, song)
    return {"loop_rate": None if tokens is None else repeat_4gram_rate(tokens)}


@core.metric(
    FAMILY,
    "chart",
    {
        "repeat_consistency": (
            "up",
            "S",
            False,
            "sections of one repeat cluster of ours charted alike; rises under a loop: "
            "flagged where loop_rate is above the human band (GUARDS)",
        ),
        "pacing_corr": ("up", "S", False, "Spearman over our sections: intensity vs notes/s"),
        "downbeat_coverage": ("band", "S", False, "share of our bar lines that carry a note"),
        # info, not band: no human chart carries a stem per note (the sub-agent's report).
        "layer_purity": ("info", "I", False, "share of each 4-bar phrase's notes on its stem"),
    },
    needs=("tempo_map", "sections"),
    corruption="drop, loop_bar, reverse_density",
)
def our_grid(notes: Notes, song: Song) -> dict:
    if len(notes) == 0:
        return dict.fromkeys(
            ("repeat_consistency", "pacing_corr", "downbeat_coverage", "layer_purity")
        )
    chart, by_id = _doc(notes, song)
    tm = song.tempo_map
    has_parts = notes.part is not None and any(p is not None for p in notes.part)
    return {
        "repeat_consistency": metrics.repeat_consistency(chart, by_id, song.sections),
        "pacing_corr": chartmetrics.pacing_corr(chart, by_id, song.sections, tm, song.sample_rate),
        "downbeat_coverage": chartmetrics.downbeat_coverage(chart, by_id, tm),
        "layer_purity": chartmetrics.layer_purity(chart, by_id, tm) if has_parts else None,
    }


@core.metric(
    FAMILY,
    "chart",
    {
        "supported_notes": (
            "check",
            "I",
            False,
            f"1 when at least {SUPPORTED_MIN:g} of the notes' events are above the selector's "
            "support threshold (stage 6's warning line)",
        ),
        "supported_notes_share": ("info", "I", False, "the share itself"),
    },
    corruption="double, into_silence",
)
def supported(notes: Notes, song: Song) -> dict:
    events = _events(song)
    if notes.source != "ours" or events is None or len(notes) == 0:
        return {"supported_notes": None, "supported_notes_share": None}
    conf: dict[tuple[int, str | None], float] = {}
    for ev in events:
        k = (int(ev["sample"]), ev.get("stem"))
        conf[k] = max(conf.get(k, 0.0), float(ev.get("confidence", 0.0)))
    parts = notes.part or [None] * len(notes)
    by_id = {
        f"n{i}": {"confidence": conf.get((int(s), p), 0.0)}
        for i, (s, p) in enumerate(zip(notes.start.tolist(), parts, strict=True))
    }
    chart = {"notes": [{"event": k} for k in by_id]}
    share = metrics.supported_notes(chart, by_id, _support_threshold(song, notes.id))
    return {
        "supported_notes": None if share is None else float(share >= SUPPORTED_MIN),
        "supported_notes_share": share,
    }


@core.metric(
    FAMILY,
    "ladder",
    {
        "subset_consistency": (
            "check",
            "I",
            False,
            "1 when every easier tier's notes are all in the next harder tier",
        ),
        "subset_consistency_share": ("info", "I", False, "the lowest share over tier pairs"),
    },
    corruption="swap_tiers",
)
def subset(tiers: dict[str, Notes], humans: list[Notes], song: Song) -> dict:
    present = [t for t in core.TIERS if t in tiers and len(tiers[t])]

    def chart(n: Notes) -> dict:
        parts = n.part or [None] * len(n)
        return {
            "notes": [{"event": f"{s}:{p}"} for s, p in zip(n.start.tolist(), parts, strict=True)]
        }

    shares = [
        metrics.subset_consistency(chart(tiers[a]), chart(tiers[b]))
        for a, b in zip(present, present[1:], strict=False)
    ]
    shares = [x for x in shares if x is not None]
    if not shares:
        return {"subset_consistency": None, "subset_consistency_share": None}
    low = float(min(shares))
    return {"subset_consistency": float(low == 1.0), "subset_consistency_share": low}


@core.metric(
    FAMILY,
    "pair",
    {
        "close_repeat_agreement": (
            "up",
            "H",
            False,
            "over section pairs of one repeat cluster of ours: 1 - |J_ours - J_human|; "
            "flagged where loop_rate is above the human band (GUARDS)",
        )
    },
    needs=("tempo_map", "sections"),
    corruption="drop, loop_bar",
)
def repeat_agreement(ours: Notes, human: Notes, song: Song) -> dict:
    pairs = _cluster_pairs(song.sections)
    if not pairs or not len(ours) or not len(human):
        return {"close_repeat_agreement": None}
    co, bo = _doc(ours, song)
    ch, bh = _doc(human, song)
    scores = []
    for si, sj, length in pairs:
        secs = [
            {
                "start_beat": fraction_to_beat(s),
                "end_beat": fraction_to_beat(s + length),
                "repeat_cluster": "pair",
            }
            for s in (si, sj)
        ]
        jo = metrics.repeat_consistency(co, bo, secs)
        jh = metrics.repeat_consistency(ch, bh, secs)
        if jo is not None and jh is not None:
            scores.append(1.0 - abs(jo - jh))
    return {"close_repeat_agreement": float(np.mean(scores)) if scores else None}
