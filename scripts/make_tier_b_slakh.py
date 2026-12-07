#!/usr/bin/env python3
"""Tier B tempo dataset from BabySlakh (track T).

BabySlakh (Zenodo record 4603870, CC BY 4.0) holds the first 20 Slakh2100 songs: Lakh MIDI
files rendered with sampled instruments, mixed at 16 kHz. The MIDI gives an exact tempo map,
so the beat grid of each mix is known exactly, up to the renderer's constant latency (which
shows up as a constant signed offset across songs, reported, not subtracted).

Writes <out>/index.json and <out>/<track>/truth.chart.json in the Tier A layout, so
`m2m bench --dataset <out>` runs on it. Truth holds the tempo map and time signatures only
(`events` is empty: this is a tempo dataset). Conventions, the same as the pipeline's:

- map beats are quarter notes; a time signature nn/2^dd has nn * 4 / 2^dd beats per bar
  (songs with a fractional bar length, e.g. 7/8, are left out);
- beat 0 is the first bar line at or after the first note-on of any instrument;
- anchors at beat 0, at every tempo change after it, and at the last beat in the audio;
  anchor samples are exact MIDI times rounded to the nearest sample;
- a song is `soft` (reported, not gated) when its performance does not follow the MIDI grid
  (grid_stats: on_grid < 0.6) or when it sits on a triplet grid (triplet_only >= 0.25).

Usage: scripts/make_tier_b_slakh.py SRC_DIR OUT_DIR   (SRC_DIR = extracted babyslakh_16k)
"""

from __future__ import annotations

import hashlib
import json
import struct
import sys
from fractions import Fraction
from pathlib import Path

import soundfile as sf

GENERATOR_VERSION = "0.2.0"
ON_GRID_MIN = 0.6  # below this the song is soft (not gated): its truth is loose
TRIPLET_MAX = 0.25  # at or above this the song is soft: quarter vs dotted quarter is open


def _vlq(data: bytes, i: int) -> tuple[int, int]:
    v = 0
    while True:
        b = data[i]
        i += 1
        v = (v << 7) | (b & 0x7F)
        if not b & 0x80:
            return v, i


def parse_midi(path: Path) -> dict:
    """Tempo changes, time signatures and note-on ticks of a standard MIDI file."""
    data = path.read_bytes()
    if data[:4] != b"MThd":
        raise ValueError("not a MIDI file")
    hlen = struct.unpack(">I", data[4:8])[0]
    _fmt, ntrk, division = struct.unpack(">HHH", data[8:14])
    if division & 0x8000:
        raise ValueError("SMPTE time division is not supported")
    i = 8 + hlen
    tempos, sigs, notes = [], [], []
    for _ in range(ntrk):
        if data[i : i + 4] != b"MTrk":
            raise ValueError("bad track chunk")
        tlen = struct.unpack(">I", data[i + 4 : i + 8])[0]
        j, end = i + 8, i + 8 + tlen
        tick, status = 0, 0
        while j < end:
            delta, j = _vlq(data, j)
            tick += delta
            b = data[j]
            if b == 0xFF:
                mtype = data[j + 1]
                n, j = _vlq(data, j + 2)
                body = data[j : j + n]
                j += n
                if mtype == 0x51 and n == 3:
                    tempos.append((tick, int.from_bytes(body, "big")))
                elif mtype == 0x58 and n >= 2:
                    sigs.append((tick, body[0], body[1]))
                elif mtype == 0x2F:
                    break
                continue
            if b in (0xF0, 0xF7):
                n, j = _vlq(data, j + 1)
                j += n
                continue
            if b & 0x80:
                status = b
                j += 1
            kind = status & 0xF0
            nbytes = 1 if kind in (0xC0, 0xD0) else 2
            args = data[j : j + nbytes]
            j += nbytes
            if kind == 0x90 and len(args) == 2 and args[1] > 0:
                notes.append(tick)
        i = end
    return {"division": division, "tempos": tempos, "sigs": sigs, "notes": sorted(notes)}


def tick_seconds(tempos: list[tuple[int, int]], division: int):
    """tick -> exact seconds (Fraction) under the MIDI tempo map."""
    tempos = sorted(tempos)
    if not tempos or tempos[0][0] != 0:
        tempos = [(0, 500000), *tempos]
    clean = []
    for t, us in tempos:  # later event at the same tick wins
        if clean and clean[-1][0] == t:
            clean[-1] = (t, us)
        else:
            clean.append((t, us))
    starts = [Fraction(0)]
    for (t0, us0), (t1, _) in zip(clean[:-1], clean[1:], strict=True):
        starts.append(starts[-1] + Fraction(t1 - t0, division) * Fraction(us0, 1_000_000))

    def f(tick: int) -> Fraction:
        k = 0
        while k + 1 < len(clean) and clean[k + 1][0] <= tick:
            k += 1
        t0, us = clean[k]
        return starts[k] + Fraction(tick - t0, division) * Fraction(us, 1_000_000)

    return f, clean


def bar_lines(sigs, division: int, last_tick: int) -> tuple[list[int], list[tuple[int, int]]]:
    """Bar-line ticks and (tick, beats per bar) entries; beats are quarter notes."""
    sigs = sorted(sigs) or [(0, 4, 2)]
    if sigs[0][0] != 0:
        sigs = [(0, 4, 2), *sigs]
    entries = []
    for t, nn, dd in sigs:
        bpb = Fraction(nn * 4, 2**dd)
        if bpb.denominator != 1:
            raise ValueError(f"time signature {nn}/{2**dd}: fractional bar length")
        if entries and entries[-1][0] == t:
            entries[-1] = (t, int(bpb))
        else:
            entries.append((t, int(bpb)))
    lines, k = [], 0
    tick = 0
    while tick <= last_tick:
        while k + 1 < len(entries) and entries[k + 1][0] <= tick:
            k += 1
        lines.append(tick)
        tick += entries[k][1] * division
    return lines, entries


def grid_stats(midi: dict, tempos: list[tuple[int, int]]) -> dict:
    """How closely the performance follows the MIDI grid. Many Lakh MIDI files are played
    freely against a nominal tempo map; their grid is not a millisecond truth.

    on_grid: share of note-ons within max(5 ms, 1 tick) of a 16th or 16th-triplet position;
    triplet_only: share on the 16th-triplet grid but off the 16th grid (shuffle and 12/8
    feel, where the beat level is ambiguous); median_off_ms: median distance to that grid."""
    div = midi["division"]
    notes = midi["notes"]
    if not notes:
        return {"on_grid": 0.0, "triplet_only": 0.0, "median_off_ms": None}
    on, trip, offs = 0, 0, []
    for tick in notes:
        us = next(u for t, u in reversed(tempos) if t <= tick) if tempos else 500000
        ms_per_tick = us / 1000.0 / div
        tol = max(5.0, ms_per_tick)
        d16 = abs(tick - round(tick * 4 / div) * div / 4) * ms_per_tick
        d12 = abs(tick - round(tick * 6 / div) * div / 6) * ms_per_tick
        offs.append(min(d16, d12))
        on += min(d16, d12) <= tol
        trip += d12 <= tol < d16
    offs.sort()
    return {
        "on_grid": round(on / len(notes), 3),
        "triplet_only": round(trip / len(notes), 3),
        "median_off_ms": round(offs[len(offs) // 2], 2),
    }


def beat_list(fr: Fraction) -> list[int]:
    whole = fr.numerator // fr.denominator
    rest = fr - whole
    return [whole, rest.numerator, rest.denominator]


def make_truth(track_dir: Path) -> dict:
    midi = parse_midi(track_dir / "all_src.mid")
    info = sf.info(str(track_dir / "mix.wav"))
    sr, n = info.samplerate, info.frames
    div = midi["division"]
    sec, tempos = tick_seconds(midi["tempos"], div)
    if not midi["notes"]:
        raise ValueError("no notes")
    first_note = midi["notes"][0]
    last_tick = max(midi["notes"][-1], first_note) + 64 * div
    lines, entries = bar_lines(midi["sigs"], div, last_tick)
    b0_tick = next(t for t in lines if t >= first_note)

    def sample_of(tick: int) -> int:
        return round(sec(tick) * sr)

    # last integer beat inside the audio
    end_tick = b0_tick
    while sample_of(end_tick + div) <= n - 1:
        end_tick += div
    anchor_ticks = [b0_tick] + [t for t, _ in tempos if b0_tick < t < end_tick] + [end_tick]
    anchors = []
    for t in anchor_ticks:
        beat = Fraction(t - b0_tick, div)
        a = {"beat": beat_list(beat), "sample": sample_of(t)}
        anchors.append(a)
    for a, b in zip(anchors[:-1], anchors[1:], strict=True):
        db = Fraction(b["beat"][0]) + Fraction(b["beat"][1], b["beat"][2])
        db -= Fraction(a["beat"][0]) + Fraction(a["beat"][1], a["beat"][2])
        a["display_bpm"] = f"{60 * sr * float(db) / (b['sample'] - a['sample']):.3f}"
    ts = []
    for t, bpb in entries:
        if t <= b0_tick:
            ts = [{"beat": [0, 0, 1], "numerator": bpb, "denominator": 4}]
        elif t < end_tick:
            ts.append(
                {"beat": beat_list(Fraction(t - b0_tick, div)), "numerator": bpb, "denominator": 4}
            )
    bpms = [60_000_000 / us for t, us in tempos if t < end_tick]
    return {
        "format": "m2m-chart/0.1",
        "audio": {"sample_rate": sr, "num_samples": n, "source": {"file": "mix.wav"}},
        "tempo_map": {
            "kind": "piecewise_constant",
            "anchors": anchors,
            "time_signatures": ts,
            "confidence": 1.0,
            "warnings": [],
        },
        "sections": [],
        "events": [],
        "charts": [],
        "case": {
            "n_tempo_changes": len(anchors) - 2,
            "bpm_min": min(bpms),
            "bpm_max": max(bpms),
            "beats_per_bar": [e[1] for e in entries],
            "first_note_s": float(sec(first_note)),
            "beat0_s": float(sec(b0_tick)),
            **grid_stats(midi, tempos),
        },
    }


def main(src: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    items, cases, skipped = [], {}, {}
    for td in sorted(p for p in src.iterdir() if p.is_dir() and (p / "all_src.mid").exists()):
        try:
            truth = make_truth(td)
        except ValueError as e:
            skipped[td.name] = str(e)
            continue
        (out / td.name).mkdir(exist_ok=True)
        (out / td.name / "truth.chart.json").write_text(json.dumps(truth, indent=1) + "\n")
        c = truth["case"]
        reasons = []
        if c["on_grid"] < ON_GRID_MIN:
            reasons.append(f"performance off the MIDI grid (on_grid {c['on_grid']:.2f})")
        if c["triplet_only"] >= TRIPLET_MAX:
            reasons.append(f"triplet grid, beat level ambiguous ({c['triplet_only']:.2f})")
        soft = bool(reasons)
        cases[td.name] = {"kind": "song", "soft": soft, "soft_reason": "; ".join(reasons), **c}
        rel = Path("..") / src.name / td.name / "mix.wav"
        items.append(
            {
                "id": f"{td.name}/wav16k",
                "case": td.name,
                "variant": "wav16k",
                "file": str(rel),
                "truth": f"{td.name}/truth.chart.json",
                "kind": "song",
                "soft": soft,
            }
        )
    ids = sorted(i["id"] for i in items)
    index = {
        "dataset": f"tier_b_babyslakh@{GENERATOR_VERSION}",
        "tier": "B",
        "generator_version": GENERATOR_VERSION,
        "source": "BabySlakh (Zenodo 4603870), CC BY 4.0",
        "cases": cases,
        "skipped": skipped,
        "items": items,
        "items_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
    }
    (out / "index.json").write_text(json.dumps(index, indent=1) + "\n")
    print(f"{len(items)} items, {len(skipped)} skipped: {skipped}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
