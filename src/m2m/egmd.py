"""Tier B for track S: E-GMD drum performances mixed with synthesized backing.

bench/BENCHMARK.md, "Tier B": "To test separation, build mixes whose drum part comes from
E-GMD and whose backing comes from Tier A or Slakh, so the drum ground truth stays exact."

E-GMD v1.0.0 (Callender, Hawthorne, Engel 2020; CC BY 4.0, confirmed on
https://magenta.tensorflow.org/datasets/e-gmd on 2026-12-07): human drum performances
(the Groove MIDI Dataset) re-recorded through a Roland TD-17 on 43 kits, 44.1 kHz/24 bit,
audio aligned to the MIDI within 2 ms. The full archive is 90 GB, so `fetch` reads its zip
central directory over HTTP range requests and extracts only a fixed random subset
(well under the 5 GB a track may download without asking).

`build` turns each performance into a case laid out like Tier A:
- stems/drums.flac is the E-GMD recording itself, so the true drum stem is exact; the
  drum truth events are the MIDI note-ons (GMD/TD-11 mapping below), each file shifted by
  one constant that corrects its audio-to-MIDI offset (`alignment_offset`);
- bass and other are synthesized with m2m.synth's instruments on the performance's own
  metronome grid (the drummer played to a click at the CSV's bpm), so the backing is in time;
- `<id>` is a plain mix; `<id>_lim` is the same mix driven into a look-ahead limiter to
  about -8 LUFS (the time-varying gain is applied to every stem too, so stems still sum
  to the mix exactly), the case the brief's loudness normalisation is for.
"""

from __future__ import annotations

import csv
import io
import json
import struct
import urllib.request
import zipfile
from fractions import Fraction
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d

from m2m import audio as audio_io
from m2m import lattice, stage0, synth
from m2m.jsonio import sha256_file, sha256_json, write_json
from m2m.timebase import fraction_to_beat
from m2m.validate import validate

BASE_URL = "https://storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0"
ZIP_URL = f"{BASE_URL}/e-gmd-v1.0.0.zip"
CSV_URL = f"{BASE_URL}/e-gmd-v1.0.0.csv"
LICENSE = "CC-BY-4.0"
USER_AGENT = "m2m-dataset-fetch/0.1"
BUILDER_VERSION = "0.1.1"  # 0.1.1: backing rendered by Tier A synth 0.1.1 (no note-off step)
SR = 44100
MAX_SECONDS = 40.0

# Groove MIDI Dataset drum mapping (Roland TD-11 note numbers, GMD paper table 2).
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
    49: "cymbal",
    55: "cymbal",
    57: "cymbal",
    52: "cymbal",
    51: "cymbal",
    59: "cymbal",
    53: "cymbal",
}
EXCLUDED_NOTES = {44: "hi-hat pedal (quiet chick, not a chartable hit)"}
MIN_VELOCITY = 8
# Median onset-envelope peak minus true attack on Tier A drums (song cases, flac; flux n_fft
# 512, 1 ms hop): measured 2026-12-07 with m2m.timing_source, 1290 hits.
TIER_A_DRUM_PEAK_MS = -3.472
# A file whose isolated drum recording times this badly against its own MIDI (Tier A: about
# 0.2 ms, most E-GMD files about 1 ms) has ambiguous attacks (layered samples) and is
# excluded from timing comparisons. Fixed before any separator was run on Tier B.
MAX_TRUTH_MAD_MS = 3.0
SAME_CLASS_MERGE_MS = 5.0


# ------------------------------------------------------------------------------------ #
# Fetch: a zip over HTTP range requests
# ------------------------------------------------------------------------------------ #


class HttpRangeFile(io.RawIOBase):
    """Read-only, seekable view of a remote file, fetched in blocks with Range requests."""

    def __init__(self, url: str, block: int = 1 << 20):
        self.url, self.block, self.pos = url, block, 0
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req) as r:
            self.size = int(r.headers["Content-Length"])
            if r.headers.get("Accept-Ranges") != "bytes":
                raise OSError(f"{url} does not accept range requests")
        self._cache: dict[int, bytes] = {}
        self.bytes_fetched = 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=io.SEEK_SET):
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self.pos, io.SEEK_END: self.size}[whence]
        self.pos = max(0, base + offset)
        return self.pos

    def _get(self, start: int, end: int) -> bytes:
        req = urllib.request.Request(
            self.url, headers={"User-Agent": USER_AGENT, "Range": f"bytes={start}-{end - 1}"}
        )
        with urllib.request.urlopen(req) as r:
            data = r.read()
        self.bytes_fetched += len(data)
        return data

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = min(n, self.size - self.pos)
        if n <= 0:
            return b""
        if n > 4 * self.block:  # large member reads: one request, no caching
            data = self._get(self.pos, self.pos + n)
            self.pos += len(data)
            return data
        out = bytearray()
        while n > 0:
            k = self.pos // self.block
            if k not in self._cache:
                if len(self._cache) > 64:
                    self._cache.clear()
                start = k * self.block
                self._cache[k] = self._get(start, min(self.size, start + self.block))
            chunk = self._cache[k][self.pos - k * self.block :][:n]
            out += chunk
            self.pos += len(chunk)
            n -= len(chunk)
        return bytes(out)

    def readinto(self, b):
        data = self.read(len(b))
        b[: len(data)] = data
        return len(data)


def select(rows: list[dict], n: int, seed: int) -> list[dict]:
    """A fixed random subset: test split, 4/4 beats of at least 25 s, distinct performances,
    one kit each, kits as distinct as the count allows."""
    pool = [
        r
        for r in rows
        if r["split"] == "test"
        and r["beat_type"] == "beat"
        and r["time_signature"] == "4-4"
        and float(r["duration"]) >= 25.0
        and r["audio_filename"]
    ]
    by_id: dict[str, list[dict]] = {}
    for r in pool:
        by_id.setdefault(r["id"], []).append(r)
    rng = np.random.default_rng(seed)
    ids = sorted(by_id)
    chosen_ids = [
        ids[i] for i in sorted(rng.choice(len(ids), size=min(n, len(ids)), replace=False))
    ]
    kits = sorted({r["kit_name"] for r in pool})
    kit_order = [kits[i] for i in rng.permutation(len(kits))]
    out = []
    for j, pid in enumerate(chosen_ids):
        options = sorted(by_id[pid], key=lambda r: r["audio_filename"])
        want = kit_order[j % len(kit_order)]
        pick = next(
            (r for r in options if r["kit_name"] == want), options[int(rng.integers(len(options)))]
        )
        out.append(pick)
    return out


def fetch(out_dir: Path, n: int = 16, seed: int = 0, log=print) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "e-gmd-v1.0.0.csv"
    if not csv_path.exists():
        req = urllib.request.Request(CSV_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req) as r:
            csv_path.write_bytes(r.read())
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))
    chosen = select(rows, n, seed)
    remote = HttpRangeFile(ZIP_URL)
    zf = zipfile.ZipFile(remote)
    names = {Path(i.filename).as_posix(): i for i in zf.infolist()}
    log(f"  central directory: {len(names)} entries, {remote.bytes_fetched / 1e6:.1f} MB read")
    files = {}
    for r in chosen:
        for key in ("midi_filename", "audio_filename"):
            rel = r[key]
            member = next(
                (i for name, i in names.items() if name.endswith("/" + rel) or name == rel), None
            )
            if member is None:
                raise FileNotFoundError(f"{rel} not in the archive")
            dest = out_dir / "files" / rel
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(zf.read(member))
                log(f"  {rel}: {member.file_size / 1e6:.1f} MB")
            files[rel] = sha256_file(dest)
    manifest = {
        "dataset": "E-GMD v1.0.0 (subset)",
        "license": LICENSE,
        "license_source": "https://magenta.tensorflow.org/datasets/e-gmd (checked 2026-12-07)",
        "citation": "Callender, Hawthorne, Engel. Improving Perceptual Quality of Drum "
        "Transcription with the Expanded Groove MIDI Dataset. arXiv:2004.00188, 2020.",
        "source": ZIP_URL,
        "selection": {"n": n, "seed": seed, "rule": "m2m.egmd.select"},
        "items": chosen,
        "files_sha256": files,
        "bytes_fetched": remote.bytes_fetched,
    }
    write_json(out_dir / "manifest.json", manifest)
    return manifest


# ------------------------------------------------------------------------------------ #
# MIDI (format 0/1, enough for GMD files)
# ------------------------------------------------------------------------------------ #


def _varlen(data: bytes, i: int) -> tuple[int, int]:
    v = 0
    while True:
        b = data[i]
        i += 1
        v = (v << 7) | (b & 0x7F)
        if not b & 0x80:
            return v, i


def read_midi(path: Path) -> dict:
    """{'ticks_per_beat', 'tempos': [(tick, us_per_beat)], 'notes': [(tick, note, velocity)]}"""
    data = Path(path).read_bytes()
    if data[:4] != b"MThd":
        raise ValueError(f"{path}: not a MIDI file")
    _, ntracks, division = struct.unpack(">HHH", data[8:14])
    if division & 0x8000:
        raise ValueError(f"{path}: SMPTE time division not supported")
    i, tempos, notes = 14, [], []
    for _ in range(ntracks):
        if data[i : i + 4] != b"MTrk":
            raise ValueError(f"{path}: bad track header")
        length = struct.unpack(">I", data[i + 4 : i + 8])[0]
        j, end, tick, status = i + 8, i + 8 + length, 0, 0
        while j < end:
            delta, j = _varlen(data, j)
            tick += delta
            b = data[j]
            if b == 0xFF:
                kind = data[j + 1]
                n, j = _varlen(data, j + 2)
                if kind == 0x51:
                    tempos.append((tick, int.from_bytes(data[j : j + 3], "big")))
                j += n
                continue
            if b in (0xF0, 0xF7):
                n, j = _varlen(data, j + 1)
                j += n
                continue
            if b & 0x80:
                status, j = b, j + 1
            kind = status & 0xF0
            if kind in (0xC0, 0xD0):
                j += 1
                continue
            a, v = data[j], data[j + 1]
            j += 2
            if kind == 0x90 and v > 0:
                notes.append((tick, a, v))
        i = end
    return {
        "ticks_per_beat": division,
        "tempos": sorted(tempos) or [(0, 500000)],
        "notes": sorted(notes),
    }


def tick_to_seconds(midi: dict):
    tpb, tempos = midi["ticks_per_beat"], midi["tempos"]

    def f(tick: int) -> float:
        t, last_tick, us = 0.0, 0, tempos[0][1]
        for tt, tus in tempos:
            if tt >= tick:
                break
            t += (tt - last_tick) * us / 1e6 / tpb
            last_tick, us = tt, tus
        return t + (tick - last_tick) * us / 1e6 / tpb

    return f


# ------------------------------------------------------------------------------------ #
# Build: mixes, truth charts
# ------------------------------------------------------------------------------------ #


def drum_truth(midi: dict, n_samples: int) -> tuple[list[dict], dict]:
    to_s = tick_to_seconds(midi)
    raw, skipped = [], {"low_velocity": 0, "excluded": 0, "unmapped": 0, "merged": 0}
    for tick, note, vel in midi["notes"]:
        if note in EXCLUDED_NOTES:
            skipped["excluded"] += 1
            continue
        cls = DRUM_CLASS.get(note)
        if cls is None:
            skipped["unmapped"] += 1
            continue
        if vel < MIN_VELOCITY:
            skipped["low_velocity"] += 1
            continue
        s = int(round(to_s(tick) * SR))
        if 0 <= s < n_samples:
            raw.append((s, cls, vel))
    raw.sort()
    merged: list[list] = []
    win = SAME_CLASS_MERGE_MS * SR / 1000
    for s, cls, vel in raw:
        prev = next((m for m in reversed(merged[-6:]) if m[1] == cls and s - m[0] <= win), None)
        if prev is not None:
            prev[2] = max(prev[2], vel)
            skipped["merged"] += 1
            continue
        merged.append([s, cls, vel])
    return [{"sample": s, "class": c, "velocity": v} for s, c, v in merged], skipped


def alignment_offset(drums: np.ndarray, truth_drums: list[dict]) -> dict:
    """Constant audio-minus-MIDI offset of one E-GMD file, in samples.

    E-GMD states its audio is aligned to the MIDI within 2 ms, but in this subset many files
    sit a constant -16 to +24 ms off (no drift; the same for every drum class). The offset is
    measured on the isolated drum recording: the median distance from each MIDI note-on to the
    nearest onset-envelope peak, minus the distance the same envelope shows on Tier A's exact
    drums (TIER_A_DRUM_PEAK_MS). One constant per file, from all its hits, so per-event errors
    stay independent of it."""
    from m2m import dsp
    from m2m.timing_source import DEFAULTS, EnvelopeBank

    env = EnvelopeBank(drums.mean(axis=1), SR, DEFAULTS).envelope(None)
    d = []
    for e in truth_drums:
        hit = dsp.refine_peak(env, e["sample"], 30.0 * SR / 1000)
        if hit is not None:
            d.append((hit[0] - e["sample"]) * 1000.0 / SR)
    med = float(np.median(d)) if d else TIER_A_DRUM_PEAK_MS
    shift_ms = med - TIER_A_DRUM_PEAK_MS
    return {
        "median_peak_minus_midi_ms": med,
        "mad_ms": float(np.median(np.abs(np.asarray(d) - med))) if d else None,
        "reference_ms": TIER_A_DRUM_PEAK_MS,
        "applied_samples": int(round(shift_ms * SR / 1000)),
        "n": len(d),
    }


def backing_notes(bpm: Fraction, n_beats: int, rng) -> list[synth.Note]:
    F = Fraction
    notes = []
    for bar in range(n_beats // 4):
        base = F(bar * 4)
        root = synth.ROOTS[bar % len(synth.ROOTS)]
        for k in range(8):  # bass: straight 8ths, octave on the off-beats
            notes.append(
                synth.Note(
                    base + F(k, 2),
                    "bass",
                    "note",
                    0.8 if k % 2 == 0 else 0.6,
                    root + (12 if k % 2 else 0),
                    F(9, 20),
                )
            )
        for p in (root + 24, root + 27, root + 31):  # pad
            notes.append(synth.Note(base, "other", "pad", 0.35, p, F(4), pan=0.2))
        for k in (1, 3):  # off-beat chord stabs, in the snare's band
            for p in (root + 24, root + 28, root + 31):
                notes.append(
                    synth.Note(base + k + F(1, 2), "other", "note", 0.45, p, F(1, 4), pan=-0.25)
                )
        for _ in range(int(rng.integers(2, 5))):  # lead
            notes.append(
                synth.Note(
                    base + F(int(rng.integers(0, 8)), 2),
                    "other",
                    "note",
                    0.6,
                    int(rng.choice(synth.SCALE)) + 12,
                    F(1, 2),
                    pan=-0.3,
                )
            )
    return notes


def limiter_gain(
    mix: np.ndarray, ceiling: float, lookahead_ms: float = 3.0, release_ms: float = 60.0
) -> np.ndarray:
    """Look-ahead peak limiter: the gain falls before a peak arrives (as in mastering
    limiters), so it reshapes attacks without shifting where the sound starts."""
    peak = np.abs(mix).max(axis=1)
    la = max(1, int(lookahead_ms * SR / 1000))
    target = np.minimum(1.0, ceiling / np.maximum(maximum_filter1d(peak, size=2 * la + 1), 1e-9))
    g = uniform_filter1d(minimum_filter1d(target, size=2 * la + 1), size=la)
    a = np.exp(-1.0 / (release_ms * SR / 1000))
    out = np.empty_like(g)
    cur = 1.0
    for i, gi in enumerate(g):  # instant attack (already looked ahead), smooth release
        cur = gi if gi < cur else a * cur + (1 - a) * gi
        out[i] = cur
    return np.minimum(out, target)


def build_case(item: dict, files_dir: Path, out_root: Path, idx: int, limited: bool) -> dict:
    case_id = f"egmd{idx:02d}" + ("_lim" if limited else "")
    d = out_root / case_id
    (d / "stems").mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1000 + idx)

    drums, sr = sf.read(str(files_dir / item["audio_filename"]), dtype="float64", always_2d=True)
    if sr != SR:
        raise ValueError(f"{item['audio_filename']}: {sr} Hz")
    if drums.shape[1] == 1:
        drums = np.repeat(drums, 2, axis=1)
    midi = read_midi(files_dir / item["midi_filename"])
    bpm = Fraction(item["bpm"])
    spb = 60 * Fraction(SR) / bpm
    n_beats = int(min(MAX_SECONDS, drums.shape[0] / SR) * SR / spb) // 4 * 4
    length = int(round(n_beats * spb)) + int(1.0 * SR)
    drums = np.pad(drums, ((0, max(0, length - drums.shape[0])), (0, 0)))[:length]

    tm_doc = {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [0, 0, 1], "sample": 0, "display_bpm": f"{float(bpm):.3f}"},
            {"beat": [n_beats, 0, 1], "sample": int(round(n_beats * spb))},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
        "confidence": 1.0,
        "warnings": [],
    }
    tm = lattice.TempoMap(tm_doc["anchors"])
    stems = {s: np.zeros((length, 2)) for s in synth.STEMS}
    stems["drums"] = drums
    notes = backing_notes(bpm, n_beats, rng)
    class_gain = {c: g * 10 ** (rng.uniform(-2, 2) / 20) for c, g in synth.GAINS.items()}
    for nt in notes:
        nt.sample = tm.grid_sample(nt.beat)
        dur = tm.grid_sample(nt.beat + nt.dur_beats) - nt.sample
        sound = synth.render_sound(nt, dur, rng) * nt.vel * class_gain[nt.cls]
        end = min(length, nt.sample + len(sound))
        stems[nt.stem][nt.sample : end] += synth._pan(sound[: end - nt.sample], nt.pan)
    for s in ("bass", "other"):
        stems[s] = synth._reverb(stems[s], 0.1, rng)
    backing_rms = np.sqrt(np.mean((stems["bass"] + stems["other"]) ** 2))
    drums_rms = np.sqrt(np.mean(drums**2))
    ratio_db = float(rng.uniform(-4.0, 4.0))  # drums relative to backing
    scale = drums_rms / max(backing_rms, 1e-12) / 10 ** (ratio_db / 20)
    for s in ("bass", "other"):
        stems[s] = stems[s] * scale
    mix = sum(stems.values())
    info = {"drums_to_backing_db": ratio_db}
    if limited:
        drive = 10 ** (-7.0 / 20) / np.sqrt(np.mean(mix**2))
        stems = {s: x * drive for s, x in stems.items()}
        g = limiter_gain(sum(stems.values()), ceiling=10 ** (-0.3 / 20))[:, None]
        stems = {s: x * g for s, x in stems.items()}
        mix = sum(stems.values())
        info["limiter_min_gain_db"] = float(20 * np.log10(g.min()))
        info["limiter_drive_db"] = float(20 * np.log10(drive))
    else:
        peak_db = rng.uniform(-6.0, -1.0)
        k = 10 ** (peak_db / 20) / max(np.abs(mix).max(), 1e-9)
        stems = {s: x * k for s, x in stems.items()}
        mix = mix * k
    for s, x in stems.items():
        audio_io.write_flac16(d / "stems" / f"{s}.flac", x, SR)
    audio_io.write_flac16(d / "mix.flac", mix, SR)
    pcm, _ = audio_io.read_pcm16(d / "mix.flac")
    synth.encode_mp3(d / "mix.flac", d / "mix.320.mp3", 320)
    synth.encode_mp3(d / "mix.flac", d / "mix.128.mp3", 128)

    truth_drums, skipped = drum_truth(midi, length)
    offset = alignment_offset(drums, truth_drums)
    truth_drums = [{**e, "sample": e["sample"] + offset["applied_samples"]} for e in truth_drums]
    truth_drums = [e for e in truth_drums if 0 <= e["sample"] < length]
    truth_rows = [
        {
            "sample": e["sample"],
            "stem": "drums",
            "class": e["class"],
            "strength": e["velocity"] / 127,
        }
        for e in truth_drums
    ]
    for nt in notes:
        row = {
            "sample": nt.sample,
            "stem": nt.stem,
            "class": nt.cls,
            "strength": min(1.0, nt.vel),
            "pitch_midi": nt.pitch,
        }
        row["duration_samples"] = tm.grid_sample(nt.beat + nt.dur_beats) - nt.sample
        truth_rows.append(row)
    truth_rows.sort(key=lambda e: (e["sample"], e["stem"], e["class"], e.get("pitch_midi", -1)))
    snapper = lattice.Snapper(tm_doc, SR, lattice.settings(None))
    snaps = snapper.snap_all([e["sample"] for e in truth_rows])
    events = []
    for i, (e, (beat, dv, residual, on_grid)) in enumerate(zip(truth_rows, snaps, strict=True)):
        ev = {
            "id": f"t{i:05d}",
            "sample": e["sample"],
            "raw_sample": e["sample"],
            "beat": fraction_to_beat(beat),
            "snap_divisor": dv,
            "residual_samples": residual,
            "on_grid": on_grid,
        }
        if e.get("duration_samples"):
            ev["duration_samples"] = int(e["duration_samples"])
            ev["end_beat"] = fraction_to_beat(
                snapper.end_beat(beat, e["sample"] + e["duration_samples"], dv)
            )
        ev.update({"stem": e["stem"], "class": e["class"]})
        if e.get("pitch_midi") is not None:
            ev["pitch_midi"] = int(e["pitch_midi"])
        ev.update(
            {
                "strength": float(e["strength"]),
                "confidence": 1.0,
                "timing_confidence": 1.0,
                "timing_source": "detector",
                "source": "truth.egmd",
            }
        )
        events.append(ev)
    truth = {
        "format": "m2m-chart/0.1",
        "comment": f"Tier B (track S) case {case_id}: E-GMD {item['audio_filename']} ({item['kit_name']}) "
        f"with synthesized backing (m2m.egmd {BUILDER_VERSION}). Drum times are MIDI note-ons "
        "(E-GMD: audio aligned within 2 ms); backing times are exact.",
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
                "decoder": "none (lossless original written by m2m.egmd)",
            },
        },
        "sync_convention": {
            "reference": "attack_start",
            "bias_ms": 0,
            "note": "Drums: E-GMD MIDI note-on times. Backing: first sample of each synthesized sound.",
        },
        "tempo_map": tm_doc,
        "sections": [],
        "events": events,
        "charts": [],
        "provenance": {
            "pipeline": {
                "name": "m2m.egmd",
                "version": BUILDER_VERSION,
                "profile": "tier_b_egmd_mix",
                "config_sha256": sha256_json({"item": item, "limited": limited, "idx": idx}),
            },
            "models": {
                "truth.egmd": {
                    "name": "E-GMD v1.0.0 MIDI + m2m backing",
                    "version": BUILDER_VERSION,
                    "role": "ground truth",
                    "license": LICENSE,
                }
            },
            "created_utc": synth.GENERATED_UTC,
        },
    }
    errors = validate(truth, strict=True, snap_tolerance_ms=synth.TAU_MS)
    if errors:
        raise AssertionError(f"truth for {case_id} does not validate: {errors[:5]}")
    write_json(d / "truth.chart.json", truth)
    loud = stage0.loudness(d / "mix.flac")
    case = {
        "id": case_id,
        "builder_version": BUILDER_VERSION,
        "egmd": item,
        "limited": limited,
        "soft": False,
        "n_events": len(events),
        "n_drum_events": len(truth_drums),
        "drum_truth_skipped": skipped,
        "midi_alignment": offset,
        "duration_s": pcm.shape[0] / SR,
        "loudness": loud,
        "files": {
            p.relative_to(d).as_posix(): sha256_file(p) for p in sorted(d.rglob("*")) if p.is_file()
        },
        **info,
    }
    write_json(d / "case.json", case)
    return case


def build(subset_dir: Path, out_root: Path, log=print) -> dict:
    subset_dir, out_root = Path(subset_dir), Path(out_root)
    manifest = json.loads((subset_dir / "manifest.json").read_text())
    items, cases = [], {}
    for idx, item in enumerate(manifest["items"]):
        for limited in (False, True):
            c = build_case(item, subset_dir / "files", out_root, idx, limited)
            log(
                f"  {c['id']}: {c['n_drum_events']} drum hits, {c['duration_s']:.1f} s, "
                f"{c['loudness']['integrated_lufs']} LUFS, {item['kit_name']}"
            )
            cases[c["id"]] = {
                k: c[k] for k in ("n_events", "n_drum_events", "duration_s", "limited", "loudness")
            }
            mad = c["midi_alignment"]["mad_ms"]
            excluded = (
                f"ambiguous drum attacks: onset peaks on the isolated drum recording scatter "
                f"{mad:.1f} ms (MAD) around the MIDI (rule: > {MAX_TRUTH_MAD_MS:g} ms)"
                if mad is not None and mad > MAX_TRUTH_MAD_MS
                else None
            )
            cases[c["id"]]["excluded"] = excluded
            for variant, fname in synth.VARIANTS.items():
                row = {
                    "id": f"{c['id']}/{variant}",
                    "case": c["id"],
                    "variant": variant,
                    "file": f"{c['id']}/{fname}",
                    "truth": f"{c['id']}/truth.chart.json",
                    "kind": "egmd_mix",
                    "soft": False,
                }
                if excluded:
                    row["excluded"] = excluded
                items.append(row)
    index = {
        # Versioned like Tier A, so results on different builds never rank together.
        "dataset": f"tier_b_egmd_mix@{BUILDER_VERSION}",
        "tier": "B",
        "generator_version": BUILDER_VERSION,
        "synth_version": synth.GENERATOR_VERSION,
        "license": LICENSE,
        "source": manifest["source"],
        "cases": cases,
        "items": items,
        "items_sha256": synth.items_sha256(i["id"] for i in items),
        "note": "Items with 'excluded' set are skipped by m2m sepeval (truth too ambiguous to time).",
    }
    write_json(out_root / "index.json", index)
    return index
