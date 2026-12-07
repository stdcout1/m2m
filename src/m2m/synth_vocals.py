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
Usage: python -m m2m.synth_vocals [--out shared/datasets/vocal_proxy]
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

GENERATOR_VERSION = "0.1.0"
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m m2m.synth_vocals")
    ap.add_argument("--out", default=str(datasets_dir() / "vocal_proxy"))
    a = ap.parse_args(argv)
    build(Path(a.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
