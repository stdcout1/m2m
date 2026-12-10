"""Track V truth: independent methods against m2m.vocal_ref on vocadito (real singing).

Runs in the vocal_ref environment (shared/envs/vocal_ref: praat-parselmouth 0.4.6 with
Praat 6.1.38, GPL-3.0; pyreaper 0.0.11, MIT, wrapping REAPER, Apache-2.0; librosa 0.11.0,
ISC), isolated, with every path an argument:

    shared/envs/vocal_ref/bin/python -I scripts/track_v/truth/methods_eval.py \
        --src src --root shared/datasets/vocadito_raw/x \
        --rows shared/cache/track_v/truth/vocadito/clean.rows.json \
        --out shared/cache/track_v/truth/methods [--tracks 1,2] [--no-pyin]

For each note labelled from annotator A1's hints (rows from vocadito_eval.py `label`):

- voicing start (notes the labeller finds after a break in the voice): the first epoch of
  the voiced run containing the labeller's vowel onset, from REAPER (glottal closure
  instants; Talkin, https://github.com/google/REAPER) and from Praat's periodic
  cross-correlation point process (Boersma & Weenink, https://www.praat.org), and the first
  voiced frame of pYIN (Mauch & Dixon 2014; librosa, 5 ms hop, centred 46 ms frames); a run reaching back past the labeller's
  search window counts as continuous voicing (`*_continuous`), not as an error.
- vowel onset with the labeller's own level rule (vocal_ref.level_landmarks, same band,
  level and peak rule) on other cycles: REAPER's epochs instead of zero-frequency epochs;
  and on a frame envelope with no cycles at all (vowel-band power, centred moving mean over
  one period of the annotated pitch, 0.25 ms hop).

Each is reported as method minus labeller (ms), by the labeller's onset context, on all
notes and on robust ones. Writes OUT/methods.rows.json and OUT/methods.summary.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

CONTEXTS = ("silence", "unvoiced", "voiced_consonant", "legato")


def stats(v) -> dict:
    v = [e for e in v if e is not None]
    if not v:
        return {"n": 0}
    e = np.asarray(v, dtype=float)
    a = np.abs(e)
    med = float(np.median(e))
    return {
        "n": len(e),
        "median": round(med, 3),
        "mad": round(float(np.median(np.abs(e - med))), 3),
        "abs_median": round(float(np.median(a)), 3),
        "abs_p95": round(float(np.percentile(a, 95)), 3),
        "abs_p99": round(float(np.percentile(a, 99)), 3),
        **{f"within_{t}ms": round(float(np.mean(a <= t)), 4) for t in (1, 2, 3, 5, 10)},
    }


def runs(times: np.ndarray, max_ratio: float = 1.6, max_gap: float = 0.025) -> list[np.ndarray]:
    """Split epoch times (s) into voiced runs at gaps longer than max_gap or than max_ratio
    times the previous period."""
    if len(times) == 0:
        return []
    out, cur = [], [times[0]]
    for a, b in zip(times[:-1], times[1:], strict=True):
        gap = b - a
        prev = cur[-1] - cur[-2] if len(cur) > 1 else gap
        if gap > max_gap or gap > max_ratio * prev:
            out.append(np.asarray(cur))
            cur = [b]
        else:
            cur.append(b)
    out.append(np.asarray(cur))
    return out


def run_containing(rs: list[np.ndarray], t: float) -> np.ndarray | None:
    for r in rs:
        if r[0] - 0.003 <= t <= r[-1] + 0.003:
            return r
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src", required=True, help="the repository's src directory (m2m)")
    ap.add_argument("--root", required=True)
    ap.add_argument("--rows", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tracks", default=None)
    ap.add_argument("--no-pyin", action="store_true")
    ap.add_argument("--pyin-hop", type=int, default=220, help="samples (220: 5 ms)")
    a = ap.parse_args()
    sys.path.insert(0, str(Path(a.src).resolve()))
    import librosa
    import parselmouth
    import pyreaper
    import soundfile as sf
    from parselmouth.praat import call

    from m2m import vocal_ref as vr

    p = vr.settings(None)
    rows = [r for r in json.loads(Path(a.rows).read_text())["rows"] if r["hint_from"] == "A1"]
    tracks = sorted({r["track"] for r in rows})
    if a.tracks:
        tracks = [t for t in tracks if t in {int(x) for x in a.tracks.split(",")}]
    out_rows = []
    for tid in tracks:
        x, sr = sf.read(
            str(Path(a.root) / "Audio" / f"vocadito_{tid}.wav"), dtype="float64", always_2d=True
        )
        x = x.mean(axis=1)
        ms = sr / 1000.0
        # REAPER
        xi = np.round(np.clip(x, -1, 32767 / 32768) * 32768).astype(np.int16)
        pm_t, pm, _ft, _f0, _c = pyreaper.reaper(
            xi,
            sr,
            minf0=70.0,
            maxf0=1100.0,
            do_high_pass=True,
            do_hilbert_transform=False,
            inter_pulse=0.01,
            frame_period=0.005,
            unvoiced_cost=0.9,
        )
        rea = np.asarray(pm_t, dtype=float)[np.asarray(pm) > 0]
        rea_runs = runs(rea)
        # Praat
        snd = parselmouth.Sound(x, sampling_frequency=sr)
        pp = call(snd, "To PointProcess (periodic, cc)", 70.0, 1100.0)
        n_pts = int(call(pp, "Get number of points"))
        pra = np.array([call(pp, "Get time from index", i) for i in range(1, n_pts + 1)])
        pra_runs = runs(pra)
        # pYIN
        if not a.no_pyin:
            hop = a.pyin_hop
            _f, vflag, _vp = librosa.pyin(
                x, fmin=70.0, fmax=1100.0, sr=sr, frame_length=2048, hop_length=hop, center=True
            )
            ft = np.arange(len(vflag)) * hop / sr
        xs = vr.prep(x, sr, p)
        yb = vr.band_signal(xs, sr, p["level_band"])
        tr_rows = sorted([r for r in rows if r["track"] == tid], key=lambda r: r["t_annot"])
        for i, r in enumerate(tr_rows):
            on = r["t_annot"]
            prev_on = tr_rows[i - 1]["t_annot"] if i else None
            nxt = tr_rows[i + 1]["t_annot"] if i + 1 < len(tr_rows) else None
            vo, vs = r.get("vowel_onset"), r.get("voicing_start")
            res = {
                "track": tid,
                "idx": r["idx"],
                "context": r.get("context"),
                "robust": bool(r.get("robust")),
                "vowel_onset": vo,
                "voicing_start": vs,
            }
            # The labeller's search window: a run reaching back past it is continuous voicing
            lo_win = max(on - 300 * ms, (prev_on + 40 * ms) if prev_on is not None else 0)
            if vo is not None and vs is not None:  # after a break: voicing starts
                for name, rs in (("reaper", rea_runs), ("praat", pra_runs)):
                    run = run_containing(rs, vo / sr)
                    if run is None:
                        res[f"vs_{name}"] = None
                    elif run[0] * sr < lo_win:
                        res[f"vs_{name}_continuous"] = True
                    else:
                        res[f"vs_{name}"] = (run[0] * sr - vs) / ms
                if not a.no_pyin:
                    k = int(round(vo / a.pyin_hop))
                    if 0 <= k < len(vflag) and vflag[k]:
                        j = k
                        while j > 0 and vflag[j - 1]:
                            j -= 1
                        if ft[j] * sr < lo_win:
                            res["vs_pyin_continuous"] = True
                        else:
                            res["vs_pyin"] = (ft[j] * sr - vs) / ms
            if vo is not None:
                # The level rule on REAPER's cycles
                after_break = vs is not None
                anchor = r.get("attack_peak") or on + 70 * ms
                hi = min(
                    anchor + (p["peak_after_ms"] + 5) * ms,
                    (nxt - 5 * ms) if nxt is not None else 1e18,
                )
                run = run_containing(rea_runs, vo / sr) if after_break else None
                if run is not None and run[0] * sr >= lo_win:
                    cyc = np.round(run * sr).astype(np.int64)
                else:  # no break for REAPER (or none for the labeller): the window's cycles
                    after_break = False
                    cyc = np.round(rea * sr).astype(np.int64)
                    cyc = cyc[cyc >= lo_win]
                if cyc is not None:
                    cyc = cyc[cyc <= hi]
                if cyc is not None and len(cyc) >= 3:
                    t, pw = vr.cycle_power(yb, cyc)
                    k_anchor = int(np.argmin(np.abs(t - anchor)))
                    lv = vr.level_landmarks(
                        t, pw, after_break, k_anchor, {**p, "_ms": ms}, t_ref=on
                    )
                    if lv["vowel_onset"] is not None:
                        res["vo_reaper_cycles"] = (lv["vowel_onset"] - vo) / ms
                # The level rule on a frame envelope (no cycles)
                period = int(round(sr / float(r["pitch_hz"])))
                lo = int(max(0, on - 300 * ms, (prev_on + 40 * ms) if prev_on is not None else 0))
                if after_break:
                    lo = int(max(lo, vs - 30 * ms))
                hi_i = int(min(len(x) - 1, hi))
                if hi_i - lo > 4 * period:
                    seg = yb[max(0, lo - period) : hi_i + period] ** 2
                    env = np.convolve(seg, np.ones(period) / period, mode="same")
                    off = lo - max(0, lo - period)
                    step = max(1, int(round(0.25 * ms)))
                    idx = np.arange(off, off + (hi_i - lo), step)
                    t = (idx - off + lo).astype(float)
                    pw = np.maximum(env[idx], 1e-30)
                    k_anchor = int(np.argmin(np.abs(t - anchor)))
                    lv = vr.level_landmarks(t, pw, False, k_anchor, {**p, "_ms": ms}, t_ref=on)
                    if lv["vowel_onset"] is not None:
                        res["vo_frame_env"] = (lv["vowel_onset"] - vo) / ms
            out_rows.append(res)
        print(f"track {tid}: {len(tr_rows)} notes", flush=True)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "methods.rows.json").write_text(json.dumps(out_rows, default=float))
    summ = {}
    for key in ("vs_reaper", "vs_praat", "vs_pyin", "vo_reaper_cycles", "vo_frame_env"):
        s = {
            "all": stats(r.get(key) for r in out_rows),
            "robust": stats(r.get(key) for r in out_rows if r["robust"]),
        }
        for c in CONTEXTS:
            s[c] = stats(r.get(key) for r in out_rows if r["context"] == c)
            s[f"{c}_robust"] = stats(
                r.get(key) for r in out_rows if r["context"] == c and r["robust"]
            )
        s["continuous"] = sum(1 for r in out_rows if r.get(f"{key}_continuous"))
        s["missing"] = sum(
            1
            for r in out_rows
            if r.get(key) is None
            and (
                r["vowel_onset"] is not None
                and (not key.startswith("vs") or r["voicing_start"] is not None)
            )
        )
        summ[key] = s
    (out / "methods.summary.json").write_text(json.dumps(summ, indent=1))
    for k, s in summ.items():
        print(k, "all", s["all"], "robust", s["robust"])


if __name__ == "__main__":
    main()
