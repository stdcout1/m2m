"""Track V truth: does separation preserve vocal onsets? Separated minus true, per note.

    python scripts/track_v/truth/separation_eval.py --dataset shared/datasets/tier_b_vocal_construct \
        --work shared/cache/track_v/truth/split_work --out shared/cache/track_v/truth/separation

For every song of the constructed set whose mix the work directory separated (matched by the
canonical audio's PCM hash in 00_audio/audio.json), m2m.vocal_ref labels the separated vocal
stem (10_stems/<separator>/...vocals...) and the true one (stems/vocals.flac) from the same
hints (the vocadito notes the dataset was built from, at their placed times). Reported,
separated minus true, per landmark: median, MAD, |.| p95 and p99, share beyond 1, 3 and 5 ms,
and notes the true stem times but the separated one does not (missing); split by truth
source (tight, loose), by the labeller's onset context on the true stem, and for notes that
are robust on both. Writes OUT/separation.rows.json and OUT/separation.summary.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m import tier_b_vocal_construct as vc
from m2m import vocal_ref as vr
from m2m.jsonio import read_json

LANDMARKS = ("chart_time", "vowel_onset", "voicing_start", "sound_start", "steepest")
CONTEXTS = ("silence", "unvoiced", "voiced_consonant", "legato")


def stats(v) -> dict:
    v = list(v)
    miss = sum(e is None for e in v)
    e = np.asarray([x for x in v if x is not None], dtype=float)
    out = {"n": len(v), "missing": miss}
    if len(e):
        a = np.abs(e)
        med = float(np.median(e))
        out.update(
            median=round(med, 3),
            mad=round(float(np.median(np.abs(e - med))), 3),
            abs_p95=round(float(np.percentile(a, 95)), 3),
            abs_p99=round(float(np.percentile(a, 99)), 3),
            beyond_1ms=round(float(np.mean(a > 1)), 4),
            beyond_3ms=round(float(np.mean(a > 3)), 4),
            beyond_5ms=round(float(np.mean(a > 5)), 4),
        )
    return out


def song_hints(song: dict, tracks: dict, cache: dict) -> list[dict]:
    """The hints tier_b_vocal_construct.build_song labels the vocal stem from."""
    hints = []
    for p in song["phrases"]:
        if p["track"] not in cache:
            cache[p["track"]] = len(vc.read_voice(tracks[p["track"]]["audio"]))
        notes = tracks[p["track"]]["notes"]
        for k in vc.phrases_of(notes, cache[p["track"]])[p["phrase"]]["notes"]:
            nt = notes[k]
            hints.append(
                {
                    "onset": int(round(nt["onset"] * vc.SR)) + p["shift"],
                    "pitch_hz": 440 * 2 ** ((nt["midi"] - 69) / 12),
                    "key": (p["track"], k),
                }
            )
    hints.sort(key=lambda h: (h["onset"], h["key"]))
    return hints


def separated_vocals(work: Path, pcm_sha: str) -> Path | None:
    for aj in work.glob("*/00_audio/audio.json"):
        doc = read_json(aj)
        if doc.get("pcm_sha256") == pcm_sha or doc.get("audio", {}).get("pcm_sha256") == pcm_sha:
            if not (aj.parent.parent / "chart.json").exists():
                return None  # still being separated by a running job: not finished
            cands = sorted(aj.parent.parent.glob("10_stems/*/*vocals*.flac"))
            cands += sorted(aj.parent.parent.glob("10_stems/*/*/*vocals*.flac"))
            return cands[0] if cands else None
    return None


def mono(path: Path) -> np.ndarray:
    pcm, _sr = audio_io.read_pcm16(path)
    return pcm.astype(np.float64).mean(axis=1) / 32768.0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--manifest", default=str(vc.MANIFEST))
    ap.add_argument("--vocadito", default=None)
    ap.add_argument("--vocalset", default=None)
    a = ap.parse_args()
    ds, work = Path(a.dataset), Path(a.work)
    manifest = read_json(a.manifest)
    voc = Path(a.vocadito) if a.vocadito else ds.parent / "vocadito_raw" / "x"
    tracks: dict = vc.read_vocadito(voc)
    if any(s.get("source") == vc.VOCALSET for s in manifest["songs"]):
        vs = Path(a.vocalset) if a.vocalset else ds.parent / "vocalset_raw" / "x" / "FULL"
        tracks.update(vc.read_vocalset(vs, read_json(vc.VOCALSET_NOTES)))
    cache: dict = {}
    rows, songs = [], {}
    for song in manifest["songs"]:
        name = song["case"]
        truth = read_json(ds / name / "truth.chart.json")
        sep = separated_vocals(work, truth["audio"]["pcm_sha256"])
        if sep is None:
            songs[name] = "not separated"
            continue
        hints = song_hints(song, tracks, cache)
        plain = [{"onset": h["onset"], "pitch_hz": h["pitch_hz"]} for h in hints]
        lab_true = vr.label_notes(mono(ds / name / "stems" / "vocals.flac"), vc.SR, plain)
        lab_sep = vr.label_notes(mono(sep), vc.SR, plain)
        side = {
            (n["track"], n["note_index"]): n
            for n in read_json(ds / name / "landmarks.json")["notes"]
        }
        for h, lt, ls in zip(hints, lab_true, lab_sep, strict=True):
            n = side.get(h["key"])
            if n is None:  # a segmented note the build dropped (its onset repeated another's)
                continue
            if lt.get("chart_time") != n.get("chart_time"):
                raise AssertionError(f"{name}: true-stem label differs from landmarks.json")
            rows.append(
                {
                    "song": name,
                    "group": song["group"],
                    "vocals": song.get("source", "vocadito"),
                    "id": n.get("id"),
                    "source": n.get("source"),
                    "context": lt.get("context"),
                    "robust_true": bool(lt.get("robust")),
                    "robust_sep": bool(ls.get("robust")),
                    "context_sep": ls.get("context"),
                    **{
                        f"d_{k}": (
                            None
                            if lt.get(k) is None or ls.get(k) is None
                            else (ls[k] - lt[k]) * 1000.0 / vc.SR
                        )
                        for k in LANDMARKS
                    },
                    **{f"has_{k}": lt.get(k) is not None for k in LANDMARKS},
                }
            )
        songs[name] = str(sep)
        print(f"{name}: {len(hints)} notes, separated stem {sep}", flush=True)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "separation.rows.json").write_text(json.dumps({"songs": songs, "rows": rows}))

    def block(sel):
        return {k: stats(r[f"d_{k}"] for r in sel if r[f"has_{k}"]) for k in LANDMARKS}

    summ = {
        "songs": songs,
        "all": block(rows),
        "tight": block([r for r in rows if r["source"] == vc.SOURCE_TIGHT]),
        "loose": block([r for r in rows if r["source"] == vc.SOURCE_LOOSE]),
        "robust_both": block([r for r in rows if r["robust_true"] and r["robust_sep"]]),
        "tight_still_robust": round(
            float(np.mean([r["robust_sep"] for r in rows if r["source"] == vc.SOURCE_TIGHT])), 4
        )
        if any(r["source"] == vc.SOURCE_TIGHT for r in rows)
        else None,
        "context_changed": round(
            float(np.mean([r["context"] != r["context_sep"] for r in rows])), 4
        )
        if rows
        else None,
        "by_context_tight": {
            c: block([r for r in rows if r["source"] == vc.SOURCE_TIGHT and r["context"] == c])
            for c in CONTEXTS
        },
        "by_group_tight": {
            g: block([r for r in rows if r["source"] == vc.SOURCE_TIGHT and r["group"] == g])
            for g in ("calibration", "evaluation")
        },
    }
    (out / "separation.summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps({k: summ[k]["chart_time"] for k in ("all", "tight", "robust_both")}, indent=1))


if __name__ == "__main__":
    main()
