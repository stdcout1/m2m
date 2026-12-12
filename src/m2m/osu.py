"""The `.osu` importer: osu! beatmaps (human or generated) into the canonical timebase.

Used for the end-to-end reference (Mapperatorinator writes .osu) and for human reference
charts (bench/BENCHMARK.md, Tier H: the `close_*` keys, track H's `m2m.closeness`).

Timebase. osu! times are milliseconds from the start of the audio file *as osu! decodes
it*. For a generator run on a WAV of the canonical PCM, 0 ms is canonical sample 0. For a
human chart of an MP3, osu!'s decoder may sit tens of ms from ours (handoff, decision 3), so
the caller passes `offset_ms` (added to every osu! time) once that is characterised; the
importer never guesses it. Times are parsed as exact decimals and converted to samples with
round-half-even.

Tempo map. Uninherited ("red") timing points become anchors. Beat 0 is the first red line
(osu! starts a measure at every red line). Each red line starts on a whole beat: the full
beats of a red line's span keep its exact beat length; a leftover fraction of a beat before
the next red line becomes one transition beat (dropped when under 1/32 of a beat, where it
is rounding). A red line's metre becomes a time signature only when it lands on a bar line
of the previous one (spec I3); otherwise the old metre continues and a warning says so.
The last red line extends past the end of the audio.

Hit objects. Every object is one event at its start time. Sliders, spinners and mania holds
carry their end time as a duration (slider length / (SliderMultiplier * 100 * SV) * beat
length * slides, with SV from the inherited timing point in force). Slider repeats and
ticks are not events.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from math import ceil, floor
from pathlib import Path

from m2m.timebase import fraction_to_beat

TRANSITION_MIN = Fraction(1, 32)


@dataclass(frozen=True)
class TimingPoint:
    time_ms: Fraction
    beat_length: Fraction  # ms per beat (red) or -100/SV (green)
    meter: int
    uninherited: bool


@dataclass(frozen=True)
class HitObject:
    time_ms: Fraction
    kind: str  # circle | slider | spinner | hold
    end_ms: Fraction | None
    new_combo: bool
    hit_sound: int
    x: int
    y: int


@dataclass
class Beatmap:
    general: dict[str, str] = field(default_factory=dict)
    metadata: dict[str, str] = field(default_factory=dict)
    difficulty: dict[str, str] = field(default_factory=dict)
    timing_points: list[TimingPoint] = field(default_factory=list)
    hit_objects: list[HitObject] = field(default_factory=list)
    format_version: int | None = None

    @property
    def mode(self) -> int:
        return int(self.general.get("Mode", "0"))

    @property
    def red_lines(self) -> list[TimingPoint]:
        by_time: dict[Fraction, TimingPoint] = {}
        for tp in self.timing_points:
            if tp.uninherited and tp.beat_length > 0:
                by_time[tp.time_ms] = tp  # the last of several at one time wins, as in osu!
        return [by_time[t] for t in sorted(by_time)]


def _dec(text: str) -> Fraction:
    return Fraction(text.strip())


def parse(text: str) -> Beatmap:
    bm = Beatmap()
    section = None
    raw_objects: list[list[str]] = []
    for line in text.splitlines():
        line = line.strip().lstrip("﻿")
        if not line or line.startswith("//"):
            continue
        if line.startswith("osu file format v"):
            bm.format_version = int(line.rsplit("v", 1)[1])
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            continue
        if section in ("General", "Metadata", "Difficulty"):
            key, _, value = line.partition(":")
            getattr(bm, section.lower())[key.strip()] = value.strip()
        elif section == "TimingPoints":
            p = line.split(",")
            bm.timing_points.append(
                TimingPoint(
                    time_ms=_dec(p[0]),
                    beat_length=_dec(p[1]),
                    meter=int(p[2]) if len(p) > 2 and p[2].strip() else 4,
                    uninherited=(p[6].strip() != "0") if len(p) > 6 else True,
                )
            )
        elif section == "HitObjects":
            raw_objects.append(line.split(","))
    bm.timing_points.sort(key=lambda tp: (tp.time_ms, not tp.uninherited))
    bm.hit_objects = [_hit_object(bm, p) for p in raw_objects]
    bm.hit_objects.sort(key=lambda h: h.time_ms)
    return bm


def read(path: str | Path) -> Beatmap:
    return parse(Path(path).read_text(encoding="utf-8-sig"))


def _timing_at(bm: Beatmap, t: Fraction) -> tuple[Fraction, Fraction]:
    """(beat length in ms of the red line in force, slider velocity multiplier) at time t."""
    beat_length, sv = None, Fraction(1)
    for tp in bm.timing_points:
        if tp.time_ms > t:
            break
        if tp.uninherited:
            beat_length, sv = tp.beat_length, Fraction(1)
        elif tp.beat_length < 0:
            sv = Fraction(-100) / tp.beat_length
    if beat_length is None:
        reds = bm.red_lines
        if not reds:
            raise ValueError("beatmap has no uninherited timing point")
        beat_length = reds[0].beat_length
    return beat_length, sv


def _hit_object(bm: Beatmap, p: list[str]) -> HitObject:
    x, y, t, typ, hs = int(float(p[0])), int(float(p[1])), _dec(p[2]), int(p[3]), int(p[4])
    end = None
    if typ & 2:
        kind = "slider"
        slides, length = int(p[6]), _dec(p[7])
        beat_length, sv = _timing_at(bm, t)
        mult = _dec(bm.difficulty.get("SliderMultiplier", "1.4"))
        end = t + length / (mult * 100 * sv) * beat_length * slides
    elif typ & 8:
        kind, end = "spinner", _dec(p[5])
    elif typ & 128:
        kind, end = "hold", _dec(p[5].split(":")[0])
    else:
        kind = "circle"
    return HitObject(t, kind, end, bool(typ & 4), hs, x, y)


# ------------------------------------------------------------------------------------ #
# Canonical timebase
# ------------------------------------------------------------------------------------ #


def ms_to_sample(t_ms: Fraction, sample_rate: int, offset_ms: Fraction = Fraction(0)) -> int:
    return round((t_ms + offset_ms) * sample_rate / 1000)


def tempo_map(
    bm: Beatmap, sample_rate: int, num_samples: int, offset_ms: Fraction = Fraction(0)
) -> dict:
    """The chart's tempo_map object from the red lines (see the module docstring)."""
    reds = bm.red_lines
    if not reds:
        raise ValueError("beatmap has no uninherited timing point")
    warnings: list[str] = []
    points: list[tuple[Fraction, Fraction, Fraction]] = []  # (beat, time_ms, ms per beat)
    sigs = [{"beat": [0, 0, 1], "numerator": reds[0].meter, "denominator": 4}]
    beat = Fraction(0)
    bar_start, meter = Fraction(0), reds[0].meter
    for i, tp in enumerate(reds):
        points.append((beat, tp.time_ms, tp.beat_length))
        if i + 1 == len(reds):
            break
        nxt = reds[i + 1]
        span = (nxt.time_ms - tp.time_ms) / tp.beat_length
        whole = floor(span)
        rest = span - whole
        if whole >= 1 and rest >= TRANSITION_MIN:
            # Full beats at this red line's tempo, then one transition beat.
            points.append((beat + whole, tp.time_ms + whole * tp.beat_length, tp.beat_length))
            beat += whole + 1
        else:
            beat += max(1, whole)
        # osu! restarts the measure at every red line; the format needs a bar line there.
        if (beat - bar_start) % meter == 0:
            if nxt.meter != meter:
                sigs.append(
                    {"beat": fraction_to_beat(beat), "numerator": nxt.meter, "denominator": 4}
                )
            bar_start, meter = beat, nxt.meter
        else:
            warnings.append(
                f"red line at {float(nxt.time_ms):.1f} ms starts mid-bar; "
                f"metre {meter} kept, bar lines after it are approximate"
            )
    # Extend the last red line past the end of the audio.
    last_beat, last_t, last_len = points[-1]
    end_ms = Fraction(num_samples * 1000, sample_rate) - offset_ms
    k = max(1, ceil((end_ms - last_t) / last_len) + 1)
    points.append((last_beat + k, last_t + k * last_len, last_len))

    anchors = []
    for b, t, length in points:
        s = ms_to_sample(t, sample_rate, offset_ms)
        if anchors and s <= anchors[-1]["sample"]:
            warnings.append(f"anchor at {float(t):.1f} ms dropped: not after the previous one")
            continue
        anchors.append(
            {
                "beat": fraction_to_beat(b),
                "sample": s,
                "display_bpm": f"{float(60000 / length):.3f}",
            }
        )
    return {
        "kind": "piecewise_constant",
        "anchors": anchors,
        "time_signatures": sigs,
        "warnings": warnings,
    }


def objects(
    bm: Beatmap, sample_rate: int, offset_ms: Fraction = Fraction(0)
) -> list[tuple[int, int | None, HitObject]]:
    """(start sample, duration in samples or None, object) for every hit object."""
    out = []
    for h in bm.hit_objects:
        s = ms_to_sample(h.time_ms, sample_rate, offset_ms)
        dur = None
        if h.end_ms is not None and h.end_ms > h.time_ms:
            dur = ms_to_sample(h.end_ms, sample_rate, offset_ms) - s
        out.append((s, dur if dur and dur > 0 else None, h))
    return out


def star_rating(bm: Beatmap) -> float | None:
    """The 'Version' line often names the difficulty; generators also write star ratings."""
    v = bm.metadata.get("Version", "")
    try:
        return float(v.split()[0])
    except (ValueError, IndexError):
        return None
