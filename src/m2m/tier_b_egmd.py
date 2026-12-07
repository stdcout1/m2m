"""Tier B from E-GMD: real drum audio with exact ground truth (bench/BENCHMARK.md, "Tier B").

E-GMD (Callender, Hawthorne, Engel 2020, arXiv 2004.00188; version 1.0.0) is the Groove MIDI
Dataset re-recorded on 43 Roland TD-17 kits, audio aligned within 2 ms of the MIDI, licensed
CC BY 4.0 by Google LLC (https://magenta.tensorflow.org/datasets/e-gmd, read 2026-12-07).

The archive is one 96 GB zip. This builder never downloads it: it reads the zip's central
directory through HTTP range requests and extracts only the members of a fixed subset
(one test-split "beat" sequence per kit, picked by a seeded generator), about 1 MB per
second of audio in total.

Each sequence becomes two benchmark cases in the Tier A layout (m2m.synth), so `m2m bench
--dataset shared/datasets/tier_b_egmd` and the oracle stages work unchanged:

- `<case>/drums`: the E-GMD recording alone (the drum stem is the mix);
- `<case>/mix`: the same drums plus a synthesized bass, lead and pad backing at the MIDI tempo,
  with a random drum-to-backing level, so the drum ground truth stays exact inside a mix.
  The backing has its own exact truth (classes note and pad).

Truth: MIDI note-ons on the GMD drum channel, mapped to kick, snare, tom, hihat, cymbal with
the GMD documentation's Roland TD-11 table (https://magenta.tensorflow.org/datasets/groove);
same-class notes closer than MERGE_MS are merged (the earlier time, the larger velocity).
Alignment. The E-GMD page states that the audio is aligned within 2 ms of the MIDI, but
measured recording by recording the offset between MIDI time and the audio is constant
within a recording and differs between recordings: 18 of 43 lie within 4 ms (mostly
1.5 to 4 ms early), the others at -70 to +68 ms, sometimes different for two kits of the
same performance. So each recording's offset is measured and applied (`estimate_offset`):
coarse, the lag (within +-150 ms, 1 ms steps) that best lines the MIDI onsets up with the
rise of a 1 ms log peak envelope of the audio; fine, for each isolated hit, the first
sample whose |x| crosses 10% of the way from the preceding background to the attack peak
(the chart's attack_start convention), median over hits. Neither step is a detector under
test; the per-hit spread (MAD) is about 0.3 ms, and the result is recorded in case.json
("alignment"). Drum truth, the tempo map and the backing all move by the same offset, so
Tier B measures timing spread and detection against attack starts; absolute bias comes
from the Tier A calibration.
The truth tempo map is the MIDI tempo (the drummers played to a metronome at that tempo)
with beat 0 at MIDI tick 0 plus the offset; anchors sit on beats 1 and N so that every
anchor sample is inside the audio.

Usage:
    python -m m2m.tier_b_egmd build [--n 43] [--seed 0] [--out shared/datasets/tier_b_egmd]
"""

from __future__ import annotations

import argparse
import csv
import io
import shutil
import struct
import urllib.request
import zipfile
from collections import OrderedDict
from fractions import Fraction
from pathlib import Path

import numpy as np
import soundfile as sf

from m2m import audio as audio_io
from m2m.jsonio import sha256_file, sha256_json, write_json
from m2m.lattice import Snapper
from m2m.lattice import settings as lattice_settings
from m2m.paths import datasets_dir
from m2m.synth import items_sha256
from m2m.timebase import fraction_to_beat
from m2m.validate import validate

BASE_URL = "https://storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0/"
ZIP_URL = BASE_URL + "e-gmd-v1.0.0.zip"
CSV_URL = BASE_URL + "e-gmd-v1.0.0.csv"
ZIP_ROOT = "e-gmd-v1.0.0/"
GENERATOR_VERSION = "0.2.0"
GENERATED_UTC = "2026-12-07T00:00:00Z"
USER_AGENT = "m2m-tier-b-builder/0.1"
MERGE_MS = 10.0
TAU_MS = 12.0
LICENSE = "CC-BY-4.0"
ATTRIBUTION = (
    "E-GMD v1.0.0, Google LLC, CC BY 4.0. Callender, Hawthorne, Engel, 'Improving Perceptual "
    "Quality of Drum Transcription with the Expanded Groove MIDI Dataset', arXiv:2004.00188."
)

# GMD's Roland TD-11 note table, reduced to the chart format's drum classes.
DRUM_CLASS = {
    36: "kick",
    38: "snare",
    40: "snare",
    37: "snare",
    48: "tom",
    50: "tom",
    45: "tom",
    47: "tom",
    43: "tom",
    58: "tom",
    46: "hihat",
    26: "hihat",
    42: "hihat",
    22: "hihat",
    44: "hihat",
    49: "cymbal",
    55: "cymbal",
    57: "cymbal",
    52: "cymbal",
    51: "cymbal",
    59: "cymbal",
    53: "cymbal",
}


# ------------------------------------------------------------------------------------ #
# HTTP range access to the archive
# ------------------------------------------------------------------------------------ #


class RangeFile(io.RawIOBase):
    """A read-only, seekable view of a remote file through HTTP range requests.

    Reads go through an LRU cache of `block`-sized chunks, so zipfile's many small reads of
    the central directory cost a few requests."""

    def __init__(self, url: str, block: int = 1 << 20, max_blocks: int = 64):
        self.url = url
        self.block = block
        self.max_blocks = max_blocks
        self.cache: OrderedDict[int, bytes] = OrderedDict()
        self.pos = 0
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as r:
            self.size = int(r.headers["Content-Length"])
            if r.headers.get("Accept-Ranges") != "bytes":
                raise OSError(f"{url} does not accept range requests")
        self.bytes_fetched = 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self.pos, io.SEEK_END: self.size}[whence]
        self.pos = max(0, base + offset)
        return self.pos

    def _get(self, k: int) -> bytes:
        if k in self.cache:
            self.cache.move_to_end(k)
            return self.cache[k]
        start = k * self.block
        end = min(self.size, start + self.block) - 1
        req = urllib.request.Request(
            self.url, headers={"Range": f"bytes={start}-{end}", "User-Agent": USER_AGENT}
        )
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    data = r.read()
                break
            except OSError:
                if attempt == 4:
                    raise
        if len(data) != end - start + 1:
            raise OSError(f"short range read at {start}: {len(data)} bytes")
        self.bytes_fetched += len(data)
        self.cache[k] = data
        if len(self.cache) > self.max_blocks:
            self.cache.popitem(last=False)
        return data

    def readinto(self, b) -> int:
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        out = memoryview(b)
        done = 0
        while done < n:
            k, off = divmod(self.pos + done, self.block)
            chunk = self._get(k)[off : off + n - done]
            out[done : done + len(chunk)] = chunk
            done += len(chunk)
        self.pos += n
        return n


# ------------------------------------------------------------------------------------ #
# MIDI (standard MIDI file, the subset GMD uses)
# ------------------------------------------------------------------------------------ #


def _varlen(data: bytes, i: int) -> tuple[int, int]:
    v = 0
    while True:
        c = data[i]
        i += 1
        v = (v << 7) | (c & 0x7F)
        if not c & 0x80:
            return v, i


def parse_midi(data: bytes) -> dict:
    """Note-ons (tick, channel, pitch, velocity), tempo changes (tick, us per beat) and the
    division (ticks per beat) of a standard MIDI file. Velocity-0 note-ons are note-offs."""
    if data[:4] != b"MThd":
        raise ValueError("not a standard MIDI file")
    hlen = struct.unpack(">I", data[4:8])[0]
    _fmt, ntrk, division = struct.unpack(">HHH", data[8:14])
    if division & 0x8000:
        raise ValueError("SMPTE time division is not supported")
    i = 8 + hlen
    notes, tempos = [], []
    for _ in range(ntrk):
        if data[i : i + 4] != b"MTrk":
            raise ValueError("bad track chunk")
        tlen = struct.unpack(">I", data[i + 4 : i + 8])[0]
        j, end = i + 8, i + 8 + tlen
        tick, status = 0, 0
        while j < end:
            delta, j = _varlen(data, j)
            tick += delta
            b = data[j]
            if b == 0xFF:
                mtype = data[j + 1]
                mlen, j = _varlen(data, j + 2)
                if mtype == 0x51 and mlen == 3:
                    tempos.append((tick, int.from_bytes(data[j : j + 3], "big")))
                j += mlen
                continue
            if b in (0xF0, 0xF7):
                slen, j = _varlen(data, j + 1)
                j += slen
                continue
            if b & 0x80:
                status = b
                j += 1
            kind, ch = status & 0xF0, status & 0x0F
            if kind in (0xC0, 0xD0):
                j += 1
                continue
            d1, d2 = data[j], data[j + 1]
            j += 2
            if kind == 0x90 and d2 > 0:
                notes.append((tick, ch, d1, d2))
        i = end
    tempos.sort()
    if not tempos or tempos[0][0] > 0:
        tempos.insert(0, (0, 500000))
    return {"division": division, "notes": sorted(notes), "tempos": tempos}


def tick_to_seconds(tick: int, tempos: list[tuple[int, int]], division: int) -> Fraction:
    t, prev_tick, us = Fraction(0), 0, tempos[0][1]
    for tt, tus in tempos[1:]:
        if tt >= tick:
            break
        t += Fraction(tt - prev_tick, division) * Fraction(us, 1_000_000)
        prev_tick, us = tt, tus
    return t + Fraction(tick - prev_tick, division) * Fraction(us, 1_000_000)


# ------------------------------------------------------------------------------------ #
# Selection
# ------------------------------------------------------------------------------------ #


def fetch_csv(dest: Path) -> list[dict]:
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(CSV_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as r:
            dest.write_bytes(r.read())
    with dest.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def select(rows: list[dict], n: int, seed: int, min_s: float, max_s: float) -> list[dict]:
    """One test-split 4/4 groove ("beat") per kit, duration in [min_s, max_s], seeded."""
    rng = np.random.default_rng(seed)
    by_kit: dict[str, list[dict]] = {}
    for r in rows:
        if (
            r["split"] == "test"
            and r["beat_type"] == "beat"
            and r["time_signature"] == "4-4"
            and min_s <= float(r["duration"]) <= max_s
        ):
            by_kit.setdefault(r["kit_name"], []).append(r)
    picked = []
    for kit in sorted(by_kit):
        cands = sorted(by_kit[kit], key=lambda r: r["audio_filename"])
        picked.append(cands[int(rng.integers(len(cands)))])
    order = rng.permutation(len(picked))
    return [picked[i] for i in sorted(order[:n])]


# ------------------------------------------------------------------------------------ #
# Backing (synthesized, exact truth; smooth envelopes, no step at note-off)
# ------------------------------------------------------------------------------------ #

ROOTS = (45, 41, 48, 43)
SCALE = (57, 60, 62, 64, 67, 69, 72)


def _midi_hz(p: int) -> float:
    return 440.0 * 2 ** ((p - 69) / 12)


def _tone(pitch: int, dur: int, sr: int, attack_s: float, release_s: float, kind: str, rng):
    n = dur + int(release_s * sr)
    t = np.arange(n) / sr
    f0 = _midi_hz(pitch)
    out = np.zeros(n)
    n_h = {"bass": 10, "lead": 9, "pad": 8}[kind]
    for k in range(1, n_h + 1):
        if kind == "lead" and k % 2 == 0:
            continue
        if k * f0 >= sr / 2:
            break
        detune = (0.0,) if kind != "pad" else (-0.004, 0.0, 0.004)
        for dt in detune:
            out += np.sin(2 * np.pi * k * f0 * (1 + dt) * t) / k / len(detune)
    env = np.ones(n)
    a = max(1, int(attack_s * sr))
    env[: min(a, n)] = np.arange(min(a, n)) / a
    sustain = 0.85 if kind != "pad" else 1.0
    if a < n:
        decay = min(n, a + int(0.05 * sr))
        env[a:decay] = np.linspace(1.0, sustain, decay - a)
        env[decay:] = sustain
    if dur < n:  # release from the sustain level: continuous, no step
        env[dur:] = env[dur - 1 if dur > 0 else 0] * np.linspace(1, 0, n - dur)
    return out * env


def backing(tempo_bpm: Fraction, n_beats: int, length: int, sr: int, seed: int, origin: int = 0):
    """Bass (quarters/eighths), lead (random eighths) and pad (one chord per bar) at the
    given tempo, beat 0 at sample `origin`. Returns ({stem: mono float}, truth notes)."""
    rng = np.random.default_rng(seed)
    spb = 60 * Fraction(sr) / tempo_bpm
    stems = {"bass": np.zeros(length), "other": np.zeros(length)}
    notes = []
    bars = n_beats // 4
    eighths = rng.random() < 0.5
    for bar in range(bars):
        root = ROOTS[bar % len(ROOTS)]
        step = Fraction(1, 2) if eighths else Fraction(1)
        b = Fraction(0)
        while b < 4:
            beat = bar * 4 + b
            s = origin + round(beat * spb)
            dur = round(step * Fraction(9, 10) * spb)
            pitch = root + (12 if b % 1 else 0)
            if 0 <= s and s + 10 < length:
                x = _tone(pitch, dur, sr, 0.004, 0.04, "bass", rng) * 0.3
                e = min(length, s + len(x))
                stems["bass"][s:e] += x[: e - s]
                notes.append((beat, s, "bass", "note", pitch, dur, 0.8))
            b += step
        for _ in range(3):
            b = Fraction(int(rng.integers(0, 8)), 2)
            beat = bar * 4 + b
            s = origin + round(beat * spb)
            dur = round(Fraction(1, 2) * spb)
            pitch = int(rng.choice(SCALE))
            if 0 <= s and s + 10 < length and not any(n[1] == s and n[2] == "other" for n in notes):
                x = _tone(pitch, dur, sr, 0.010, 0.06, "lead", rng) * 0.25
                e = min(length, s + len(x))
                stems["other"][s:e] += x[: e - s]
                notes.append((beat, s, "other", "note", pitch, dur, 0.7))
        s = origin + round(bar * 4 * spb)
        dur = round(4 * spb)
        for p in (root + 24, root + 27, root + 31):
            if 0 <= s and s + 10 < length:
                x = _tone(p, dur, sr, 0.35, 0.5, "pad", rng) * 0.06
                e = min(length, s + len(x))
                stems["other"][s:e] += x[: e - s]
                notes.append((Fraction(bar * 4), s, "other", "pad", p, dur, 0.3))
    return stems, notes


# ------------------------------------------------------------------------------------ #
# Cases
# ------------------------------------------------------------------------------------ #


SYNTH_MODEL = {
    "source": "truth.synth",
    "name": "m2m synthesizer (Track E calibration and proxy cases)",
    "license": "MIT",
    "sync_note": "The first sample of each synthesized sound (a legato note: the start of "
    "its pitch glide).",
}


def truth_chart(
    events: list[dict],
    tempo_map: dict,
    pcm: np.ndarray,
    sr: int,
    comment: str,
    src: str,
    model: dict | None = None,
) -> dict:
    """Validated-format truth chart. `model` overrides the E-GMD provenance (SYNTH_MODEL for
    fully synthetic cases)."""
    m = model or {
        "source": "truth.egmd",
        "name": "E-GMD v1.0.0 MIDI (drums) and m2m backing synthesizer",
        "license": LICENSE,
        "sync_note": "Drums: E-GMD MIDI note-on times plus the recording's measured offset "
        "(case.json alignment). Backing: the first sample of each synthesized sound.",
    }
    snapper = Snapper(tempo_map, sr, lattice_settings({"tau_ms": TAU_MS}))
    events = sorted(events, key=lambda e: (e["sample"], e["stem"], e["class"], e["pitch"] or -1))
    snaps = snapper.snap_all([e["sample"] for e in events])
    rows = []
    for i, (e, (beat, d, residual, on_grid)) in enumerate(zip(events, snaps, strict=True)):
        row = {
            "id": f"t{i:05d}",
            "sample": int(e["sample"]),
            "raw_sample": int(e["sample"]),
            "beat": fraction_to_beat(beat),
            "snap_divisor": d,
            "residual_samples": int(residual),
            "on_grid": on_grid,
        }
        if e.get("duration"):
            row["duration_samples"] = int(e["duration"])
            row["end_beat"] = fraction_to_beat(
                snapper.end_beat(beat, e["sample"] + e["duration"], d)
            )
        row.update({"stem": e["stem"], "class": e["class"]})
        if e["pitch"] is not None:
            row["pitch_midi"] = int(e["pitch"])
        row.update(
            {
                "strength": float(min(1.0, e["strength"])),
                "confidence": 1.0,
                "timing_confidence": 1.0,
                "timing_source": "detector",
                "source": m["source"],
            }
        )
        rows.append(row)
    return {
        "format": "m2m-chart/0.1",
        "comment": comment,
        "audio": {
            "canonical_file": "mix.flac",
            "pcm_sha256": audio_io.pcm_sha256(pcm),
            "sample_rate": sr,
            "channels": int(pcm.shape[1]),
            "num_samples": int(pcm.shape[0]),
            "source": {
                "filename": "mix.flac",
                "sha256": "",
                "codec": "flac",
                "decoder": f"none (written by m2m.tier_b_egmd from {src})",
            },
        },
        "sync_convention": {
            "reference": "attack_start",
            "bias_ms": 0,
            "note": m["sync_note"],
        },
        "tempo_map": tempo_map,
        "sections": [],
        "events": rows,
        "charts": [],
        "provenance": {
            "pipeline": {
                "name": "m2m.tier_b_egmd",
                "version": GENERATOR_VERSION,
                "profile": "tier_b_egmd",
            },
            "models": {
                m["source"]: {
                    "name": m["name"],
                    "version": GENERATOR_VERSION,
                    "role": "ground truth",
                    "license": m["license"],
                }
            },
            "created_utc": GENERATED_UTC,
        },
    }


ALIGN = {"search_ms": 150.0, "iso_before_ms": 60.0, "iso_after_ms": 25.0, "frac": 0.1}


def estimate_offset(x: np.ndarray, sr: int, times) -> dict:
    """Offset (audio minus MIDI) of one recording, from the audio itself; see the module
    docstring. x: (n, channels) float; times: MIDI onset samples."""
    a = np.abs(x).max(axis=1)
    hop = max(1, round(sr / 1000))
    nf = len(a) // hop
    le = np.log(a[: nf * hop].reshape(nf, hop).max(axis=1) + 1e-4)
    rise = np.maximum(0.0, np.diff(le, prepend=le[0]))
    t = np.unique(np.asarray(times, dtype=np.int64))
    tf = t // hop
    span = int(ALIGN["search_ms"])
    scores = []
    for lag in range(-span, span + 1):
        idx = tf + lag
        idx = idx[(idx >= 1) & (idx < nf - 1)]
        scores.append(float(np.maximum(np.maximum(rise[idx - 1], rise[idx]), rise[idx + 1]).sum()))
    scores = np.array(scores)
    coarse = (int(np.argmax(scores)) - span) * hop
    ms = sr / 1000.0
    before = np.diff(t, prepend=-(10**12))
    after = np.diff(t, append=10**12)
    iso = t[(before >= ALIGN["iso_before_ms"] * ms) & (after >= ALIGN["iso_after_ms"] * ms)]
    errs = []
    for s in iso:
        c = int(s + coarse)
        b0, b1, p0, p1 = c - int(35 * ms), c - int(12 * ms), c - int(12 * ms), c + int(30 * ms)
        if b0 < 0 or p1 > len(a):
            continue
        floor = float(np.percentile(a[b0:b1], 95))
        seg = a[p0:p1]
        k = int(np.argmax(seg))
        if seg[k] <= 0 or seg[k] < 4 * floor:
            continue
        thr = floor + ALIGN["frac"] * (seg[k] - floor)
        errs.append(int(np.flatnonzero(seg[: k + 1] >= thr)[0]) + p0 - int(s))
    e = np.array(errs, dtype=float)
    fine = float(np.median(e)) if len(e) else float(coarse)
    mad = float(np.median(np.abs(e - fine))) if len(e) else None
    return {
        "method": "max |x| across channels; coarse 1 ms log-envelope rise cross-correlation, "
        "fine first 10% threshold crossing on isolated hits, median",
        "params": dict(ALIGN),
        "coarse_ms": coarse / ms,
        "offset_ms": fine / ms,
        "applied_samples": int(round(fine)),
        "mad_ms": None if mad is None else mad / ms,
        "n_hits": len(e),
        "n_isolated": len(iso),
        "reliable": bool(len(e) >= 10 and mad is not None and mad / ms <= 1.5),
    }


def drum_events(midi: dict, sr: int, num_samples: int, origin: int = 0) -> list[dict]:
    rows = []
    for tick, _ch, pitch, vel in midi["notes"]:
        cls = DRUM_CLASS.get(pitch)
        if cls is None:
            continue
        s = origin + round(tick_to_seconds(tick, midi["tempos"], midi["division"]) * sr)
        if 0 <= s < num_samples:
            rows.append({"sample": s, "cls": cls, "vel": vel})
    rows.sort(key=lambda r: (r["cls"], r["sample"]))
    merged: list[dict] = []
    win = MERGE_MS * sr / 1000
    for r in rows:
        if merged and merged[-1]["cls"] == r["cls"] and r["sample"] - merged[-1]["sample"] <= win:
            merged[-1]["vel"] = max(merged[-1]["vel"], r["vel"])
            continue
        merged.append(dict(r))
    return [
        {
            "sample": r["sample"],
            "stem": "drums",
            "class": r["cls"],
            "pitch": None,
            "strength": r["vel"] / 127,
        }
        for r in merged
    ]


def build_case(
    row: dict, zf: zipfile.ZipFile, out: Path, seed: int, log
) -> tuple[str, dict] | None:
    case = Path(row["audio_filename"]).stem.replace("/", "_")
    case = f"egmd_{row['drummer']}_{row['id'].split('/')[-1]}_{case.split('_')[-1]}"
    case = "".join(c if c.isalnum() or c in "-_." else "_" for c in case)
    wav = zf.read(ZIP_ROOT + row["audio_filename"])
    mid = zf.read(ZIP_ROOT + row["midi_filename"])
    x, sr = sf.read(io.BytesIO(wav), dtype="float64", always_2d=True)
    midi = parse_midi(mid)
    if len({us for _t, us in midi["tempos"]}) != 1:
        log(f"  skip {case}: tempo changes in MIDI")
        return None
    bpm = Fraction(60_000_000, midi["tempos"][0][1])
    n = x.shape[0]
    spb = 60 * Fraction(sr) / bpm
    align = estimate_offset(x, sr, [e["sample"] for e in drum_events(midi, sr, n)])
    off = align["applied_samples"]
    if not align["reliable"]:
        log(f"  warning {case}: alignment spread {align['mad_ms']} ms over {align['n_hits']} hits")
    n_beats = int(Fraction(n - max(0, off)) / spb)
    if n_beats < 8:
        log(f"  skip {case}: too short")
        return None
    tempo_map = {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [1, 0, 1], "sample": off + round(spb), "display_bpm": f"{float(bpm):.3f}"},
            {"beat": [n_beats, 0, 1], "sample": off + round(n_beats * spb)},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
        "confidence": 1.0,
        "warnings": [],
    }
    drums = drum_events(midi, sr, n, origin=off)
    meta = {
        "egmd": {k: row[k] for k in row},
        "alignment": align,
        "bpm": float(bpm),
        "sample_rate": sr,
        "channels": int(x.shape[1]),
        "duration_s": n / sr,
        "license": LICENSE,
        "attribution": ATTRIBUTION,
    }
    peak = np.abs(x).max() or 1.0
    drum_audio = x * (10 ** (-3 / 20) / peak)  # drums peak at -3 dBFS
    rng = np.random.default_rng(seed)

    for variant in ("drums", "mix"):
        d = out / case / variant
        if d.exists():
            shutil.rmtree(d)
        (d / "stems").mkdir(parents=True)
        events = list(drums)
        stems = {"drums": drum_audio}
        if variant == "mix":
            back, notes = backing(bpm, n_beats, n, sr, seed=int(rng.integers(1 << 30)), origin=off)
            gain_db = float(rng.uniform(-3.0, 3.0))  # backing level relative to drums
            drum_rms = float(np.sqrt(np.mean(drum_audio**2)))
            back_rms = float(np.sqrt(np.mean((back["bass"] + back["other"]) ** 2))) or 1.0
            g = drum_rms / back_rms * 10 ** (gain_db / 20)
            for name, sig in back.items():
                stems[name] = np.repeat((sig * g)[:, None], x.shape[1], axis=1)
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
            audio_io.write_flac16(d / "stems" / f"{name}.flac", sig * scale, sr)
        audio_io.write_flac16(d / "mix.flac", mix * scale, sr)
        pcm, _ = audio_io.read_pcm16(d / "mix.flac")
        truth = truth_chart(
            events,
            tempo_map,
            pcm,
            sr,
            f"Tier B ground truth: E-GMD {row['audio_filename']} ({variant}).",
            row["audio_filename"],
        )
        truth["audio"]["source"]["sha256"] = sha256_file(d / "mix.flac")
        errors = validate(truth, strict=True, snap_tolerance_ms=TAU_MS)
        if errors:
            raise AssertionError(f"truth for {case}/{variant} does not validate: {errors[:3]}")
        write_json(d / "truth.chart.json", truth)
        write_json(
            d / "case.json",
            {
                **meta,
                "variant": variant,
                "n_events": len(events),
                "files": {
                    p.relative_to(d).as_posix(): sha256_file(p)
                    for p in sorted(d.rglob("*"))
                    if p.is_file() and p.name != "case.json"
                },
            },
        )
    return case, meta


def build(out: Path, n: int, seed: int, min_s: float, max_s: float, log=print) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    rows = fetch_csv(datasets_dir() / "egmd" / "e-gmd-v1.0.0.csv")
    picked = select(rows, n, seed, min_s, max_s)
    log(f"selected {len(picked)} sequences; reading the archive's directory")
    rf = RangeFile(ZIP_URL)
    zf = zipfile.ZipFile(io.BufferedReader(rf, buffer_size=1 << 20))
    items, cases = [], {}
    for k, row in enumerate(picked):
        log(f"  [{k + 1}/{len(picked)}] {row['kit_name']}: {row['audio_filename']}")
        res = build_case(row, zf, out, seed * 1000 + k, log)
        if res is None:
            continue
        case, meta = res
        cases[case] = {
            "kit": row["kit_name"],
            "style": row["style"],
            "bpm": meta["bpm"],
            "duration_s": meta["duration_s"],
            "offset_ms": round(meta["alignment"]["offset_ms"], 3),
            "alignment_reliable": meta["alignment"]["reliable"],
        }
        for variant in ("drums", "mix"):
            items.append(
                {
                    "id": f"{case}/{variant}",
                    "case": case,
                    "variant": variant,
                    "file": f"{case}/{variant}/mix.flac",
                    "truth": f"{case}/{variant}/truth.chart.json",
                    "kind": "egmd_" + variant,
                    "soft": False,
                }
            )
    index = {
        "dataset": f"tier_b_egmd@{GENERATOR_VERSION}",  # versioned, like tier_a
        "tier": "B",
        "generator_version": GENERATOR_VERSION,
        "source": {"url": ZIP_URL, "license": LICENSE, "attribution": ATTRIBUTION},
        "selection": {"n": n, "seed": seed, "min_s": min_s, "max_s": max_s},
        "config_sha256": sha256_json({"n": n, "seed": seed, "min_s": min_s, "max_s": max_s}),
        "cases": cases,
        "items": items,
        "items_sha256": items_sha256(i["id"] for i in items),
        "bytes_fetched": rf.bytes_fetched,
    }
    write_json(out / "index.json", index)
    log(f"fetched {rf.bytes_fetched / 1e6:.1f} MB from the archive")
    return index


CALIB_VERSION = "0.1.0"  # the calibration tones; independent of the E-GMD cases
CALIB_CASES = (("tones_bass_120", "bass", "120", 41), ("tones_lead_150", "lead", "150", 57))


def build_calibration_tones(out: Path, log=print) -> dict:
    """Pitched calibration cases for note detectors (they ignore Tier A's sine clicks): one
    note per beat, half a beat long, cycling through a scale, rendered with the backing's
    smooth envelopes. Not benchmark items; `m2m calibrate MODEL --dataset <out> --cases ...`."""
    out.mkdir(parents=True, exist_ok=True)
    sr = 44100
    cases = {}
    for case, kind, bpm_s, base in CALIB_CASES:
        bpm = Fraction(bpm_s)
        spb = 60 * Fraction(sr) / bpm
        n_beats = 64
        lead_in = round(0.6 * sr)
        length = lead_in + round(n_beats * spb) + sr
        x = np.zeros(length)
        events = []
        rng = np.random.default_rng(7)
        for k in range(n_beats):
            pitch = base + (0, 2, 3, 5, 7, 8, 10, 12)[k % 8]
            s = lead_in + round(k * spb)
            dur = round(spb / 2)
            attack, release = (0.004, 0.04) if kind == "bass" else (0.010, 0.06)
            tone = _tone(pitch, dur, sr, attack, release, kind, rng) * 0.5
            x[s : s + len(tone)] += tone[: length - s]
            events.append(
                {
                    "sample": s,
                    "stem": "other",
                    "class": "note",
                    "pitch": pitch,
                    "strength": 0.8,
                    "duration": dur,
                }
            )
        d = out / case
        d.mkdir(parents=True, exist_ok=True)
        audio_io.write_flac16(d / "mix.flac", x[:, None] * (0.8 / np.abs(x).max()), sr)
        pcm, _ = audio_io.read_pcm16(d / "mix.flac")
        tempo_map = {
            "kind": "piecewise_constant",
            "anchors": [
                {"beat": [0, 0, 1], "sample": lead_in},
                {"beat": [n_beats, 0, 1], "sample": lead_in + round(n_beats * spb)},
            ],
            "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
        }
        truth = truth_chart(
            events, tempo_map, pcm, sr, f"Calibration tones {case}.", "synth", SYNTH_MODEL
        )
        truth["audio"]["source"]["sha256"] = sha256_file(d / "mix.flac")
        errors = validate(truth, strict=True, snap_tolerance_ms=TAU_MS)
        if errors:
            raise AssertionError(f"truth for {case} does not validate: {errors[:3]}")
        write_json(d / "truth.chart.json", truth)
        cases[case] = {"kind": kind, "bpm": bpm_s, "n_events": len(events)}
        log(f"  {case}")
    index = {
        "dataset": f"calib_tones@{CALIB_VERSION}",
        "tier": "A",
        "generator_version": CALIB_VERSION,
        "cases": cases,
        "items": [],
    }
    write_json(out / "index.json", index)
    return index


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m m2m.tier_b_egmd")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", default=str(datasets_dir() / "tier_b_egmd"))
    b.add_argument("--n", type=int, default=43)
    b.add_argument("--seed", type=int, default=0)
    b.add_argument("--min-s", type=float, default=20.0)
    b.add_argument("--max-s", type=float, default=60.0)
    c = sub.add_parser("calib", help="pitched calibration tones for note detectors")
    c.add_argument("--out", default=str(datasets_dir() / "calib_tones"))
    a = ap.parse_args(argv)
    if a.cmd == "build":
        build(Path(a.out), a.n, a.seed, a.min_s, a.max_s)
    elif a.cmd == "calib":
        build_calibration_tones(Path(a.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
