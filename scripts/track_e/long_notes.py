"""Track E, version 2: score sustained events (long notes) in bench work directories.

    python scripts/track_e/long_notes.py --dataset shared/datasets/tier_a --work WORK \
        --profile long_bp [--variants flac] --out RESULT.json
    python scripts/track_e/long_notes.py --chart out/chart.json --out RESULT.json   # no truth

Run it right after `m2m bench --keep-work WORK` for the profile: each song's chart.json in
WORK is the last profile run there, and run.json must name the profile. (A copy of
WORK/<sid>/{chart,run}.json made then works as WORK later.)

Truth sustained sounds are truth events with a duration, one per (stem, onset) (a pad chord
is one sound; its end is the latest), after tied bass notes are merged into one sound
(merge_ties, the convention agreed with track C; --no-ties counts them apart). On track S's 808 set the 808s carry no duration: each
808 (a pitched kick, or the layered case's bass note) lasts until the next 808 starts, which
cuts it (synth_808.render), or until it has faded 20 dB, whichever is first (the file's end
caps both). The 20 dB point counts the case's drive (decay_end_s, agreed with track C, the
same as m2m.chartmetrics.decay_end_s). Its pads are read as above.
Estimated sustained sounds are chart events with duration_samples, one per stem within 30 ms
(chord tones). Lengths in beats use the true tempo map for both, so a wrong beat level of the
detected map (beat_this reads the 150 BPM 808 cases at 75) does not move them across the
one-beat line.

Sounds are matched within a stem family only: bass, or melodic (other, guitar, piano, vocals,
and the mixture when no stem had energy). Vocals are melodic because the separator puts
tier_a_struct's synthetic bowed "vocals" into other and piano (their vocal stems are silent).
A drum hit with a length (lattice `sustain`) belongs to the family of the stem its length was
measured on (--drum-sustain-stem, bass). Without families a kick's 808 would pair with the
pad that starts on the same downbeat.

For all sounds (`all`) and for sounds of at least one beat (`long`): recall counts long truth
sounds found by an estimate of any length, precision counts long estimates that found a truth
sound of any length, so a 0.95-beat estimate of a 1.05-beat sound is neither a miss nor a
false alarm. Keys:
- onset_f1_struck_{5,10,20,50}ms: struck truth (note, 808) against struck estimates (note,
  vocal_note, kick), onset matching of metrics._match. Soft sounds (pad, bowed) are timed at
  their audible attack (docs/DECISIONS.md, answer 6), some 100-200 ms after the truth's start
  of the ramp, so they have no 5-50 ms onset score; they count in recall and precision.
- recall, precision: a truth sound is found when an estimate starts within 50 ms of it, or
  within 250 ms for a soft truth class. end_recall, end_precision: found with the end within
  max(50 ms, 20 % of the true duration) (mir_eval's offset rule).
- end_err_ms_{median,p95} (absolute), end_err_ms_signed_median,
  end_within_{5,10,20,50,100,200}ms, end_within_mir: over found pairs of the subset's truth.
  The human judges a long note's release loosely, about 100 ms or a fraction of a beat
  (2026-12-10): 100 ms is the play tolerance, 5 to 50 ms the engineering ones.
- onset_err_ms_*: signed onset error of found pairs, struck and soft truth apart.
- by_class: per truth family/class: n, recall, end_within_mir, signed median end error,
  end_within_{5,10,20,50,100}ms.
- by_est: per estimated stem/class (a bass-stem 808 note of m2m.sustain, source
  lattice.bass808, as `bass/note/bass808`): n, precision, and over its found pairs of the
  subset's truth: n_pairs, end_within_{5,10,20,50,100}ms, signed median end error.

Drums that ring (cymbal and hihat lengths, m2m.ring) are their own family, `cymbals`, against
the truth's cymbal and hihat lengths (track E's tier_a_ring); scripts/track_e/ring_bench.py
scores them in full.
"""

from __future__ import annotations

import argparse
import hashlib
import math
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
FAMILY = {"bass": "bass", "drums": "drums"}
DRUM_CLASSES = {"kick", "snare", "hihat", "cymbal", "tom", "click"}
RING_CLASSES = {"cymbal", "hihat"}  # m2m.ring's lengths: the drum's own ring-out
END_TOLS = (5, 10, 20, 50, 100)


def family(stem: str, cls: str, drum_sustain_stem: str = "bass") -> str:
    if stem == "drums" and cls in RING_CLASSES:
        return "cymbals"
    if cls in DRUM_CLASSES:
        stem = drum_sustain_stem
    return FAMILY.get(stem, "melodic")


def sha16(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


RING_OUT_DB = 20.0


def decay_end_s(case_spec: dict, db: float = RING_OUT_DB) -> float:
    """Seconds after its start at which a track S 808 has faded db: synth_808 renders
    tanh(drive * x) / tanh(drive) of a sine decaying as exp(-t / decay_s), and saturation holds
    the level up. Never past the 4 decay times the synthesizer renders. Identical to track C's
    m2m.chartmetrics.decay_end_s (agreed 2026-12-09), so the two scorers derive the same 808s."""
    decay_s = float(case_spec["decay_s"])
    a = 10 ** (-db / 20)
    drive = float(case_spec.get("drive") or 0.0)
    x = math.atanh(a * math.tanh(drive)) / drive if drive > 0 else a
    return min(decay_s * math.log(1 / x), 4 * decay_s)


# Ties (agreed with track C, 2026-12-10; the same rule as C's m2m.chartmetrics.merge_ties): a
# bass note that starts within TIE_MS of the end of a note of the same stem, class and pitch
# continues it, so a chain of ties is one sound, where the truth's renderer does not re-attack a
# tie (truth.synth, truth.egmd; Slakh's sampler does). Trap's 1.5 + 2-beat bass is one 3.5-beat
# sound; the ear hears no new note at the join.
TIE_MS = 2.0
TIE_SOURCES = frozenset({"truth.synth", "truth.egmd"})
TIE_STEMS = frozenset({"bass"})


def merge_ties(events: list[dict], sr: int) -> list[dict]:
    """The events with each chain of tied notes (TIE_*) replaced by its first note, lasting to
    the chain's last end. Events without a duration pass unchanged."""
    tol = TIE_MS * sr / 1000.0
    out, chains = [], defaultdict(list)
    for e in events:
        if (
            e.get("duration_samples")
            and e["stem"] in TIE_STEMS
            and e.get("source") in TIE_SOURCES
            and e.get("pitch_midi") is not None
        ):
            chains[(e["stem"], e["class"], e["pitch_midi"])].append(e)
        else:
            out.append(e)
    for notes in chains.values():
        notes.sort(key=lambda e: e["sample"])
        cur, cur_end = notes[0], notes[0]["sample"] + notes[0]["duration_samples"]
        for e in notes[1:]:
            if abs(e["sample"] - cur_end) <= tol:
                cur_end = max(cur_end, e["sample"] + e["duration_samples"])
                continue
            out.append({**cur, "duration_samples": cur_end - cur["sample"]})
            cur, cur_end = e, e["sample"] + e["duration_samples"]
        out.append({**cur, "duration_samples": cur_end - cur["sample"]})
    return out


def truth_sounds(truth: dict, case_dir: Path, ties: bool = True) -> list[dict]:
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
        n = truth["audio"]["num_samples"]
        ring = int(decay_end_s(spec) * sr)
        out = []
        for k, s in enumerate(starts):
            cut = starts[k + 1] if k + 1 < len(starts) else n
            out.append({"stem": "bass", "class": "808", "onset": s, "end": min(cut, s + ring, n)})
    else:
        out = []
    groups: dict[tuple, dict] = {}
    events = truth["events"]
    if ties:
        events = merge_ties(events, truth["audio"]["sample_rate"])
    for e in events:
        if not e.get("duration_samples") or ("decay_s" in spec and e["stem"] == "bass"):
            continue
        k = (e["stem"], e["sample"])
        end = e["sample"] + e["duration_samples"]
        if k not in groups or end > groups[k]["end"]:
            groups[k] = {"stem": e["stem"], "class": e["class"], "onset": e["sample"], "end": end}
    out += list(groups.values())
    for g in out:
        g["family"] = family(g["stem"], g["class"])
        g["beats"] = float(T.beat_exact(g["end"]) - T.beat_exact(g["onset"]))
    return sorted(out, key=lambda g: g["onset"])


def est_sounds(
    events: list[dict], tempo_map: dict, sr: int, drum_sustain_stem: str = "bass"
) -> list[dict]:
    T = TempoMap(tempo_map["anchors"])
    out: list[dict] = []
    for e in sorted(events, key=lambda e: (e["stem"], e["sample"])):
        if not e.get("duration_samples"):
            continue
        r = {
            "stem": e["stem"],
            "class": e["class"],
            "kind": f"{e['stem']}/{e['class']}"
            + ("/bass808" if "lattice.bass808" in e.get("source", "") else ""),
            "onset": e["sample"],
            "end": e["sample"] + e["duration_samples"],
            "family": family(e["stem"], e["class"], drum_sustain_stem),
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
    """Per family: struck truth within 50 ms first, then soft truth within SOFT_WINDOW_MS."""
    out = []
    for fam in {g["family"] for g in tg} & {g["family"] for g in eg}:
        ti = [i for i, g in enumerate(tg) if g["family"] == fam]
        ej = [j for j, g in enumerate(eg) if g["family"] == fam]
        est = np.array([eg[j]["onset"] for j in ej], dtype=float)
        hard = [i for i in ti if tg[i]["class"] not in SOFT]
        soft = [i for i in ti if tg[i]["class"] in SOFT]
        got = []
        if hard:
            ref = np.array([tg[i]["onset"] for i in hard], dtype=float)
            got = [(hard[a], ej[b]) for a, b in _match(ref, est, sr, 50)]
        used = {j for _, j in got}
        rest = [j for j in ej if j not in used]
        if soft and rest:
            ref = np.array([tg[i]["onset"] for i in soft], dtype=float)
            est_r = np.array([eg[j]["onset"] for j in rest], dtype=float)
            got += [(soft[a], rest[b]) for a, b in _match(ref, est_r, sr, SOFT_WINDOW_MS)]
        out += got
    return out


def struck_matches(tg: list[dict], eg: list[dict], sr: int, tol: float) -> list[tuple[int, int]]:
    out = []
    for fam in {g["family"] for g in tg} & {g["family"] for g in eg}:
        ti = [i for i, g in enumerate(tg) if g["family"] == fam and g["class"] not in SOFT]
        ej = [j for j, g in enumerate(eg) if g["family"] == fam and g["class"] not in SOFT]
        if ti and ej:
            ref = np.array([tg[i]["onset"] for i in ti], dtype=float)
            est = np.array([eg[j]["onset"] for j in ej], dtype=float)
            out += [(ti[a], ej[b]) for a, b in _match(ref, est, sr, tol)]
    return out


def score(songs: list[tuple[list[dict], list[dict], int]], min_beats: float) -> dict:
    tp_r = {t: 0 for t in TOLS}
    tp_p = {t: 0 for t in TOLS}
    n_t = n_e = n_ts = n_es = found_t = found_e = end_t = end_e = 0
    end_err, end_ok, on_struck, on_soft = [], [], [], []
    by_class: dict[str, list] = defaultdict(lambda: [0, 0, 0, []])
    by_est: dict[str, list] = defaultdict(lambda: [0, 0, []])
    for tg, eg, sr in songs:
        lt = [g["beats"] >= min_beats for g in tg]
        le = [g["beats"] >= min_beats for g in eg]
        n_t, n_e = n_t + sum(lt), n_e + sum(le)
        n_ts += sum(x and g["class"] not in SOFT for x, g in zip(lt, tg, strict=True))
        n_es += sum(x and g["class"] not in SOFT for x, g in zip(le, eg, strict=True))
        for t in TOLS:
            m = struck_matches(tg, eg, sr, t)
            tp_r[t] += sum(lt[i] for i, _ in m)
            tp_p[t] += sum(le[j] for _, j in m)
        for i, g in enumerate(tg):
            if lt[i]:
                by_class[f"{g['family']}/{g['class']}"][1] += 1
        for j, g in enumerate(eg):
            if le[j]:
                by_est[g["kind"]][1] += 1
        for i, j in pairs(tg, eg, sr):
            t, e = tg[i], eg[j]
            err = (e["end"] - t["end"]) * 1000.0 / sr
            ok = abs(err) <= max(50.0, 0.2 * (t["end"] - t["onset"]) * 1000.0 / sr)
            if le[j]:
                found_e += 1
                end_e += ok
                by_est[e["kind"]][0] += 1
            if not lt[i]:
                continue
            by_est[e["kind"]][2].append(err)
            found_t += 1
            end_t += ok
            end_err.append(err)
            end_ok.append(ok)
            on = (e["onset"] - t["onset"]) * 1000.0 / sr
            (on_soft if t["class"] in SOFT else on_struck).append(on)
            c = by_class[f"{t['family']}/{t['class']}"]
            c[0] += 1
            c[2] += ok
            c[3].append(err)
    out: dict = {"n_truth": n_t, "n_est": n_e, "n_truth_struck": n_ts, "n_est_struck": n_es}
    for t in TOLS:
        p = tp_p[t] / n_es if n_es else None
        r = tp_r[t] / n_ts if n_ts else None
        f1 = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
        out[f"onset_f1_struck_{t}ms"] = f1
    out["recall"] = found_t / n_t if n_t else None
    out["precision"] = found_e / n_e if n_e else None
    out["end_recall"] = end_t / n_t if n_t else None
    out["end_precision"] = end_e / n_e if n_e else None
    if end_err:
        a = np.abs(end_err)
        out["end_err_ms_median"] = float(np.median(a))
        out["end_err_ms_p95"] = float(np.percentile(a, 95))
        out["end_err_ms_signed_median"] = float(np.median(end_err))
        for w in (*END_TOLS, 200):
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
            "end_within_mir": v[2] / v[0] if v[0] else None,
            "end_err_ms_signed_median": float(np.median(v[3])) if v[3] else None,
            **_within(v[3]),
        }
        for c, v in sorted(by_class.items())
    }
    out["by_est"] = {
        c: {
            "n": v[1],
            "precision": v[0] / v[1] if v[1] else None,
            "n_pairs": len(v[2]),
            "end_err_ms_signed_median": float(np.median(v[2])) if v[2] else None,
            **_within(v[2]),
        }
        for c, v in sorted(by_est.items())
    }
    return out


def _within(errs: list[float]) -> dict:
    a = np.abs(errs)
    return {f"end_within_{w}ms": float(np.mean(a <= w)) if len(a) else None for w in END_TOLS}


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
    ap.add_argument("--drum-sustain-stem", default="bass")
    ap.add_argument("--no-ties", action="store_true", help="count tied truth notes apart")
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
        tg = truth_sounds(truth, audio.parent, ties=not a.no_ties)
        eg = est_sounds(chart["events"], truth["tempo_map"], sr, a.drum_sustain_stem)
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
            "ties": "apart" if a.no_ties else f"merged (TIE_MS {TIE_MS}, bass, truth.synth/egmd)",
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
