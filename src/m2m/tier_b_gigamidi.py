"""Tier B per genre: GigaMIDI songs rendered part by part, with exact note truth (track B).

The human asked for equal benchmarks for every genre (trap and rap, electronic, pop, rock and
band), rock and band first-class (docs/DECISIONS.md, "the human's game design"). This builder
makes one benchmark per genre by Slakh's method, rendering MIDI one instrument at a time, so
each part's audio and truth are known exactly; the sets differ only in their songs.

Source. GigaMIDI (Metacreation/GigaMIDI, revision 5de331c; Lee et al., TISMIR 2025), CC BY-NC
4.0, gated: non-commercial research and private study. Its metadata gives each file a
human-curated style; its parquet `all-instruments-with-drums` holds the MIDI bytes by md5
(shared/datasets/gigamidi/). A genre is a set of curated styles (GENRES). Nothing derived from
GigaMIDI is committed but a manifest of md5s, titles, counts and timing statistics.

`catalogue` scans every file of a genre's styles and keeps whole songs, the human's filter for
rock (2026-12-10): a scraped title and artist (rock and pop), 2 to 10 minutes, a note starting
in at least 90 % and a drum hit in at least 70 % of every 10 s window, whole-beat bars, and the
genre's parts (REQUIRED). Versions of one title by one artist are one song: the version with
the best audio-text match score, then the most notes, is kept. Each song records its GigaMIDI
split and whether its md5 is in the Lakh MIDI Dataset's matched set (LMD-matched,
match_scores.json): Slakh2100 rendered LMD-matched files, byte for byte (all 171 local Slakh
songs are in GigaMIDI under their Lakh md5), and Basic Pitch trained on Slakh's train split,
so `build` leaves every LMD-matched file out.

`build` renders, per genre, a seeded shuffle of the catalogue until N excerpts pass:

- the excerpt: SECONDS long, starting LEAD_IN_S before a bar line, the window with the most
  parts holding MIN_PART_NOTES onsets, then the most onsets (as m2m.tier_b_slakh_split); it
  must hold every required part group;
- rendering (m2m.sf2, our own renderer: every note starts at its exact MIDI time): one
  SoundFont per song, chosen by the seed from SOUNDFONTS; drum kits as the file sets them, but
  a genre may set its own kit (KITS: electronic and rap use the TR-808 or Electronic kit where
  the file uses the standard kit); each instrument (track, channel, program) rendered alone;
- parts as Slakh's (drums by channel, piano 0-7, guitar 24-31, bass 32-39, every other program
  `other`); a track named as a vocal melody is rendered with its program and counted `other`
  (`vocal_line` in case.json): a General MIDI patch is not a singing voice, so these sets have
  no vocal truth (docs/tracks/B.md);
- the mix: each part at a seeded level, with a seeded synthetic room (exponentially decaying
  noise, no direct path, so it adds sound only after a note starts), stems/<part>.flac summing
  to mix.flac, peak at PEAK (stereo, 44.1 kHz, 16 bit).

Truth: one event per note-on inside the excerpt (not within EDGE_S of either end), drums by
m2m.tier_b_slakh_split's General MIDI percussion map. Unlike Slakh, which shifts a whole stem by
one measured constant, every note here is timed on its own: the note is rendered again alone,
and its time is the first sample whose trailing 1 ms RMS reaches 10 % of the note's peak (the
attack start of tier_b_slakh_split, on a note with nothing before it). That is exact for every
note, legato or not. `raw_sample` is the note-on. The attack's rise (the running peak of |x|
going from 10 % to 50 % of the note's peak amplitude) says how sharp it is: a note rising within SHARP_RISE_MS is `truth.render` (timing_confidence
1.0); a slower one is `truth.render_soft` (0.5), which the tight metrics leave out, as Slakh's
loose stems.

Off the grid: a file whose notes sit off every metric level (GigaMIDI's NOMML 12; here the
share of onsets off a 32nd or 32nd-triplet grid, `off_grid_share`) was played in by hand.
Its truth is still exact (the renderer plays the file), but the MIDI tempo map is nominal:
case.json `tempo_truth` says whether the tempo metrics mean anything.

Usage:
  python -m m2m.tier_b_gigamidi catalogue [--genres rock,pop,electronic,rap]
  python -m m2m.tier_b_gigamidi build GENRE [--n 30] [--seed 2026] [--seconds 60]
  python -m m2m.tier_b_gigamidi whole MD5 [MD5 ...] --out DIR   (whole songs, for audition)
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import shutil
import time
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.signal import fftconvolve

from m2m import audio as audio_io
from m2m import lattice, midifile, sf2, synth
from m2m.jsonio import read_json, sha256_file, sha256_json, write_json
from m2m.paths import datasets_dir, shared_dir
from m2m.tier_b_slakh_split import (
    GM_DRUMS,
    GM_DRUMS_LEFT_OUT,
    TickClock,
    bar_entries,
    bar_lines,
    missing_groups,
    tempo_map_doc,
    truth_length,
)
from m2m.timebase import fraction_to_beat
from m2m.validate import validate

BUILDER_VERSION = "0.1.0"
LICENSE = "CC-BY-NC-4.0"
SOURCE = (
    "GigaMIDI (Metacreation/GigaMIDI on the Hugging Face Hub, revision 5de331c; Lee, Tremblay, "
    "Pasquier et al., TISMIR 2025), CC BY-NC 4.0, gated: non-commercial research and private "
    "study. Rendered with m2m.sf2 from the SoundFonts in case.json."
)
SR = 44100
SECONDS = 60.0
LEAD_IN_S = 1.0
FADE_S = 0.02
EDGE_S = 0.1
TAIL_S = 2.0  # whole songs: audio after the last note-off
MIN_PART_NOTES = 16
PEAK = 0.89
PARTS = ("drums", "bass", "guitar", "piano", "other")
ONSET_WINDOW_S = 0.3  # an isolated note's peak is looked for within this
SHARP_RISE_MS = 25.0
ISO_RMS_MS = 1.0

GIGAMIDI = datasets_dir() / "gigamidi"
META_CSV = GIGAMIDI / "meta" / "Final-Metadata-Extended-GigaMIDI-Dataset-updated.csv"
PARQUET = GIGAMIDI / "parquet_v1_aiwd" / "all-instruments-with-drums" / "*.parquet"
LMD_MATCH_SCORES = datasets_dir() / "lmd_match_scores_raw" / "match_scores.json"
OUT_ROOT = datasets_dir() / "tier_b_genres"
CATALOGUE = OUT_ROOT / "catalogue"

SOUNDFONTS = {
    "fluidr3_gm": {
        "path": "models/soundfonts/fluidr3_gm/FluidR3_GM.sf2",
        "sha256": "74594e8f4250680adf590507a306655a299935343583256f3b722c48a1bc1cb0",
        "name": "Fluid R3 GM (Frank Wen), from Debian fluid-soundfont-gm 3.1-5.3",
        "license": "MIT",
        "source": "http://deb.debian.org/debian/pool/main/f/fluid-soundfont/"
        "fluid-soundfont-gm_3.1-5.3_all.deb (sha256 6f531493ac4e4d9772fd96b2488ea1790af81c19"
        "6135fbdd25997da0781fc60e); README: 'I hereby release Fluid under the MIT license'",
    },
    "generaluser_gs": {
        "path": "models/soundfonts/generaluser_gs_2.0.3/GeneralUser-GS.sf2",
        "sha256": "9575028c7a1f589f5770fccc8cff2734566af40cd26ed836944e9a5152688cfe",
        "name": "GeneralUser GS 2.0.3 (S. Christian Collins)",
        "license": "GeneralUser GS License v2.0 (use in music, private or commercial, without "
        "restriction; the author cannot vouch for every sample's origin)",
        "source": "https://github.com/mrbumpy409/GeneralUser-GS (documentation/LICENSE.txt)",
    },
}


@dataclass(frozen=True)
class Genre:
    name: str
    styles: tuple[str, ...]
    require_title: bool
    required: tuple[tuple[str, ...], ...]  # part groups the excerpt must hold
    kit: dict[int, tuple[int, ...]] | None = None  # file kit -> kits to choose from (seeded)


GENRES = {
    "rock": Genre("rock", ("rock",), True, (("drums",), ("bass",), ("guitar",))),
    "pop": Genre("pop", ("pop",), True, (("drums",), ("bass",), ("guitar", "piano", "other"))),
    "electronic": Genre(
        "electronic",
        ("house", "techno", "dance", "trance", "drum&bass", "breakbeat", "EDM", "downtempo"),
        False,
        (("drums",), ("bass",), ("piano", "other", "guitar")),
        kit={0: (24, 25), 1: (24, 25), 8: (24, 25), 16: (24, 25)},
    ),
    "rap": Genre(
        "rap",
        ("rap",),
        False,
        (("drums",), ("bass",), ("piano", "other", "guitar")),
        kit={0: (25,), 1: (25,), 8: (25,), 16: (25,)},
    ),
}

VOCAL_NAME = re.compile(r"\b(vox|vocals?|voice|sing(er|ing)?|lead ?voc|melody|lyrics?)\b", re.I)


# ------------------------------------------------------------------------------------ #
# Parts and features
# ------------------------------------------------------------------------------------ #


def part_of(note: midifile.Note) -> str:
    if note.drum:
        return "drums"
    p = note.program
    if p <= 7:
        return "piano"
    if 24 <= p <= 31:
        return "guitar"
    if 32 <= p <= 39:
        return "bass"
    return "other"


def chartable(note: midifile.Note) -> str | None:
    """Truth class of a note, or None when it is left out (pedal hi-hat, hand percussion)."""
    if not note.drum:
        return "note"
    return GM_DRUMS.get(note.pitch)


def grid_level(tick: int, division: int) -> bool:
    """On a 32nd-note or 32nd-triplet grid (GigaMIDI's NOMML below 12, roughly)."""
    return (tick * 8) % division == 0 or (tick * 24) % division == 0


def features(song: midifile.MidiSong) -> dict:
    """What the catalogue filters on, for one parsed file."""
    clock = TickClock(song.tempos, song.division)
    notes = song.notes
    if not notes:
        return {"ok": False, "why": "no notes"}
    try:
        entries = bar_entries(song.sigs, song.division)
        whole_beat_bars = True
    except ValueError:
        entries, whole_beat_bars = None, False
    ons = np.array([float(clock.seconds(n.on)) for n in notes])
    offs = np.array([float(clock.seconds(n.off)) for n in notes])
    first, last_on, end = float(ons.min()), float(ons.max()), float(offs.max())
    drum = np.array([n.drum for n in notes])
    edges = np.arange(first, last_on + 1e-9, 10.0)
    if len(edges) < 2:
        cover = dcover = 0.0
    else:
        idx = np.minimum(((ons - first) // 10.0).astype(int), len(edges) - 1)
        n_win = len(edges)
        cover = len(set(idx.tolist())) / n_win
        dcover = len(set(idx[drum].tolist())) / n_win
    parts: dict[str, int] = {}
    off_grid: dict[str, list[int]] = {}
    vocal_tracks = sorted(
        k for k, name in song.track_names.items() if name and VOCAL_NAME.search(name)
    )
    for n in notes:
        if chartable(n) is None:
            continue
        p = "vocal_line" if (not n.drum and n.track in vocal_tracks) else part_of(n)
        parts[p] = parts.get(p, 0) + 1
        g = off_grid.setdefault(p, [0, 0])
        g[0] += 0 if grid_level(n.on, song.division) else 1
        g[1] += 1
    return {
        "ok": True,
        "duration_s": round(end, 3),
        "first_note_s": round(first, 3),
        "coverage": round(cover, 3),
        "drum_coverage": round(dcover, 3),
        "notes": len(notes),
        "parts": dict(sorted(parts.items())),
        "off_grid_share": {p: round(a / b, 3) for p, (a, b) in sorted(off_grid.items()) if b},
        "tempo_changes": max(0, len(clock.tempos) - 1),
        "bpm0": round(60e6 / clock.tempos[0][1], 3),
        "whole_beat_bars": whole_beat_bars,
        "time_signatures": len(entries) if entries else None,
        "vocal_tracks": vocal_tracks,
        "pitch_bends": song.pitch_bends,
    }


_LMD: set[str] | None = None


def lmd_matched_md5s() -> set[str]:
    """The Lakh MIDI Dataset's matched files (LMD-matched, Slakh2100's source), by md5."""
    global _LMD
    if _LMD is None:
        _LMD = set()
        if LMD_MATCH_SCORES.exists():
            for matches in json.loads(LMD_MATCH_SCORES.read_text()).values():
                _LMD.update(matches)
    return _LMD


def whole_song(f: dict, genre: Genre) -> str | None:
    """Why a file is not a whole song of the genre, or None when it is."""
    if not f.get("ok"):
        return f.get("why", "unreadable")
    if not 120.0 <= f["duration_s"] <= 600.0:
        return "length"
    if f["coverage"] < 0.9:
        return "note coverage"
    if f["drum_coverage"] < 0.7:
        return "drum coverage"
    if not f["whole_beat_bars"]:
        return "fractional bars"
    lacking = missing_groups(f["parts"], genre.required)
    if lacking:
        return "lacks " + ", ".join(lacking)
    return None


def artist_key(s: str | None) -> str:
    """One key per artist however the scrape spells it: "AC/DC", "ACDC" and "AC DC"; "The
    Beatles" and "Beatles"; "Jackson Michael" and "Michael Jackson"."""
    toks = re.findall(r"[a-z0-9]+", (s or "").lower().replace("&", "and"))
    return "".join(sorted(t for t in toks if t != "the"))


def title_key(s: str | None) -> str:
    """One key per title: brackets, "karaoke" and trailing version numbers ("How Many More
    Times.3", "Bad Moon Rising 3") dropped."""
    s = re.sub(r"\(.*?\)|\[.*?\]", " ", (s or "").lower().replace("&", "and"))
    toks = [t for t in re.findall(r"[a-z0-9]+", s) if t not in ("karaoke", "mid", "midi")]
    while len(toks) > 1 and toks[-1].isdigit() and len(toks[-1]) <= 2:
        toks.pop()
    return " ".join(toks)


def catalogue(genre: Genre, log=print) -> dict:
    """Every whole song of the genre in GigaMIDI's parquet (module docstring)."""
    lmd = lmd_matched_md5s()
    con = _duck()
    styles = list(genre.styles)
    meta = {
        r[0]: r[1:]
        for r in con.execute(
            f"""
            select md5, music_styles_curated, title, artist, file_path, audio_text_matches_score
            from read_csv_auto('{META_CSV}', sample_size=-1)
            where music_styles_curated in (select unnest(?))
            """,
            [styles],
        ).fetchall()
    }
    rows = []
    cur = con.execute(
        f"select md5, music, median_metric_depth from read_parquet('{PARQUET}') "
        "where md5 in (select unnest(?))",
        [sorted(meta)],
    )
    while batch := cur.fetchmany(200):
        rows += [(md5, music, *meta[md5], mmd) for md5, music, mmd in batch]
    rows.sort(key=lambda r: r[0])
    kept, rejected = [], {}
    t0 = time.time()
    for md5, music, style, title, artist, path, score, mmd in rows:
        try:
            f = features(midifile.parse(bytes(music)))
        except (ValueError, ZeroDivisionError, KeyError) as e:
            f = {"ok": False, "why": f"unreadable: {e}"}
        why = whole_song(f, genre)
        if why is None and genre.require_title and not (title and artist):
            why = "no scraped title"
        if why:
            rejected[why] = rejected.get(why, 0) + 1
            continue
        split = str(path).split("/")[2] if path and str(path).count("/") >= 2 else None
        kept.append(
            {
                "md5": md5,
                "style": style,
                "artist": artist,
                "title": title,
                "gigamidi_split": split,
                "match_score": score,
                "nomml": list(mmd) if mmd is not None else None,
                "lmd_matched": md5 in lmd,
                **{k: v for k, v in f.items() if k != "ok"},
            }
        )
    # One version per (artist, title): a version outside LMD-matched first (only those may be
    # benchmarked), then the best match score, then the most notes. A song keeps a note of
    # whether any of its versions is LMD-matched (another transcription of it may be in Slakh).
    groups: dict[tuple[str, str], list[dict]] = {}
    for s in kept:
        key = (artist_key(s["artist"]), title_key(s["title"])) if s["title"] else ("", s["md5"])
        groups.setdefault(key, []).append(s)
    songs = {}
    for key, versions in groups.items():
        best = max(
            versions,
            key=lambda v: (not v["lmd_matched"], v["match_score"] or 0.0, v["notes"], v["md5"]),
        )
        songs[key] = {
            **best,
            "versions": len(versions),
            "a_version_lmd_matched": any(v["lmd_matched"] for v in versions),
        }
    out = sorted(songs.values(), key=lambda s: s["md5"])
    log(
        f"{genre.name}: {len(rows)} files, {len(kept)} whole songs, {len(out)} after versions; "
        f"{sum(s['lmd_matched'] for s in out)} LMD-matched; {time.time() - t0:.0f} s"
    )
    return {
        "genre": genre.name,
        "styles": list(genre.styles),
        "builder_version": BUILDER_VERSION,
        "files": len(rows),
        "rejected": dict(sorted(rejected.items(), key=lambda kv: -kv[1])),
        "whole_songs": len(kept),
        "songs": out,
    }


def _duck():
    """A DuckDB connection that stays small: the parquet is 4.7 GB of MIDI blobs, and the
    machine is shared (an unbounded join took 12 GB)."""
    import duckdb  # dev group: only the builder needs it

    con = duckdb.connect()
    con.execute("set memory_limit='1500MB'")
    con.execute("set threads=2")
    con.execute("set preserve_insertion_order=false")
    return con


def midi_bytes(md5s: list[str]) -> dict[str, bytes]:
    con = _duck()
    rows = con.execute(
        f"select md5, music from read_parquet('{PARQUET}') where md5 in (select unnest(?))",
        [list(md5s)],
    ).fetchall()
    return {m: bytes(b) for m, b in rows}


# ------------------------------------------------------------------------------------ #
# Rendering
# ------------------------------------------------------------------------------------ #


_SOUNDFONTS: dict[str, sf2.SoundFont] = {}


def soundfont(key: str) -> sf2.SoundFont:
    if key not in _SOUNDFONTS:
        _SOUNDFONTS[key] = sf2.SoundFont(shared_dir() / SOUNDFONTS[key]["path"])
    return _SOUNDFONTS[key]


def _trailing_power(y: np.ndarray, w: int) -> np.ndarray:
    """Mean power over the trailing w samples (fewer at the start), summed over channels:
    tier_b_slakh_split.attack_start_offsets' 1 ms RMS."""
    x = (y * y).sum(axis=1) if y.ndim == 2 else y * y
    c = np.concatenate([[0.0], np.cumsum(x)])
    idx = np.arange(len(x))
    lo = np.maximum(0, idx - w + 1)
    return (c[idx + 1] - c[lo]) / (idx + 1 - lo)


class OnsetMeter:
    """The attack start of a note rendered alone (module docstring, "Truth"), cached."""

    def __init__(self, sf: sf2.SoundFont):
        self.sf = sf
        self.cache: dict[tuple, tuple[int, float] | None] = {}
        self.n = int(ONSET_WINDOW_S * SR) + 64
        self.w = max(1, round(ISO_RMS_MS * SR / 1000))

    def __call__(self, v: sf2.Voice) -> tuple[int, int, float] | None:
        """(note-on's floor sample + attack start offset, that offset, rise ms), or None
        for a note that makes no sound."""
        base = math.floor(v.t_on)
        frac = round((v.t_on - base) * 4) / 4
        dur = min(v.t_off - v.t_on, self.n)
        cut = None if v.t_cut is None else min(v.t_cut - v.t_on, self.n)
        key = (v.bank, v.program, v.drum, v.key, v.velocity, frac, round(dur), cut and round(cut))
        if key not in self.cache:
            buf = np.zeros((self.n, 2))
            iso = sf2.Voice(
                frac,
                frac + dur,
                v.key,
                v.velocity,
                v.bank,
                v.program,
                v.drum,
                1.0,
                0.0,
                0,
                None if cut is None else frac + cut,
            )
            sf2.render_voice(self.sf, iso, SR, buf)
            p = _trailing_power(buf, self.w)
            peak = float(p.max())
            if peak <= 1e-14:
                self.cache[key] = None
            else:
                # The onset: tier_b_slakh_split's attack start (1 ms RMS at 10 % of its peak).
                k10 = int(np.argmax(p >= 0.01 * peak))
                # The rise, on the running peak of |x|: a 1 ms RMS follows a bass waveform's
                # crests, so its own rise measures the phase of a low note, not its attack.
                run = np.maximum.accumulate(np.abs(buf).max(axis=1))
                a10 = int(np.argmax(run >= 0.1 * run[-1]))
                a50 = int(np.argmax(run >= 0.5 * run[-1]))
                self.cache[key] = (k10, (a50 - a10) * 1000.0 / SR)
        hit = self.cache[key]
        if hit is None:
            return None
        return base + hit[0], hit[0], hit[1]


def room_ir(rng: random.Random, rt60: float, predelay_s: float) -> np.ndarray:
    """A synthetic stereo room: decorrelated noise decaying 60 dB in rt60, after a pre-delay,
    with no direct path (it adds sound only after a note starts). Unit energy per channel."""
    n = int((predelay_s + rt60) * SR)
    gen = np.random.default_rng(rng.randrange(2**32))
    t = np.arange(n - int(predelay_s * SR)) / SR
    ir = np.zeros((n, 2))
    for ch in range(2):
        tail = gen.standard_normal(len(t)) * np.exp(-6.9078 * t / rt60)
        ir[int(predelay_s * SR) :, ch] = tail / np.sqrt(np.sum(tail**2))
    return ir


@dataclass
class Rendered:
    parts: dict[str, np.ndarray]  # dry + room, before the mix gain
    instruments: list[dict]
    rows: list[dict]  # truth rows (samples in the buffer)
    left_out: dict[str, int]


def instrument_key(n: midifile.Note) -> tuple[int, int, int, bool]:
    return (n.track, n.channel, n.program, n.drum)


def render(
    song: midifile.MidiSong,
    clock: TickClock,
    sf: sf2.SoundFont,
    start_s: Fraction,
    n: int,
    kit_map: dict[int, int],
    vocal_tracks: set[int],
    warp: Callable[[float, int | None], float] | None = None,
) -> Rendered:
    """Render every instrument alone into its part, and time every chartable note-on inside
    the buffer by its own attack start (module docstring).

    `warp(seconds, note_index)` moves a note-on (note_index given) or a note-off (None) from
    the MIDI's clock to the rendering's (m2m.align_eval: a known tempo drift and jitter); a
    note-on it maps to NaN is left out.
    Rows carry `note_index`, the note's position in song.notes."""
    meter = OnsetMeter(sf)
    groups: dict[tuple, list[tuple[int, midifile.Note]]] = {}
    for idx, nt in enumerate(song.notes):
        groups.setdefault(instrument_key(nt), []).append((idx, nt))
    parts = {p: np.zeros((n, 2)) for p in PARTS}
    instruments, rows, left_out = [], [], {}
    lo_s = float(start_s) - 12.0
    hi_s = float(start_s) + n / SR
    edge_lo, edge_hi = EDGE_S * SR, n - EDGE_S * SR
    for key in sorted(groups):
        track, channel, program, drum = key
        notes = groups[key]
        part = "drums" if drum else part_of(notes[0][1])
        voices, kept = [], []
        for idx, nt in notes:
            on_s = float(clock.seconds(nt.on))
            if not lo_s <= on_s < hi_s:
                continue
            prog = kit_map.get(nt.program, nt.program) if drum else nt.program
            if warp is None:
                t_on = float((clock.seconds(nt.on) - start_s) * SR)
                t_off = float((clock.seconds(nt.off) - start_s) * SR)
            else:
                t_on = (warp(on_s, idx) - float(start_s)) * SR
                if not math.isfinite(t_on):
                    continue  # the warp drops this note (a section left out)
                t_off = max(
                    t_on + 1.0, (warp(float(clock.seconds(nt.off)), None) - float(start_s)) * SR
                )
            voices.append(
                sf2.Voice(
                    t_on,
                    t_off,
                    nt.pitch,
                    nt.velocity,
                    nt.bank,
                    prog,
                    drum,
                    nt.volume,
                    (nt.pan - 64) / 64.0,
                    nt.channel,
                )
            )
            kept.append((idx, nt))
        if not voices:
            continue
        voices = sf2.exclusive_cuts(sf, voices)
        buf = np.zeros((n, 2))
        for v in voices:
            sf2.render_voice(sf, v, SR, buf)
        parts[part] += buf
        lat, soft, inst_rows = [], 0, 0
        for (idx, nt), v in zip(kept, voices, strict=True):
            if not edge_lo <= v.t_on < edge_hi:
                continue
            cls = chartable(nt)
            if cls is None:
                why = f"{nt.pitch}: " + GM_DRUMS_LEFT_OUT.get(nt.pitch, "hand percussion or effect")
                left_out[why] = left_out.get(why, 0) + 1
                continue
            hit = meter(v)
            if hit is None:
                left_out["silent note (no sample)"] = left_out.get("silent note (no sample)", 0) + 1
                continue
            sample, offset, rise = hit
            sharp = rise <= SHARP_RISE_MS
            soft += 0 if sharp else 1
            lat.append(offset * 1000.0 / SR)
            row = {
                "sample": sample,
                "midi_sample": int(round(v.t_on)),
                "stem": part,
                "class": cls,
                "strength": min(1.0, nt.velocity / 127),
                "source": "truth.render" if sharp else "truth.render_soft",
                "rise_ms": rise,
                "instrument": f"{track}:{channel}:{program}",
                "note_index": idx,
            }
            if part != "drums":
                row["pitch_midi"] = nt.pitch
                row["duration_samples"] = max(1, int(round(v.t_off)) - row["sample"])
            rows.append(row)
            inst_rows += 1
        lat_a = np.array(lat) if lat else np.array([np.nan])
        instruments.append(
            {
                "instrument": f"{track}:{channel}:{program}",
                "track": track,
                "track_name": song.track_names.get(track, ""),
                "channel": channel,
                "program": program,
                "drum_kit": kit_map.get(program, program) if drum else None,
                "part": part,
                "vocal_line": track in vocal_tracks and not drum,
                "n_events": inst_rows,
                "soft_events": soft,
                "latency_ms": {
                    "median": None if not lat else round(float(np.median(lat_a)), 3),
                    "p10": None if not lat else round(float(np.percentile(lat_a, 10)), 3),
                    "p90": None if not lat else round(float(np.percentile(lat_a, 90)), 3),
                },
                "peak": round(float(np.max(np.abs(buf))), 6),
            }
        )
    return Rendered(parts, instruments, rows, left_out)


def fades(n: int) -> np.ndarray:
    w = np.ones(n)
    k = max(1, int(round(FADE_S * SR)))
    ramp = np.linspace(0.0, 1.0, k, endpoint=False)
    w[:k] *= ramp
    w[n - k :] *= ramp[::-1]
    return w[:, None]


PART_RMS_DB = {"drums": -17.0, "bass": -19.0, "guitar": -20.0, "piano": -22.0, "other": -22.0}


def mix_parts(parts: dict[str, np.ndarray], rng: random.Random) -> tuple[dict, dict, float]:
    """Each sounding part at a seeded level (RMS over its sounding samples), a seeded room per
    part, the mix peak at PEAK. Returns (stems, settings, gain)."""
    out, settings = {}, {}
    rt60 = rng.uniform(0.4, 1.4)
    predelay = rng.uniform(0.008, 0.02)
    ir = room_ir(rng, rt60, predelay)
    n = next(iter(parts.values())).shape[0]
    for p in PARTS:
        y = parts[p]
        peak = float(np.max(np.abs(y)))
        if peak < 1e-5:
            continue
        loud = np.abs(y).max(axis=1) > peak * 1e-3
        rms = float(np.sqrt(np.mean(y[loud] ** 2)))
        level = PART_RMS_DB[p] + rng.uniform(-2.0, 2.0)
        g = 10 ** (level / 20.0) / max(rms, 1e-9)
        wet_db = rng.uniform(-22.0, -16.0) if p == "drums" else rng.uniform(-18.0, -12.0)
        dry = y * g
        wet = np.stack([fftconvolve(dry[:, c], ir[:, c])[:n] for c in range(2)], axis=1)
        out[p] = dry + wet * 10 ** (wet_db / 20.0)
        settings[p] = {"rms_db": round(level, 2), "room_wet_db": round(wet_db, 2)}
    mix = sum(out.values())
    gain = PEAK / max(float(np.max(np.abs(mix))), 1e-9)
    return (
        out,
        {"parts": settings, "room": {"rt60_s": round(rt60, 3), "predelay_s": round(predelay, 4)}},
        gain,
    )


# ------------------------------------------------------------------------------------ #
# Cases
# ------------------------------------------------------------------------------------ #


def choose_window(
    song: midifile.MidiSong, clock: TickClock, lines: list[int], seconds: float, vocal: set[int]
) -> tuple[int, dict]:
    """The bar line (tick) the excerpt's beat 0 sits on: the window with the most parts
    holding MIN_PART_NOTES onsets, then the most onsets (tier_b_slakh_split.choose_window)."""
    onsets: dict[str, list[float]] = {p: [] for p in PARTS}
    for nt in song.notes:
        if chartable(nt):
            onsets[part_of(nt)].append(float(clock.seconds(nt.on)))
    arr = {p: np.array(sorted(set(v))) for p, v in onsets.items()}
    end_s = max(float(clock.seconds(n.off)) for n in song.notes)
    best, best_key, best_info = None, None, {}
    for tick in lines:
        start = float(clock.seconds(tick)) - LEAD_IN_S
        if start < 0 or start + seconds > end_s:
            continue
        lo, hi = start + EDGE_S, start + seconds - EDGE_S
        counts = {p: int(np.searchsorted(a, hi) - np.searchsorted(a, lo)) for p, a in arr.items()}
        n_parts = sum(1 for p in PARTS if counts[p] >= MIN_PART_NOTES)
        key = (n_parts, sum(counts.values()))
        if best_key is None or key > best_key:
            best, best_key = tick, key
            best_info = {"part_onsets": counts, "parts_with_notes": n_parts}
    if best is None:
        raise ValueError("song shorter than one excerpt")
    return best, best_info


def first_bar_line(lines: list[int], first_tick: int) -> int:
    k = max(0, int(np.searchsorted(lines, first_tick, side="right")) - 1)
    return lines[k]


def build_case(
    entry: dict,
    data: bytes,
    genre: Genre,
    out_root: Path,
    seed: int,
    seconds: float | None = SECONDS,
) -> dict:
    """One item: an excerpt (or, with seconds=None, the whole song) rendered part by part,
    with its truth (module docstring)."""
    md5 = entry["md5"]
    rng = random.Random(f"{seed}:{md5}")
    song = midifile.parse(data)
    clock = TickClock(song.tempos, song.division)
    entries = bar_entries(song.sigs, song.division)
    lines = bar_lines(entries, song.division, song.last_tick)
    vocal = set(
        entry["vocal_tracks"]
        if "vocal_tracks" in entry
        else (k for k, name in song.track_names.items() if name and VOCAL_NAME.search(name))
    )
    if seconds is None:
        b0 = first_bar_line(lines, min(n.on for n in song.notes))
        start_s = clock.seconds(b0) - Fraction(LEAD_IN_S)
        end_s = max(clock.seconds(n.off) for n in song.notes) + Fraction(TAIL_S)
        n = int(math.ceil((end_s - start_s) * SR))
        window = {"whole_song": True}
    else:
        b0, window = choose_window(song, clock, lines, seconds, vocal)
        lacking = missing_groups(window["part_onsets"], genre.required)
        if lacking:
            raise ValueError(f"excerpt lacks {', '.join(lacking)} ({window['part_onsets']})")
        start_s = clock.seconds(b0) - Fraction(LEAD_IN_S)
        n = int(round(Fraction(seconds) * SR))
    sf_key = sorted(SOUNDFONTS)[rng.randrange(len(SOUNDFONTS))]
    sf = soundfont(sf_key)
    kit_map = {}
    if genre.kit:
        for prog, choices in genre.kit.items():
            kit_map[prog] = choices[rng.randrange(len(choices))]
    t0 = time.time()
    r = render(song, clock, sf, start_s, n, kit_map, vocal)
    stems, mix_settings, gain = mix_parts(r.parts, rng)
    w = fades(n)
    case_id = md5[:12]
    d = out_root / case_id
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    mix = np.zeros((n, 2))
    present = []
    for p in PARTS:
        if p in stems:
            y = stems[p] * gain * w
            audio_io.write_flac16(d / "stems" / f"{p}.flac", y, SR)
            mix += y
            present.append(p)
    audio_io.write_flac16(d / "mix.flac", mix, SR)
    render_s = time.time() - t0
    pcm, _ = audio_io.read_pcm16(d / "mix.flac")

    tm_doc = tempo_map_doc(clock, entries, b0, start_s, n)
    rows = [x for x in r.rows if 0 <= x["sample"] < n and x["stem"] in present]
    rows.sort(
        key=lambda e: (e["sample"], e["stem"], e["class"], e.get("pitch_midi", -1), e["instrument"])
    )
    snapper = lattice.Snapper(tm_doc, SR, lattice.settings(None), n)
    snaps = snapper.snap_all([e["sample"] for e in rows])
    events, clipped = [], {}
    for i, (e, (beat, dv, residual, on_grid)) in enumerate(zip(rows, snaps, strict=True)):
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
                "timing_confidence": 1.0 if e["source"] == "truth.render" else 0.5,
                "timing_source": "detector",
                "source": e["source"],
            }
        )
        events.append(ev)
    sfi = SOUNDFONTS[sf_key]
    truth = {
        "format": "m2m-chart/0.1",
        "comment": f"Tier B (track B) case {case_id}: GigaMIDI {md5} ({genre.name}), rendered "
        f"part by part with {sfi['name']} (m2m.tier_b_gigamidi {BUILDER_VERSION}). Each time is "
        "its note's attack start, measured on the note rendered alone; raw_sample is the note-on.",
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
                "decoder": "none (lossless render written by m2m.tier_b_gigamidi)",
            },
        },
        "sync_convention": {
            "reference": "attack_start",
            "bias_ms": 0,
            "note": "Each note rendered alone: the first sample whose trailing 1 ms RMS reaches "
            "10 % of its peak (tier_b_slakh_split's attack start, per note).",
        },
        "tempo_map": tm_doc,
        "sections": [],
        "events": events,
        "charts": [],
        "provenance": {
            "pipeline": {
                "name": "m2m.tier_b_gigamidi",
                "version": BUILDER_VERSION,
                "profile": f"tier_b_{genre.name}",
                "config_sha256": sha256_json(
                    {"md5": md5, "seconds": seconds, "lead_in": LEAD_IN_S, "b0": b0, "seed": seed}
                ),
            },
            "models": {
                "truth.render": {
                    "name": "GigaMIDI note rendered alone, attack start (rise within "
                    f"{SHARP_RISE_MS:g} ms)",
                    "version": BUILDER_VERSION,
                    "role": "ground truth",
                    "license": LICENSE,
                },
                "truth.render_soft": {
                    "name": "GigaMIDI note rendered alone, attack start of a slow attack",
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
    # Per-event detail the chart format has no field for: the attack's rise and the instrument.
    write_json(
        d / "truth_detail.json",
        {
            "fields": ["id", "rise_ms", "instrument"],
            "events": [
                [ev["id"], round(e["rise_ms"], 3), e["instrument"]]
                for ev, e in zip(events, rows, strict=True)
            ],
        },
    )
    counts: dict[str, int] = {}
    tight: dict[str, int] = {}
    for e in events:
        k = f"{e['stem']}:{e['class']}"
        counts[k] = counts.get(k, 0) + 1
        if e["source"] == "truth.render":
            tight[e["stem"]] = tight.get(e["stem"], 0) + 1
    grid = entry.get("off_grid_share") or {}
    case = {
        "id": case_id,
        "builder_version": BUILDER_VERSION,
        "genre": genre.name,
        "md5": md5,
        "artist": entry.get("artist"),
        "title": entry.get("title"),
        "style": entry.get("style"),
        "gigamidi_split": entry.get("gigamidi_split"),
        "lmd_matched": md5 in lmd_matched_md5s(),
        "soundfont": {"key": sf_key, **{k: sfi[k] for k in ("name", "license", "sha256")}},
        "drum_kit_map": {str(k): v for k, v in sorted(kit_map.items())},
        "excerpt": {
            "start_s_in_song": float(start_s),
            "seconds": None if seconds is None else seconds,
            "num_samples": n,
            "beat0_tick": b0,
            "lead_in_s": LEAD_IN_S,
            **window,
        },
        "mix": {**mix_settings, "gain": round(gain, 6), "peak": PEAK},
        "parts_present": present,
        "instruments": r.instruments,
        "vocal_line_tracks": sorted(vocal),
        "off_grid_share": grid,
        "tempo_truth": max(grid.values(), default=0.0) < 0.3,
        "pitch_bends_ignored": song.pitch_bends,
        "events_by_part_class": dict(sorted(counts.items())),
        "tight_events_by_part": dict(sorted(tight.items())),
        "lengths_cut_at_end": dict(sorted(clipped.items())),
        "left_out_notes": dict(sorted(r.left_out.items())),
        "render_s": round(render_s, 1),
        "files": {
            p.relative_to(d).as_posix(): sha256_file(p) for p in sorted(d.rglob("*")) if p.is_file()
        },
    }
    write_json(d / "case.json", case)
    return case


GRID_MAX_OFF = 0.1  # every part this much off the grid or less: a quantised file
LIVE_MIN_DRUMS_OFF = 0.3  # drums this much off the grid or more: played in by hand


def timing_kind(s: dict) -> str | None:
    """ "grid" (quantised: the MIDI tempo map is the beat truth), "live" (drums played in by
    hand: exact note truth, nominal tempo map), or None (in between: used by neither)."""
    og = s.get("off_grid_share") or {}
    if max(og.values(), default=0.0) <= GRID_MAX_OFF:
        return "grid"
    if og.get("drums", 0.0) >= LIVE_MIN_DRUMS_OFF:
        return "live"
    return None


def eligible(cat: dict, timing: str) -> list[dict]:
    """The catalogue's songs a benchmark may use: not LMD-matched (Slakh's source, Basic Pitch's
    training) and of the timing kind asked for ("any": every song, as the genre comes)."""
    return [
        s
        for s in cat["songs"]
        if not s["lmd_matched"] and (timing == "any" or timing_kind(s) == timing)
    ]


def seeded_order(songs: list[dict], seed: int) -> list[dict]:
    order = sorted(songs, key=lambda s: s["md5"])
    random.Random(seed).shuffle(order)
    return order


def build(
    genre: Genre,
    out_root: Path,
    n: int,
    seed: int,
    seconds: float = SECONDS,
    max_per_artist: int = 4,
    timing: str = "any",
    exclude: set[str] | None = None,
    log=print,
) -> dict:
    cat = read_json(CATALOGUE / f"{genre.name}.json")
    order = seeded_order(eligible(cat, timing), seed)
    exclude = exclude or set()
    out_root.mkdir(parents=True, exist_ok=True)
    items, cases, skipped, per_artist = [], {}, {}, {}
    data = midi_bytes([s["md5"] for s in order[: 4 * n + 20]])
    for s in order:
        if len(items) >= n:
            break
        if s["md5"] in exclude:
            skipped[s["md5"]] = "excluded"
            continue
        artist = artist_key(s.get("artist"))
        if artist and per_artist.get(artist, 0) >= max_per_artist:
            skipped[s["md5"]] = f"more than {max_per_artist} songs by the artist"
            continue
        if s["md5"] not in data:
            data.update(midi_bytes([s["md5"]]))
        try:
            c = build_case(s, data[s["md5"]], genre, out_root, seed, seconds)
        except (ValueError, KeyError) as e:
            skipped[s["md5"]] = str(e)[:200]
            log(f"  {s['md5']}: skipped ({e})")
            if (out_root / s["md5"][:12]).exists():
                shutil.rmtree(out_root / s["md5"][:12])
            continue
        if artist:
            per_artist[artist] = per_artist.get(artist, 0) + 1
        log(
            f"  {c['id']} {c['artist']} - {c['title']}: {','.join(c['parts_present'])}; "
            f"{sum(c['events_by_part_class'].values())} events "
            f"({sum(c['tight_events_by_part'].values())} tight); {c['soundfont']['key']}; "
            f"{c['render_s']} s"
        )
        cases[c["id"]] = {
            k: c[k]
            for k in (
                "md5",
                "artist",
                "title",
                "style",
                "parts_present",
                "events_by_part_class",
                "tight_events_by_part",
                "off_grid_share",
                "tempo_truth",
                "soundfont",
            )
        }
        items.append(
            {
                "id": f"{c['id']}/flac",
                "case": c["id"],
                "variant": "flac",
                "file": f"{c['id']}/mix.flac",
                "truth": f"{c['id']}/truth.chart.json",
                "kind": "gigamidi_render",
                "soft": False,
            }
        )
    index = {
        "dataset": f"{dataset_name(genre, timing)}@{BUILDER_VERSION}",
        "tier": "B",
        "generator_version": BUILDER_VERSION,
        "license": LICENSE,
        "source": SOURCE,
        "soundfonts": SOUNDFONTS,
        "genre": {"name": genre.name, "styles": list(genre.styles), "required": genre.required},
        "selection": {
            "catalogue_songs": len(cat["songs"]),
            "timing": timing,
            "eligible": len(order),
            "lmd_matched_left_out": sum(1 for x in cat["songs"] if x["lmd_matched"]),
            "seed": seed,
            "shuffle": "random.Random(seed).shuffle(eligible songs sorted by md5)",
            "n": n,
            "seconds": seconds,
            "max_per_artist": max_per_artist,
        },
        "cases": cases,
        "skipped": skipped,
        "items": items,
        "items_sha256": synth.items_sha256(i["id"] for i in items),
        "note": "Rendered from GigaMIDI (CC BY-NC 4.0: non-commercial research only). Event "
        "source says how sharp the note's attack is: truth.render (rises within "
        f"{SHARP_RISE_MS:g} ms; exact), truth.render_soft (slower; left out of tight metrics).",
    }
    write_json(out_root / "index.json", index)
    return index


def dataset_name(genre: Genre, timing: str) -> str:
    return f"tier_b_{genre.name}" + ("" if timing == "any" else f"_{timing}")


def build_whole(md5s: list[str], genre: Genre, out_root: Path, seed: int, log=print) -> dict:
    """Whole songs (for audition), from the genre's catalogue entries."""
    path = CATALOGUE / f"{genre.name}.json"
    cat = {s["md5"]: s for s in read_json(path)["songs"]} if path.exists() else {}
    shortlist = GIGAMIDI / "rock_shortlist.json"
    named = {s["md5"]: s for s in read_json(shortlist)} if shortlist.exists() else {}
    data = midi_bytes(md5s)
    out_root.mkdir(parents=True, exist_ok=True)
    items, cases = [], {}
    for md5 in md5s:
        entry = cat.get(md5) or {
            "md5": md5,
            **{k: named.get(md5, {}).get(k) for k in ("artist", "title", "gigamidi_split")},
        }
        c = build_case(entry, data[md5], genre, out_root, seed, seconds=None)
        log(
            f"  {c['id']} {c['artist']} - {c['title']}: {c['excerpt']['num_samples'] / SR:.0f} s, {c['render_s']} s"
        )
        cases[c["id"]] = {k: c[k] for k in ("md5", "artist", "title", "parts_present", "soundfont")}
        items.append(
            {
                "id": f"{c['id']}/flac",
                "case": c["id"],
                "variant": "flac",
                "file": f"{c['id']}/mix.flac",
                "truth": f"{c['id']}/truth.chart.json",
                "kind": "gigamidi_render_whole",
                "soft": False,
            }
        )
    index = {
        "dataset": f"tier_b_{genre.name}_whole@{BUILDER_VERSION}",
        "tier": "B",
        "generator_version": BUILDER_VERSION,
        "license": LICENSE,
        "source": SOURCE,
        "soundfonts": SOUNDFONTS,
        "cases": cases,
        "items": items,
        "items_sha256": synth.items_sha256(i["id"] for i in items),
        "note": "Whole songs for audition (track C's whole-song rules); GigaMIDI is CC BY-NC 4.0.",
    }
    write_json(out_root / "index.json", index)
    return index


def stats(root: Path) -> dict:
    """What a built set holds (docs/tracks/B.md, the sets table)."""
    index = read_json(root / "index.json")
    cases = [read_json(root / c / "case.json") for c in sorted(index["cases"])]
    events: dict[str, int] = {}
    tight: dict[str, int] = {}
    for c in cases:
        for k, v in c["events_by_part_class"].items():
            events[k.split(":")[0]] = events.get(k.split(":")[0], 0) + v
        for k, v in c["tight_events_by_part"].items():
            tight[k] = tight.get(k, 0) + v
    kinds = [timing_kind(c) for c in cases]
    return {
        "dataset": index["dataset"],
        "items": len(index["items"]),
        "minutes": round(sum(c["excerpt"]["num_samples"] for c in cases) / SR / 60, 1),
        "artists": len({artist_key(c.get("artist") or "") for c in cases}),
        "styles": dict(
            sorted(
                {c["style"]: sum(x["style"] == c["style"] for x in cases) for c in cases}.items()
            )
        ),
        "soundfonts": {
            k: sum(c["soundfont"]["key"] == k for c in cases) for k in sorted(SOUNDFONTS)
        },
        "timing": {str(k): kinds.count(k) for k in ("grid", "live", None)},
        "tempo_truth": sum(bool(c["tempo_truth"]) for c in cases),
        "lmd_matched": sum(bool(c["lmd_matched"]) for c in cases),
        "parts_present": {p: sum(p in c["parts_present"] for c in cases) for p in PARTS},
        "events": dict(sorted(events.items())),
        "tight_share": {p: round(tight.get(p, 0) / n, 3) for p, n in sorted(events.items())},
        "vocal_line_cases": sum(bool(c["vocal_line_tracks"]) for c in cases),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("catalogue", help="scan GigaMIDI for each genre's whole songs")
    c.add_argument("--genres", default=",".join(GENRES))
    b = sub.add_parser("build", help="render a genre's benchmark")
    b.add_argument("genre", choices=sorted(GENRES))
    b.add_argument("--n", type=int, default=25)
    b.add_argument("--seed", type=int, default=2026)
    b.add_argument("--seconds", type=float, default=SECONDS)
    b.add_argument("--max-per-artist", type=int, default=4)
    b.add_argument("--timing", choices=("any", "grid", "live"), default="any")
    b.add_argument(
        "--exclude-index",
        type=Path,
        action="append",
        default=[],
        help="leave out the songs of these sets' index.json (disjoint sets)",
    )
    b.add_argument("--out", type=Path, default=None)
    w = sub.add_parser("whole", help="render whole songs (audition)")
    w.add_argument("md5", nargs="+")
    w.add_argument("--genre", default="rock", choices=sorted(GENRES))
    w.add_argument("--seed", type=int, default=2026)
    w.add_argument("--out", type=Path, required=True)
    st = sub.add_parser("stats", help="what built sets hold")
    st.add_argument("dataset", type=Path, nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "stats":
        for d in a.dataset:
            print(json.dumps(stats(d)))
        return 0
    if a.cmd == "catalogue":
        CATALOGUE.mkdir(parents=True, exist_ok=True)
        for name in a.genres.split(","):
            write_json(CATALOGUE / f"{name}.json", catalogue(GENRES[name]))
        return 0
    if a.cmd == "build":
        genre = GENRES[a.genre]
        out = a.out or datasets_dir() / dataset_name(genre, a.timing)
        exclude = {c["md5"] for ix in a.exclude_index for c in read_json(ix)["cases"].values()}
        index = build(
            genre, out, a.n, a.seed, a.seconds, a.max_per_artist, a.timing, exclude=exclude
        )
        print(f"{len(index['items'])} items written to {out}")
        return 0
    index = build_whole(a.md5, GENRES[a.genre], a.out, a.seed)
    print(f"{len(index['items'])} whole songs written to {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
