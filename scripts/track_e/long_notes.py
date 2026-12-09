"""Track E, version 2: score sustained events (long notes) in bench work directories.

    python scripts/track_e/long_notes.py --dataset shared/datasets/tier_a --work WORK \
        --profile long_bp [--variants flac] --out RESULT.json
    python scripts/track_e/long_notes.py --chart out/chart.json --out RESULT.json   # no truth

Run it right after `m2m bench --keep-work WORK` for the profile: each song's chart.json in
WORK is the last profile run there, and run.json must name the profile.

Truth sustained sounds are truth events with a duration, one per (stem, onset) (a pad chord
is one sound; its end is the latest). On track S's 808 set the truth has no durations: each
808 (a pitched kick, or the layered case's bass note) lasts to the next 808 start, which cuts
it (synth_808.render), and the last one rings for 4 decay times. Estimated sustained sounds
are chart events with duration_samples, one per stem within 30 ms (chord tones, or a kick and
its 808). Lengths in beats use the true tempo map for both, so a wrong beat level of the
detected map (beat_this reads the 150 BPM 808 cases at 75) does not move them across the
one-beat line.

Keys, for all sustained sounds and for those of at least one beat (`long_`), truth and
estimate each filtered by their own length:
- onset_f1_{5,10,20,50}ms: class-agnostic onset matching (metrics._match).
- recall, precision: a truth sound is found when an estimate starts within 50 ms of it, or
  within 250 ms for a soft truth class (pad, bowed: the chart times their audible attack,
  docs/DECISIONS.md answer 6). end_recall, end_precision: found with the end within
  max(50 ms, 20 % of the true duration) (mir_eval's offset rule).
- end_err_ms_{median,p95} (absolute), end_err_ms_signed_median, end_within_{50,100,200}ms,
  end_within_mir: over found pairs.
- onset_err_ms_*: signed onset error of found pairs, struck and soft truth apart.
- by_class: per truth class, n, recall, signed median end error.
- est_by: estimated sounds per (stem, class), with lengths.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from m2m.jsonio import read_json, write_json  # noqa: E402
from m2m.metrics import _match  # noqa: E402
from m2m.timebase import TempoMap  # noqa: E402

SOFT = {"pad", "bowed"}
TOLS = (5, 10, 20, 50)
SOFT_WINDOW_MS = 250.0
MERGE_MS = 30.0


def sha16(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


def truth_sounds(truth: dict, case_dir: Path) -> list[dict]:
    T = TempoMap(truth["tempo_map"]["anchors"])
    case = case_dir / "case.json"
    spec = read_json(case).get("spec", {}) if case.exists() else {}
    if "decay_s" in spec:  # track S's 808 set
        sr = truth["audio"]["sample_rate"]
        starts = sorted(
            e["sample"]
            for e in truth["events"]
            if (e["class"] == "kick" and not spec["layered"]) or e["stem"] == "bass"
        )
        out = []
        for k, s in enumerate(starts):
            cut = starts[k + 1] if k + 1 < len(starts) else None
            end = (
                cut
                if cut is not None
                else min(truth["audio"]["num_samples"], s + int(4 * spec["decay_s"] * sr))
            )
            out.append({"stem": "bass", "class": "808", "onset": s, "end": end})
    else:
        groups: dict[tuple, dict] = {}
        for e in truth["events"]:
            if not e.get("duration_samples"):
                continue
            k = (e["stem"], e["sample"])
            end = e["sample"] + e["duration_samples"]
            if k not in groups or end > groups[k]["end"]:
                groups[k] = {
                    "stem": e["stem"],
                    "class": e["class"],
                    "onset": e["sample"],
                    "end": end,
                }
        out = list(groups.values())
    for g in out:
        g["beats"] = float(T.beat_exact(g["end"]) - T.beat_exact(g["onset"]))
    return sorted(out, key=lambda g: g["onset"])


def est_sounds(events: list[dict], tempo_map: dict, sr: int) -> list[dict]:
    T = TempoMap(tempo_map["anchors"])
    out: list[dict] = []
    for e in sorted(events, key=lambda e: (e["stem"], e["sample"])):
        if not e.get("duration_samples"):
            continue
        r = {
            "stem": e["stem"],
            "class": e["class"],
            "onset": e["sample"],
            "end": e["sample"] + e["duration_samples"],
        }
        last = out[-1] if out else None
        if (
            last
            and last["stem"] == r["stem"]
            and r["onset"] - last["onset"] <= MERGE_MS * sr / 1000
        ):
            last["end"] = max(last["end"], r["end"])
            continue
        out.append(r)
    for g in out:
        g["beats"] = float(T.beat_exact(g["end"]) - T.beat_exact(g["onset"]))
    return sorted(out, key=lambda g: g["onset"])


def pairs(tg: list[dict], eg: list[dict], sr: int) -> list[tuple[int, int]]:
    """Struck truth within 50 ms first, then soft truth within SOFT_WINDOW_MS of the rest."""
    ref = np.array([g["onset"] for g in tg], dtype=float)
    est = np.array([g["onset"] for g in eg], dtype=float)
    hard = [i for i, g in enumerate(tg) if g["class"] not in SOFT]
    soft = [i for i, g in enumerate(tg) if g["class"] in SOFT]
    out = [(hard[i], j) for i, j in _match(ref[hard], est, sr, 50)] if hard else []
    used = {j for _, j in out}
    rest = [j for j in range(len(eg)) if j not in used]
    if soft and rest:
        out += [(soft[i], rest[j]) for i, j in _match(ref[soft], est[rest], sr, SOFT_WINDOW_MS)]
    return out


def score(songs: list[tuple[list[dict], list[dict], int]], min_beats: float) -> dict:
    counts = {t: [0, 0, 0] for t in TOLS}
    n_t = n_e = found = found_end = 0
    end_err, end_ok, on_struck, on_soft = [], [], [], []
    by_class: dict[str, list] = defaultdict(lambda: [0, 0, []])
    for tg, eg, sr in songs:
        tg = [g for g in tg if g["beats"] >= min_beats]
        eg = [g for g in eg if g["beats"] >= min_beats]
        n_t, n_e = n_t + len(tg), n_e + len(eg)
        ref = np.array([g["onset"] for g in tg], dtype=float)
        est = np.array([g["onset"] for g in eg], dtype=float)
        for t in TOLS:
            m = _match(ref, est, sr, t)
            counts[t][0] += len(m)
            counts[t][1] += len(eg) - len(m)
            counts[t][2] += len(tg) - len(m)
        for g in tg:
            by_class[g["class"]][1] += 1
        for i, j in pairs(tg, eg, sr):
            t, e = tg[i], eg[j]
            found += 1
            err = (e["end"] - t["end"]) * 1000.0 / sr
            ok = abs(err) <= max(50.0, 0.2 * (t["end"] - t["onset"]) * 1000.0 / sr)
            found_end += ok
            end_err.append(err)
            end_ok.append(ok)
            on = (e["onset"] - t["onset"]) * 1000.0 / sr
            (on_soft if t["class"] in SOFT else on_struck).append(on)
            by_class[t["class"]][0] += 1
            by_class[t["class"]][2].append(err)
    out: dict = {"n_truth": n_t, "n_est": n_e}
    for t in TOLS:
        tp, fp, fn = counts[t]
        p = tp / (tp + fp) if tp + fp else None
        r = tp / (tp + fn) if tp + fn else None
        out[f"onset_f1_{t}ms"] = 2 * p * r / (p + r) if p and r else (0.0 if n_t and n_e else None)
    out["recall"] = found / n_t if n_t else None
    out["precision"] = found / n_e if n_e else None
    out["end_recall"] = found_end / n_t if n_t else None
    out["end_precision"] = found_end / n_e if n_e else None
    if end_err:
        a = np.abs(end_err)
        out["end_err_ms_median"] = float(np.median(a))
        out["end_err_ms_p95"] = float(np.percentile(a, 95))
        out["end_err_ms_signed_median"] = float(np.median(end_err))
        for w in (50, 100, 200):
            out[f"end_within_{w}ms"] = float(np.mean(a <= w))
        out["end_within_mir"] = float(np.mean(end_ok))
    for name, v in (("struck", on_struck), ("soft", on_soft)):
        if v:
            out[f"onset_err_ms_{name}_median"] = float(np.median(v))
            out[f"onset_err_ms_{name}_p95_abs"] = float(np.percentile(np.abs(v), 95))
    out["by_class"] = {
        c: {
            "n": v[1],
            "recall": v[0] / v[1] if v[1] else None,
            "end_err_ms_signed_median": float(np.median(v[2])) if v[2] else None,
        }
        for c, v in sorted(by_class.items())
    }
    return out


def est_summary(sounds: list[dict], sr: int) -> dict:
    by: dict[str, list[float]] = defaultdict(list)
    for g in sounds:
        by[f"{g['stem']}/{g['class']}"].append(g["beats"])
    return {
        k: {
            "n": len(v),
            "n_long": int(sum(b >= 1 for b in v)),
            "beats_median": float(np.median(v)),
            "beats_p90": float(np.percentile(v, 90)),
        }
        for k, v in sorted(by.items())
    }


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--dataset")
    ap.add_argument("--work")
    ap.add_argument("--profile")
    ap.add_argument("--variants", default=None)
    ap.add_argument("--chart", help="a chart without truth: summary only")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    if a.chart:
        chart = read_json(a.chart)
        sr = chart["audio"]["sample_rate"]
        sounds = est_sounds(chart["events"], chart["tempo_map"], sr)
        cls = Counter((e["stem"], e["class"]) for e in chart["events"] if e.get("duration_samples"))
        write_json(
            a.out,
            {
                "chart": str(a.chart),
                "profile": chart["provenance"]["pipeline"].get("profile"),
                "n_events_with_duration": sum(cls.values()),
                "events_with_duration": {f"{s}/{c}": n for (s, c), n in sorted(cls.items())},
                "sounds": est_summary(sounds, sr),
                "list": [
                    {
                        "stem": g["stem"],
                        "class": g["class"],
                        "start_s": round(g["onset"] / sr, 3),
                        "end_s": round(g["end"] / sr, 3),
                        "beats": round(g["beats"], 3),
                    }
                    for g in sounds
                ],
            },
        )
        return

    dataset, work = Path(a.dataset), Path(a.work)
    index = read_json(dataset / "index.json")
    variants = set(a.variants.split(",")) if a.variants else None
    songs, est_all, per_item = [], [], {}
    for it in index["items"]:
        if variants and it["variant"] not in variants:
            continue
        audio = dataset / it["file"]
        sid = sha16(audio)
        run = read_json(work / sid / "run.json")
        if run["profile"] != a.profile:
            raise SystemExit(
                f"{it['id']}: work {sid} holds profile {run['profile']}, not {a.profile}"
            )
        chart = read_json(work / sid / "chart.json")
        truth = read_json(dataset / it["truth"])
        sr = chart["audio"]["sample_rate"]
        tg = truth_sounds(truth, audio.parent)
        eg = est_sounds(chart["events"], truth["tempo_map"], sr)
        songs.append((tg, eg, sr))
        est_all += eg
        per_item[it["id"]] = {
            "n_truth": len(tg),
            "n_truth_long": sum(g["beats"] >= 1 for g in tg),
            "n_est": len(eg),
            "n_est_long": sum(g["beats"] >= 1 for g in eg),
        }
    write_json(
        a.out,
        {
            "dataset": index["dataset"],
            "profile": a.profile,
            "variants": sorted(variants) if variants else "all",
            "n_items": len(songs),
            "all": score(songs, 0.0),
            "long": score(songs, 1.0),
            "est_by": est_summary(est_all, songs[0][2] if songs else 44100),
            "items": per_item,
            "method": "scripts/track_e/long_notes.py (module docstring)",
        },
    )


if __name__ == "__main__":
    main()
