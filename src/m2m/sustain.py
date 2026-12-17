"""The length of the sustained sound a drum hit starts (track E, version 2: long notes).

A trap kick is often an 808: the hit is the kick, and its body, a long pitched sub-bass tone,
lands in the bass stem (BS-RoFormer puts user song 1's 808s there; docs/tier_c/user_song_1.md). With
`lattice.sustain` set, the lattice gives such a hit the measured length of that body, so the
event carries `duration_samples` (and `end_beat`) without a new onset: its time is untouched.

For each event of a listed class, on the listed stem's low band (STFT `n_fft`, hop `hop_ms`):

1. The stem must start a sound with the hit: an onset of the band's spectral flux within
   `onset_ms` of the hit that passes the start test below, and the band level right after the
   hit within `active_db` of the stem's loud level (its 95th percentile over frames above
   silence). A kick inside a bass sound that goes on gets no length: it is a hit the player
   hears inside the long note (the human's rule, 2026-12-10: "it should continue").
2. The sound stops at the first of:
   - `next_hit`: the next listed hit that starts a sound on the stem by test 1's rule
     (`next_hit_needs_onset`, on since 0.3.0). A kick over a bass sound that goes on does not
     end it. Off, every next hit ends it (0.2.0: a kick hold ended at the next kick heard).
   - `retrigger`: a band onset at least `guard_ms` after the hit whose level jumps
     `cut_jump_db` or more and which passes the start test, moved by `onset_offset_ms`. With
     the start test on, an onset within `onset_ms` of a listed hit is that hit's, and the
     hit's own test decides (`next_hit`): a retrigger is a new sound no hit was found for.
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
4. The one-sound test (`one_sound`, 0.4.0): a hit keeps the length only when hit and sound are
   one sound, an 808 or sub-bass, not a bass guitar's note under a kick (the human,
   2026-12-10: "A kick under a bass guitar's note stays a tap"). Either:
   - `drum`: the hit's own stem (the drum stem) holds at least `one_sound_db` less than this
     stem in `one_sound_band_hz` over the `one_sound_ms` after the hit: the separator heard
     no kick drum, only the bass sound it starts (an 808 is the kick), or
   - `sub`: the sound is a near-sine sub-bass (a layered 808 under a real kick): over its
     body (SUB_BODY_MS, within the length), at least `sub_share` of its 20 to 4000 Hz energy
     lies under `sub_hz`, and its harmonics 2 to 8 sum `sub_harm_db` or more under the
     fundamental (the strongest peak from 25 to 300 Hz, or a sub-octave within 10 dB).
   No drum stem with energy passes the first test. Measured on the separated stems of the
   808 set and user song 1 (every length kept) against bass guitars and synth basses (Slakh,
   RWC-P, Tier A's struct): docs/tracks/E.md ("Kick lengths only for an 808").

The start test (0.3.0) tells a new sound from a transient over the sound that goes on, such
as a kick's bleed into the separated bass stem, which the flux also marks as an onset. At time
t, with the band level's mean over 60 to 10 ms before t as the level before, the stem starts a
sound if any of:
- the level before is more than `start_quiet_db` under the stem's loud level (nothing sounds);
- the level's peak over the 60 ms from t rises `start_rise_db` or more over it (an attack);
- the level's mean 60 to 110 ms after t, once a kick's bleed has faded, is `start_after_db`
  or more over it (a sound that stays louder);
- the band's shape change reaches `start_change` within 120 ms of t (a new pitch, or an 808's
  pitch sweep: an 808 retriggered at the same pitch before it has decayed rises less than
  3 dB).
A kick's bleed over a held note does none of these: on the separated bass stems at the
lattice's kicks inside a true sound, the shape change has p95 0.05 on tier_b_slakh_split and
0.2 on Tier A's struct, the peak rises under 1.2 dB (p95, Slakh and E-GMD), and the level after
is the level before. Same-pitch notes with no gap and no onset (struct's trap) are one sound
to the ear and pass none of them; a re-plucked note (Slakh's ties) does. Measured in
docs/tracks/E.md ("Kick lengths that continue through kicks"). `start_change: null` turns the
test off (0.2.0: any onset starts a sound).

The flux and the shape change only find where a sound starts or stops; they never move an
onset. The end is a frame of the band (hop 5 ms) or a measured hit time; its error against
the truth is measured in docs/tracks/E.md ("Long notes"), not calibrated (no harness
measures ends). VERSION is recorded in the lattice stats and its cache key.

Bass events (`bass_events`, off by default; model `lattice.bass808`). A split chart plays one
stem's events (spec I9), so a kick cannot stand in for its 808 in the bass chart. With
`bass_events`, each hit that got a length also gives a `note` event on the stem, timed by
the stem itself. The notes are split-only: the lattice puts them in its split-only layer
(m2m.lattice, step 4), so the whole-song charts and their events are the profile's without
them.

- Its time is the stem's attack near the hit (`bass_attacks`): the attack start where the
  stem is quiet just before it (m2m.backends.events_split_notes.attack_starts, the truth
  builder's rule of tier_b_slakh_split, with bp_attack's settings), else the peak of a
  log-flux envelope (n_fft 1024, 1 ms hop, 20-1200 Hz) within +-15 ms of the hit. Each path
  has its own bias, measured on track S's 808 set's separated bass stems against the 808s'
  first samples (scripts/track_e/calibrate_bass808.py; calibration/lattice.bass808.json) and
  removed here.
- It is made only where that attack lies within `bass_agree_ms` of the hit: then the stem's
  sound starts with the hit (an 808 is the kick's body). Elsewhere the stem's own notes
  stand, as their detectors timed them.
- Its length is the stem's own sound: the rules above with `next_hit_needs_onset`, so a
  next hit ends it only if the stem starts a sound there (the hit's own length, since 0.3.0
  by default). Its pitch is the stem's strongest peak
  between 25 and 300 Hz over 250 ms from 40 ms after the attack (the 808's pitch sweep left
  out), or a sub-octave peak within 10 dB of it.
- Another detector's note on the stem starting `bass_merge_ms` (from -30 to +80 ms) around
  it is the same sound: the two merge into one event with this time and length, the other
  note's pitch and strength (Basic Pitch measures the note, this does not need to), the
  larger confidence, and a composite source as the lattice's own merge. Basic Pitch starts
  user song 1's 808s a median 26 ms after the kick (docs/tracks/E.md, "Bass-stem 808 events").
  Unmerged, the event has the hit's strength.
- Its timing confidence is the flux peak's prominence (as the lattice's refinement gives a
  refined time), or 0.3 for an attack start (bp_attack's value for a time from that rule).
  At 1.0 (0.2.0) the attack starts outranked Basic Pitch's notes (0.3) in the selector's slot
  scores, and split's easy bass charts on tier_b_slakh_split lost a quarter of their holds
  to short notes a kick starts.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d

from m2m import dsp
from m2m.audio import read_pcm16
from m2m.stages import BackendInfo

# 0.1.0: drop 10 dB, no shape change (merged at a41b28e).
# 0.2.0: shape-change cut, drop 20 dB; next_hit_needs_onset added (off).
# 0.3.0: the start test (bleed-proof "the stem starts a sound") for test 1, next hits and
#        retriggers; next_hit_needs_onset on, so a kick length runs through a kick inside it.
# 0.4.0: the one-sound test: a hit keeps a length only from an 808 or sub-bass it is one
#        sound with (a kick under a bass guitar's note stays a tap).
VERSION = "0.4.0"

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
    "next_hit_needs_onset": True,
    # the start test (module docstring); start_change None: any onset starts a sound (0.2.0)
    "start_quiet_db": 30.0,
    "start_rise_db": 3.0,
    "start_after_db": 3.0,
    "start_change": 0.1,
    # None: no shape-change cut (version 0.1.0's rule)
    "change_cut": 0.15,
    "change_lag_ms": 30.0,
    "change_guard_ms": 80.0,
    "change_lead_ms": 30.0,
    # the one-sound test (module docstring, step 4); False: every sound gives a length (0.3.0)
    "one_sound": True,
    "one_sound_band_hz": [20.0, 250.0],
    "one_sound_ms": 80.0,
    "one_sound_db": 20.0,
    "sub_hz": 120.0,
    "sub_share": 0.95,
    "sub_harm_db": -25.0,
    # bass events (module docstring)
    "bass_events": False,
    "bass_agree_ms": 5.0,
    "bass_merge_ms": [-30.0, 80.0],
}

BASS_MODEL_ID = "lattice.bass808"
# 0.1.0: attack start or flux peak, within 5 ms of the hit; merge -30..+80 ms; the hit's
#        length (e8d0d66, not merged).
# 0.2.0: the stem's own length (a next hit ends it only where the stem starts a sound).
# 0.3.0: timing confidence 0.3 on the attack-start path (was 1.0); a merged event takes the
#        other note's strength with its pitch (was the hit's). In the lattice the notes are
#        split-only (main 56f94de's step 4), so whole-song charts are the profile's without.
# 0.4.0: m2m.sustain 0.3.0's start test decides which hits start a note and where it ends.
# 0.5.0: only hits that pass m2m.sustain 0.4.0's one-sound test (an 808) make notes.
BASS_VERSION = "0.5.0"
# An attack start's timing confidence: the value bp_attack gives a time from the same rule
# (events_split_notes), which is also the lattice's for a time no envelope peak refined.
ATTACK_TIMING_CONFIDENCE = 0.3
BASS_INFO = BackendInfo(
    name="808 notes on the bass stem (m2m.sustain)",
    version=BASS_VERSION,
    role="a bass-stem note for each kick that starts an 808, for split charts only: the "
    "stem's attack, the 808's measured length and pitch. bias_samples is the flux-peak "
    "path's; the attack-start path's bias is removed separately "
    "(calibration/lattice.bass808.json)",
    license="MIT",
    license_class="permissive",
    measures_time=True,
    notes="own code; the attack-start rule is track SPLIT's (events_split_notes.attack_starts)",
)
# How to measure its bias (`m2m backends --check` names it when the file is missing or stale).
BASS_CALIBRATE = (
    "python scripts/track_e/calibrate_bass808.py --work DIR "
    "(a work directory holding the 808 set's separated bass stems)"
)
# Timing settings: calibrated with these values; change them only with a new BASS_VERSION.
BASS_ATTACK = {
    "rms_ms": 1.0,
    "peak_before_ms": 15.0,
    "peak_after_ms": 40.0,
    "back_ms": 60.0,
    "quiet_ms": 10.0,
    "min_rise_db": 12.0,
    "peak_fraction": 0.01,
    "quiet_gain_db": 10.0,
}
BASS_FLUX = {"n_fft": 1024, "hop_ms": 1.0, "band_hz": (20.0, 1200.0), "radius_ms": 15.0}
# The start test's windows, ms from the time tested (module docstring): the level before, the
# attack's peak, the level once a kick's bleed has faded, and the shape change.
START_BEFORE_MS = (-60.0, -10.0)
START_PEAK_MS = (0.0, 60.0)
START_AFTER_MS = (60.0, 110.0)
START_CHANGE_MS = (0.0, 120.0)
BASS_PITCH = {"skip_ms": 40.0, "win_ms": 250.0, "band_hz": (25.0, 300.0), "sub_db": 10.0}
# The one-sound test's body of the sound, ms from the hit (step 4), and for a sound shorter
# than 80 ms of it, the window used instead.
SUB_BODY_MS = (40.0, 340.0)
SUB_SHORT_MS = (15.0, 100.0)


def code_files(cfg: dict | None) -> list[Path]:
    """The source files whose code decides what the sustain settings produce."""
    files = [Path(__file__)]
    if cfg and cfg.get("bass_events"):
        from m2m import timing_source
        from m2m.backends import events_split_notes

        files += [Path(events_split_notes.__file__), Path(timing_source.__file__)]
    return files


def bass_biases() -> dict:
    """{"attack": ms, "flux": ms, "status": measured | stale | missing} of lattice.bass808."""
    from m2m.jsonio import read_json
    from m2m.stages import calibration_path

    p = calibration_path(BASS_MODEL_ID)
    if not p.exists():
        return {"attack": 0.0, "flux": 0.0, "status": "missing"}
    rec = read_json(p)
    return {
        "attack": float(rec["paths"]["attack"]["bias_ms"]),
        "flux": float(rec["paths"]["flux"]["bias_ms"]),
        "status": "measured" if rec.get("version") == BASS_VERSION else "stale",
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
        self.start = {k: cfg[k] for k in DEFAULTS if k.startswith("start_")}
        # whether each onset starts a sound, tested at the time it marks
        self.onset_new = np.array([self.new_sound(t - self.offset) for t in self.onsets], bool)

    def frames(self, ms: float) -> int:
        return max(1, round(ms * self.sr / 1000.0 / self.hop))

    def _window(self, t: float, ms: tuple[float, float]) -> slice:
        f = int(round(t / self.hop))
        a, b = (f + int(round(x * self.sr / 1000.0 / self.hop)) for x in ms)
        return slice(max(0, a), min(len(self.level), b + 1))

    def new_sound(self, t: float) -> bool:
        """The start test at sample t (module docstring): whether the band starts a sound there
        rather than carrying the one before under a transient such as a kick's bleed."""
        c = self.start
        if c["start_change"] is None:
            return True
        lv = self.level
        w = self._window(t, START_BEFORE_MS)
        if w.stop <= w.start:
            return True
        before = float(lv[w].mean())
        if before < self.loud - c["start_quiet_db"]:
            return True
        w = self._window(t, START_PEAK_MS)
        if w.stop > w.start and float(lv[w].max()) - before >= c["start_rise_db"]:
            return True
        w = self._window(t, START_AFTER_MS)
        if w.stop > w.start and float(lv[w].mean()) - before >= c["start_after_db"]:
            return True
        w = self._window(t, START_CHANGE_MS)
        return w.stop > w.start and float(self.change[w].max()) >= c["start_change"]

    def starts(self, sample: float, within_ms: float) -> bool:
        """Whether a band onset lies within within_ms of sample and the stem starts a sound
        there by the start test."""
        if len(self.onsets) == 0:
            return False
        if float(np.min(np.abs(self.onsets - sample))) > within_ms * self.sr / 1000.0:
            return False
        return self.new_sound(sample)


def _power_spectrum(x: np.ndarray, sr: int, a: int, b: int) -> tuple[np.ndarray, np.ndarray] | None:
    """(frequencies, power) of x[a:b] under a Hann window, zero-padded to at least 2^16."""
    a, b = max(0, a), min(len(x), b)
    if b - a < 64:
        return None
    n = 1 << 16
    while n < 2 * (b - a):
        n <<= 1
    p = np.abs(np.fft.rfft(x[a:b] * np.hanning(b - a), n)) ** 2
    return np.fft.rfftfreq(n, 1.0 / sr), p


def _band_power(spec: tuple[np.ndarray, np.ndarray] | None, lo: float, hi: float) -> float:
    if spec is None:
        return 0.0
    f, p = spec
    return float(p[(f >= lo) & (f <= hi)].sum())


def one_sound(
    hit_x: np.ndarray | None, x: np.ndarray, sr: int, s: int, length: int, cfg: dict
) -> str | None:
    """Step 4's test for a hit at sample s whose sound on this stem (mono x) lasts length:
    "drum", "sub", or None (not one sound). hit_x is the hit's own stem (None: no such stem
    with energy)."""
    ms = sr / 1000.0
    lo, hi = cfg["one_sound_band_hz"]
    w = int(round(cfg["one_sound_ms"] * ms))
    here = _band_power(_power_spectrum(x, sr, s, s + w), lo, hi)
    there = 0.0 if hit_x is None else _band_power(_power_spectrum(hit_x, sr, s, s + w), lo, hi)
    if here > 0 and there <= here * 10 ** (-cfg["one_sound_db"] / 10):
        return "drum"
    a, b = (s + int(round(t * ms)) for t in SUB_BODY_MS)
    b = min(b, s + length)
    if b - a < 40 * ms:
        a, b = (s + int(round(t * ms)) for t in SUB_SHORT_MS)
        b = min(b, s + length)
    spec = _power_spectrum(x, sr, a, b)
    if spec is None:
        return None
    f, p = spec
    idx = np.flatnonzero((f >= 25.0) & (f <= 300.0))
    i = int(idx[np.argmax(p[idx])])
    f0 = float(f[i])
    sub = np.flatnonzero((f >= max(25.0, f0 / 2 * 0.94)) & (f <= f0 / 2 * 1.06))
    if len(sub):
        j = int(sub[np.argmax(p[sub])])
        if p[j] >= 0.1 * p[i]:
            f0 = float(f[j])
    total = _band_power(spec, 20.0, 4000.0)
    fund = _band_power(spec, 0.96 * f0, 1.04 * f0)
    harm = sum(_band_power(spec, 0.96 * k * f0, 1.04 * k * f0) for k in range(2, 9))
    if total <= 0 or fund <= 0:
        return None
    if _band_power(spec, 20.0, cfg["sub_hz"]) >= cfg["sub_share"] * total and harm <= fund * 10 ** (
        cfg["sub_harm_db"] / 10
    ):
        return "sub"
    return None


def lengths(
    samples: list[int], band: Band, num_samples: int, cfg: dict, rules: list | None = None
) -> list[int | None]:
    """Length in samples of the sound each hit (sorted samples) starts on the band, or None.

    rules, if a list, receives the rule that ended each length (None where there is none)."""
    sr, hop = band.sr, band.hop
    n = len(band.level)
    # onsets that may cut as a retrigger: a new sound by the start test, and (with the test on)
    # not at a listed hit, whose own test decides through next_hit
    cut_ok = band.onset_new & (band.jumps >= cfg["cut_jump_db"])
    if band.start["start_change"] is not None and len(samples) and len(band.onsets):
        hits = np.asarray(samples, dtype=float)
        idx = np.clip(np.searchsorted(hits, band.onsets), 1, len(hits)) - 1
        near = np.minimum(
            np.abs(band.onsets - hits[idx]),
            np.abs(band.onsets - hits[np.minimum(idx + 1, len(hits) - 1)]),
        )
        cut_ok &= near > cfg["onset_ms"] * sr / 1000.0
    out: list[int | None] = []
    for k, s in enumerate(samples):
        length, rule = None, None
        f = int(round(s / hop))
        if band.starts(s, cfg["onset_ms"]) and f < n - 1:
            a = min(n - 1, f + band.frames(cfg["attack_ms"]))
            kpk = f + int(np.argmax(band.level[f : a + 1]))
            peak = float(band.level[kpk])
            if peak >= band.loud - cfg["active_db"]:
                length, rule = _length(k, samples, kpk, peak, band, num_samples, cfg, cut_ok)
                if length * 1000.0 / sr < cfg["min_ms"]:
                    length, rule = None, None
        out.append(length)
        if rules is not None:
            rules.append(rule)
    return out


def _length(
    k: int,
    samples: list[int],
    kpk: int,
    peak: float,
    band: Band,
    num_samples: int,
    cfg: dict,
    cut_ok: np.ndarray,
) -> tuple[int, str]:
    s = samples[k]
    sr, hop = band.sr, band.hop
    n = len(band.level)
    ends = [(num_samples - 1, "audio_end")]
    cuts = band.onsets[(band.onsets >= s + cfg["guard_ms"] * sr / 1000) & cut_ok]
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


def bass_attacks(
    x: np.ndarray, sr: int, hits: list[float], biases: dict
) -> list[tuple[float | None, float | None, str | None, float]]:
    """For each hit sample: the attack of the sound it starts on the stem (mono x), as
    (time with its path's bias removed, raw time, path "attack" | "flux", timing confidence:
    ATTACK_TIMING_CONFIDENCE, or the flux peak's prominence as the lattice's refinement
    gives), or (None, None, None, 0.0) where neither path finds one."""
    from m2m.backends.events_split_notes import attack_starts
    from m2m.timing_source import EnvelopeBank

    starts = attack_starts(x, sr, [float(h) for h in hits], BASS_ATTACK)
    bank = EnvelopeBank(x, sr, {"n_fft": BASS_FLUX["n_fft"], "hop_ms": BASS_FLUX["hop_ms"]})
    env = bank.envelope(BASS_FLUX["band_hz"])
    ms = sr / 1000.0
    out: list[tuple[float | None, float | None, str | None, float]] = []
    for h, a in zip(hits, starts, strict=True):
        if a is not None:
            out.append((a - biases["attack"] * ms, a, "attack", ATTACK_TIMING_CONFIDENCE))
            continue
        peak = dsp.refine_peak(env, float(h), BASS_FLUX["radius_ms"] * ms)
        if peak is None:
            out.append((None, None, None, 0.0))
        else:
            out.append((peak[0] - biases["flux"] * ms, peak[0], "flux", float(peak[1])))
    return out


def pitch_midi(x: np.ndarray, sr: int, start: float, end: float) -> int | None:
    """The sound's pitch (MIDI) from the stem's spectrum after its attack (module docstring),
    or None when the sound is too short to measure."""
    p, ms = BASS_PITCH, sr / 1000.0
    a = int(start + p["skip_ms"] * ms)
    if end - a < 40 * ms:
        a = int(start + 10 * ms)
    b = int(min(end, a + p["win_ms"] * ms, len(x)))
    if b - a < 30 * ms:
        return None
    n = 1 << 16
    while n < 2 * (b - a):
        n <<= 1
    db = 20 * np.log10(np.abs(np.fft.rfft(x[a:b] * np.hanning(b - a), n)) + 1e-12)
    f = np.fft.rfftfreq(n, 1.0 / sr)
    lo, hi = p["band_hz"]
    idx = np.flatnonzero((f >= lo) & (f <= hi))
    i = int(idx[np.argmax(db[idx])])

    def interp(i: int) -> float:
        if 0 < i < len(db) - 1:
            al, be, ga = db[i - 1], db[i], db[i + 1]
            den = al - 2 * be + ga
            return float(f[i] + (0.5 * (al - ga) / den if den < 0 else 0.0) * (f[1] - f[0]))
        return float(f[i])

    hz = interp(i)
    sub = np.flatnonzero((f >= max(lo, hz / 2 * 0.94)) & (f <= hz / 2 * 1.06))
    if len(sub):
        j = int(sub[np.argmax(db[sub])])
        if (
            db[j] >= db[i] - p["sub_db"]
            and 0 < j < len(db) - 1
            and db[j] > max(db[j - 1], db[j + 1])
        ):
            hz = interp(j)
    if hz <= 0:
        return None
    return int(round(69 + 12 * np.log2(hz / 440.0)))


def _bass_events(
    into: list[dict],
    sounds: list[tuple[dict, int, int]],
    x: np.ndarray,
    sr: int,
    cfg: dict,
    merged_models: dict | None,
) -> dict:
    """Add a stem note for each (hit, hit's length, stem's length) in sounds to `into`, in
    place, merging with the stem's notes there (module docstring)."""
    biases = bass_biases()
    ms = sr / 1000.0
    stem = cfg["stem"]
    stats = {"model": BASS_MODEL_ID, "bias_status": biases["status"], "n": 0, "paths": {}}
    stats.update(not_at_hit=0, no_attack=0, merged=0, pitch_measured=0, pitch_none=0)
    attacks = bass_attacks(x, sr, [h["sample"] for h, _l, _s in sounds], biases)
    others = [e for e in into if e["stem"] == stem and e["class"] not in cfg["classes"]]
    others.sort(key=lambda e: e["sample"])
    taken: set[int] = set()
    lo_ms, hi_ms = cfg["bass_merge_ms"]
    new = []
    for (hit, _length, stem_length), (t, raw, path, tconf) in zip(sounds, attacks, strict=True):
        if t is None:
            stats["no_attack"] += 1
            continue
        if abs(t - hit["sample"]) > cfg["bass_agree_ms"] * ms:
            stats["not_at_hit"] += 1
            continue
        sample = int(round(t))
        end = hit["sample"] + stem_length
        same = [
            e
            for e in others
            if id(e) not in taken and sample + lo_ms * ms <= e["sample"] <= sample + hi_ms * ms
        ]
        ev = {
            "sample": sample,
            "raw_sample": int(round(raw)),
            "stem": stem,
            "class": "note",
            "strength": hit["strength"],
            "confidence": max([hit["confidence"], *(e["confidence"] for e in same)]),
            "timing_confidence": max(0.0, min(1.0, tconf)),
            "timing_source": "stem",
            "source": BASS_MODEL_ID,
            "duration_samples": max(1, end - sample),
        }
        if same:  # the bass sound's strength as the other detector measured it
            ev["strength"] = max(same, key=lambda e: e["confidence"])["strength"]
        pitched = [e for e in same if e.get("pitch_midi") is not None]
        if pitched:
            ev["pitch_midi"] = int(max(pitched, key=lambda e: e["confidence"])["pitch_midi"])
        else:
            p = pitch_midi(x, sr, t, end)
            stats["pitch_measured" if p is not None else "pitch_none"] += 1
            if p is not None:
                ev["pitch_midi"] = p
        if same:
            parts = {BASS_MODEL_ID}
            for e in same:
                taken.add(id(e))
                parts |= set(e["source"].split("+"))
            ev["source"] = "+".join(sorted(parts))
            if merged_models is not None:
                merged_models[ev["source"]] = sorted(parts)
            stats["merged"] += len(same)
        new.append(ev)
        stats["n"] += 1
        stats["paths"][path] = stats["paths"].get(path, 0) + 1
    into[:] = [e for e in into if id(e) not in taken] + new
    return stats


def _mono_of(path: Path, sr: int, num_samples: int) -> np.ndarray:
    pcm, stem_sr = read_pcm16(path)
    if stem_sr != sr or pcm.shape[0] != num_samples:
        raise ValueError(f"stem {Path(path).stem} is not aligned with the canonical audio")
    return pcm.astype(np.float64).mean(axis=1) / 32768.0


def apply(
    events: list[dict],
    stems: dict[str, Path],
    num_samples: int,
    sr: int,
    cfg: dict,
    merged_models: dict | None = None,
    bass_into: list[dict] | None = None,
) -> dict:
    """Set duration_samples on events (lattice dicts with sample, class) in place; with
    `bass_events`, also add the stem's notes to `bass_into` (default: events), merging with
    the notes there (dropping the ones they merge, recording the composite sources in
    merged_models). The lattice passes its split-only layer, so the hits' own layer comes
    out as without bass events. The caller re-sorts the lists.

    Returns stats, with the number of lengths each end rule gave and (one_sound) each test's
    verdicts. An event that already has a duration keeps it."""
    stats = {"version": VERSION, "stem": cfg["stem"], "n_hits": 0, "n_sustained": 0}
    path = stems.get(cfg["stem"])
    if path is None:
        stats["skipped"] = f"no {cfg['stem']} stem with energy"
        return stats
    x = _mono_of(path, sr, num_samples)
    band = Band(x, sr, cfg)
    classes = set(cfg["classes"])
    hits = sorted((e for e in events if e["class"] in classes), key=lambda e: e["sample"])
    stats["n_hits"] = len(hits)
    rules: list = []
    found = lengths([e["sample"] for e in hits], band, num_samples, cfg, rules)
    ends: dict[str, int] = {}
    # the stem's own lengths (bass events): a next hit ends a sound only where one starts
    own = found
    if cfg["bass_events"] and not cfg["next_hit_needs_onset"]:
        own = lengths(
            [e["sample"] for e in hits], band, num_samples, {**cfg, "next_hit_needs_onset": True}
        )
    if cfg["one_sound"]:  # step 4: only a sound the hit is one sound with (an 808)
        verdicts: dict[str, int] = {"drum": 0, "sub": 0, "not_one_sound": 0}
        hit_x: dict[str, np.ndarray | None] = {}
        keep = []
        for e, length in zip(hits, found, strict=True):
            if length is None:
                keep.append(True)
                continue
            if e["stem"] not in hit_x:
                hp = stems.get(e["stem"]) if e["stem"] != cfg["stem"] else None
                hit_x[e["stem"]] = _mono_of(hp, sr, num_samples) if hp is not None else None
            v = one_sound(hit_x[e["stem"]], x, sr, int(e["sample"]), int(length), cfg)
            verdicts[v or "not_one_sound"] += 1
            keep.append(v is not None)
        found = [f if k else None for f, k in zip(found, keep, strict=True)]
        rules = [r if k else None for r, k in zip(rules, keep, strict=True)]
        own = [o if k else None for o, k in zip(own, keep, strict=True)]
        stats["one_sound"] = verdicts
    sounds: list[tuple[dict, int, int]] = []
    for e, length, rule, own_length in zip(hits, found, rules, own, strict=True):
        if length is not None:
            sounds.append((e, length, own_length or length))
        if length is not None and not e.get("duration_samples"):
            e["duration_samples"] = length
            stats["n_sustained"] += 1
            ends[rule] = ends.get(rule, 0) + 1
    stats["ends"] = dict(sorted(ends.items()))
    if cfg["bass_events"]:
        into = events if bass_into is None else bass_into
        stats["bass_events"] = _bass_events(into, sounds, x, sr, cfg, merged_models)
    return stats
