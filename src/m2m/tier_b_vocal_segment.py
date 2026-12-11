"""Note hints for unannotated isolated singing (track V, truth): which notes exist, roughly.

VocalSet has no note annotations, so its notes come from a segmentation of the recording:
pYIN's F0 track (scripts/track_v/truth/f0_tracks.py, 10 ms hop) and the vowel-band power.
Only the notes and their approximate starts come from here; every time in a truth file is
m2m.vocal_ref's, measured on the audio from these hints (as from vocadito's annotations).

- Voiced runs: frames with an F0, gaps of up to `gap_frames` filled, runs shorter than
  `min_run_s` dropped.
- Pitch steps: in a run, the pitch (cents, median-filtered over `median_frames`) averaged
  over `step_win_s` after a frame minus that before it; a local extreme of at least
  `min_step_cents`, `min_sep_s` from the last boundary, starts a note.
- Dips: the vowel-band power (vocal_ref's band, 10 ms frames, dB); a local minimum at least
  `dip_db` below the maximum of the `dip_win_s` before it and of the `dip_win_s` after it
  starts a note (a voiced consonant or a re-articulation on one pitch).
- Each note: start (the run's first voiced frame, the step frame or the dip frame), the kind
  of boundary that starts it (`run`, `step`, `dip` and the dip's depth), median pitch.

`duplicates` marks a note whose labelled chart time repeats the previous note's (two hints
that found one onset); such notes are dropped. `evaluate` matches segmented notes against
annotated ones (vocadito), to say how far the segmentation's note set is from a human's.
"""

from __future__ import annotations

import numpy as np

DEFAULTS = {
    "gap_frames": 2,
    "min_run_s": 0.08,
    "median_frames": 5,
    "step_win_s": 0.06,
    "min_step_cents": 70.0,
    "min_sep_s": 0.10,
    "dip_db": 8.0,
    "dip_win_s": 0.15,
    "min_note_s": 0.08,
}


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    out, k, n = [], 0, len(mask)
    while k < n:
        if mask[k]:
            j = k
            while j < n and mask[j]:
                j += 1
            out.append((k, j))
            k = j
        else:
            k += 1
    return out


def band_db(x: np.ndarray, sr: int, hop: int, band=(400.0, 3000.0)) -> np.ndarray:
    """Vowel-band power per hop (dB), centred frames of one hop."""
    from m2m import vocal_ref as vr

    yb = vr.band_signal(vr.prep(x, sr, vr.settings(None)), sr, band)
    n = len(yb) // hop + 1
    cs = np.concatenate([[0.0], np.cumsum(yb * yb)])
    c = np.arange(n) * hop
    a = np.clip(c - hop // 2, 0, len(yb))
    b = np.clip(c + hop // 2, 0, len(yb))
    pw = (cs[b] - cs[a]) / np.maximum(b - a, 1)
    return 10 * np.log10(np.maximum(pw, 1e-20))


def segment(
    f0: np.ndarray, hop: int, sr: int, pdb: np.ndarray, params: dict | None = None
) -> list[dict]:
    """Notes from an F0 track (Hz, NaN unvoiced) and the band power (dB per frame)."""
    p = {**DEFAULTS, **(params or {})}
    fr = hop / sr
    voiced = np.isfinite(f0)
    # fill short gaps
    for a, b in _runs(~voiced):
        if 0 < a and b < len(voiced) and b - a <= p["gap_frames"]:
            voiced[a:b] = True
    f = f0.copy()
    idx = np.arange(len(f))
    good = np.isfinite(f)
    if good.any():
        f[~good] = np.interp(idx[~good], idx[good], f[good])
    notes = []
    for a, b in _runs(voiced):
        if (b - a) * fr < p["min_run_s"]:
            continue
        c = 1200 * np.log2(f[a:b] / 55.0)
        m = p["median_frames"] // 2
        cm = np.array([np.median(c[max(0, k - m) : k + m + 1]) for k in range(len(c))])
        w = max(1, int(round(p["step_win_s"] / fr)))
        d = np.zeros(len(cm))
        for k in range(w, len(cm) - w):
            d[k] = cm[k : k + w].mean() - cm[k - w : k].mean()
        bounds = {0: ("run", None)}
        sep = int(round(p["min_sep_s"] / fr))
        for k in range(1, len(d) - 1):
            if (
                abs(d[k]) >= p["min_step_cents"]
                and abs(d[k]) >= abs(d[k - 1])
                and abs(d[k]) >= abs(d[k + 1])
                and k - max(bounds) >= sep
            ):
                bounds[k] = ("step", round(float(d[k]), 1))
        e = pdb[a:b] if b <= len(pdb) else np.pad(pdb[a:], (0, b - len(pdb)), mode="edge")
        dw = max(1, int(round(p["dip_win_s"] / fr)))
        for k in range(1, len(e) - 1):
            if e[k] > e[k - 1] or e[k] > e[k + 1]:
                continue
            before = e[max(0, k - dw) : k].max() if k > 0 else e[k]
            after = e[k + 1 : k + 1 + dw].max() if k + 1 < len(e) else e[k]
            depth = min(before, after) - e[k]
            if depth >= p["dip_db"] and all(abs(k - j) >= sep for j in bounds):
                bounds[k] = ("dip", round(float(depth), 1))
        ks = sorted(bounds)
        for i, k in enumerate(ks):
            end = ks[i + 1] if i + 1 < len(ks) else b - a
            if (end - k) * fr < p["min_note_s"] and i > 0:
                continue
            seg = f[a + k : a + end]
            notes.append(
                {
                    "onset": int(round((a + k) * hop)),
                    "end": int(round((a + end) * hop)),
                    "pitch_hz": float(np.median(seg)),
                    "boundary": bounds[k][0],
                    "boundary_value": bounds[k][1],
                }
            )
    return notes


def evaluate(seg_on: list[float], ann_on: list[float], tol: float) -> dict:
    """Onset F-measure of segmented against annotated notes (one to one within tol, s)."""
    cand = sorted(
        (abs(x - y), i, j)
        for i, x in enumerate(seg_on)
        for j, y in enumerate(ann_on)
        if abs(x - y) <= tol
    )
    ui, uj, m = set(), set(), 0
    for _d, i, j in cand:
        if i not in ui and j not in uj:
            ui.add(i)
            uj.add(j)
            m += 1
    p = m / max(1, len(seg_on))
    r = m / max(1, len(ann_on))
    return {
        "n_seg": len(seg_on),
        "n_ann": len(ann_on),
        "matched": m,
        "precision": round(p, 4),
        "recall": round(r, 4),
        "f": round(2 * m / max(1, len(seg_on) + len(ann_on)), 4),
    }


def duplicates(labs: list[dict], sr: int, within_ms: float = 30.0) -> list[bool]:
    """True for a note whose chart time is within `within_ms` after (or before) the last kept
    note's: two hints that found the same onset (a pitch step or a dip just after a note's
    start). The earlier hint's note is kept."""
    out, last = [], None
    for lab in labs:
        t = lab.get("chart_time")
        dup = t is not None and last is not None and t - last < within_ms * sr / 1000.0
        out.append(bool(dup))
        if t is not None and not dup:
            last = t
    return out
