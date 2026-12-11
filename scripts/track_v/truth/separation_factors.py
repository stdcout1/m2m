"""Track V truth: what makes separation move a vocal onset? Reads separation_eval.py's rows.

    python -I scripts/track_v/truth/separation_factors.py --dataset DS --work WORK \
        --rows shared/cache/track_v/truth/separation/separation.rows.json --out OUT

Per note (time t = the true stem's chart time from landmarks.json), all in the labeller's level
band (m2m.vocal_ref DEFAULTS["level_band"], the causal band-pass the vowel onset is read from):

- var_db: true vocal stem over the backing (the sum of the other true stems), power over
  [t, t + 50 ms]: how loud the note is against the band in the mix.
- leak_db: the separator's error (separated minus true vocal stem) over [t - 30 ms, t],
  relative to the true vocal stem over [t, t + 50 ms]. The vowel onset is the first time the
  level curve reaches its peak minus 10 dB, so error above about -10 dB before the onset can
  pull it early.
- pre_db: the true vocal stem over [t - 30 ms, t] relative to [t, t + 50 ms] (how far the note
  rises out of what precedes it on the true stem).

Writes OUT/separation.factors.json: per-note values, per-quartile and per-song shares of
|separated - true| beyond 3 and 5 ms (early and late separately), and the per-song gain.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m import vocal_ref as vr
from m2m.jsonio import read_json

SR = 44100
PRE_MS, POST_MS = 30.0, 50.0


def mono(path: Path) -> np.ndarray:
    pcm, _sr = audio_io.read_pcm16(path)
    return pcm.astype(np.float64).mean(axis=1) / 32768.0


def power(y: np.ndarray, a: int, b: int) -> float:
    a, b = max(a, 0), min(b, len(y))
    return float(np.mean(y[a:b] ** 2)) if b > a else 0.0


def db(num: float, den: float) -> float:
    return float(10 * np.log10(max(num, 1e-20) / max(den, 1e-20)))


def shares(sel: list[dict]) -> dict:
    d = np.asarray([r["d"] for r in sel], dtype=float)
    if not len(d):
        return {"n": 0}
    return {
        "n": len(d),
        "median": round(float(np.median(d)), 3),
        "beyond_3ms": round(float(np.mean(np.abs(d) > 3)), 4),
        "beyond_5ms": round(float(np.mean(np.abs(d) > 5)), 4),
        "early_3ms": round(float(np.mean(d < -3)), 4),
        "late_3ms": round(float(np.mean(d > 3)), 4),
    }


def by_quartile(rows: list[dict], key: str) -> list[dict]:
    v = np.asarray([r[key] for r in rows], dtype=float)
    edges = np.percentile(v, [0, 25, 50, 75, 100])
    out = []
    for i in range(4):
        lo, hi = edges[i], edges[i + 1]
        sel = (
            [r for r in rows if lo <= r[key] <= hi]
            if i == 3
            else [r for r in rows if lo <= r[key] < hi]
        )
        out.append({"range_db": [round(float(lo), 1), round(float(hi), 1)], **shares(sel)})
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--rows", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--group", default=None, help="only this group (calibration, evaluation)")
    ap.add_argument("--vocals", default=None, help="only this vocal source (vocadito, vocalset)")
    a = ap.parse_args()
    ds = Path(a.dataset)
    doc = read_json(a.rows)
    index = read_json(ds / "index.json")
    band = tuple(vr.DEFAULTS["level_band"])
    pre, post = int(PRE_MS * SR / 1000), int(POST_MS * SR / 1000)
    notes, songs = [], {}
    by_song: dict[str, list[dict]] = {}
    for r in doc["rows"]:
        if r["d_chart_time"] is None or (a.group and r["group"] != a.group):
            continue
        if a.vocals and r.get("vocals", "vocadito") != a.vocals:
            continue
        by_song.setdefault(r["song"], []).append(r)
    for name, rs in sorted(by_song.items()):
        sd = ds / name
        voc = mono(sd / "stems" / "vocals.flac")
        back = sum(mono(p) for p in sorted((sd / "stems").glob("*.flac")) if p.stem != "vocals")
        sep = mono(Path(doc["songs"][name]))
        n = min(len(voc), len(sep), len(back))
        voc, sep, back = voc[:n], sep[:n], back[:n]
        mix = mono(sd / "mix.flac")[:n]
        resid = db(power(mix - voc - back, 0, n), power(mix, 0, n))
        vb, bb, eb = (vr.band_signal(y, SR, band) for y in (voc, back, sep - voc))
        side = {x["id"]: x for x in read_json(sd / "landmarks.json")["notes"]}
        for r in rs:
            t = int(side[r["id"]]["chart_time"])
            p_note = power(vb, t, t + post)
            notes.append(
                {
                    "song": name,
                    "id": r["id"],
                    "source": r["source"],
                    "context": r["context"],
                    "d": r["d_chart_time"],
                    "var_db": round(db(p_note, power(bb, t, t + post)), 2),
                    "leak_db": round(db(power(eb, t - pre, t), p_note), 2),
                    "pre_db": round(db(power(vb, t - pre, t), p_note), 2),
                }
            )
        songs[name] = {
            "gain_db": index["cases"][name]["gain_db"],
            "group": index["cases"][name]["group"],
            "mix_minus_stems_db": round(resid, 1),
            **shares([x for x in notes if x["song"] == name and x["source"] == "truth.vocal_ref"]),
        }
        print(f"{name}: {len(rs)} notes; mix minus stems {resid:.1f} dB", flush=True)
    tight = [x for x in notes if x["source"] == "truth.vocal_ref"]
    summ = {
        "band_hz": band,
        "windows_ms": {"pre": PRE_MS, "post": POST_MS},
        "group": a.group,
        "vocals": a.vocals,
        "tight": shares(tight),
        "tight_by_var_db": by_quartile(tight, "var_db"),
        "tight_by_leak_db": by_quartile(tight, "leak_db"),
        "tight_by_pre_db": by_quartile(tight, "pre_db"),
        "tight_leak_above_-10db": shares([x for x in tight if x["leak_db"] > -10]),
        "tight_leak_below_-20db": shares([x for x in tight if x["leak_db"] < -20]),
        "songs": songs,
    }
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = "separation.factors" + "".join(f".{x}" for x in (a.group, a.vocals) if x)
    (out / f"{stem}.json").write_text(json.dumps({"summary": summ, "notes": notes}, indent=1))
    print(
        json.dumps({k: summ[k] for k in ("tight", "tight_by_var_db", "tight_by_leak_db")}, indent=1)
    )


if __name__ == "__main__":
    main()
