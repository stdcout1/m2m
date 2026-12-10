"""The ring-out of drums that ring: crash, ride and open hi-hat (track E, version 2).

The human, 2026-12-10: "A drum long note sits on the drum that rings." Crash, ride and open
hi-hat ring-outs hold on their own lanes; a closed hi-hat is a tap. With `lattice.ring` set,
each hit of a listed class gets the length of its ring-out on the drum stem, measured in the
class's band (`bands_hz`), so the event carries `duration_samples` (and `end_beat`) and its
time is untouched. The drum detector names classes, not pieces: crash and ride are both
`cymbal`, open and closed hi-hat both `hihat`.

For each hit, on the band's level (STFT `n_fft`, `hop_ms`, power summed over the band, then
averaged over `smooth_ms`, in dB):

1. Its peak is the level's maximum over the `attack_ms` after the hit. A hit whose peak lies
   more than `active_db` under the band's loud level (its 95th percentile over frames above
   silence) gets no length: bleed or a ghost note.
2. The ring stops at the first of:
   - `fade`: the level falls, and stays for `hold_ms`, `fade_db` under the peak (the human's fade rule: 20 dB), or to
     within `floor_db` of the level before the hit (its minimum over `floor_ms`), whichever
     is higher: a hit over another piece's ring (a closed hi-hat under a crash) ends where
     its own sound has gone back into that ring (only for a class `under` another);
   - `choke`: from `choke_guard_ms` after the peak, the level falls `choke_db` or more within
     `choke_ms` (a hand on a cymbal, a hi-hat pedal closing). A ring that decays never falls
     that fast; a choke reaches the fade a few ms later anyway, and in a busy band, where
     other drums keep the level up, the choke rule still finds it. The end is the frame
     where the fall reaches `choke_db`;
   - `next_hit`: the next hit of the same class (the next crash or ride tap ends a crash's
     ring: the classes cannot tell the pieces apart), and for a class `under` another (the
     hi-hat under the cymbal), the other's next hit: its ring covers the band. A hit of such
     a class within `under_ms` of the other's hit gets no length;
   - `audio_end`: the audio's last sample.
3. With `end_bias: true`, the fade and choke ends move by the class's calibrated end bias
   (calibration file CALIBRATION_FILE: the median of the measured minus the true end on
   track E's synthetic cymbal set, scripts/track_e/calibrate_ring.py); next-hit ends are hit
   times and do not. Off by default: the cymbal's bias is unstable (0.2.1: +35 ms over 15
   ends, case medians -53 to +111 ms; +111 ms on the true stem), so it comes from that set's
   busy mix, not from the rule. It is reported, not removed.
4. Lengths under the class's minimum are dropped: `min_ms` (150 ms), or the class's own in
   `min_ms_by_class`. The hi-hat's is 300 ms: the drum detector gives one hi-hat class, and
   closed hi-hats ring as long as open ones up to about 300 ms to the 20 dB point (on E-GMD's
   true stems 234 of 2494 closed hi-hats ring 150 ms or more, 2 of them 300 ms; on the Slakh
   test split 411 of 4367, 44 of them 300 ms), while open ones ring longer (E-GMD: 62 of 115
   open hi-hat rings reach 300 ms). The value was read off those two sets: they are not held
   out for it.

The truth this is measured against (docs/tracks/E.md, "Lengths for drums that ring"):
synthesized cymbals with exact ends (`m2m.synth_ring`), and the true drum stems of E-GMD and
Slakh, where the clean audio gives each ring-out by the same rules with the true hits and
pieces. VERSION is recorded in the lattice stats and its cache key.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d

from m2m import dsp
from m2m.audio import read_pcm16
from m2m.stages import BackendInfo

# 0.1.0: fade 20 dB, choke, next hit of the same class; end bias per class.
VERSION = "0.2.1"
MODEL_ID = "lattice.ring"
CALIBRATION_FILE = "lattice.ring.json"
INFO = BackendInfo(
    name="ring-out of drums that ring (m2m.ring)",
    version=VERSION,
    role="the length of each crash, ride and open hi-hat hit's ring-out on the drum stem: "
    "20 dB under its peak, a choke, or the next hit of the same class. bias_samples is the "
    "cymbal class's end bias (calibration/lattice.ring.json holds each class's)",
    license="MIT",
    license_class="permissive",
    measures_time=True,
    notes="own code",
)
CALIBRATE = (
    "python scripts/track_e/calibrate_ring.py --work DIR "
    "(a work directory holding tier_a_ring's separated drum stems)"
)

DEFAULTS = {
    # the hi-hat is opt-in (`classes: [cymbal, hihat]`): the drum detector names no open
    # hi-hat, and with the 300 ms minimum a third to under a half of hi-hat lengths are true
    # open hi-hat rings (docs/tracks/E.md)
    "classes": ["cymbal"],
    "stem": "drums",
    "bands_hz": {"cymbal": [4000.0, 16000.0], "hihat": [6000.0, 16000.0]},
    "n_fft": 512,
    "hop_ms": 2.5,
    "smooth_ms": 5.0,
    "attack_ms": 40.0,
    "active_db": 30.0,
    "fade_db": 20.0,
    # the level before the hit (its minimum over floor_ms) plus floor_db also ends it: a hit
    # over another piece's ring ends where its own sound has gone back into that ring
    # a class whose ring sits under another's (the hi-hat's band is full of a cymbal's ring):
    # a hit of it within under_ms of a hit of the other gets no length, the other's next hit
    # ends its ring, and its fade also stops at the level before it (floor_ms, floor_db)
    "under": {"hihat": ["cymbal"]},
    "under_ms": 30.0,
    "floor_ms": [-80.0, -5.0],
    "floor_db": 3.0,
    # the level stays under the fade threshold this long (a noisy dip, or the gap between two
    # hi-hat hits over the ring, is not the end)
    "hold_ms": 30.0,
    "choke_db": 12.0,
    "choke_ms": 40.0,
    "choke_guard_ms": 100.0,
    "min_ms": 150.0,
    # a class's own minimum length (step 4): an open hi-hat must ring longer than a closed one
    "min_ms_by_class": {"hihat": 300.0},
    # remove the calibrated end bias (step 3); off: the measured bias is unstable
    "end_bias": False,
}


def settings(cfg: dict | None) -> dict | None:
    if cfg is None:
        return None
    if not isinstance(cfg, dict):
        raise ValueError("lattice.ring must be null or a mapping")
    s = {**DEFAULTS, **cfg}
    unknown = sorted(set(s) - set(DEFAULTS))
    if unknown:
        raise ValueError(f"unknown lattice.ring settings {unknown}")
    s["bands_hz"] = {**DEFAULTS["bands_hz"], **(cfg.get("bands_hz") or {})}
    s["min_ms_by_class"] = {**DEFAULTS["min_ms_by_class"], **(cfg.get("min_ms_by_class") or {})}
    if "under" in cfg:
        s["under"] = dict(cfg["under"] or {})
    missing = sorted(set(s["classes"]) - set(s["bands_hz"]))
    if missing:
        raise ValueError(f"lattice.ring: no band for classes {missing}")
    return s


def min_ms(cfg: dict, cls: str) -> float:
    """The class's minimum length in ms (step 4)."""
    return float((cfg.get("min_ms_by_class") or {}).get(cls, cfg["min_ms"]))


def end_biases() -> dict:
    """{"by_class": {class: ms}, "status": measured | stale | missing}."""
    from m2m.jsonio import read_json
    from m2m.paths import calibration_dir

    p = calibration_dir() / CALIBRATION_FILE
    if not p.exists():
        return {"by_class": {}, "status": "missing"}
    rec = read_json(p)
    return {
        "by_class": {k: float(v["bias_ms"]) for k, v in rec["classes"].items()},
        "status": "measured" if rec.get("version") == VERSION else "stale",
    }


class BandLevel:
    """Smoothed band level (dB) of one signal, frames at hop_ms centred on frame * hop."""

    def __init__(self, x: np.ndarray, sr: int, band: tuple[float, float], cfg: dict):
        self.sr = sr
        self.hop = max(1, round(sr * cfg["hop_ms"] / 1000.0))
        n_fft = cfg["n_fft"]
        mag = dsp.stft_mag(x, n_fft, self.hop)
        fq = np.fft.rfftfreq(n_fft, 1.0 / sr)
        lo, hi = band
        p = (mag[:, (fq >= lo) & (fq <= hi)] ** 2).sum(axis=1)
        p = uniform_filter1d(p, size=self.frames(cfg["smooth_ms"]), mode="nearest")
        self.level = 10 * np.log10(np.maximum(p, 0.0) + 1e-12)
        sounding = self.level[self.level > self.level.max() - 80.0]
        self.loud = float(np.percentile(sounding, 95)) if len(sounding) else 0.0

    def frames(self, ms: float) -> int:
        return max(1, round(ms * self.sr / 1000.0 / self.hop))


def ring_out(
    s: int,
    nxt: int | None,
    lv: BandLevel,
    num_samples: int,
    cfg: dict,
    floor: bool = False,
) -> tuple[int | None, str | None, float]:
    """(end sample, rule, peak dB) of the ring-out of a hit at sample s whose ring the hit nxt
    ends (None: none); end None when the hit is too quiet (step 1). floor: the fade also
    stops at the level before the hit (a class under another's ring). The end is raw: no
    bias removed."""
    level, hop, n = lv.level, lv.hop, len(lv.level)
    f = int(round(s / hop))
    if f >= n - 1:
        return None, None, 0.0
    a = min(n - 1, f + lv.frames(cfg["attack_ms"]))
    kpk = f + int(np.argmax(level[f : a + 1]))
    peak = float(level[kpk])
    if peak < lv.loud - cfg["active_db"]:
        return None, None, peak
    stop, rule = num_samples - 1, "audio_end"
    if nxt is not None and nxt < stop:
        stop, rule = int(nxt), "next_hit"
    lo_ms, hi_ms = cfg["floor_ms"]
    w0 = max(0, f + int(round(lo_ms / 1000.0 * lv.sr / hop)))
    w1 = max(w0 + 1, f + int(round(hi_ms / 1000.0 * lv.sr / hop)) + 1)
    before = float(level[w0:w1].min()) if floor and w1 <= n else -np.inf
    thr = max(peak - cfg["fade_db"], before + cfg["floor_db"])
    last = min(n - 1, int(stop // hop))
    below = (level[kpk : last + 1] < thr).astype(int)
    hold = lv.frames(cfg["hold_ms"])
    if len(below) >= hold:
        run = np.convolve(below, np.ones(hold, dtype=int), "valid")
        idx = np.flatnonzero(run == hold)
        if len(idx) and (kpk + int(idx[0])) * hop < stop:
            stop, rule = (kpk + int(idx[0])) * hop, "fade"
    k = lv.frames(cfg["choke_ms"])
    g = kpk + lv.frames(cfg["choke_guard_ms"])
    last = min(n - 1, int(stop // hop))
    if g + k <= last:
        # the fall over the last choke_ms at each frame: the most of the k frames before it
        seg = level[g - k : last + 1]
        prev = np.lib.stride_tricks.sliding_window_view(seg[:-1], k).max(axis=1)
        fall = prev - seg[k:]
        idx = np.flatnonzero(fall >= cfg["choke_db"])
        if len(idx) and (g + int(idx[0])) * hop < stop:
            stop, rule = (g + int(idx[0])) * hop, "choke"
    return int(stop), rule, peak


def lengths(
    hits: list[tuple[int, str]],
    x: np.ndarray,
    sr: int,
    num_samples: int,
    cfg: dict,
    biases: dict | None = None,
    pieces: list | None = None,
) -> list[tuple[int | None, str | None]]:
    """(length in samples or None, rule) for each (sample, class) hit, in order. pieces, if
    given, names each hit's piece for the next-hit rule (the truth's crash, ride, ...);
    otherwise its class does. biases: {class: ms} removed from fade and choke ends."""
    out: list[tuple[int | None, str | None]] = [(None, None)] * len(hits)
    piece = pieces if pieces is not None else [c for _s, c in hits]
    levels: dict[str, BandLevel] = {}
    order = sorted(range(len(hits)), key=lambda i: hits[i][0])
    under = cfg["under"] or {}
    within = cfg["under_ms"] * sr / 1000.0
    for j, i in enumerate(order):
        s, cls = hits[i]
        if cls not in cfg["bands_hz"]:
            continue
        over = set(under.get(cls, ()))
        if over and any(c in over and abs(t - s) <= within for t, c in hits):
            continue  # struck with a ring it sits under: that ring is not its own
        if cls not in levels:
            levels[cls] = BandLevel(x, sr, tuple(cfg["bands_hz"][cls]), cfg)
        nxt = next(
            (
                hits[k][0]
                for k in order[j + 1 :]
                if piece[k] == piece[i] or (hits[k][1] in over and hits[k][0] - s > within)
            ),
            None,
        )
        end, rule, _peak = ring_out(int(s), nxt, levels[cls], num_samples, cfg, bool(over))
        if end is None:
            continue
        if rule in ("fade", "choke") and biases:
            end = int(round(end - biases.get(cls, 0.0) * sr / 1000.0))
        end = min(end, num_samples - 1)
        length = end - int(s)
        if length * 1000.0 / sr >= min_ms(cfg, cls):
            out[i] = (length, rule)
    return out


def apply(events: list[dict], stems: dict[str, Path], num_samples: int, sr: int, cfg: dict) -> dict:
    """Set duration_samples on events of the listed classes (lattice dicts with sample, class)
    in place. Returns stats: version, hits, lengths, the end rules, the bias status. An event
    that already has a duration keeps it."""
    stats: dict = {"version": VERSION, "stem": cfg["stem"], "n_hits": 0, "n_rings": 0}
    path = stems.get(cfg["stem"])
    if path is None:
        stats["skipped"] = f"no {cfg['stem']} stem with energy"
        return stats
    pcm, stem_sr = read_pcm16(path)
    if stem_sr != sr or pcm.shape[0] != num_samples:
        raise ValueError(f"stem {cfg['stem']} is not aligned with the canonical audio")
    x = pcm.astype(np.float64).mean(axis=1) / 32768.0
    hits = sorted(
        (e for e in events if e["class"] in set(cfg["classes"])), key=lambda e: e["sample"]
    )
    stats["n_hits"] = len(hits)
    biases = None
    if cfg["end_bias"]:
        b = end_biases()
        stats["bias_status"] = b["status"]
        biases = b["by_class"]
    found = lengths([(e["sample"], e["class"]) for e in hits], x, sr, num_samples, cfg, biases)
    ends: dict[str, dict[str, int]] = {}
    for e, (length, rule) in zip(hits, found, strict=True):
        if length is None or e.get("duration_samples"):
            continue
        e["duration_samples"] = int(length)
        stats["n_rings"] += 1
        by = ends.setdefault(e["class"], {})
        by[rule] = by.get(rule, 0) + 1
    stats["ends"] = {k: dict(sorted(v.items())) for k, v in sorted(ends.items())}
    return stats
