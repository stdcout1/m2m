"""The length of the sustained sound a drum hit starts (track E, version 2: long notes).

A trap kick is often an 808: the hit is the kick, and its body, a long pitched sub-bass tone,
lands in the bass stem (BS-RoFormer puts bladee's 808s there; docs/tier_c/bladee.md). With
`lattice.sustain` set, the lattice gives such a hit the measured length of that body, so the
event carries `duration_samples` (and `end_beat`) without a new onset: its time is untouched.

For each event of a listed class, on the listed stem's low band:

1. The stem must start a sound with the hit: an onset of the band's spectral flux within
   `onset_ms` of the hit, and the band level right after the hit within `active_db` of the
   stem's loud level (its 95th percentile over frames above silence).
2. The end is the first of: the band level staying `drop_db` under its post-attack peak for
   `hold_ms`; the next band onset at least `guard_ms` after the hit (a new note); the next
   event of a listed class (a new hit restarts the sound).
3. Lengths under `min_ms` are dropped.

The flux only confirms that the stem starts something; it never moves a time. The end is a
frame of the band level (hop 5 ms); its error against Tier A's note-offs is measured in
docs/tracks/E.md ("Long notes"), not calibrated (no harness measures ends).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d

from m2m import dsp
from m2m.audio import read_pcm16

DEFAULTS = {
    "classes": ["kick"],
    "stem": "bass",
    "band_hz": [20.0, 300.0],
    "n_fft": 2048,
    "hop_ms": 5.0,
    "onset_ms": 40.0,
    "onset_rel_threshold": 0.1,
    # Band flux peaks lead the sound they mark by about this much (the frame sees an attack
    # before its centre does); measured on track S's 808 set, used only to place a cut.
    "onset_offset_ms": -16.0,
    "cut_jump_db": 2.0,
    "active_db": 15.0,
    "drop_db": 10.0,
    "hold_ms": 50.0,
    "guard_ms": 80.0,
    "attack_ms": 60.0,
    "min_ms": 100.0,
}


def settings(cfg: dict | None) -> dict | None:
    if cfg is None:
        return None
    if not isinstance(cfg, dict):
        raise ValueError("lattice.sustain must be null or a mapping")
    s = {**DEFAULTS, **cfg}
    unknown = sorted(set(s) - set(DEFAULTS))
    if unknown:
        raise ValueError(f"unknown lattice.sustain settings {unknown}")
    return s


class Band:
    """Band level (dB) and band flux onsets of one stem, frames at hop_ms."""

    def __init__(self, x: np.ndarray, sr: int, cfg: dict):
        self.sr = sr
        self.hop = max(1, round(sr * cfg["hop_ms"] / 1000.0))
        n_fft = cfg["n_fft"]
        mag = dsp.stft_mag(x, n_fft, self.hop)
        fq = np.fft.rfftfreq(n_fft, 1.0 / sr)
        lo, hi = cfg["band_hz"]
        sel = (fq >= lo) & (fq <= hi)
        self.level = 10 * np.log10((mag[:, sel] ** 2).sum(axis=1) + 1e-12)
        s = np.log1p(100.0 * mag[:, sel])
        ref = maximum_filter1d(s, size=3, axis=1)
        d = np.zeros_like(s)
        d[1:] = s[1:] - ref[:-1]
        env = dsp.Envelope(np.maximum(d, 0.0).sum(axis=1), self.hop, 0)
        peaks = dsp.pick_peaks(
            env,
            min_distance=self.frames(30.0),
            mean_radius=self.frames(100.0),
            rel_threshold=cfg["onset_rel_threshold"],
        )
        self.onsets = np.array([float(env.sample_of(p.frame)) for p in peaks])
        # level jump over each onset: the most over the next 30 ms against the least over
        # the 40 ms before
        lv, n = self.level, len(self.level)
        jumps = []
        for t in self.onsets:
            f = int(round(t / self.hop))
            before = lv[max(0, f - self.frames(40.0)) : f + 1]
            after = lv[f : min(n, f + self.frames(30.0) + 1)]
            jumps.append(float(after.max() - before.min()) if len(before) and len(after) else 0.0)
        self.jumps = np.array(jumps)
        self.offset = cfg["onset_offset_ms"] * sr / 1000.0
        sounding = self.level[self.level > self.level.max() - 80.0]
        self.loud = float(np.percentile(sounding, 95)) if len(sounding) else 0.0

    def frames(self, ms: float) -> int:
        return max(1, round(ms * self.sr / 1000.0 / self.hop))


def lengths(samples: list[int], band: Band, num_samples: int, cfg: dict) -> list[int | None]:
    """Length in samples of the sound each hit (sorted samples) starts on the band, or None."""
    sr, hop = band.sr, band.hop
    n = len(band.level)
    out: list[int | None] = []
    for k, s in enumerate(samples):
        if len(band.onsets) == 0 or np.min(np.abs(band.onsets - s)) > cfg["onset_ms"] * sr / 1000:
            out.append(None)
            continue
        f = int(round(s / hop))
        a = min(n - 1, f + band.frames(cfg["attack_ms"]))
        if f >= n - 1:
            out.append(None)
            continue
        kpk = f + int(np.argmax(band.level[f : a + 1]))
        peak = float(band.level[kpk])
        if peak < band.loud - cfg["active_db"]:
            out.append(None)
            continue
        stop = num_samples - 1
        cuts = band.onsets[
            (band.onsets >= s + cfg["guard_ms"] * sr / 1000) & (band.jumps >= cfg["cut_jump_db"])
        ]
        if len(cuts):
            stop = min(stop, int(round(cuts[0] - band.offset)))
        if k + 1 < len(samples):
            stop = min(stop, samples[k + 1])
        stop_f = min(n - 1, int(stop // hop))
        end = stop
        below = band.level[kpk : stop_f + 1] < peak - cfg["drop_db"]
        hold = band.frames(cfg["hold_ms"])
        if len(below) >= hold:
            run = np.convolve(below.astype(int), np.ones(hold, dtype=int), "valid")
            idx = np.flatnonzero(run == hold)
            if len(idx):
                end = min(stop, (kpk + int(idx[0])) * hop)
        length = int(end - s)
        out.append(length if length * 1000.0 / sr >= cfg["min_ms"] else None)
    return out


def apply(events: list[dict], stems: dict[str, Path], num_samples: int, sr: int, cfg: dict) -> dict:
    """Set duration_samples on events (lattice dicts with sample, class) in place.

    Returns stats. An event that already has a duration keeps it."""
    stats = {"stem": cfg["stem"], "n_hits": 0, "n_sustained": 0}
    path = stems.get(cfg["stem"])
    if path is None:
        stats["skipped"] = f"no {cfg['stem']} stem with energy"
        return stats
    pcm, stem_sr = read_pcm16(path)
    if stem_sr != sr or pcm.shape[0] != num_samples:
        raise ValueError(f"stem {cfg['stem']} is not aligned with the canonical audio")
    band = Band(pcm.astype(np.float64).mean(axis=1) / 32768.0, sr, cfg)
    classes = set(cfg["classes"])
    hits = sorted((e for e in events if e["class"] in classes), key=lambda e: e["sample"])
    stats["n_hits"] = len(hits)
    found = lengths([e["sample"] for e in hits], band, num_samples, cfg)
    for e, length in zip(hits, found, strict=True):
        if length is not None and not e.get("duration_samples"):
            e["duration_samples"] = length
            stats["n_sustained"] += 1
    return stats
