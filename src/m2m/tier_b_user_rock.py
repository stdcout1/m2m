"""Tier B on the human's recordings of the rock shortlist, timed by their GigaMIDI files (track B).

The recordings are private: they stay in shared/datasets/user_songs/rock/, and this builder
writes only under shared/datasets/tier_b_user_rock/ (never committed, never copied out of
shared/). The MIDI files are GigaMIDI's (CC BY-NC 4.0), listed in
shared/datasets/gigamidi/rock_shortlist.json.

For each recording:

1. **Which song.** `pairs.json` beside the recordings ({"file name": "md5"}) says; without
   one, the file name must contain exactly one shortlist title (m2m.tier_b_gigamidi.title_key).
2. **Canonical audio.** Stage 0 decodes the recording (m2m.stage0.run) into the item's
   folder: every time below is a sample of that FLAC (invariant 1).
3. **Alignment** (m2m.align): the MIDI rendered whole with Fluid R3, DTW from the rendering
   to the recording, and the local onset passes (m2m.align.refine_map). Each note takes the
   map's time: per-onset refinement on the recording (`--refine-drums`) gains at 5 and 10 ms
   on drums but loses at 20 ms, the tolerances this truth is scored at (docs/tracks/B.md,
   "The aligner"). An alignment that fails
   `align.accept` (the arrangements differ) gets no truth; case.json says why.
4. **Truth:** one event per MIDI note-on, at the aligner's time; source `truth.aligned_midi`,
   which splitmetrics counts as loose (20 and 50 ms only), because docs/tracks/B.md measures
   the aligner's precision on renders and on RWC-P and finds it short of the 5 and 10 ms
   tolerances. `timing_confidence` is 0.5 for a refined onset and 0.3 for one at the map's
   time. The tempo map has an anchor on every MIDI beat, mapped onto the
   recording; time signatures are the MIDI's.

Usage: python -I -m m2m.tier_b_user_rock build [--in DIR] [--out DIR] [--refine-drums]
"""

from __future__ import annotations

import argparse
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import align, align_eval, lattice, midifile, stage0, synth
from m2m import audio as audio_io
from m2m import tier_b_gigamidi as tg
from m2m.jsonio import read_json, sha256_json, write_json
from m2m.paths import datasets_dir
from m2m.tier_b_slakh_split import TickClock, bar_entries, bar_lines
from m2m.timebase import fraction_to_beat
from m2m.validate import validate

BUILDER_VERSION = "0.2.0"
DATASET = "tier_b_user_rock"
SOURCE = "truth.aligned_midi"
AUDIO_EXT = {".flac", ".wav", ".mp3", ".m4a", ".ogg", ".opus", ".aac", ".aiff", ".aif"}
R_SOUNDFONT = "fluidr3_gm"


def match_recordings(in_dir: Path, shortlist: list[dict]) -> tuple[dict[Path, dict], list[str]]:
    files = sorted(p for p in in_dir.iterdir() if p.suffix.lower() in AUDIO_EXT)
    pairs_file = in_dir / "pairs.json"
    pairs = read_json(pairs_file) if pairs_file.exists() else {}
    by_md5 = {s["md5"]: s for s in shortlist}
    out, problems = {}, []
    for f in files:
        if f.name in pairs:
            s = by_md5.get(pairs[f.name])
            if s is None:
                problems.append(f"{f.name}: pairs.json names {pairs[f.name]}, not on the shortlist")
            else:
                out[f] = s
            continue
        key = tg.title_key(f.stem)
        hits = [
            s for s in shortlist if tg.title_key(s["title"]) and tg.title_key(s["title"]) in key
        ]
        if len(hits) == 1:
            out[f] = hits[0]
        else:
            problems.append(
                f"{f.name}: {'no' if not hits else len(hits)} shortlist titles in the name; "
                "add it to pairs.json"
            )
    return out, problems


def aligned_tempo_map(
    song, clock, start_s: Fraction, tmap: align.TimeMap, n_x: int
) -> tuple[dict, int]:
    """Anchors on every MIDI beat from the first bar line before the first note, mapped onto
    the recording; returns (tempo map, beat-0 tick)."""
    entries = bar_entries(song.sigs, song.division)
    lines = bar_lines(entries, song.division, song.last_tick)
    b0 = tg.first_bar_line(lines, min(nt.on for nt in song.notes))
    div = song.division
    anchors = []
    t = b0
    while t <= song.last_tick + div:
        r = float((clock.seconds(t) - start_s) * tg.SR)
        x = int(round(float(tmap(r))))
        if x > n_x - 1:
            break
        if not anchors or x > anchors[-1]["sample"]:
            anchors.append({"beat": fraction_to_beat(Fraction(t - b0, div)), "sample": x})
        t += div
    if len(anchors) < 2:
        raise ValueError("the recording holds no whole beat")
    for a, b in zip(anchors[:-1], anchors[1:], strict=True):
        db = Fraction(b["beat"][0]) + Fraction(b["beat"][1], b["beat"][2])
        db -= Fraction(a["beat"][0]) + Fraction(a["beat"][1], a["beat"][2])
        a["display_bpm"] = f"{60 * tg.SR * float(db) / (b['sample'] - a['sample']):.3f}"
    sigs = []
    for tick, bpb in entries:
        if tick <= b0:
            sigs = [{"beat": [0, 0, 1], "numerator": bpb, "denominator": 4}]
        elif (tick - b0) % div == 0:
            sigs.append(
                {
                    "beat": fraction_to_beat(Fraction(tick - b0, div)),
                    "numerator": bpb,
                    "denominator": 4,
                }
            )
    doc = {
        "kind": "piecewise_constant",
        "anchors": anchors,
        "time_signatures": sigs,
        "confidence": 0.5,
        "warnings": ["beats are the MIDI's, mapped onto the recording by m2m.align"],
    }
    return doc, b0


def build_case(
    rec: Path, entry: dict, midi: bytes, out_root: Path, refine: frozenset = frozenset()
) -> dict:
    md5 = entry["md5"]
    case_id = md5[:12]
    d = out_root / case_id
    d.mkdir(parents=True, exist_ok=True)
    meta = stage0.run(rec, d)
    pcm, sr = audio_io.read_pcm16(d / stage0.CANONICAL_NAME)
    if sr != tg.SR:
        raise ValueError(f"{rec.name}: {sr} Hz; the renders are {tg.SR} Hz")
    n_x = int(pcm.shape[0])
    yx = pcm.astype(np.float32).mean(axis=1) / 32768.0
    song = midifile.parse(midi)
    clock = TickClock(song.tempos, song.division)
    start_s, _n, yr, rows = align_eval.render_whole(song, R_SOUNDFONT)
    al = align.coarse_align(yr, yx, tg.SR)
    why = align.accept(al.diagnostics)
    case = {
        "id": case_id,
        "builder_version": BUILDER_VERSION,
        "md5": md5,
        "artist": entry.get("artist"),
        "title": entry.get("title"),
        "recording": {"filename": rec.name, "sha256": meta["audio"]["source"]["sha256"]},
        "render": {"soundfont": R_SOUNDFONT, "start_s_in_midi": float(start_s)},
        "refine_parts": sorted(refine),
        "diagnostics": al.diagnostics,
        "rejected_because": why,
    }
    if why:
        write_json(d / "case.json", case)
        return case
    onsets = align_eval.group_onsets(rows, tg.SR)
    placed = align.place_onsets(onsets, yr, yx, al.tmap, tg.SR, parts=refine)
    tm_doc, b0 = aligned_tempo_map(song, clock, start_s, al.tmap, n_x)
    by_index = {r["note_index"]: r for r in rows}
    evs = []
    for o, p in zip(onsets, placed, strict=True):
        slope = al.tmap.slope(o.t_r, tg.SR)
        for idx, off in zip(o.members, o.offsets, strict=True):
            s = int(round(p.t_x + off * slope))
            if not 0 <= s < n_x:
                continue
            r = by_index[idx]
            evs.append((s, r, p, slope))
    evs.sort(key=lambda e: (e[0], e[1]["stem"], e[1]["class"], e[1].get("pitch_midi", -1)))
    snapper = lattice.Snapper(tm_doc, tg.SR, lattice.settings(None), n_x)
    snaps = snapper.snap_all([e[0] for e in evs])
    events, detail = [], []
    for i, ((s, r, p, slope), (beat, dv, residual, on_grid)) in enumerate(
        zip(evs, snaps, strict=True)
    ):
        ev = {
            "id": f"t{i:05d}",
            "sample": s,
            # the MIDI note-on carried by the map, before the attack and the refinement
            "raw_sample": min(n_x - 1, max(0, int(round(float(al.tmap(r["midi_sample"])))))),
            "beat": fraction_to_beat(beat),
            "snap_divisor": dv,
            "residual_samples": residual,
            "on_grid": on_grid,
        }
        if r.get("duration_samples"):
            ev["duration_samples"] = max(
                1, min(n_x - 1 - s, int(round(r["duration_samples"] * slope)))
            )
        ev.update({"stem": r["stem"], "class": r["class"]})
        if r.get("pitch_midi") is not None:
            ev["pitch_midi"] = int(r["pitch_midi"])
        ev.update(
            {
                "strength": float(r["strength"]),
                "confidence": 1.0,
                "timing_confidence": 0.5 if p.refined else 0.3,
                "timing_source": "detector",
                "source": SOURCE,
            }
        )
        events.append(ev)
        detail.append([ev["id"], r["note_index"], bool(p.refined), round(p.coarse_x, 1)])
    truth = {
        "format": "m2m-chart/0.1",
        "comment": f"Tier B (track B) {case_id}: the human's recording of {entry.get('artist')} - "
        f"{entry.get('title')}, timed by GigaMIDI {md5} aligned with m2m.align "
        f"(m2m.tier_b_user_rock {BUILDER_VERSION}). Private: never commit or copy out of shared/.",
        "audio": meta["audio"],
        "sync_convention": {
            "reference": "attack_start",
            "bias_ms": 0,
            "note": "Each note's attack start on the MIDI rendering, carried onto the recording "
            "by the aligner (docs/tracks/B.md, 'The aligner', for its measured precision).",
        },
        "tempo_map": tm_doc,
        "sections": [],
        "events": events,
        "charts": [],
        "provenance": {
            "pipeline": {
                "name": "m2m.tier_b_user_rock",
                "version": BUILDER_VERSION,
                "profile": DATASET,
                "config_sha256": sha256_json(
                    {
                        "md5": md5,
                        "soundfont": R_SOUNDFONT,
                        "align": {k: getattr(align, k) for k in ("HOP", "SMOOTH_S", "SEARCH_MS")},
                    }
                ),
            },
            "models": {
                SOURCE: {
                    "name": "GigaMIDI note aligned to the recording (m2m.align)",
                    "version": BUILDER_VERSION,
                    "role": "ground truth",
                    "license": tg.LICENSE,
                }
            },
            "created_utc": synth.GENERATED_UTC,
        },
    }
    errors = validate(truth, strict=True, snap_tolerance_ms=synth.TAU_MS)
    if errors:
        raise AssertionError(f"truth for {case_id} does not validate: {errors[:5]}")
    write_json(d / "truth.chart.json", truth)
    write_json(
        d / "truth_detail.json",
        {"fields": ["id", "note_index", "refined", "coarse_sample"], "events": detail},
    )
    counts: dict[str, int] = {}
    for e in events:
        counts[e["stem"]] = counts.get(e["stem"], 0) + 1
    case.update(
        {
            "beat0_tick": b0,
            "events_by_part": dict(sorted(counts.items())),
            "refined_share": round(float(np.mean([p.refined for p in placed])), 4),
            "notes_outside_recording": len(rows) - len(events),
        }
    )
    write_json(d / "case.json", case)
    return case


def build(in_dir: Path, out_root: Path, refine: frozenset = frozenset()) -> int:
    shortlist = read_json(tg.GIGAMIDI / "rock_shortlist.json")
    recs, problems = match_recordings(in_dir, shortlist)
    for p in problems:
        print(p, file=sys.stderr)
    if not recs:
        print(f"no recordings matched in {in_dir}", file=sys.stderr)
        return 1
    data = tg.midi_bytes([s["md5"] for s in recs.values()])
    out_root.mkdir(parents=True, exist_ok=True)
    items, cases = [], {}
    for rec, entry in recs.items():
        case = build_case(rec, entry, data[entry["md5"]], out_root, refine)
        cases[case["id"]] = {k: case.get(k) for k in ("md5", "artist", "title", "rejected_because")}
        print(
            f"{case['id']} {entry['artist']} - {entry['title']}: "
            + (
                f"REJECTED ({'; '.join(case['rejected_because'])})"
                if case["rejected_because"]
                else f"{sum(case['events_by_part'].values())} events, refined {case['refined_share']:.2f}"
            ),
            flush=True,
        )
        if not case["rejected_because"]:
            items.append(
                {
                    "id": f"{case['id']}/flac",
                    "case": case["id"],
                    "variant": "flac",
                    "file": f"{case['id']}/{stage0.CANONICAL_NAME}",
                    "truth": f"{case['id']}/truth.chart.json",
                    "kind": "user_recording_aligned",
                    "soft": False,
                }
            )
    index = {
        "dataset": f"{DATASET}@{BUILDER_VERSION}",
        "tier": "B",
        "generator_version": BUILDER_VERSION,
        "license": "private recordings (the human's; never commit or copy out of shared/); "
        f"MIDI {tg.LICENSE} (GigaMIDI)",
        "cases": cases,
        "items": items,
        "items_sha256": sha256_json(items),
    }
    write_json(out_root / "index.json", index)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -I -m m2m.tier_b_user_rock")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--in", dest="in_dir", default=str(datasets_dir() / "user_songs" / "rock"))
    b.add_argument("--out", default=str(datasets_dir() / DATASET))
    b.add_argument(
        "--refine-drums", action="store_true", help="refine drum onsets on the recording"
    )
    a = ap.parse_args(argv)
    return build(Path(a.in_dir), Path(a.out), align.REFINE_PARTS if a.refine_drums else frozenset())


if __name__ == "__main__":
    raise SystemExit(main())
