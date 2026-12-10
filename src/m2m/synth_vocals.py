"""Vocal proxy (Track E): synthetic sung lines with exact onsets.

No dataset available to this project has vocal note onsets as ground truth (Tier A's
vocals stem is silent, Tier B is drums plus a synthetic backing), so the brief's question
"does refinement meet the 5 ms spread target for vocals?" gets a synthetic proxy here. It
is a proxy: it shows how detectors and refinement behave on slow, voiced attacks and on
pitch changes without a new attack, not how they behave on real singers.

The voice is source-filter: a band-limited pulse train (harmonic k at 1/k^1.2, harmonics
below 5 kHz) with small random f0 jitter and delayed vibrato (5.5 Hz, +-35 cents, fading in
after 150 ms), through three parallel formant resonators per vowel, plus breath noise.
Two phrasings, one per case:

- detached: every note starts from silence with an attack of 25 to 80 ms; a third of the
  notes start with a 10 ms consonant noise burst. Truth: the note's first sample.
- legato: phrases of 3 to 6 notes; inside a phrase the level is held (a 15% dip at each
  change) and the pitch glides to the next note in 40 ms. Truth: the start of the glide.
  A phrase's first note is attacked like a detached one.

Each case has two variants in the Tier A layout: `vox` (the voice alone is the mix and
its own stem) and `mix` (plus tier_b_egmd's bass, lead and pad backing at -3 to +3 dB).

0.2.0 (track V, sub-task truth) adds a second set, `vocal_syllables`, built by
`build_syllables` and written to its own directory, so vocal_proxy's items and files are
unchanged (its six cases render byte for byte as at 0.1.0: their code and seeds are
untouched; only index.json's version string reads 0.2.0 when it is rebuilt).

`vocal_syllables` sings syllables: a consonant (or none) and a vowel per note, in phrases
with breaths, and in variants with a room and a backing. The voice is built from parts
whose start is a parameter, so every landmark is a sample index chosen before synthesis
(exact by construction, `render_syllable_case`):

- the glottal source is a train of Rosenberg flow-derivative pulses, one per cycle, each
  ending in an abrupt closure (the glottal closure instant, GCI) at an integer sample. A
  pulse is emitted only where the voicing gate is open, so a voiced stretch starts with
  the first emitted GCI; that pulse's open phase begins OQ * T0 earlier (its opening,
  `glottal_open`). The first pulses' amplitudes are recorded, so a truth defined as "the
  first cycle above x % of the note's level" can be computed too;
- the oral tract is a cascade of five Klatt resonators whose formants move between
  keyframes (raised-cosine interpolation, updated every 32 samples); the nasal murmur and
  the voice bar of a prevoiced stop are separate fixed filters fed by the pulses whose GCI
  falls in their interval. At a nasal or voiced-stop release the pulses switch to the oral
  tract, so the vowel's first cycle is the first GCI at or after the release;
- bursts, frication and breaths are noise filtered by causal filters and then multiplied by
  an envelope that is zero before its start sample, so they begin exactly there;
- aspiration (/h/, the VOT of unvoiced stops, breathy onsets) is noise fed through the oral
  tract from its start sample (causal filters: nothing sounds before it);
- a legato note's pitch moves between the two notes' pitches along a raised cosine in cents
  whose start, midpoint and end are parameters; vibrato and jitter ride on top;
- the room is a convolution with an impulse response whose direct path is h[0] = 1 and
  which is zero before it (causal), so the direct sound of every landmark arrives at the
  same sample; only reflections and the decay of earlier notes are added after it.

Everything is numpy and scipy, seeded: the set rebuilds byte for byte. It is a proxy: real
voices differ (formant tuning, irregular onsets, coarticulation), which is why the labeller
is measured on real singing as well (docs/tracks/V/truth.md).

Usage: python -m m2m.synth_vocals [--out shared/datasets/vocal_proxy]
       python -m m2m.synth_vocals --set syllables [--out shared/datasets/vocal_syllables]
"""

from __future__ import annotations

import argparse
import shutil
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.signal import lfilter

from m2m import audio as audio_io
from m2m import tier_b_egmd as tb
from m2m.jsonio import sha256_file, write_json
from m2m.paths import datasets_dir
from m2m.synth import items_sha256
from m2m.validate import validate

GENERATOR_VERSION = "0.2.0"
SR = 44100
VOWELS = {  # (F1, F2, F3) Hz, bandwidths 80/100/150 Hz
    "a": (800, 1150, 2900),
    "e": (450, 2000, 2650),
    "i": (300, 2300, 3000),
    "o": (450, 800, 2830),
    "u": (325, 700, 2530),
}
# case, phrasing, bpm, lowest MIDI pitch, seed
CASES = (
    ("vox_detached_84", "detached", "84", 55, 1),
    ("vox_detached_120", "detached", "120", 60, 2),
    ("vox_detached_150", "detached", "150", 57, 3),
    ("vox_legato_96", "legato", "96", 57, 4),
    ("vox_legato_120", "legato", "120", 60, 5),
    ("vox_legato_132", "legato", "132", 55, 6),
)
SCALE_STEPS = (0, 2, 4, 5, 7, 9, 11, 12, 14, 16)


def _formants(src: np.ndarray, vowel: str) -> np.ndarray:
    out = np.zeros_like(src)
    for f, bw, g in zip(VOWELS[vowel], (80, 100, 150), (1.0, 0.5, 0.25), strict=True):
        r = np.exp(-np.pi * bw / SR)
        a = [1.0, -2 * r * np.cos(2 * np.pi * f / SR), r * r]
        out += g * lfilter([1 - r], a, src)
    return out


def _voice(f0: np.ndarray, amp: np.ndarray, vowel: str, rng) -> np.ndarray:
    """f0, amp: per-sample trajectories of one phrase (or one detached note)."""
    n = len(f0)
    t = np.arange(n) / SR
    vib_depth = np.clip((t - 0.15) / 0.2, 0, 1) * (2 ** (35 / 1200) - 1)
    jitter = np.cumsum(rng.normal(0, 1, n)) * 2e-5
    jitter -= np.linspace(jitter[0], jitter[-1], n)
    f = f0 * (1 + vib_depth * np.sin(2 * np.pi * 5.5 * t + rng.uniform(0, 6.3)) + jitter)
    phase = 2 * np.pi * np.cumsum(f) / SR
    src = np.zeros(n)
    for k in range(1, 40):
        mask = k * f < 5000
        if not mask.any():
            break
        src += mask * np.sin(k * phase) / k**1.2
    voiced = _formants(src * amp, vowel)
    breath = _formants(rng.normal(0, 1, n) * amp, vowel) * 0.02
    return voiced + breath


def _attack(n: int, a: int, release: int) -> np.ndarray:
    env = np.ones(n)
    a = min(a, n)
    env[:a] = (np.arange(a) / max(1, a)) ** 1.5
    r = min(release, n - a)
    if r > 0:
        env[n - r :] *= np.linspace(1, 0, r)
    return env


def melody(rng, n_beats: int, phrasing: str, base: int) -> list[list[tuple]]:
    """Phrases of (start beat, length in beats, pitch)."""
    phrases, b, deg = [], Fraction(1), 3
    while b < n_beats - 3:
        k = int(rng.integers(3, 7)) if phrasing == "legato" else 1
        notes = []
        for _ in range(k):
            length = Fraction(int(rng.integers(1, 4)), 2)
            if b + length > n_beats - 1:
                break
            deg = int(np.clip(deg + rng.integers(-2, 3), 0, len(SCALE_STEPS) - 1))
            notes.append((b, length, base + SCALE_STEPS[deg]))
            b += length
        if notes:
            phrases.append(notes)
        b += Fraction(int(rng.integers(1, 3)), 2)  # rest
    return phrases


def render_case(phrasing: str, bpm: Fraction, base: int, seed: int, n_beats: int, lead_in: int):
    rng = np.random.default_rng(seed)
    spb = 60 * Fraction(SR) / bpm
    length = lead_in + round(n_beats * spb) + SR
    x = np.zeros(length)
    events = []
    vowels = sorted(VOWELS)
    for phrase in melody(rng, n_beats, phrasing, base):
        starts = [lead_in + round(b * spb) for b, _l, _p in phrase]
        end = lead_in + round((phrase[-1][0] + phrase[-1][1]) * spb)
        if phrasing == "detached":
            (_b, ln, p), s = phrase[0], starts[0]
            dur = round(ln * spb * Fraction(8, 10))
            n = dur
            f0 = np.full(n, tb._midi_hz(p))
            a = int(rng.uniform(0.025, 0.080) * SR)
            amp = _attack(n, a, int(0.05 * SR)) * rng.uniform(0.6, 1.0)
            y = _voice(f0, amp, str(rng.choice(vowels)), rng)
            if rng.random() < 1 / 3:  # consonant burst, then the vowel
                burst = rng.normal(0, 1, int(0.010 * SR)) * np.linspace(1, 0, int(0.010 * SR))
                y = np.concatenate([burst * 0.3, y[: n - len(burst)]])
            x[s : s + n] += y[: length - s]
            events.append(
                {
                    "sample": s,
                    "stem": "vocals",
                    "class": "vocal_note",
                    "pitch": p,
                    "strength": float(amp.max()),
                    "duration": dur,
                }
            )
            continue
        s0 = starts[0]
        n = end - s0 - round(spb * Fraction(1, 10))
        f0 = np.zeros(n)
        amp = np.ones(n)
        glide = int(0.040 * SR)
        for i, ((_b, _ln, p), s) in enumerate(zip(phrase, starts, strict=True)):
            k0 = s - s0
            k1 = (starts[i + 1] - s0) if i + 1 < len(phrase) else n
            f0[k0:k1] = tb._midi_hz(p)
            if i > 0:
                prev = tb._midi_hz(phrase[i - 1][2])
                g = min(glide, k1 - k0)
                f0[k0 : k0 + g] = prev * (tb._midi_hz(p) / prev) ** (np.arange(g) / g)
                amp[k0 : k0 + g] *= 1 - 0.15 * np.sin(np.pi * np.arange(g) / g)
        a = int(rng.uniform(0.040, 0.080) * SR)
        amp *= _attack(n, a, int(0.06 * SR)) * rng.uniform(0.6, 1.0)
        y = _voice(f0, amp, str(rng.choice(vowels)), rng)
        x[s0 : s0 + n] += y[: length - s0]
        for i, ((_b, _ln, p), s) in enumerate(zip(phrase, starts, strict=True)):
            nxt = starts[i + 1] if i + 1 < len(phrase) else s0 + n
            events.append(
                {
                    "sample": s,
                    "stem": "vocals",
                    "class": "vocal_note",
                    "pitch": p,
                    "strength": 0.8,
                    "duration": int(nxt - s),
                }
            )
    return x, events, length


def build(out: Path, log=print) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    items, cases = [], {}
    n_beats, lead_in = 48, round(0.8 * SR)
    for case, phrasing, bpm_s, base, seed in CASES:
        bpm = Fraction(bpm_s)
        spb = 60 * Fraction(SR) / bpm
        voice, vox_events, length = render_case(phrasing, bpm, base, seed, n_beats, lead_in)
        voice *= 0.5 / (np.abs(voice).max() or 1.0)
        tempo_map = {
            "kind": "piecewise_constant",
            "anchors": [
                {"beat": [0, 0, 1], "sample": lead_in, "display_bpm": f"{float(bpm):.3f}"},
                {"beat": [n_beats, 0, 1], "sample": lead_in + round(n_beats * spb)},
            ],
            "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
            "confidence": 1.0,
            "warnings": [],
        }
        rng = np.random.default_rng(seed + 100)
        for variant in ("vox", "mix"):
            d = out / case / variant
            if d.exists():
                shutil.rmtree(d)
            (d / "stems").mkdir(parents=True)
            stems = {"vocals": voice}
            events = list(vox_events)
            meta = {"phrasing": phrasing, "bpm": float(bpm), "variant": variant}
            if variant == "mix":
                back, notes = tb.backing(
                    bpm, n_beats, length, SR, seed=int(rng.integers(1 << 30)), origin=lead_in
                )
                gain_db = float(rng.uniform(-3.0, 3.0))
                v_rms = float(np.sqrt(np.mean(voice**2)))
                b_rms = float(np.sqrt(np.mean((back["bass"] + back["other"]) ** 2))) or 1.0
                g = v_rms / b_rms * 10 ** (gain_db / 20)
                for name, sig in back.items():
                    stems[name] = sig * g
                for _beat, s, stem, cls, pitch, dur, vel in notes:
                    events.append(
                        {
                            "sample": s,
                            "stem": stem,
                            "class": cls,
                            "pitch": pitch,
                            "strength": vel,
                            "duration": dur,
                        }
                    )
                meta["backing_gain_db"] = gain_db
            mix = sum(stems.values())
            scale = min(1.0, 10 ** (-1 / 20) / (np.abs(mix).max() or 1.0))
            for name, sig in stems.items():
                audio_io.write_flac16(d / "stems" / f"{name}.flac", sig[:, None] * scale, SR)
            audio_io.write_flac16(d / "mix.flac", mix[:, None] * scale, SR)
            pcm, _ = audio_io.read_pcm16(d / "mix.flac")
            truth = tb.truth_chart(
                events,
                tempo_map,
                pcm,
                SR,
                f"Vocal proxy {case} ({variant}).",
                "synth",
                tb.SYNTH_MODEL,
            )
            truth["audio"]["source"]["sha256"] = sha256_file(d / "mix.flac")
            errors = validate(truth, strict=True, snap_tolerance_ms=tb.TAU_MS)
            if errors:
                raise AssertionError(f"truth for {case}/{variant} does not validate: {errors[:3]}")
            write_json(d / "truth.chart.json", truth)
            write_json(
                d / "case.json",
                {
                    **meta,
                    "n_events": len(events),
                    "files": {
                        p.relative_to(d).as_posix(): sha256_file(p)
                        for p in sorted(d.rglob("*"))
                        if p.is_file() and p.name != "case.json"
                    },
                },
            )
            items.append(
                {
                    "id": f"{case}/{variant}",
                    "case": case,
                    "variant": variant,
                    "file": f"{case}/{variant}/mix.flac",
                    "truth": f"{case}/{variant}/truth.chart.json",
                    "kind": f"vocal_{phrasing}_{variant}",
                    "soft": True,
                }
            )
        cases[case] = {"phrasing": phrasing, "bpm": float(bpm), "n_vocal_notes": len(vox_events)}
        log(f"  {case}: {len(vox_events)} vocal notes")
    index = {
        "dataset": f"vocal_proxy@{GENERATOR_VERSION}",
        "tier": "A",
        "generator_version": GENERATOR_VERSION,
        "cases": cases,
        "items": items,
        "items_sha256": items_sha256(i["id"] for i in items),
    }
    write_json(out / "index.json", index)
    return index


# ===================================================================================== #
# 0.2.0: syllables (consonant + vowel), breaths, room (track V, sub-task truth)
# ===================================================================================== #

SYL_DATASET = "vocal_syllables"
SYL_SOURCE = "truth.synth_vocal"
SYL_SOURCE_LOOSE = "truth.synth_vocal_loose"  # no rise through the level, no pitch move
BLOCK = 32  # samples between formant updates (0.73 ms)
# F1-F3: Peterson and Barney (1952), averages of men; F4, F5 fixed. Scaled per voice type.
SYL_VOWELS = {
    "a": (730.0, 1090.0, 2440.0, 3400.0, 4300.0),
    "e": (530.0, 1840.0, 2480.0, 3400.0, 4300.0),
    "i": (270.0, 2290.0, 3010.0, 3600.0, 4300.0),
    "o": (570.0, 840.0, 2410.0, 3400.0, 4300.0),
    "u": (300.0, 870.0, 2240.0, 3400.0, 4300.0),
}
SYL_BW = (70.0, 90.0, 120.0, 150.0, 200.0)
VOICE_TYPES = {  # MIDI range of the melody, formant scale, open quotient range
    "low": {"midi": (45, 64), "fscale": 1.0, "oq": (0.45, 0.6)},
    "high": {"midi": (57, 81), "fscale": 1.15, "oq": (0.55, 0.7)},
}
# kind: none (vowel), stop_u (unvoiced stop), fric, asp (/h/), nasal, approx, stop_v.
SYL_CONSONANTS = {
    "": {"kind": "none"},
    "p": {"kind": "stop_u", "band": (400.0, 3000.0), "vot_ms": (10.0, 70.0)},
    "t": {"kind": "stop_u", "band": (3000.0, 9000.0), "vot_ms": (15.0, 80.0)},
    "k": {"kind": "stop_u", "band": (1200.0, 3500.0), "vot_ms": (20.0, 90.0)},
    "s": {"kind": "fric", "band": (4000.0, 11000.0), "dur_ms": (70.0, 160.0), "db": (-10, 0)},
    "sh": {"kind": "fric", "band": (2000.0, 7000.0), "dur_ms": (70.0, 160.0), "db": (-4, 4)},
    "f": {"kind": "fric", "band": (1000.0, 12000.0), "dur_ms": (60.0, 140.0), "db": (-24, -14)},
    "h": {"kind": "asp", "dur_ms": (40.0, 120.0), "db": (-24, -12)},
    "m": {"kind": "nasal", "zero_hz": 1000.0, "f2": 1000.0, "dur_ms": (50.0, 120.0)},
    "n": {"kind": "nasal", "zero_hz": 1700.0, "f2": 1700.0, "dur_ms": (50.0, 120.0)},
    "l": {"kind": "approx", "locus": (360.0, 1100.0, 2700.0, 3400.0, 4300.0)},
    "w": {"kind": "approx", "locus": (300.0, 700.0, 2300.0, 3300.0, 4300.0)},
    "j": {"kind": "approx", "locus": (280.0, 2250.0, 3000.0, 3600.0, 4300.0)},
    "b": {"kind": "stop_v", "band": (300.0, 3000.0), "f2": 900.0},
    "d": {"kind": "stop_v", "band": (2500.0, 8000.0), "f2": 1700.0},
}
CONTEXT_OF_KIND = {
    "none": "vowel",
    "stop_u": "unvoiced_stop",
    "fric": "fricative",
    "asp": "fricative",
    "nasal": "nasal",
    "approx": "approximant",
    "stop_v": "voiced_stop",
}
# Phrase-initial and phrase-internal consonant draws (weights).
INITIAL_CONS = {
    "": 4,
    "p": 1,
    "t": 1,
    "k": 1,
    "s": 1,
    "sh": 1,
    "f": 1,
    "h": 1,
    "m": 1,
    "n": 1,
    "l": 1,
    "w": 1,
    "j": 1,
    "b": 1,
    "d": 1,
}
INTERNAL_CONS = {
    "": 6,
    "p": 1,
    "t": 1,
    "k": 1,
    "s": 1,
    "sh": 1,
    "f": 1,
    "h": 1,
    "m": 1.5,
    "n": 1.5,
    "l": 1.5,
    "w": 1,
    "j": 1,
    "b": 1,
    "d": 1,
}
# case, voice type, bpm, seed: vocal_syllables' cases.
SYL_CASES = (
    ("syl_low_84", "low", "84", 11),
    ("syl_low_100", "low", "100", 12),
    ("syl_low_116", "low", "116", 13),
    ("syl_low_132", "low", "132", 14),
    ("syl_low_92", "low", "92", 15),
    ("syl_low_124", "low", "124", 16),
    ("syl_high_88", "high", "88", 21),
    ("syl_high_104", "high", "104", 22),
    ("syl_high_120", "high", "120", 23),
    ("syl_high_136", "high", "136", 24),
    ("syl_high_96", "high", "96", 25),
    ("syl_high_112", "high", "112", 26),
)
# Recording conditions of the variants: noise floor (dB re the voice's RMS) and room.
SYL_VARIANTS = {
    "dry": {"noise_db": -60.0, "room": None},
    "room": {"noise_db": -50.0, "room": {"rt60": (0.3, 0.9), "drr_db": (4.0, 12.0)}},
}


def _rc(u: np.ndarray) -> np.ndarray:
    """Raised cosine from 0 (u <= 0) to 1 (u >= 1)."""
    return 0.5 - 0.5 * np.cos(np.pi * np.clip(u, 0.0, 1.0))


def _ms(rng, lo_hi) -> int:
    return int(round(rng.uniform(*lo_hi) * SR / 1000.0))


def _db(rng, lo_hi) -> float:
    return float(10 ** (rng.uniform(*lo_hi) / 20))


def _sos_band(lo: float, hi: float):
    from scipy.signal import butter

    hi = min(hi, 0.45 * SR)
    return butter(2, [lo, hi], btype="bandpass", fs=SR, output="sos")


def _filtered_noise(rng, n: int, lo: float, hi: float) -> np.ndarray:
    from scipy.signal import sosfilt

    y = sosfilt(_sos_band(lo, hi), rng.normal(0.0, 1.0, n))
    return y / (np.sqrt(np.mean(y * y)) or 1.0)


def _res_coefs(f: float, bw: float) -> tuple[float, float, float]:
    """Klatt resonator y[n] = A x[n] + B y[n-1] + C y[n-2], unit gain at 0 Hz."""
    r = np.exp(-np.pi * bw / SR)
    b = 2 * r * np.cos(2 * np.pi * f / SR)
    c = -r * r
    return 1.0 - b - c, b, c


def _cascade(x: np.ndarray, fmt: np.ndarray, bws=SYL_BW) -> np.ndarray:
    """Oral tract: five resonators in series; fmt[block, 5] formants, updated every BLOCK
    samples, filter states carried across blocks (causal)."""
    y = x.copy()
    nb = fmt.shape[0]
    for j in range(fmt.shape[1]):
        zi = np.zeros(2)
        out = np.empty_like(y)
        for b in range(nb):
            s, e = b * BLOCK, min(len(y), (b + 1) * BLOCK)
            if s >= e:
                break
            a0, b1, c1 = _res_coefs(float(fmt[b, j]), bws[j])
            out[s:e], zi = lfilter([a0], [1.0, -b1, -c1], y[s:e], zi=zi)
        y = out
    return y


def _fixed_filter(x: np.ndarray, poles, zeros=()) -> np.ndarray:
    """Cascade of fixed resonators (f, bw) and antiresonators (f, bw), causal."""
    y = x
    for f, bw in poles:
        a0, b1, c1 = _res_coefs(f, bw)
        y = lfilter([a0], [1.0, -b1, -c1], y)
    for f, bw in zeros:
        a0, b1, c1 = _res_coefs(f, bw)
        y = lfilter([1.0 / a0, -b1 / a0, -c1 / a0], [1.0], y)
    return y


def room_ir(rng, rt60: float, drr_db: float) -> np.ndarray:
    """Causal room impulse response: direct path h[0] = 1, then early reflections (2 to 25
    ms) and an exponentially decaying noise tail (from 3 to 12 ms), scaled so that the
    direct-to-reverberant energy ratio is drr_db."""
    n = int(rt60 * SR * 1.1)
    t = np.arange(n) / SR
    tail = rng.normal(0.0, 1.0, n) * np.exp(-6.91 * t / rt60)
    tail[: int(rng.uniform(0.003, 0.012) * SR)] = 0.0
    for _ in range(6):
        tail[int(rng.uniform(0.002, 0.025) * SR)] += rng.uniform(-1.0, 1.0)
    tail[0] = 0.0
    tail *= np.sqrt(10 ** (-drr_db / 10) / float(np.sum(tail * tail)))
    tail[0] = 1.0
    return tail


def _keyframe_formants(keys: list[tuple[int, int, tuple, tuple]], n: int) -> np.ndarray:
    """Per-block formants from keyframes (start, end, from, to): before the first key the
    first `from`; inside a key a raised-cosine move; between keys the last `to`."""
    nb = (n + BLOCK - 1) // BLOCK
    centres = np.arange(nb) * BLOCK + BLOCK / 2
    out = np.empty((nb, 5))
    keys = sorted(keys, key=lambda k: k[0])
    out[:] = np.asarray(keys[0][2]) if keys else np.asarray(SYL_VOWELS["a"])
    for s, e, f_from, f_to in keys:
        f_from, f_to = np.asarray(f_from), np.asarray(f_to)
        if e <= s:
            out[centres >= s] = f_to
            continue
        m = centres >= s
        u = _rc((centres[m] - s) / (e - s))[:, None]
        out[m] = f_from * (1 - u) + f_to * u
    return out


def _syllable_plan(rng, voice: str, phrases: list[list[tuple]], spb: Fraction, lead_in: int):
    """Draw every syllable's consonant, vowel and timing parameters. Returns one list of
    syllable dicts per phrase. A syllable's `t_v` is its beat time: the vowel's target
    onset, around which its consonant is placed."""
    vt = VOICE_TYPES[voice]
    out = []
    cons_i, w_i = zip(*INITIAL_CONS.items(), strict=True)
    cons_m, w_m = zip(*INTERNAL_CONS.items(), strict=True)
    p_i = np.asarray(w_i, float) / sum(w_i)
    p_m = np.asarray(w_m, float) / sum(w_m)
    for phrase in phrases:
        sy = []
        for i, (b, length, pitch) in enumerate(phrase):
            c = str(rng.choice(cons_i, p=p_i)) if i == 0 else str(rng.choice(cons_m, p=p_m))
            t_v = lead_in + round(b * spb)
            end = lead_in + round((b + length) * spb)
            sy.append(
                {
                    "cons": c,
                    "kind": SYL_CONSONANTS[c]["kind"],
                    "vowel": str(rng.choice(sorted(SYL_VOWELS))),
                    "pitch": float(pitch),
                    "t_v": int(t_v),
                    "end": int(end),
                    "initial": i == 0,
                }
            )
        out.append(sy)
    for sy in out:
        for i, s in enumerate(sy):
            k = s["kind"]
            room = (s["t_v"] - sy[i - 1]["t_v"]) if i else 10**9
            room = max(0, room - int(0.09 * SR))  # leave the previous vowel 90 ms
            prm: dict = {}
            if k == "none":
                prm["onset"] = (
                    str(rng.choice(["hard", "soft", "breathy"])) if s["initial"] else "legato"
                )
                prm["rise"] = {
                    "hard": _ms(rng, (2, 6)),
                    "soft": _ms(rng, (15, 50)),
                    "breathy": _ms(rng, (20, 60)),
                    "legato": 0,
                }[prm["onset"]]
                prm["a0"] = {
                    "hard": rng.uniform(0.3, 0.8),
                    "soft": rng.uniform(0.03, 0.2),
                    "breathy": rng.uniform(0.03, 0.15),
                    "legato": 1.0,
                }[prm["onset"]]
                if prm["onset"] == "breathy":
                    prm["asp_lead"] = _ms(rng, (20, 80))
                    prm["asp_gain"] = _db(rng, (-26, -14))
                prm["glide"] = _ms(rng, (30, 120))
            elif k == "stop_u":
                prm["vot"] = min(_ms(rng, SYL_CONSONANTS[s["cons"]]["vot_ms"]), room // 2)
                prm["closure"] = min(_ms(rng, (40, 90)), room - prm["vot"])
                prm["burst_tau"] = rng.uniform(0.0015, 0.004)
                prm["burst_gain"] = _db(rng, (-18, -6))
                prm["asp_gain"] = _db(rng, (-26, -14))
                prm["rise"] = _ms(rng, (3, 15))
                prm["a0"] = rng.uniform(0.1, 0.5)
            elif k in ("fric", "asp"):
                prm["dur"] = min(_ms(rng, SYL_CONSONANTS[s["cons"]]["dur_ms"]), room)
                prm["frise"] = min(_ms(rng, (10, 40)), prm["dur"] // 2)
                prm["overlap"] = _ms(rng, (0, 8))
                prm["gain"] = _db(rng, SYL_CONSONANTS[s["cons"]]["db"])
                prm["rise"] = _ms(rng, (5, 25))
                prm["a0"] = rng.uniform(0.05, 0.4)
            elif k == "nasal":
                prm["dur"] = min(_ms(rng, SYL_CONSONANTS[s["cons"]]["dur_ms"]), room)
                prm["trans"] = _ms(rng, (20, 40))
                prm["rise"] = _ms(rng, (5, 20))
                prm["a0"] = rng.uniform(0.1, 0.5)
            elif k == "approx":
                prm["trans"] = _ms(rng, (40, 90))
                prm["hold"] = min(_ms(rng, (20, 60)), max(0, room - prm["trans"] // 2))
                prm["dip"] = _db(rng, (-10, -4))
                prm["rise"] = _ms(rng, (5, 20))
                prm["a0"] = rng.uniform(0.1, 0.5)
            elif k == "stop_v":
                pre = _ms(rng, (0, 80)) if rng.random() < 0.6 else 0
                prm["prevoice"] = min(pre, room // 2)
                prm["vot"] = 0 if prm["prevoice"] else _ms(rng, (0, 20))
                prm["closure"] = min(_ms(rng, (40, 90)), room)
                prm["burst_tau"] = rng.uniform(0.001, 0.003)
                prm["burst_gain"] = _db(rng, (-24, -12))
                prm["trans"] = _ms(rng, (20, 40))
                prm["rise"] = _ms(rng, (3, 15))
                prm["a0"] = rng.uniform(0.1, 0.5)
            prm["glide"] = prm.get("glide", _ms(rng, (30, 120)))
            s["prm"] = prm
    _ = vt
    return out


def _render_phrase(rng, voice: str, sy: list[dict]):
    """Render one phrase of syllables (from `_syllable_plan`). Returns (start sample on the
    case's axis, signal, one landmark dict per syllable, phrase parameters)."""
    vt = VOICE_TYPES[voice]
    fs = vt["fscale"]
    oq = float(rng.uniform(*vt["oq"]))
    breathy_level = float(rng.uniform(0.0, 0.04))
    vowel_f = {v: tuple(f * fs for f in fm) for v, fm in SYL_VOWELS.items()}
    ms = SR / 1000.0

    def cons_start(s):  # where a syllable's consonant (or breathy onset) begins
        k, p = s["kind"], s["prm"]
        return (
            s["t_v"]
            - {
                "none": p.get("asp_lead", 0),
                "stop_u": p.get("vot", 0),
                "fric": p.get("dur", 0),
                "asp": p.get("dur", 0),
                "nasal": p.get("dur", 0),
                "approx": p.get("trans", 0) // 2 + p.get("hold", 0),
                "stop_v": p.get("prevoice", 0),
            }[k]
        )

    p0 = cons_start(sy[0]) - int(30 * ms)
    release = int(rng.uniform(40, 80) * ms)
    n = sy[-1]["end"] + release + int(20 * ms) - p0

    def loc(x):
        return int(x) - p0

    f0_cents = np.zeros(n)  # cents re A4, per sample
    gate = np.zeros(n, bool)  # voicing gate: a pulse is emitted where its GCI is open
    amp = np.zeros(n)  # pulse amplitude
    route = np.zeros(n, np.int8)  # 0 oral tract, 1 nasal murmur, 2 voice bar
    asp = np.zeros(n)  # aspiration level, fed through the oral tract
    direct: list[tuple[int, np.ndarray]] = []  # bursts and frication, after the tract
    fkeys: list[tuple[int, int, tuple, tuple]] = []
    marks: list[dict] = []

    def cents(p):
        return (p - 69.0) * 100.0

    def open_voice(m, at, rise, a0):
        m["_vstart"] = at
        gate[at:] = True
        amp[at:] = a0 + (1 - a0) * _rc(np.arange(n - at) / max(1, rise))

    def close_voice(at, fade_ms):
        fade = int(fade_ms * ms)
        amp[at - fade : at] *= np.linspace(1, 0, fade)
        gate[at:] = False

    prev_vf = None
    for i, s in enumerate(sy):
        k, p = s["kind"], s["prm"]
        tv = loc(s["t_v"])
        vf = vowel_f[s["vowel"]]
        initial = s["initial"]
        m = {
            "cons": s["cons"],
            "kind": k,
            "vowel": s["vowel"],
            "pitch": s["pitch"],
            "initial": initial,
            "t_v": s["t_v"],
            "onset": p.get("onset"),
        }
        # Pitch: held from the phrase start; later notes move to theirs.
        if i == 0:
            f0_cents[:] = cents(s["pitch"])
        else:
            prevc, newc = cents(sy[i - 1]["pitch"]), cents(s["pitch"])
            voiced_move = k in ("none", "nasal", "approx") or (k == "stop_v" and p["prevoice"])
            if voiced_move:
                g = p["glide"]
                mid = {
                    "none": tv,
                    "nasal": tv - p.get("dur", 0) // 2,
                    "approx": tv - p.get("trans", 0) // 2 - p.get("hold", 0) // 2,
                    "stop_v": tv - p.get("prevoice", 0) // 2,
                }[k]
            else:  # voiceless gap: the pitch jumps just before voicing resumes
                g, mid = 2, tv - 1
            a = mid - g // 2
            idx = np.arange(max(0, a), n)
            f0_cents[idx] = prevc + (newc - prevc) * _rc((idx - a) / g)
            if voiced_move:
                # 10 %, 50 % and 90 % of the move (raised cosine: u = 0.2048, 0.5, 0.7952)
                m.update(
                    pitch_start=a + round(0.2048 * g) + p0,
                    pitch_mid=a + g // 2 + p0,
                    pitch_end=a + round(0.7952 * g) + p0,
                    pitch_step_cents=round(newc - prevc, 3),
                )
        # Formant keyframes, voicing, routes and noises, by kind.
        rise, a0 = p.get("rise", 0), p.get("a0", 1.0)
        if k == "none":
            if initial:
                fkeys.append((tv, tv, vf, vf))
                open_voice(m, tv, rise, a0)
                if p["onset"] == "breathy":
                    a = tv - p["asp_lead"]
                    env = np.zeros(n)
                    env[a:tv] = _rc(np.arange(tv - a) / max(1, (tv - a) // 2))
                    env[tv:] = np.maximum(0.0, 1 - np.arange(n - tv) / max(1, 2 * rise))
                    asp += env * p["asp_gain"]
                    m["_sound"] = a
            else:
                g = p["glide"]
                fkeys.append((tv - g // 2, tv - g // 2 + g, prev_vf, vf))
                if prev_vf != vf:
                    m["vowel_move_mid"] = tv + p0
                d = np.arange(max(0, tv - g // 2), min(n, tv - g // 2 + g))
                amp[d] *= 1 - 0.1 * np.sin(np.pi * (d - d[0]) / max(1, len(d)))
        elif k == "stop_u":
            r = tv - p["vot"]
            fkeys.append((r, r, vf, vf))
            if not initial:
                close_voice(r - p["closure"], 15)
            nb = int(20 * ms)
            env = np.exp(-np.arange(nb) / (p["burst_tau"] * SR))
            band = SYL_CONSONANTS[s["cons"]]["band"]
            direct.append((r, _filtered_noise(rng, nb, *band) * env * p["burst_gain"]))
            env2 = np.zeros(n)
            env2[r:tv] = 1.0
            tail = min(int(10 * ms), n - tv)
            env2[tv : tv + tail] = np.linspace(1, 0, tail)
            asp += env2 * p["asp_gain"]
            open_voice(m, tv, rise, a0)
            m["_sound"] = r
            m["burst"] = r + p0
        elif k in ("fric", "asp"):
            f_a, f_b = tv - p["dur"], tv + p["overlap"]
            fkeys.append((f_a, f_a, vf, vf))
            if not initial:
                close_voice(f_a + int(10 * ms), 15)
            ln = f_b - f_a
            env = np.ones(ln)
            env[: p["frise"]] = _rc(np.arange(p["frise"]) / max(1, p["frise"]))
            fall = min(int(12 * ms), ln // 3)
            env[ln - fall :] *= np.linspace(1, 0, fall)
            if k == "fric":
                band = SYL_CONSONANTS[s["cons"]]["band"]
                direct.append((f_a, _filtered_noise(rng, ln, *band) * env * p["gain"]))
            else:
                e2 = np.zeros(n)
                e2[f_a:f_b] = env
                asp += e2 * p["gain"] * 4.0
            open_voice(m, tv, rise, a0)
            m["_sound"] = f_a
            m["frication_start"] = f_a + p0
        elif k == "nasal":
            m0 = tv - p["dur"]
            if initial:
                open_voice(m, m0, rise, a0)
            route[m0:tv] = 1
            f1 = 300.0 * fs
            fkeys.append(
                (
                    tv,
                    tv + p["trans"],
                    (f1, SYL_CONSONANTS[s["cons"]]["f2"] * fs, vf[2], vf[3], vf[4]),
                    vf,
                )
            )
            m["release"] = tv + p0
            m["consonant_start"] = m0 + p0
        elif k == "approx":
            t1 = tv - p["trans"] // 2
            a = t1 - p["hold"]
            locus = tuple(f * fs for f in SYL_CONSONANTS[s["cons"]]["locus"])
            dip = np.ones(n)
            if initial:
                fkeys.append((a, a, locus, locus))
                open_voice(m, a, rise, a0)
                dip[a:t1] = p["dip"]
            else:
                d0 = a - int(30 * ms)
                fkeys.append((d0, a, prev_vf, locus))
                dip[d0:t1] = 1 - (1 - p["dip"]) * _rc(np.arange(t1 - d0) / max(1, a - d0))
            fkeys.append((t1, t1 + p["trans"], locus, vf))
            dip[t1 : t1 + p["trans"]] = p["dip"] + (1 - p["dip"]) * _rc(
                np.arange(p["trans"]) / p["trans"]
            )
            amp *= dip
            m.update(
                formant_start=t1 + p0,
                formant_mid=t1 + p["trans"] // 2 + p0,
                formant_end=t1 + p["trans"] + p0,
                consonant_start=a + p0,
            )
        elif k == "stop_v":
            r = tv
            pv = p["prevoice"]
            f1 = 250.0 * fs
            fkeys.append(
                (
                    r,
                    r + p["trans"],
                    (f1, SYL_CONSONANTS[s["cons"]]["f2"] * fs, vf[2], vf[3], vf[4]),
                    vf,
                )
            )
            if initial and pv:
                open_voice(m, r - pv, 1, 0.6)
                route[r - pv : r] = 2
            elif not initial:
                c0 = r - p["closure"]
                if pv:
                    route[max(c0, r - pv) : r] = 2
                else:
                    close_voice(c0, 12)
            nb = int(15 * ms)
            env = np.exp(-np.arange(nb) / (p["burst_tau"] * SR))
            band = SYL_CONSONANTS[s["cons"]]["band"]
            direct.append((r, _filtered_noise(rng, nb, *band) * env * p["burst_gain"]))
            if pv:
                amp[r:] = 0.6 + 0.4 * _rc(np.arange(n - r) / max(1, rise))
            else:
                open_voice(m, r + p["vot"], rise, a0)
            m["release"] = r + p0
            m["burst"] = r + p0
            if not pv:
                m["_sound"] = r
        prev_vf = vf
        marks.append(m)
    close_voice(loc(sy[-1]["end"]), release / ms)

    # Vibrato (continuous, or fading in after each note's start) and jitter.
    t = np.arange(n) / SR
    vib_rate = float(rng.uniform(4.8, 6.5))
    vib_depth = float(rng.uniform(15.0, 60.0))
    vib_cont = bool(rng.random() < 0.5)
    depth = np.full(n, vib_depth)
    if not vib_cont:
        depth[:] = 0.0
        for m in marks:
            st = loc(m["t_v"])
            depth[st:] = vib_depth * _rc((np.arange(n - st) - 0.15 * SR) / (0.2 * SR))
    vib = depth * np.sin(2 * np.pi * vib_rate * t + rng.uniform(0, 2 * np.pi))
    jit = np.cumsum(rng.normal(0, 1, n)) * 0.02
    jit -= np.linspace(jit[0], jit[-1], n)
    f0 = 440.0 * 2 ** ((f0_cents + vib + jit) / 1200.0)

    # Glottal closure instants: where the accumulated phase passes an integer; a pulse is
    # emitted where the gate is open. Its open phase [GCI - Te, GCI) goes to the route of
    # its GCI.
    phase = np.cumsum(f0) / SR
    gci = np.nonzero(np.floor(phase[1:]) > np.floor(phase[:-1]))[0] + 1
    gci = gci[gate[gci]]
    srcv = [np.zeros(n), np.zeros(n), np.zeros(n)]  # pulses: the voiced component
    srcn = [np.zeros(n), np.zeros(n), np.zeros(n)]  # breathiness noise riding on them
    pulses: list[tuple[int, float, int]] = []
    for nk in gci:
        t0 = SR / f0[nk]
        te = max(4, int(round(oq * t0)))
        tp = max(2, int(round(0.65 * te)))
        tn = te - tp
        a = float(amp[nk])
        lo = nk - te
        if lo < 0 or a <= 0:
            continue
        tau = np.arange(te, dtype=float)
        d = np.where(
            tau < tp, (tn / tp) * np.sin(np.pi * tau / tp), -np.sin(np.pi * (tau - tp) / (2 * tn))
        )
        srcv[int(route[nk])][lo:nk] += a * d
        srcn[int(route[nk])][lo:nk] += a * np.diff(rng.normal(0, 1, te + 1)) * breathy_level
        pulses.append((int(nk), a, int(te)))
    # Turbulence noise, radiated like the pulses (first difference: lip radiation).
    asp_in = asp * np.diff(rng.normal(0, 1, n + 1)) * 2.0
    fmt = _keyframe_formants(fkeys, n)

    def tract(src):
        y = _cascade(src[0], fmt)
        if src[1].any():
            y += 0.5 * _fixed_filter(
                src[1],
                [(270.0 * fs, 100.0), (270.0 * fs, 400.0), (2100.0 * fs, 300.0)],
                [(1300.0 * fs, 150.0)],
            )
        if src[2].any():
            y += 0.2 * _fixed_filter(src[2], [(200.0, 80.0), (200.0, 120.0)])
        return y

    yv = tract(srcv)
    y = yv + tract([srcn[0] + asp_in, srcn[1], srcn[2]])
    for st, sig in direct:
        e = min(n, st + len(sig))
        y[st:e] += sig[: e - st] * 0.3

    # Landmarks from the emitted pulses.
    pk = np.array([q[0] for q in pulses], dtype=np.int64)
    out = []
    for i, m in enumerate(marks):
        nxt = loc(marks[i + 1]["t_v"]) if i + 1 < len(marks) else n
        lm = {kk: vv for kk, vv in m.items() if not kk.startswith("_")}
        k = m["kind"]
        if "_vstart" in m:
            j = int(np.searchsorted(pk, m["_vstart"]))
            if j < len(pk) and pk[j] < nxt:
                nk, _a, te = pulses[j]
                lm["voicing_start"] = nk + p0
                lm["glottal_open"] = nk - te + p0
                steady = float(np.median([q[1] for q in pulses[j : j + 60]]))
                lm["first_pulses"] = [
                    [q[0] + p0, round(q[1] / steady, 4)] for q in pulses[j : j + 16]
                ]
        if k in ("nasal", "stop_v"):
            j = int(np.searchsorted(pk, loc(m["release"])))
            lm["vowel_cycle"] = int(pk[j]) + p0 if j < len(pk) and pk[j] < nxt else None
        elif k == "approx":
            lm["vowel_cycle"] = lm["formant_mid"]
        elif k == "none" and not m["initial"]:
            lm["vowel_cycle"] = None
        else:
            lm["vowel_cycle"] = lm.get("voicing_start")
        if "_sound" in m and (m["initial"] or k == "stop_u"):
            lm["sound_start"] = m["_sound"] + p0
        elif m["initial"]:
            lm["sound_start"] = lm.get("glottal_open")
        else:
            lm["sound_start"] = None
        lm["after_silence"] = bool(m["initial"] or k == "stop_u")
        lm["context"] = "legato" if (k == "none" and not m["initial"]) else CONTEXT_OF_KIND[k]
        lm["position"] = "initial" if m["initial"] else "internal"
        if lm.get("vowel_onset") is not None:
            lm["chart_time"] = lm["vowel_cycle"]
        else:
            lm["chart_time"] = lm.get("pitch_mid", lm.get("vowel_move_mid", m["t_v"]))
        lm["prm"] = {
            kk: (round(float(vv), 6) if isinstance(vv, float) else vv)
            for kk, vv in sy[i]["prm"].items()
        }
        out.append(lm)
    info = {
        "start": int(p0),
        "end": int(p0 + n),
        "oq": round(oq, 4),
        "vib_rate": round(vib_rate, 4),
        "vib_depth_cents": round(vib_depth, 3),
        "vib_continuous": vib_cont,
        "breathy_level": round(breathy_level, 5),
        "gci": [q[0] + p0 for q in pulses],
    }
    return p0, y, yv, out, info


def _breath(rng, n: int) -> np.ndarray:
    from scipy.signal import butter, sosfilt

    sos = butter(2, [300.0, float(rng.uniform(2500, 5000))], btype="bandpass", fs=SR, output="sos")
    y = sosfilt(sos, rng.normal(0, 1, n))
    env = np.sin(np.pi * np.arange(n) / n) ** 2
    return y / (np.sqrt(np.mean(y * y)) or 1.0) * env


def render_syllable_case(
    voice: str,
    bpm: Fraction,
    seed: int,
    n_beats: int = 40,
    lead_in: int = round(0.8 * SR),
    overrides: dict | None = None,
):
    """The dry voice (float, unscaled), its clean voiced component, its landmarks (one dict
    per syllable, samples on the case's axis), the breaths' extents and the phrases'
    parameters (with every emitted GCI under "gci"). Deterministic in (voice, bpm, seed,
    n_beats); `overrides` (vocal_ref parameters) change only the level-criterion truth."""
    rng = np.random.default_rng(seed)
    spb = 60 * Fraction(SR) / bpm
    lo, hi = VOICE_TYPES[voice]["midi"]
    phrases = melody(rng, n_beats, "legato", lo + int(rng.integers(0, max(1, hi - lo - 14))))
    plan = _syllable_plan(rng, voice, phrases, spb, lead_in)
    length = lead_in + round(n_beats * spb) + SR
    x = np.zeros(length)
    xv = np.zeros(length)
    marks, breaths, phrase_info = [], [], []
    for sy in plan:
        p0, y, yv, lm, info = _render_phrase(rng, voice, sy)
        e = min(length, p0 + len(y))
        x[p0:e] += y[: e - p0]
        xv[p0:e] += yv[: e - p0]
        marks += lm
        phrase_info.append(info)
    # Breaths before most phrases: 150 to 500 ms of noise ending 60 to 300 ms before the
    # phrase's first sound, and starting at least 50 ms after the previous phrase ends.
    v_rms = float(np.sqrt(np.mean(x[x != 0] ** 2))) if x.any() else 1.0
    prev_end = 0
    for sy, pi in zip(plan, phrase_info, strict=True):
        first = min(m["sound_start"] or m["t_v"] for m in marks if m["t_v"] == sy[0]["t_v"])
        want = rng.random() < 0.75
        b1 = first - _ms(rng, (60, 300))
        b0 = max(b1 - _ms(rng, (200, 500)), prev_end + int(0.05 * SR))
        if want and b1 - b0 >= int(0.15 * SR):
            x[b0:b1] += _breath(rng, b1 - b0) * v_rms * _db(rng, (-34, -20))
            breaths.append((int(b0), int(b1)))
        prev_end = pi["end"]
    # Silence before each sound_start in the dry voice (ms): the gap since the previous
    # phrase's end or breath, whichever is later.
    ends = sorted([pi["end"] for pi in phrase_info] + [b[1] for b in breaths])
    for m in marks:
        if m["sound_start"] is not None and m["position"] == "initial":
            before = [e for e in ends if e <= m["sound_start"]]
            m["silence_before_ms"] = (
                round((m["sound_start"] - before[-1]) * 1000 / SR, 3) if before else None
            )
    gcis = np.array(sorted(g for pi in phrase_info for g in pi["gci"]), dtype=np.int64)
    level_truth(xv, gcis, marks, overrides)
    return x, xv, marks, breaths, phrase_info


TRUTH_ANCHOR_MS = 70.0  # the truth's anchor: this long after a syllable's beat time


def level_truth(
    xv: np.ndarray, gcis: np.ndarray, marks: list[dict], overrides=None, prefix: str = ""
) -> None:
    """Set each syllable's level-criterion landmarks (vocal_ref.level_landmarks) from the
    clean voiced component xv and the true GCIs: `vowel_onset`, `steepest`, `attack_peak`,
    and `chart_time` (the vowel onset, else a legato note's pitch midpoint when its step is
    at least min_step_cents, else None). The cycles are the true glottal cycles of the
    syllable's voiced run: from its first GCI when its voicing starts here, else from 40 ms
    after the previous syllable's beat time; to peak_after_ms past the anchor, and not
    across a voicing break or past the next syllable's beat time. With `prefix`, only
    `<prefix>vowel_onset` and `<prefix>steepest` are set."""
    from m2m import vocal_ref as vr

    p = vr.settings(overrides)
    ms = SR / 1000.0
    yb = vr.band_signal(xv, SR, p["level_band"])
    order = sorted(range(len(marks)), key=lambda i: marks[i]["t_v"])
    for oi, i in enumerate(order):
        m = marks[i]
        prev_tv = marks[order[oi - 1]]["t_v"] if oi > 0 else None
        next_tv = marks[order[oi + 1]]["t_v"] if oi + 1 < len(order) else None
        after_break = m.get("voicing_start") is not None
        start = (
            m["voicing_start"]
            if after_break
            else ((prev_tv + int(p["prev_guard_ms"] * ms)) if prev_tv is not None else m["t_v"])
        )
        anchor = m["t_v"] + TRUTH_ANCHOR_MS * ms
        t_lim = anchor + (p["peak_after_ms"] + 5.0) * ms
        if next_tv is not None:
            anchor = min(anchor, next_tv - 10 * ms)
            t_lim = min(t_lim, next_tv - 5 * ms)
        j0 = int(np.searchsorted(gcis, start))
        j1 = j0
        while j1 + 1 < len(gcis) and gcis[j1 + 1] <= t_lim:
            d0 = gcis[j1 + 1] - gcis[j1]
            d1 = gcis[j1] - gcis[j1 - 1] if j1 > j0 else d0
            if max(d0, d1) / max(1, min(d0, d1)) > 1.6:
                break
            j1 += 1
        cyc = gcis[j0 : j1 + 1]
        res = {"vowel_onset": None, "steepest": None, "attack_peak": None, "rise_db": None}
        if len(cyc) >= 2:
            pq = {**p, "_ms": ms}
            centres = (cyc[:-1] + cyc[1:]) / 2.0
            k_cyc = int(np.argmin(np.abs(centres - anchor)))
            t, pw, k_anchor, span = vr.level_curve(yb, cyc, k_cyc, pq, est="plain")
            res = vr.level_landmarks(t, pw, after_break, k_anchor, pq, t_ref=m["t_v"], span=span)
        for k in ("vowel_onset", "steepest", "attack_peak"):
            v = res.get(k)
            if prefix and k == "attack_peak":
                continue
            m[prefix + k] = int(round(v)) if v is not None else None
        if prefix:
            continue
        m["rise_db"] = res.get("rise_db")
        m["marginal"] = bool(
            res.get("rise_db") is not None and res["rise_db"] < p["level_db"] + p["margin_db"]
        )
        m["sens_ms"], m["recross"] = res.get("sens_ms"), res.get("recross")
        m["robust"] = vr.robust(m, p)
        if m["vowel_onset"] is not None:
            m["chart_time"], m["chart_basis"] = m["vowel_onset"], "vowel_onset"
        elif (
            m.get("pitch_mid") is not None
            and abs(m.get("pitch_step_cents", 0)) >= p["min_step_cents"]
        ):
            m["chart_time"], m["chart_basis"] = m["pitch_mid"], "pitch_mid"
        else:
            m["chart_time"], m["chart_basis"] = None, None


def syllable_variant(rng, dry: np.ndarray, variant: str) -> tuple[np.ndarray, dict]:
    """A recording condition applied to the dry voice: room (causal IR, direct path at
    lag 0) then a white noise floor at noise_db re the dry voice's RMS over its sounding
    samples."""
    spec = SYL_VARIANTS[variant]
    y = dry.copy()
    meta: dict = {"noise_db": spec["noise_db"]}
    if spec["room"]:
        from scipy.signal import fftconvolve

        rt60 = float(rng.uniform(*spec["room"]["rt60"]))
        drr = float(rng.uniform(*spec["room"]["drr_db"]))
        h = room_ir(rng, rt60, drr)
        y = fftconvolve(dry, h)[: len(dry)]
        meta.update(rt60_s=round(rt60, 4), drr_db=round(drr, 3))
    v = dry[np.abs(dry) > 1e-6]
    rms = float(np.sqrt(np.mean(v * v))) if len(v) else 1.0
    y = y + rng.normal(0, 1, len(y)) * rms * 10 ** (spec["noise_db"] / 20)
    return y, meta


def build_syllables(out: Path, log=print, n_beats: int = 40) -> dict:
    """vocal_syllables: SYL_CASES, each as variants dry, room and mix (room plus
    tier_b_egmd's synthetic backing). Truth events at each syllable's `chart_time`;
    landmarks.json beside the truth holds every landmark."""
    out.mkdir(parents=True, exist_ok=True)
    items, cases = [], {}
    lead_in = round(0.8 * SR)
    for case, voice, bpm_s, seed in SYL_CASES:
        bpm = Fraction(bpm_s)
        spb = 60 * Fraction(SR) / bpm
        dry, xv, marks, breaths, pinfo = render_syllable_case(voice, bpm, seed, n_beats, lead_in)
        gcis = np.array(sorted(g for pi in pinfo for g in pi["gci"]), dtype=np.int64)
        for lv in (6.0, 15.0):
            level_truth(xv, gcis, marks, {"level_db": lv}, prefix=f"l{int(lv)}_")
        length = len(dry)
        tempo_map = {
            "kind": "piecewise_constant",
            "anchors": [
                {"beat": [0, 0, 1], "sample": lead_in, "display_bpm": f"{float(bpm):.3f}"},
                {"beat": [n_beats, 0, 1], "sample": lead_in + round(n_beats * spb)},
            ],
            "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
            "confidence": 1.0,
            "warnings": [],
        }
        rng = np.random.default_rng(seed + 1000)
        room, room_meta = syllable_variant(rng, dry, "room")
        dry_n, dry_meta = syllable_variant(rng, dry, "dry")
        voice_scale = 0.5 / (np.abs(room).max() or 1.0)
        vox_events = []
        ordered = sorted(marks, key=lambda m: m["t_v"])
        times = [m["chart_time"] if m["chart_time"] is not None else m["t_v"] for m in ordered]
        for i, m in enumerate(ordered):
            nxt = times[i + 1] if i + 1 < len(ordered) else length - 1
            vox_events.append(
                {
                    "sample": int(times[i]),
                    "stem": "vocals",
                    "class": "vocal_note",
                    "pitch": int(round(m["pitch"])),
                    "strength": 0.8,
                    "duration": int(max(1, min(nxt, length - 1) - times[i])),
                    "source": SYL_SOURCE if m["chart_time"] is not None else SYL_SOURCE_LOOSE,
                }
            )
        for variant in ("dry", "room", "mix"):
            d = out / case / variant
            if d.exists():
                shutil.rmtree(d)
            (d / "stems").mkdir(parents=True)
            voice_sig = (dry_n if variant == "dry" else room) * voice_scale
            stems = {"vocals": voice_sig}
            events = list(vox_events)
            meta = {
                "voice": voice,
                "bpm": float(bpm),
                "variant": variant,
                "condition": dry_meta if variant == "dry" else room_meta,
            }
            if variant == "mix":
                back, notes = tb.backing(
                    bpm, n_beats, length, SR, seed=int(rng.integers(1 << 30)), origin=lead_in
                )
                gain_db = float(rng.uniform(-6.0, 0.0))
                v_rms = float(np.sqrt(np.mean(voice_sig**2)))
                b_rms = float(np.sqrt(np.mean((back["bass"] + back["other"]) ** 2))) or 1.0
                g = v_rms / b_rms * 10 ** (gain_db / 20)
                for name, sig in back.items():
                    stems[name] = sig * g
                for _beat, s, stem, cls, pitch, dur, vel in notes:
                    events.append(
                        {
                            "sample": s,
                            "stem": stem,
                            "class": cls,
                            "pitch": pitch,
                            "strength": vel,
                            "duration": dur,
                        }
                    )
                meta["backing_gain_db"] = gain_db
            mix = sum(stems.values())
            scale = min(1.0, 10 ** (-1 / 20) / (np.abs(mix).max() or 1.0))
            for name, sig in stems.items():
                audio_io.write_flac16(d / "stems" / f"{name}.flac", sig[:, None] * scale, SR)
            audio_io.write_flac16(d / "mix.flac", mix[:, None] * scale, SR)
            pcm, _ = audio_io.read_pcm16(d / "mix.flac")
            model = {
                "source": SYL_SOURCE,
                "name": f"m2m syllable synthesizer (m2m.synth_vocals {GENERATOR_VERSION})",
                "license": "MIT",
                "sync_note": "Vocals: each syllable's chart_time (landmarks.json): the vowel "
                "onset (first glottal closure of the vowel; after a nasal or voiced stop the "
                "first closure at or after the release; an approximant's formant-transition "
                "midpoint), or a legato note's pitch-transition midpoint. Exact by "
                "construction. Backing: the first sample of each synthesized sound.",
            }
            truth = tb.truth_chart(
                events, tempo_map, pcm, SR, f"Vocal syllables {case} ({variant}).", "synth", model
            )
            truth["audio"]["source"]["sha256"] = sha256_file(d / "mix.flac")
            src_of = {(e["sample"], e["pitch"]): e["source"] for e in vox_events}
            for row in truth["events"]:
                if row["stem"] == "vocals":
                    row["source"] = src_of[(row["sample"], row["pitch_midi"])]
                    row["timing_confidence"] = 1.0 if row["source"] == SYL_SOURCE else 0.5
                else:
                    row["source"] = "truth.synth"
            models = truth["provenance"]["models"]
            models[SYL_SOURCE_LOOSE] = {
                **models[SYL_SOURCE],
                "name": models[SYL_SOURCE]["name"] + ": notes without a defined chart time "
                "(at their beat time; loose)",
            }
            models["truth.synth"] = {
                "name": tb.SYNTH_MODEL["name"],
                "version": tb.GENERATOR_VERSION,
                "role": "ground truth",
                "license": tb.SYNTH_MODEL["license"],
            }
            used = {e["source"] for e in truth["events"]}
            for k in list(models):
                if k not in used:
                    del models[k]
            errors = validate(truth, strict=True, snap_tolerance_ms=tb.TAU_MS)
            if errors:
                raise AssertionError(f"truth for {case}/{variant} does not validate: {errors[:3]}")
            write_json(d / "truth.chart.json", truth)
            write_json(
                d / "landmarks.json",
                {
                    "generator_version": GENERATOR_VERSION,
                    "case": case,
                    "variant": variant,
                    "sample_rate": SR,
                    "note": "Sample indices of mix.flac. sound_start excludes breaths. "
                    "first_pulses: [GCI sample, amplitude / the note's median pulse amplitude].",
                    "breaths": [list(b) for b in breaths],
                    "phrases": [{k: v for k, v in pi.items() if k != "gci"} for pi in pinfo],
                    "syllables": ordered,
                },
            )
            write_json(
                d / "case.json",
                {
                    **meta,
                    "n_events": len(events),
                    "files": {
                        p.relative_to(d).as_posix(): sha256_file(p)
                        for p in sorted(d.rglob("*"))
                        if p.is_file() and p.name != "case.json"
                    },
                },
            )
            items.append(
                {
                    "id": f"{case}/{variant}",
                    "case": case,
                    "variant": variant,
                    "file": f"{case}/{variant}/mix.flac",
                    "truth": f"{case}/{variant}/truth.chart.json",
                    "kind": f"vocal_syllables_{variant}",
                    "soft": True,
                }
            )
        ctx: dict[str, int] = {}
        for m in marks:
            k = f"{m['position']}:{m['context']}"
            ctx[k] = ctx.get(k, 0) + 1
        cases[case] = {
            "voice": voice,
            "bpm": float(bpm),
            "n_vocal_notes": len(marks),
            "contexts": dict(sorted(ctx.items())),
        }
        log(f"  {case}: {len(marks)} syllables")
    index = {
        "dataset": f"{SYL_DATASET}@{GENERATOR_VERSION}",
        "tier": "A",
        "generator_version": GENERATOR_VERSION,
        "cases": cases,
        "items": items,
        "items_sha256": items_sha256(i["id"] for i in items),
    }
    write_json(out / "index.json", index)
    return index


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m m2m.synth_vocals")
    ap.add_argument("--set", choices=("proxy", "syllables"), default="proxy")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    if a.set == "syllables":
        build_syllables(Path(a.out or datasets_dir() / SYL_DATASET))
    else:
        build(Path(a.out or datasets_dir() / "vocal_proxy"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
