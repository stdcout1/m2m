"""Tier B for split charts: Slakh excerpts with per-instrument note truth (track SPLIT).

Two flavours, one builder:

- `build`: `tier_b_slakh_split`, the 20 BabySlakh songs (16 kHz, upsampled; below).
- `build-test`: `tier_b_slakh_test_split`, a seeded subset of Slakh2100-redux's test split at
  its native 44.1 kHz (Zenodo record 4599666, CC BY 4.0, streamed once and only `test/`
  kept: shared/datasets/slakh2100_redux_test_raw). Basic Pitch (Bittner et al., ICASSP 2022)
  trained on Slakh's redux train split and tested on its test split, so these songs are out
  of its training; BabySlakh's are in Slakh's train split. The test split's songs are shuffled
  with a fixed seed and built in that order until N excerpts pass; an excerpt must hold drums,
  bass, and guitar or piano with at least MIN_PART_NOTES onsets each (REQUIRED_PARTS). No
  resampling (`upsample` is the identity at 44.1 kHz). Everything else is the same.

BabySlakh (Zenodo record 4603870, CC BY 4.0; Manilow, Wichern, Seetharaman and Le Roux,
"Cutting Music Source Separation Some Slakh", WASPAA 2019) is the first 20 songs of
Slakh2100: Lakh MIDI files rendered one instrument per stem with sampled instruments, 16 kHz
mono, the mix the sum of its stems (checked here: residual -54 to -60 dB, 16-bit rounding).
Every stem comes with its MIDI, so each instrument's note onsets are known up to the renderer.
It is already in shared/datasets/babyslakh_16k (track T fetched it for tempo).

`build` turns each song into one item laid out like Tier A:

- a SECONDS-long excerpt that starts LEAD_IN_S before a bar line: the window holding the
  most parts (drums, bass, guitar, piano, other) with at least MIN_PART_NOTES onsets, then
  the most onsets; FADE_S fades at both ends;
- upsampled to 44.1 kHz (scipy resample_poly, linear phase, delay compensated), so every
  sample-domain setting of the pipeline (n_fft 512, the calibrated biases) means what it was
  calibrated for. The content stays band-limited at 8 kHz, BabySlakh's rate: hi-hats and
  cymbals lose their top, which hurts drum classification, not timing truth;
- stems/<part>.flac: the sum of the song's stems of that part (Slakh inst_class Drums ->
  drums, Bass -> bass, Guitar -> guitar, Piano -> piano, every other class -> other), so
  `--oracle stems` gives the true parts; mix.flac is their sum;
- truth.chart.json: the MIDI tempo map (beat 0 on the excerpt's first bar line) and one event
  per note-on inside the excerpt (not within EDGE_S of either end); drums by the General MIDI
  percussion map (kick, snare, hihat, tom, cymbal; pedal hi-hat and hand percussion are left
  out and counted in case.json), every other part class "note" with pitch_midi and duration.
  Since 0.2.0 a note held past the excerpt ends at its last sample, as a chart's does (lattice
  step 5, `truth_length`); case.json `lengths_cut_at_end` counts them per part. Before, 183
  BabySlakh notes ran up to 7.2 s past their excerpts (track E), and a hold could match only
  because both it and its truth ran past the audio.

Alignment, per Slakh stem (one rendered instrument). A sampled instrument's sound does not
start exactly at its note-on (renderer latency, sample pre-roll). Each stem gets one constant
shift, measured on the isolated stem against its own MIDI: the median distance from note-on to
audible start over isolated notes (`attack_start_offsets`), or, with fewer than MIN_ISOLATED
of those, m2m.egmd's flux-peak method. How well one constant fits is the MAD of those
distances: a stem within MAX_STEM_MAD_MS is `truth.slakh` (timing_confidence 1); a stem that
scatters more (pads, bowed strings, legato lines, velocity-dependent samples) is
`truth.slakh_loose` (0.5); a stem with no estimate keeps the note-on, `truth.slakh_unaligned`
(0). Timing statistics at 5 and 10 ms should use truth.slakh events only. Every event's
`raw_sample` is the plain note-on time; case.json records both measurements per stem.

Checks. Every stem's MIDI must share one clock (the stems' files were re-saved by the
dataset's tools; their tempo values can differ from all_src.mid's by a microsecond per
quarter note, at most 0.44 ms of drift over these songs, recorded as clock_check). A stem
with audio and MIDI is used whatever metadata.yaml says: BabySlakh's audio_rendered and
midi_saved flags are false for stems whose files exist and sound (Track00001 S07, S08); the
flags are copied into case.json. A stem silent in the excerpt gives no truth.

Usage: python -m m2m.tier_b_slakh_split build [SRC] [OUT]
       python -m m2m.tier_b_slakh_split build-test [SRC] [OUT] [--n 32] [--seed 2100]
"""

from __future__ import annotations

import argparse
import random
import shutil
import struct
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml
from scipy.signal import resample_poly

from m2m import audio as audio_io
from m2m import dsp, lattice, synth
from m2m.jsonio import sha256_file, sha256_json, write_json
from m2m.paths import datasets_dir
from m2m.timebase import fraction_to_beat
from m2m.validate import validate

BUILDER_VERSION = "0.2.0"
LICENSE = "CC-BY-4.0"
SOURCE = (
    "BabySlakh (Zenodo record 4603870, https://zenodo.org/records/4603870), the first 20 "
    "songs of Slakh2100 (Manilow et al., WASPAA 2019), CC BY 4.0"
)
SOURCE_TEST = (
    "Slakh2100-redux, test split (Zenodo record 4599666, https://zenodo.org/records/4599666; "
    "Manilow et al., WASPAA 2019), 44.1 kHz FLAC, CC BY 4.0"
)
SR = 44100
SECONDS = 60.0
LEAD_IN_S = 1.0
FADE_S = 0.02
EDGE_S = 0.1
MIN_PART_NOTES = 16
PARTS = ("drums", "bass", "guitar", "piano", "other")
PART_OF_CLASS = {"Drums": "drums", "Bass": "bass", "Guitar": "guitar", "Piano": "piano"}
# The lattice's envelope peak minus the true attack on Tier A's exact drums (flux n_fft 512,
# 1 ms hop): m2m.egmd.TIER_A_DRUM_PEAK_MS, measured with m2m.timing_source.
REFERENCE_PEAK_MS = -3.472
MAX_STEM_MAD_MS = 3.0
MAX_STEM_SHIFT_MS = 30.0
MIN_ALIGN_NOTES = 8
MIN_ISOLATED = 6
SILENT_PEAK = 1e-4  # a stem quieter than this in the excerpt gives no truth
ISOLATION_DB = 20.0
# Event source per stem alignment status (see the module docstring).
TRUTH_SOURCE = {
    "aligned": "truth.slakh",
    "loose": "truth.slakh_loose",
    "unaligned": "truth.slakh_unaligned",
}
TIMING_CONFIDENCE = {"truth.slakh": 1.0, "truth.slakh_loose": 0.5, "truth.slakh_unaligned": 0.0}

# General MIDI percussion key map -> chart classes (the classes ADTOF and Tier A use).
GM_DRUMS = {
    35: "kick",
    36: "kick",
    37: "snare",
    38: "snare",
    39: "snare",
    40: "snare",
    41: "tom",
    43: "tom",
    45: "tom",
    47: "tom",
    48: "tom",
    50: "tom",
    42: "hihat",
    46: "hihat",
    49: "cymbal",
    51: "cymbal",
    52: "cymbal",
    53: "cymbal",
    55: "cymbal",
    57: "cymbal",
    59: "cymbal",
}
GM_DRUMS_LEFT_OUT = {44: "pedal hi-hat (a quiet chick, not a chartable hit)"}


# ------------------------------------------------------------------------------------ #
# MIDI
# ------------------------------------------------------------------------------------ #


@dataclass(frozen=True)
class MidiNote:
    on: int  # ticks
    off: int
    pitch: int
    velocity: int


def _vlq(data: bytes, i: int) -> tuple[int, int]:
    v = 0
    while True:
        b = data[i]
        i += 1
        v = (v << 7) | (b & 0x7F)
        if not b & 0x80:
            return v, i


def parse_midi(path: Path) -> dict:
    """Division, tempo changes, time signatures and paired notes of a standard MIDI file.

    A note-on with velocity 0 is a note-off; an unpaired note ends at the next note-on of the
    same pitch and channel, or at the file's last tick."""
    data = Path(path).read_bytes()
    if data[:4] != b"MThd":
        raise ValueError(f"{path}: not a MIDI file")
    hlen = struct.unpack(">I", data[4:8])[0]
    _fmt, ntrk, division = struct.unpack(">HHH", data[8:14])
    if division & 0x8000:
        raise ValueError(f"{path}: SMPTE time division is not supported")
    i = 8 + hlen
    tempos, sigs, notes = [], [], []
    last_tick = 0
    for _ in range(ntrk):
        if data[i : i + 4] != b"MTrk":
            raise ValueError(f"{path}: bad track chunk")
        tlen = struct.unpack(">I", data[i + 4 : i + 8])[0]
        j, end = i + 8, i + 8 + tlen
        tick, status = 0, 0
        open_notes: dict[tuple[int, int], list[tuple[int, int]]] = {}
        while j < end:
            delta, j = _vlq(data, j)
            tick += delta
            b = data[j]
            if b == 0xFF:
                mtype = data[j + 1]
                n, j = _vlq(data, j + 2)
                body = data[j : j + n]
                j += n
                if mtype == 0x51 and n == 3:
                    tempos.append((tick, int.from_bytes(body, "big")))
                elif mtype == 0x58 and n >= 2:
                    sigs.append((tick, body[0], body[1]))
                elif mtype == 0x2F:
                    break
                continue
            if b in (0xF0, 0xF7):
                n, j = _vlq(data, j + 1)
                j += n
                continue
            if b & 0x80:
                status = b
                j += 1
            kind, ch = status & 0xF0, status & 0x0F
            nbytes = 1 if kind in (0xC0, 0xD0) else 2
            args = data[j : j + nbytes]
            j += nbytes
            if kind in (0x80, 0x90) and len(args) == 2:
                key = (ch, args[0])
                if kind == 0x90 and args[1] > 0:
                    stack = open_notes.setdefault(key, [])
                    if stack:  # re-struck before its note-off: the old note ends here
                        on, vel = stack.pop(0)
                        notes.append(MidiNote(on, tick, args[0], vel))
                    stack.append((tick, args[1]))
                elif open_notes.get(key):
                    on, vel = open_notes[key].pop(0)
                    notes.append(MidiNote(on, tick, args[0], vel))
        last_tick = max(last_tick, tick)
        for (_ch, pitch), stack in open_notes.items():
            for on, vel in stack:
                notes.append(MidiNote(on, max(tick, on + 1), pitch, vel))
        i = end
    notes.sort(key=lambda n: (n.on, n.pitch, n.off))
    return {
        "division": division,
        "tempos": tempos,
        "sigs": sigs,
        "notes": notes,
        "last_tick": last_tick,
    }


class TickClock:
    """Exact seconds (Fraction) of a tick under a MIDI tempo map."""

    def __init__(self, tempos: list[tuple[int, int]], division: int):
        tempos = sorted(tempos)
        if not tempos or tempos[0][0] != 0:
            tempos = [(0, 500000), *tempos]
        clean: list[tuple[int, int]] = []
        for t, us in tempos:  # a later event at the same tick wins
            if clean and clean[-1][0] == t:
                clean[-1] = (t, us)
            else:
                clean.append((t, us))
        self.division = division
        self.tempos = clean
        self.starts = [Fraction(0)]
        for (t0, us0), (t1, _) in zip(clean[:-1], clean[1:], strict=True):
            self.starts.append(self.starts[-1] + Fraction(t1 - t0, division) * Fraction(us0, 10**6))

    def seconds(self, tick: int) -> Fraction:
        k = 0
        while k + 1 < len(self.tempos) and self.tempos[k + 1][0] <= tick:
            k += 1
        t0, us = self.tempos[k]
        return self.starts[k] + Fraction(tick - t0, self.division) * Fraction(us, 10**6)

    def tick_at(self, seconds: Fraction) -> Fraction:
        k = 0
        while k + 1 < len(self.tempos) and self.starts[k + 1] <= seconds:
            k += 1
        t0, us = self.tempos[k]
        return t0 + (seconds - self.starts[k]) * self.division * 10**6 / us


def bar_entries(sigs, division: int) -> list[tuple[int, int]]:
    """(tick, beats per bar) entries; map beats are quarter notes."""
    sigs = sorted(sigs) or [(0, 4, 2)]
    if sigs[0][0] != 0:
        sigs = [(0, 4, 2), *sigs]
    entries: list[tuple[int, int]] = []
    for t, nn, dd in sigs:
        bpb = Fraction(nn * 4, 2**dd)
        if bpb.denominator != 1:
            raise ValueError(f"time signature {nn}/{2**dd}: fractional bar length")
        if entries and entries[-1][0] == t:
            entries[-1] = (t, int(bpb))
        else:
            entries.append((t, int(bpb)))
    return entries


def bar_lines(entries: list[tuple[int, int]], division: int, last_tick: int) -> list[int]:
    lines, k, tick = [], 0, 0
    while tick <= last_tick:
        while k + 1 < len(entries) and entries[k + 1][0] <= tick:
            k += 1
        lines.append(tick)
        tick += entries[k][1] * division
    return lines


# ------------------------------------------------------------------------------------ #
# Flavours
# ------------------------------------------------------------------------------------ #


@dataclass(frozen=True)
class Flavour:
    dataset: str  # dataset name (index.json, provenance profile)
    label: str  # in each truth file's comment
    source: str
    note: str  # index.json note
    ext: str  # audio files: "wav" (BabySlakh) or "flac" (Slakh2100)
    # Each group needs at least one part with MIN_PART_NOTES onsets in the excerpt.
    required: tuple[tuple[str, ...], ...] = ()


BABYSLAKH = Flavour(
    dataset="tier_b_slakh_split",
    label="BabySlakh",
    source=SOURCE,
    note="Audio upsampled from 16 kHz: no content above 8 kHz. Event source says how "
    "well its stem's audio start is known: truth.slakh (aligned, MAD <= 3 ms), "
    "truth.slakh_loose, truth.slakh_unaligned (case.json, stems).",
    ext="wav",
)
REQUIRED_PARTS = (("drums",), ("bass",), ("guitar", "piano"))
SLAKH_TEST = Flavour(
    dataset="tier_b_slakh_test_split",
    label="Slakh2100-redux test split",
    source=SOURCE_TEST,
    note="Native 44.1 kHz. Songs from Slakh2100-redux's test split, out of Basic Pitch's "
    "training, shuffled with a fixed seed (selection). Event source says how well its "
    "stem's audio start is known: truth.slakh (aligned, MAD <= 3 ms), truth.slakh_loose, "
    "truth.slakh_unaligned (case.json, stems).",
    ext="flac",
    required=REQUIRED_PARTS,
)


# Songs
# ------------------------------------------------------------------------------------ #


@dataclass
class Stem:
    sid: str
    part: str
    inst_class: str
    program: int
    is_drum: bool
    notes: list[MidiNote]
    wav: Path
    flags: dict  # metadata.yaml's audio_rendered / midi_saved / plugin_name, as recorded


def part_of(meta: dict) -> str:
    if meta.get("is_drum"):
        return "drums"
    return PART_OF_CLASS.get(str(meta.get("inst_class", "")).strip(), "other")


def clock_drift_ms(a: TickClock, b: TickClock, last_tick: int) -> float:
    """Largest difference between two clocks' seconds, over their tempo changes and the
    last tick (both are piecewise linear in ticks, so the extremes sit there)."""
    ticks = {0, last_tick, *(t for t, _ in a.tempos), *(t for t, _ in b.tempos)}
    return max(abs(float(a.seconds(t) - b.seconds(t))) for t in ticks) * 1000.0


def load_song(track_dir: Path, ext: str = "wav") -> tuple[dict, list[Stem], TickClock, int, dict]:
    """Metadata, stems, the stems' clock, division, and the clock check.

    The stem MIDI files are what was rendered (all_src.mid is the Lakh original). They were
    re-saved by the dataset's tools: their tempo values can differ from all_src.mid's by a
    microsecond per quarter note and drop a duplicate tempo event. Every stem must share one
    clock; that clock times the notes and the excerpt's tempo map, and its drift from
    all_src.mid's is recorded."""
    meta = yaml.safe_load((track_dir / "metadata.yaml").read_text())
    allsrc = parse_midi(track_dir / "all_src.mid")
    clock: TickClock | None = None
    stems = []
    for sid, m in sorted(meta["stems"].items()):
        wav, mid = track_dir / "stems" / f"{sid}.{ext}", track_dir / "MIDI" / f"{sid}.mid"
        if not (wav.exists() and mid.exists()):
            continue
        midi = parse_midi(mid)
        if midi["division"] != allsrc["division"]:
            raise ValueError(f"{mid}: division differs from all_src.mid")
        c = TickClock(midi["tempos"], midi["division"])
        if clock is None:
            clock = c
        elif c.tempos != clock.tempos:
            raise ValueError(f"{mid}: tempo map differs from the other stems'")
        stems.append(
            Stem(
                sid,
                part_of(m),
                str(m.get("inst_class", "")),
                int(m.get("program_num", -1)),
                bool(m.get("is_drum")),
                midi["notes"],
                wav,
                {k: m.get(k) for k in ("audio_rendered", "midi_saved", "plugin_name")},
            )
        )
    if clock is None:
        raise ValueError("no stem with both audio and MIDI")
    ref = TickClock(allsrc["tempos"], allsrc["division"])
    check = {
        "stem_tempos": len(clock.tempos),
        "all_src_tempos": len(ref.tempos),
        "all_src_drift_ms": round(clock_drift_ms(clock, ref, allsrc["last_tick"]), 4),
    }
    return meta, stems, clock, allsrc["division"], check


def chartable(stem: Stem, note: MidiNote) -> str | None:
    """Truth class of a note, or None when it is left out."""
    if stem.part != "drums":
        return "note"
    return GM_DRUMS.get(note.pitch)


def choose_window(
    stems: list[Stem], clock: TickClock, lines: list[int], src_sr: int, n_src: int
) -> tuple[int, dict]:
    """The bar line (tick) the excerpt's beat 0 sits on, and the score that chose it."""
    length = Fraction(n_src, src_sr)
    onsets: dict[str, list[Fraction]] = {p: [] for p in PARTS}
    for st in stems:
        for nt in st.notes:
            if chartable(st, nt):
                onsets[st.part].append(clock.seconds(nt.on))
    for p in onsets:
        onsets[p] = sorted(set(onsets[p]))
    best, best_key, best_info = None, None, {}
    for tick in lines:
        b0 = clock.seconds(tick)
        start = b0 - Fraction(LEAD_IN_S)
        end = start + Fraction(SECONDS)
        if start < 0 or end > length:
            continue
        lo, hi = start + Fraction(EDGE_S), end - Fraction(EDGE_S)
        counts = {p: sum(1 for t in onsets[p] if lo <= t < hi) for p in PARTS}
        n_parts = sum(1 for p in PARTS if counts[p] >= MIN_PART_NOTES)
        pitched = sum(counts[p] for p in PARTS if p != "drums")
        key = (n_parts, pitched + counts["drums"])
        if best_key is None or key > best_key:
            best, best_key = tick, key
            best_info = {"part_onsets": counts, "parts_with_notes": n_parts}
    if best is None:
        raise ValueError("song shorter than one excerpt")
    return best, best_info


def upsample(x: np.ndarray, src_sr: int) -> np.ndarray:
    from math import gcd

    g = gcd(SR, src_sr)
    return resample_poly(x, SR // g, src_sr // g)


def fades(n: int) -> np.ndarray:
    w = np.ones(n)
    k = max(1, int(round(FADE_S * SR)))
    ramp = np.linspace(0.0, 1.0, k, endpoint=False)
    w[:k] *= ramp
    w[n - k :] *= ramp[::-1]
    return w


def _median_mad(d: list[float]) -> tuple[float, float]:
    med = float(np.median(d))
    return med, float(np.median(np.abs(np.asarray(d) - med)))


def flux_peak_offsets(x: np.ndarray, note_samples: list[int]) -> list[float]:
    """Onset-envelope peak minus note-on (ms) per note (m2m.egmd's method): the lattice's
    flux envelope, its maximum within +-30 ms, parabolic interpolation."""
    from m2m.timing_source import DEFAULTS, EnvelopeBank

    env = EnvelopeBank(x, SR, DEFAULTS).envelope(None)
    d = []
    for s in sorted(set(note_samples)):
        hit = dsp.refine_peak(env, s, 30.0 * SR / 1000)
        if hit is not None:
            d.append((hit[0] - s) * 1000.0 / SR)
    return d


def attack_start_offsets(x: np.ndarray, note_samples: list[int]) -> list[float]:
    """Audible start minus note-on (ms) of each isolated note.

    A note is isolated when the stem's power in [-40, -10] ms is ISOLATION_DB under the
    note's peak (1 ms trailing RMS within [-10, +60] ms). Its start is the first sample in
    that window whose trailing RMS reaches 10 % of the peak amplitude, and at least 10 dB
    above the pre-level. Unlike an envelope peak, this does not move with the attack's
    length: a 10 ms linear attack crosses 10 % 1 ms after it starts."""
    w = max(1, round(SR / 1000))
    c = np.concatenate([[0.0], np.cumsum(x * x)])
    p = np.empty(len(x))
    idx = np.arange(len(x))
    lo = np.maximum(0, idx - w + 1)
    p[:] = (c[idx + 1] - c[lo]) / (idx + 1 - lo)
    ms = SR / 1000.0
    d = []
    for s in sorted(set(note_samples)):
        a, b = int(s - 40 * ms), int(s - 10 * ms)
        e = int(s + 60 * ms)
        if a < 0 or e > len(x):
            continue
        pre = float(np.mean(p[a:b]))
        seg = p[b:e]
        k = int(np.argmax(seg))
        peak = float(seg[k])
        if peak <= 0 or 10 * np.log10(peak / max(pre, 1e-20)) < ISOLATION_DB:
            continue
        thr = max(0.01 * peak, 10.0 * pre)
        hit = np.nonzero(seg[: k + 1] >= thr)[0]
        if len(hit):
            d.append((b + int(hit[0]) - s) / ms)
    return d


def stem_alignment(x: np.ndarray, note_samples: list[int]) -> dict:
    """The constant shift (note-on to audible start) of one isolated stem, and how well a
    constant describes it. Measured from attack starts of isolated notes when there are
    MIN_ISOLATED of them; else from flux-envelope peaks (m2m.egmd's method: median peak
    distance minus REFERENCE_PEAK_MS, which moves with the attack's shape). Both are
    recorded."""
    out: dict = {}
    st = attack_start_offsets(x, note_samples)
    pk = flux_peak_offsets(x, note_samples)
    if st:
        med, mad = _median_mad(st)
        out["attack_start"] = {"n": len(st), "median_ms": round(med, 3), "mad_ms": round(mad, 3)}
    if pk:
        med, mad = _median_mad(pk)
        out["flux_peak"] = {
            "n": len(pk),
            "median_ms": round(med, 3),
            "mad_ms": round(mad, 3),
            "shift_ms": round(med - REFERENCE_PEAK_MS, 3),
        }
    if len(st) >= MIN_ISOLATED:
        out.update(method="attack_start", shift_ms=out["attack_start"]["median_ms"])
        out["mad_ms"] = out["attack_start"]["mad_ms"]
    elif len(pk) >= MIN_ALIGN_NOTES:
        out.update(method="flux_peak", shift_ms=out["flux_peak"]["shift_ms"])
        out["mad_ms"] = out["flux_peak"]["mad_ms"]
    else:
        out.update(method=None, shift_ms=None, mad_ms=None)
    return out


def tempo_map_doc(clock: TickClock, entries, b0_tick: int, start_s: Fraction, n: int) -> dict:
    div = clock.division

    def sample_of(tick: int) -> int:
        return round((clock.seconds(tick) - start_s) * SR)

    end_tick = b0_tick
    while sample_of(end_tick + div) <= n - 1:
        end_tick += div
    if end_tick == b0_tick:
        raise ValueError("excerpt holds no whole beat")
    anchor_ticks = [b0_tick, *[t for t, _ in clock.tempos if b0_tick < t < end_tick], end_tick]
    anchors = []
    for t in anchor_ticks:
        anchors.append(
            {"beat": fraction_to_beat(Fraction(t - b0_tick, div)), "sample": sample_of(t)}
        )
    for a, b in zip(anchors[:-1], anchors[1:], strict=True):
        db = Fraction(b["beat"][0]) + Fraction(b["beat"][1], b["beat"][2])
        db -= Fraction(a["beat"][0]) + Fraction(a["beat"][1], a["beat"][2])
        a["display_bpm"] = f"{60 * SR * float(db) / (b['sample'] - a['sample']):.3f}"
    sigs = []
    for t, bpb in entries:
        if t <= b0_tick:
            sigs = [{"beat": [0, 0, 1], "numerator": bpb, "denominator": 4}]
        elif t < end_tick:
            if (t - b0_tick) % div:
                raise ValueError("time signature change off a beat")
            sigs.append(
                {
                    "beat": fraction_to_beat(Fraction(t - b0_tick, div)),
                    "numerator": bpb,
                    "denominator": 4,
                }
            )
    return {
        "kind": "piecewise_constant",
        "anchors": anchors,
        "time_signatures": sigs,
        "confidence": 1.0,
        "warnings": [],
    }


def truth_length(
    snapper: lattice.Snapper, beat: Fraction, sample: int, duration: int, divisor: int
) -> tuple[int, Fraction] | None:
    """A truth note's length and end_beat, cut at the excerpt's last sample the way the lattice
    cuts a chart's (lattice step 5; `snapper` built with the excerpt's num_samples): a note
    held past the excerpt ends at its last sample. None if nothing is left to hold."""
    dur = int(duration)
    if snapper.last is not None:
        dur = min(dur, snapper.last - sample)
    end = snapper.end_beat(beat, sample + dur, divisor) if dur > 0 else None
    return None if end is None else (dur, end)


def missing_groups(part_onsets: dict[str, int], required) -> list[str]:
    """The required part groups with no part reaching MIN_PART_NOTES onsets ("guitar or piano")."""
    return [
        " or ".join(group)
        for group in required
        if max(part_onsets.get(p, 0) for p in group) < MIN_PART_NOTES
    ]


def build_case(track_dir: Path, out_root: Path, flav: Flavour = BABYSLAKH) -> dict:
    meta, stems, clock, div, clock_check = load_song(track_dir, flav.ext)
    info = sf.info(str(track_dir / f"mix.{flav.ext}"))
    src_sr, n_src = int(info.samplerate), int(info.frames)
    allsrc = parse_midi(track_dir / "all_src.mid")
    entries = bar_entries(allsrc["sigs"], div)
    lines = bar_lines(entries, div, allsrc["last_tick"])
    b0_tick, window = choose_window(stems, clock, lines, src_sr, n_src)
    lacking = missing_groups(window["part_onsets"], flav.required)
    if lacking:
        raise ValueError(f"excerpt lacks {', '.join(lacking)} ({window['part_onsets']})")
    start_s = clock.seconds(b0_tick) - Fraction(LEAD_IN_S)
    src_a = int(round(start_s * src_sr))
    src_n = int(round(Fraction(SECONDS) * src_sr))
    n = int(round(Fraction(SECONDS) * SR))
    case_id = track_dir.name
    d = out_root / case_id
    w = fades(n)

    # Parts: sum of each part's stems, upsampled, faded identically.
    parts = {p: np.zeros(n) for p in PARTS}
    per_stem = []
    truth_rows = []
    left_out: dict[str, int] = {}
    for st in stems:
        x, sr_ = sf.read(str(st.wav), dtype="float64", always_2d=False)
        if sr_ != src_sr:
            raise ValueError(f"{st.wav}: sample rate {sr_}, mix {src_sr}")
        if x.ndim > 1:
            x = x.mean(axis=1)
        seg = np.zeros(src_n)
        piece = x[src_a : src_a + src_n]
        seg[: len(piece)] = piece
        y = upsample(seg, src_sr)[:n]
        if len(y) < n:
            y = np.pad(y, (0, n - len(y)))
        y = y * w
        parts[st.part] += y
        silent = float(np.max(np.abs(y))) < SILENT_PEAK
        # Notes inside the excerpt, in canonical samples (plain note-on times).
        rows = []
        for nt in st.notes:
            t = clock.seconds(nt.on) - start_s
            if not (Fraction(EDGE_S) <= t < Fraction(SECONDS) - Fraction(EDGE_S)):
                continue
            cls = chartable(st, nt)
            if silent:
                left_out["silent stem"] = left_out.get("silent stem", 0) + 1
                continue
            if cls is None:
                why = GM_DRUMS_LEFT_OUT.get(nt.pitch, "hand percussion or effect")
                left_out[f"{nt.pitch}: {why}"] = left_out.get(f"{nt.pitch}: {why}", 0) + 1
                continue
            s = int(round(t * SR))
            row = {
                "midi_sample": s,
                "stem": st.part,
                "class": cls,
                "strength": min(1.0, nt.velocity / 127),
                "slakh_stem": st.sid,
            }
            if st.part != "drums":
                row["pitch_midi"] = nt.pitch
                off = clock.seconds(nt.off) - start_s
                row["duration_samples"] = max(1, int(round(off * SR)) - s)
            rows.append(row)
        al = (
            stem_alignment(y, [r["midi_sample"] for r in rows])
            if rows
            else {"method": None, "shift_ms": None, "mad_ms": None}
        )
        shiftable = al["shift_ms"] is not None and abs(al["shift_ms"]) <= MAX_STEM_SHIFT_MS
        status = (
            "unaligned"
            if not shiftable
            else ("aligned" if al["mad_ms"] <= MAX_STEM_MAD_MS else "loose")
        )
        shift = int(round(al["shift_ms"] * SR / 1000)) if shiftable else 0
        reason = None
        if rows and status == "unaligned":
            if al["shift_ms"] is None:
                reason = "too few notes to align"
            else:
                reason = f"shift {al['shift_ms']:.1f} ms beyond {MAX_STEM_SHIFT_MS:g} ms"
        elif rows and status == "loose":
            reason = f"{al['method']} offsets scatter {al['mad_ms']:.1f} ms (MAD)"
        for r in rows:
            r["sample"] = r["midi_sample"] + shift
            r["source"] = TRUTH_SOURCE[status]
        truth_rows += [r for r in rows if 0 <= r["sample"] < n]
        per_stem.append(
            {
                "stem": st.sid,
                "part": st.part,
                "inst_class": st.inst_class,
                "program": st.program,
                **st.flags,
                "peak": round(float(np.max(np.abs(y))), 6),
                "n_events": len(rows),
                "alignment": al,
                "status": status,
                "applied_samples": shift,
                **({"reason": reason} if reason else {}),
            }
        )

    mix = sum(parts.values())
    peak = float(np.max(np.abs(mix)))
    gain = min(1.0, 0.98 / peak) if peak > 0 else 1.0  # BabySlakh mixes peak near 0.89
    d.mkdir(parents=True, exist_ok=True)
    present = []
    for p in PARTS:
        if np.max(np.abs(parts[p])) > 0:
            audio_io.write_flac16(d / "stems" / f"{p}.flac", parts[p] * gain, SR)
            present.append(p)
    audio_io.write_flac16(d / "mix.flac", mix * gain, SR)
    pcm, _ = audio_io.read_pcm16(d / "mix.flac")

    tm_doc = tempo_map_doc(clock, entries, b0_tick, start_s, n)
    truth_rows.sort(
        key=lambda e: (e["sample"], e["stem"], e["class"], e.get("pitch_midi", -1), e["slakh_stem"])
    )
    snapper = lattice.Snapper(tm_doc, SR, lattice.settings(None), n)
    snaps = snapper.snap_all([e["sample"] for e in truth_rows])
    events = []
    clipped: dict[str, int] = {}
    for i, (e, (beat, dv, residual, on_grid)) in enumerate(zip(truth_rows, snaps, strict=True)):
        ev = {
            "id": f"t{i:05d}",
            "sample": e["sample"],
            "raw_sample": e["midi_sample"],
            "beat": fraction_to_beat(beat),
            "snap_divisor": dv,
            "residual_samples": residual,
            "on_grid": on_grid,
        }
        if e.get("duration_samples"):
            held = truth_length(snapper, beat, e["sample"], e["duration_samples"], dv)
            if held is None or held[0] < e["duration_samples"]:
                clipped[e["stem"]] = clipped.get(e["stem"], 0) + 1
            if held is not None:
                ev["duration_samples"] = held[0]
                ev["end_beat"] = fraction_to_beat(held[1])
        ev.update({"stem": e["stem"], "class": e["class"]})
        if e.get("pitch_midi") is not None:
            ev["pitch_midi"] = int(e["pitch_midi"])
        ev.update(
            {
                "strength": float(e["strength"]),
                "confidence": 1.0,
                "timing_confidence": TIMING_CONFIDENCE[e["source"]],
                "timing_source": "detector",
                "source": e["source"],
            }
        )
        events.append(ev)
    truth = {
        "format": "m2m-chart/0.1",
        "comment": f"Tier B (track SPLIT) case {case_id}: a {SECONDS:g} s {flav.label} excerpt "
        f"(m2m.tier_b_slakh_split {BUILDER_VERSION}). Times are the stems' MIDI note-ons, each "
        "aligned stem shifted by its measured constant (case.json); raw_sample is the note-on.",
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
                "decoder": "none (lossless excerpt written by m2m.tier_b_slakh_split)",
            },
        },
        "sync_convention": {
            "reference": "attack_start",
            "bias_ms": 0,
            "note": "MIDI note-on of each Slakh stem plus the stem's measured constant offset "
            "(attack start of a sharp sound with the same envelope peaks); unaligned stems: the "
            "note-on.",
        },
        "tempo_map": tm_doc,
        "sections": [],
        "events": events,
        "charts": [],
        "provenance": {
            "pipeline": {
                "name": "m2m.tier_b_slakh_split",
                "version": BUILDER_VERSION,
                "profile": flav.dataset,
                "config_sha256": sha256_json(
                    {"case": case_id, "seconds": SECONDS, "lead_in": LEAD_IN_S, "b0": b0_tick}
                ),
            },
            "models": {
                "truth.slakh": {
                    "name": "Slakh2100 MIDI, stem aligned",
                    "version": BUILDER_VERSION,
                    "role": "ground truth",
                    "license": LICENSE,
                },
                "truth.slakh_loose": {
                    "name": "Slakh2100 MIDI, stem shifted, attacks scatter (timing approximate)",
                    "version": BUILDER_VERSION,
                    "role": "ground truth",
                    "license": LICENSE,
                },
                "truth.slakh_unaligned": {
                    "name": "Slakh2100 MIDI note-on (stem not aligned: too few clear attacks)",
                    "version": BUILDER_VERSION,
                    "role": "ground truth",
                    "license": LICENSE,
                },
            },
            "created_utc": synth.GENERATED_UTC,
        },
    }
    errors = validate(truth, strict=True, snap_tolerance_ms=synth.TAU_MS)
    if errors:
        raise AssertionError(f"truth for {case_id} does not validate: {errors[:5]}")
    write_json(d / "truth.chart.json", truth)
    counts: dict[str, int] = {}
    for e in events:
        k = f"{e['stem']}:{e['class']}"
        counts[k] = counts.get(k, 0) + 1
    case = {
        "id": case_id,
        "builder_version": BUILDER_VERSION,
        "source_track": track_dir.name,
        "uuid": meta.get("UUID"),
        "lmd_midi": meta.get("lmd_midi_dir"),
        "excerpt": {
            "start_s_in_song": float(start_s),
            "seconds": SECONDS,
            "beat0_tick": b0_tick,
            "lead_in_s": LEAD_IN_S,
            **window,
        },
        "gain": gain,
        "clock_check": clock_check,
        "parts_present": present,
        "stems": per_stem,
        "stem_status": {
            k: [s["stem"] for s in per_stem if s["n_events"] and s["status"] == k]
            for k in ("aligned", "loose", "unaligned")
        },
        "events_by_part_class": dict(sorted(counts.items())),
        "lengths_cut_at_end": dict(sorted(clipped.items())),
        "left_out_drum_notes": dict(sorted(left_out.items())),
        "files": {
            p.relative_to(d).as_posix(): sha256_file(p) for p in sorted(d.rglob("*")) if p.is_file()
        },
    }
    write_json(d / "case.json", case)
    return case


def build(
    src: Path,
    out_root: Path,
    log=print,
    flav: Flavour = BABYSLAKH,
    order: list[str] | None = None,
    n: int | None = None,
    selection: dict | None = None,
) -> dict:
    """Build every song of SRC (BabySlakh), or the songs named in `order`, in that order,
    until `n` excerpts pass (the test flavour)."""
    src, out_root = Path(src), Path(out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    items, cases, skipped = [], {}, {}
    tracks = sorted(p for p in src.iterdir() if p.is_dir() and (p / "all_src.mid").exists())
    if order is not None:
        by_name = {p.name: p for p in tracks}
        tracks = [by_name[name] for name in order]
    for td in tracks:
        if n is not None and len(items) >= n:
            break
        try:
            c = build_case(td, out_root, flav)
        except ValueError as e:
            skipped[td.name] = str(e)
            log(f"  {td.name}: skipped ({e})")
            if (out_root / td.name).exists():
                shutil.rmtree(out_root / td.name)
            continue
        ss = c["stem_status"]
        log(
            f"  {c['id']}: parts {','.join(c['parts_present'])}; "
            f"{sum(c['events_by_part_class'].values())} events; stems aligned "
            f"{len(ss['aligned'])}, loose {len(ss['loose'])}, unaligned {len(ss['unaligned'])}"
        )
        cases[c["id"]] = {
            "parts_present": c["parts_present"],
            "events_by_part_class": c["events_by_part_class"],
            "stem_status": ss,
            "excerpt": c["excerpt"],
        }
        items.append(
            {
                "id": f"{c['id']}/flac",
                "case": c["id"],
                "variant": "flac",
                "file": f"{c['id']}/mix.flac",
                "truth": f"{c['id']}/truth.chart.json",
                "kind": "slakh_excerpt",
                "soft": False,
            }
        )
    index = {
        "dataset": f"{flav.dataset}@{BUILDER_VERSION}",
        "tier": "B",
        "generator_version": BUILDER_VERSION,
        "license": LICENSE,
        "source": flav.source,
        "cases": cases,
        "skipped": skipped,
        "items": items,
        "items_sha256": synth.items_sha256(i["id"] for i in items),
        "note": flav.note,
    }
    if selection is not None:
        index["selection"] = selection
    write_json(out_root / "index.json", index)
    return index


def seeded_order(src: Path, seed: int) -> list[str]:
    """The songs (track directories under SRC), sorted by name, then shuffled with `seed`."""
    names = sorted(p.name for p in Path(src).iterdir() if (p / "all_src.mid").exists())
    random.Random(seed).shuffle(names)
    return names


def build_test(src: Path, out_root: Path, n: int = 32, seed: int = 2100, log=print) -> dict:
    order = seeded_order(src, seed)
    selection = {
        "split": "Slakh2100-redux test",
        "songs_in_split": len(order),
        "seed": seed,
        "shuffle": "random.Random(seed).shuffle(sorted track names)",
        "n": n,
        "required_parts": [list(g) for g in REQUIRED_PARTS],
        "order": order,
    }
    return build(src, out_root, log, SLAKH_TEST, order=order, n=n, selection=selection)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build the dataset from extracted BabySlakh")
    b.add_argument("src", nargs="?", type=Path, default=None)
    b.add_argument("out", nargs="?", type=Path, default=None)
    bt = sub.add_parser("build-test", help="build from Slakh2100-redux's extracted test split")
    bt.add_argument("src", nargs="?", type=Path, default=None)
    bt.add_argument("out", nargs="?", type=Path, default=None)
    bt.add_argument("--n", type=int, default=32)
    bt.add_argument("--seed", type=int, default=2100)
    a = ap.parse_args(argv)
    if a.cmd == "build-test":
        src = a.src or (
            datasets_dir() / "slakh2100_redux_test_raw" / "slakh2100_flac_redux" / "test"
        )
        out = a.out or datasets_dir() / "tier_b_slakh_test_split"
        index = build_test(src, out, a.n, a.seed)
        print(f"{len(index['items'])} items written to {out}; skipped {index['skipped']}")
        return 0
    src = a.src or datasets_dir() / "babyslakh_16k"
    out = a.out or datasets_dir() / "tier_b_slakh_split"
    index = build(src, out)
    print(f"{len(index['items'])} items written to {out}; skipped {index['skipped']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
