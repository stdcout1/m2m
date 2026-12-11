"""How precise m2m.align is (docs/tracks/B.md, "The aligner").

**Renders, exact truth.** For each GigaMIDI song (whole, as the human's recordings will be):
- R is the MIDI rendered straight with one SoundFont, the plain sum of its parts: what
  m2m.align renders for a real recording.
- X, the "recording", is the same MIDI rendered with the other SoundFont through a known warp
  and mixed like the genre sets (part levels, a synthetic room; m2m.tier_b_gigamidi.mix_parts).
  The warp is a tempo scale, a slow sinusoidal tempo drift, and Gaussian jitter per gesture
  (the notes one channel starts on one tick move together; each drum note moves alone), and
  can leave a section out (`--cut`), to test the arrangement check.
- X's truth is every note's own attack start, measured as in the genre sets.

The aligner sees R, its note times, and X. Its error is its time for a note minus X's truth,
per part, reported at 5, 10, 20 and 50 ms, after the coarse map alone and after refinement.

**RWC-P, real recordings.** R is RWC's own MIDI file of the song (RWC-MDB-P-2001_MIDI)
rendered with Fluid R3; X is the CD recording. There is no exact truth: the aligner's times are
compared with AIST's hand-labelled beats (10 ms resolution) and with the two published
alignments, AIST's synchronized MIDI (SMF_SYNC, by hand-corrected beats) and Balke et al.'s
DTW-aligned MIDI (rwc-annotations MIDI_aligned).
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import align, midifile
from m2m import tier_b_gigamidi as tg
from m2m.jsonio import read_json, write_json
from m2m.paths import datasets_dir, results_dir
from m2m.tier_b_slakh_split import TickClock, bar_entries, bar_lines

TOLS_MS = (5, 10, 20, 50)


@dataclass
class Warp:
    t0: float
    scale: float = 1.03
    amp_s: float = 0.4
    period_s: float = 25.0
    jitter_ms: float = 8.0
    seed: int = 0
    cut: tuple[float, float] | None = None  # MIDI seconds [a, b) left out of X
    gesture: dict[int, tuple] | None = None  # note index -> gesture key (shared jitter)

    def base(self, t: float, clamp: bool = False) -> float:
        u = t - self.t0
        if self.cut:
            a, b = self.cut
            if a <= t < b:
                if not clamp:
                    return math.nan
                u = a - self.t0
            elif t >= b:
                u -= b - a
        return self.t0 + u * self.scale + self.amp_s * math.sin(2 * math.pi * u / self.period_s)

    def __call__(self, t: float, idx: int | None) -> float:
        if idx is None:
            return self.base(t, clamp=True)
        y = self.base(t)
        if not math.isfinite(y) or self.jitter_ms <= 0:
            return y
        key = (self.gesture or {}).get(idx, (idx,))
        h = abs(hash((self.seed, *key))) % (2**32)
        return y + np.random.default_rng(h).normal(0.0, self.jitter_ms / 1000.0)


def gestures(song: midifile.MidiSong) -> dict[int, tuple]:
    return {
        i: (nt.channel, nt.on, nt.pitch) if nt.drum else (nt.channel, nt.on)
        for i, nt in enumerate(song.notes)
    }


def group_onsets(rows: list[dict], sr: int, group_ms: float = align.GROUP_MS) -> list[align.Onset]:
    """Notes of one part (of one drum class, for drums) starting within group_ms of the
    group's first note: one onset."""
    by: dict[tuple, list[dict]] = {}
    for r in rows:
        by.setdefault((r["stem"], r["class"] if r["stem"] == "drums" else ""), []).append(r)
    out = []
    lim = group_ms * sr / 1000.0
    for (part, _cls), rs in by.items():
        rs.sort(key=lambda r: r["sample"])
        cur: list[dict] = []
        for r in rs + [None]:
            if r is not None and cur and r["sample"] - cur[0]["sample"] <= lim:
                cur.append(r)
                continue
            if cur:
                t = float(cur[0]["sample"])
                out.append(
                    align.Onset(
                        part=part,
                        t_r=t,
                        pitches=tuple(sorted({c["pitch_midi"] for c in cur if "pitch_midi" in c})),
                        drum_classes=tuple(sorted({c["class"] for c in cur}))
                        if part == "drums"
                        else (),
                        members=[c["note_index"] for c in cur],
                        offsets=[c["sample"] - t for c in cur],
                    )
                )
            cur = [r] if r is not None else []
    out.sort(key=lambda o: o.t_r)
    return out


def summarize(errs_ms: list[float]) -> dict:
    a = np.abs(np.asarray(errs_ms, dtype=float))
    if not len(a):
        return {"n": 0}
    return {
        "n": int(len(a)),
        **{f"within_{t}ms": round(float(np.mean(a <= t)), 4) for t in TOLS_MS},
        "p50_ms": round(float(np.percentile(a, 50)), 2),
        "p95_ms": round(float(np.percentile(a, 95)), 2),
        "bias_ms": round(float(np.median(errs_ms)), 2),
    }


def render_pair(md5: str, data: bytes, warp_kw: dict, seed: int, cache: Path | None) -> dict:
    """R, X and their note times (module docstring), cached as .npz when `cache` is given."""
    tag = "_".join(f"{k}{v}" for k, v in sorted(warp_kw.items()))
    f = cache / f"{md5}_{seed}_{tag}.npz" if cache else None
    if f is not None and f.exists():
        z = np.load(f, allow_pickle=False)
        return {
            "yr": z["yr"],
            "yx": z["yx"],
            "rows_r": json.loads(str(z["rows_r"])),
            "truth_x": {int(k): v for k, v in json.loads(str(z["truth_x"])).items()},
            "meta": json.loads(str(z["meta"])),
        }
    rng = random.Random(f"align:{seed}:{md5}")
    song = midifile.parse(data)
    clock = TickClock(song.tempos, song.division)
    lines = bar_lines(bar_entries(song.sigs, song.division), song.division, song.last_tick)
    vocal = {k for k, name in song.track_names.items() if name and tg.VOCAL_NAME.search(name)}
    b0 = tg.first_bar_line(lines, min(n.on for n in song.notes))
    start_s = clock.seconds(b0) - Fraction(tg.LEAD_IN_S)
    end_s = max(clock.seconds(n.off) for n in song.notes) + Fraction(tg.TAIL_S)
    n = int(math.ceil((end_s - start_s) * tg.SR))
    keys = sorted(tg.SOUNDFONTS)
    k = rng.randrange(2)
    sf_r, sf_x = tg.soundfont(keys[k]), tg.soundfont(keys[1 - k])
    t0 = time.time()
    rr = tg.render(song, clock, sf_r, start_s, n, {}, vocal)
    yr = sum(rr.parts.values()).mean(axis=1)
    rows_r = [r for r in rr.rows if 0 <= r["sample"] < n]
    del rr
    warp = Warp(float(start_s), seed=seed, gesture=gestures(song), **warp_kw)
    n_x = int(math.ceil((warp.base(float(end_s), clamp=True) - float(start_s)) * tg.SR))
    n_x = max(n_x, n) + tg.SR
    rx = tg.render(song, clock, sf_x, start_s, n_x, {}, vocal, warp=warp)
    stems, _, gain = tg.mix_parts(rx.parts, rng)
    yx = (sum(stems.values()) * gain).mean(axis=1)
    truth_x = {r["note_index"]: r for r in rx.rows if 0 <= r["sample"] < n_x}
    del rx, stems
    meta = {
        "soundfont_r": keys[k],
        "soundfont_x": keys[1 - k],
        "seconds": round(n / tg.SR, 1),
        "render_s": round(time.time() - t0, 1),
    }
    out = {
        "yr": yr.astype(np.float32),
        "yx": yx.astype(np.float32),
        "rows_r": rows_r,
        "truth_x": truth_x,
        "meta": meta,
    }
    if f is not None:
        f.parent.mkdir(parents=True, exist_ok=True)
        np.savez(
            f,
            yr=out["yr"],
            yx=out["yx"],
            rows_r=json.dumps(rows_r, default=float),
            truth_x=json.dumps(truth_x, default=float),
            meta=json.dumps(meta),
        )
    return out


def eval_render(md5: str, data: bytes, warp_kw: dict, seed: int, cache: Path | None = None) -> dict:
    pair = render_pair(md5, data, warp_kw, seed, cache)
    yr, yx, rows_r, truth_x = pair["yr"], pair["yx"], pair["rows_r"], pair["truth_x"]
    t1 = time.time()
    onsets = group_onsets(rows_r, tg.SR)
    al = align.coarse_align(yr, yx, tg.SR)
    placed = align.place_onsets(onsets, yr, yx, al.tmap, tg.SR)
    align_s = time.time() - t1

    per: dict[str, dict[str, list[float]]] = {}
    refined = {}
    for o, p in zip(onsets, placed, strict=True):
        slope = al.tmap.slope(o.t_r, tg.SR)
        for idx, off in zip(o.members, o.offsets, strict=True):
            tx = truth_x.get(idx)
            if tx is None:
                continue
            tight = tx["source"] == "truth.render"
            fine = (p.t_x + off * slope - tx["sample"]) * 1000.0 / tg.SR
            coarse = (p.coarse_x + off * slope - tx["sample"]) * 1000.0 / tg.SR
            d = per.setdefault(
                o.part, {"fine": [], "coarse": [], "fine_tight": [], "fine_refined": []}
            )
            d["fine"].append(fine)
            d["coarse"].append(coarse)
            if tight:
                d["fine_tight"].append(fine)
            if p.refined:
                d["fine_refined"].append(fine)
            refined.setdefault(o.part, []).append(p.refined)
    out_parts = {}
    for part, d in per.items():
        out_parts[part] = {
            "refined_share": round(float(np.mean(refined[part])), 4),
            **{key: summarize(v) for key, v in d.items()},
        }
    return {
        "md5": md5,
        **pair["meta"],
        "notes_r": len(rows_r),
        "notes_x": len(truth_x),
        "diagnostics": al.diagnostics,
        "rejected_because": align.accept(al.diagnostics),
        "align_s": round(align_s, 1),
        "parts": out_parts,
        "_errs": per,
    }


def pooled(songs: list[dict]) -> dict:
    out: dict[str, dict] = {}
    parts = sorted({p for s in songs for p in s["_errs"]})
    for part in parts:
        keys = sorted({k for s in songs for k in s["_errs"].get(part, {})})
        out[part] = {
            k: summarize([e for s in songs for e in s["_errs"].get(part, {}).get(k, [])])
            for k in keys
        }
    allk = ("fine", "coarse", "fine_tight")
    out["all"] = {
        k: summarize([e for s in songs for d in s["_errs"].values() for e in d.get(k, [])])
        for k in allk
    }
    return out


# ------------------------------------------------------------------------------------ #
# RWC-P: real recordings
# ------------------------------------------------------------------------------------ #


def rwc_paths() -> dict[str, Path]:
    d = datasets_dir()
    ann = (
        next((d / "rwc_annotations_raw").glob("rwc-annotations-*")) / "01_annotations_preprocessed"
    )
    return {
        "ann": ann,
        "archive": next((d / "rwc_annotations_archive_raw").glob("rwc-annotations-archive-*")),
        "audio": d / "rwc_p_raw" / "RWC-P",
    }


def render_whole(song: midifile.MidiSong, sf_key: str) -> tuple[Fraction, int, np.ndarray, list]:
    """The whole MIDI rendered straight, as m2m.align would: (start, length, mono R, rows)."""
    clock = TickClock(song.tempos, song.division)
    lines = bar_lines(bar_entries(song.sigs, song.division), song.division, song.last_tick)
    b0 = tg.first_bar_line(lines, min(nt.on for nt in song.notes))
    start_s = clock.seconds(b0) - Fraction(tg.LEAD_IN_S)
    end_s = max(clock.seconds(nt.off) for nt in song.notes) + Fraction(tg.TAIL_S)
    n = int(math.ceil((end_s - start_s) * tg.SR))
    rr = tg.render(song, clock, tg.soundfont(sf_key), start_s, n, {}, set())
    yr = sum(rr.parts.values()).mean(axis=1).astype(np.float32)
    rows = [r for r in rr.rows if 0 <= r["sample"] < n]
    return start_s, n, yr, rows


def pair_notes(a: midifile.MidiSong, b: midifile.MidiSong) -> dict[int, int]:
    """Note index in `a` -> in `b`, for two versions of one MIDI whose notes differ in time
    only: by (track name, pitch), in order, where both have the same count. (Balke's aligned
    files split some tracks in two and renumber channels; the names stay.)"""
    ka: dict[tuple, list[int]] = {}
    kb: dict[tuple, list[int]] = {}
    for i, nt in enumerate(a.notes):
        ka.setdefault((a.track_names.get(nt.track, "").strip(), nt.pitch), []).append(i)
    for i, nt in enumerate(b.notes):
        kb.setdefault((b.track_names.get(nt.track, "").strip(), nt.pitch), []).append(i)
    out = {}
    for k, ia in ka.items():
        ib = kb.get(k, [])
        if len(ia) == len(ib):
            ia = sorted(ia, key=lambda i: a.notes[i].on)
            ib = sorted(ib, key=lambda i: b.notes[i].on)
            out.update(zip(ia, ib, strict=True))
    return out


def eval_rwc(song_id: str, cache: Path | None) -> dict:
    import soundfile

    from m2m import tier_b_rwc_p_split as rp

    P = rwc_paths()
    num = song_id[-3:]
    orig = midifile.parse((P["archive"] / "RWC-MDB-P-2001_MIDI" / f"RM-P{num}.MID").read_bytes())
    balke = midifile.parse((P["ann"] / "MIDI_aligned" / "RWC-P" / f"{song_id}.mid").read_bytes())
    f = cache / f"rwc_{song_id}.npz" if cache else None
    if f is not None and f.exists():
        z = np.load(f, allow_pickle=False)
        yr, rows = z["yr"], json.loads(str(z["rows"]))
        start_s = Fraction(str(z["start_s"]))
    else:
        start_s, _n, yr, rows = render_whole(orig, "fluidr3_gm")
        if f is not None:
            f.parent.mkdir(parents=True, exist_ok=True)
            np.savez(f, yr=yr, rows=json.dumps(rows, default=float), start_s=str(start_s))
    x, sr = soundfile.read(P["audio"] / f"{song_id}.wav", dtype="float32", always_2d=True)
    assert sr == tg.SR
    yx = x.mean(axis=1)
    t1 = time.time()
    onsets = group_onsets(rows, tg.SR)
    al = align.coarse_align(yr, yx, tg.SR)
    placed = align.place_onsets(onsets, yr, yx, al.tmap, tg.SR)
    align_s = time.time() - t1
    fine: dict[int, float] = {}
    coarse: dict[int, float] = {}
    part_of: dict[int, str] = {}
    for o, p in zip(onsets, placed, strict=True):
        slope = al.tmap.slope(o.t_r, tg.SR)
        for idx, off in zip(o.members, o.offsets, strict=True):
            fine[idx] = (p.t_x + off * slope) / tg.SR
            coarse[idx] = (p.coarse_x + off * slope) / tg.SR
            part_of[idx] = o.part
    bclock = TickClock(balke.tempos, balke.division)
    pairs = pair_notes(orig, balke)
    balke_t = {i: float(bclock.seconds(balke.notes[j].on)) for i, j in pairs.items()}

    # Vocals against AIST's F0 voicing onsets.
    mapping = rp.vocal_mapping(P["ann"] / "MIDI_aligned" / "metadata_mapping_vocals.csv")[song_id]
    vtracks = {m["track"] for m in mapping}
    offset = mapping[0]["offset"]
    vjdx = {j for j, nt in enumerate(balke.notes) if nt.track in vtracks}
    vocal_idx = [i for i, j in pairs.items() if j in vjdx]
    t, f0 = rp.read_f0(P["ann"] / "melody" / "RWC-P" / f"{song_id}.csv")
    pitch = rp._midi_pitch(f0)
    von = rp.voicing_onsets(t, pitch)
    clock = TickClock(orig.tempos, orig.division)
    vocals = {}
    for name, times in (("fine", fine), ("coarse", coarse), ("balke", balke_t)):
        idx = [i for i in vocal_idx if i in times]
        dur = {
            i: float(clock.seconds(orig.notes[i].off) - clock.seconds(orig.notes[i].on))
            for i in idx
        }
        notes = [(times[i], times[i] + dur[i], orig.notes[i].pitch - offset) for i in idx]
        corr = rp.octave_correction(notes, t, pitch)
        notes = [(a, b, q + corr) for a, b, q in notes]
        m = rp.match_voicing(notes, von)
        vocals[name] = {
            "notes": len(notes),
            "paired": len(m),
            "_errs": [(von[j][0] - notes[i][0]) * 1000.0 for i, j in m.items()],
        }

    # Beats against AIST's hand-adjusted beats.
    beats = rp.read_beats(P["ann"] / "beats" / "RWC-P" / f"{song_id}.csv")
    k = np.arange(0, orig.last_tick + 1, orig.division)
    r_samples = np.array([float((clock.seconds(int(t_)) - start_s) * tg.SR) for t_ in k])
    pred = np.asarray(al.tmap(r_samples)) / tg.SR
    pred = pred[(r_samples >= 0) & (r_samples <= len(yr))]
    bt = np.array([b for b, _ in beats])
    near = np.searchsorted(pred, bt).clip(1, len(pred) - 1)
    best = np.where(
        np.abs(pred[near] - bt) < np.abs(pred[near - 1] - bt), pred[near], pred[near - 1]
    )
    beat_errs = ((best - bt) * 1000.0).tolist()

    # Ours against Balke's, per part.
    vs = {}
    for i, tb in balke_t.items():
        if i in fine:
            part = "vocals" if i in vocal_idx else part_of[i]
            vs.setdefault(part, []).append((fine[i] - tb) * 1000.0)
    return {
        "song": song_id,
        "diagnostics": al.diagnostics,
        "rejected_because": align.accept(al.diagnostics),
        "align_s": round(align_s, 1),
        "notes": len(rows),
        "paired_with_balke": len(pairs),
        "refined_share": round(float(np.mean([p.refined for p in placed])), 4),
        "_vocals": vocals,
        "_beats": beat_errs,
        "_vs_balke": vs,
    }


def cmd_rwc(a) -> int:
    from m2m.jsonio import read_json as rj

    if a.songs:
        songs = a.songs
    else:
        ix = rj(datasets_dir() / "tier_b_rwc_p_split" / "index.json")
        songs = [i["case"] for i in ix["items"]][a.start : a.start + a.n]
    cache = Path(a.cache) if a.cache else None
    res = []
    for sid in songs:
        r = eval_rwc(sid, cache)
        v = r["_vocals"]
        print(
            f"{sid} diag {r['diagnostics']['contrast']:.3f}/{r['diagnostics']['windows_bad_share']:.3f} "
            f"refined {r['refined_share']:.2f} beats {summarize(r['_beats'])['within_20ms']:.2f} "
            + " ".join(
                f"{k}:{summarize(v[k]['_errs']).get('within_20ms', 0):.2f}/{v[k]['paired']}"
                for k in v
            ),
            flush=True,
        )
        res.append(r)
    pooled_v = {
        k: summarize([e for r in res for e in r["_vocals"][k]["_errs"]])
        for k in ("fine", "coarse", "balke")
    }
    for k in pooled_v:
        pooled_v[k]["paired_share"] = round(
            sum(r["_vocals"][k]["paired"] for r in res)
            / max(1, sum(r["_vocals"][k]["notes"] for r in res)),
            4,
        )
    parts = sorted({p for r in res for p in r["_vs_balke"]})
    doc = {
        "kind": "align_eval_rwc",
        "align": {
            k: getattr(align, k)
            for k in ("HOP", "SMOOTH_S", "GROUP_MS", "SEARCH_MS", "FINE_FFT", "MIN_PROMINENCE")
        },
        "vocals_vs_f0_onsets": pooled_v,
        "beats_vs_aist": summarize([e for r in res for e in r["_beats"]]),
        "ours_vs_balke": {
            p: summarize([e for r in res for e in r["_vs_balke"].get(p, [])]) for p in parts
        },
        "songs": [{k: v for k, v in r.items() if not k.startswith("_")} for r in res],
    }
    out = Path(a.out) if a.out else results_dir() / "B" / "align" / f"rwc_{a.name}.json"
    write_json(out, doc)
    print(out)
    print(
        json.dumps(
            {k: doc[k] for k in ("vocals_vs_f0_onsets", "beats_vs_aist", "ours_vs_balke")}, indent=1
        )
    )
    return 0


KEYS = (
    "mean_cost",
    "contrast",
    "window_contrast_p90",
    "windows_bad_share",
    "slope_spread",
    "local_corr_share",
    "length_ratio",
)


def rwc_mismatch_rows(cache: Path) -> list[dict]:
    """RWC-P: each cached MIDI render against its own recording (`rwc_same`) and against the
    next song's recording (`rwc_other_song`): real recordings, as the human's will be."""
    import soundfile

    P = rwc_paths()
    ids = sorted(f.stem[4:] for f in cache.glob("rwc_RWC_P*.npz"))
    rows = []
    for k, sid in enumerate(ids):
        yr = np.load(cache / f"rwc_{sid}.npz", allow_pickle=False)["yr"]
        for kind, xid in (("rwc_same", sid), ("rwc_other_song", ids[(k + 1) % len(ids)])):
            x, sr = soundfile.read(P["audio"] / f"{xid}.wav", dtype="float32", always_2d=True)
            d = align.coarse_align(yr, x.mean(axis=1), sr).diagnostics
            rows.append({"md5": sid, "x": xid, "kind": kind, **{k2: d[k2] for k2 in KEYS}})
            print(json.dumps(rows[-1]), flush=True)
    return rows


def cmd_mismatch(a) -> int:
    """The arrangement check's numbers: every cached render pair aligned as it is (same
    song) and with the next song's X (another song), and the cut renders (a section of X
    left out); with --rwc, RWC-P's MIDI against its own and another song's recording. Prints
    `align.diagnostics` for each, for ACCEPT's limits."""
    cache = Path(a.cache)
    if a.rwc:
        rows = rwc_mismatch_rows(cache)
        for r in rows:
            r["rejected_because"] = align.accept(r)
        write_json(
            Path(a.out), {"kind": "align_eval_mismatch", "accept": align.ACCEPT, "rows": rows}
        )
        return 0
    kw = {"amp_s": 0.4, "jitter_ms": 8.0, "period_s": 25.0, "scale": 1.03}
    md5s = sorted({f.name.split("_")[0] for f in cache.glob("*_jitter_ms8.0_*.npz")})
    pairs = {m: render_pair(m, b"", kw, 0, cache) for m in md5s}
    rows = []
    for k, m in enumerate(md5s):
        other = md5s[(k + 1) % len(md5s)]
        for kind, yx in (("same", pairs[m]["yx"]), ("other_song", pairs[other]["yx"])):
            d = align.coarse_align(pairs[m]["yr"], yx, tg.SR).diagnostics
            rows.append(
                {
                    "md5": m,
                    "kind": kind,
                    **{k2: d[k2] for k2 in KEYS},
                }
            )
    for f in sorted(cache.glob("*_cut*.npz")):
        z = np.load(f, allow_pickle=False)
        d = align.coarse_align(z["yr"], z["yx"], tg.SR).diagnostics
        rows.append(
            {
                "md5": f.name.split("_")[0],
                "kind": "cut",
                **{k2: d[k2] for k2 in KEYS},
            }
        )
    for r in rows:
        print(json.dumps(r), flush=True)
        r["rejected_because"] = align.accept(r)
    write_json(Path(a.out), {"kind": "align_eval_mismatch", "accept": align.ACCEPT, "rows": rows})
    return 0


def cmd_render(a) -> int:
    shortlist = read_json(tg.GIGAMIDI / "rock_shortlist.json")
    md5s = [s["md5"] for s in shortlist][a.start : a.start + a.n]
    if a.md5:
        md5s = a.md5
    data = tg.midi_bytes(md5s)
    warp_kw = {
        "scale": a.scale,
        "amp_s": a.amp_s,
        "period_s": a.period_s,
        "jitter_ms": a.jitter_ms,
    }
    songs = []
    for m in md5s:
        if m not in data:
            print(f"{m}: not in the parquet", file=sys.stderr)
            continue
        kw = dict(warp_kw)
        if a.cut:
            song = midifile.parse(data[m])
            clock = TickClock(song.tempos, song.division)
            mid = float(clock.seconds(song.last_tick)) * a.cut_at
            kw["cut"] = (mid, mid + a.cut)
        s = eval_render(m, data[m], kw, a.seed, Path(a.cache) if a.cache else None)
        print(
            f"{m[:8]} {s['seconds']:6.1f}s render {s['render_s']:5.0f}s align {s['align_s']:5.1f}s "
            f"diag {s['diagnostics']['contrast']:.3f}/{s['diagnostics']['windows_bad_share']:.3f} "
            + " ".join(
                f"{p}:{v['fine']['within_10ms']:.2f}/{v['coarse']['within_10ms']:.2f}"
                for p, v in s["parts"].items()
            ),
            flush=True,
        )
        songs.append(s)
    doc = {
        "kind": "align_eval_render",
        "warp": warp_kw,
        "cut_s": a.cut,
        "seed": a.seed,
        "align": {
            k: getattr(align, k)
            for k in ("HOP", "SMOOTH_S", "GROUP_MS", "SEARCH_MS", "FINE_FFT", "MIN_PROMINENCE")
        },
        "pooled": pooled(songs),
        "songs": [{k: v for k, v in s.items() if k != "_errs"} for s in songs],
    }
    out = Path(a.out) if a.out else results_dir() / "B" / "align" / f"render_{a.name}.json"
    write_json(out, doc)
    print(out)
    for part, d in doc["pooled"].items():
        f, c = d["fine"], d["coarse"]
        print(
            f"{part:7s} n {f['n']:6d}  fine "
            + " ".join(f"{f[f'within_{t}ms']:.3f}" for t in TOLS_MS)
            + f" p50 {f['p50_ms']:.1f} p95 {f['p95_ms']:.1f} bias {f['bias_ms']:+.1f}"
            + "  coarse "
            + " ".join(f"{c[f'within_{t}ms']:.3f}" for t in TOLS_MS)
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m m2m.align_eval")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render", help="renders aligned to warped renders (exact truth)")
    r.add_argument("--md5", nargs="*")
    r.add_argument("--start", type=int, default=0, help="first shortlist entry")
    r.add_argument("--n", type=int, default=8, help="shortlist entries")
    r.add_argument("--scale", type=float, default=1.03)
    r.add_argument("--amp-s", type=float, default=0.4)
    r.add_argument("--period-s", type=float, default=25.0)
    r.add_argument("--jitter-ms", type=float, default=8.0)
    r.add_argument("--cut", type=float, default=0.0, help="seconds left out of X")
    r.add_argument("--cut-at", type=float, default=0.5, help="where, as a share of the song")
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--name", default="default")
    r.add_argument("--cache", help="keep the renders here (.npz) to rerun the aligner alone")
    r.add_argument("--out")
    r.set_defaults(fn=cmd_render)
    mm = sub.add_parser("mismatch", help="the arrangement check on same, other and cut pairs")
    mm.add_argument("--cache", required=True)
    mm.add_argument("--out", required=True)
    mm.add_argument("--rwc", action="store_true", help="RWC-P's cached renders, real recordings")
    mm.set_defaults(fn=cmd_mismatch)
    w = sub.add_parser("rwc", help="RWC-P: its MIDI aligned to its recordings")
    w.add_argument("--songs", nargs="*")
    w.add_argument("--start", type=int, default=0)
    w.add_argument("--n", type=int, default=10)
    w.add_argument("--cache")
    w.add_argument("--name", default="default")
    w.add_argument("--out")
    w.set_defaults(fn=cmd_rwc)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
