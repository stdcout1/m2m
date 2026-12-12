"""The ring-out of drums that ring: crash, and opt-in open hi-hat (track E, versions 2 and 3).

The human, 2026-12-10: "A drum long note sits on the drum that rings." Crash, ride and open
hi-hat ring-outs hold on their own lanes; a closed hi-hat is a tap. With `lattice.ring` set,
each hit of a listed class gets the length of its ring-out on the drum stem, measured in the
class's band (`bands_hz`), so the event carries `duration_samples` (and `end_beat`) and its
time is untouched. The drum detector names classes, not pieces: crash and ride are both
`cymbal`, open and closed hi-hat both `hihat`.

The human's ear, 2026-12-11 (docs/DECISIONS.md, "crash long notes"): "Crashes only". A crash
rings as a long note; ride hits stay taps (a ride pattern made a run of 0.32 s holds). So with
`crash` set (the default) a `cymbal` hit takes a length only if it sounds and sits like a
crash: it gets a vote for each of
- `decay`: its band level falls at most `decay_db` in the `decay_ms` after its peak (a crash
  washes on; a ride tap's ping dies away, 10 to 20 dB in 100 ms);
- `room`: its ring-out (step 2, the next cymbal hit of any kind ending it, and with 0.3.0's
  ends: no plateau, no cap) lasts `room_ms` (a crash is let ring; a ride tap's ring is cut by
  the next tap);
- `kick`: a kick within `kick_ms` (a crash is struck with the kick);
- `alone`: at most `run_max` other cymbal hits within `run_s` either side (a ride, or a crash
  ridden as one, repeats on the beat),
and is a crash with `min_votes` of the four.

The human's ear, 2026-12-11 (docs/DECISIONS.md, "Ridden crashes"): "Long notes, ride stays".
Every crash of a ridden crash pattern is a long note to the next crash; the ride taps under it
stay taps. So since 0.4.0 every cymbal hit is named (its `kind`, the lattice's `cymbal`
label): a hit short of `min_votes` is still a crash if it `sustains`: its level falls at most
`sustain_db` in `decay_ms` (or `sustain_kick_db` when struck with a kick), the band stays
`above_db` over the level `rise_ms` before it (a ride tap over a ringing crash falls back to
the crash's ring; a crash struck again leaves it higher), and it falls at most `fall_db` in
`fall_ms` (a ride's ping keeps falling). A crash in a run has no room and is not alone, but it
sustains. Such a crash holds only with `hold_votes` of the four votes (a sustaining ride is
named a crash more often than a crash in a run has one vote alone); with fewer it is a crash
and a tap. The others are rides, and taps. A crash's ring is ended by the next crash, not by
the ride taps over it (`ended_by: crash`; `cymbal`: any cymbal hit, as in 0.2). 0.3.1 also
ended it at a ride that sounded like the crash struck again (`restrike`; off since 0.4.0).
The four votes were read off E-GMD and the Slakh test split (their
detected cymbal hits on the separated stem, crash and ride from the MIDI); B's rock sets and
RWC-P show what they do on other kits (docs/tracks/E.md, "Version 3"). The sustain cues were
read off all five sets with crash and ride apart (docs/tracks/E.md, "Version 4"): none is held
out for them. `crash: null` gives every cymbal hit a ring and no name (0.2).

For each hit, on the band's level (STFT `n_fft`, `hop_ms`, power summed over the band, then
averaged over `smooth_ms`, in dB):

1. Its peak is the level's maximum over the `attack_ms` after the hit. A hit whose peak lies
   more than `active_db` under the band's loud level (its 95th percentile over frames above
   silence) gets no length: bleed or a ghost note.
2. The ring stops at the first of:
   - `fade`: the level falls, and stays for `hold_ms`, `fade_db` under the peak (the human's
     fade rule: 20 dB), or to
     within `floor_db` of the level before the hit (its minimum over `floor_ms`), whichever
     is higher: a hit over another piece's ring (a closed hi-hat under a crash) ends where
     its own sound has gone back into that ring (only for a class `under` another);
   - `choke`: from `choke_guard_ms` after the peak, the level falls `choke_db` or more within
     `choke_ms` (a hand on a cymbal, a hi-hat pedal closing). A ring that decays never falls
     that fast; a choke reaches the fade a few ms later anyway, and in a busy band, where
     other drums keep the level up, the choke rule still finds it. The end is the frame
     where the fall reaches `choke_db`;
   - `next_hit`: the next hit of the same class, or with `crash` (ended_by: crash) the next
     crash: a ride tap over a crash's ring does not end it; and for a class `under` another (the
     hi-hat under the cymbal), the other's next hit: its ring covers the band. A hit of such
     a class within `under_ms` of the other's hit gets no length;
   - `plateau` (0.3.1): the band stops falling (plateau_end): from `guard_ms` after the peak,
     the first frame at least `min_fall_db` under the peak whose lower envelope is within `db`
     of the lowest the level gets over the next `ahead_ms`, judged only on a stretch before
     the hit that ends the ring. A hi-hat pattern or bleed that holds the band up after a
     crash kept 0.3.0's fade from ever coming: rings of 4 to 48 s on B's rock;
   - `cap` (0.3.1): `max_ms` after the hit, the last guard (4 s; no estimated ring of the
     six benched sets reaches it);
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
synthesized cymbals with exact ends (`m2m.synth_ring`), and the true drum stems of E-GMD,
Slakh and B's renders, where the clean audio gives each ring-out by the fade, choke and
next-hit rules with the true hits and pieces. On B's renders a crash's true ring is also
bounded by the crash note rendered alone (scripts/track_e/crash_iso.py): the whole kit's fade
has the same blind spot as the estimate. VERSION is recorded in the lattice stats and its
cache key.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.ndimage import minimum_filter1d, uniform_filter1d

from m2m import dsp
from m2m.audio import read_pcm16
from m2m.stages import BackendInfo

# 0.1.0: fade 20 dB, choke, next hit of the same class; end bias per class.
# 0.3.0: crashes only (`crash`): other cymbal hits are taps, a crash's ring ends at the next crash.
# 0.3.1: a ring also ends at a crash struck again, where the band stops falling, or at 4 s.
# 0.4.0: every cymbal hit is named a crash or a ride (a crash in a run too); `cymbal` labels.
VERSION = "0.4.0"
MODEL_ID = "lattice.ring"
CALIBRATION_FILE = "lattice.ring.json"
INFO = BackendInfo(
    name="ring-out of drums that ring (m2m.ring)",
    version=VERSION,
    role="names each cymbal hit a crash or a ride, and gives each crash (and opt-in open "
    "hi-hat) hit the length of its ring-out on the drum stem: 20 dB under its peak, a choke, "
    "the next crash, where the band stops falling, or 4 s; rides stay taps. bias_samples is "
    "the cymbal class's end bias (calibration/lattice.ring.json holds each class's)",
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
    # crashes only (module docstring); null: every cymbal hit rings
    "crash": None,  # CRASH_DEFAULTS, set below
    # the ring also ends where the band stops falling (step 2, `plateau`); null: off
    "plateau": None,  # PLATEAU_DEFAULTS, set below
    # no ring is longer (ms; step 2, `cap`); null: no cap
    "max_ms": 4000.0,
}
CRASH_CLASS = "cymbal"
# a cymbal hit's name (crash or ride) on the lattice's event dicts and in its stats (ring ->
# LABEL_KEY -> {event id: name}): the event field `cymbal` once the contract has it, and
# m2m.split.LABELS_KEY until then
LABEL_KEY = "cymbal"
CRASH_DEFAULTS = {
    "decay_db": 5.0,
    "decay_ms": 100.0,
    "room_ms": 400.0,
    "kick_ms": 30.0,
    "run_s": 1.0,
    "run_max": 2,
    "min_votes": 3,
    # 0.4.0: a hit short of min_votes is still a crash if it sustains (a crash in a run: struck
    # with the kick, ride taps around it): its level falls at most sustain_db in decay_ms, or
    # sustain_kick_db with a kick within kick_ms; the band stays above_db over the level before
    # it (rise_ms: rise_db - decay_db; a ride tap over a ringing crash falls back to the ring);
    # and it falls at most fall_db in fall_ms. null sustain_db: the votes alone (0.3)
    "sustain_db": 4.0,
    "sustain_kick_db": 7.0,
    "above_db": 1.5,
    "fall_db": 10.0,
    "fall_ms": 200.0,
    # a crash named by sustain alone holds only with at least this many of the four votes;
    # with fewer (decay alone: no kick, no room, not alone) it is a crash and a tap
    "hold_votes": 2,
    # a hit named by sustain alone is named a crash only with this many votes (None: any; 2,
    # as hold_votes: a crash that would not hold is named a ride, a tap on the ride's lane)
    "name_votes": None,
    "ended_by": "crash",
    # 0.3.1's re-strike, off since 0.4.0 (a crash struck again is a crash by sustain): a ride
    # whose own level falls at most this much in decay_ms also ends a crash's ring
    "restrike_db": None,
    # and whose attack rises this much over the level just before it (rise_ms): a hit of its
    # own (not the ring found again), but not the jump of a louder, other piece
    "restrike_rise_db": [1.0, 8.0],
    # and after which the band stays this much over the level before it (rise_db - decay_db):
    # a ride tap over a ringing crash falls back to the crash's own falling ring
    "restrike_above_db": 1.5,
    "rise_ms": [-30.0, -5.0],
}
DEFAULTS["crash"] = dict(CRASH_DEFAULTS)
PLATEAU_DEFAULTS = {
    "window_ms": 100.0,  # the lower envelope: the level's minimum over this window ahead
    "ahead_ms": 1000.0,  # how far ahead the band must not fall further
    "db": 3.0,  # by more than this
    "min_fall_db": 10.0,  # and the ring must already be this far under its peak
    "guard_ms": 200.0,  # and this long after it (a dip right after the attack is no floor)
}
DEFAULTS["plateau"] = dict(PLATEAU_DEFAULTS)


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
    if "plateau" in cfg and cfg["plateau"] is None:
        s["plateau"] = None
    else:
        pl = cfg.get("plateau") or {}
        if not isinstance(pl, dict):
            raise ValueError("lattice.ring.plateau must be null or a mapping")
        bad = sorted(set(pl) - set(PLATEAU_DEFAULTS))
        if bad:
            raise ValueError(f"unknown lattice.ring.plateau settings {bad}")
        s["plateau"] = {**PLATEAU_DEFAULTS, **pl}
    if "crash" in cfg and cfg["crash"] is None:
        s["crash"] = None
    else:
        c = cfg.get("crash") or {}
        if not isinstance(c, dict):
            raise ValueError("lattice.ring.crash must be null or a mapping")
        bad = sorted(set(c) - set(CRASH_DEFAULTS))
        if bad:
            raise ValueError(f"unknown lattice.ring.crash settings {bad}")
        s["crash"] = {**CRASH_DEFAULTS, **c}
        if s["crash"]["ended_by"] not in ("crash", "cymbal"):
            raise ValueError("lattice.ring.crash.ended_by must be crash or cymbal")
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
    limit = stop  # the hit that ends the ring (or the audio's end)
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
    pl = cfg.get("plateau")
    if pl:
        end = plateau_end(lv, kpk, peak, stop, limit, pl)
        if end is not None and end < stop:
            stop, rule = end, "plateau"
    if cfg.get("max_ms") and stop - s > cfg["max_ms"] * lv.sr / 1000.0:
        stop, rule = s + int(round(cfg["max_ms"] * lv.sr / 1000.0)), "cap"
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


def plateau_end(
    lv: BandLevel, kpk: int, peak: float, stop: int, limit: int, pl: dict
) -> int | None:
    """The sample where the band stops falling after the peak frame kpk (step 2, `plateau`):
    the first frame before stop, guard_ms or more after the peak and min_fall_db under it,
    whose lower envelope (the level's minimum over window_ms ahead) lies within db of the
    lowest the level gets over the next ahead_ms. Another sound in the band (a hi-hat pattern,
    bleed) holds the level up there, so the 20 dB fade may never come. The stretch judged must
    end before limit, the hit that ends the ring: a crash struck again lifts the level too,
    and ends the ring itself. None: the band keeps falling, or no such stretch."""
    level, hop, n = lv.level, lv.hop, len(lv.level)
    last = min(n - 1, int(stop // hop))
    w, ahead = lv.frames(pl["window_ms"]), lv.frames(pl["ahead_ms"])
    lim = min(n - 1, int(limit // hop))
    m = min(last, lim - w - ahead) - kpk + 1  # frames that may end the ring
    g = lv.frames(pl["guard_ms"])
    if m <= g:
        return None
    seg = level[kpk : lim + 1]
    # env[i] = min(seg[i : i + w]), fut[i] = min(seg[i : i + w + ahead])
    env = minimum_filter1d(seg, size=w, origin=-(w // 2), mode="nearest")
    fut = minimum_filter1d(seg, size=w + ahead, origin=-((w + ahead) // 2), mode="nearest")
    ok = (env[g:m] <= peak - pl["min_fall_db"]) & (env[g:m] - fut[g:m] <= pl["db"])
    idx = np.flatnonzero(ok)
    if not len(idx):
        return None
    return (kpk + g + int(idx[0])) * hop


def crash_votes(
    samples: list[int], kicks: list[int], lv: BandLevel, num_samples: int, cfg: dict
) -> list[dict | None]:
    """The crash cues (module docstring) of each cymbal hit at the sorted samples, on the cymbal
    band's level lv: {"decay_db", "rise_db", "fall_db", "room_ms", "kick", "run", "votes",
    "kind"} (kind: crash or ride); None past the audio."""
    c = cfg["crash"]
    room_cfg = {**cfg, "plateau": None, "max_ms": None}
    hs = np.asarray(samples, dtype=float)
    ks = np.asarray(sorted(kicks), dtype=float)
    level, hop, n, sr = lv.level, lv.hop, len(lv.level), lv.sr
    out: list[dict | None] = []
    for i, s in enumerate(hs):
        f = int(round(s / hop))
        if f >= n - 1:
            out.append(None)
            continue
        a = min(n - 1, f + lv.frames(cfg["attack_ms"]))
        kpk = f + int(np.argmax(level[f : a + 1]))
        decay = float(level[kpk] - level[min(n - 1, kpk + lv.frames(c["decay_ms"]))])
        fall = float(level[kpk] - level[min(n - 1, kpk + lv.frames(c["fall_ms"]))])
        b0 = max(0, f + int(round(c["rise_ms"][0] / 1000.0 * sr / hop)))
        b1 = max(b0 + 1, f + int(round(c["rise_ms"][1] / 1000.0 * sr / hop)) + 1)
        rise = float(level[kpk] - level[b0:b1].min())
        nxt = int(hs[i + 1]) if i + 1 < len(hs) else None
        # room keeps 0.3.0's ends (the next hit, fade, choke): the cues name the same crashes
        end, _rule, _peak = ring_out(int(s), nxt, lv, num_samples, room_cfg)
        room = float(end - s) * 1000.0 / sr if end is not None else 0.0
        kick = bool(len(ks)) and float(np.min(np.abs(ks - s))) <= c["kick_ms"] * sr / 1000.0
        run = int(np.sum(np.abs(hs - s) <= c["run_s"] * sr)) - 1
        votes = (
            int(decay <= c["decay_db"])
            + int(room >= c["room_ms"])
            + int(kick)
            + int(run <= c["run_max"])
        )
        cue = {
            "decay_db": round(decay, 2),
            "rise_db": round(rise, 2),
            "fall_db": round(fall, 2),
            "room_ms": round(room, 1),
            "kick": kick,
            "run": run,
            "votes": votes,
        }
        by_sustain = sustains(cue, c) and votes >= (c.get("name_votes") or 0)
        cue["kind"] = "crash" if votes >= c["min_votes"] or by_sustain else "ride"
        out.append(cue)
    return out


def sustains(cue: dict, crash: dict) -> bool:
    """A cymbal hit short of min_votes that is still a crash (module docstring, 0.4.0): it
    sustains (sustain_db in decay_ms, or sustain_kick_db with a kick), the band stays above_db
    over the level before it, and it falls at most fall_db in fall_ms."""
    if crash.get("sustain_db") is None:
        return False
    limit = crash["sustain_kick_db"] if cue["kick"] else crash["sustain_db"]
    return (
        cue["decay_db"] <= max(limit, crash["sustain_db"])
        and cue["rise_db"] - cue["decay_db"] >= crash["above_db"]
        and cue["fall_db"] <= crash["fall_db"]
    )


def holds(cue: dict, crash: dict) -> bool:
    """Whether a hit named crash gets a ring: by its votes, or by sustain with hold_votes."""
    if cue["votes"] >= crash["min_votes"] or crash.get("hold_votes") is None:
        return True
    return cue["votes"] >= crash["hold_votes"]


def restrike(cue: dict | None, crash: dict) -> bool:
    """A ride that is a crash struck again (0.3.1; off since 0.4.0): it sustains (decay_db at
    most restrike_db), rises restrike_rise_db over the level before it and leaves the band
    restrike_above_db over that level."""
    if cue is None or crash.get("restrike_db") is None:
        return False
    lo, hi = crash["restrike_rise_db"]
    above = crash.get("restrike_above_db")
    return (
        cue["decay_db"] <= crash["restrike_db"]
        and lo <= cue["rise_db"] <= hi
        and (above is None or cue["rise_db"] - cue["decay_db"] >= above)
    )


def lengths(
    hits: list[tuple[int, str]],
    x: np.ndarray,
    sr: int,
    num_samples: int,
    cfg: dict,
    biases: dict | None = None,
    pieces: list | None = None,
    kicks: list[int] | None = None,
    info: dict | None = None,
) -> list[tuple[int | None, str | None]]:
    """(length in samples or None, rule) for each (sample, class) hit, in order. pieces, if
    given, names each hit's piece for the next-hit rule (the truth's crash, ride, ...);
    otherwise its class does, and with cfg["crash"] set, the crash cues name each cymbal hit
    a crash or a ride, a tap (kicks: the kick samples for the `kick` cue). biases: {class: ms} removed
    from fade and choke ends. info, if given, gets "crash": the cues per cymbal hit, by index
    (its "kind" the hit's name)."""
    out: list[tuple[int | None, str | None]] = [(None, None)] * len(hits)
    piece = list(pieces) if pieces is not None else [c for _s, c in hits]
    levels: dict[str, BandLevel] = {}
    order = sorted(range(len(hits)), key=lambda i: hits[i][0])
    taps: set[int] = set()
    crash = cfg.get("crash")
    if pieces is None and crash and CRASH_CLASS in cfg["bands_hz"]:
        cy = [i for i in order if hits[i][1] == CRASH_CLASS]
        if cy:
            levels[CRASH_CLASS] = BandLevel(x, sr, tuple(cfg["bands_hz"][CRASH_CLASS]), cfg)
            cues = crash_votes(
                [int(hits[i][0]) for i in cy], kicks or [], levels[CRASH_CLASS], num_samples, cfg
            )
            for i, cue in zip(cy, cues, strict=True):
                is_crash = cue is not None and cue["kind"] == "crash"
                if not is_crash or not holds(cue, crash):
                    taps.add(i)
                if crash["ended_by"] == "crash":  # a tap does not end a crash's ring ...
                    piece[i] = "crash" if is_crash else "tap"
                    if not is_crash and restrike(cue, crash):
                        piece[i] = "restrike"  # ... unless it is a crash struck again
            if info is not None:
                info["crash"] = dict(zip(cy, cues, strict=True))
    under = cfg["under"] or {}
    within = cfg["under_ms"] * sr / 1000.0
    for j, i in enumerate(order):
        s, cls = hits[i]
        if cls not in cfg["bands_hz"] or i in taps:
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
                if piece[k] == piece[i]
                or (piece[i] == "crash" and piece[k] == "restrike")
                or (hits[k][1] in over and hits[k][0] - s > within)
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
    in place, and with `crash` set, "cymbal" (crash or ride: LABEL_KEY) on each cymbal hit
    that has cues. Returns stats: version, hits, lengths, the names, the end rules, the bias
    status. An event that already has a duration keeps it."""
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
    kicks = [int(e["sample"]) for e in events if e["class"] == "kick"]
    info: dict = {}
    found = lengths(
        [(e["sample"], e["class"]) for e in hits],
        x,
        sr,
        num_samples,
        cfg,
        biases,
        None,
        kicks,
        info,
    )
    if cfg.get("crash"):
        by_hit = info.get("crash", {})
        for i, cue in by_hit.items():
            if cue is not None:
                hits[i][LABEL_KEY] = cue["kind"]
        cues = [c for c in by_hit.values() if c is not None]
        stats["crash"] = {
            "n_cymbal": len(cues),
            "n_crash": sum(1 for c in cues if c["kind"] == "crash"),
            "n_ride": sum(1 for c in cues if c["kind"] == "ride"),
            "n_crash_by_votes": sum(1 for c in cues if c["votes"] >= cfg["crash"]["min_votes"]),
            "votes": {str(v): sum(1 for c in cues if c["votes"] == v) for v in range(5)},
        }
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
