"""Golden packages and reader conformance cases (tests/fixtures/beatmap/).

Any implementation of an m2m-beatmap reader, in any language, can test itself against
tests/fixtures/beatmap/conformance.json:

- golden packages exported from synthetic charts (Tier A and spec/example.chart.json; no
  audio): a reader must load every map and reproduce each map's `core_sha256`. `derived`
  (format 1.1) is song_34 with the shape proposed in docs/tracks/G/derivation-contract.diff:
  drum-piece charts, kit notes linked to their piece notes, whole-song notes linked to the
  instrument notes they came from, a synthetic vocals part and synthetic pitch lines (a
  reader must load them, `check_links` must pass, band slots must name maps);
- small cases derived from the example package: a newer minor version with unknown fields
  everywhere (must load, same notes), a newer major version, a wrong format name, a map whose
  bytes do not match the manifest's sha256, a hold without an end, a lane out of range (must
  each be rejected at the stated stage). `split_v1` (format 1.1) is song_34 in the shape
  track C's split_v1 writes (drum-piece charts, whole-song charts derived from the instrument
  charts, every derived note naming its source): the links come from the chart, and the
  vocals mark their own sync point. `keys` (format 1.1) is `split_v1` with its whole-song
  tiers on 4 keys as split_v1's default writes them (m2m.keys, rule `pattern`; lanes scheme
  `keys`): a chord is several notes on one event, each on its own lane at the event's time
  (one core line each), and a chord key links its part's note only at the key's own time.

core_sha256 of a map: SHA-256 of UTF-8 text with one line per note, in file order,
"<time_ms> <lane> <type> <end_time_ms or ->\\n".

    python -m m2m.beatmap.conformance --write    # rebuild after a deliberate format change
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import shutil
import sys
from pathlib import Path

import numpy as np

from m2m.beatmap import FORMAT_VERSION
from m2m.beatmap.export import ExportOptions, _write, dumps, export_package
from m2m.jsonio import read_json
from m2m.paths import repo_root
from m2m.timebase import TempoMap, beat_to_fraction, fraction_to_beat

ROOT = repo_root()  # the fixtures are the checkout's (M2M_REPO when the package is installed)
FIXTURES = ROOT / "tests" / "fixtures" / "beatmap"
# name -> (canonical chart relative to the repository, title)
GOLDEN = {
    "example": ("spec/example.chart.json", "m2m-chart example"),
    "song_34": ("tests/fixtures/beatmap/song_34/chart.json", "Tier A song_34"),
    "song_tempo_change": (
        "tests/fixtures/beatmap/song_tempo_change/chart.json",
        "Tier A song_tempo_change",
    ),
    "derived": (
        "tests/fixtures/beatmap/derived/chart.json",
        "Tier A song_34, derived (format 1.1: links, pieces, vocals, pitch lines)",
    ),
    "split_v1": (
        "tests/fixtures/beatmap/split_v1/chart.json",
        "Tier A song_34, split_v1's derived charts (format 1.1: piece charts and links from "
        "the derivation, the vocals' own sync point)",
    ),
    "keys": (
        "tests/fixtures/beatmap/keys/chart.json",
        "Tier A song_34, split_v1's derived charts with the whole-song tiers on 4 keys "
        "(scheme keys, rule pattern: chords as several notes on one event)",
    ),
}
PIECES = ("kick", "snare", "hihat", "tom", "cymbal")


def core_lines(notes: list[dict]) -> str:
    return "".join(
        f"{n['time_ms']} {n['lane']} {n['type']} "
        f"{n['end_time_ms'] if n['type'] == 'hold' else '-'}\n"
        for n in notes
    )


def core_sha256(notes: list[dict]) -> str:
    return hashlib.sha256(core_lines(notes).encode("utf-8")).hexdigest()


def slim_chart(chart: dict) -> dict:
    """A fixture copy of a pipeline chart: only events some chart note references."""
    used = {n["event"] for c in chart["charts"] for n in c["notes"]}
    used |= {m for c in chart["charts"] for n in c["notes"] for m in n.get("merged_events", [])}
    out = copy.deepcopy(chart)
    out["events"] = [e for e in chart["events"] if e["id"] in used]
    return out


def derived_chart(chart: dict, until_s: float = 6.0) -> dict:
    """song_34's first `until_s` seconds of notes in the shape of
    docs/tracks/G/derivation-contract.diff (synthetic, for the conformance suite; not a
    selector's output):

    - drum-piece charts `drums.<piece>.<tier>`: each kit chart's notes of that piece; every
      kit note then names its piece note (`from`);
    - a vocals part: copies of bass.expert's events on the vocals stem two octaves up (same
      samples and beats), charted as vocals.expert (all), hard (3 of 4), normal (1 of 2) and
      easy (1 of 4);
    - every whole-song note names the instrument note of its event: the same tier first, then
      the hardest tier that plays it; none where no instrument chart plays it."""
    c = copy.deepcopy(chart)
    cut = round(until_s * int(c["audio"]["sample_rate"]))
    c["events"] = [e for e in c["events"] if e["sample"] < cut]
    events = {e["id"]: e for e in c["events"]}
    for x in c["charts"]:
        x["notes"] = [n for n in x["notes"] if n["event"] in events]
        for n in x["notes"]:
            if "merged_events" in n:
                n["merged_events"] = [m for m in n["merged_events"] if m in events]
                if not n["merged_events"]:
                    del n["merged_events"]
    kit_charts = [x for x in c["charts"] if x.get("instrument") == "drums"]
    pieces = []
    for kit in kit_charts:
        for piece in PIECES:
            notes = [n for n in kit["notes"] if events[n["event"]]["class"] == piece]
            if not notes:
                continue
            pid = f"drums.{piece}.{kit['tier']}"
            pieces.append(
                {
                    **{k: v for k, v in kit.items() if k not in ("id", "notes", "lanes")},
                    "id": pid,
                    "piece": piece,
                    "notes": [_piece_note(n, piece, events) for n in notes],
                }
            )
            for n in notes:
                n["from"] = {"chart": pid, "event": n["event"]}
    bass = next(x for x in c["charts"] if x["id"] == "bass.expert")
    vocal_events = []
    for n in bass["notes"]:
        e = copy.deepcopy(events[n["event"]])
        e["id"] = "v" + e["id"][1:]
        e["stem"], e["class"] = "vocals", "vocal_note"
        e["pitch_midi"] = int(e["pitch_midi"]) + 24
        vocal_events.append(e)
    c["events"] = sorted(c["events"] + vocal_events, key=lambda e: (e["sample"], e["id"]))
    vocals = []
    every = {"easy": 4, "normal": 2, "hard": None, "expert": 1}
    for tier, level in (("easy", 2), ("normal", 4), ("hard", 7), ("expert", 9)):
        keep = []
        for i, (n, e) in enumerate(zip(bass["notes"], vocal_events, strict=True)):
            if (every[tier] and i % every[tier] == 0) or (every[tier] is None and i % 4 != 3):
                keep.append(
                    {
                        **{k: v for k, v in n.items() if k != "merged_events"},
                        "event": e["id"],
                        "lane": None,
                    }
                )
        vocals.append(
            {
                **{
                    k: v
                    for k, v in bass.items()
                    if k not in ("id", "notes", "lanes", "tier", "level")
                },
                "id": f"vocals.{tier}",
                "instrument": "vocals",
                "tier": tier,
                "level": level,
                "notes": keep,
            }
        )
    c["charts"] = c["charts"] + pieces + vocals
    inst = [x for x in c["charts"] if x.get("instrument") and not x.get("piece")]
    for full in (x for x in c["charts"] if not x.get("instrument")):
        order = sorted(inst, key=lambda x: (x["tier"] != full["tier"], -x["level"], x["id"]))
        for n in full["notes"]:
            src = next(
                (x for x in order if any(m["event"] == n["event"] for m in x["notes"])), None
            )
            if src is not None:
                n["from"] = {"chart": src["id"], "event": n["event"]}
    # Valid under the canonical shape proposed in docs/tracks/G/derivation-contract.diff.
    c.setdefault("validation", {})["fixture"] = (
        "m2m.beatmap.conformance.derived_chart: Tier A song_34 with drum-piece charts, "
        "derived-from links and a synthetic vocals part. Not a selector's output."
    )
    return c


def split_v1_chart(chart: dict, until_s: float = 6.0) -> dict:
    """song_34's first `until_s` seconds in the shape split_v1 writes with `piece_charts` and
    `mix_rule` (track C; m2m.backends.derive; synthetic, for the conformance suite; the rules
    are simplified and this is not a selector's output):

    - the drum-piece charts of `derived_chart` (`drums.<piece>.<tier>`, `piece`), every tier
      of a piece (an empty one where the kit plays none of it, as split_v1 writes them), and
      each `drums.<tier>`'s notes naming their piece note (`from`);
    - the vocals part of `derived_chart`, which `sync_convention.per_instrument` says marks the
      vowel onset (`perceptual_attack`);
    - the whole-song chart of each tier made from that tier's instrument charts: per position
      one source note (a hold first, then drums, bass, vocals), the others' events merged, its
      `from` naming the source; a long note stops at the next position, and is a tap when less
      than a beat is left; time basis measured, as its sources'. Both derived kinds write
      `stats.rule`."""
    c = derived_chart(chart, until_s)
    c.pop("validation", None)
    for e in c["events"]:
        if e["stem"] == "vocals":
            e["source"] = "events.bp_attack"
    events = {e["id"]: e for e in c["events"]}
    kits = [x for x in c["charts"] if x.get("instrument") == "drums" and not x.get("piece")]
    for kit in kits:
        kit["stats"] = {**kit["stats"], "rule": "layered"}
    have = {x["id"]: x for x in c["charts"] if x.get("piece")}
    for piece in dict.fromkeys(x["piece"] for x in have.values()):
        like = next(x for x in have.values() if x["piece"] == piece)
        for kit in kits:
            pid = f"drums.{piece}.{kit['tier']}"
            if pid not in have:
                c["charts"].append(
                    {**like, "id": pid, "tier": kit["tier"], "level": kit["level"], "notes": []}
                )
    inst = [x for x in c["charts"] if x.get("instrument") and not x.get("piece")]
    order = {"drums": 0, "bass": 1, "vocals": 2}
    for full in (x for x in c["charts"] if not x.get("instrument")):
        at: dict = {}
        for x in (x for x in inst if x["tier"] == full["tier"]):
            for n in x["notes"]:
                b = beat_to_fraction(events[n["event"]]["beat"])
                at.setdefault(b, []).append((order[x["instrument"]], x["id"], n))
        beats = sorted(at)
        notes, parts = [], {}
        for i, b in enumerate(beats):
            cands = sorted(at[b], key=lambda t: (t[2]["type"] != "hold", t[0], t[2]["event"]))
            _o, source, src = cands[0]
            part = source.split(".")[0]
            note = {"event": src["event"], "type": "tap", "lane": None}
            if src["type"] == "hold":
                end = beat_to_fraction(src["end_beat"])
                if i + 1 < len(beats) and beats[i + 1] < end:
                    end = beats[i + 1]  # it stops at the next note
                if end - b >= 1:
                    note["type"], note["end_beat"] = "hold", fraction_to_beat(end)
            merged = list(src.get("merged_events", []))
            for _o2, _p, x in cands[1:]:
                merged += [x["event"], *x.get("merged_events", [])]
            merged = list(dict.fromkeys(m for m in merged if m != src["event"]))
            if merged:
                note["merged_events"] = merged
            note["from"] = {"chart": source, "event": src["event"]}
            notes.append(note)
            parts[part] = parts.get(part, 0) + 1
        notes.sort(key=lambda n: (events[n["event"]]["sample"], n["event"]))
        full["notes"] = notes
        full["time_basis"] = "measured"
        full["selector"] = "select.split_v1"
        full["stats"] = {
            **full["stats"],
            "notes": len(notes),
            "holds": sum(1 for n in notes if n["type"] == "hold"),
            "rule": "layered",
            "parts": dict(sorted(parts.items())),
        }
    c["sync_convention"]["per_instrument"] = {
        "vocals": {
            "reference": "perceptual_attack",
            "bias_ms": 0,
            "note": "synthetic fixture: the vocals part's times stand for vowel onsets",
        }
    }
    return c


def keys_chart(chart: dict, until_s: float = 6.0) -> dict:
    """`split_v1_chart` with every whole-song tier on 4 keys, as split_v1's default writes
    them (`keys: {rule: pattern}`; m2m.keys.assign, which only sets lanes and chords)."""
    from m2m import keys

    c = split_v1_chart(chart, until_s)
    sr = int(c["audio"]["sample_rate"])
    c["charts"] = [
        keys.assign(x, c["events"], c["tempo_map"], sr, {"rule": "pattern"}, c["charts"])
        if not x.get("instrument")
        else x
        for x in c["charts"]
    ]
    return c


def _piece_note(n: dict, piece: str, events: dict) -> dict:
    """A kit note as its piece chart's note: no lane, merged events of that piece only."""
    out = {**n, "lane": None}
    merged = [m for m in n.get("merged_events", []) if events[m]["class"] == piece]
    out.pop("merged_events", None)
    if merged:
        out["merged_events"] = merged
    return out


def synthetic_contour(chart: dict):
    """Pitch lines for the derived fixture's vocals: voiced over each vocals.expert note (to
    its end beat, or 300 ms), at its pitch with a 5.5 Hz vibrato of 30 cents; a frame every
    512 samples; no tracker (`tracker` "synthetic")."""
    from m2m.vocal_pitch import Contour

    sr = int(chart["audio"]["sample_rate"])
    n = int(chart["audio"]["num_samples"])
    tm = TempoMap(chart["tempo_map"]["anchors"])
    events = {e["id"]: e for e in chart["events"]}
    hop = 512
    frames = n // hop + 1
    f0 = np.zeros(frames)
    vox = next(x for x in chart["charts"] if x["id"] == "vocals.expert")
    for note in vox["notes"]:
        e = events[note["event"]]
        a = int(e["sample"])
        z = (
            tm.grid_sample(beat_to_fraction(note["end_beat"]))
            if note["type"] == "hold"
            else a + sr * 3 // 10
        )
        i0, i1 = -(-a // hop), min(frames, z // hop)
        t = (np.arange(i0, i1) * hop - a) / sr
        f0[i0:i1] = 440.0 * 2 ** ((e["pitch_midi"] + 0.3 * np.sin(2 * np.pi * 5.5 * t) - 69) / 12)
    voiced = f0 > 0
    return Contour(
        tracker="synthetic",
        sample_rate=sr,
        hop=hop,
        first=0,
        f0_hz=f0,
        voiced=voiced,
        confidence=np.where(voiced, 0.9, 0.1),
        bias_ms=0.0,
        bias_status="synthetic",
    )


def export_golden(name: str, out: Path) -> dict:
    src, title = GOLDEN[name]
    opts = ExportOptions(audio="none", title=title)
    if name == "derived":
        # `piece` and `from` are not in the canonical contract yet (the diff above), so the
        # fixture does not validate strictly.
        opts.allow_invalid = True
        opts.pitch_contour = synthetic_contour(read_json(ROOT / src))
    if name in ("split_v1", "keys"):
        opts.pitch = "off"  # no vocal stem; the derived package has the pitch lines
    res = export_package(ROOT / src, out, opts)
    return res.manifest


def _links_and_pitch(pkg_dir: Path) -> dict:
    """What a 1.1 reader must find beyond the maps: the number of derived-from links, and per
    pitch-line document its phrase and frame counts."""
    manifest = read_json(pkg_dir / "manifest.json")
    links = 0
    for e in manifest["maps"]:
        links += sum(1 for n in read_json(pkg_dir / e["file"])["notes"] if "from" in n)
    pitch = {}
    for e in manifest.get("pitch", []):
        doc = read_json(pkg_dir / e["file"])
        pitch[e["part"]] = {
            "phrases": len(doc["phrases"]),
            "frames": sum(len(ph["frames"]["sample"]) for ph in doc["phrases"]),
        }
    t = manifest["timing"]
    per = t.get("sync_per_part") or {}
    top = {"reference": t.get("sync_reference"), "bias_ms": t.get("sync_bias_ms", 0)}
    names = sorted({p["id"] for p in manifest.get("parts", [])} | set(per))
    sync = {
        p: {k: v for k, v in (per.get(p) or top).items() if k in ("reference", "bias_ms")}
        for p in names
    }
    return {"links": links, "pitch": pitch, "sync": sync}


def _expect_ok(pkg_dir: Path) -> dict:
    manifest = read_json(pkg_dir / "manifest.json")
    maps = {}
    for e in manifest["maps"]:
        doc = read_json(pkg_dir / e["file"])
        maps[e["id"]] = {
            "notes": len(doc["notes"]),
            "holds": sum(1 for n in doc["notes"] if n["type"] == "hold"),
            "lane_count": doc["lanes"]["count"],
            "core_sha256": core_sha256(doc["notes"]),
        }
    return maps


def _rewrite(pkg: Path, rel: str, doc: dict, fix_manifest: bool) -> None:
    sha, size = _write(pkg / rel, doc)
    if fix_manifest:
        m = read_json(pkg / "manifest.json")
        for f in m.get("files", []):
            if f["file"] == rel:
                f["sha256"], f["bytes"] = sha, size
        for e in m["maps"]:
            if e["file"] == rel:
                e["sha256"] = sha
        _write(pkg / "manifest.json", m)


def _with_unknown(doc: dict) -> dict:
    """A 1.7.0 document: unknown fields at every level a reader walks, and an extension."""
    doc = copy.deepcopy(doc)
    doc["format_version"] = "1.7.0"
    doc["added_in_1_7"] = {"anything": [1, 2, 3]}
    doc["ext"] = {"com.example.game": {"note": "readers ignore this"}}
    for key in ("maps", "notes", "beats", "timing_points", "sections"):
        for row in doc.get(key, []):
            if isinstance(row, dict):
                row["added_in_1_7"] = True
    if doc.get("document") == "map":
        doc["checks"].append({"check": "new_check_1_7", "severity": "info", "count": 1})
    return doc


def build_cases(golden_example: Path, out: Path) -> list[dict]:
    """Reader cases derived from the example package, written under `out`."""
    if out.exists():
        shutil.rmtree(out)
    cases = []
    example_maps = _expect_ok(golden_example)

    def fresh(name: str) -> Path:
        d = out / name
        shutil.copytree(golden_example, d)
        return d

    d = fresh("future_minor")
    for rel in ["song.json", *(e["file"] for e in read_json(d / "manifest.json")["maps"])]:
        _rewrite(d, rel, _with_unknown(read_json(d / rel)), fix_manifest=True)
    _write(d / "manifest.json", _with_unknown(read_json(d / "manifest.json")))
    cases.append(
        {
            "id": "future_minor",
            "package": "cases/future_minor",
            "expect": "ok",
            "why": "format 1.7.0 with unknown fields everywhere: a 1.x reader ignores them",
            "maps": example_maps,
        }
    )

    d = fresh("future_major")
    m = read_json(d / "manifest.json")
    m["format_version"] = "2.0.0"
    _write(d / "manifest.json", m)
    cases.append(
        {
            "id": "future_major",
            "package": "cases/future_major",
            "expect": "reject",
            "reason": "version",
            "stage": "manifest",
            "why": "format 2.0.0: another major version is not readable",
        }
    )

    d = fresh("wrong_format")
    m = read_json(d / "manifest.json")
    m["format"] = "some-other-format"
    _write(d / "manifest.json", m)
    cases.append(
        {
            "id": "wrong_format",
            "package": "cases/wrong_format",
            "expect": "reject",
            "reason": "format",
            "stage": "manifest",
            "why": "not an m2m-beatmap document",
        }
    )

    d = fresh("bad_checksum")
    rel = "maps/full.hard.json"
    doc = read_json(d / rel)
    doc["notes"][0]["time_ms"] += 1
    _rewrite(d, rel, doc, fix_manifest=False)
    cases.append(
        {
            "id": "bad_checksum",
            "package": "cases/bad_checksum",
            "expect": "reject",
            "reason": "checksum",
            "stage": "map",
            "map": "full.hard",
            "why": "the map's bytes do not match the manifest's sha256 (a reader that verifies)",
        }
    )

    d = fresh("hold_without_end")
    doc = read_json(d / rel)
    hold = next(n for n in doc["notes"] if n["type"] == "hold")
    del hold["end_time_ms"]
    _rewrite(d, rel, doc, fix_manifest=True)
    cases.append(
        {
            "id": "hold_without_end",
            "package": "cases/hold_without_end",
            "expect": "reject",
            "reason": "hold_end",
            "stage": "map",
            "map": "full.hard",
            "why": "a hold needs end_time_ms",
        }
    )

    d = fresh("lane_out_of_range")
    doc = read_json(d / rel)
    doc["notes"][0]["lane"] = doc["lanes"]["count"]
    _rewrite(d, rel, doc, fix_manifest=True)
    cases.append(
        {
            "id": "lane_out_of_range",
            "package": "cases/lane_out_of_range",
            "expect": "reject",
            "reason": "lane",
            "stage": "map",
            "map": "full.hard",
            "why": "lane must be below lanes.count",
        }
    )

    d = fresh("tap_with_end")
    doc = read_json(d / rel)
    tap = next(n for n in doc["notes"] if n["type"] == "tap")
    tap["end_time_ms"] = tap["time_ms"] + 100
    _rewrite(d, rel, doc, fix_manifest=True)
    cases.append(
        {
            "id": "tap_with_end",
            "package": "cases/tap_with_end",
            "expect": "ok",
            "why": "a tap carrying end_time_ms is still a tap: the end is ignored (core line '-')",
            "maps": _expect_ok(d),
        }
    )

    d = fresh("fractional_time")
    doc = read_json(d / rel)
    doc["notes"][0]["time_ms"] += 0.5
    _rewrite(d, rel, doc, fix_manifest=True)
    cases.append(
        {
            "id": "fractional_time",
            "package": "cases/fractional_time",
            "expect": "reject",
            "reason": "integer",
            "stage": "map",
            "map": "full.hard",
            "why": "times are integers: a reader refuses 1000.5 rather than round it",
        }
    )

    d = fresh("unknown_note_type")
    doc = read_json(d / rel)
    doc["notes"][0]["type"] = "slide"
    _rewrite(d, rel, doc, fix_manifest=True)
    cases.append(
        {
            "id": "unknown_note_type",
            "package": "cases/unknown_note_type",
            "expect": "reject",
            "reason": "note_type",
            "stage": "map",
            "map": "full.hard",
            "why": "note types are closed in 1.x (tap, hold): a new type needs a major version",
        }
    )

    d = fresh("path_escape")
    m = read_json(d / "manifest.json")
    entry = next(e for e in m["maps"] if e["id"] == "full.hard")
    entry["file"] = "../path_escape/" + entry["file"]  # exists: only the path check refuses it
    _write(d / "manifest.json", m)
    cases.append(
        {
            "id": "path_escape",
            "package": "cases/path_escape",
            "expect": "reject",
            "reason": "path",
            "stage": "map",
            "map": "full.hard",
            "why": "manifest paths are relative, with '/', and never contain '..'",
        }
    )
    return cases


def build_derived_cases(golden_derived: Path, out: Path) -> list[dict]:
    """Reader cases of format 1.1, derived from the `derived` package."""
    cases = []

    def fresh(name: str) -> Path:
        d = out / name
        shutil.copytree(golden_derived, d)
        return d

    d = fresh("dangling_link")
    rel = "maps/full.hard.json"
    doc = read_json(d / rel)
    linked = next(n for n in doc["notes"] if "from" in n)
    linked["from"]["event"] = "e99999"
    _rewrite(d, rel, doc, fix_manifest=True)
    cases.append(
        {
            "id": "dangling_link",
            "package": "cases/dangling_link",
            "expect": "reject",
            "reason": "link",
            "stage": "links",
            "why": "a derived-from link must name a note of another map (a reader that follows links)",
        }
    )

    d = fresh("band_unknown_map")
    m = read_json(d / "manifest.json")
    m["band"]["slots"][0]["maps"].append("drums.cowbell.expert")
    _write(d / "manifest.json", m)
    cases.append(
        {
            "id": "band_unknown_map",
            "package": "cases/band_unknown_map",
            "expect": "reject",
            "reason": "band",
            "stage": "manifest",
            "why": "a band slot names only maps of the package",
        }
    )

    d = fresh("pitch_unvoiced_with_pitch")
    rel = "pitch/vocals.json"
    doc = read_json(d / rel)
    f = doc["phrases"][0]["frames"]
    k = f["voiced"].index(0) if 0 in f["voiced"] else 0
    f["voiced"][k] = 0
    f["pitch"][k] = 60.0
    sha, size = _write(d / rel, doc)
    m = read_json(d / "manifest.json")
    for e in m["files"] + m["pitch"]:
        if e["file"] == rel:
            e["sha256"] = sha
            if "bytes" in e:
                e["bytes"] = size
    _write(d / "manifest.json", m)
    cases.append(
        {
            "id": "pitch_unvoiced_with_pitch",
            "package": "cases/pitch_unvoiced_with_pitch",
            "expect": "reject",
            "reason": "pitch",
            "stage": "pitch",
            "part": "vocals",
            "why": "a pitch frame has a pitch exactly when it is voiced",
        }
    )
    return cases


def build_sync_cases(golden: Path, out: Path) -> list[dict]:
    """Reader cases of format 1.1's sync points, derived from the `split_v1` package."""
    d = out / "sync_mismatch"
    shutil.copytree(golden, d)
    m = read_json(d / "manifest.json")
    row = next(p for p in m["parts"] if p["id"] == "vocals")
    row["sync"] = {"reference": "attack_start", "bias_ms": 0}
    _write(d / "manifest.json", m)
    return [
        {
            "id": "sync_mismatch",
            "package": "cases/sync_mismatch",
            "expect": "reject",
            "reason": "sync",
            "stage": "manifest",
            "why": "a part's sync point must be the timing block's for that part",
        }
    ]


def _put_bytes(pkg: Path, rel: str, data: bytes) -> None:
    """Write a file's bytes as they are (no encoding rules) and fix its manifest checksums,
    so only the bytes' own content is wrong."""
    path = pkg / rel
    if path.is_symlink():
        path.unlink()
    path.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    m = read_json(pkg / "manifest.json")
    for f in m.get("files", []):
        if f["file"] == rel:
            f["sha256"], f["bytes"] = sha, len(data)
    for e in m["maps"]:
        if e["file"] == rel:
            e["sha256"] = sha
    _write(pkg / "manifest.json", m)


def build_encoding_cases(golden_example: Path, out: Path) -> list[dict]:
    """Reader cases of format 1.2 (JSON encoding, limits, order, exact beats, ids, symbolic
    links, the audio's checksum), derived from the example package. Each breaks one rule and
    keeps every checksum right, so only that rule can refuse it."""
    cases = []
    rel = "maps/full.hard.json"
    text = dumps(read_json(golden_example / rel))

    def case(name: str, reason: str, stage: str, why: str, **extra) -> Path:
        d = out / name
        shutil.copytree(golden_example, d)
        cases.append(
            {
                "id": name,
                "package": f"cases/{name}",
                "expect": "reject",
                "reason": reason,
                "stage": stage,
                **({"map": "full.hard"} if stage == "map" else {}),
                **extra,
                "why": why,
            }
        )
        return d

    def edited(old: str, new: str) -> bytes:
        assert text.count(old) >= 1, old
        return text.replace(old, new, 1).encode("utf-8")

    d = case("byte_order_mark", "encoding", "map", "UTF-8 without a byte order mark")
    _put_bytes(d, rel, b"\xef\xbb\xbf" + text.encode("utf-8"))
    d = case("not_utf8", "encoding", "map", "a document is UTF-8 (here a lone 0xFF byte)")
    _put_bytes(d, rel, edited('"tier": "hard"', '"tier": "har~"').replace(b"har~", b"har\xff"))
    d = case("unpaired_surrogate", "encoding", "map", "a string holds no unpaired surrogate")
    _put_bytes(d, rel, edited('"tier": "hard"', '"tier": "hard\\ud800"'))
    d = case(
        "duplicate_member",
        "encoding",
        "manifest",
        "member names are unique within an object (parsers disagree on which value wins)",
    )
    m = (d / "manifest.json").read_text(encoding="utf-8")
    (d / "manifest.json").write_text(
        m.replace("{", '{"document": "manifest", ', 1), encoding="utf-8"
    )
    d = case("nan", "number", "map", "NaN is not JSON")
    _put_bytes(d, rel, edited('"strength": 0.95', '"strength": NaN'))
    d = case("overflow", "number", "map", "1e400 is not a finite double")
    _put_bytes(d, rel, edited('"strength": 0.95', '"strength": 1e400'))
    d = case("big_integer", "number", "map", "integers lie within +-(2^53 - 1)")
    _put_bytes(d, rel, edited('"sample": 18432', '"sample": 9007199254740993'))
    d = case("long_string", "limit", "map", "a string is at most 65536 bytes in UTF-8")
    _put_bytes(
        d, rel, edited('"tier": "hard"', '"tier": "hard", "ext": {"x": "' + "a" * 65537 + '"}')
    )
    d = case("deep_nesting", "limit", "map", "arrays and objects nest at most 64 deep")
    _put_bytes(
        d,
        rel,
        edited('"tier": "hard"', '"tier": "hard", "ext": {"x": ' + "[" * 64 + "]" * 64 + "}"),
    )
    d = case("out_of_order", "order", "map", "notes are sorted by time")
    doc = read_json(golden_example / rel)
    doc["notes"][1], doc["notes"][2] = doc["notes"][2], doc["notes"][1]
    _put_bytes(d, rel, dumps(doc).encode("utf-8"))
    d = case("beat_not_canonical", "beat", "map", "exact beats are in canonical form")
    _put_bytes(d, rel, edited('"beat": [1, 1, 2]', '"beat": [1, 2, 4]'))
    d = case("version_malformed", "version", "manifest", "format_version is MAJOR.MINOR.PATCH")
    m = read_json(d / "manifest.json")
    m["format_version"] = "1.2"
    _write(d / "manifest.json", m)
    d = case("duplicate_map_id", "duplicate", "manifest", "map ids are unique in a package")
    m = read_json(d / "manifest.json")
    m["maps"][1]["id"] = m["maps"][0]["id"]
    _write(d / "manifest.json", m)
    d = case(
        "symlink_escape",
        "symlink",
        "map",
        "no file is read through a symbolic link leaving the package (this one names the "
        "example package's own map, whose checksum matches)",
    )
    (d / rel).unlink()
    (d / rel).symlink_to(Path("../../../example/package") / rel)
    d = case(
        "audio_checksum",
        "checksum",
        "audio",
        "the audio's bytes are checked against the manifest before use (the bytes here are "
        "not audio: a reader does not decode them)",
    )
    m = read_json(d / "manifest.json")
    data = b"RIFF not audio, only bytes to check"
    m["audio"].update(file="audio.wav", encoding="wav", sha256="0" * 64)
    m["files"].append({"file": "audio.wav", "sha256": "0" * 64, "bytes": len(data)})
    (d / "audio.wav").write_bytes(data)
    _write(d / "manifest.json", m)
    return cases


def build(fixtures: Path = FIXTURES) -> dict:
    """Every golden package and case under `fixtures`, and conformance.json."""
    derived = fixtures / "derived" / "chart.json"
    derived.parent.mkdir(parents=True, exist_ok=True)
    derived.write_text(
        dumps(derived_chart(read_json(fixtures / "song_34" / "chart.json"))), encoding="utf-8"
    )
    v3 = fixtures / "split_v1" / "chart.json"
    v3.parent.mkdir(parents=True, exist_ok=True)
    v3.write_text(
        dumps(split_v1_chart(read_json(fixtures / "song_34" / "chart.json"))), encoding="utf-8"
    )
    kc = fixtures / "keys" / "chart.json"
    kc.parent.mkdir(parents=True, exist_ok=True)
    kc.write_text(
        dumps(keys_chart(read_json(fixtures / "song_34" / "chart.json"))), encoding="utf-8"
    )
    golden = []
    for name in GOLDEN:
        pkg = fixtures / name / "package"
        if pkg.exists():
            shutil.rmtree(pkg)
        export_golden(name, pkg)
        golden.append(
            {
                "id": name,
                "package": f"{name}/package",
                "expect": "ok",
                "why": f"golden export of {GOLDEN[name][0]}",
                "maps": _expect_ok(pkg),
                **_links_and_pitch(pkg),
            }
        )
    cases = build_cases(fixtures / "example" / "package", fixtures / "cases")
    cases += build_derived_cases(fixtures / "derived" / "package", fixtures / "cases")
    cases += build_sync_cases(fixtures / "split_v1" / "package", fixtures / "cases")
    cases += build_encoding_cases(fixtures / "example" / "package", fixtures / "cases")
    doc = {
        "about": "m2m-beatmap reader conformance (src/m2m/beatmap/conformance.py). A reader "
        "loads each package's manifest, then each listed map; a 1.1 reader also loads each "
        "pitch-line document ('pitch': phrases and frames per part) and checks every "
        "derived-from link ('links': how many). 'reject' cases must fail at 'stage' "
        "(manifest, map, pitch, links, or from 1.2 audio: checking the audio file's sha256), "
        "for 'reason' (version, format, checksum, hold_end, lane, integer, note_type, path, "
        "band, pitch, link, sync; from 1.2 encoding, number, limit, order, beat, duplicate, "
        "symlink). 'sync': each part's sync point (reference, bias_ms), which a 1.1 reader "
        "returns for the part. core_sha256: SHA-256 of one line per note, "
        "'<time_ms> <lane> <type> <end_time_ms or ->\\n'. The limits on a document's size "
        "(64 MiB) and on notes per map (1,000,000) are too large for fixtures: each reference "
        "reader's own tests check them.",
        "format_version": FORMAT_VERSION,
        "cases": golden + cases,
    }
    (fixtures / "conformance.json").write_text(dumps(doc), encoding="utf-8")
    return doc


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--write", action="store_true", help="rebuild tests/fixtures/beatmap")
    p.add_argument(
        "--slim",
        nargs=2,
        metavar=("CHART", "OUT"),
        help="write a fixture copy of a pipeline chart (unreferenced events dropped)",
    )
    a = p.parse_args(argv)
    if a.slim:
        Path(a.slim[1]).parent.mkdir(parents=True, exist_ok=True)
        Path(a.slim[1]).write_text(dumps(slim_chart(read_json(a.slim[0]))), encoding="utf-8")
        return 0
    if a.write:
        doc = build()
        print(f"{len(doc['cases'])} cases written to {FIXTURES}")
        return 0
    p.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
