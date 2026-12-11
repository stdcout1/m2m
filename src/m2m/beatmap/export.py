"""Canonical chart -> m2m-beatmap package (`m2m export`; docs/formats/m2m-beatmap.md).

The package, in one directory:

    manifest.json          the entry point: song, audio, every map with a summary, files
    song.json              tempo, timing points, beat and bar lines, sections, preview, energy
    maps/<map id>.json     one per map: full.<tier>, <part>.<tier>, drums.<piece>.<tier>
    audio.flac             the canonical audio (or audio.wav; or none)
    stems/<stem>.flac      optional: the separated stems the parts were charted from

Time. A note's time is the canonical sample its chart judges it at: `grid_sample(beat)` of
its event for `time_basis: grid`, the event's `sample` for `measured` (m2m.metrics.
note_samples). A hold ends at the grid time of its `end_beat` (the project's convention:
m2m.chartmetrics, m2m.audition). Each is converted once to integer milliseconds by round
half to even of the exact rational sample * 1000 / sample_rate, so |time_ms - exact| <= 0.5
ms; the exact `sample` and `beat` are written beside it. Nothing else is rounded.

Maps. Every canonical chart becomes one map; the whole-song charts are part `full`. Drum-piece
charts (a drums chart with a `piece`, proposed in docs/tracks/G/derivation-contract.diff) become
`drums.<piece>.<tier>`. Without them, and with `pieces`, each drum kit chart gives one map per
piece: the kit map's notes whose piece is that piece, on a single lane (a filter: the piece
maps of one tier partition its kit map); a piece gets maps when its hardest tier has at least
`min_piece_notes` notes. When the kit chart carries the selector's own piece charts
(`stats.pieces`, split_v1's `piece_charts`: the kit chart is made from them; track C, version
3), a piece map is that piece chart instead (`source.piece_chart`): every kit note is in its
piece's map, which may hold more.

Format 1.1 (docs/formats/m2m-beatmap.md, changelog):
- derived-from links: a canonical note's `from` ({chart, event}) becomes the map note's `from`
  ({map, event}), one way: a whole-song note names the instrument note it came from, a kit
  note its piece note. The exporter refuses a link it cannot resolve; it never makes one up;
- a suggested release window per hold (`release_window_ms`) and per part (`release`);
- pitch lines for a microphone (`pitch/vocals.json`): the vocal stem's F0 contour and phrases
  (m2m.vocal_pitch), when the package has a vocals part and the vocal stem is given;
- band slots (`band`): the parts several players can take at once, one map each.
"""

from __future__ import annotations

import json
import math
import shutil
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import split
from m2m.beatmap import EXPORTER, EXPORTER_VERSION, FORMAT, FORMAT_VERSION
from m2m.beatmap.checks import (
    DEFAULT_GAP_MS,
    DEFAULT_JOINT_MS,
    LinkError,
    check_links,
    check_map,
    map_stats,
)
from m2m.jsonio import read_json, rounded, sha256_bytes, sha256_file
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction

FULL = "full"  # part id of the whole-song maps (canonical charts without an instrument)
PIECES = tuple(split.DRUM_LANES)  # kick, snare, hihat, tom, cymbal: kit lane order
TOLERANCES_MS = (5, 10, 20, 50)

# Timing error of each part's notes against the truth, 95th percentile, from the benchmark
# (docs/DECISIONS.md): split parts end to end on Slakh, separated stems, detected tempo,
# expert ("Version 2: split beatmaps"); the whole-song maps from the default's Tier B drums
# (`modular_drums_guard_gate`, "Version 2: the layered kick"). Advisory: they set the
# suggested hit windows, nothing else. A part without truth takes the largest value.
TIMING_P95_MS = {
    "drums": 7.7,
    "bass": 25.7,
    "guitar": 29.5,
    "piano": 11.1,
    FULL: 14.29,
}
TIMING_P95_SOURCE = (
    "docs/DECISIONS.md: split parts end to end on tier_b_slakh_split (expert, separated, "
    "tempo detected); full from tier_b_egmd_mix drums (modular_drums_guard_gate)"
)
# Base hit windows (+- ms) for a perfectly timed chart, in the range of common rhythm games;
# each suggested window is the base plus the part's measured p95 error, rounded up.
BASE_WINDOWS_MS = {"perfect": 20, "great": 50, "good": 90, "miss": 135}
# Releases are judged loosely (the human, docs/DECISIONS.md "Version 2: the human's game
# design": "about 100 ms or a fraction of a beat"): the larger of RELEASE_BASE_MS and
# RELEASE_BEAT_FRACTION of the beat at the hold's end, plus the measured error of the hold's
# kind of end (END_ACCURACY's margin_ms).
RELEASE_BASE_MS = 100
RELEASE_BEAT_FRACTION = Fraction(1, 4)
# Track E's measured end accuracy, per kind of length (a hold's kind is its event's: _end_kind).
# End error = estimate minus true end, over lengths whose start pairs with a true sound's
# within 50 ms; the share within 5/10/20/50/100 ms and the signed median, as E reports them.
# margin_ms is what a release window adds for the chart's own end error: the measured 95th
# percentile, else the smallest of E's tolerances holding at least 95 % of the ends; None where
# none up to 100 ms does (no margin is added, and the manifest says the window does not cover
# the error). Only lengths from a measured backend have a kind: kick and 808 ends, Basic Pitch
# bass notes, and cymbal ring-outs (lattice.ring, off by default).
END_ACCURACY_SOURCE = (
    'docs/tracks/E.md, "Ends at a loose tolerance" (shared/results/E/ends/*__df41a8c.json, '
    "shared/results/E/ring/*__ba914ab.json)"
)


def _ends(set_: str, pairs: int, within: tuple, median: float, p95: float | None = None) -> dict:
    row = {
        "set": set_,
        "pairs": pairs,
        "end_within_ms": dict(zip(("5", "10", "20", "50", "100"), within, strict=True)),
        "end_err_signed_median_ms": median,
    }
    if p95 is not None:
        row["end_err_p95_ms"] = p95
    return row


END_ACCURACY: dict[str, dict] = {
    "kick": {
        "lengths": "a kick's length from the 808 it is one sound with (m2m.sustain 0.4.0)",
        "margin_ms": 4.7,
        "measured": [_ends("808 set", 225, (0.960, 0.978, 0.982, 0.982, 0.987), -1.3, 4.7)],
    },
    "808": {
        "lengths": "an 808 note on the bass stem (lattice.bass808)",
        "margin_ms": 5,
        "measured": [_ends("808 set", 207, (0.966, 0.981, 0.986, 0.986, 0.986), -1.4)],
    },
    "bass_note": {
        "lengths": "a Basic Pitch bass note (events.bp_attack)",
        "margin_ms": None,
        "measured": [
            _ends("Slakh test split", 3099, (0.053, 0.105, 0.191, 0.460, 0.726), 47.6),
            _ends("BabySlakh", 1703, (0.097, 0.173, 0.289, 0.544, 0.763), 35.2),
        ],
    },
    "cymbal": {
        "lengths": "a cymbal's ring-out on the drum stem (lattice.ring, off by default)",
        "margin_ms": None,
        "measured": [
            _ends("E-GMD, full pipeline", 845, (0.710, 0.757, 0.834, 0.908, 0.930), -0.7),
            _ends(
                "Slakh test split, full pipeline", 327, (0.272, 0.315, 0.465, 0.523, 0.578), -9.1
            ),
        ],
    },
}
# A hold whose end the selector set (a whole-song long note stopping at the next note), not
# its sound's end.
END_BY_SELECTOR = "selector"
# Parts several players cannot take beside the others: the whole song plays every stem's
# sounds, and `lead` follows the most salient pitched line of any stem.
NOT_BAND = (FULL, "lead")
# Pitch lines: the tracker's measured accuracy (scripts/g_pitch_eval.py; docs/tracks/G.md,
# "Vocals for a microphone") and suggested judging tolerances per tier. Advisory, like the hit
# windows: the game owns judgement.
# RWC-P: 30 excerpts, BS-RoFormer vocal stems against AIST's F0 of the lead vocal; voicing and
# overall accuracy with the shipped gate (vocal_pitch 0.2.0), the rest from the tracker
# comparison. Synthetic: six cases of singing with an exact F0, clean.
_RWC_REF = "RWC-P, 30 excerpts: BS-RoFormer vocal stems against AIST's F0 of the lead vocal"
PITCH_ACCURACY: dict[str, dict] = {
    "crepe": {
        "rwc_p": {
            "reference": _RWC_REF,
            "raw_pitch_accuracy": 0.875,
            "voicing_recall": 0.946,
            "voicing_false_alarm": 0.192,
            "overall_accuracy": 0.852,
            "cents_median_abs": 12.5,
            "cents_p95_abs_within_semitone": 46.3,
            "octave_errors": 0.011,
            "lag_vs_reference_ms": 0.0,
        },
        "synthetic": {
            "raw_pitch_accuracy": 0.831,
            "raw_chroma_accuracy": 0.887,
            "cents_median_abs": 10.6,
            "voicing_recall": 0.932,
            "voicing_false_alarm": 0.004,
        },
        "source": "docs/tracks/G.md, Vocals for a microphone",
    },
    "pyin": {
        "rwc_p": {
            "reference": _RWC_REF,
            "raw_pitch_accuracy": 0.837,
            "voicing_recall": 0.942,
            "voicing_false_alarm": 0.168,
            "overall_accuracy": 0.834,
            "cents_median_abs": 9.4,
            "cents_p95_abs_within_semitone": 55.8,
            "octave_errors": 0.012,
            "lag_vs_reference_ms": 8.0,
        },
        "synthetic": {
            "raw_pitch_accuracy": 0.789,
            "raw_chroma_accuracy": 0.909,
            "cents_median_abs": 5.3,
            "voicing_recall": 0.985,
            "voicing_false_alarm": 0.005,
        },
        "source": "docs/tracks/G.md, Vocals for a microphone",
    },
}
# Tolerances follow UltraStar Deluxe's ladder (+-2 semitones, +-1, the same semitone, after
# folding octaves) on a continuous scale; the slack and the full-marks share come from
# simulated singers on RWC-P (scripts/g_pitch_eval.py judge): at these settings a flawless lead
# singer reaches 85 % of a phrase's voiced frames on 94 to 96 % of phrases, while a singer
# holding one note hits 16 to 55 % of frames.
PITCH_JUDGING: dict | None = {
    "octave_folding": True,
    "unvoiced_frames": "not judged",
    "tiers": {
        "easy": {"cents": 250, "slack_ms": 100},
        "normal": {"cents": 150, "slack_ms": 100},
        "hard": {"cents": 75, "slack_ms": 50},
        "expert": {"cents": 50, "slack_ms": 50},
    },
    "full_marks_share": 0.85,
    "source": "docs/formats/m2m-beatmap-integration.md, section 8",
}
PREVIEW_MS = 20_000
ENERGY_HOP_MS = 100
ENERGY_FLOOR_DB = 60.0


class ExportError(Exception):
    pass


@dataclass
class ExportOptions:
    audio: str = "copy"  # copy (the canonical FLAC) | wav (same PCM) | none
    stems_dir: Path | None = None  # a stems directory (<stem>.flac, stems.json)
    copy_stems: bool = True  # include stems_dir's stems (False: use them only for pitch lines)
    pitch: str = "auto"  # auto (the default tracker) | off | a tracker key (m2m.vocal_pitch)
    vocal_stem: Path | None = None  # the vocal stem for pitch lines (default: stems_dir's)
    pitch_contour: object | None = None  # a measured m2m.vocal_pitch.Contour to write as is
    pitch_cache: Path | None = None  # contour cache directory (default shared/cache/pitch)
    title: str | None = None
    artist: str | None = None
    pieces: bool = True
    min_piece_notes: int = 16
    gap_ms: float = DEFAULT_GAP_MS
    joint_ms: float = DEFAULT_JOINT_MS
    detail: str = "full"  # full | core (time_ms, lane, type, end_time_ms only)
    energy: bool = True
    allow_invalid: bool = False  # export a chart that fails validation (not recommended)


@dataclass
class ExportResult:
    out_dir: Path
    manifest: dict
    maps: dict[str, dict] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


# -- time ------------------------------------------------------------------------------- #


def ms(sample: int | Fraction, sample_rate: int) -> int:
    """Integer milliseconds of an exact sample position: round half to even (the format's
    only rounding)."""
    return round(Fraction(sample) * 1000 / sample_rate)


def ms_error(time_ms: int, sample: int, sample_rate: int) -> Fraction:
    """|time_ms - exact time of sample| in ms, exact."""
    return abs(Fraction(time_ms) - Fraction(sample * 1000, sample_rate))


# -- JSON ------------------------------------------------------------------------------- #


def _flat(v) -> bool:
    """A dict whose values are scalars or short scalar lists: written on one line."""
    if not isinstance(v, dict):
        return False
    for x in v.values():
        if isinstance(x, dict):
            return False
        if isinstance(x, list) and any(isinstance(y, (dict, list)) for y in x):
            return False
    return True


def dumps(obj) -> str:
    """Deterministic JSON: as m2m.jsonio.dumps, and a list of flat objects (notes, beats)
    one object per line, so a map reads and diffs one note per line."""
    obj = rounded(obj)
    out: list[str] = []

    def one(v) -> str:
        return json.dumps(v, ensure_ascii=False, separators=(", ", ": "))

    def emit(v, indent: int) -> None:
        pad = "  " * indent
        if isinstance(v, dict):
            if not v:
                out.append("{}")
                return
            out.append("{\n")
            items = list(v.items())
            for i, (k, val) in enumerate(items):
                out.append(f"{pad}  {json.dumps(k, ensure_ascii=False)}: ")
                emit(val, indent + 1)
                out.append(",\n" if i < len(items) - 1 else "\n")
            out.append(pad + "}")
        elif isinstance(v, list):
            if not v:
                out.append("[]")
            elif all(not isinstance(x, (dict, list)) for x in v):
                out.append(one(v))  # scalar lists on one line, however long
            else:
                out.append("[\n")
                for i, val in enumerate(v):
                    out.append(pad + "  ")
                    if _flat(val):
                        out.append(one(val))
                    else:
                        emit(val, indent + 1)
                    out.append(",\n" if i < len(v) - 1 else "\n")
                out.append(pad + "]")
        else:
            out.append(json.dumps(v, ensure_ascii=False))

    emit(obj, 0)
    out.append("\n")
    return "".join(out)


def _write(path: Path, doc: dict) -> tuple[str, int]:
    data = dumps(doc).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    return sha256_bytes(data), len(data)


def _header(document: str) -> dict:
    return {"format": FORMAT, "format_version": FORMAT_VERSION, "document": document}


# -- maps ------------------------------------------------------------------------------- #


def _part(chart: dict) -> str:
    inst = split.chart_instrument(chart)
    return FULL if inst == split.MIX else inst


def _piece_of(ev: dict) -> str | None:
    return ev["class"] if ev.get("class") in split.DRUM_LANES else None


def map_id(chart: dict) -> str:
    """`<part>.<tier>`, `full.<tier>`, or `drums.<piece>.<tier>` for a drum-piece chart."""
    return ".".join(x for x in (_part(chart), chart.get("piece"), chart["tier"]) if x)


class _Song:
    """The canonical chart's timebase and events, and each chart's map id."""

    def __init__(self, chart: dict):
        self.chart = chart
        self.sr = int(chart["audio"]["sample_rate"])
        self.num_samples = int(chart["audio"]["num_samples"])
        self.tm = TempoMap(chart["tempo_map"]["anchors"])
        self.bars = BarGrid(chart["tempo_map"]["time_signatures"])
        self.events = {e["id"]: e for e in chart["events"]}
        self.map_of = {c["id"]: map_id(c) for c in chart["charts"]}

    def judged(self, chart: dict, ev: dict) -> int:
        """The sample a consumer judges the note at (spec/FORMAT.md, charts: time_basis)."""
        if chart["time_basis"] == "grid":
            return self.tm.grid_sample(beat_to_fraction(ev["beat"]))
        return int(ev["sample"])


def _lanes(chart: dict, part: str) -> tuple[dict, bool]:
    """The map's lanes object, and whether notes take lane 0 (a chart without lanes)."""
    lanes = chart.get("lanes")
    lanes_given = any(n.get("lane") is not None for n in chart["notes"])
    if lanes:
        names = list(PIECES) if lanes["scheme"] == "drum_kit" else None
        out = {"count": int(lanes["count"]), "scheme": lanes["scheme"]}
        if names is not None and len(names) == out["count"]:
            out["names"] = names
        return out, False
    if lanes_given:
        count = max(int(n["lane"]) for n in chart["notes"] if n.get("lane") is not None) + 1
        return {"count": count, "scheme": "unspecified"}, False
    return {"count": 1, "scheme": "single", "names": [part]}, True


def _note(song: _Song, chart: dict, note: dict, lane: int, part: str, detail: str) -> dict:
    ev = song.events[note["event"]]
    s = song.judged(chart, ev)
    n: dict = {"time_ms": ms(s, song.sr), "lane": lane, "type": note["type"]}
    end = None
    if note["type"] == "hold":
        end = song.tm.grid_sample(beat_to_fraction(note["end_beat"]))
        n["end_time_ms"] = ms(end, song.sr)
    # Exact values (always kept internally; written with detail "full").
    n["sample"] = s
    if end is not None:
        n["end_sample"] = end
    if detail == "full":
        n["beat"] = list(ev["beat"])
        if end is not None:
            n["end_beat"] = list(note["end_beat"])
        n["event"] = ev["id"]
        if part in NOT_BAND:  # several stems' notes: each keeps its own (and its sync point)
            n["part"] = ev["stem"]
        piece = _piece_of(ev)
        if piece is not None:
            n["piece"] = piece
        if ev.get("pitch_midi") is not None:
            n["pitch"] = ev["pitch_midi"]
        n["strength"] = round(float(ev["strength"]), 3)
        n["confidence"] = round(float(ev["confidence"]), 3)
        n["timing_confidence"] = round(float(ev["timing_confidence"]), 3)
        n["on_grid"] = bool(ev["on_grid"])
        if note.get("merged_events"):
            n["merged"] = list(note["merged_events"])
        link = note.get("from")
        if link is not None:
            target = song.map_of.get(link.get("chart"))
            if target is None:
                raise ExportError(
                    f"{chart['id']}: note {ev['id']} names chart {link.get('chart')!r}, not in the file"
                )
            n["from"] = {"map": target, "event": link["event"]}
    return n


def _chart_notes(song: _Song, chart: dict, part: str, detail: str) -> tuple[dict, list[dict], int]:
    """(lanes, notes, notes without a lane) of one canonical chart."""
    lanes, zero = _lanes(chart, chart.get("piece") or part)
    unlaned = 0
    notes = []
    for note in chart["notes"]:
        lane = note.get("lane")
        if zero:
            lane = 0
        elif lane is None:  # a note a laned chart left without a lane: an extra lane
            unlaned += 1
            lane = lanes["count"]
        notes.append((note, int(lane)))
    if unlaned:
        lanes = {**lanes, "count": lanes["count"] + 1}
        if "names" in lanes:
            lanes["names"] = [*lanes["names"], "other"]
    out = [_note(song, chart, note, lane, part, detail) for note, lane in notes]
    out.sort(key=lambda n: (n["sample"], n["lane"], n.get("event", "")))
    return lanes, out, unlaned


def _note_piece(song: _Song, n: dict, lanes: dict) -> str | None:
    """The drum piece a kit note plays: its lane's name, else its event's class."""
    names = lanes.get("names")
    if names and n["lane"] < len(names) and names[n["lane"]] in split.DRUM_LANES:
        return names[n["lane"]]
    return _piece_of(song.events[n["event"]])


def _strip(n: dict, detail: str) -> dict:
    if detail == "full":
        return n
    return {k: v for k, v in n.items() if k in ("time_ms", "lane", "type", "end_time_ms")}


# -- song file -------------------------------------------------------------------------- #


def _song_doc(song: _Song, audio_pcm: np.ndarray | None, opts: ExportOptions) -> dict:
    chart, tm, sr, n = song.chart, song.tm, song.sr, song.num_samples
    tmap = chart["tempo_map"]
    anchors = [
        {"beat": list(a["beat"]), "sample": int(a["sample"]), "time_ms": ms(a["sample"], sr)}
        for a in tmap["anchors"]
    ]
    sigs = [
        {
            "beat": list(t["beat"]),
            "numerator": int(t["numerator"]),
            "denominator": int(t["denominator"]),
            "time_ms": ms(tm.grid_sample(beat_to_fraction(t["beat"])), sr),
        }
        for t in tmap["time_signatures"]
    ]
    # Timing points: one at each anchor (but the last, which only closes a segment) and at
    # each time signature, with the tempo and metre in force from there.
    beats_at = sorted(
        {beat_to_fraction(a["beat"]) for a in tmap["anchors"][:-1]}
        | {beat_to_fraction(t["beat"]) for t in tmap["time_signatures"]}
    )
    points = []
    for b in beats_at:
        s = tm.grid_sample(b)
        bpm = tm.bpm_at_sample(tm.sample_exact(b), sr)
        num = song.bars.numerator_at(b)
        den = next(
            int(t["denominator"])
            for t in reversed(tmap["time_signatures"])
            if beat_to_fraction(t["beat"]) <= max(b, Fraction(0))
        )
        points.append(
            {
                "time_ms": ms(s, sr),
                "sample": s,
                "beat": _beat(b),
                "bpm": float(bpm),
                "beat_length_ms": float(Fraction(60_000) / bpm),
                "meter": num,
                "meter_denominator": den,
            }
        )
    tempo = {
        "kind": tmap["kind"],
        "anchors": anchors,
        "time_signatures": sigs,
    }
    if tmap.get("confidence") is not None:
        tempo["confidence"] = tmap["confidence"]
    sections = []
    for s in chart.get("sections", []):
        a, z = beat_to_fraction(s["start_beat"]), beat_to_fraction(s["end_beat"])
        sa, sz = tm.grid_sample(a), tm.grid_sample(z)
        row = {
            "id": s["id"],
            "label": s.get("label"),
            "start_ms": ms(sa, sr),
            "end_ms": ms(sz, sr),
            "start_sample": sa,
            "end_sample": sz,
            "start_beat": list(s["start_beat"]),
            "end_beat": list(s["end_beat"]),
            "intensity": s.get("intensity"),
            "repeat_cluster": s.get("repeat_cluster"),
        }
        sections.append(row)
    doc = {
        **_header("song"),
        "tempo": tempo,
        "timing_points": points,
        "sections": sections,
        "preview": _preview(sections, n, sr),
        "beats": _beats(song),
    }
    if audio_pcm is not None and opts.energy:
        doc["energy"] = _energy(audio_pcm, sr)
    return doc


def _beat(b: Fraction) -> list[int]:
    whole = b.numerator // b.denominator
    rest = b - whole
    return [whole, rest.numerator, rest.denominator]


def _beats(song: _Song) -> list[dict]:
    """Every integer beat inside the audio, with its bar (bar 0 starts at beat 0) and its
    position in the bar (0: the downbeat)."""
    tm, n = song.tm, song.num_samples
    first = math.ceil(tm.beat_exact(0))
    last = math.floor(tm.beat_exact(n - 1))
    if last < first:
        return []
    lines = song.bars.bar_lines(
        song.bars.bar_start(Fraction(min(first, 0))), Fraction(max(last, 0))
    )
    zero = lines.index(Fraction(0))
    index = {b: i - zero for i, b in enumerate(lines)}
    out = []
    for b in range(first, last + 1):
        s = tm.grid_sample(Fraction(b))
        if not 0 <= s < n:
            continue
        start = song.bars.bar_start(Fraction(b))
        out.append(
            {
                "time_ms": ms(s, song.sr),
                "sample": s,
                "beat": b,
                "bar": index[start],
                "beat_in_bar": int(b - start),
            }
        )
    return out


def _preview(sections: list[dict], num_samples: int, sr: int) -> dict:
    """A preview window: from the start of the first section with the highest intensity
    (any section but intro, outro and silence when there are others) for PREVIEW_MS, cut at
    the end of the audio; without sections, from 30 % into the song."""
    duration = ms(num_samples, sr)
    pool = [s for s in sections if s.get("label") not in ("intro", "outro", "silence")]
    pool = pool or sections
    pool = [s for s in pool if s.get("intensity") is not None] or pool
    if pool:
        best = max(pool, key=lambda s: (s.get("intensity") or 0.0, -s["start_ms"]))
        start, why = best["start_ms"], f"section {best['id']} ({best.get('label')})"
    else:
        start, why = round(duration * 0.3), "30 % into the song (no sections)"
    start = min(max(0, start), duration)
    return {"start_ms": start, "end_ms": min(duration, start + PREVIEW_MS), "source": why}


def _energy(pcm: np.ndarray, sr: int) -> dict:
    """RMS loudness of the mono mixdown per ENERGY_HOP_MS window, in dB under the loudest
    window, mapped from -ENERGY_FLOOR_DB..0 dB to 0..1 (3 decimals)."""
    x = pcm.astype(np.float64).mean(axis=1) / 32768.0
    hop = sr * ENERGY_HOP_MS // 1000
    k = -(-len(x) // hop)
    padded = np.zeros(k * hop)
    padded[: len(x)] = x
    rms = np.sqrt((padded.reshape(k, hop) ** 2).mean(axis=1))
    db = 20 * np.log10(np.maximum(rms, 1e-10))
    v = np.clip((db - db.max() + ENERGY_FLOOR_DB) / ENERGY_FLOOR_DB, 0.0, 1.0)
    return {
        "hop_ms": ENERGY_HOP_MS,
        "floor_db": -ENERGY_FLOOR_DB,
        "reference": "the loudest window",
        "values": [round(float(a), 3) for a in v],
    }


# -- the package ------------------------------------------------------------------------ #


def _hit_windows(part: str) -> dict:
    p95 = TIMING_P95_MS.get(part)
    measured = p95 is not None
    if p95 is None:
        p95 = max(TIMING_P95_MS.values())
    return {
        "timing_p95_ms": p95,
        "timing_measured": measured,
        "hit_windows_ms": {k: math.ceil(v + p95) for k, v in BASE_WINDOWS_MS.items()},
    }


def _end_kind(ev: dict, note: dict) -> str | None:
    """What a hold's end is: a kind of END_ACCURACY (a measured length), END_BY_SELECTOR (the
    selector ended it elsewhere than its event's end), or None (a length track E has not
    measured: Basic Pitch notes of other parts, hi-hat ring-outs, ...)."""
    if ev.get("end_beat") is None or list(note["end_beat"]) != list(ev["end_beat"]):
        return END_BY_SELECTOR
    cls, stem = ev.get("class"), ev.get("stem")
    models = set((ev.get("source") or "").split("+"))
    if cls == "kick":
        return "kick"
    if cls == "cymbal":
        return "cymbal"
    if stem == "bass" and "lattice.bass808" in models:
        return "808"  # time and length from lattice.bass808 (merged with bp_attack's pitch)
    if stem == "bass" and models == {"events.bp_attack"}:
        return "bass_note"
    return None


def _release(holds: dict) -> dict:
    """A part's release rule and the measured accuracy of its holds' ends (`holds`: kind ->
    holds of the part's maps)."""
    kinds = [k for k in END_ACCURACY if holds.get(k)]
    return {
        "base_ms": RELEASE_BASE_MS,
        "beat_fraction": [RELEASE_BEAT_FRACTION.numerator, RELEASE_BEAT_FRACTION.denominator],
        "holds": sum(holds.values()),
        "end_accuracy": [
            {
                "kind": k,
                "holds": holds[k],
                "lengths": END_ACCURACY[k]["lengths"],
                "margin_ms": END_ACCURACY[k]["margin_ms"],
                "measured": END_ACCURACY[k]["measured"],
            }
            for k in kinds
        ],
        "holds_ended_by_selector": holds.get(END_BY_SELECTOR, 0),
        "holds_unmeasured": holds.get(None, 0),
        "end_accuracy_source": END_ACCURACY_SOURCE if kinds else None,
    }


def _release_windows(m: dict, song: _Song) -> Counter:
    """`end_kind` and `release_window_ms` [early, late] on every hold of a map: the window is
    the larger of RELEASE_BASE_MS and RELEASE_BEAT_FRACTION of the beat at the hold's end, plus
    the margin of its kind of end (END_ACCURACY; none for an unmeasured end, an end the
    selector set, or a kind whose error exceeds 100 ms), rounded up; early no longer than the
    hold, late not past the next note's start on its lane (that press is the release). Returns
    the map's holds per kind."""
    kinds: Counter = Counter()
    starts: dict[int, list[int]] = {}
    for n in m["notes"]:
        starts.setdefault(n["lane"], []).append(n["time_ms"])
    for lane in starts:
        starts[lane].sort()
    for n in m["notes"]:
        if n["type"] != "hold":
            continue
        kind = _end_kind(song.events[n["event"]], n)
        kinds[kind] += 1
        margin = (END_ACCURACY.get(kind) or {}).get("margin_ms") or 0
        end = song.tm.sample_exact(beat_to_fraction(n["end_beat"]))
        beat_ms = Fraction(60_000) / song.tm.bpm_at_sample(end, song.sr)
        w = math.ceil(
            max(Fraction(RELEASE_BASE_MS), RELEASE_BEAT_FRACTION * beat_ms) + Fraction(str(margin))
        )
        early = min(w, n["end_time_ms"] - n["time_ms"])
        lane = starts[n["lane"]]
        k = next((t for t in lane if t > n["time_ms"]), None)
        late = w if k is None else max(0, min(w, k - n["end_time_ms"]))
        n["release_window_ms"] = [early, late]
        if kind is not None:
            n["end_kind"] = kind
    return kinds


def _vocal_contour(chart: dict, opts: ExportOptions, result: ExportResult):
    """The vocal stem's contour (m2m.vocal_pitch), or None with a warning saying why."""
    from m2m import audio as audio_io
    from m2m import vocal_pitch as vp

    stem = Path(opts.vocal_stem) if opts.vocal_stem else None
    if stem is None and opts.stems_dir:
        d = Path(opts.stems_dir)
        meta = read_json(d / "stems.json") if (d / "stems.json").exists() else {}
        stem = d / ((meta.get("stems") or {}).get("vocals", {}).get("file") or "vocals.flac")
    if stem is None or not stem.exists():
        result.warnings.append(
            "no vocal stem: no pitch lines for a microphone (give the stems, or the vocal stem)"
        )
        return None
    _pcm, sr = audio_io.read_pcm16(stem)
    if sr != int(chart["audio"]["sample_rate"]) or len(_pcm) != int(chart["audio"]["num_samples"]):
        result.warnings.append(
            f"vocal stem {stem.name}: not the canonical audio's rate and length; no pitch lines"
        )
        return None
    tracker = vp.DEFAULT_TRACKER if opts.pitch == "auto" else opts.pitch
    try:
        return vp.track_file(stem, tracker, opts.pitch_cache)
    except (FileNotFoundError, RuntimeError) as e:
        if opts.pitch != "auto":
            raise ExportError(f"pitch tracker {tracker}: {e}") from None
        result.warnings.append(f"pitch tracker {tracker} unavailable ({e}); no pitch lines")
        return None


def _pitch_doc(song: _Song, c) -> dict:
    """The pitch-line document of a contour: its phrases, each with every frame from its first
    to its last voiced one (frames outside the audio left out)."""
    from m2m import vocal_pitch as vp

    if c.sample_rate != song.sr:
        raise ExportError(f"pitch contour at {c.sample_rate} Hz, audio at {song.sr} Hz")
    samples = c.samples
    midi = c.midi
    frame_ms = Fraction(c.hop * 1000, song.sr)
    rows = []
    for p in vp.phrases(c):
        idx = [i for i in range(p.first, p.last + 1) if 0 <= samples[i] < song.num_samples]
        voiced = [i for i in idx if c.voiced[i]]
        if not voiced:
            continue
        idx = [i for i in idx if voiced[0] <= i <= voiced[-1]]
        pitches = [round(float(midi[i]), 2) for i in voiced]
        s0, s1 = int(samples[voiced[0]]), int(samples[voiced[-1]])
        rows.append(
            {
                "start_ms": ms(s0, song.sr),
                "end_ms": ms(s1, song.sr),
                "start_sample": s0,
                "end_sample": s1,
                "voiced_ms": round(float(len(voiced) * frame_ms), 1),
                "pitch_min": min(pitches),
                "pitch_max": max(pitches),
                "frames": {
                    "sample": [int(samples[i]) for i in idx],
                    "time_ms": [ms(int(samples[i]), song.sr) for i in idx],
                    "pitch": [round(float(midi[i]), 2) if c.voiced[i] else None for i in idx],
                    "voiced": [int(c.voiced[i]) for i in idx],
                    "confidence": [round(float(c.confidence[i]), 3) for i in idx],
                },
            }
        )
    info = vp.TRACKERS.get(c.tracker)  # None: a contour made by hand (conformance fixtures)
    all_p = [x for r in rows for x in r["frames"]["pitch"] if x is not None]
    return {
        **_header("pitch"),
        "part": "vocals",
        "unit": "midi",
        "time_basis": "measured",
        "sample_rate": song.sr,
        "hop_samples": c.hop,
        "tracker": {
            "model": vp.model_id(c.tracker) if info else c.tracker,
            "name": info.name if info else c.tracker,
            "version": info.version if info else None,
            "license": info.license if info else None,
            "bias_ms": c.bias_ms,
            "bias_status": c.bias_status,
        },
        "accuracy": PITCH_ACCURACY.get(c.tracker),
        "judging": PITCH_JUDGING,
        "stats": {
            "phrases": len(rows),
            "frames": sum(len(r["frames"]["sample"]) for r in rows),
            "voiced_frames": len(all_p),
            "voiced_ms": round(float(len(all_p) * frame_ms), 1),
            "pitch_min": min(all_p) if all_p else None,
            "pitch_max": max(all_p) if all_p else None,
        },
        "phrases": rows,
    }


def _sync_points(chart: dict) -> tuple[dict, dict[str, dict]]:
    """The chart's sync point and the parts that mark another (spec/FORMAT.md, sync_convention:
    `per_instrument` overrides `reference` and `bias_ms` for the named chart instruments; a
    part is its instrument). A part's sync point is its entry, else the chart's."""
    sc = chart.get("sync_convention") or {}

    def point(x: dict) -> dict:
        out = {"reference": x.get("reference"), "bias_ms": x.get("bias_ms", 0)}
        if x.get("note"):
            out["note"] = x["note"]
        return out

    per = {k: point(v) for k, v in sorted((sc.get("per_instrument") or {}).items())}
    return point(sc), per


def _band(parts: list[dict], maps: list[dict], pitch_entries: list[dict]) -> dict:
    """The parts several players can take at once: one slot per part (the whole song and
    `lead` excepted), each holding every map of that part."""
    slots = []
    for row in parts:
        if row["id"] in NOT_BAND:
            continue
        mic = next((p["file"] for p in pitch_entries if p["part"] == row["id"]), None)
        slots.append(
            {
                "part": row["id"],
                "maps": [m["id"] for m in maps if m["part"] == row["id"]],
                "inputs": ["buttons", "microphone"] if mic else ["buttons"],
                "microphone": mic,
                "stem": row["stem"],
            }
        )
    return {
        "slots": slots,
        "not_in_band": [p["id"] for p in parts if p["id"] in NOT_BAND],
    }


def _prepare_out(out: Path) -> None:
    """Use an empty or missing directory, or replace a previous package in place: its files,
    and the files derived from it (`preview.html`, `audition_*.flac`), which would show or
    sound the old maps. Other files are left alone."""
    if out.exists() and any(out.iterdir()):
        if not (out / "manifest.json").exists():
            raise ExportError(f"{out} is not empty and holds no manifest.json; use a new directory")
        for name in ("maps", "stems", "pitch"):
            if (out / name).is_dir():
                shutil.rmtree(out / name)
        derived = [out / "preview.html", *sorted(out.glob("audition_*.flac"))]
        for path in [out / n for n in ("manifest.json", "song.json", "audio.flac", "audio.wav")]:
            derived.append(path)
        for path in derived:
            if path.is_file():
                path.unlink()
    out.mkdir(parents=True, exist_ok=True)


def build_maps(chart: dict, opts: ExportOptions) -> tuple[list[dict], list[str]]:
    """Map documents (without stats or warnings) in package order, and export notices."""
    song = _Song(chart)
    notices: list[str] = []
    maps: list[dict] = []
    for part_key, group in split.group_by_instrument(chart["charts"]).items():
        part = FULL if part_key == split.MIX else part_key
        charts = [c for c in group if not c.get("piece")]
        piece_charts = [c for c in group if c.get("piece")]
        kit: list[tuple[dict, dict, list[dict]]] = []
        for k, c in enumerate(charts):
            lanes, notes, unlaned = _chart_notes(song, c, part, "full")
            if unlaned:
                notices.append(f"{c['id']}: {unlaned} notes without a lane put on lane 'other'")
            doc = _map_doc(c, part, None, k, lanes, notes, None)
            maps.append(doc)
            if part == "drums" and lanes.get("scheme") == "drum_kit":
                kit.append((c, lanes, notes))
        if piece_charts:
            # The canonical chart has drum-piece charts: export them; filter nothing.
            order = {p: i for i, p in enumerate(PIECES)}
            names = sorted({c["piece"] for c in piece_charts}, key=lambda p: (order.get(p, 99), p))
            for piece in names:
                mine = sorted(
                    (c for c in piece_charts if c["piece"] == piece), key=lambda c: c["level"]
                )
                for k, c in enumerate(mine):
                    lanes, notes, unlaned = _chart_notes(song, c, part, "full")
                    if unlaned:
                        notices.append(
                            f"{c['id']}: {unlaned} notes without a lane put on lane 'other'"
                        )
                    maps.append(_map_doc(c, part, piece, k, lanes, notes, None))
            continue
        if not (opts.pieces and kit):
            continue
        for piece in PIECES:
            per_tier = []
            for c, lanes, notes in kit:
                own = ((c.get("stats") or {}).get("pieces") or {}).get(piece)
                if own is not None:  # the selector's piece chart, the kit's source (track C)
                    mine = [_note(song, c, n, 0, part, "full") for n in own["notes"]]
                    mine.sort(key=lambda n: (n["sample"], n.get("event", "")))
                    per_tier.append((c, mine, own.get("chart")))
                    continue
                mine = [{**n, "lane": 0} for n in notes if _note_piece(song, n, lanes) == piece]
                per_tier.append((c, mine, None))
            hardest = max(per_tier, key=lambda x: x[0]["level"])
            total = len(hardest[1])
            if any(own for _c, _m, own in per_tier):
                # The kit is made from these piece charts: each is exported, as the source of
                # the kit notes it gave (their links), however few notes it has.
                if not any(mine for _c, mine, _o in per_tier):
                    continue
                if total < opts.min_piece_notes:
                    notices.append(
                        f"drums.{piece}: {total} notes in {hardest[0]['id']}, fewer than "
                        f"{opts.min_piece_notes}; its maps are exported as the drums maps' source"
                    )
            elif total < opts.min_piece_notes:
                if total:
                    notices.append(
                        f"drums.{piece}: no piece maps ({total} notes in {hardest[0]['id']}, "
                        f"fewer than {opts.min_piece_notes})"
                    )
                continue
            for k, (c, mine, own) in enumerate(per_tier):
                lanes = {"count": 1, "scheme": "single", "names": [piece]}
                doc = _map_doc(c, part, piece, k, lanes, mine, None if own else {"piece": piece})
                if own:
                    doc["source"]["piece_chart"] = own
                maps.append(doc)
    _derived_links(chart, maps, notices)
    return maps, notices


def _derivation(chart: dict) -> str | None:
    """How split_v1 made a chart from other charts (track C, version 3), when it did:
    "pieces" (a drums chart from its piece charts, which ride in `stats.pieces`) or
    "instruments" (a whole-song chart from the instrument charts of its tier). Both write
    `stats.rule`, which no other chart has (m2m.backends.derive)."""
    st = chart.get("stats") or {}
    if chart.get("selector") != "select.split_v1" or st.get("rule") is None:
        return None
    if chart.get("instrument") == "drums" and isinstance(st.get("pieces"), dict):
        return "pieces"
    if chart.get("instrument") is None and isinstance(st.get("parts"), dict):
        return "instruments"
    return None


def _derived_links(chart: dict, maps: list[dict], notices: list[str]) -> None:
    """`from` on the notes of maps made by a derivation whose notes carry no link (the chart
    contract has no link field yet: docs/tracks/G/derivation-contract.diff). The derivation's
    own rule says where each note came from: every note is a note of exactly one source chart
    of its tier, with the same event (m2m.backends.derive). A note found in no source map, or
    in more than one, is an error: the chart is not what it says."""
    kinds = {c["id"]: k for c in chart["charts"] if (k := _derivation(c))}
    for m in maps:
        kind = kinds.get(m["source"]["chart"])
        if kind is None or m["piece"] is not None or any("from" in n for n in m["notes"]):
            continue
        if kind == "pieces":
            pool = [
                x
                for x in maps
                if x["source"].get("piece_chart") and x["source"]["chart"] == m["source"]["chart"]
            ]
            if not pool:
                notices.append(f"{m['id']}: its piece maps are not exported; no links")
                continue
        else:
            pool = [
                x
                for x in maps
                if x["piece"] is None and x["part"] not in NOT_BAND and x["tier"] == m["tier"]
            ]
        index: dict[str, list[str]] = defaultdict(list)
        for x in pool:
            for n in x["notes"]:
                index[n["event"]].append(x["id"])
        for n in m["notes"]:
            found = index.get(n["event"], [])
            if len(found) != 1:
                raise ExportError(
                    f"{m['id']}: the note at {n['time_ms']} ms (event {n['event']}) is a note "
                    f"of {len(found)} source maps ({kind}); a derived note comes from exactly one"
                )
            n["from"] = {"map": found[0], "event": n["event"]}


def _map_doc(chart, part, piece, index, lanes, notes, filt) -> dict:
    mid = ".".join(x for x in (part, piece, chart["tier"]) if x)
    source = {"chart": chart["id"], "selector": chart["selector"]}
    if filt:
        source["filter"] = filt
    return {
        **_header("map"),
        "id": mid,
        "part": part,
        "piece": piece,
        "tier": chart["tier"],
        "level": chart["level"],
        "difficulty_index": index,
        "time_basis": chart["time_basis"],
        "lanes": lanes,
        "source": source,
        "stats": {},
        "checks": [],
        "notes": notes,
    }


def export_package(chart_path: Path, out: Path, opts: ExportOptions | None = None) -> ExportResult:
    from m2m import audio as audio_io
    from m2m.validate import validate

    opts = opts or ExportOptions()
    if opts.audio not in ("copy", "wav", "none"):
        raise ExportError(f"audio must be copy, wav or none, not {opts.audio!r}")
    if opts.detail not in ("full", "core"):
        raise ExportError(f"detail must be full or core, not {opts.detail!r}")
    chart_path, out = Path(chart_path), Path(out)
    chart = read_json(chart_path)
    errors = validate(chart, strict=True)
    if errors and not opts.allow_invalid:
        raise ExportError(f"{chart_path} does not validate: " + "; ".join(errors[:5]))
    song = _Song(chart)
    sr = song.sr

    audio_src = chart_path.parent / chart["audio"]["canonical_file"]
    pcm = None
    if audio_src.exists():
        a = audio_io.load(audio_src)
        if audio_io.pcm_sha256(a.pcm) != chart["audio"]["pcm_sha256"]:
            raise ExportError(f"{audio_src} does not match the chart's pcm_sha256")
        pcm = a.pcm
    elif opts.audio != "none":
        raise ExportError(f"{audio_src} not found (use audio 'none' to export without it)")

    maps, notices = build_maps(chart, opts)
    result = ExportResult(out_dir=out, manifest={}, warnings=list(notices))
    try:
        derived_from, link_checks = check_links(maps)
    except LinkError as e:
        raise ExportError(f"derived-from links: {e}") from None
    holds: dict[str, Counter] = defaultdict(Counter)
    for m in maps:
        holds[m["part"]].update(_release_windows(m, song))

    # Pitch lines for a microphone: the vocal stem's measured contour and phrases.
    pitch_doc = None
    if opts.pitch != "off" and any(m["part"] == "vocals" for m in maps):
        contour = opts.pitch_contour or _vocal_contour(chart, opts, result)
        if contour is not None:
            pitch_doc = _pitch_doc(song, contour)

    # Timing error of every written time against its exact canonical sample.
    worst = Fraction(0)
    count = 0
    within = dict.fromkeys(TOLERANCES_MS, 0)
    pairs = []
    for m in maps:
        for n in m["notes"]:
            pairs.append((n["time_ms"], n["sample"]))
            if "end_sample" in n:
                pairs.append((n["end_time_ms"], n["end_sample"]))
    for p in (pitch_doc or {}).get("phrases", []):
        pairs += [(p["start_ms"], p["start_sample"]), (p["end_ms"], p["end_sample"])]
        pairs += zip(p["frames"]["time_ms"], p["frames"]["sample"], strict=True)
    for t, s in pairs:
        err = ms_error(t, s, sr)
        worst = max(worst, err)
        count += 1
        for tol in TOLERANCES_MS:
            within[tol] += err <= tol
    if worst > Fraction(1, 2):  # cannot happen: round half to even
        raise ExportError(f"rounding error {float(worst)} ms exceeds 0.5 ms")

    # Statistics, warnings and tier relations, on exact samples.
    for m in maps:
        m["stats"] = map_stats(m["notes"], sr, song.num_samples)
        m["checks"] = check_map(m["notes"], sr, song.num_samples, opts.gap_ms, opts.joint_ms)
        if m["id"] in link_checks:
            m["checks"].append(link_checks[m["id"]])
    groups: dict[tuple, list[dict]] = {}
    for m in maps:
        groups.setdefault((m["part"], m["piece"]), []).append(m)
    subset_of: dict[str, str | None] = {}
    same_as: dict[str, str | None] = {}

    def played(m: dict) -> list[tuple]:
        return sorted((n["sample"], n["lane"], n["type"], n.get("end_sample")) for n in m["notes"])

    for g in groups.values():
        g.sort(key=lambda m: m["level"])
        for a, b in zip(g, g[1:], strict=False):  # events the harder map plays or merges
            ea = {n["event"] for n in a["notes"]}
            eb = {e for n in b["notes"] for e in (n["event"], *n.get("merged", ()))}
            subset_of[a["id"]] = b["id"] if ea <= eb else None
            same_as[a["id"]] = b["id"] if a["notes"] and played(a) == played(b) else None

    _prepare_out(out)
    files: list[dict] = []

    # Audio.
    audio_entry: dict = {
        "file": None,
        "encoding": None,
        "sample_rate": sr,
        "channels": int(chart["audio"]["channels"]),
        "num_samples": song.num_samples,
        "duration_ms": ms(song.num_samples, sr),
        "pcm_sha256": chart["audio"]["pcm_sha256"],
        "sha256": None,
    }
    if opts.audio == "copy":
        shutil.copyfile(audio_src, out / "audio.flac")
        audio_entry.update(
            file="audio.flac", encoding="flac", sha256=sha256_file(out / "audio.flac")
        )
    elif opts.audio == "wav":
        import soundfile as sf

        sf.write(str(out / "audio.wav"), pcm, sr, format="WAV", subtype="PCM_16")
        back, _ = audio_io.read_pcm16(out / "audio.wav")
        if audio_io.pcm_sha256(back) != chart["audio"]["pcm_sha256"]:
            raise ExportError("audio.wav does not decode to the canonical PCM")
        audio_entry.update(file="audio.wav", encoding="wav", sha256=sha256_file(out / "audio.wav"))
    if audio_entry["file"]:
        files.append(
            {
                "file": audio_entry["file"],
                "sha256": audio_entry["sha256"],
                "bytes": (out / audio_entry["file"]).stat().st_size,
            }
        )

    # Song file.
    song_doc = _song_doc(song, pcm, opts)
    sha, size = _write(out / "song.json", song_doc)
    files.append({"file": "song.json", "sha256": sha, "bytes": size})

    # Maps.
    entries = []
    for m in maps:
        doc = {**m, "notes": [_strip(n, opts.detail) for n in m["notes"]]}
        stats = dict(doc["stats"])
        doc["stats"] = stats
        rel = f"maps/{m['id']}.json"
        sha, size = _write(out / rel, doc)
        files.append({"file": rel, "sha256": sha, "bytes": size})
        result.maps[m["id"]] = doc
        entries.append(
            {
                "id": m["id"],
                "file": rel,
                "sha256": sha,
                "part": m["part"],
                "piece": m["piece"],
                "tier": m["tier"],
                "level": m["level"],
                "difficulty_index": m["difficulty_index"],
                "lane_count": m["lanes"]["count"],
                "time_basis": m["time_basis"],
                "notes": stats["notes"],
                "holds": stats["holds"],
                "nps": stats["nps"],
                "peak_nps": stats["peak_nps"],
                "subset_of": subset_of.get(m["id"]),
                "same_as": same_as.get(m["id"]),
                "derived_from": derived_from.get(m["id"], []),
                "checks": {w["check"]: w["count"] for w in m["checks"]},
            }
        )

    # Pitch lines.
    pitch_entries = []
    if pitch_doc is not None:
        rel = "pitch/vocals.json"
        sha, size = _write(out / rel, pitch_doc)
        files.append({"file": rel, "sha256": sha, "bytes": size})
        pitch_entries.append(
            {
                "part": pitch_doc["part"],
                "file": rel,
                "sha256": sha,
                "tracker": pitch_doc["tracker"]["model"],
                "phrases": pitch_doc["stats"]["phrases"],
                "voiced_ms": pitch_doc["stats"]["voiced_ms"],
            }
        )

    # Stems.
    stems = (
        _stems(opts.stems_dir, out, chart, {m["part"] for m in maps}, result)
        if opts.stems_dir and opts.copy_stems
        else []
    )
    for s in stems:
        files.append(
            {"file": s["file"], "sha256": s["sha256"], "bytes": (out / s["file"]).stat().st_size}
        )

    sync_top, sync_parts = _sync_points(chart)
    parts = []
    for part in dict.fromkeys(m["part"] for m in maps):
        pieces = list(dict.fromkeys(m["piece"] for m in maps if m["part"] == part and m["piece"]))
        tiers = list(dict.fromkeys(m["tier"] for m in maps if m["part"] == part))
        row = {"id": part, "tiers": tiers, "pieces": pieces, **_hit_windows(part)}
        row["release"] = _release(holds[part])
        row["sync"] = sync_parts.get(part, sync_top)
        stem = next((s["file"] for s in stems if s["part"] == part), None)
        row["stem"] = stem
        parts.append(row)

    src = chart["audio"].get("source", {})
    title = opts.title or Path(src.get("filename") or chart_path.parent.name).stem
    models = chart.get("provenance", {}).get("models", {})
    manifest = {
        **_header("manifest"),
        "song": {
            "title": title,
            "artist": opts.artist,
            "duration_ms": ms(song.num_samples, sr),
            "source_file": src.get("filename"),
            "source_sha256": src.get("sha256"),
        },
        "audio": audio_entry,
        "timing": {
            "unit": "ms",
            "origin": "time 0 is the first PCM frame of the audio file; no lead-in, no offset",
            "rounding": "round half to even of sample * 1000 / sample_rate",
            "max_rounding_error_ms": 0.5,
            "measured": {
                "times": count,
                "max_error_ms": float(worst),
                "within_ms": {str(t): (within[t] / count if count else 1.0) for t in TOLERANCES_MS},
            },
            "sync_reference": sync_top["reference"],
            "sync_bias_ms": sync_top["bias_ms"],
            "sync_per_part": sync_parts,
        },
        "song_file": "song.json",
        "parts": parts,
        "maps": entries,
        "band": _band(parts, maps, pitch_entries),
        "pitch": pitch_entries,
        "stems": stems,
        "files": files,
        "provenance": {
            "canonical_chart": {
                "file": chart_path.name,
                "format": chart["format"],
                "sha256": sha256_file(chart_path),
            },
            "pipeline": chart.get("provenance", {}).get("pipeline", {}),
            "models": {
                k: {"name": v.get("name"), "version": v.get("version"), "license": v.get("license")}
                for k, v in sorted(models.items())
            },
            "exporter": {"name": EXPORTER, "version": EXPORTER_VERSION},
        },
        "warnings": list(result.warnings),
    }
    _write(out / "manifest.json", manifest)
    result.manifest = manifest
    return result


def _stems(
    stems_dir: Path, out: Path, chart: dict, parts: set[str], result: ExportResult
) -> list[dict]:
    """Copy every stem, each checked against the canonical audio's rate and length. A game
    that drops a part on a miss plays all the stems in place of the mix, so the parts without
    maps come too (`charted` false)."""
    from m2m import audio as audio_io

    stems_dir = Path(stems_dir)
    meta = read_json(stems_dir / "stems.json") if (stems_dir / "stems.json").exists() else {}
    files = {n: s.get("file", f"{n}.flac") for n, s in (meta.get("stems") or {}).items()}
    if not files:
        files = {p.stem: p.name for p in sorted(stems_dir.glob("*.flac"))}
    rows = []
    for name in sorted(files):
        path = stems_dir / files[name]
        if not path.exists():
            result.warnings.append(f"stem {name}: {path} not found; not included")
            continue
        pcm, sr = audio_io.read_pcm16(path)
        if sr != int(chart["audio"]["sample_rate"]) or len(pcm) != int(
            chart["audio"]["num_samples"]
        ):
            result.warnings.append(
                f"stem {name}: {sr} Hz, {len(pcm)} samples, not the canonical audio's; not included"
            )
            continue
        rel = f"stems/{name}.flac"
        (out / "stems").mkdir(exist_ok=True)
        shutil.copyfile(path, out / rel)
        info = (meta.get("stems") or {}).get(name, {})
        rows.append(
            {
                "part": name,
                "charted": name in parts,
                "file": rel,
                "sha256": sha256_file(out / rel),
                "pcm_sha256": audio_io.pcm_sha256(pcm),
                "separator": meta.get("backend"),
                "energy": info.get("energy"),
            }
        )
    return rows
