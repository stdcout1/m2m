"""Track S: the level gate's evidence (docs/tracks/S.md, "Version 2: a kick layered on an 808").

For every work item with BS-RoFormer stems and ADTOF-on-the-mixture candidates (track S's
hard-linked copies of the bench work directories, and user song 1's run with `--bpm 150`;
m2m.user_songs gives its work directory's name):

1. tier_a_808 layered_130 (a kick on the drum stem, an 808 on the bass stem, same hits): each
   kick's error under each timing source on the separated drum stem and on the true one, and
   the separated drum stem's kick band against the true drum stem's at the kick (does the
   808 bleed in?);
2. on true stems (tier_a, tier_a_struct, tier_a_808): the share of hits whose `stem_band` time
   each gate value moves by more than 0.5 ms (the bias table was measured without the gate,
   so a gate that moves true-stem times would need a new one);
3. on the separated drum stem, per set and class: where the gate fires (how often, which
   way, the error before and after, and the detector's), and within 5 ms / p95 for each
   gate value. All with the band guard at -20 dB, as in the default.

Errors are to the nearest truth event of the same class (synthetic sets, Tier B) or the
nearest 16th of the 150 BPM grid (user song 1), for hits with a target within 50 ms: a proxy, not
one-to-one matching (scripts/phase2_compare.py scores the profiles).

    python scripts/s_level_gate.py [--gate 15]

Writes shared/results/S/diagnostics/level_gate.json and prints the tables.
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


def works() -> tuple[str, ...]:
    """The bench copies, and user song 1's own work directory (named by its token)."""
    return ("cache/track_s/work", f"cache/track_s/work_{user_songs.token(USER_SONG)}")


FLOOR_DB = -20.0
GATES = (10.0, 12.0, 15.0, 20.0)
LAYERED_SOURCES = ("detector", "stem_band", "stem_band_true", "stem", "mixture", "mixture_full")


def mono(p: Path) -> tuple[np.ndarray, int]:
    pcm, sr = read_pcm16(p)
    return pcm.astype(np.float64).mean(axis=1) / 32768.0, sr


def group_of(source: str) -> str:
    if user_songs.key_of(source) == USER_SONG:
        return USER_SONG
    for key, name in (
        ("tier_b_egmd_mix", "tier_b"),
        ("tier_a_struct", "tier_a_struct"),
        ("tier_a_808/layered_130", "tier_a_808.layered"),
        ("tier_a_808", "tier_a_808.other"),
        ("tier_a/", "tier_a"),
    ):
        if key in source:
            return name
    return "other"


def pct(v, q):
    return float(np.percentile(v, q)) if len(v) else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", type=float, default=15.0, help="the gate whose firings to detail")
    a = ap.parse_args()
    gates = tuple(sorted(set(GATES) | {a.gate}))
    sh = shared_dir()
    cfg = dict(ts.DEFAULTS)
    biases = ts.load_biases()
    offs = ts.stem_offsets(f"stems.{STEMS_KEY}")
    errs = defaultdict(list)  # (group, class) -> [detector, no gate, gate...]
    fired = defaultdict(list)  # (group, class) -> (move, err before, err after, detector err)
    moved_true = defaultdict(lambda: defaultdict(list))  # (group, class) -> gate -> moved?
    # (group, class) -> (gate fired on the true stem, on the separated one, true-stem error
    # without and with the gate), for hits where either fired
    fired_true = defaultdict(list)
    layered = []
    bleed_db = []
    n_items = defaultdict(int)
    for wd in works():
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
            sep = {"drums": ts.EnvelopeBank(mono(stem_dir / "drums.flac")[0], sr, cfg)}
            true = None
            radius = cfg["window_ms"] * sr / 1000.0
            if g == USER_SONG:
                tm = TempoMap(read_json(d / "20_tempo" / "override" / "tempo_map.json")["anchors"])

                def target(x, cls, tm=tm):
                    b, _ = tm.snap(int(x), 4)
                    return tm.grid_sample(b)

            else:
                case_dir = sh.parent / Path(source).parent
                truth = read_json(case_dir / "truth.chart.json")
                by = defaultdict(list)
                for e in truth["events"]:
                    by[e["class"]].append(e["sample"])
                by = {k: np.array(sorted(v)) for k, v in by.items()}

                def target(x, cls, by=by):
                    t = by.get(cls)
                    if t is None or not len(t):
                        return None
                    return int(t[np.argmin(np.abs(t - x))])

                if (case_dir / "stems" / "drums.flac").exists():
                    true = {
                        "drums": ts.EnvelopeBank(mono(case_dir / "stems/drums.flac")[0], sr, cfg)
                    }

            def err(x, cls, sr=sr, target=target):
                t = target(x, cls)
                return None if t is None else float((x - t) / sr * 1000.0)

            for c in read_jsonl(cpath):
                if c.get("stem") != "drums":
                    continue
                cls, s = c["class"], int(c["sample"])
                e0 = err(s, cls)
                if e0 is None or abs(e0) > 50:
                    continue

                def ref(source, banks, g_db=None, floor=FLOOR_DB, o=offs, s=s, cls=cls, mb=mb):
                    return ts.refine(
                        s, "drums", cls, source, mb, banks, biases, cfg, o, floor, g_db
                    )

                plain = ref("stem_band", sep)
                row = [e0, err(plain.sample, cls)]
                for gv in gates:
                    r = ref("stem_band", sep, gv)
                    row.append(err(r.sample, cls))
                    if gv == a.gate and r.level_gated:
                        fired[(g, cls)].append(
                            ((r.sample - plain.sample) / sr * 1000.0, row[1], row[-1], e0)
                        )
                errs[(g, cls)].append(row)
                if true is not None:
                    x0 = ref("stem_band", true, None, None, {})
                    for gv in gates:
                        x = ref("stem_band", true, gv, None, {})
                        moved_true[(g, cls)][gv].append(abs(x.sample - x0.sample) / sr * 1000 > 0.5)
                        if gv == a.gate:
                            sep_fired = ref("stem_band", sep, gv).level_gated
                            if x.level_gated or sep_fired:
                                fired_true[(g, cls)].append(
                                    (
                                        x.level_gated,
                                        sep_fired,
                                        err(x0.sample, cls),
                                        err(x.sample, cls),
                                    )
                                )
                if g == "tier_a_808.layered" and cls == "kick":
                    t = target(s, cls)
                    layered.append(
                        [
                            e0,
                            row[1],
                            err(ref("stem_band", true, None, None, {}).sample, cls),
                            err(ref("stem", sep, None, None).sample, cls),
                            err(ref("mixture", sep).sample, cls),
                            err(ref("mixture_full", sep).sample, cls),
                        ]
                    )
                    kb = ts.BANDS_HZ["kick"]
                    bleed_db.append(
                        10
                        * np.log10(
                            sep["drums"].band_power(kb, t, radius)
                            / true["drums"].band_power(kb, t, radius)
                        )
                    )
            print(g, source, flush=True)

    doc = {
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "git_sha": git_sha(),
        "stems": STEMS_KEY,
        "detector": "events.adtof_mix (bias removed)",
        "band_floor_db": FLOOR_DB,
        "gates_db": list(gates),
        "gate_detailed_db": a.gate,
        "n_items": dict(n_items),
        "layered_130": {},
        "true_stems_moved": {},
        "fired": {},
        "by_gate": {},
    }
    print("\nlayered_130 kicks: error of each source (ms, source minus the true kick)")
    print("| source | within 2 ms | within 5 ms | median | p5 | p95 |abs| |")
    lay = np.array(layered, dtype=float)
    for i, name in enumerate(LAYERED_SOURCES):
        v = lay[:, i]
        row = {
            "n": len(v),
            "within_2ms": float(np.mean(np.abs(v) <= 2)),
            "within_5ms": float(np.mean(np.abs(v) <= 5)),
            "median": pct(v, 50),
            "p5": pct(v, 5),
            "p95_abs": pct(np.abs(v), 95),
        }
        doc["layered_130"][name] = row
        print(
            f"| {name} | {row['within_2ms']:.2f} | {row['within_5ms']:.2f} | {row['median']:+.2f} | "
            f"{row['p5']:+.1f} | {row['p95_abs']:.1f} |"
        )
    bl = np.array(bleed_db)
    doc["layered_130"]["sep_vs_true_kick_band_db"] = {
        "median": pct(bl, 50),
        "p10": pct(bl, 10),
        "p90": pct(bl, 90),
    }
    print(
        f"separated vs true drum stem, kick band at the kick: median {pct(bl, 50):+.1f} dB "
        f"(p10 {pct(bl, 10):+.1f}, p90 {pct(bl, 90):+.1f})"
    )

    print("\nTrue stems: share of stem_band times the gate moves by more than 0.5 ms")
    print("| set | class | n | " + " | ".join(f"{gv:g} dB" for gv in gates) + " |")
    for (g, cls), per in sorted(moved_true.items()):
        row = {f"{gv:g}": float(np.mean(per[gv])) for gv in gates}
        doc["true_stems_moved"][f"{g}.{cls}"] = {"n": len(per[gates[0]]), **row}
        print(
            f"| {g} | {cls} | {len(per[gates[0]])} | "
            + " | ".join(f"{x:.3f}" for x in row.values())
            + " |"
        )

    print(
        f"\nTrue stems: where the {a.gate:g} dB gate fires, and whether it fires on the separated stem too"
    )
    print(
        "| set | class | fired on true | of which also on separated | fired on separated only | "
        "true-stem within 5 ms where it fired: before / after |"
    )
    doc["true_stems_fired"] = {}
    for (g, cls), v in sorted(fired_true.items()):
        f = np.array(
            [
                (t, sp, abs(b) if b is not None else np.nan, abs(x) if x is not None else np.nan)
                for t, sp, b, x in v
            ],
            dtype=float,
        )
        ft = f[f[:, 0] > 0]
        row = {
            "fired_true": int(len(ft)),
            "also_separated": int(np.sum(ft[:, 1] > 0)) if len(ft) else 0,
            "separated_only": int(np.sum((f[:, 0] == 0) & (f[:, 1] > 0))),
            "within_5ms_before": float(np.mean(ft[:, 2] <= 5)) if len(ft) else None,
            "within_5ms_after": float(np.mean(ft[:, 3] <= 5)) if len(ft) else None,
        }
        doc["true_stems_fired"][f"{g}.{cls}"] = row
        wb = (
            ""
            if row["within_5ms_before"] is None
            else f"{row['within_5ms_before']:.2f} / {row['within_5ms_after']:.2f}"
        )
        print(
            f"| {g} | {cls} | {row['fired_true']} | {row['also_separated']} | {row['separated_only']} | {wb} |"
        )

    print(f"\nSeparated drum stem: where the {a.gate:g} dB gate fires")
    print(
        "| set | class | hits | moved | median move | later | within 5 ms: before / after / detector |"
    )
    for (g, cls), v in sorted(errs.items()):
        f = np.array(fired.get((g, cls), []), dtype=float).reshape(-1, 4)
        row = {"n": len(v), "n_moved": len(f)}
        if len(f):
            row.update(
                {
                    "move_median_ms": pct(f[:, 0], 50),
                    "share_later": float(np.mean(f[:, 0] > 0)),
                    "within_5ms_before": float(np.mean(np.abs(f[:, 1]) <= 5)),
                    "within_5ms_after": float(np.mean(np.abs(f[:, 2]) <= 5)),
                    "within_5ms_detector": float(np.mean(np.abs(f[:, 3]) <= 5)),
                }
            )
            print(
                f"| {g} | {cls} | {len(v)} | {len(f)} | {row['move_median_ms']:+.1f} ms | "
                f"{row['share_later']:.2f} | {row['within_5ms_before']:.2f} / "
                f"{row['within_5ms_after']:.2f} / {row['within_5ms_detector']:.2f} |"
            )
        else:
            print(f"| {g} | {cls} | {len(v)} | 0 | | | |")
        doc["fired"][f"{g}.{cls}"] = row

    names = ["detector", "no gate"] + [f"{gv:g} dB" for gv in gates]
    print("\nSeparated drum stem: within 5 ms / p95 |error| (ms), band guard on")
    print("| set | class | n | " + " | ".join(names) + " |")
    for (g, cls), v in sorted(errs.items()):
        arr = np.abs(np.array(v, dtype=float))
        cells = {
            n: {"within_5ms": float(np.mean(arr[:, i] <= 5)), "p95_ms": pct(arr[:, i], 95)}
            for i, n in enumerate(names)
        }
        doc["by_gate"][f"{g}.{cls}"] = {"n": len(arr), **cells}
        print(
            f"| {g} | {cls} | {len(arr)} | "
            + " | ".join(f"{c['within_5ms']:.3f} / {c['p95_ms']:.1f}" for c in cells.values())
            + " |"
        )
    print(write_diagnostic("level_gate", doc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
