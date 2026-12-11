"""Track H, the scorecard's per-instrument family on the Clone Hero set (docs/tracks/H/instrument.md).

  python scripts/track_h/instrument_report.py humans   # the Clone Hero tiers against each other
  python scripts/track_h/instrument_report.py truth    # pYIN on the true vocal stems vs the charts
  python scripts/track_h/instrument_report.py ours     # our runs (work_ch) vs the charts
  python scripts/track_h/instrument_report.py cymbals  # the pad mapping on the true drum stems
  python scripts/track_h/instrument_report.py summary  # the tables (markdown, aggregates only)

Rows go to shared/cache/track_h/track-h-sc-instrument/ (per song, never note lists). Our charts
are the runs' own chart.json (the run's profile, no replay). Light CPU only: pYIN on a 60 s
stem is about 30 s, cached by content in shared/cache/pitch.
"""

from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from m2m import closeness as cl
from m2m.metrics import bootstrap_ci
from m2m.paths import shared_dir
from m2m.scorecard import closeness as sc_close
from m2m.scorecard import core, instrument
from m2m.scorecard.run import pairings, part_tiers

SHARED = shared_dir()
CH = SHARED / "datasets" / "tier_h_ch"
WORK = SHARED / "cache" / "track_h" / "work_ch"
OUT = SHARED / "cache" / "track_h" / "track-h-sc-instrument"
TOLS = cl.TOLERANCES_MS
INSTRUMENTS = ("drums", "bass", "guitar", "piano", "vocals")


def read(path: Path, tries: int = 5):
    for k in range(tries):
        try:
            return json.loads(Path(path).read_text())
        except json.JSONDecodeError:
            if k == tries - 1:
                raise
            time.sleep(2)


def items() -> list[dict]:
    return read(CH / "index.json")["items"]


def song_of(it: dict, chart_doc: dict | None = None) -> tuple[core.Song, dict]:
    doc = read(CH / it["human"])
    s = core.song(CH, it, chart_doc)
    s.extra["human_doc"] = doc
    return s, doc


def write_rows(name: str, rows: list[dict]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(rows, indent=1))
    print(f"{len(rows)} rows -> {OUT / name}.json")


# ------------------------------------------------------------------------------------ #
# The Clone Hero tiers against each other
# ------------------------------------------------------------------------------------ #


def cmd_humans() -> None:
    rows = []
    for it in items():
        song, doc = song_of(it)
        hs = core.humans(doc)
        sr = song.sample_rate
        for inst in INSTRUMENTS:
            g = sorted(
                [h for h in hs if h.instrument == inst], key=lambda h: (h.level or 0, len(h))
            )
            for a, b in zip(g, g[1:], strict=False):
                r = cl.song(
                    {"start": a.start, "end": a.end},
                    {"start": b.start, "end": b.end},
                    sr,
                    span=instrument._span(b, sr),
                )
                row = {"item": it["id"], "split": it["split"], "instrument": inst}
                row.update(pair=f"{a.tier}-{b.tier}", f1={t: r[f"f1_{t}ms"] for t in TOLS})
                row.update(hold_precision=r["hold_precision"], hold_recall=r["hold_recall"])
                row.update(holds_easier=r["holds_ours"], holds_harder=r["holds_human"])
                rows.append(row)
        pc = instrument.drum_pad_ceiling(hs, song)
        if pc:
            rows.append({"item": it["id"], "split": it["split"], "instrument": "drums-pads", **pc})
    write_rows("humans", rows)


# ------------------------------------------------------------------------------------ #
# pYIN on the true vocal stems
# ------------------------------------------------------------------------------------ #


def cmd_truth() -> None:
    from m2m import vocal_pitch as vp

    rows = []
    for it in items():
        stem = CH / it["id"] / "stems" / "vocals.flac"
        song, doc = song_of(it)
        vox = [h for h in core.humans(doc) if h.instrument == "vocals"]
        if not vox or not stem.exists():
            continue
        song.extra["pitch_contour"] = vp.track_file(stem, instrument.PITCH_TRACKER)
        d = instrument.vocal_pitch_detail(vox[0], song)
        rows.append({"item": it["id"], "split": it["split"], **d})
    write_rows("truth_pitch", rows)


# ------------------------------------------------------------------------------------ #
# Our runs
# ------------------------------------------------------------------------------------ #


def runs() -> dict[str, Path]:
    log = WORK / "runs.jsonl"
    out = {}
    if not log.exists():
        return out
    for line in log.read_text().splitlines():
        r = json.loads(line)
        work = SHARED.parent / r.get("work", "")
        if r.get("ok") and (work / "chart.json").exists():
            out[r["item"]] = work
    return out


def cmd_ours() -> None:
    rows, conf = [], defaultdict(lambda: np.zeros((5, 5), dtype=np.int64))
    fine_labels = ("kick", "snare", "hihat", "tom", "cymbal")
    fine_h = ("kick", "snare", "hihat", "ride", "crash", "tom")
    fine = defaultdict(lambda: np.zeros((len(fine_labels) + 1, len(fine_h) + 1), dtype=np.int64))
    have = runs()
    for it in items():
        if it["id"] not in have:
            continue
        work = have[it["id"]]
        chart_doc = read(work / "chart.json")
        song, doc = song_of(it, chart_doc)
        song.extra["work_dir"] = work
        sr = song.sample_rate
        hs = core.humans(doc)
        parts = {
            c["id"]: core.from_ours(c, chart_doc["events"], chart_doc["tempo_map"], sr)
            for c in chart_doc["charts"]
            if c.get("instrument")
        }
        base = {
            "item": it["id"],
            "split": it["split"],
            "profile": chart_doc["provenance"]["pipeline"].get("profile"),
            "git_sha": chart_doc["provenance"]["pipeline"].get("git_sha"),
            "select": chart_doc["provenance"]["models"].get("select.split_v1"),
        }
        rows.append({**base, "kind": "maps", "maps": sorted(parts)})
        for inst in INSTRUMENTS:
            tiers = part_tiers(parts, inst)
            g = [h for h in hs if h.instrument == inst]
            for h, how, tier in pairings(tiers, g, sr):
                o = tiers[tier]
                v = sc_close.close(o, h, song)
                v.update(instrument.drum_pads(o, h, song))
                try:
                    v.update(instrument.vocal_pitch(o, h, song))
                except Exception as e:  # noqa: BLE001 - a missing stem is reported, not fatal
                    v["pitch_error"] = repr(e)[:200]
                r = cl.song(
                    {"start": o.start, "end": o.end},
                    {"start": h.start, "end": h.end},
                    sr,
                    span=instrument._span(h, sr),
                )
                v.update(holds_ours=r["holds_ours"], holds_human=r["holds_human"])
                rows.append(
                    {
                        **base,
                        "kind": "pair",
                        "instrument": inst,
                        "pairing": how,
                        "tier": tier,
                        "human_tier": h.tier,
                        "values": v,
                    }
                )
                if inst == "drums" and how == "name" and instrument._song_is_pro(song):
                    hp = instrument.human_pads(h, instrument._attrs(h, song))
                    span = instrument._span(h, sr)
                    conf[tier] += instrument.pad_confusion(
                        o.start, instrument.our_pads(o), h.start, hp, sr, span
                    )
                    hpf = instrument.human_pads(h, instrument._attrs(h, song), fine=True)
                    fine[tier] += _fine_confusion(o, hpf, h, sr, span, fine_labels, fine_h)
            if inst == "vocals" and g and "pitch_contour" in song.extra:
                d = instrument.vocal_pitch_detail(g[0], song)
                rows.append({**base, "kind": "pitch", **d})
        print(it["id"], "scored", flush=True)
    rows.append(
        {
            "kind": "confusion",
            "labels": [*instrument.PADS, "none"],
            "by_tier": {t: m.tolist() for t, m in conf.items()},
        }
    )
    rows.append(
        {
            "kind": "confusion_fine",
            "rows": [*fine_labels, "none"],
            "cols": [*fine_h, "none"],
            "by_tier": {t: m.tolist() for t, m in fine.items()},
        }
    )
    write_rows("ours", rows)


def _fine_confusion(o, hpf, h, sr, span, rows_l, cols_l) -> np.ndarray:
    """Our five pieces against their six (pad_confusion's rule on the finer labels)."""
    op = instrument.our_pads(o, fine=True)
    m = np.zeros((len(rows_l) + 1, len(cols_l) + 1), dtype=np.int64)
    ri = {p: i for i, p in enumerate(rows_l)}
    ci = {p: i for i, p in enumerate(cols_l)}
    for hs, os_ in instrument._pad_pairs(o.start, op, h.start, hpf, sr, span):
        same = {"hihat": "hihat", "tom": "tom", "kick": "kick", "snare": "snare", "cymbal": "crash"}
        hit = {p for p in os_ if same.get(p) in hs}
        for p in hit:
            m[ri[p], ci[same[p]]] += 1
        ro = sorted(os_ - hit, key=ri.get)
        rh = sorted(hs - {same[p] for p in hit}, key=ci.get)
        for k in range(max(len(ro), len(rh))):
            m[ri[ro[k]] if k < len(ro) else -1, ci[rh[k]] if k < len(rh) else -1] += 1
    return m


# ------------------------------------------------------------------------------------ #
# The pad mapping on the true drum stems
# ------------------------------------------------------------------------------------ #


def cmd_cymbals() -> None:
    """Per Clone Hero cymbal lane (Expert, a lone cymbal at its onset), how long the true drum
    stem's high band (5 to 16 kHz) rings: its level 150 to 300 ms after the hit against 0 to
    30 ms. A closed hi-hat dies at once, a crash rings on: if yellow is the hi-hat and green
    the crash, green rings longer."""
    from scipy.signal import butter, sosfilt

    from m2m import audio as audio_io

    rows = []
    for it in items():
        stem = CH / it["id"] / "stems" / "drums.flac"
        doc = read(CH / it["human"])
        c = next(
            (c for c in doc["charts"] if c["mode"] == "ch-drums" and c["difficulty"] == "Expert"),
            None,
        )
        if c is None or not stem.exists():
            continue
        pcm, sr = audio_io.read_pcm16(stem)
        x = pcm.astype(np.float64).mean(axis=1) / 32768.0
        y = sosfilt(butter(4, [5000, 16000], btype="band", fs=sr, output="sos"), x) ** 2
        cum = np.concatenate([[0.0], np.cumsum(y)])

        def level(a, b, cum=cum):
            n = len(cum) - 1
            a, b = min(max(0, a), n), min(n, b)
            return (cum[b] - cum[a]) / max(1, b - a)

        by_t = defaultdict(list)
        for n in c["notes"]:
            by_t[n[0]].append(n)
        ring = defaultdict(list)
        for t, ns in by_t.items():
            cyms = [n for n in ns if n[1] in (2, 3, 4) and (n[6] or {}).get("cymbal")]
            if len(cyms) != 1:
                continue
            nxt = min((u for u in by_t if u > t), default=t + sr)
            if nxt - t < int(0.3 * sr):
                continue  # the next hit would ring into the window
            a = level(t, t + int(0.03 * sr))
            b = level(t + int(0.15 * sr), t + int(0.3 * sr))
            if a > 0:
                ring[cyms[0][1]].append(10 * np.log10(max(b, 1e-20) / a))
        rows.append(
            {
                "item": it["id"],
                "ring_db": {str(k): float(np.median(v)) for k, v in ring.items() if len(v) >= 3},
                "n": {str(k): len(v) for k, v in ring.items()},
            }
        )
    write_rows("cymbals", rows)


# ------------------------------------------------------------------------------------ #
# Tables
# ------------------------------------------------------------------------------------ #


def fmt(v, ci=None, d=3):
    if v is None:
        return "–"
    s = f"{v:.{d}f}"
    return s + (f" [{ci[0]:.{d}f}, {ci[1]:.{d}f}]" if ci else "")


def per_song_mean(rows, key):
    by = defaultdict(list)
    for r in rows:
        v = r["values"].get(key) if "values" in r else r.get(key)
        if v is not None and np.isfinite(v):
            by[r["item"]].append(float(v))
    return {i: float(np.mean(v)) for i, v in by.items()}


def cell(rows, key, d=3):
    ps = per_song_mean(rows, key)
    if not ps:
        return "–"
    v = list(ps.values())
    return f"{fmt(float(np.mean(v)), bootstrap_ci(v), d)} ({len(v)})"


def cmd_summary() -> None:
    hum = read(OUT / "humans.json") if (OUT / "humans.json").exists() else []
    print("## Clone Hero tiers against each other (adjacent difficulties, easier in our place)\n")
    print("| instrument | pair | songs | F1 5 | F1 10 | F1 20 | F1 50 | hold P | hold R |")
    print("|---|---|---|---|---|---|---|---|---|")
    for inst in INSTRUMENTS:
        for pair in ("easy-normal", "normal-hard", "hard-expert"):
            rs = [r for r in hum if r["instrument"] == inst and r.get("pair") == pair]
            if not rs:
                continue
            f1 = [cell([{"item": r["item"], "v": r["f1"][str(t)]} for r in rs], "v") for t in TOLS]
            hp = cell(rs, "hold_precision")
            hr = cell(rs, "hold_recall")
            print(
                f"| {inst} | {pair} | {len({r['item'] for r in rs})} | {' | '.join(f1)} | {hp} | {hr} |"
            )
    pads = [r for r in hum if r["instrument"] == "drums-pads"]
    if pads:
        print(
            "\nDrum pads between adjacent Clone Hero tiers (mean over the song's adjacent pairs):\n"
        )
        print("| key | value [95 % interval] (songs) |")
        print("|---|---|")
        for k in ("close_drum_pad_ceiling_agreement", "close_drum_pad_ceiling_recall"):
            print(f"| `{k}` | {cell(pads, k)} |")
        for pad in instrument.PADS:
            vals = " / ".join(
                cell(pads, f"close_piece_ceiling_f1_{t}ms@{pad}").split(" (")[0].split(" [")[0]
                for t in TOLS
            )
            print(
                f"| `close_piece_ceiling_f1_{{5,10,20,50}}ms@{pad}` | {vals} ({len(per_song_mean(pads, f'close_piece_ceiling_f1_50ms@{pad}'))}) |"
            )
    if (OUT / "truth_pitch.json").exists():
        tp = read(OUT / "truth_pitch.json")
        ok = [r for r in tp if r.get("voicing_f1") is not None]
        print(
            f"\n## pYIN on the true vocal stems ({len(tp)} songs; {len(ok)} with >= {instrument.MIN_PITCHED} pitched notes)\n"
        )
        print("| key | value [95 % interval] (songs) |")
        print("|---|---|")
        for k in (
            "voicing_f1",
            "voicing_precision",
            "voicing_recall",
            "cents_mad",
            "cents_mad_unshifted",
            "within_50c",
        ):
            print(f"| {k} | {cell(ok, k, 3 if 'cents' not in k else 1)} |")
        sh = [r.get("octave_shift") for r in ok if r.get("octave_shift") is not None]
        print(
            f"| octave shift != 0 | {sum(1 for s in sh if s)} of {len(sh)} (shifts {sorted(set(sh))}) |"
        )
    if (OUT / "ours.json").exists():
        rows = read(OUT / "ours.json")
        pr = [r for r in rows if r.get("kind") == "pair"]
        songs = sorted({r["item"] for r in rows if r.get("kind") == "maps"})
        print(
            f"\n## Ours ({len(songs)} songs scored; profile "
            f"{sorted({str(r['profile']) for r in rows if r.get('kind') == 'maps'})}, code "
            f"{sorted({str(r.get('git_sha')) for r in rows if r.get('kind') == 'maps'})})\n"
        )
        maps = defaultdict(int)
        for r in rows:
            if r.get("kind") == "maps":
                for i in {m.split(".")[0] for m in r["maps"]}:
                    maps[i] += 1
        print("Songs with our map of each instrument:", dict(maps), "\n")
        keys = [f"close_f1_{t}ms" for t in TOLS]
        for how in ("density", "name"):
            print(f"\n### Part closeness, paired by {how}\n")
            print(
                "| instrument | tier | F1 5 | F1 10 | F1 20 | F1 50 | density ratio | hold P | hold R | hold end 100 ms |"
            )
            print("|---|---|---|---|---|---|---|---|---|---|")
            for inst in INSTRUMENTS:
                for tier in core.TIERS:
                    rs = [
                        r
                        for r in pr
                        if r["instrument"] == inst and r["pairing"] == how and r["tier"] == tier
                    ]
                    if not rs:
                        continue
                    cs = [cell(rs, k) for k in keys]
                    cs += [
                        cell(rs, "close_density_ratio", 2),
                        cell(rs, "close_hold_precision", 2),
                        cell(rs, "close_hold_recall", 2),
                        cell(rs, "close_hold_end_within_100ms", 2),
                    ]
                    print(f"| {inst} | {tier} | {' | '.join(cs)} |")
        for how in ("density", "name"):
            print(f"\n### Drum pads, paired by {how}\n")
            print(
                "| tier | pad agreement | pad recall | "
                + " | ".join(f"F1 50 {p}" for p in instrument.PADS)
                + " | F1 10 kick | F1 10 snare |"
            )
            print("|---|---|---|" + "---|" * (len(instrument.PADS) + 2))
            for tier in core.TIERS:
                rs = [
                    r
                    for r in pr
                    if r["instrument"] == "drums"
                    and r["pairing"] == how
                    and r["tier"] == tier
                    and "close_drum_pad_agreement" in r["values"]
                ]
                if not rs:
                    continue
                cs = [cell(rs, "close_drum_pad_agreement"), cell(rs, "close_drum_pad_recall")]
                cs += [cell(rs, f"close_piece_f1_50ms@{p}") for p in instrument.PADS]
                cs += [cell(rs, "close_piece_f1_10ms@kick"), cell(rs, "close_piece_f1_10ms@snare")]
                print(f"| {tier} | {' | '.join(cs)} |")
        for r in rows:
            if r.get("kind") in ("confusion", "confusion_fine"):
                print(
                    f"\n### {r['kind']} (pairs by name, summed over songs; rows ours, columns theirs)\n"
                )
                cols = r.get("cols") or r["labels"]
                rws = r.get("rows") or r["labels"]
                for tier, m in sorted(r["by_tier"].items(), key=lambda kv: core.TIERS.index(kv[0])):
                    print(f"\n{tier}:\n")
                    print("| ours \\ theirs | " + " | ".join(cols) + " |")
                    print("|---|" + "---|" * len(cols))
                    for name, row in zip(rws, m, strict=True):
                        print(f"| {name} | " + " | ".join(str(x) for x in row) + " |")
        pt = [r for r in rows if r.get("kind") == "pitch"]
        ok = [r for r in pt if r.get("voicing_f1") is not None]
        if pt:
            print(
                f"\n### Vocal pitch, our separated stem ({len(pt)} songs with a vocal chart; {len(ok)} with >= {instrument.MIN_PITCHED} pitched notes)\n"
            )
            print("| key | value [95 % interval] (songs) |")
            print("|---|---|")
            for k in (
                "voicing_f1",
                "voicing_precision",
                "voicing_recall",
                "cents_mad",
                "cents_mad_unshifted",
                "within_50c",
            ):
                print(f"| {k} | {cell(ok, k, 3 if 'cents' not in k else 1)} |")
            sh = [r.get("octave_shift") for r in ok if r.get("octave_shift") is not None]
            print(f"| octave shift != 0 | {sum(1 for s in sh if s)} of {len(sh)} |")
    if (OUT / "cymbals.json").exists():
        cy = read(OUT / "cymbals.json")
        print(
            "\n## Cymbal lanes on the true drum stems (high band 150-300 ms after a lone cymbal, dB re 0-30 ms; median over songs)\n"
        )
        for lane, name in (("2", "yellow"), ("3", "blue"), ("4", "green")):
            v = [r["ring_db"][lane] for r in cy if lane in r["ring_db"]]
            if v:
                ci = bootstrap_ci(v)
                print(
                    f"- {name} cymbal: {np.median(v):.1f} dB (mean {np.mean(v):.1f} [{ci[0]:.1f}, {ci[1]:.1f}]), {len(v)} songs, {sum(r['n'].get(lane, 0) for r in cy)} hits"
                )


if __name__ == "__main__":
    {
        "humans": cmd_humans,
        "truth": cmd_truth,
        "ours": cmd_ours,
        "cymbals": cmd_cymbals,
        "summary": cmd_summary,
    }[sys.argv[1]]()
