"""Track S: the band guard's evidence (docs/tracks/S.md, "Kick timing on 808s").

For every work item with BS-RoFormer stems and ADTOF-on-the-mixture candidates (the cached
stages of `m2m bench --keep-work`, and user song 1's run with `--bpm 150`; m2m.user_songs):

1. where each drum hit's band is: the drum stem's power in the hit's band (BANDS_HZ)
   relative to the mixture's, within +-30 ms of the detector time
   (m2m.timing_source.band_rel_db), per dataset and class; for user song 1 also every stem's
   kick band around the kicks (which stem holds the 808);
2. what stem_band does to the hits the guard would catch and to the others: the error of
   the detector's time and of stem_band's against the nearest truth event of the same class
   (synthetic sets, Tier B) or the nearest 16th of the 150 BPM grid (user song 1), for hits with
   a target within 50 ms. A proxy: not one-to-one matching (scripts/phase2_compare.py
   scores the profiles);
3. for kicks, the agreement guard the coordinator suggested (keep the detector's time when
   stem_band moves a hit more than G ms) against the band guard.

    python scripts/s_band_guard.py [--floor -20]

Writes shared/results/S/diagnostics/band_guard.json and prints the tables.
"""

from __future__ import annotations

import argparse
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from m2m import timing_source as ts
from m2m import user_songs
from m2m.audio import read_pcm16
from m2m.jsonio import read_json, read_jsonl
from m2m.paths import shared_dir
from m2m.pipeline import git_sha
from m2m.sepeval import write_diagnostic
from m2m.timebase import TempoMap

STEMS_KEY = "bs_roformer_sw"
USER_SONG = "user_song_1"
WORKS = ("cache/phase2/work", "cache/phase3/work")
AGREE_MS = (3, 5, 8, 12)


def mono(p: Path) -> tuple[np.ndarray, int]:
    pcm, sr = read_pcm16(p)
    return pcm.astype(np.float64).mean(axis=1) / 32768.0, sr


def group_of(source: str) -> str:
    if user_songs.key_of(source) == USER_SONG:
        return USER_SONG
    for key, name in (
        ("tier_b_egmd_mix", "tier_b"),
        ("tier_a_struct", "tier_a_struct"),
        ("tier_a_808", "tier_a_808"),
        ("tier_a/", "tier_a"),
    ):
        if key in source:
            return name
    return "other"


def pct(v, q):
    return float(np.percentile(v, q)) if len(v) else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--floor", type=float, default=-20.0)
    a = ap.parse_args()
    sh = shared_dir()
    cfg = dict(ts.DEFAULTS)
    biases = ts.load_biases()
    offs = ts.stem_offsets(f"stems.{STEMS_KEY}")
    rel = defaultdict(list)  # (group, class) -> dB
    errs = defaultdict(list)  # (group, class, guarded) -> (detector err, stem_band err, move)
    placement: dict[str, list[float]] = defaultdict(list)
    n_items = defaultdict(int)
    for wd in WORKS:
        for d in sorted((sh / wd).iterdir()):
            stem_dir = d / "10_stems" / STEMS_KEY
            cpath = d / "30_events" / "adtof_mix" / "candidates.jsonl"
            if not (d / "run.json").exists() or not (stem_dir / "drums.flac").exists():
                continue
            if not cpath.exists():
                continue
            source = read_json(d / "run.json")["source"]
            g = group_of(source)
            if g == "other":
                continue
            n_items[g] += 1
            mix, sr = mono(d / "00_audio" / "audio.flac")
            mb = ts.EnvelopeBank(mix, sr, cfg)
            db = ts.EnvelopeBank(mono(stem_dir / "drums.flac")[0], sr, cfg)
            radius = cfg["window_ms"] * sr / 1000.0
            if g == USER_SONG:
                tm = TempoMap(read_json(d / "20_tempo" / "override" / "tempo_map.json")["anchors"])

                def err(x, cls, tm=tm, sr=sr):
                    b, _ = tm.snap(int(x), 4)
                    return (x - tm.grid_sample(b)) / sr * 1000.0

                others = {
                    p.stem: ts.EnvelopeBank(mono(p)[0], sr, cfg)
                    for p in sorted(stem_dir.glob("*.flac"))
                }
            else:
                truth = read_json(sh.parent / Path(source).parent / "truth.chart.json")
                by = defaultdict(list)
                for e in truth["events"]:
                    by[e["class"]].append(e["sample"])
                by = {k: np.array(sorted(v)) for k, v in by.items()}

                def err(x, cls, by=by, sr=sr):
                    t = by.get(cls)
                    if t is None or not len(t):
                        return None
                    return float((x - t[np.argmin(np.abs(t - x))]) / sr * 1000.0)

                others = {}
            for c in read_jsonl(cpath):
                if c.get("stem") != "drums":
                    continue
                cls, s = c["class"], c["sample"]
                band = ts.BANDS_HZ.get(ts.band_key("drums", cls))
                r = ts.band_rel_db(db, mb, band, s, radius)
                rel[(g, cls)].append(r)
                if g == USER_SONG and cls == "kick":
                    kick_band = ts.BANDS_HZ["kick"]
                    for name, bank in others.items():
                        placement[name].append(ts.band_rel_db(bank, mb, kick_band, s, radius))
                sb = ts.refine(s, "drums", cls, "stem_band", mb, {"drums": db}, biases, cfg, offs)
                e0, e1 = err(s, cls), err(sb.sample, cls)
                if e0 is None or abs(e0) > 50:
                    continue
                move = (sb.sample - s) / sr * 1000.0
                errs[(g, cls, r < a.floor)].append((abs(e0), abs(e1), abs(move)))
            print(g, source, flush=True)

    doc = {
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "git_sha": git_sha(),
        "stems": STEMS_KEY,
        "detector": "events.adtof_mix (bias removed)",
        "floor_db": a.floor,
        "n_items": dict(n_items),
        "band_rel_db": {},
        "user_song_1_kick_band_by_stem_db": {},
        "errors": {},
        "kick_guards": {},
    }
    print(
        f"\nDrum stem's power in each hit's band relative to the mixture's (+-30 ms), dB; "
        f"share under {a.floor:g} dB"
    )
    print("| set | class | n | p1 | median | max | under floor |")
    for (g, cls), v in sorted(rel.items()):
        v = np.array(v)
        row = {
            "n": len(v),
            "min": float(v.min()),
            "p1": pct(v, 1),
            "p5": pct(v, 5),
            "median": pct(v, 50),
            "max": float(v.max()),
            "under_floor": float(np.mean(v < a.floor)),
        }
        doc["band_rel_db"][f"{g}.{cls}"] = row
        print(
            f"| {g} | {cls} | {row['n']} | {row['p1']:.1f} | {row['median']:.1f} | "
            f"{row['max']:.1f} | {row['under_floor']:.3f} |"
        )
    print(
        "\nuser song 1: each RoFormer stem's kick band (20-250 Hz) around the kicks vs the "
        "mixture, dB"
    )
    for name, v in sorted(placement.items()):
        v = np.array(v)
        doc["user_song_1_kick_band_by_stem_db"][name] = {
            "median": pct(v, 50),
            "p10": pct(v, 10),
            "p90": pct(v, 90),
        }
        print(f"  {name:7s} median {pct(v, 50):7.1f}  p10 {pct(v, 10):7.1f}  p90 {pct(v, 90):7.1f}")
    print("\nError of the detector's time and stem_band's (|ms| to the nearest target)")
    print("| set | class | guarded | n | within 5 ms: detector / stem_band | median | p95 |")
    for (g, cls, guarded), v in sorted(errs.items()):
        v = np.array(v)
        row = {
            "n": len(v),
            "within_5ms_detector": float(np.mean(v[:, 0] <= 5)),
            "within_5ms_stem_band": float(np.mean(v[:, 1] <= 5)),
            "median_detector": pct(v[:, 0], 50),
            "median_stem_band": pct(v[:, 1], 50),
            "p95_detector": pct(v[:, 0], 95),
            "p95_stem_band": pct(v[:, 1], 95),
        }
        doc["errors"][f"{g}.{cls}.{'guarded' if guarded else 'kept'}"] = row
        print(
            f"| {g} | {cls} | {'yes' if guarded else 'no'} | {row['n']} | "
            f"{row['within_5ms_detector']:.3f} / {row['within_5ms_stem_band']:.3f} | "
            f"{row['median_detector']:.2f} / {row['median_stem_band']:.2f} | "
            f"{row['p95_detector']:.1f} / {row['p95_stem_band']:.1f} |"
        )
    print("\nKicks: share within 5 ms under each rule (band guard vs agreement guard)")
    groups = sorted({g for g, _c, _x in errs})
    for g in groups:
        rows = [
            x
            for k, v in errs.items()
            if k[0] == g and k[1] == "kick"
            for x in [(e0, e1, mv, k[2]) for e0, e1, mv in v]
        ]
        if not rows:
            continue
        r = np.array([(e0, e1, mv, float(gd)) for e0, e1, mv, gd in rows])
        res = {
            "n": len(r),
            "detector": float(np.mean(r[:, 0] <= 5)),
            "stem_band": float(np.mean(r[:, 1] <= 5)),
            "band_guard": float(np.mean(np.where(r[:, 3] > 0, r[:, 0], r[:, 1]) <= 5)),
        }
        for gms in AGREE_MS:
            res[f"agree_{gms}ms"] = float(np.mean(np.where(r[:, 2] > gms, r[:, 0], r[:, 1]) <= 5))
        doc["kick_guards"][g] = res
        print(
            f"  {g:14s} "
            + "  ".join(f"{k} {v:.3f}" if k != "n" else f"n {v}" for k, v in res.items())
        )
    print(write_diagnostic("band_guard", doc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
