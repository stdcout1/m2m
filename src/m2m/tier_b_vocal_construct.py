"""Tier B (track V): a constructed vocal benchmark with vocal truth from the audio.

Each song is a Slakh2100-redux test-split excerpt (the backing: `tier_b_slakh_test_split`,
60 s, its stems and truth unchanged) plus a lead vocal made of real sung phrases from
vocadito (Bittner et al. 2021; CC BY 4.0). A phrase is only shifted by a whole number of
samples, never stretched or resampled, so that its first note's vowel onset lands on a beat
of the backing; the vocal is scaled by one gain per song, drawn from GAIN_DB.

Two steps:

- `plan` (needs the labeller once, for the placement landmarks) writes the manifest beside
  this module (`tier_b_vocal_construct.manifest.json`, committed, no audio): the groups of
  singers, each song's backing, gain and phrases (source track, source span, shift). The
  plan is a pure function of the sources and SEED.
- `build` reads the manifest and writes the dataset: per song `mix.flac` (backing plus
  vocal), `voice.flac` (the vocal alone), `stems/` (the backing's stems and `vocals.flac`),
  `truth.chart.json` (the backing's events and the vocal notes), `truth.voice.chart.json`
  (the vocal notes alone), `landmarks.json` (every landmark of every vocal note) and
  `case.json`. Rebuilds byte for byte from the manifest and the sources.

Vocal truth. The notes are vocadito's two annotators' (A1, A2), matched one to one within
MATCH_S; every time is m2m.vocal_ref's, measured on the written `stems/vocals.flac`, with
the annotations as hints only. A note is `truth.vocal_ref` (tight) when both annotators have
it and the labeller's chart time is robust (vocal_ref.robust: a 1 dB change of level moves
it by at most 3 ms, the power does not fall back below the level before the attack peak,
the rise passes the level by 3 dB, and no missed voicing before a voicing start). Every
other note is `truth.vocal_ref_loose` (in splitmetrics.LOOSE_SOURCES): the labeller's time
when it has one, else the annotators' mean onset.

Groups. vocadito's singers are split by a seeded shuffle into `calibration` and
`evaluation` (half the tracks each); a song uses phrases of one group only. A detector is
calibrated (bias, thresholds) on calibration songs and reported on evaluation songs.

Gain. Vocal-to-backing ratio, RMS over the 30 ms blocks where the vocal sounds (its block
power within 30 dB of its 95th percentile block), uniform in GAIN_DB. The range spans the
ratios reported for commercial mixes: original vocal-to-accompaniment ratios averaging
-4.6 dB (SD 3.4) in Knoll & Siedenburg 2022, Music & Science, "The optimal mix?
Presentation order affects preference ratings of vocal amplitude levels in popular music",
https://journals.sagepub.com/doi/full/10.1177/20592043221142712; a lead-to-accompaniment
ratio near 1 dB since about 1975 in "Lead-vocal level in recordings of popular music
1946-2020", JASA Express Letters 3(4) 043201 (2023),
https://pubs.aip.org/asa/jel/article/3/4/043201/2885300 (both read in search abstracts
only: unverified in detail).

Usage: python -m m2m.tier_b_vocal_construct plan [--n 20] [--seed 2026]
       python -m m2m.tier_b_vocal_construct build [OUT]
"""

from __future__ import annotations

import argparse
import csv
import os
import random
from fractions import Fraction
from pathlib import Path

import numpy as np
import soundfile as sf

from m2m import audio as audio_io
from m2m import lattice, synth
from m2m import vocal_ref as vr
from m2m.jsonio import read_json, sha256_file, sha256_json, write_json
from m2m.paths import datasets_dir
from m2m.tier_b_slakh_split import truth_length
from m2m.timebase import TempoMap, fraction_to_beat
from m2m.validate import validate

BUILDER_VERSION = "0.2.0"  # the dataset (index.json)
# A song's files: changes only when a song's build changes, so adding songs to the dataset
# leaves the existing ones byte for byte. 0.2.0: vocal truth from vocal_ref 0.2.0.
SONG_VERSION = "0.2.0"
DATASET = "tier_b_vocal_construct"
LICENSE = "CC-BY-4.0"
SOURCE = (
    "Backings: Slakh2100-redux test split via tier_b_slakh_test_split (Zenodo 4599666, "
    "CC BY 4.0). Vocals: vocadito (Bittner et al. 2021, Zenodo 5557945, CC BY 4.0)."
)
BACKING = "tier_b_slakh_test_split"
VOCAL_SOURCE = "vocadito"
SR = 44100
SEED = 2026
N_SONGS = 20
GAIN_DB = (-6.0, 2.0)
MATCH_S = 0.100  # A1 and A2 notes closer than this are one note
PHRASE_GAP_S = 0.400  # a silence this long between annotated notes ends a phrase
PRE_S = 0.250  # audio kept before a phrase's first note (at most half the gap)
POST_S = 0.300  # and after its last note's end
FADE_S = 0.020  # ramps at the phrase's cut ends (in the silence)
END_GUARD_S = 0.500  # no phrase ends later than this before the song's end
BLOCK_S = 0.030
ACTIVE_DB = 30.0
SOURCE_TIGHT = "truth.vocal_ref"
SOURCE_LOOSE = "truth.vocal_ref_loose"
TIMING_CONFIDENCE = {SOURCE_TIGHT: 0.9, SOURCE_LOOSE: 0.5}
MANIFEST = Path(__file__).with_suffix(".manifest.json")


# ------------------------------------------------------------------------------------ #
# vocadito
# ------------------------------------------------------------------------------------ #


def _midi(hz: float) -> float:
    return 69.0 + 12.0 * np.log2(hz / 440.0)


def load_notes(path: Path) -> list[tuple[float, float, float]]:
    rows = []
    with open(path, newline="") as fh:
        for r in csv.reader(fh):
            if len(r) >= 3 and r[0].strip():
                rows.append((float(r[0]), float(r[1]), float(r[2])))
    return sorted(rows)


def match(a: list[float], b: list[float], win: float) -> list[tuple[int, int]]:
    """One-to-one pairs, closest first, |a - b| <= win."""
    cand = sorted(
        (abs(x - y), i, j) for i, x in enumerate(a) for j, y in enumerate(b) if abs(x - y) <= win
    )
    used_a, used_b, out = set(), set(), []
    for _d, i, j in cand:
        if i not in used_a and j not in used_b:
            used_a.add(i)
            used_b.add(j)
            out.append((i, j))
    return sorted(out)


def merged_notes(a1: list[tuple], a2: list[tuple]) -> list[dict]:
    """One note per matched pair (mean onset and pitch, later end) and one per unmatched
    annotation; `both` says whether both annotators have it. Times in seconds."""
    pairs = match([n[0] for n in a1], [n[0] for n in a2], MATCH_S)
    seen1, seen2 = {i for i, _ in pairs}, {j for _, j in pairs}
    out = []
    for i, j in pairs:
        (t1, f1, d1), (t2, f2, d2) = a1[i], a2[j]
        out.append(
            {
                "onset": (t1 + t2) / 2,
                "end": max(t1 + d1, t2 + d2),
                "midi": (_midi(f1) + _midi(f2)) / 2,
                "A1": t1,
                "A2": t2,
                "both": True,
            }
        )
    for k, (t, f, d) in enumerate(a1):
        if k not in seen1:
            out.append(
                {"onset": t, "end": t + d, "midi": _midi(f), "A1": t, "A2": None, "both": False}
            )
    for k, (t, f, d) in enumerate(a2):
        if k not in seen2:
            out.append(
                {"onset": t, "end": t + d, "midi": _midi(f), "A1": None, "A2": t, "both": False}
            )
    return sorted(out, key=lambda n: (n["onset"], n["midi"]))


def read_vocadito(root: Path) -> dict[int, dict]:
    tracks = {}
    with open(root / "vocadito_metadata.csv", newline="") as fh:
        for r in csv.DictReader(fh):
            tid = int(r["track_id"])
            ann = root / "Annotations" / "Notes"
            tracks[tid] = {
                "singer": r["singer_id"],
                "language": r["language"],
                "audio": root / "Audio" / f"vocadito_{tid}.wav",
                "notes": merged_notes(
                    load_notes(ann / f"vocadito_{tid}_notesA1.csv"),
                    load_notes(ann / f"vocadito_{tid}_notesA2.csv"),
                ),
            }
    return tracks


def read_voice(path: Path) -> np.ndarray:
    x, sr = sf.read(str(path), dtype="float64", always_2d=True)
    if sr != SR:
        raise ValueError(f"{path}: {sr} Hz, expected {SR}")
    return x.mean(axis=1)


def phrases_of(notes: list[dict], n: int) -> list[dict]:
    """Phrases: runs of notes with no gap of PHRASE_GAP_S between one's end and the next
    onset. Span in samples: PRE_S before the first onset and POST_S after the last end, at
    most half the gap to the neighbouring phrase, inside the file."""
    groups, cur, end = [], [], -1e9
    for k, nt in enumerate(notes):
        if cur and nt["onset"] - end >= PHRASE_GAP_S:
            groups.append(cur)
            cur = []
        cur.append(k)
        end = max(end, nt["end"]) if len(cur) > 1 else nt["end"]
    if cur:
        groups.append(cur)
    out = []
    for g_i, g in enumerate(groups):
        first = notes[g[0]]["onset"]
        last = max(notes[k]["end"] for k in g)
        before = first - (max(notes[k]["end"] for k in groups[g_i - 1]) if g_i else 0.0)
        after = (notes[groups[g_i + 1][0]]["onset"] if g_i + 1 < len(groups) else n / SR) - last
        a = max(0, int(round((first - min(PRE_S, before / 2)) * SR)))
        b = min(n, int(round((last + min(POST_S, after / 2)) * SR)))
        out.append({"notes": g, "a": a, "b": b})
    return out


def fades(n: int) -> np.ndarray:
    w = np.ones(n)
    k = min(n // 2, max(1, int(round(FADE_S * SR))))
    ramp = np.linspace(0.0, 1.0, k, endpoint=False)
    w[:k] = ramp
    w[n - k :] = ramp[::-1]
    return w


def hints_of(notes: list[dict], shift: int = 0) -> list[dict]:
    return [
        {
            "onset": int(round(nt["onset"] * SR)) + shift,
            "pitch_hz": 440 * 2 ** ((nt["midi"] - 69) / 12),
            "key": k,
        }
        for k, nt in enumerate(notes)
    ]


# ------------------------------------------------------------------------------------ #
# Plan
# ------------------------------------------------------------------------------------ #


def singer_groups(tracks: dict[int, dict], seed: int) -> dict[str, list[str]]:
    singers = sorted({t["singer"] for t in tracks.values()}, key=lambda s: int(s[1:]))
    random.Random(seed).shuffle(singers)
    count = {s: sum(t["singer"] == s for t in tracks.values()) for s in singers}
    half = len(tracks) / 2
    cal, ev, n_cal = [], [], 0
    for s in singers:
        if n_cal < half:
            cal.append(s)
            n_cal += count[s]
        else:
            ev.append(s)
    return {
        "calibration": sorted(cal, key=lambda s: int(s[1:])),
        "evaluation": sorted(ev, key=lambda s: int(s[1:])),
    }


def beat_samples(tempo_map: dict, n: int) -> list[int]:
    tm = TempoMap(tempo_map["anchors"])
    out, b = [], 0
    while True:
        s = tm.grid_sample(Fraction(b))
        if s > n - 1:
            return out
        out.append(int(s))
        b += 1


def plan(slakh: Path, voc: Path, n_songs: int = N_SONGS, seed: int = SEED, log=print) -> dict:
    tracks = read_vocadito(voc)
    groups = singer_groups(tracks, seed)
    # Phrases with their placement landmark (first note's chart time, labelled on the track)
    pools: dict[str, list[dict]] = {}
    for g, singers in groups.items():
        tids = sorted(t for t in tracks if tracks[t]["singer"] in singers)
        random.Random(f"{seed}:{g}").shuffle(tids)
        pool = []
        for tid in tids:
            tr = tracks[tid]
            x = read_voice(tr["audio"])
            labs = vr.label_notes(x, SR, hints_of(tr["notes"]))
            by_key = dict(
                zip(
                    sorted(
                        range(len(tr["notes"])),
                        key=lambda k: int(round(tr["notes"][k]["onset"] * SR)),
                    ),
                    labs,
                    strict=True,
                )
            )
            for ph_i, ph in enumerate(phrases_of(tr["notes"], len(x))):
                lb = by_key[ph["notes"][0]]
                if lb.get("chart_time") is not None:
                    place, basis = int(lb["chart_time"]), "chart_time"
                else:
                    place = int(round(tr["notes"][ph["notes"][0]]["onset"] * SR))
                    basis = "annotation"
                pool.append(
                    {
                        "track": tid,
                        "singer": tr["singer"],
                        "phrase": ph_i,
                        "a": ph["a"],
                        "b": ph["b"],
                        "place": place,
                        "place_basis": basis,
                        "n_notes": len(ph["notes"]),
                    }
                )
        pools[g] = pool
        log(
            f"  {g}: {len(singers)} singers, {len(tids)} tracks, {len(pool)} phrases, "
            f"{sum(p['b'] - p['a'] for p in pool) / SR:.1f} s"
        )

    index = read_json(slakh / "index.json")
    backings = [i["case"] for i in index["items"]][:n_songs]
    per_group = {
        g: [s for k, s in enumerate(backings) if (k % 2 == 0) == (g == "calibration")]
        for g in groups
    }
    songs = []
    for g, names in per_group.items():
        pool = list(pools[g])
        budget = sum(p["b"] - p["a"] for p in pool) / max(1, len(names))
        for k, song in enumerate(names):
            truth = read_json(slakh / song / "truth.chart.json")
            n = int(truth["audio"]["num_samples"])
            beats = beat_samples(truth["tempo_map"], n)
            rng = random.Random(f"{seed}:{song}")
            first, last = beats[0], n - int(END_GUARD_S * SR)
            spb = (beats[-1] - beats[0]) / max(1, len(beats) - 1)
            # Phrases for this song: up to its share of the group's material (the last song
            # takes what is left), as long as they fit with a beat of slack each.
            take, length = [], 0
            share = budget if k + 1 < len(names) else float("inf")
            while pool:
                p = pool[0]
                if take and length + (p["b"] - p["a"]) / 2 > share:
                    break  # the share is reached (to the nearest phrase)
                need = length + (p["b"] - p["a"]) + (len(take) + 1) * spb
                if need > last - first + (p["place"] - p["a"]):
                    break
                take.append(pool.pop(0))
                length += p["b"] - p["a"]
            if not take:
                continue
            slack = (last - first + (take[0]["place"] - take[0]["a"])) - length
            slack -= len(take) * spb
            w = [rng.uniform(0.5, 1.5) for _ in take]
            rests = [int(slack * x / sum(w)) for x in w]
            cursor = first - (take[0]["place"] - take[0]["a"])
            placed = []
            for p, rest in zip(take, rests, strict=True):
                off = p["place"] - p["a"]
                target = cursor + (rest if placed else int(rest * rng.uniform(0.0, 0.3))) + off
                beat = next((b for b in beats if b >= target), None)
                if beat is None or beat - off + (p["b"] - p["a"]) > last:
                    pool.insert(0, p)
                    continue
                dst = beat - off
                placed.append({**p, "beat_sample": beat, "dst": dst, "shift": dst - p["a"]})
                cursor = dst + (p["b"] - p["a"])
            gain = round(rng.uniform(*GAIN_DB), 2)
            songs.append(
                {"case": song, "group": g, "gain_db": gain, "num_samples": n, "phrases": placed}
            )
            log(
                f"  {song} ({g}): {len(placed)} phrases, "
                f"{sum(p['b'] - p['a'] for p in placed) / SR:.1f} s of voice, gain {gain} dB"
            )
        if pool:
            log(f"  {g}: {len(pool)} phrases left unused")
    songs.sort(key=lambda s: backings.index(s["case"]))
    return {
        "dataset": DATASET,
        "builder_version": BUILDER_VERSION,
        "labeller_version": vr.LABELLER_VERSION,
        "seed": seed,
        "n_songs": n_songs,
        "backing": BACKING,
        "backing_items_sha256": index.get("items_sha256"),
        "vocal_source": VOCAL_SOURCE,
        "groups": groups,
        "gain_db": list(GAIN_DB),
        "songs": songs,
    }


# ------------------------------------------------------------------------------------ #
# Build
# ------------------------------------------------------------------------------------ #


def _active_blocks(v: np.ndarray) -> np.ndarray:
    q = int(BLOCK_S * SR)
    nb = len(v) // q
    blk = np.mean(v[: nb * q].reshape(nb, q) ** 2, axis=1)
    ref = float(np.percentile(blk[blk > 0], 95)) if np.any(blk > 0) else 0.0
    return blk >= ref * 10 ** (-ACTIVE_DB / 10)


def _rms_on(x: np.ndarray, act: np.ndarray) -> float:
    q = int(BLOCK_S * SR)
    nb = len(act)
    blk = np.mean(x[: nb * q].reshape(nb, q) ** 2, axis=1)
    return float(np.sqrt(np.mean(blk[act]))) if act.any() else 0.0


def _audio_block(path: Path, pcm: np.ndarray, name: str) -> dict:
    return {
        "canonical_file": name,
        "pcm_sha256": audio_io.pcm_sha256(pcm),
        "sample_rate": SR,
        "channels": int(pcm.shape[1]),
        "num_samples": int(pcm.shape[0]),
        "source": {
            "filename": name,
            "sha256": sha256_file(path),
            "codec": "flac",
            "decoder": f"none (lossless, written by m2m.tier_b_vocal_construct {SONG_VERSION})",
        },
    }


def _vocal_rows(song: dict, tracks: dict, labs: list[dict], hints: list[dict]) -> list[dict]:
    rows = []
    for h, lb in zip(hints, labs, strict=True):
        nt = h["note"]
        ct = lb.get("chart_time")
        tight = bool(nt["both"] and ct is not None and lb.get("robust"))
        sample = int(ct) if ct is not None else h["onset"]
        end = int(round(nt["end"] * SR)) + h["shift"]
        rows.append(
            {
                "sample": sample,
                "end": end,
                "midi": int(round(nt["midi"])),
                "source": SOURCE_TIGHT if tight else SOURCE_LOOSE,
                "hint": h,
                "lab": lb,
            }
        )
    rows.sort(key=lambda r: (r["sample"], r["midi"]))
    return rows


def _event(e: dict, snap: tuple, snapper) -> dict:
    beat, dv, residual, on_grid = snap
    ev = {
        "sample": e["sample"],
        "raw_sample": e["sample"],
        "beat": fraction_to_beat(beat),
        "snap_divisor": dv,
        "residual_samples": residual,
        "on_grid": on_grid,
    }
    dur = e["end"] - e["sample"]
    if dur > 0:
        held = truth_length(snapper, beat, e["sample"], dur, dv)
        if held is not None:
            ev["duration_samples"] = held[0]
            ev["end_beat"] = fraction_to_beat(held[1])
    ev.update(
        {
            "stem": "vocals",
            "class": "note",
            "pitch_midi": e["midi"],
            "strength": 1.0,
            "confidence": 1.0,
            "timing_confidence": TIMING_CONFIDENCE[e["source"]],
            "timing_source": "detector",
            "source": e["source"],
        }
    )
    return ev


def _renumber(events: list[dict]) -> list[dict]:
    events = sorted(
        events,
        key=lambda e: (
            e["sample"],
            e["stem"],
            e["class"],
            e.get("pitch_midi", -1),
            e.get("id", ""),
        ),
    )
    return [
        {"id": f"t{i:05d}", **{k: v for k, v in e.items() if k != "id"}}
        for i, e in enumerate(events)
    ]


def _models(base: dict) -> dict:
    m = dict(base)
    m[SOURCE_TIGHT] = {
        "name": "m2m.vocal_ref chart time (relative-level vowel onset), robust, "
        "note in both vocadito annotations",
        "version": vr.LABELLER_VERSION,
        "role": "ground truth",
        "license": LICENSE,
    }
    m[SOURCE_LOOSE] = {
        "name": "m2m.vocal_ref chart time not robust or note in one annotation "
        "only (else the annotators' onset): timing approximate",
        "version": vr.LABELLER_VERSION,
        "role": "ground truth",
        "license": LICENSE,
    }
    return m


def build_song(song: dict, slakh: Path, tracks: dict, out_root: Path, cache: dict) -> dict:
    name = song["case"]
    src = slakh / name
    d = out_root / name
    (d / "stems").mkdir(parents=True, exist_ok=True)
    base_truth = read_json(src / "truth.chart.json")
    backing, _sr = audio_io.read_pcm16(src / "mix.flac")
    backing = backing[:, 0].astype(np.float64) / 32768.0
    n = len(backing)
    voice = np.zeros(n)
    for p in song["phrases"]:
        if p["track"] not in cache:
            cache[p["track"]] = read_voice(tracks[p["track"]]["audio"])
        seg = cache[p["track"]][p["a"] : p["b"]] * fades(p["b"] - p["a"])
        voice[p["dst"] : p["dst"] + len(seg)] += seg
    act = _active_blocks(voice)
    g = 10 ** (song["gain_db"] / 20) * _rms_on(backing, act) / max(_rms_on(voice, act), 1e-12)
    mix = backing + g * voice
    peak = float(np.max(np.abs(mix)))
    scale = min(1.0, 0.999 / peak) if peak > 0 else 1.0
    audio_io.write_flac16(d / "mix.flac", mix * scale, SR)
    audio_io.write_flac16(d / "stems" / "vocals.flac", voice * g * scale, SR)
    for stem in sorted((src / "stems").glob("*.flac")):
        pcm, _ = audio_io.read_pcm16(stem)
        audio_io.write_flac16(
            d / "stems" / stem.name, pcm[:, 0].astype(np.float64) / 32768.0 * scale, SR
        )
    voice_path = d / "voice.flac"
    if voice_path.exists():
        voice_path.unlink()
    try:
        os.link(d / "stems" / "vocals.flac", voice_path)
    except OSError:
        voice_path.write_bytes((d / "stems" / "vocals.flac").read_bytes())

    # Vocal truth, measured on the written vocal stem
    vpcm, _ = audio_io.read_pcm16(d / "stems" / "vocals.flac")
    xv = vpcm[:, 0].astype(np.float64) / 32768.0
    hints = []
    for p in song["phrases"]:
        notes = tracks[p["track"]]["notes"]
        for k in phrases_of(notes, len(cache[p["track"]]))[p["phrase"]]["notes"]:
            nt = notes[k]
            hints.append(
                {
                    "onset": int(round(nt["onset"] * SR)) + p["shift"],
                    "pitch_hz": 440 * 2 ** ((nt["midi"] - 69) / 12),
                    "note": nt,
                    "shift": p["shift"],
                    "track": p["track"],
                    "singer": p["singer"],
                    "phrase": p["phrase"],
                    "key": k,
                }
            )
    hints.sort(key=lambda h: (h["onset"], h["key"]))
    labs = vr.label_notes(xv, SR, [{"onset": h["onset"], "pitch_hz": h["pitch_hz"]} for h in hints])
    vrows = _vocal_rows(song, tracks, labs, hints)

    tm_doc = base_truth["tempo_map"]
    snapper = lattice.Snapper(tm_doc, SR, lattice.settings(None), n)
    voters = [e["sample"] for e in base_truth["events"]] + [r["sample"] for r in vrows]
    snaps = snapper.snap_all([r["sample"] for r in vrows], voters)
    vev = [_event(r, s, snapper) for r, s in zip(vrows, snaps, strict=True)]
    for r, e in zip(vrows, vev, strict=True):
        e["_row"] = r
    all_ev = _renumber(list(base_truth["events"]) + vev)
    voice_ev = _renumber([dict(e) for e in vev])
    side = []
    for e in voice_ev:
        r = e.pop("_row")
        h, lb = r["hint"], r["lab"]
        side.append(
            {
                "id": e["id"],
                "sample": e["sample"],
                "source": e["source"],
                "track": h["track"],
                "singer": h["singer"],
                "phrase": h["phrase"],
                "note_index": h["key"],
                "both_annotators": h["note"]["both"],
                "A1": None
                if h["note"]["A1"] is None
                else int(round(h["note"]["A1"] * SR)) + h["shift"],
                "A2": None
                if h["note"]["A2"] is None
                else int(round(h["note"]["A2"] * SR)) + h["shift"],
                **{
                    k: lb.get(k)
                    for k in (
                        "chart_time",
                        "vowel_onset",
                        "voicing_start",
                        "sound_start",
                        "steepest",
                        "attack_peak",
                        "pitch_start",
                        "pitch_mid",
                        "pitch_end",
                        "context",
                        "robust",
                        "sens_ms",
                        "rise_db",
                        "marginal",
                        "recross",
                        "pre_above",
                        "why",
                    )
                },
                "criteria": lb.get("criteria"),
            }
        )
    for e in all_ev:
        e.pop("_row", None)

    mix_pcm, _ = audio_io.read_pcm16(d / "mix.flac")
    note = (
        f"{SOURCE_TIGHT}: m2m.vocal_ref {vr.LABELLER_VERSION} chart time (the vowel onset: "
        "the voiced power in 400-3000 Hz rising through 10 dB below its attack peak), robust, "
        f"note in both vocadito annotations. {SOURCE_LOOSE}: the rest (approximate). Backing "
        "events as tier_b_slakh_test_split. landmarks.json holds every vocal landmark."
    )
    models = _models(base_truth["provenance"]["models"])
    cfg = sha256_json({"song": song, "builder": SONG_VERSION, "labeller": vr.LABELLER_VERSION})
    for fname, audio_name, events, pcm in (
        ("truth.chart.json", "mix.flac", all_ev, mix_pcm),
        ("truth.voice.chart.json", "voice.flac", voice_ev, vpcm),
    ):
        truth = {
            "format": "m2m-chart/0.1",
            "comment": f"Tier B (track V) constructed song {name}: Slakh backing plus vocadito "
            f"phrases shifted onto beats (m2m.tier_b_vocal_construct {SONG_VERSION}).",
            "audio": _audio_block(d / audio_name, pcm, audio_name),
            "sync_convention": {
                "reference": "attack_start",
                "bias_ms": 0,
                "note": note + " " + base_truth["sync_convention"]["note"],
            },
            "tempo_map": tm_doc,
            "sections": [],
            "events": events,
            "charts": [],
            "provenance": {
                "pipeline": {
                    "name": "m2m.tier_b_vocal_construct",
                    "version": SONG_VERSION,
                    "profile": DATASET,
                    "config_sha256": cfg,
                },
                "models": models,
                "created_utc": synth.GENERATED_UTC,
            },
        }
        errors = validate(truth, strict=True, snap_tolerance_ms=synth.TAU_MS)
        if errors:
            raise AssertionError(f"{name}/{fname} does not validate: {errors[:5]}")
        write_json(d / fname, truth)
    write_json(
        d / "landmarks.json",
        {"labeller_version": vr.LABELLER_VERSION, "settings": vr.settings(None), "notes": side},
    )

    # Placement check: the first note of each phrase against its beat, re-measured
    first_dev = []
    by_onset = {r["hint"]["onset"]: r for r in vrows}
    for p in song["phrases"]:
        notes = tracks[p["track"]]["notes"]
        k0 = phrases_of(notes, len(cache[p["track"]]))[p["phrase"]]["notes"][0]
        r = by_onset.get(int(round(notes[k0]["onset"] * SR)) + p["shift"])
        ct = r["lab"].get("chart_time") if r else None
        first_dev.append(None if ct is None else int(ct) - p["beat_sample"])
    counts = {
        SOURCE_TIGHT: sum(r["source"] == SOURCE_TIGHT for r in vrows),
        SOURCE_LOOSE: sum(r["source"] == SOURCE_LOOSE for r in vrows),
    }
    case = {
        "id": name,
        "builder_version": SONG_VERSION,
        "labeller_version": vr.LABELLER_VERSION,
        "group": song["group"],
        "singers": sorted({p["singer"] for p in song["phrases"]}, key=lambda s: int(s[1:])),
        "gain_db": song["gain_db"],
        "gain_linear": round(g, 6),
        "scale": round(scale, 6),
        "phrases": song["phrases"],
        "placement_check_samples": first_dev,
        "vocal_notes": counts,
        "vocal_contexts": {
            c: sum(1 for s in side if s["context"] == c)
            for c in sorted({str(s["context"]) for s in side})
        },
        "backing": {
            "dataset": BACKING,
            "case": name,
            "truth_sha256": sha256_file(src / "truth.chart.json"),
        },
        "files": {
            p.relative_to(d).as_posix(): sha256_file(p)
            for p in sorted(d.rglob("*"))
            if p.is_file() and p.name != "case.json"
        },
    }
    write_json(d / "case.json", case)
    return case


def build(manifest: dict, slakh: Path, voc: Path, out_root: Path, log=print) -> dict:
    out_root.mkdir(parents=True, exist_ok=True)
    tracks = read_vocadito(voc)
    cache: dict = {}
    items, cases = [], {}
    for song in manifest["songs"]:
        c = build_song(song, slakh, tracks, out_root, cache)
        cases[song["case"]] = {
            k: c[k]
            for k in ("group", "singers", "gain_db", "scale", "vocal_notes", "vocal_contexts")
        }
        log(
            f"  {song['case']} ({c['group']}): {c['vocal_notes']}, placement "
            f"{c['placement_check_samples']}"
        )
        for variant, file, truth in (
            ("flac", "mix.flac", "truth.chart.json"),
            ("voice", "voice.flac", "truth.voice.chart.json"),
        ):
            items.append(
                {
                    "id": f"{song['case']}/{variant}",
                    "case": song["case"],
                    "variant": variant,
                    "file": f"{song['case']}/{file}",
                    "truth": f"{song['case']}/{truth}",
                    "kind": "vocal_construct",
                    "soft": False,
                    "group": song["group"],
                }
            )
    index = {
        "dataset": f"{DATASET}@{BUILDER_VERSION}",
        "tier": "B",
        "generator_version": BUILDER_VERSION,
        "labeller_version": vr.LABELLER_VERSION,
        "license": LICENSE,
        "source": SOURCE,
        "manifest_sha256": sha256_json(manifest),
        "groups": {
            g: {"singers": s, "cases": [c for c, v in cases.items() if v["group"] == g]}
            for g, s in manifest["groups"].items()
        },
        "gain_db": manifest["gain_db"],
        "cases": cases,
        "items": items,
        "items_sha256": synth.items_sha256(i["id"] for i in items),
        "note": "Variants: flac (backing plus vocal; true stems under stems/) and voice (the "
        "vocal alone, truth.voice.chart.json). Vocal events: truth.vocal_ref (tight) or "
        "truth.vocal_ref_loose; landmarks.json per song holds every landmark. Calibrate on "
        "the calibration group's songs, report on the evaluation group's.",
    }
    write_json(out_root / "index.json", index)
    return index


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="choose phrases and placements; write the manifest")
    p.add_argument("--n", type=int, default=N_SONGS)
    p.add_argument("--seed", type=int, default=SEED)
    p.add_argument("--slakh", type=Path, default=None)
    p.add_argument("--vocadito", type=Path, default=None)
    p.add_argument("--manifest", type=Path, default=MANIFEST)
    b = sub.add_parser("build", help="write the dataset from the manifest")
    b.add_argument("out", nargs="?", type=Path, default=None)
    b.add_argument("--slakh", type=Path, default=None)
    b.add_argument("--vocadito", type=Path, default=None)
    b.add_argument("--manifest", type=Path, default=MANIFEST)
    a = ap.parse_args(argv)
    slakh = a.slakh or datasets_dir() / BACKING
    voc = a.vocadito or datasets_dir() / "vocadito_raw" / "x"
    if a.cmd == "plan":
        m = plan(slakh, voc, a.n, a.seed)
        write_json(a.manifest, m)
        print(f"{len(m['songs'])} songs planned; manifest {a.manifest}")
        return 0
    out = a.out or datasets_dir() / DATASET
    index = build(read_json(a.manifest), slakh, voc, out)
    print(f"{len(index['items'])} items written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
