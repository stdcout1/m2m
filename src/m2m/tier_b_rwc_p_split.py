"""Tier B for split charts on recorded pop songs: RWC-P excerpts with note truth (track SPLIT).

RWC Music Database: Popular Music (RWC-P; Goto, Hashiguchi, Nishimura and Oka, ISMIR 2002) is
100 Japanese and English pop songs recorded for research, sung by real singers, mixed in a
studio; there are no stems. Since February 2026 its audio is on Zenodo ("RWC 2.0", record
18656623, CC BY-NC 4.0: research, not commercial use; Goto, Balke and Mueller), and its
annotations are in rwc-music/rwc-annotations (CC BY-NC 4.0; Balke et al., "RWC Revisited",
TISMIR 2026), fetched at a pinned commit:

- MIDI aligned to the audio: each song's MIDI, transcribed by professionals of Japan's
  karaoke industry, warped onto the recording with DTW (SyncToolbox) and checked by listening
  in 2026. No millisecond accuracy is reported, and note-level discrepancies were left;
- which MIDI track(s) hold the singing voice, with a semitone offset
  (metadata_mapping_vocals.csv);
- AIST's melody F0 in 10 ms frames (Goto, ISMIR 2006; 0 Hz where no melody), initialised
  from the vocal track before mixdown where one existed and adjusted by hand on the
  recording, so it is timed by the audio, not by the MIDI;
- beats with their position in the bar (AIST, likewise adjusted by hand on the recording).

`build` turns each chosen song into one item laid out like Tier A:

- a SECONDS-long excerpt starting LEAD_IN_S before an annotated downbeat: the window with the
  most vocal onsets inside the annotated music (metadata.csv audio_start to audio_end), then
  the most onsets of all; FADE_S fades at both ends;
- mix.flac: the CD audio (44.1 kHz, 16 bit, stereo), cut, level unchanged; no stems, so only
  separated runs (no `--oracle stems`);
- truth.chart.json: a tempo map with an anchor on every annotated beat (beat 0 on the
  excerpt's first downbeat, bars from the annotated downbeats), and one event per MIDI note-on
  inside the excerpt (not within EDGE_S of either end): the mapped vocal tracks as `vocals`
  (pitch minus the mapping's SemitoneOffset, checked against the F0's octave); drums (channel
  10, or a track named DRUM...) by the General MIDI percussion map of m2m.tier_b_slakh_split;
  every other track by its General MIDI program: 0-7 piano, 24-31 guitar, 32-39 bass, the rest
  `other`. Pitched notes carry their MIDI length; one held past the excerpt ends at its last
  sample, as a chart's does (lattice step 5; case.json `lengths_cut_at_end` counts them).

Two truth sources, by how well they are timed:

- `truth.rwc_f0`: a vocal note paired with a voicing onset of the F0 is timed by it. A
  voicing onset is the midpoint between the last silent and the first voiced frame of a
  voiced run of at least F0_MIN_RUN frames; pairs are one to one, nearest first, within
  F0_MATCH_MS and F0_PITCH_TOL semitones (the run's first 100 ms against the note). That is
  the start of the vowel, after any unvoiced consonant, to within about 5 ms (10 ms frames).
  Notes that begin without a break in the voice (legato, melisma, voiced consonants) have no
  voicing onset and stay MIDI-timed;
- `truth.rwc_midi`: every other event, the aligned MIDI's note-on. splitmetrics treats it as
  loose: `*_tight` metrics drop it, so the other parts rank at 20 and 50 ms only, and the
  vocals' `*_tight` metrics are scored on the F0-timed notes alone.

How far the MIDI's vocal note-ons sit from the voicing onsets they were paired with is in
case.json `f0_check` (F0 minus MIDI, per song and per excerpt).

The song order is a fixed seeded shuffle of the songs with every annotation; songs are built
in that order until N pass. Two songs are left out (LEFT_OUT_SONGS): RWC_P009, whose MIDI drums
contain transcription errors (Balke et al. 2026), and RWC_P026, whose mapped vocal track is,
in the chorus, "the back vocals or some instrument" (the mapping's own comment). The mapping's
other comments (octave slips in P003 and P031, an upper harmony at three places in P099) touch
pitch, not timing; tracks it marks as not the main melody (P031, P073) are sung lines in the
vocal stem and stay vocals, MIDI-timed.

Usage: python -m m2m.tier_b_rwc_p_split build [AUDIO_DIR] [ANNOTATIONS_DIR] [OUT] [--n 30]
       [--seed 2002]
"""

from __future__ import annotations

import argparse
import csv
import random
import shutil
import struct
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np
import soundfile as sf

from m2m import audio as audio_io
from m2m import lattice, synth
from m2m.jsonio import sha256_file, sha256_json, write_json
from m2m.paths import datasets_dir
from m2m.tier_b_slakh_split import GM_DRUMS, MidiNote, TickClock, _vlq, truth_length
from m2m.timebase import fraction_to_beat
from m2m.validate import validate

BUILDER_VERSION = "0.2.0"
DATASET = "tier_b_rwc_p_split"
LICENSE = "CC-BY-NC-4.0"
SOURCE = (
    "RWC Music Database: Popular Music (RWC-P; Goto et al., ISMIR 2002), RWC 2.0 audio "
    "(Zenodo record 18656623, https://zenodo.org/records/18656623, CC BY-NC 4.0) and "
    "annotations (https://github.com/rwc-music/rwc-annotations, CC BY-NC 4.0)"
)
SR = 44100
SECONDS = 45.0
LEAD_IN_S = 1.0
FADE_S = 0.02
EDGE_S = 0.1
MERGE_S = 0.02  # onsets within 20 ms are one (splitmetrics.MERGE_MS)
MIN_VOCAL_ONSETS = 40
F0_MATCH_MS = 150.0  # a vocal note-on and a voicing onset further apart are not paired
F0_PITCH_TOL = 1.5  # semitones, sung note pitch against the voiced run's first 100 ms
F0_MIN_RUN = 3  # frames (30 ms): a shorter voiced run is no onset
F0_PITCH_FRAMES = 10  # frames (100 ms) of a voiced run that give its pitch
SOURCE_MIDI = "truth.rwc_midi"
SOURCE_F0 = "truth.rwc_f0"
TIMING_CONFIDENCE = {SOURCE_MIDI: 0.5, SOURCE_F0: 0.9}
LEFT_OUT_SONGS = {
    "RWC_P009": "MIDI drums contain transcription errors (Balke et al. 2026)",
    "RWC_P026": "vocal mapping: in the chorus the mapped track is the back vocals or an "
    "instrument, not the main melody",
}
PARTS = ("drums", "bass", "guitar", "piano", "vocals", "other")


# ------------------------------------------------------------------------------------ #
# Annotations
# ------------------------------------------------------------------------------------ #


@dataclass
class Track:
    index: int
    name: str
    channels: set[int]
    program: int | None
    notes: list[tuple[MidiNote, int]]  # (note, channel)


def parse_midi_tracks(path: Path) -> dict:
    """Division, tempo changes and each track's name, channels, first program and notes."""
    data = Path(path).read_bytes()
    if data[:4] != b"MThd":
        raise ValueError(f"{path}: not a MIDI file")
    hlen = struct.unpack(">I", data[4:8])[0]
    _fmt, ntrk, division = struct.unpack(">HHH", data[8:14])
    if division & 0x8000:
        raise ValueError(f"{path}: SMPTE time division is not supported")
    i = 8 + hlen
    tempos: list[tuple[int, int]] = []
    tracks: list[Track] = []
    for k in range(ntrk):
        if data[i : i + 4] != b"MTrk":
            raise ValueError(f"{path}: bad track chunk")
        tlen = struct.unpack(">I", data[i + 4 : i + 8])[0]
        j, end = i + 8, i + 8 + tlen
        tick, status = 0, 0
        tr = Track(k, "", set(), None, [])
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
                elif mtype == 0x03 and not tr.name:
                    tr.name = body.decode("latin-1", "replace").strip()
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
            if kind == 0xC0 and args and tr.program is None:
                tr.program = args[0]
            if kind in (0x80, 0x90) and len(args) == 2:
                key = (ch, args[0])
                if kind == 0x90 and args[1] > 0:
                    tr.channels.add(ch)
                    stack = open_notes.setdefault(key, [])
                    if stack:  # re-struck before its note-off: the old note ends here
                        on, vel = stack.pop(0)
                        tr.notes.append((MidiNote(on, tick, args[0], vel), ch))
                    stack.append((tick, args[1]))
                elif open_notes.get(key):
                    on, vel = open_notes[key].pop(0)
                    tr.notes.append((MidiNote(on, tick, args[0], vel), ch))
        for (ch, pitch), stack in open_notes.items():
            for on, vel in stack:
                tr.notes.append((MidiNote(on, max(tick, on + 1), pitch, vel), ch))
        tr.notes.sort(key=lambda nc: (nc[0].on, nc[0].pitch))
        tracks.append(tr)
        i = end
    return {"division": division, "tempos": tempos, "tracks": tracks}


def read_rows(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter=";"))


def vocal_mapping(path: Path) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in read_rows(path):
        out.setdefault(r["RWCID"], []).append(
            {
                "track": int(r["MIDITrackNo"]),
                "name": r["MIDITrackName"].strip(),
                "offset": int(r["SemitoneOffset"] or 0),
                "comment": (r.get("comment") or "").strip(),
            }
        )
    return out


def read_f0(path: Path) -> tuple[np.ndarray, np.ndarray]:
    rows = read_rows(path)
    return (
        np.array([float(r["t"]) for r in rows]),
        np.array([float(r["f0"]) for r in rows]),
    )


def read_beats(path: Path) -> list[tuple[float, int]]:
    return [(float(r["t"]), int(r["beat"])) for r in read_rows(path)]


def part_of_track(tr: Track, vocal_tracks: set[int]) -> str:
    if tr.index in vocal_tracks:
        return "vocals"
    if 9 in tr.channels or "DRUM" in tr.name.upper():
        return "drums"
    prog = tr.program or 0
    if prog <= 7:
        return "piano"
    if 24 <= prog <= 31:
        return "guitar"
    if 32 <= prog <= 39:
        return "bass"
    return "other"


# ------------------------------------------------------------------------------------ #
# The F0 check and the octave correction
# ------------------------------------------------------------------------------------ #


def _midi_pitch(f0: np.ndarray) -> np.ndarray:
    out = np.full(f0.shape, np.nan)
    v = f0 > 0
    out[v] = 69.0 + 12.0 * np.log2(f0[v] / 440.0)
    return out


def octave_correction(notes: list[tuple[float, float, int]], t: np.ndarray, p: np.ndarray) -> int:
    """Semitones (a multiple of 12) to add to the vocal pitch to reach the sung F0: the median
    over notes of F0 pitch minus note pitch, inside each note (30 ms from its ends)."""
    d = []
    for on, off, pitch in notes:
        sel = (t >= on + 0.03) & (t <= off - 0.03) & ~np.isnan(p)
        if np.any(sel):
            d.append(float(np.median(p[sel])) - pitch)
    if not d:
        return 0
    return int(12 * round(float(np.median(d)) / 12))


def voicing_onsets(t: np.ndarray, p: np.ndarray) -> list[tuple[float, float]]:
    """(seconds, pitch) of each voicing onset in an F0 track: halfway between the last silent
    frame and the first voiced one of a voiced run of at least F0_MIN_RUN frames; the pitch is
    the median over the run's first F0_PITCH_FRAMES frames."""
    voiced = ~np.isnan(p)
    out: list[tuple[float, float]] = []
    k, n = 1, len(t)
    while k < n:
        if not voiced[k] or voiced[k - 1]:
            k += 1
            continue
        j = k
        while j < n and voiced[j]:
            j += 1
        if j - k >= F0_MIN_RUN:
            out.append((0.5 * float(t[k - 1] + t[k]), float(np.median(p[k : k + F0_PITCH_FRAMES]))))
        k = j
    return out


def match_voicing(
    notes: list[tuple[float, float, int]], onsets: list[tuple[float, float]]
) -> dict[int, int]:
    """Note index -> voicing-onset index, one to one, nearest pairs first: pairs within
    F0_MATCH_MS whose pitches agree within F0_PITCH_TOL."""
    times = np.array([o for o, _ in onsets])
    w = F0_MATCH_MS / 1000.0
    cands = []
    for i, (on, _off, pitch) in enumerate(notes):
        lo = int(np.searchsorted(times, on - w))
        hi = int(np.searchsorted(times, on + w, side="right"))
        for j in range(lo, hi):
            if abs(onsets[j][1] - pitch) <= F0_PITCH_TOL:
                cands.append((abs(float(times[j]) - on), i, j))
    cands.sort()
    out: dict[int, int] = {}
    taken: set[int] = set()
    for _d, i, j in cands:
        if i in out or j in taken:
            continue
        out[i] = j
        taken.add(j)
    return out


def _stats(d: list[float]) -> dict:
    if not d:
        return {"n": 0}
    a = np.array(d)
    med = float(np.median(a))
    dev = np.abs(a - med)
    return {
        "n": len(d),
        "median_ms": round(med, 2),
        "mad_ms": round(float(np.median(dev)), 2),
        "p95_abs_dev_ms": round(float(np.percentile(dev, 95)), 2),
        **{
            f"within_{tol}ms": round(float(np.mean(np.abs(a) <= tol + 1e-6)), 3)
            for tol in (10, 20, 50)
        },
    }


# ------------------------------------------------------------------------------------ #
# Excerpts
# ------------------------------------------------------------------------------------ #


def merged(times: list[float]) -> list[float]:
    out: list[float] = []
    for x in sorted(times):
        if not out or x - out[-1] > MERGE_S:
            out.append(x)
    return out


def choose_window(
    vocal_on: list[float], all_on: list[float], downbeats: list[float], lo: float, hi: float
) -> tuple[float, dict]:
    """The downbeat (seconds) the excerpt's beat 0 sits on, and the score that chose it."""
    v, a = np.array(merged(vocal_on)), np.array(merged(all_on))
    best, best_key, info = None, None, {}
    for db in downbeats:
        start = db - LEAD_IN_S
        end = start + SECONDS
        if start < lo or end > hi:
            continue
        a0, a1 = start + EDGE_S, end - EDGE_S
        nv = int(np.sum((v >= a0) & (v < a1)))
        na = int(np.sum((a >= a0) & (a < a1)))
        key = (nv, na)
        if best_key is None or key > best_key:
            best, best_key = db, key
            info = {"vocal_onsets": nv, "all_onsets": na}
    if best is None:
        raise ValueError("no downbeat leaves a whole excerpt inside the music")
    return best, info


def fades(n: int) -> np.ndarray:
    w = np.ones(n)
    k = max(1, int(round(FADE_S * SR)))
    ramp = np.linspace(0.0, 1.0, k, endpoint=False)
    w[:k] = ramp
    w[n - k :] = ramp[::-1]
    return w


def tempo_map_doc(beats: list[tuple[float, int]], b0_time: float, start: float, n: int) -> dict:
    """Anchors on the annotated beats from beat 0 (the excerpt's first downbeat) to the last
    beat inside the excerpt; bars from the annotated downbeats (quarter-note beats)."""
    times = [b for b, _ in beats]
    k0 = min(range(len(beats)), key=lambda k: abs(times[k] - b0_time))
    if beats[k0][1] != 1:
        raise ValueError("beat 0 is not an annotated downbeat")

    def sample_of(x: float) -> int:
        return int(round((x - start) * SR))

    anchors = []
    k = k0
    while k < len(beats) and sample_of(times[k]) <= n - 1:
        anchors.append({"beat": [k - k0, 0, 1], "sample": sample_of(times[k])})
        k += 1
    if len(anchors) < 2:
        raise ValueError("excerpt holds no whole beat")
    for a, b in zip(anchors[:-1], anchors[1:], strict=True):
        if b["sample"] <= a["sample"]:
            raise ValueError("annotated beats not increasing")
        a["display_bpm"] = f"{60 * SR / (b['sample'] - a['sample']):.3f}"
    # Bar lengths from the downbeats (positions restart at 1).
    sigs: list[dict] = []
    last = None
    k = k0
    while k < k0 + len(anchors):
        j = k + 1
        while j < len(beats) and beats[j][1] != 1:
            j += 1
        length = j - k
        if length != last:
            sigs.append({"beat": [k - k0, 0, 1], "numerator": length, "denominator": 4})
            last = length
        k = j
    return {
        "kind": "piecewise_constant",
        "anchors": anchors,
        "time_signatures": sigs,
        "confidence": 1.0,
        "warnings": [],
    }


def build_case(song: str, audio_dir: Path, ann: Path, out_root: Path, meta: dict) -> dict:
    if song in LEFT_OUT_SONGS:
        raise ValueError(LEFT_OUT_SONGS[song])
    pre = ann / "01_annotations_preprocessed"
    mapping = vocal_mapping(pre / "MIDI_aligned" / "metadata_mapping_vocals.csv").get(song)
    if not mapping:
        raise ValueError("no vocal track mapped")
    midi = parse_midi_tracks(pre / "MIDI_aligned" / "RWC-P" / f"{song}.mid")
    clock = TickClock(midi["tempos"], midi["division"])
    vocal_tracks = {m["track"] for m in mapping}
    for m in mapping:
        if m["track"] >= len(midi["tracks"]):
            raise ValueError(f"mapped vocal track {m['track']} missing")
        if midi["tracks"][m["track"]].name.upper() != m["name"].upper():
            raise ValueError(f"track {m['track']} is {midi['tracks'][m['track']].name!r}")
    f0_t, f0_hz = read_f0(pre / "melody" / "RWC-P" / f"{song}.csv")
    f0_p = _midi_pitch(f0_hz)
    beats = read_beats(pre / "beats" / "RWC-P" / f"{song}.csv")
    wav = audio_dir / f"{song}.wav"
    info = sf.info(str(wav))
    if int(info.samplerate) != SR:
        raise ValueError(f"{wav}: {info.samplerate} Hz")

    # Notes in seconds, per part.
    notes: list[dict] = []
    for tr in midi["tracks"]:
        part = part_of_track(tr, vocal_tracks)
        for nt, ch in tr.notes:
            notes.append(
                {
                    "on": clock.seconds(nt.on),
                    "off": clock.seconds(nt.off),
                    "pitch": nt.pitch,
                    "velocity": nt.velocity,
                    "part": part,
                    "track": tr.index,
                    "channel": ch,
                }
            )
    vocal = [x for x in notes if x["part"] == "vocals"]
    if not vocal:
        raise ValueError("mapped vocal tracks have no notes")
    # Sung pitch: each mapped track is written SemitoneOffset above the voice. The F0 checks it.
    offset_of = {m["track"]: m["offset"] for m in mapping}
    for v in vocal:
        v["pitch"] -= offset_of[v["track"]]
    sung = [(float(v["on"]), float(v["off"]), v["pitch"]) for v in vocal]
    residual = octave_correction(sung, f0_t, f0_p)
    if residual:
        raise ValueError(f"vocal pitch after the mapping's offset is {-residual} off the F0")
    # Vocal note-ons paired with the F0's voicing onsets, over the whole song.
    onsets = voicing_onsets(f0_t, f0_p)
    pairs = match_voicing(sung, onsets)
    for i, v in enumerate(vocal):
        v["f0_on"] = onsets[pairs[i]][0] if i in pairs else None

    lo = float(meta.get("audio_start") or 0.0)
    hi = float(meta.get("audio_end") or info.duration)
    downbeats = [b for b, pos in beats if pos == 1]
    chartable_all = [
        float(x["on"]) for x in notes if x["part"] != "drums" or GM_DRUMS.get(x["pitch"])
    ]
    b0, window = choose_window([float(x["on"]) for x in vocal], chartable_all, downbeats, lo, hi)
    if window["vocal_onsets"] < MIN_VOCAL_ONSETS:
        raise ValueError(f"best excerpt holds {window['vocal_onsets']} vocal onsets")
    start = b0 - LEAD_IN_S
    n = int(round(SECONDS * SR))
    a = int(round(start * SR))
    x, _ = sf.read(str(wav), start=a, stop=a + n, dtype="float64", always_2d=True)
    if len(x) < n:
        x = np.pad(x, ((0, n - len(x)), (0, 0)))
    x = x * fades(n)[:, None]
    d = out_root / song
    d.mkdir(parents=True, exist_ok=True)
    audio_io.write_flac16(d / "mix.flac", x, SR)
    pcm, _ = audio_io.read_pcm16(d / "mix.flac")

    # How far the MIDI's vocal note-ons sit from the voicing onsets they were paired with.
    def f0_minus_midi_ms(sel: list[dict]) -> list[float]:
        return [(v["f0_on"] - float(v["on"])) * 1000.0 for v in sel if v["f0_on"] is not None]

    in_ex = [v for v in vocal if EDGE_S <= float(v["on"]) - start < SECONDS - EDGE_S]
    f0_check = {
        "mapping_offsets": sorted({m["offset"] for m in mapping}),
        "voicing_onsets_in_song": len(onsets),
        "song": {"notes": len(vocal), **_stats(f0_minus_midi_ms(vocal))},
        "excerpt": {"notes": len(in_ex), **_stats(f0_minus_midi_ms(in_ex))},
    }

    # Truth events: the paired voicing onset for a vocal note, else the MIDI note-on.
    tm_doc = tempo_map_doc(beats, b0, start, n)
    rows, left_out = [], {}
    for x_ in notes:
        src, on = SOURCE_MIDI, x_["on"]
        if x_.get("f0_on") is not None:
            src, on = SOURCE_F0, Fraction(x_["f0_on"])
        rel = on - Fraction(start)
        if not (Fraction(EDGE_S) <= rel < Fraction(SECONDS) - Fraction(EDGE_S)):
            continue
        if x_["part"] == "drums":
            cls = GM_DRUMS.get(x_["pitch"])
            if cls is None:
                key = f"drum key {x_['pitch']}"
                left_out[key] = left_out.get(key, 0) + 1
                continue
        else:
            cls = "note"
        s = int(round(rel * SR))
        row = {"sample": s, "stem": x_["part"], "class": cls, "track": x_["track"], "source": src}
        row["strength"] = min(1.0, x_["velocity"] / 127)
        if x_["part"] != "drums":
            row["pitch_midi"] = int(min(127, max(0, x_["pitch"])))
            row["duration_samples"] = max(1, int(round((x_["off"] - Fraction(start)) * SR)) - s)
        rows.append(row)
    rows.sort(
        key=lambda e: (e["sample"], e["stem"], e["class"], e.get("pitch_midi", -1), e["track"])
    )
    snapper = lattice.Snapper(tm_doc, SR, lattice.settings(None), n)
    snaps = snapper.snap_all([e["sample"] for e in rows])
    events = []
    clipped: dict[str, int] = {}
    for i, (e, (beat, dv, residual, on_grid)) in enumerate(zip(rows, snaps, strict=True)):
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
            held = truth_length(snapper, beat, e["sample"], e["duration_samples"], dv)
            if held is None or held[0] < e["duration_samples"]:
                clipped[e["stem"]] = clipped.get(e["stem"], 0) + 1
            if held is not None:
                ev["duration_samples"] = held[0]
                ev["end_beat"] = fraction_to_beat(held[1])
        ev.update({"stem": e["stem"], "class": e["class"]})
        if e.get("pitch_midi") is not None:
            ev["pitch_midi"] = e["pitch_midi"]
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
        "comment": f"Tier B (track SPLIT) case {song}: a {SECONDS:g} s RWC-P excerpt "
        f"(m2m.tier_b_rwc_p_split {BUILDER_VERSION}). Vocal notes paired with a voicing onset "
        "of AIST's F0 are timed by it; every other time is an aligned-MIDI note-on (loose).",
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
                "decoder": "none (lossless excerpt written by m2m.tier_b_rwc_p_split)",
            },
        },
        "sync_convention": {
            "reference": "attack_start",
            "bias_ms": 0,
            "note": "truth.rwc_f0: a vocal note's voicing onset in AIST's F0 annotation (10 ms "
            "frames; the vowel's start, after any unvoiced consonant). truth.rwc_midi: note-on of "
            "the RWC 2.0 aligned MIDI (karaoke transcription warped onto the recording with DTW; "
            "loose). See case.json f0_check.",
        },
        "tempo_map": tm_doc,
        "sections": [],
        "events": events,
        "charts": [],
        "provenance": {
            "pipeline": {
                "name": "m2m.tier_b_rwc_p_split",
                "version": BUILDER_VERSION,
                "profile": DATASET,
                "config_sha256": sha256_json(
                    {"case": song, "seconds": SECONDS, "lead_in": LEAD_IN_S, "b0": b0}
                ),
            },
            "models": {
                SOURCE_MIDI: {
                    "name": "RWC 2.0 aligned MIDI (DTW, checked by listening; timing loose)",
                    "version": BUILDER_VERSION,
                    "role": "ground truth",
                    "license": LICENSE,
                },
                SOURCE_F0: {
                    "name": "AIST Annotation melody F0 (Goto 2006), voicing onsets paired with "
                    "the aligned MIDI's vocal notes",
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
        raise AssertionError(f"truth for {song} does not validate: {errors[:5]}")
    write_json(d / "truth.chart.json", truth)
    counts: dict[str, int] = {}
    for e in events:
        k = f"{e['stem']}:{e['class']}"
        counts[k] = counts.get(k, 0) + 1
    tracks = [
        {
            "track": tr.index,
            "name": tr.name,
            "program": tr.program,
            "channels": sorted(tr.channels),
            "part": part_of_track(tr, vocal_tracks),
            "notes": len(tr.notes),
        }
        for tr in midi["tracks"]
        if tr.notes
    ]
    case = {
        "id": song,
        "builder_version": BUILDER_VERSION,
        "title": meta.get("Title"),
        "artist": meta.get("Artist"),
        "singer": meta.get("SingerInformation"),
        "language": meta.get("SingingLanguage"),
        "live_instruments": meta.get("LiveInstruments"),
        "drums": meta.get("DrumInformation"),
        "excerpt": {
            "start_s_in_song": round(start, 6),
            "seconds": SECONDS,
            "beat0_s": b0,
            "lead_in_s": LEAD_IN_S,
            **window,
        },
        "vocal_mapping": mapping,
        "f0_check": f0_check,
        "tracks": tracks,
        "events_by_part_class": dict(sorted(counts.items())),
        "lengths_cut_at_end": dict(sorted(clipped.items())),
        "left_out_drum_notes": dict(sorted(left_out.items())),
        "files": {
            p.relative_to(d).as_posix(): sha256_file(p) for p in sorted(d.rglob("*")) if p.is_file()
        },
    }
    write_json(d / "case.json", case)
    return case


def song_order(ann: Path, seed: int) -> list[str]:
    """RWC-P songs with every annotation used here, sorted, then shuffled with `seed`."""
    pre = ann / "01_annotations_preprocessed"
    names = []
    for p in sorted((pre / "MIDI_aligned" / "RWC-P").glob("RWC_P*.mid")):
        s = p.stem
        if all((pre / sub / "RWC-P" / f"{s}.csv").exists() for sub in ("melody", "beats")):
            names.append(s)
    random.Random(seed).shuffle(names)
    return names


def build(
    audio_dir: Path, ann: Path, out_root: Path, n: int = 30, seed: int = 2002, log=print
) -> dict:
    audio_dir, ann, out_root = Path(audio_dir), Path(ann), Path(out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    meta = {r["RWCID"]: r for r in read_rows(ann / "metadata.csv")}
    order = song_order(ann, seed)
    items, cases, skipped = [], {}, {}
    for song in order:
        if len(items) >= n:
            break
        try:
            c = build_case(song, audio_dir, ann, out_root, meta.get(song, {}))
        except ValueError as e:
            skipped[song] = str(e)
            log(f"  {song}: skipped ({e})")
            if (out_root / song).exists():
                shutil.rmtree(out_root / song)
            continue
        fc = c["f0_check"]["song"]
        log(
            f"  {song}: {sum(c['events_by_part_class'].values())} events, "
            f"{c['excerpt']['vocal_onsets']} vocal onsets; F0 check median "
            f"{fc.get('median_ms')} ms, MAD {fc.get('mad_ms')} ms ({fc.get('n')} of {fc.get('notes')})"
        )
        cases[song] = {
            "events_by_part_class": c["events_by_part_class"],
            "excerpt": c["excerpt"],
            "f0_check": c["f0_check"],
        }
        items.append(
            {
                "id": f"{song}/flac",
                "case": song,
                "variant": "flac",
                "file": f"{song}/mix.flac",
                "truth": f"{song}/truth.chart.json",
                "kind": "rwc_excerpt",
                "soft": False,
            }
        )
    commit = next(
        (c.read_text().strip() for c in (ann / "COMMIT", ann.parent / "COMMIT") if c.exists()),
        None,
    )
    index = {
        "dataset": f"{DATASET}@{BUILDER_VERSION}",
        "tier": "B",
        "generator_version": BUILDER_VERSION,
        "license": LICENSE,
        "source": SOURCE,
        "annotations_commit": commit,
        "selection": {"seed": seed, "n": n, "order": order, "left_out": LEFT_OUT_SONGS},
        "cases": cases,
        "skipped": skipped,
        "items": items,
        "items_sha256": synth.items_sha256(i["id"] for i in items),
        "note": "Recorded pop songs, no stems: separated runs only. Every truth event is "
        "truth.rwc_midi (aligned MIDI, loose: no *_tight metrics); case.json f0_check says how "
        "far vocal note-ons sit from AIST's F0.",
    }
    write_json(out_root / "index.json", index)
    return index


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build the dataset from RWC-P audio and the annotations")
    b.add_argument("audio", nargs="?", type=Path, default=None)
    b.add_argument("ann", nargs="?", type=Path, default=None)
    b.add_argument("out", nargs="?", type=Path, default=None)
    b.add_argument("--n", type=int, default=30)
    b.add_argument("--seed", type=int, default=2002)
    a = ap.parse_args(argv)
    audio = a.audio or datasets_dir() / "rwc_p_raw" / "RWC-P"
    ann = a.ann or next((datasets_dir() / "rwc_annotations_raw").glob("rwc-annotations-*"))
    out = a.out or datasets_dir() / DATASET
    index = build(audio, ann, out, a.n, a.seed)
    print(f"{len(index['items'])} items written to {out}; skipped {index['skipped']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
