"""Track G: drum-piece maps, filter against per-piece selection (docs/tracks/G.md).

For each chart (a `split` profile chart.json), per drum piece (kick, snare, hihat, tom,
cymbal) and tier:

- A, filter: the notes of the kit chart `drums.<tier>` whose piece is that piece (what
  `m2m export` writes);
- B, per-piece selection: the `split` profile's selector (split_v1, its own parameters)
  replayed offline with the piece as the instrument: only that piece's drum events form the
  group, so each tier's density target is relative to the piece's own activity (SPLIT_TIERS'
  fractions and caps), with heuristic_v1's phrases, subsets and hold planner;
- B+pin: B, with the kick's easy tier at the default's easy target (1.5 notes per second), as
  the kit's easy tier is (split_v1 `tier_targets`), so the kick keeps the default's easy 808s.

The replay is checked first: with the whole drum group it must reproduce the chart's own
drums.* charts note for note, so B differs from A only by the grouping.

Selection is the selector's job (invariant 2): B is measured here, offline, to decide whether
the canonical charts should carry per-piece charts; the exporter only ever filters.

    python scripts/g_piece_variants.py CHART.json [...] --out results.json
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from m2m.backends.select_split import SplitSelector
from m2m.beatmap.checks import DEFAULT_GAP_MS, check_map, map_stats
from m2m.beatmap.export import ms
from m2m.jsonio import read_json
from m2m.pipeline import load_profile
from m2m.split import DRUM_LANES
from m2m.stages import StageInputs
from m2m.timebase import TempoMap, beat_to_fraction

PIECES = tuple(DRUM_LANES)
OTHER = "drums_not_this_piece"  # stem given to the other pieces' events (not grouped)


@dataclass
class Song:
    name: str
    chart: dict
    sr: int
    n: int
    tm: TempoMap
    by_id: dict


def load(path: Path, name: str) -> Song:
    c = read_json(path)
    return Song(
        name,
        c,
        c["audio"]["sample_rate"],
        c["audio"]["num_samples"],
        TempoMap(c["tempo_map"]["anchors"]),
        {e["id"]: e for e in c["events"]},
    )


def selector(**over) -> SplitSelector:
    spec = load_profile("split").select
    return SplitSelector({**spec.params, **over})


def replay(song: Song, events: list[dict], sel: SplitSelector) -> list[dict]:
    c = song.chart
    inp = StageInputs(
        audio=SimpleNamespace(sample_rate=song.sr, num_samples=song.n),
        audio_meta={},
        work_dir=Path(tempfile.gettempdir()),
        tempo_map=c["tempo_map"],
        events=events,
        sections=c.get("sections", []),
    )
    with tempfile.TemporaryDirectory() as d:
        return sel.select(inp, Path(d))


def notes_of(song: Song, chart: dict) -> list[dict]:
    """Export-style notes (sample, lane, type, end_sample, event, merged) of a chart."""
    out = []
    for n in chart["notes"]:
        e = song.by_id[n["event"]]
        s = (
            song.tm.grid_sample(beat_to_fraction(e["beat"]))
            if chart["time_basis"] == "grid"
            else int(e["sample"])
        )
        row = {"sample": s, "time_ms": ms(s, song.sr), "lane": n["lane"], "type": n["type"]}
        row["event"] = n["event"]
        row["merged"] = list(n.get("merged_events", []))
        if n["type"] == "hold":
            row["end_sample"] = song.tm.grid_sample(beat_to_fraction(n["end_beat"]))
            row["end_time_ms"] = ms(row["end_sample"], song.sr)
        out.append(row)
    out.sort(key=lambda x: (x["sample"], x["lane"], x["event"]))
    return out


def piece_of(song: Song, note: dict) -> str | None:
    names = list(PIECES)
    if note["lane"] is not None and note["lane"] < len(names):
        return names[note["lane"]]
    cls = song.by_id[note["event"]]["class"]
    return cls if cls in DRUM_LANES else None


def kit_charts(song: Song) -> dict[str, dict]:
    return {
        c["tier"]: c
        for c in song.chart["charts"]
        if c.get("instrument") == "drums" or c["id"].startswith("drums.")
    }


def check_replay(song: Song) -> bool:
    """The whole drum group replayed gives the chart's own drums.* charts."""
    got = {
        c["tier"]: c
        for c in replay(
            song, song.chart["events"], selector(instruments=["drums"], mix_charts=False)
        )
    }
    want = kit_charts(song)
    if set(got) != set(want):
        return not want and not got
    return all(got[t]["notes"] == want[t]["notes"] for t in want)


def variant_a(song: Song) -> dict[str, dict[str, list[dict]]]:
    """piece -> tier -> notes (lane 0)."""
    out: dict[str, dict[str, list[dict]]] = {p: {} for p in PIECES}
    for tier, c in kit_charts(song).items():
        notes = notes_of(song, c)
        for p in PIECES:
            out[p][tier] = [{**n, "lane": 0} for n in notes if piece_of(song, n) == p]
    return out


def variant_b(song: Song, kick_pin: bool) -> dict[str, dict[str, list[dict]]]:
    out: dict[str, dict[str, list[dict]]] = {p: {} for p in PIECES}
    tiers = list(kit_charts(song))
    for p in PIECES:
        evs = []
        for e in song.chart["events"]:
            if e["stem"] == "drums" and e["class"] != p:
                e = {**e, "stem": OTHER}
            evs.append(e)
        pin = {"drums": {"easy": 1.5}} if (kick_pin and p == "kick") else {}
        charts = replay(
            song, evs, selector(instruments=["drums"], mix_charts=False, tier_targets=pin)
        )
        got = {c["tier"]: c for c in charts}
        for t in tiers:
            c = got.get(t)
            out[p][t] = [{**n, "lane": 0} for n in notes_of(song, c)] if c else []
    return out


def measure(song: Song, maps: dict[str, dict[str, list[dict]]], gap_ms: float) -> list[dict]:
    kit = {t: notes_of(song, c) for t, c in kit_charts(song).items()}
    order = sorted(kit, key=lambda t: kit_charts(song)[t]["level"])
    rows = []
    for p, tiers in maps.items():
        if not any(tiers.values()):
            continue  # the piece is absent from the song
        for i, t in enumerate(order):
            notes = tiers.get(t, [])
            st = map_stats(notes, song.sr, song.n)
            checks = {c["check"]: c["count"] for c in check_map(notes, song.sr, song.n, gap_ms)}
            ev = {n["event"] for n in notes}
            nxt = tiers.get(order[i + 1], []) if i + 1 < len(order) else None
            plays = {e for n in (nxt or []) for e in (n["event"], *n["merged"])}
            kit_ev = {n["event"] for n in kit[t] if piece_of(song, n) == p}
            kit_holds = sum(1 for n in kit[t] if n["type"] == "hold" and piece_of(song, n) == p)
            rows.append(
                {
                    "song": song.name,
                    "piece": p,
                    "tier": t,
                    "index": i,
                    "notes": st["notes"],
                    "nps": st["nps"],
                    "nps_song": round(st["notes"] / (song.n / song.sr), 4),
                    "peak_nps": st["peak_nps"],
                    "min_gap_ms": st["min_lane_gap_ms"],
                    "short_gaps": checks.get("short_gap", 0),
                    "in_hold": checks.get("note_in_hold", 0),
                    "holds": st["holds"],
                    "kit_holds": kit_holds,
                    "subset_next": None if nxt is None else ev <= plays,
                    "same_as_next": None if nxt is None else ev == {n["event"] for n in nxt},
                    "in_kit": (len(ev & kit_ev) / len(ev)) if ev else None,
                    "kit_notes": len(kit_ev),
                }
            )
    return rows


def dataset_of(song: str) -> str:
    return song.split("/")[0] if "/" in song else song


def summarise(results: dict, min_notes: int = 16) -> str:
    """Markdown tables per dataset: the variants side by side.

    Only pieces whose hardest tier has at least `min_notes` notes count (the exporter's
    presence rule for piece maps), per variant."""
    import statistics as st

    out = []
    variants = list(results["rows"])
    sets = sorted({dataset_of(r["song"]) for r in results["rows"]["A"]})
    for ds in sets:
        out.append(f"\n#### {ds}\n")
        out.append(
            "| Variant | piece sets | empty maps | tiers equal to the next | easy/expert notes "
            "(median) | nps easy / normal / hard / expert (median) | kick holds kept, easy "
            "(all tiers) | short gaps < 60 ms | subset of next | notes in the kit map |"
        )
        out.append("|---|---|---|---|---|---|---|---|---|---|")
        for v in variants:
            rows = [r for r in results["rows"][v] if dataset_of(r["song"]) == ds]
            groups: dict = {}
            for r in rows:
                groups.setdefault((r["song"], r["piece"]), []).append(r)
            keep = {
                k: sorted(g, key=lambda r: r["index"])
                for k, g in groups.items()
                if max(r["notes"] for r in g) >= min_notes
            }
            maps = [r for g in keep.values() for r in g]
            if not maps:
                out.append(f"| {v} | 0 | | | | | | | | |")
                continue
            empty = sum(r["notes"] == 0 for r in maps)
            pairs = [r for r in maps if r["same_as_next"] is not None]
            same = sum(r["same_as_next"] for r in pairs)
            sub = sum(r["subset_next"] for r in pairs)
            ratios = [g[0]["notes"] / g[-1]["notes"] for g in keep.values() if g[-1]["notes"]]
            nps = []
            for i in range(4):
                vals = [g[i]["nps"] for g in keep.values() if len(g) > i]
                nps.append(f"{st.median(vals):.2f}" if vals else "-")
            kick = [r for r in maps if r["piece"] == "kick"]
            ke = [r for r in kick if r["index"] == 0]
            kh = sum(r["holds"] for r in ke), sum(r["kit_holds"] for r in ke)
            ka = sum(r["holds"] for r in kick), sum(r["kit_holds"] for r in kick)
            gaps = sum(r["short_gaps"] for r in maps)
            ink = [r["in_kit"] for r in maps if r["in_kit"] is not None]
            out.append(
                f"| {v} | {len(keep)} | {empty} of {len(maps)} | {same} of {len(pairs)} | "
                f"{st.median(ratios):.2f} | {' / '.join(nps)} | {kh[0]} of {kh[1]} "
                f"({ka[0]} of {ka[1]}) | {gaps} | {sub} of {len(pairs)} | "
                f"{st.mean(ink):.3f} |"
            )
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("charts", nargs="+", help="NAME=PATH or PATH (name: parent directory)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--gap-ms", type=float, default=DEFAULT_GAP_MS)
    ap.add_argument("--summary", action="store_true", help="print tables of an --out file")
    a = ap.parse_args(argv)
    if a.summary:
        print(summarise(json.loads(Path(a.out).read_text())))
        return 0
    results = {"replay_ok": {}, "rows": {"A": [], "B": [], "B+pin": []}}
    for spec in a.charts:
        name, _, path = spec.rpartition("=")
        path = Path(path)
        song = load(path, name or path.parent.name)
        if not kit_charts(song):
            print(f"{song.name}: no drums charts", file=sys.stderr)
            continue
        ok = check_replay(song)
        results["replay_ok"][song.name] = ok
        if not ok:
            print(
                f"{song.name}: replay does not reproduce the drums charts; skipped", file=sys.stderr
            )
            continue
        results["rows"]["A"] += measure(song, variant_a(song), a.gap_ms)
        results["rows"]["B"] += measure(song, variant_b(song, False), a.gap_ms)
        results["rows"]["B+pin"] += measure(song, variant_b(song, True), a.gap_ms)
        print(f"{song.name}: ok", file=sys.stderr)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(results, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
