"""The length of the sustained sound a drum hit starts (track E, version 2: long notes).

A trap kick is often an 808: the hit is the kick, and its body, a long pitched sub-bass tone,
lands in the bass stem (BS-RoFormer puts bladee's 808s there; docs/tier_c/bladee.md). With
`lattice.sustain` set, the lattice gives such a hit the measured length of that body, so the
event carries `duration_samples` (and `end_beat`) without a new onset: its time is untouched.

For each event of a listed class, on the listed stem's low band (STFT `n_fft`, hop `hop_ms`):

1. The stem must start a sound with the hit: an onset of the band's spectral flux within
   `onset_ms` of the hit, and the band level right after the hit within `active_db` of the
   stem's loud level (its 95th percentile over frames above silence).
2. The sound stops at the first of:
   - `next_hit`: the next listed hit (a new kick is a hit the player hears, so a kick's hold
     ends there). With `next_hit_needs_onset`, only a next hit that starts a sound on the
     stem by test 1's onset rule, so a kick over a bass note that goes on does not end it
     (off: on struct's trap it merges a note with a same-pitch legato one, docs/tracks/E.md).
   - `retrigger`: a band onset at least `guard_ms` after the hit whose level jumps
     `cut_jump_db` or more, moved by `onset_offset_ms`.
   - `change`: the band's spectral shape changes, at least `change_guard_ms` after the hit,
     while the level is still within `drop_db` of the peak. The change is one minus the
     cosine similarity of the band's magnitude spectra `change_lag_ms` apart, and the cut
     needs `change_cut` or more. A new note at another pitch, or an 808 retriggered without
     a detected hit, changes the shape. A sound that only decays keeps it. A change within
     `change_lead_ms` before a `next_hit` or `retrigger` stop is that stop's attack seen
     early, so the stop's measured time stands.
   - `drop`: the band level staying `drop_db` under its post-attack peak for `hold_ms`.
   - `audio_end`.
3. Lengths under `min_ms` are dropped.

The flux and the shape change only find where a sound starts or stops; they never move an
onset. The end is a frame of the band (hop 5 ms) or a measured hit time; its error against
the truth is measured in docs/tracks/E.md ("Long notes"), not calibrated (no harness
measures ends). VERSION is recorded in the lattice stats and its cache key.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d

from m2m import dsp
from m2m.audio import read_pcm16

# 0.1.0: drop 10 dB, no shape change (merged at a41b28e).
# 0.2.0: shape-change cut, drop 20 dB; next_hit_needs_onset added (off).
VERSION = "0.2.0"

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
    "drop_db": 20.0,
    "hold_ms": 50.0,
    "guard_ms": 80.0,
    "attack_ms": 60.0,
    "min_ms": 100.0,
    "next_hit_needs_onset": False,
    # None: no shape-change cut (version 0.1.0's rule)
    "change_cut": 0.15,
    "change_lag_ms": 30.0,
    "change_guard_ms": 80.0,
    "change_lead_ms": 30.0,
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
    """Band level (dB), spectral-shape change and flux onsets of one stem, frames at hop_ms."""

    def __init__(self, x: np.ndarray, sr: int, cfg: dict):
        self.sr = sr
        self.hop = max(1, round(sr * cfg["hop_ms"] / 1000.0))
        n_fft = cfg["n_fft"]
        mag = dsp.stft_mag(x, n_fft, self.hop)
        fq = np.fft.rfftfreq(n_fft, 1.0 / sr)
        lo, hi = cfg["band_hz"]
        m = mag[:, (fq >= lo) & (fq <= hi)]
        self.level = 10 * np.log10((m**2).sum(axis=1) + 1e-12)
        u = m / (np.linalg.norm(m, axis=1, keepdims=True) + 1e-12)
        lag = self.frames(cfg["change_lag_ms"])
        self.change = np.zeros(len(u))
        self.change[lag:] = 1.0 - (u[lag:] * u[:-lag]).sum(axis=1)
        s = np.log1p(100.0 * m)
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

    def starts(self, sample: float, within_ms: float) -> bool:
        """Whether a band onset lies within within_ms of sample."""
        if len(self.onsets) == 0:
            return False
        return float(np.min(np.abs(self.onsets - sample))) <= within_ms * self.sr / 1000.0


def lengths(
    samples: list[int], band: Band, num_samples: int, cfg: dict, rules: list | None = None
) -> list[int | None]:
    """Length in samples of the sound each hit (sorted samples) starts on the band, or None.

    rules, if a list, receives the rule that ended each length (None where there is none)."""
    sr, hop = band.sr, band.hop
    n = len(band.level)
    out: list[int | None] = []
    for k, s in enumerate(samples):
        length, rule = None, None
        f = int(round(s / hop))
        if band.starts(s, cfg["onset_ms"]) and f < n - 1:
            a = min(n - 1, f + band.frames(cfg["attack_ms"]))
            kpk = f + int(np.argmax(band.level[f : a + 1]))
            peak = float(band.level[kpk])
            if peak >= band.loud - cfg["active_db"]:
                length, rule = _length(k, samples, kpk, peak, band, num_samples, cfg)
                if length * 1000.0 / sr < cfg["min_ms"]:
                    length, rule = None, None
        out.append(length)
        if rules is not None:
            rules.append(rule)
    return out


def _length(
    k: int, samples: list[int], kpk: int, peak: float, band: Band, num_samples: int, cfg: dict
) -> tuple[int, str]:
    s = samples[k]
    sr, hop = band.sr, band.hop
    n = len(band.level)
    ends = [(num_samples - 1, "audio_end")]
    cuts = band.onsets[
        (band.onsets >= s + cfg["guard_ms"] * sr / 1000) & (band.jumps >= cfg["cut_jump_db"])
    ]
    if len(cuts):
        ends.append((int(round(cuts[0] - band.offset)), "retrigger"))
    for s2 in samples[k + 1 :]:
        if not cfg["next_hit_needs_onset"] or band.starts(s2, cfg["onset_ms"]):
            ends.append((int(s2), "next_hit"))
            break
    stop, rule = min(ends)
    if cfg["change_cut"] is not None:
        g = int(np.ceil((s + cfg["change_guard_ms"] * sr / 1000) / hop))
        sf = min(n - 1, int(stop // hop))
        if g <= sf:
            hit = (band.change[g : sf + 1] >= cfg["change_cut"]) & (
                band.level[g : sf + 1] >= peak - cfg["drop_db"]
            )
            idx = np.flatnonzero(hit)
            lead = 0.0 if rule == "audio_end" else cfg["change_lead_ms"] * sr / 1000
            if len(idx) and (g + int(idx[0])) * hop < stop - lead:
                stop, rule = (g + int(idx[0])) * hop, "change"
    stop_f = min(n - 1, int(stop // hop))
    below = band.level[kpk : stop_f + 1] < peak - cfg["drop_db"]
    hold = band.frames(cfg["hold_ms"])
    if len(below) >= hold:
        run = np.convolve(below.astype(int), np.ones(hold, dtype=int), "valid")
        idx = np.flatnonzero(run == hold)
        if len(idx) and (kpk + int(idx[0])) * hop < stop:
            stop, rule = (kpk + int(idx[0])) * hop, "drop"
    return int(stop - s), rule


def apply(events: list[dict], stems: dict[str, Path], num_samples: int, sr: int, cfg: dict) -> dict:
    """Set duration_samples on events (lattice dicts with sample, class) in place.

    Returns stats, with the number of lengths each end rule gave. An event that already has a
    duration keeps it."""
    stats = {"version": VERSION, "stem": cfg["stem"], "n_hits": 0, "n_sustained": 0}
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
    rules: list = []
    found = lengths([e["sample"] for e in hits], band, num_samples, cfg, rules)
    ends: dict[str, int] = {}
    for e, length, rule in zip(hits, found, rules, strict=True):
        if length is not None and not e.get("duration_samples"):
            e["duration_samples"] = length
            stats["n_sustained"] += 1
            ends[rule] = ends.get(rule, 0) + 1
    stats["ends"] = dict(sorted(ends.items()))
    return stats
