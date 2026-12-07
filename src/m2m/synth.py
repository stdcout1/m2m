"""Tier A: synthetic songs with exact ground truth (bench/BENCHMARK.md, "Tier A").

Deterministic from each case's seed, no downloads, no sample packs. The ground truth of a
case is a valid m2m-chart/0.1 document (truth.chart.json) whose times are exact:

- the truth tempo map is built first, with integer anchor samples;
- every note's true time is grid_sample(beat) of that map (plus integer humanisation in
  some cases), and its sound starts at exactly that sample: the first sample of the sound
  is the time (sync convention "attack_start");
- stems are rendered separately and summed to the mix, so true stems are exact too.

Each case directory holds mix.flac (the lossless original), mix.128.mp3, mix.320.mp3,
stems/{drums,bass,vocals,other}.flac, truth.chart.json and case.json. index.json lists
the benchmark items (case x variant).

Synthetic scores overstate real performance: use Tier A to catch regressions and calibrate
biases, not to pick winners.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, lfilter, sosfilt

from m2m import audio as audio_io
from m2m import stage0
from m2m.jsonio import sha256_file, sha256_json, write_json
from m2m.timebase import TempoMap, fraction_to_beat
from m2m.validate import validate

GENERATOR_VERSION = "0.1.1"  # 0.1.1: note-off no longer steps up 1.4 dB (pitched notes)
GENERATED_UTC = "2026-12-06T00:00:00Z"  # fixed: truth files are a pure function of the case
SR = 44100
VARIANTS = {"flac": "mix.flac", "mp3_128": "mix.128.mp3", "mp3_320": "mix.320.mp3"}
STEMS = ("drums", "bass", "vocals", "other")
SOFT_CLASSES = ("pad", "bowed")
TAU_MS = 12.0

POP_FORM = (("intro", 2), ("verse", 4), ("chorus", 4), ("verse", 4), ("chorus", 4), ("outro", 2))
INTENSITY = {"intro": 0.3, "verse": 0.55, "chorus": 0.9, "outro": 0.25}
CLUSTER = {"verse": "A", "chorus": "B"}
ROOTS = (45, 41, 48, 43)  # A2 F2 C3 G2: i VI III VII in A minor
SCALE = (57, 60, 62, 64, 67, 69, 72)  # A minor pentatonic-ish, for the lead


@dataclass(frozen=True)
class CaseSpec:
    id: str
    kind: str  # click | song | soft
    tempo: tuple[tuple[int, str], ...]  # (start beat, BPM as an exact decimal string)
    beats_per_bar: int = 4
    form: tuple[tuple[str, int], ...] = POP_FORM
    feel: str = "straight"  # straight | swing (swung 8ths and triplet fills)
    pickup_beats: int = 0
    click_beats: int = 64
    seed: int = 0
    reverb: float = 0.0
    compress: bool = False
    humanize_ms: float = 0.0
    lead_in_s: float = 0.6
    tail_s: float = 1.5

    @property
    def soft(self) -> bool:
        return self.kind == "soft"


CASES: tuple[CaseSpec, ...] = (
    CaseSpec("click_120", "click", ((0, "120"),), click_beats=64, seed=1),
    CaseSpec("click_150", "click", ((0, "150"),), click_beats=80, seed=2),
    CaseSpec("click_174", "click", ((0, "174"),), click_beats=96, seed=3),
    CaseSpec("click_93.5", "click", ((0, "93.5"),), click_beats=48, seed=4),
    CaseSpec("click_128.37", "click", ((0, "128.37"),), click_beats=64, seed=5),
    CaseSpec("song_44", "song", ((0, "124"),), seed=11, reverb=0.12),
    CaseSpec("song_tempo_change", "song", ((0, "120"), (56, "132")), seed=12, compress=True),
    CaseSpec("song_34", "song", ((0, "138"),), beats_per_bar=3, seed=13, reverb=0.08),
    CaseSpec("song_swing", "song", ((0, "96"),), feel="swing", seed=14, reverb=0.1),
    CaseSpec(
        "song_pickup",
        "song",
        ((0, "128"),),
        pickup_beats=1,
        seed=15,
        compress=True,
        humanize_ms=2.0,
    ),
    CaseSpec(
        "soft_attack",
        "soft",
        ((0, "84"),),
        form=(("intro", 2), ("verse", 4), ("chorus", 4), ("outro", 2)),
        seed=16,
        reverb=0.2,
    ),
)


@dataclass
class Note:
    beat: Fraction
    stem: str
    cls: str
    vel: float
    pitch: int | None = None
    dur_beats: Fraction | None = None
    pan: float = 0.0
    sample: int = 0  # filled from the truth tempo map


@dataclass
class Rendered:
    stems: dict[str, np.ndarray]  # float (n, 2)
    mix: np.ndarray
    notes: list[Note]
    tempo_map: dict
    sections: list[dict]
    info: dict = field(default_factory=dict)


# ------------------------------------------------------------------------------------ #
# Score
# ------------------------------------------------------------------------------------ #


def total_beats(spec: CaseSpec) -> int:
    if spec.kind == "click":
        return spec.click_beats
    return sum(bars for _, bars in spec.form) * spec.beats_per_bar


def truth_tempo_map(spec: CaseSpec) -> dict:
    segs = [(Fraction(b), Fraction(bpm)) for b, bpm in spec.tempo]
    end = Fraction(total_beats(spec))
    first_period = 60 * Fraction(SR) / segs[0][1]
    s = round(Fraction(str(spec.lead_in_s)) * SR + spec.pickup_beats * first_period)
    anchors = []
    for i, (b, bpm) in enumerate(segs):
        anchors.append(
            {"beat": fraction_to_beat(b), "sample": int(s), "display_bpm": f"{float(bpm):.3f}"}
        )
        nxt = segs[i + 1][0] if i + 1 < len(segs) else end
        s += round((nxt - b) * 60 * Fraction(SR) / bpm)
    anchors.append({"beat": fraction_to_beat(end), "sample": int(s)})
    return {
        "kind": "piecewise_constant",
        "anchors": anchors,
        "time_signatures": [{"beat": [0, 0, 1], "numerator": spec.beats_per_bar, "denominator": 4}],
        "confidence": 1.0,
        "warnings": [],
    }


def _bar_drums(
    label: str, bpb: int, feel: str, last_bar: bool, rng
) -> list[tuple[Fraction, str, float, float]]:
    F = Fraction
    hits: list[tuple[Fraction, str, float, float]] = []

    def hats(step: Fraction, base: float):
        b = F(0)
        while b < bpb:
            on_beat = b.denominator == 1
            hits.append((b, "hihat", base * (1.0 if on_beat else 0.7), 0.3))
            b += step

    def swing_hats(base: float):
        for k in range(bpb):
            hits.append((F(k), "hihat", base, 0.3))
            hits.append((F(k) + F(2, 3), "hihat", base * 0.65, 0.3))

    if label == "intro":
        hits.append((F(0), "kick", 0.8, 0.0))
        swing_hats(0.45) if feel == "swing" else hats(F(1), 0.45)
    elif label == "verse":
        if bpb == 3:
            hits += [(F(0), "kick", 0.9, 0.0), (F(1), "snare", 0.7, 0.0), (F(2), "snare", 0.6, 0.0)]
        else:
            hits += [
                (F(0), "kick", 0.95, 0.0),
                (F(2), "kick", 0.85, 0.0),
                (F(1), "snare", 0.85, 0.0),
                (F(3), "snare", 0.85, 0.0),
            ]
            if rng.random() < 0.5:
                hits.append((F(5, 2), "kick", 0.6, 0.0))
        swing_hats(0.5) if feel == "swing" else hats(F(1, 2), 0.5)
        if last_bar and feel == "swing":
            hits += [(F(bpb - 1) + F(k, 3), "snare", 0.6 + 0.1 * k, 0.0) for k in range(3)]
    elif label == "chorus":
        hits += [(F(k), "kick", 1.0 if k == 0 else 0.9, 0.0) for k in range(bpb)]
        hits += (
            [(F(k), "snare", 0.95, 0.0) for k in range(1, bpb, 2)]
            if bpb == 4
            else [(F(1), "snare", 0.9, 0.0)]
        )
        if feel == "swing":
            swing_hats(0.55)
        else:
            hats(F(1, 4) if bpb == 4 else F(1, 2), 0.5)
        if last_bar and bpb == 4 and feel != "swing":
            hits += [(F(3) + F(k, 4), "snare", 0.55 + 0.1 * k, 0.0) for k in range(1, 4)]
    elif label == "outro":
        hits.append((F(0), "kick", 0.7, 0.0))
        hits.append((F(0), "hihat", 0.4, 0.3))
    return hits


def score(spec: CaseSpec) -> tuple[list[Note], list[dict]]:
    """Notes (beats, not yet samples) and truth sections."""
    F = Fraction
    rng_master = np.random.default_rng(spec.seed)
    notes: list[Note] = []
    if spec.kind == "click":
        for k in range(spec.click_beats):
            accent = k % spec.beats_per_bar == 0
            notes.append(
                Note(F(k), "drums", "click", 1.0 if accent else 0.6, pitch=1 if accent else 0)
            )
        return notes, []

    bpb = spec.beats_per_bar
    patterns: dict[str, np.random.Generator] = {}
    sections = []
    bar0 = 0
    for si, (label, bars) in enumerate(spec.form):
        # The same label gets the same material: one generator per label, re-seeded per repeat.
        seed = int(rng_master.integers(1 << 30)) if label not in patterns else None
        if seed is not None:
            patterns[label] = seed
        rng = np.random.default_rng(patterns[label])
        lead_line = [
            (F(int(rng.integers(0, 2 * bpb)), 2), int(rng.choice(SCALE))) for _ in range(2 * bars)
        ]
        for j in range(bars):
            bar = bar0 + j
            base = F(bar * bpb)
            root = ROOTS[j % len(ROOTS)]
            if spec.kind == "soft":
                chord = (root + 12, root + 15, root + 19)
                for p in chord:
                    notes.append(Note(base, "other", "pad", 0.5, p, F(bpb), pan=0.0))
                if label in ("verse", "chorus"):
                    for k in range(0, bpb, 2):
                        notes.append(
                            Note(
                                base + k,
                                "other",
                                "bowed",
                                0.6,
                                int(rng.choice(SCALE)),
                                F(2),
                                pan=-0.2,
                            )
                        )
                continue
            for b, cls, vel, pan in _bar_drums(label, bpb, spec.feel, j == bars - 1, rng):
                notes.append(Note(base + b, "drums", cls, vel, pan=pan))
            if label == "verse":
                for k in range(bpb):
                    notes.append(Note(base + k, "bass", "note", 0.8, root, F(9, 10)))
            elif label == "chorus":
                step = F(1, 2) if spec.feel == "straight" else F(1)
                b = F(0)
                while b < bpb:
                    notes.append(
                        Note(
                            base + b,
                            "bass",
                            "note",
                            0.85,
                            root + (12 if b % 1 else 0),
                            step * F(9, 10),
                        )
                    )
                    b += step
                for b, p in sorted(set(lead_line[2 * j : 2 * j + 2])):
                    notes.append(Note(base + b, "other", "note", 0.7, p, F(1, 2), pan=-0.3))
            if label in ("intro", "verse", "chorus"):
                for p in (root + 24, root + 27, root + 31):
                    notes.append(Note(base, "other", "pad", 0.3, p, F(bpb), pan=0.2))
        sections.append(
            {
                "id": f"s{si}",
                "start_beat": fraction_to_beat(F(bar0 * bpb)),
                "end_beat": fraction_to_beat(F((bar0 + bars) * bpb)),
                "label": label,
                "label_source": "truth",
                "repeat_cluster": CLUSTER.get(label),
                "intensity": INTENSITY[label],
                "confidence": 1.0,
            }
        )
        bar0 += bars

    if spec.pickup_beats:
        for k in range(spec.pickup_beats * 2):
            b = F(-spec.pickup_beats) + F(k, 2)
            notes.append(Note(b, "drums", "snare", 0.5 + 0.1 * k, pan=0.0))
            notes.append(Note(b, "drums", "hihat", 0.4, pan=0.3))
        notes.append(
            Note(
                F(-spec.pickup_beats),
                "bass",
                "note",
                0.7,
                ROOTS[-1],
                F(spec.pickup_beats) * F(9, 10),
            )
        )
    return notes, sections


# ------------------------------------------------------------------------------------ #
# Sounds
# ------------------------------------------------------------------------------------ #


def _ramp(n: int, attack_s: float) -> np.ndarray:
    a = max(1, int(round(attack_s * SR)))
    env = np.ones(n)
    env[: min(a, n)] = np.arange(min(a, n)) / a
    return env


def _harmonic(
    freq: float, t: np.ndarray, n_harm: int, odd_only: bool = False, detune: float = 0.0
) -> np.ndarray:
    out = np.zeros_like(t)
    for k in range(1, n_harm + 1):
        if odd_only and k % 2 == 0:
            continue
        if k * freq >= SR / 2:
            break
        out += np.sin(2 * np.pi * k * freq * (1 + detune) * t) / k
    return out


def _midi_hz(p: int) -> float:
    return 440.0 * 2 ** ((p - 69) / 12)


def render_sound(note: Note, dur_samples: int, rng: np.random.Generator) -> np.ndarray:
    """Mono sound; its first sample is the note's time (zero amplitude ramps up from there)."""
    cls = note.cls
    if cls == "click":
        n = int(0.03 * SR)
        t = np.arange(n) / SR
        f = 2000.0 if note.pitch else 1500.0
        return np.sin(2 * np.pi * f * t) * np.exp(-t / 0.006) * _ramp(n, 0.0002)
    if cls == "kick":
        n = int(0.4 * SR)
        t = np.arange(n) / SR
        f = 45 + 110 * np.exp(-t / 0.035)
        phase = 2 * np.pi * np.cumsum(f) / SR
        return np.sin(phase - phase[0]) * np.exp(-t / 0.18) * _ramp(n, 0.0005)
    if cls == "snare":
        n = int(0.25 * SR)
        t = np.arange(n) / SR
        sos = butter(2, [1200, 7000], btype="bandpass", fs=SR, output="sos")
        noise = sosfilt(sos, rng.standard_normal(n)) * 2.5
        tone = 0.5 * np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.08)
        return (noise * np.exp(-t / 0.05) + tone) * _ramp(n, 0.0003)
    if cls == "hihat":
        n = int(0.07 * SR)
        t = np.arange(n) / SR
        sos = butter(2, 7000, btype="highpass", fs=SR, output="sos")
        return sosfilt(sos, rng.standard_normal(n)) * 1.5 * np.exp(-t / 0.018) * _ramp(n, 0.0002)

    f0 = _midi_hz(note.pitch or 60)
    if cls == "note" and note.stem == "bass":
        attack, release, n_h, odd = 0.004, 0.04, 10, False
    elif cls == "note":
        attack, release, n_h, odd = 0.010, 0.06, 9, True
    elif cls == "pad":
        attack, release, n_h, odd = 0.35, 0.5, 8, False
    elif cls == "bowed":
        attack, release, n_h, odd = 0.18, 0.3, 8, False
    else:
        raise ValueError(f"no sound for class {cls}")
    n = dur_samples + int(release * SR)
    t = np.arange(n) / SR
    if cls == "pad":
        tone = sum(_harmonic(f0, t, n_h, detune=d) for d in (-0.004, 0.0, 0.004)) / 3
    elif cls == "bowed":
        vib = 1 + 0.003 * np.sin(2 * np.pi * 5 * t) * np.clip((t - 0.3) / 0.2, 0, 1)
        phase = 2 * np.pi * np.cumsum(f0 * vib) / SR
        tone = sum(np.sin(k * (phase - phase[0])) / k for k in range(1, n_h + 1))
        tone += 0.02 * rng.standard_normal(n)
    else:
        tone = _harmonic(f0, t, n_h, odd_only=odd)
    env = np.ones(n)
    a = max(1, int(attack * SR))
    env[: min(a, n)] = np.arange(min(a, n)) / a
    env[min(a, n) : dur_samples] *= 0.85 if cls != "pad" else 1.0
    if dur_samples < n:
        # The release falls from the level the note held, so note-off never steps up.
        # (0.1.0 started it from 1.0 after an 0.85 sustain: a click at every note-off.)
        env[dur_samples:] = env[max(dur_samples - 1, 0)] * np.linspace(1, 0, n - dur_samples)
    return tone * env


GAINS = {
    "click": 0.8,
    "kick": 0.9,
    "snare": 0.55,
    "hihat": 0.25,
    "note": 0.3,
    "pad": 0.12,
    "bowed": 0.25,
}


def _pan(x: np.ndarray, pan: float) -> np.ndarray:
    theta = (pan + 1) * np.pi / 4
    return np.stack([x * np.cos(theta), x * np.sin(theta)], axis=1) * np.sqrt(2)


def _reverb(x: np.ndarray, wet: float, rng: np.random.Generator) -> np.ndarray:
    n = int(0.8 * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t * 6.9 / 0.6)
    ir[: int(0.01 * SR)] = 0.0  # pre-delay: the dry attack stays first
    ir /= np.sqrt(np.sum(ir**2))
    out = x.copy()
    for ch in range(x.shape[1]):
        out[:, ch] += wet * fftconvolve(x[:, ch], ir)[: len(x)]
    return out


def _compressor_gain(
    mix: np.ndarray, threshold_db: float = -20.0, ratio: float = 3.0
) -> np.ndarray:
    """Causal feed-forward compressor gain (no look-ahead, so attacks are not moved)."""
    power = (mix**2).mean(axis=1)
    a = np.exp(-1 / (0.010 * SR))
    level = np.sqrt(lfilter([1 - a], [1, -a], power) + 1e-12)
    level_db = 20 * np.log10(level)
    gain_db = np.minimum(0.0, (threshold_db - level_db) * (1 - 1 / ratio))
    g = np.exp(-1 / (0.020 * SR))
    gain_db = lfilter([1 - g], [1, -g], gain_db)
    return 10 ** (gain_db / 20)


def render(spec: CaseSpec) -> Rendered:
    notes, sections = score(spec)
    tm_doc = truth_tempo_map(spec)
    tm = TempoMap(tm_doc["anchors"])
    rng = np.random.default_rng(spec.seed + 1000)
    class_gain = {c: g * 10 ** (rng.uniform(-3, 3) / 20) for c, g in GAINS.items()}

    jitter_sd = spec.humanize_ms * SR / 1000.0
    for n in notes:
        n.sample = tm.grid_sample(n.beat)
        if jitter_sd > 0 and n.stem == "drums":
            n.sample += int(
                np.clip(np.round(rng.normal(0, jitter_sd)), -3 * jitter_sd, 3 * jitter_sd)
            )
    length = tm_doc["anchors"][-1]["sample"] + int(spec.tail_s * SR)
    stems = {s: np.zeros((length, 2)) for s in STEMS}
    for n in sorted(notes, key=lambda n: (n.sample, n.stem, n.cls, n.pitch or 0)):
        dur = 0
        if n.dur_beats is not None:
            dur = tm.grid_sample(n.beat + n.dur_beats) - tm.grid_sample(n.beat)
        sound = render_sound(n, dur, rng) * n.vel * class_gain[n.cls]
        end = min(length, n.sample + len(sound))
        stems[n.stem][n.sample : end] += _pan(sound[: end - n.sample], n.pan)
    if spec.reverb > 0:
        for s in ("drums", "bass", "other"):
            stems[s] = _reverb(stems[s], spec.reverb, rng)
    mix = sum(stems.values())
    info = {}
    if spec.compress:
        gain = _compressor_gain(mix)[:, None]
        stems = {s: x * gain for s, x in stems.items()}
        mix = sum(stems.values())
        info["compression_min_gain_db"] = float(20 * np.log10(gain.min()))
    peak_db = rng.uniform(-6.0, -1.0)
    scale = 10 ** (peak_db / 20) / max(np.abs(mix).max(), 1e-9)
    stems = {s: x * scale for s, x in stems.items()}
    mix = mix * scale
    info["peak_dbfs"] = float(peak_db)
    return Rendered(stems, mix, notes, tm_doc, sections, info)


# ------------------------------------------------------------------------------------ #
# Truth and files
# ------------------------------------------------------------------------------------ #


def truth_events(notes: list[Note], tm_doc: dict) -> list[dict]:
    tm = TempoMap(tm_doc["anchors"])
    tau = TAU_MS * SR / 1000
    rows = []
    for n in notes:
        residual = n.sample - tm.grid_sample(n.beat)
        e = {
            "sample": int(n.sample),
            "raw_sample": int(n.sample),
            "beat": fraction_to_beat(n.beat),
            "snap_divisor": n.beat.denominator,
            "residual_samples": int(residual),
            "on_grid": abs(residual) <= tau,
        }
        if n.dur_beats is not None:
            e["duration_samples"] = tm.grid_sample(n.beat + n.dur_beats) - tm.grid_sample(n.beat)
            e["end_beat"] = fraction_to_beat(n.beat + n.dur_beats)
        e.update({"stem": n.stem, "class": n.cls})
        if n.pitch is not None and n.cls != "click":
            e["pitch_midi"] = int(n.pitch)
        e.update(
            {
                "strength": float(min(1.0, n.vel)),
                "confidence": 1.0,
                "timing_confidence": 1.0,
                "timing_source": "detector",
                "source": "truth.synth",
            }
        )
        rows.append(e)
    rows.sort(key=lambda e: (e["sample"], e["stem"], e["class"], e.get("pitch_midi", -1)))
    return [{"id": f"t{i:05d}", **e} for i, e in enumerate(rows)]


def encode_mp3(flac: Path, out: Path, kbps: int) -> None:
    cmd = [
        stage0.ffmpeg_bin(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(flac),
        "-c:a",
        "libmp3lame",
        "-b:a",
        f"{kbps}k",
        "-fflags",
        "+bitexact",
        "-flags:a",
        "+bitexact",
        str(out),
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def decode_alignment(original: np.ndarray, decoded: np.ndarray, max_lag: int = 4000) -> dict:
    """Lag (samples) of the decode against the original, by cross-correlation of 20 s."""
    a = original[: 20 * SR].astype(np.float64).mean(axis=1)
    b = decoded[: 20 * SR].astype(np.float64).mean(axis=1)
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    size = 1 << int(np.ceil(np.log2(2 * n)))
    xc = np.fft.irfft(np.fft.rfft(b, size) * np.conj(np.fft.rfft(a, size)), size)
    lags = np.concatenate([np.arange(0, max_lag + 1), np.arange(-max_lag, 0)])
    vals = np.concatenate([xc[: max_lag + 1], xc[-max_lag:]])
    return {
        "lag_samples": int(lags[int(np.argmax(vals))]),
        "num_samples_delta": int(decoded.shape[0] - original.shape[0]),
    }


def generate_case(spec: CaseSpec, root: Path) -> dict:
    d = Path(root) / spec.id
    if d.exists():
        shutil.rmtree(d)
    (d / "stems").mkdir(parents=True)
    r = render(spec)
    for s, x in r.stems.items():
        audio_io.write_flac16(d / "stems" / f"{s}.flac", x, SR)
    audio_io.write_flac16(d / "mix.flac", r.mix, SR)
    pcm, _ = audio_io.read_pcm16(d / "mix.flac")
    encode_mp3(d / "mix.flac", d / "mix.128.mp3", 128)
    encode_mp3(d / "mix.flac", d / "mix.320.mp3", 320)

    truth = {
        "format": "m2m-chart/0.1",
        "comment": f"Tier A ground truth for case {spec.id} (m2m.synth {GENERATOR_VERSION}).",
        "audio": {
            "canonical_file": "mix.flac",
            "pcm_sha256": audio_io.pcm_sha256(pcm),
            "sample_rate": SR,
            "channels": int(pcm.shape[1]),
            "num_samples": int(pcm.shape[0]),
            "source": {
                "filename": "mix.flac",
                "sha256": sha256_file(d / "mix.flac"),
                "codec": "flac",
                "decoder": "none (lossless original written by m2m.synth)",
            },
        },
        "sync_convention": {
            "reference": "attack_start",
            "bias_ms": 0,
            "note": "Ground truth: the first sample of each synthesized sound.",
        },
        "tempo_map": r.tempo_map,
        "sections": r.sections,
        "events": truth_events(r.notes, r.tempo_map),
        "charts": [],
        "provenance": {
            "pipeline": {
                "name": "m2m.synth",
                "version": GENERATOR_VERSION,
                "profile": "tier_a",
                "config_sha256": sha256_json(asdict(spec)),
            },
            "models": {
                "truth.synth": {
                    "name": "m2m Tier A generator",
                    "version": GENERATOR_VERSION,
                    "role": "ground truth",
                    "license": "MIT",
                }
            },
            "created_utc": GENERATED_UTC,
        },
    }
    errors = validate(truth, strict=True, snap_tolerance_ms=TAU_MS)
    if errors:
        raise AssertionError(f"truth for {spec.id} does not validate: {errors[:5]}")
    write_json(d / "truth.chart.json", truth)

    alignment = {}
    with tempfile.TemporaryDirectory() as tmp:
        for variant, fname in VARIANTS.items():
            if variant == "flac":
                continue
            stage0.run(d / fname, Path(tmp) / variant)
            dec, _ = audio_io.read_pcm16(Path(tmp) / variant / stage0.CANONICAL_NAME)
            alignment[variant] = decode_alignment(pcm, dec)

    stems_energy = {s: float(np.sqrt(np.mean(x**2))) for s, x in r.stems.items()}
    case = {
        "id": spec.id,
        "generator_version": GENERATOR_VERSION,
        "spec": asdict(spec),
        "soft": spec.soft,
        "files": {
            p.relative_to(d).as_posix(): sha256_file(p) for p in sorted(d.rglob("*")) if p.is_file()
        },
        "n_events": len(truth["events"]),
        "duration_s": pcm.shape[0] / SR,
        "stems_rms": stems_energy,
        "decode_alignment": alignment,
        **r.info,
    }
    write_json(d / "case.json", case)
    return case


def items_sha256(item_ids: Iterable[str]) -> str:
    from m2m.jsonio import sha256_bytes

    return sha256_bytes("\n".join(sorted(item_ids)).encode("utf-8"))


def generate(root: Path, cases: Iterable[CaseSpec] = CASES, log=print) -> dict:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    cases = list(cases)
    items, summaries = [], {}
    for spec in cases:
        log(f"  {spec.id}")
        c = generate_case(spec, root)
        summaries[spec.id] = {
            "kind": spec.kind,
            "soft": spec.soft,
            "duration_s": c["duration_s"],
            "n_events": c["n_events"],
            "decode_alignment": c["decode_alignment"],
        }
        for variant, fname in VARIANTS.items():
            items.append(
                {
                    "id": f"{spec.id}/{variant}",
                    "case": spec.id,
                    "variant": variant,
                    "file": f"{spec.id}/{fname}",
                    "truth": f"{spec.id}/truth.chart.json",
                    "kind": spec.kind,
                    "soft": spec.soft,
                }
            )
    index = {
        # Versioned, so results on different generator outputs never rank together:
        # items_sha256 covers only the item ids, and bench copies this name into results.
        "dataset": f"tier_a@{GENERATOR_VERSION}",
        "tier": "A",
        "generator_version": GENERATOR_VERSION,
        "cases": summaries,
        "items": items,
        "items_sha256": items_sha256(i["id"] for i in items),
    }
    write_json(root / "index.json", index)
    return index
