"""Track S's 808 set: trap-style songs whose kicks are 808s, with exact ground truth.

Tier A's kick is short (a 155 to 45 Hz sweep, 180 ms decay) and a separator puts it in the
drum stem. An 808 is a long pitched sub-bass tone, and separators put it in the bass stem:
on user song 1 BS-RoFormer's drum stem holds 27 to 93 dB less than the mixture in the kick
band around every kick, so timing kicks on that band times them on noise
(docs/tracks/S.md, "Version 2: kick timing on 808s"). This set measures that with known
truth. Each 808 is a `kick` on the `drums` stem, its truth sample the first sample of the
tone; the true drum stem carries it, so oracle stems stay correct, and only a separator
moves it.

Cases (16 bars each, intro 2, drop 12, outro 2; Tier A's hi-hat, snare and pad sounds):

- sine_150       clean sine 808, 150 BPM (user song 1's tempo), long decay
- dist_140       saturated 808 (harmonics up to about 1 kHz), 140 BPM
- click_160      808 with a short click on top (the common "punch" layer), 160 BPM
- layered_130    a Tier A kick and a separate 808 on the bass stem (truth: bass notes) on the
                 same hits: the drum stem keeps its kick, the control case
- limited_150    sine_150's material pushed 12 dB into a look-ahead limiter (user song 1 is at
                 -7 LUFS), its own seed

808s are monophonic: a new one cuts the previous one (5 ms fade). Hi-hats play 8ths with
16th, 32nd and triplet rolls; the snare (a clap stand-in) is on beat 3 of each bar.

Written to shared/datasets/tier_a_808/ in Tier A's layout (index.json, case directories
with mix.flac, mix.320.mp3, stems/, truth.chart.json), so `m2m bench --dataset` and
scripts/phase2_compare.py run on it. Not a benchmark contract: Tier A stays the gate.
"""

from __future__ import annotations

import shutil
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from m2m import audio as audio_io
from m2m import egmd, synth
from m2m.jsonio import sha256_file, sha256_json, write_json
from m2m.timebase import TempoMap, fraction_to_beat
from m2m.validate import validate

GENERATOR_VERSION = "0.1.0"
SR = synth.SR
VARIANTS = {"flac": "mix.flac", "mp3_320": "mix.320.mp3"}
FORM = (("intro", 2), ("drop", 12), ("outro", 2))
INTENSITY = {"intro": 0.3, "drop": 1.0, "outro": 0.2}
ROOTS_808 = (33, 29, 31, 28)  # A1 F1 G1 E1: 55, 44, 49, 41 Hz
F = Fraction
# Kick (808) patterns per bar, in beats; none on beat 2 (the snare).
KICK_PATTERNS = (
    (F(0), F(3, 4), F(5, 2)),
    (F(0), F(3, 2), F(7, 4), F(3)),
    (F(0), F(1), F(5, 2), F(13, 4)),
    (F(0), F(1, 2), F(3, 2), F(11, 4)),
)


@dataclass(frozen=True)
class Case808:
    id: str
    bpm: str
    drive: float = 0.0  # tanh saturation of the 808 (0: clean sine)
    click: float = 0.0  # level of the click layer on each 808 (0: none)
    layered: bool = False  # a Tier A kick on drums plus the 808 on bass (truth: bass notes)
    limit_db: float = 0.0  # gain into the look-ahead limiter (0: none)
    decay_s: float = 0.9
    seed: int = 0
    lead_in_s: float = 0.6
    tail_s: float = 2.0


CASES: tuple[Case808, ...] = (
    Case808("sine_150", "150", seed=801),
    Case808("dist_140", "140", drive=4.0, decay_s=0.7, seed=802),
    Case808("click_160", "160", click=0.35, decay_s=0.6, seed=803),
    Case808("layered_130", "130", layered=True, seed=804),
    Case808("limited_150", "150", limit_db=12.0, seed=805),
)


@dataclass
class Hit:
    beat: Fraction
    stem: str
    cls: str  # kick | snare | hihat | note | pad
    vel: float
    pitch: int | None = None  # the 808's pitch (kick: not written to the truth)
    dur_beats: Fraction | None = None
    pan: float = 0.0
    sample: int = 0


def spec_of(case: Case808) -> synth.CaseSpec:
    return synth.CaseSpec(
        case.id,
        "song",
        ((0, case.bpm),),
        form=FORM,
        seed=case.seed,
        lead_in_s=case.lead_in_s,
        tail_s=case.tail_s,
    )


def score(case: Case808) -> tuple[list[Hit], list[dict]]:
    rng = np.random.default_rng(case.seed)
    hits: list[Hit] = []
    sections = []
    bar0 = 0
    for si, (label, bars) in enumerate(FORM):
        for j in range(bars):
            bar = bar0 + j
            base = F(4 * bar)
            root = ROOTS_808[(bar // 2) % len(ROOTS_808)]
            # Hi-hats: 8ths, with a roll (16ths, 32nds or triplets) over beat 4 in some bars.
            roll = rng.choice(["none", "none", "16", "32", "trip"]) if label == "drop" else "none"
            b = F(0)
            while b < 4:
                hits.append(Hit(base + b, "drums", "hihat", 0.55 + 0.25 * (b % 1 == 0), pan=0.3))
                b += F(1, 2)
            if roll != "none":
                step = {"16": F(1, 4), "32": F(1, 8), "trip": F(1, 6)}[roll]
                k = F(3) + step
                while k < 4:
                    if k % F(1, 2) != 0:
                        hits.append(Hit(base + k, "drums", "hihat", 0.45, pan=0.3))
                    k += step
            if label != "intro":
                hits.append(Hit(base + 2, "drums", "snare", 0.85, pan=-0.1))
                pattern = KICK_PATTERNS[int(rng.integers(len(KICK_PATTERNS)))]
                for k, kb in enumerate(pattern):
                    pitch = root + (12 if k == len(pattern) - 1 and rng.random() < 0.3 else 0)
                    if case.layered:
                        hits.append(Hit(base + kb, "drums", "kick", 0.9))
                        hits.append(Hit(base + kb, "bass", "note", 0.9, pitch, F(1, 2)))
                    else:
                        hits.append(Hit(base + kb, "drums", "kick", 0.95, pitch))
            for p in (root + 36, root + 39, root + 43):
                hits.append(Hit(base, "other", "pad", 0.3, p, F(4), pan=0.2))
        sections.append(
            {
                "id": f"s{si}",
                "start_beat": fraction_to_beat(F(4 * bar0)),
                "end_beat": fraction_to_beat(F(4 * (bar0 + bars))),
                "label": label,
                "label_source": "truth",
                "repeat_cluster": None,
                "intensity": INTENSITY[label],
                "confidence": 1.0,
            }
        )
        bar0 += bars
    return hits, sections


def sound_808(
    pitch: int, n: int, case: Case808, rng: np.random.Generator, layered: bool = False
) -> np.ndarray:
    """One 808 of n samples: a sine whose pitch falls from 2.5x to the note in about 30 ms,
    exponential decay, optional saturation and click. Starts at zero amplitude."""
    t = np.arange(n) / SR
    f0 = synth._midi_hz(pitch)
    f = f0 * (1.0 + 1.5 * np.exp(-t / 0.012))
    phase = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(phase - phase[0]) * np.exp(-t / case.decay_s) * synth._ramp(n, 0.0005)
    if case.drive > 0:
        x = np.tanh(case.drive * x) / np.tanh(case.drive)
    if case.click > 0 and not layered:
        m = min(n, int(0.012 * SR))
        sos = butter(2, [1500, 6000], btype="bandpass", fs=SR, output="sos")
        burst = sosfilt(sos, rng.standard_normal(m)) * np.exp(-np.arange(m) / SR / 0.003)
        x[:m] += case.click * burst / max(np.abs(burst).max(), 1e-9) * synth._ramp(m, 0.0002)
    return x


def render(case: Case808) -> synth.Rendered:
    spec = spec_of(case)
    hits, sections = score(case)
    tm_doc = synth.truth_tempo_map(spec)
    tm = TempoMap(tm_doc["anchors"])
    rng = np.random.default_rng(case.seed + 1000)
    for h in hits:
        h.sample = tm.grid_sample(h.beat)
    length = tm_doc["anchors"][-1]["sample"] + int(case.tail_s * SR)
    stems = {s: np.zeros((length, 2)) for s in synth.STEMS}
    # 808 starts (kicks with a pitch, or the layered case's bass notes): each cuts the last.
    starts = sorted(
        h.sample for h in hits if (h.cls == "kick" and h.pitch is not None) or h.stem == "bass"
    )
    fade = int(0.005 * SR)
    for h in sorted(hits, key=lambda h: (h.sample, h.stem, h.cls, h.pitch or 0)):
        is_808 = (h.cls == "kick" and h.pitch is not None) or h.stem == "bass"
        if is_808:
            nxt = next((s for s in starts if s > h.sample), length)
            n = min(int(4 * case.decay_s * SR), nxt - h.sample + fade, length - h.sample)
            sound = sound_808(h.pitch, n, case, rng, layered=case.layered)
            if h.sample + n > nxt:  # cut by the next 808
                k = nxt - h.sample
                sound[k:] *= np.linspace(1.0, 0.0, n - k)
            sound = sound * h.vel * 0.9
        else:
            dur = 0
            if h.dur_beats is not None:
                dur = tm.grid_sample(h.beat + h.dur_beats) - tm.grid_sample(h.beat)
            note = synth.Note(h.beat, h.stem, h.cls, h.vel, h.pitch, h.dur_beats, h.pan)
            sound = synth.render_sound(note, dur, rng) * h.vel * synth.GAINS[h.cls]
        end = min(length, h.sample + len(sound))
        stems[h.stem][h.sample : end] += synth._pan(sound[: end - h.sample], h.pan)
    mix = sum(stems.values())
    info: dict = {}
    if case.limit_db > 0:
        g0 = 10 ** (case.limit_db / 20) * 0.9 / max(np.abs(mix).max(), 1e-9)
        gain = egmd.limiter_gain(mix * g0, ceiling=0.9)[:, None] * g0
        stems = {s: x * gain for s, x in stems.items()}
        mix = sum(stems.values())
        info["limiter_min_gain_db"] = float(20 * np.log10((gain / g0).min()))
    peak_db = rng.uniform(-3.0, -1.0) if case.limit_db == 0 else -0.5
    scale = 10 ** (peak_db / 20) / max(np.abs(mix).max(), 1e-9)
    stems = {s: x * scale for s, x in stems.items()}
    notes = [
        synth.Note(
            h.beat,
            h.stem,
            h.cls,
            h.vel,
            None if h.cls == "kick" else h.pitch,
            h.dur_beats,
            h.pan,
            h.sample,
        )
        for h in hits
    ]
    return synth.Rendered(stems, mix * scale, notes, tm_doc, sections, info)


def generate_case(case: Case808, root: Path) -> dict:
    d = Path(root) / case.id
    if d.exists():
        shutil.rmtree(d)
    (d / "stems").mkdir(parents=True)
    r = render(case)
    for s, x in r.stems.items():
        audio_io.write_flac16(d / "stems" / f"{s}.flac", x, SR)
    audio_io.write_flac16(d / "mix.flac", r.mix, SR)
    pcm, _ = audio_io.read_pcm16(d / "mix.flac")
    synth.encode_mp3(d / "mix.flac", d / "mix.320.mp3", 320)
    truth = {
        "format": "m2m-chart/0.1",
        "comment": f"Track S 808 case {case.id} (m2m.synth_808 {GENERATOR_VERSION}).",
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
                "decoder": "none (lossless original written by m2m.synth_808)",
            },
        },
        "sync_convention": {
            "reference": "attack_start",
            "bias_ms": 0,
            "note": "Ground truth: the first sample of each synthesized sound (an 808's tone).",
        },
        "tempo_map": r.tempo_map,
        "sections": r.sections,
        "events": synth.truth_events(r.notes, r.tempo_map),
        "charts": [],
        "provenance": {
            "pipeline": {
                "name": "m2m.synth_808",
                "version": GENERATOR_VERSION,
                "profile": "tier_a_808",
                "config_sha256": sha256_json(asdict(case)),
            },
            "models": {
                "truth.synth": {
                    "name": "m2m track S 808 generator",
                    "version": GENERATOR_VERSION,
                    "role": "ground truth",
                    "license": "MIT",
                }
            },
            "created_utc": synth.GENERATED_UTC,
        },
    }
    errors = validate(truth, strict=True, snap_tolerance_ms=synth.TAU_MS)
    if errors:
        raise AssertionError(f"truth for {case.id} does not validate: {errors[:5]}")
    write_json(d / "truth.chart.json", truth)
    info = {
        "id": case.id,
        "generator_version": GENERATOR_VERSION,
        "spec": asdict(case),
        "n_events": len(truth["events"]),
        "n_kicks": sum(1 for e in truth["events"] if e["class"] == "kick"),
        "duration_s": pcm.shape[0] / SR,
        **r.info,
    }
    write_json(d / "case.json", info)
    return info


def generate(root: Path, cases=CASES, log=print) -> dict:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    items, summaries = [], {}
    for case in cases:
        log(f"  {case.id}")
        info = generate_case(case, root)
        summaries[case.id] = {k: info[k] for k in ("n_events", "n_kicks", "duration_s")}
        for variant, fname in VARIANTS.items():
            items.append(
                {
                    "id": f"{case.id}/{variant}",
                    "case": case.id,
                    "variant": variant,
                    "file": f"{case.id}/{fname}",
                    "truth": f"{case.id}/truth.chart.json",
                    "kind": "song",
                    "soft": False,
                }
            )
    index = {
        "dataset": f"tier_a_808@{GENERATOR_VERSION}",
        "tier": "A",
        "generator_version": GENERATOR_VERSION,
        "cases": summaries,
        "items": items,
        "items_sha256": synth.items_sha256(i["id"] for i in items),
    }
    write_json(root / "index.json", index)
    return index
