"""Track E, version 2 task 2: benchmark m2m.sustain's one-sound test (kick lengths only for an 808).

    python scripts/track_e/kick808_bench.py --out shared/results/E/kick808/RESULT.json

For each song of the groups below, from work directories that already hold its BS-RoFormer
separation and lattice (read only): the lattice's kicks, their lengths by m2m.sustain's rules
without step 4 (`one_sound: False`, what 0.3.0 gave), and step 4's verdict on each length
(m2m.sustain.one_sound, the shipped code). A kick keeps its length when the verdict is `drum`
or `sub`.

Groups (the label is the song's, from its dataset; no per-hit truth of "one sound" exists):
- positives: `808set` (track S's tier_a_808, all five cases, layered_130 included: a sine 808
  under a real kick), `user_songs` (user song 1, the human's song, by ear 2026-12-10: 808s
  with kicks; m2m.user_songs finds its runs);
- negatives: `slakh_ebass` (tier_b_slakh_split and tier_b_slakh_test_split, bass programs 32
  to 37: electric and upright basses), `rwc_live_bass` (RWC-P songs with a live bass guitar,
  "Bs" in the RWC instrument list; RWC_P037 among them), `rwc_seq_ebass` (RWC-P sequenced
  electric bass, programs 33 to 37);
- synth basses, their own groups: `rwc_synth` (RWC-P sequenced bass, programs 38 and 39
  only), `struct_synthbass` (Tier A's structured songs: Tier A's 10-harmonic bass voice,
  struct's trap "808" included). Slakh's 52 excerpts hold no synth-bass program.
Songs with no bass part are left out.

Per group and song: kicks, kick lengths (0.3.0), kept (0.4.0), and how many of each lie
within 50 ms of a true kick (Tier B; `on_true_kick`), so a length kept at a false kick (a bass
note the drum detector took for a kick) is told apart from one kept at a real kick.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from m2m import sustain, user_songs  # noqa: E402
from m2m.audio import read_pcm16  # noqa: E402
from m2m.jsonio import read_json, utc_now, write_json  # noqa: E402
from m2m.paths import shared_dir  # noqa: E402

WORKS = {
    "808set": ["cache/track_e/work_split808"],
    "track_e": ["cache/track_e/work_split"],
    "slakh_test": ["cache/split/work_slakh_test_sep"],
    "rwc_p": ["cache/split/work_rwc_p"],
}
POSITIVE = ("808set", "user_songs")
NEGATIVE = ("slakh_ebass", "rwc_live_bass", "rwc_seq_ebass")
SYNTH = ("rwc_synth", "struct_synthbass")
GROUPS = POSITIVE + NEGATIVE + SYNTH
TRUE_KICK_MS = 50.0


def mono(path: Path) -> tuple[np.ndarray, int]:
    pcm, sr = read_pcm16(path)
    return pcm.astype(np.float64).mean(axis=1) / 32768.0, sr


def items(shared: Path) -> list[tuple[str, Path, str, Path | None]]:
    """(group, work song dir, song label, truth chart or None)."""
    out = []

    def src(d: Path) -> str:
        return read_json(d / "run.json")["source"]

    def dirs(key: str):
        for w in WORKS[key]:
            for d in sorted((shared / w).iterdir()):
                if (d / "run.json").exists() and (d / "35_lattice" / "events.json").exists():
                    yield d, src(d)

    for d, s in dirs("808set"):
        if "tier_a_808/" in s:
            out.append(
                (
                    "808set",
                    d,
                    s.split("/")[-2],
                    shared / "datasets" / "tier_a_808" / s.split("/")[-2] / "truth.chart.json",
                )
            )
    for d, s in dirs("track_e"):
        if key := user_songs.key_of(s):
            out.append(("user_songs", d, key, None))
        elif "tier_a_struct/" in s and s.endswith("mix.flac"):
            case = s.split("/")[-2]
            out.append(
                (
                    "struct_synthbass",
                    d,
                    case,
                    shared / "datasets" / "tier_a_struct" / case / "truth.chart.json",
                )
            )
    for key, ds in (("track_e", "tier_b_slakh_split"), ("slakh_test", "tier_b_slakh_test_split")):
        for d, s in dirs(key):
            if f"{ds}/" not in s:
                continue
            case = s.split("/")[-2]
            cj = read_json(shared / "datasets" / ds / case / "case.json")
            progs = sorted({x["program"] for x in cj["stems"] if x["part"] == "bass"})
            if not progs:
                continue
            g = "slakh_synth" if min(progs) >= 38 else "slakh_ebass"
            out.append(
                (g, d, f"{case} {progs}", shared / "datasets" / ds / case / "truth.chart.json")
            )
    for d, s in dirs("rwc_p"):
        case = s.split("/")[-2]
        cj = read_json(shared / "datasets" / "tier_b_rwc_p_split" / case / "case.json")
        progs = sorted({t["program"] for t in cj["tracks"] if t["part"] == "bass"})
        if not progs:
            continue
        live = "Bs" in (cj.get("live_instruments") or "")
        g = "rwc_live_bass" if live else ("rwc_synth" if min(progs) >= 38 else "rwc_seq_ebass")
        out.append(
            (
                g,
                d,
                f"{case} {progs}",
                shared / "datasets" / "tier_b_rwc_p_split" / case / "truth.chart.json",
            )
        )
    return out


def song(d: Path, truth: Path | None) -> dict:
    stems = d / "10_stems" / "bs_roformer_sw"
    bass, sr = mono(stems / "bass.flac")
    drums, _ = mono(stems / "drums.flac")
    cfg = sustain.settings({})
    band = sustain.Band(bass, sr, cfg)
    kicks = sorted(
        e["sample"] for e in read_json(d / "35_lattice" / "events.json") if e["class"] == "kick"
    )
    lens = sustain.lengths(kicks, band, len(bass), cfg)
    tk = None
    if truth is not None and truth.exists():
        t = read_json(truth)
        tk = np.array(sorted(e["sample"] for e in t["events"] if e["class"] == "kick"), dtype=float)
    rows = []
    for s, length in zip(kicks, lens, strict=True):
        if not length:
            continue
        v = sustain.one_sound(drums, bass, sr, int(s), int(length), cfg)
        on_true = None
        if tk is not None:
            on_true = bool(len(tk) and np.min(np.abs(tk - s)) <= TRUE_KICK_MS * sr / 1000.0)
        rows.append(
            {
                "sample": int(s),
                "length_ms": round(length * 1000.0 / sr, 1),
                "verdict": v,
                "on_true_kick": on_true,
            }
        )
    return {"n_kicks": len(kicks), "lengths": rows}


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    kept = [r for r in rows if r["verdict"]]
    out = {
        "lengths_030": n,
        "kept_040": len(kept),
        "kept_share": round(len(kept) / n, 4) if n else None,
        "by_verdict": {
            k: sum(1 for r in rows if (r["verdict"] or "none") == k)
            for k in ("drum", "sub", "none")
        },
    }
    if rows and rows[0]["on_true_kick"] is not None:
        t = [r for r in rows if r["on_true_kick"]]
        f = [r for r in rows if not r["on_true_kick"]]
        out["on_true_kick"] = {"lengths_030": len(t), "kept_040": sum(1 for r in t if r["verdict"])}
        out["off_true_kick"] = {
            "lengths_030": len(f),
            "kept_040": sum(1 for r in f if r["verdict"]),
        }
    return out


def sha() -> str:
    r = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True
    )
    dirty = subprocess.run(
        ["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
        capture_output=True,
        text=True,
    )
    return r.stdout.strip() + ("-dirty" if dirty.stdout.strip() else "")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--shared", default=str(shared_dir()))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    shared = Path(a.shared)
    git = sha()  # at the start: edits during the run do not stamp it
    per_song, by_group = {}, defaultdict(list)
    for group, d, label, truth in items(shared):
        r = song(d, truth)
        per_song[f"{group}/{label}"] = {
            "group": group,
            "work": str(d.relative_to(shared)),
            "n_kicks": r["n_kicks"],
            **summarize(r["lengths"]),
        }
        by_group[group] += r["lengths"]
        s = per_song[f"{group}/{label}"]
        print(
            f"{group:17s} {label:26s} kicks {r['n_kicks']:4d} lengths {s['lengths_030']:4d} kept {s['kept_040']:4d}",
            flush=True,
        )
    res = {
        "created_utc": utc_now(),
        "git": git,
        "sustain_version": sustain.VERSION,
        "settings": {
            k: v for k, v in sustain.DEFAULTS.items() if k.startswith(("one_sound", "sub_"))
        },
        "groups": {
            g: {
                "songs": sum(1 for s in per_song.values() if s["group"] == g),
                **summarize(by_group[g]),
            }
            for g in GROUPS
            if g in by_group
        },
        "songs": per_song,
    }
    write_json(Path(a.out), res)
    print(json.dumps(res["groups"], indent=1))


if __name__ == "__main__":
    main()
