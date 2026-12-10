"""A SoundFont 2 reader and a note renderer whose note starts are exact (track B).

Why our own renderer: FluidSynth (and most real-time synthesizers) start a voice at the next
block of 64 samples, so a note's sound can start up to 1.45 ms after its MIDI time, varying note
by note. Here a voice starts at its note-on time to a fraction of a sample: output sample k
reads the SoundFont sample at position (k - t_on) * ratio, for every k >= t_on. Nothing else
delays a voice, so a note's sound starts at t_on plus whatever silence or slow attack its
SoundFont sample and envelope hold. That remainder is the instrument's latency, measured per
rendered instrument by the dataset builder (m2m.tier_b_gigamidi), as Slakh's is.

What is rendered (SoundFont 2.01 specification, sections 7 and 8):

- presets by (bank, program); a percussion channel uses bank 128 and its program as the kit.
  A preset missing from the bank falls back to bank 0 (128 for kits), then to program 0;
- zones by key and velocity range; preset-level generators add to the instrument's (ranges
  intersect); global zones supply defaults;
- the sample, with its root key (or overridingRootKey), scaleTuning, coarse and fine tune and
  pitch correction, address offsets, and loops (sampleModes 1 and 3 loop while the note sounds;
  3 is treated as 1 through the release);
- the volume envelope: delay, attack (linear in amplitude), hold, decay and release (linear in
  dB, 100 dB per stated time), sustain level, and keynumToVolEnvHold/Decay;
- initialAttenuation (times 0.4, as FluidSynth and the EMU hardware apply it), the default
  velocity-to-attenuation modulator (40 log10 of velocity/127 dB, at most 96 dB), pan
  (constant power), initialFilterFc and initialFilterQ (a static second-order low-pass);
- exclusiveClass: a note cuts the sounding notes of its class on its channel (an open hi-hat
  by a closed one) with a 5 ms fade.

Not rendered: LFOs, the modulation envelope, other modulators, pitch bend, chorus and reverb
sends. They shape timbre, not when a note starts.

Samples are interpolated linearly. Output is float64 stereo.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.signal import lfilter

# Generator numbers (SF2.01 section 8.1.2)
START_OFS, END_OFS, STARTLOOP_OFS, ENDLOOP_OFS, START_COARSE = 0, 1, 2, 3, 4
FILTER_FC, FILTER_Q = 8, 9
END_COARSE = 12
PAN = 17
DELAY_VOL, ATTACK_VOL, HOLD_VOL, DECAY_VOL, SUSTAIN_VOL, RELEASE_VOL = 33, 34, 35, 36, 37, 38
KEY_TO_HOLD, KEY_TO_DECAY = 39, 40
INSTRUMENT, KEY_RANGE, VEL_RANGE = 41, 43, 44
STARTLOOP_COARSE = 45
KEYNUM, VELOCITY, ATTENUATION = 46, 47, 48
ENDLOOP_COARSE = 50
COARSE_TUNE, FINE_TUNE, SAMPLE_ID, SAMPLE_MODES = 51, 52, 53, 54
SCALE_TUNING, EXCLUSIVE, ROOT_KEY = 56, 57, 58

DEFAULTS = {
    FILTER_FC: 13500,
    21: -12000,
    23: -12000,
    25: -12000,
    26: -12000,
    27: -12000,
    28: -12000,
    30: -12000,
    DELAY_VOL: -12000,
    ATTACK_VOL: -12000,
    HOLD_VOL: -12000,
    DECAY_VOL: -12000,
    RELEASE_VOL: -12000,
    KEYNUM: -1,
    VELOCITY: -1,
    SCALE_TUNING: 100,
    ROOT_KEY: -1,
}
# Generators a preset zone may not set (SF2.01 8.1.3): sample addresses and per-sample settings.
INSTRUMENT_ONLY = {0, 1, 2, 3, 4, 12, 45, 50, KEYNUM, VELOCITY, SAMPLE_MODES, EXCLUSIVE, ROOT_KEY}
RANGE_GENS = {KEY_RANGE, VEL_RANGE}
UNSIGNED_GENS = {SAMPLE_ID, INSTRUMENT, SAMPLE_MODES}

ATTENUATION_SCALE = 0.4
MAX_RELEASE_S = 8.0
MAX_NOTE_S = 30.0
CUT_FADE_S = 0.005
FLOOR_DB = -100.0


@dataclass(frozen=True)
class SampleHeader:
    name: str
    start: int
    end: int
    loop_start: int
    loop_end: int
    rate: int
    root: int
    correction: int  # cents
    kind: int


@dataclass(frozen=True)
class Region:
    """One zone that sounds for a (preset, key, velocity): its resolved generators."""

    gens: tuple[tuple[int, int], ...]  # (generator, value), instrument + preset, ranges dropped
    sample: SampleHeader

    def get(self, g: int) -> int:
        for k, v in self.gens:
            if k == g:
                return v
        return DEFAULTS.get(g, 0)


def _chunks(data: bytes, start: int, end: int):
    i = start
    while i + 8 <= end:
        cid = data[i : i + 4]
        size = struct.unpack("<I", data[i + 4 : i + 8])[0]
        yield cid, i + 8, size
        i += 8 + size + (size & 1)


def _name(b: bytes) -> str:
    return b.split(b"\0", 1)[0].decode("latin-1", "replace").strip()


def _gen_value(oper: int, raw: bytes) -> int | tuple[int, int]:
    if oper in RANGE_GENS:
        return (raw[0], raw[1])
    if oper in UNSIGNED_GENS:
        return struct.unpack("<H", raw)[0]
    return struct.unpack("<h", raw)[0]


class SoundFont:
    """A SoundFont 2 file: presets, instruments, sample headers, and its 16-bit sample data
    (memory-mapped, read on demand)."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        data = self.path.read_bytes()
        if data[:4] != b"RIFF" or data[8:12] != b"sfbk":
            raise ValueError(f"{path}: not a SoundFont 2 file")
        smpl_off = smpl_len = None
        pdta: dict[bytes, bytes] = {}
        self.info: dict[str, str] = {}
        for cid, off, size in _chunks(data, 12, len(data)):
            if cid != b"LIST":
                continue
            kind = data[off : off + 4]
            for sub, soff, ssize in _chunks(data, off + 4, off + size):
                if kind == b"sdta" and sub == b"smpl":
                    smpl_off, smpl_len = soff, ssize
                elif kind == b"pdta":
                    pdta[sub] = data[soff : soff + ssize]
                elif kind == b"INFO" and sub in (b"INAM", b"ICOP", b"IENG", b"ICMT"):
                    self.info[sub.decode()] = _name(data[soff : soff + ssize])
        if smpl_off is None:
            raise ValueError(f"{path}: no sample data")
        self.samples = np.memmap(
            self.path, dtype="<i2", mode="r", offset=smpl_off, shape=(smpl_len // 2,)
        )

        def records(tag: bytes, size: int):
            raw = pdta[tag]
            return [raw[i : i + size] for i in range(0, len(raw) - size + 1, size)]

        phdr = [(_name(r[:20]), *struct.unpack("<HHH", r[20:26])) for r in records(b"phdr", 38)]
        pbag = [struct.unpack("<HH", r) for r in records(b"pbag", 4)]
        pgen = [(struct.unpack("<H", r[:2])[0], r[2:4]) for r in records(b"pgen", 4)]
        inst = [(_name(r[:20]), struct.unpack("<H", r[20:22])[0]) for r in records(b"inst", 22)]
        ibag = [struct.unpack("<HH", r) for r in records(b"ibag", 4)]
        igen = [(struct.unpack("<H", r[:2])[0], r[2:4]) for r in records(b"igen", 4)]
        self.headers = [
            SampleHeader(
                _name(r[:20]),
                *struct.unpack("<IIIII", r[20:40]),
                r[40],
                struct.unpack("<b", r[41:42])[0],
                struct.unpack("<H", r[44:46])[0],
            )
            for r in records(b"shdr", 46)
        ]

        def zones(bags, gens, first: int, last: int) -> list[dict]:
            out = []
            for b in range(first, last):
                g0, g1 = bags[b][0], bags[b + 1][0]
                out.append({op: _gen_value(op, raw) for op, raw in gens[g0:g1]})
            return out

        self.instruments: list[tuple[str, list[dict]]] = []
        for k in range(len(inst) - 1):  # the last record is the terminal "EOI"
            self.instruments.append((inst[k][0], zones(ibag, igen, inst[k][1], inst[k + 1][1])))
        self.presets: dict[tuple[int, int], tuple[str, list[dict]]] = {}
        for k in range(len(phdr) - 1):  # the last record is the terminal "EOP"
            name, program, bank, bag0 = phdr[k]
            self.presets[(bank, program)] = (name, zones(pbag, pgen, bag0, phdr[k + 1][3]))

    # ---------------------------------------------------------------------------------- #

    def preset_for(self, bank: int, program: int, drum: bool) -> tuple[int, int]:
        """The (bank, program) actually used for a channel's bank and program."""
        if drum:
            for key in ((128, program), (128, 0)):
                if key in self.presets:
                    return key
            raise KeyError("no drum kit in the SoundFont")
        for key in ((bank, program), (0, program), (0, 0)):
            if key in self.presets:
                return key
        raise KeyError(f"no preset for bank {bank} program {program}")

    @lru_cache(maxsize=65536)  # noqa: B019 - one SoundFont per process, kept for its lifetime
    def regions(self, bank: int, program: int, key: int, vel: int) -> tuple[Region, ...]:
        _name_, pzones = self.presets[(bank, program)]
        pglobal = pzones[0] if pzones and INSTRUMENT not in pzones[0] else {}
        out = []
        for pz in pzones:
            if INSTRUMENT not in pz or not _in_range(pz, key, vel, pglobal):
                continue
            _iname, izones = self.instruments[pz[INSTRUMENT]]
            iglobal = izones[0] if izones and SAMPLE_ID not in izones[0] else {}
            for iz in izones:
                if SAMPLE_ID not in iz or not _in_range(iz, key, vel, iglobal):
                    continue
                gens = {**{k: v for k, v in iglobal.items() if k not in RANGE_GENS}}
                gens.update({k: v for k, v in iz.items() if k not in RANGE_GENS})
                padd = {**{k: v for k, v in pglobal.items() if k not in RANGE_GENS}}
                padd.update({k: v for k, v in pz.items() if k not in RANGE_GENS})
                for k, v in padd.items():
                    if k in INSTRUMENT_ONLY or k in (INSTRUMENT, SAMPLE_ID):
                        continue
                    gens[k] = gens.get(k, DEFAULTS.get(k, 0)) + v
                sh = self.headers[gens[SAMPLE_ID]]
                if sh.kind & 0x8000:  # ROM sample: not in this file
                    continue
                out.append(Region(tuple(sorted(gens.items())), sh))
        return tuple(out)


def _in_range(zone: dict, key: int, vel: int, glob: dict) -> bool:
    klo, khi = zone.get(KEY_RANGE, glob.get(KEY_RANGE, (0, 127)))
    vlo, vhi = zone.get(VEL_RANGE, glob.get(VEL_RANGE, (0, 127)))
    return klo <= key <= khi and vlo <= vel <= vhi


def _tc_seconds(tc: int) -> float:
    return 0.0 if tc <= -12000 else 2.0 ** (tc / 1200.0)


@dataclass(frozen=True)
class Voice:
    """One note to render: times in output samples (fractional), relative to the buffer."""

    t_on: float
    t_off: float  # key release (or pedal release), output samples
    key: int
    velocity: int
    bank: int
    program: int
    drum: bool
    gain: float  # channel volume x expression (linear)
    pan: float  # -1 (left) .. 1 (right), the channel's
    channel: int = 0
    t_cut: float | None = None  # an exclusive-class cut, output samples


def _lowpass(fc_hz: float, q_cb: int, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """RBJ cookbook low-pass; Q from the SoundFont's resonance in cB above DC gain."""
    q = max(0.5, math.sqrt(0.5) * 10 ** (max(0.0, q_cb / 10.0) / 20.0))
    w0 = 2 * math.pi * min(fc_hz, 0.45 * sr) / sr
    alpha = math.sin(w0) / (2 * q)
    cosw = math.cos(w0)
    b = np.array([(1 - cosw) / 2, 1 - cosw, (1 - cosw) / 2])
    a = np.array([1 + alpha, -2 * cosw, 1 - alpha])
    return b / a[0], a / a[0]


def envelope(
    n: int, sr: int, region: Region, key: int, rel_at: float | None, cut_at: float | None
) -> np.ndarray:
    """Volume envelope (linear amplitude) for n output samples from the note's start.

    rel_at: samples after the start where the key is released (None: never within n)."""
    delay = _tc_seconds(region.get(DELAY_VOL)) * sr
    attack = _tc_seconds(region.get(ATTACK_VOL)) * sr
    hold = _tc_seconds(region.get(HOLD_VOL) + (60 - key) * region.get(KEY_TO_HOLD)) * sr
    decay = _tc_seconds(region.get(DECAY_VOL) + (60 - key) * region.get(KEY_TO_DECAY)) * sr
    release = min(_tc_seconds(region.get(RELEASE_VOL)), MAX_RELEASE_S) * sr
    sus_db = -min(max(region.get(SUSTAIN_VOL), 0), 1000) / 10.0
    t = np.arange(n, dtype=np.float64)
    db = np.full(n, sus_db)
    # Attack: linear in amplitude from 0 to 1 (expressed in dB below).
    amp = np.ones(n)
    a_end = delay + attack
    amp[t < delay] = 0.0
    if attack > 0:
        m = (t >= delay) & (t < a_end)
        amp[m] = (t[m] - delay) / attack
    h_end = a_end + hold
    db[t < h_end] = 0.0
    m = t >= h_end
    if decay > 0:
        db[m] = np.maximum(sus_db, -100.0 * (t[m] - h_end) / decay)
    env = amp * 10 ** (db / 20.0)
    for at, length in ((rel_at, release), (cut_at, CUT_FADE_S * sr)):
        if at is None or at >= n:
            continue
        k = max(0, int(math.ceil(at)))
        level = float(env[k]) if k < n else 0.0
        if level <= 0:
            env[k:] = 0.0
            continue
        start_db = 20 * math.log10(level)
        if length <= 0:
            env[k:] = 0.0
            continue
        fall = start_db - 100.0 * (t[k:] - at) / length
        env[k:] = np.where(fall > FLOOR_DB, 10 ** (fall / 20.0), 0.0)
    return env


def voice_length(sr: int, region: Region, v: Voice) -> int:
    """Output samples a voice may sound for, from its start."""
    mode = region.get(SAMPLE_MODES) & 3
    rel = min(_tc_seconds(region.get(RELEASE_VOL)), MAX_RELEASE_S)
    held = max(0.0, v.t_off - v.t_on) + rel * sr
    if v.t_cut is not None:
        held = min(held, v.t_cut - v.t_on + CUT_FADE_S * sr)
    if mode in (1, 3):
        return int(min(held, MAX_NOTE_S * sr)) + 2
    start, end = _addresses(region)[:2]
    ratio = _ratio(region, v.key, sr)
    length = (end - start) / ratio
    return int(min(held, length, MAX_NOTE_S * sr)) + 2


def _addresses(r: Region) -> tuple[int, int, int, int]:
    sh = r.sample
    start = sh.start + r.get(START_OFS) + 32768 * r.get(START_COARSE)
    end = sh.end + r.get(END_OFS) + 32768 * r.get(END_COARSE)
    ls = sh.loop_start + r.get(STARTLOOP_OFS) + 32768 * r.get(STARTLOOP_COARSE)
    le = sh.loop_end + r.get(ENDLOOP_OFS) + 32768 * r.get(ENDLOOP_COARSE)
    return start, end, ls, le


def _ratio(r: Region, key: int, sr: int) -> float:
    root = r.get(ROOT_KEY)
    if root < 0:
        root = r.sample.root
    if r.get(KEYNUM) >= 0:
        key = r.get(KEYNUM)
    cents = (key - root) * r.get(SCALE_TUNING) + 100 * r.get(COARSE_TUNE) + r.get(FINE_TUNE)
    cents += r.sample.correction
    return 2.0 ** (cents / 1200.0) * r.sample.rate / sr


def render_voice(sf: SoundFont, v: Voice, sr: int, out: np.ndarray) -> int:
    """Add one note into `out` (shape (n, 2)). Returns the number of regions rendered."""
    bank, program = sf.preset_for(v.bank, v.program, v.drum)
    vel = int(min(127, max(1, v.velocity)))
    regions = sf.regions(bank, program, v.key, vel)
    n_out = out.shape[0]
    k0 = int(math.ceil(v.t_on))
    if k0 >= n_out:
        return 0
    for r in regions:
        n = voice_length(sr, r, v)
        if n <= 2:
            continue
        k_end = min(n_out, k0 + n)
        if k_end <= max(k0, 0):
            continue
        ks = np.arange(k0, k_end, dtype=np.float64)
        ratio = _ratio(r, v.key, sr)
        start, end, ls, le = _addresses(r)
        pos = (ks - v.t_on) * ratio  # position within the sample, from its start address
        mode = r.get(SAMPLE_MODES) & 3
        if mode in (1, 3) and le - ls > 1 and ls >= start:
            lo, span = ls - start, le - ls
            over = pos >= lo + span
            pos[over] = lo + np.mod(pos[over] - lo, span)
            last = le
        else:
            last = end - 1
        idx = np.floor(pos).astype(np.int64) + start
        frac = pos - np.floor(pos)
        valid = idx + 1 <= last
        if mode in (1, 3) and le - ls > 1:
            nxt = np.where(idx + 1 >= le, ls, idx + 1)
            valid = idx < le
        else:
            nxt = idx + 1
        if not np.any(valid):
            continue
        stop = int(np.argmin(valid)) if not valid.all() else len(valid)
        idx, nxt, frac, ks = idx[:stop], nxt[:stop], frac[:stop], ks[:stop]
        s0 = sf.samples[idx].astype(np.float64)
        s1 = sf.samples[nxt].astype(np.float64)
        x = (s0 + (s1 - s0) * frac) / 32768.0
        rel_at = v.t_off - v.t_on
        cut_at = None if v.t_cut is None else v.t_cut - v.t_on
        env = envelope(len(x), sr, r, v.key, rel_at, cut_at)
        fc_cents = r.get(FILTER_FC)
        if fc_cents < 13500:
            fc = 8.176 * 2 ** (fc_cents / 1200.0)
            b, a = _lowpass(fc, r.get(FILTER_Q), sr)
            x = lfilter(b, a, x)
        att_cb = ATTENUATION_SCALE * max(0, r.get(ATTENUATION))
        att_cb += min(960.0, -400.0 * math.log10(vel / 127.0))
        g = v.gain * 10 ** (-att_cb / 200.0)
        p = max(-1.0, min(1.0, r.get(PAN) / 500.0 + v.pan))
        theta = (p + 1.0) * math.pi / 4.0
        y = x * env * g
        lo = int(ks[0]) if len(ks) else k0
        if lo < 0:
            y = y[-lo:]
            lo = 0
        hi = lo + len(y)
        out[lo:hi, 0] += y * math.cos(theta)
        out[lo:hi, 1] += y * math.sin(theta)
    return len(regions)


def exclusive_cuts(sf: SoundFont, voices: list[Voice]) -> list[Voice]:
    """Each voice with t_cut set where a later note of the same exclusive class on the same
    channel starts while it sounds (SF2.01 8.1.3, exclusiveClass)."""
    classes = []
    for v in voices:
        bank, program = sf.preset_for(v.bank, v.program, v.drum)
        regs = sf.regions(bank, program, v.key, int(min(127, max(1, v.velocity))))
        cls = {r.get(EXCLUSIVE) for r in regs} - {0}
        classes.append(cls)
    out = list(voices)
    order = sorted(range(len(voices)), key=lambda i: voices[i].t_on)
    last: dict[tuple[int, int], list[int]] = {}
    for i in order:
        v = voices[i]
        for c in classes[i]:
            for j in last.get((v.channel, c), []):
                if voices[j].t_on < v.t_on and (out[j].t_cut is None or v.t_on < out[j].t_cut):
                    out[j] = replace(out[j], t_cut=v.t_on)
            last[(v.channel, c)] = [i]
    return out
