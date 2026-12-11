"""Clone Hero / Rock Band customs: `notes.chart`, `notes.mid`, `song.ini`, `.sng` packages.

Timing. Both chart formats count ticks (`Resolution` / the MIDI division per quarter note) under
tempo changes; tick 0 is chart time 0. Two offsets move a chart against its audio, and this
reader applies both, so a note's time is its place in the audio files as the game plays them:
- `.chart` `[Song] Offset`, seconds, "A higher value makes the audio start sooner": a note at
  chart time t sounds at audio time t + Offset;
- `song.ini` `delay`, ms, "Delays the chart relative to the audio ... Higher = later notes":
  audio time t + delay / 1000.
The audio is several files played together from their starts (`song`, `guitar`, `bass`,
`rhythm`, `keys`, `vocals`, `vocals_1`.., `drums`, `drums_1`.., `crowd`); the builder mixes
them sample for sample. How Clone Hero's decoder places an `.ogg` or `.opus` against ffmpeg's is
a convention offset the builder measures.

Parts and difficulties: `.chart` sections `[<Diff><Part>]` with Diff Easy/Medium/Hard/Expert
and Part Single (guitar), DoubleBass (bass), DoubleRhythm, Keyboard, Drums; MIDI tracks
`PART GUITAR`, `PART BASS`, `PART RHYTHM`, `PART KEYS`, `PART DRUMS`, `PART VOCALS` (and Frets on
Fire's `T1 GEMS` for guitar), difficulties by note range (Easy 60-64, Medium 72-76, Hard
84-88, Expert 96-100; vocals 36-84).

Lanes. Five-fret parts: green 0 .. orange 4, open 5 (`.chart` N 7). Drums: kick 0, red 1,
yellow 2, blue 3, green 4 (`.chart` N 4 on four-lane kits; N 5 the fifth lane, read as 4 with
`five_lane` set); `.chart` N 32 and MIDI 95 (Expert+ double kick) are kept as kicks with a
flag. Pro drums: a yellow, blue or green note is a cymbal unless a tom marker covers it (`.chart`
N 66-68 are cymbal flags; MIDI 110-112 tom markers); the flag is `cymbal`. Vocals: one lane,
the pitch in `sound`.

Holds: a `.chart` note with a length is a sustain. A MIDI note is a sustain when longer than a
third of a beat (Clone Hero's default cutoff for `.mid` charts is about that; `song.ini`
`sustain_cutoff_threshold`, in ticks, overrides it). Drum notes are never holds here.
"""

from __future__ import annotations

import re
import struct
from fractions import Fraction
from pathlib import Path

from m2m import midifile
from m2m.human import Chart, Note, decimal
from m2m.human.clock import BeatClock

DIFFS = ("Easy", "Medium", "Hard", "Expert")
CHART_PARTS = {
    "Single": "guitar",
    "DoubleGuitar": "guitar_coop",
    "DoubleBass": "bass",
    "DoubleRhythm": "rhythm",
    "Keyboard": "keys",
    "Drums": "drums",
}
MIDI_PARTS = {
    "PART GUITAR": "guitar",
    "T1 GEMS": "guitar",
    "PART BASS": "bass",
    "PART RHYTHM": "rhythm",
    "PART KEYS": "keys",
    "PART DRUMS": "drums",
    "PART VOCALS": "vocals",
}
MIDI_DIFF_BASE = {"Easy": 60, "Medium": 72, "Hard": 84, "Expert": 96}
STEM_NAMES = (
    "song",
    "guitar",
    "bass",
    "rhythm",
    "keys",
    "vocals",
    "vocals_1",
    "vocals_2",
    "drums",
    "drums_1",
    "drums_2",
    "drums_3",
    "drums_4",
    "crowd",
)
AUDIO_EXT = (".opus", ".ogg", ".mp3", ".wav", ".flac")


# ------------------------------------------------------------------------------------ #
# song.ini
# ------------------------------------------------------------------------------------ #


def parse_ini(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("[", ";", "#")) or "=" not in line:
            continue
        k, _, v = line.partition("=")
        out[k.strip().lower()] = v.strip()
    return out


def _ini_delay(ini: dict[str, str]) -> Fraction:
    try:
        return decimal(ini.get("delay", "0") or "0") / 1000
    except (ValueError, ZeroDivisionError):
        return Fraction(0)


def _truthy(v: str | None) -> bool:
    return (v or "").strip().lower() in ("1", "true", "yes")


# ------------------------------------------------------------------------------------ #
# .chart
# ------------------------------------------------------------------------------------ #


def _chart_sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for m in re.finditer(r"\[([^\]]+)\]\s*\{(.*?)\}", text, re.S):
        out[m.group(1).strip()] = [ln.strip() for ln in m.group(2).splitlines() if ln.strip()]
    return out


def parse_chart(
    text: str, ini: dict[str, str] | None = None, file: str = "notes.chart"
) -> list[Chart]:
    ini = ini or {}
    sec = _chart_sections(text)
    song = {}
    for ln in sec.get("Song", []):
        k, _, v = ln.partition("=")
        song[k.strip()] = v.strip().strip('"')
    res = int(song.get("Resolution", "192"))
    bpms: list[tuple[Fraction, Fraction]] = []
    for ln in sec.get("SyncTrack", []):
        m = re.match(r"(\d+)\s*=\s*B\s+(\d+)", ln)
        if m:
            bpms.append((Fraction(int(m.group(1)), res), Fraction(int(m.group(2)), 1000)))
    if not bpms:
        bpms = [(Fraction(0), Fraction(120))]
    offset = decimal(song.get("Offset", "0") or "0") + _ini_delay(ini)
    clock = BeatClock(bpms, origin=offset)
    meta = {
        "title": song.get("Name", ini.get("name", "")),
        "artist": song.get("Artist", ini.get("artist", "")),
        "charter": song.get("Charter", ini.get("charter", "")),
    }
    pro = _truthy(ini.get("pro_drums"))
    five = _truthy(ini.get("five_lane_drums"))
    charts = []
    for name, lines in sec.items():
        m = re.fullmatch(r"(Easy|Medium|Hard|Expert)(\w+)", name)
        if not m or m.group(2) not in CHART_PARTS:
            continue
        diff, part = m.group(1), CHART_PARTS[m.group(2)]
        drums = part == "drums"
        by_tick: dict[int, list[tuple[int, int]]] = {}
        for ln in lines:
            mm = re.match(r"(\d+)\s*=\s*N\s+(\d+)\s+(\d+)", ln)
            if mm:
                by_tick.setdefault(int(mm.group(1)), []).append(
                    (int(mm.group(2)), int(mm.group(3)))
                )
        notes: list[Note] = []
        for tick in sorted(by_tick):
            vals = by_tick[tick]
            flags = {v for v, _ in vals}
            b = Fraction(tick, res)
            for v, length in vals:
                attrs: list[tuple[str, str]] = []
                if drums:
                    if v == 32:
                        lane, attrs = 0, [("double_kick", "1")]
                    elif v in (0, 1, 2, 3, 4, 5):
                        lane = 4 if v == 5 else v
                        if v == 5 or (v == 4 and five):
                            attrs.append(("five_lane", "1"))
                        if pro and v in (2, 3, 4) and (64 + v) in flags:
                            attrs.append(("cymbal", "1"))
                    else:
                        continue
                    notes.append(Note(clock.time(b), lane, b, sound=str(v), attrs=tuple(attrs)))
                else:
                    if v in (5, 6):
                        continue  # forced and tap flags, not notes
                    lane = 5 if v == 7 else v
                    if lane > 5:
                        continue
                    if 5 in flags:
                        attrs.append(("forced", "1"))
                    if 6 in flags:
                        attrs.append(("tap", "1"))
                    if length > 0:
                        e = Fraction(tick + length, res)
                        notes.append(
                            Note(
                                clock.time(b),
                                lane,
                                b,
                                clock.time(e),
                                e,
                                "hold",
                                str(v),
                                tuple(attrs),
                            )
                        )
                    else:
                        notes.append(Note(clock.time(b), lane, b, sound=str(v), attrs=tuple(attrs)))
        if not notes:
            continue
        lanes = 5 if drums else (6 if any(n.lane == 5 for n in notes) else 5)
        charts.append(
            Chart(
                "ch",
                f"ch-{part}",
                diff,
                _diff_level(ini, part),
                lanes,
                notes,
                instrument=part,
                file=file,
                meta=meta,
            )
        )
    return charts


def _diff_level(ini: dict[str, str], part: str) -> float | None:
    key = {
        "guitar": "diff_guitar",
        "bass": "diff_bass",
        "drums": "diff_drums",
        "keys": "diff_keys",
        "vocals": "diff_vocals",
        "rhythm": "diff_rhythm",
    }.get(part)
    try:
        v = float(ini.get(key, "")) if key else None
    except ValueError:
        return None
    return v if v is not None and v >= 0 else None


# ------------------------------------------------------------------------------------ #
# notes.mid
# ------------------------------------------------------------------------------------ #


def parse_mid(
    data: bytes, ini: dict[str, str] | None = None, file: str = "notes.mid"
) -> list[Chart]:
    ini = ini or {}
    song = midifile.parse(data)
    div = song.division
    tempos = song.tempos or [(0, 500000)]
    bpms = [(Fraction(t, div), Fraction(60_000_000, us)) for t, us in tempos]
    clock = BeatClock(bpms, origin=_ini_delay(ini))
    try:
        cutoff = (
            int(ini.get("sustain_cutoff_threshold", ""))
            if ini.get("sustain_cutoff_threshold")
            else None
        )
    except ValueError:
        cutoff = None
    cutoff = cutoff if cutoff and cutoff > 0 else div // 3
    pro = _truthy(ini.get("pro_drums"))
    meta = {
        "title": ini.get("name", ""),
        "artist": ini.get("artist", ""),
        "charter": ini.get("charter", ini.get("frets", "")),
    }
    charts = []
    for track, name in song.track_names.items():
        part = MIDI_PARTS.get(name.strip().upper())
        if not part:
            continue
        tnotes = [n for n in song.notes if n.track == track]
        if part == "vocals":
            notes = []
            for n in tnotes:
                if 36 <= n.pitch <= 84:
                    b, e = Fraction(n.on, div), Fraction(n.key_off, div)
                    long = n.key_off - n.on > cutoff
                    notes.append(
                        Note(
                            clock.time(b),
                            0,
                            b,
                            clock.time(e) if long else None,
                            e if long else None,
                            "hold" if long else "tap",
                            str(n.pitch),
                        )
                    )
            if notes:
                notes.sort(key=lambda x: x.time)
                charts.append(
                    Chart(
                        "ch",
                        "ch-vocals",
                        "Expert",
                        _diff_level(ini, "vocals"),
                        1,
                        notes,
                        instrument="vocals",
                        file=file,
                        meta=meta,
                    )
                )
            continue
        toms = [(n.on, n.key_off, n.pitch - 110 + 2) for n in tnotes if 110 <= n.pitch <= 112]
        for diff, base in MIDI_DIFF_BASE.items():
            notes = []
            for n in tnotes:
                v = n.pitch - base
                attrs: list[tuple[str, str]] = []
                if part == "drums":
                    if diff == "Expert" and n.pitch == 95:
                        v, attrs = 0, [("double_kick", "1")]
                    if not 0 <= v <= 4:
                        continue
                    if pro and v in (2, 3, 4):
                        tom = any(s <= n.on < e and lane == v for s, e, lane in toms)
                        if not tom:
                            attrs.append(("cymbal", "1"))
                    b = Fraction(n.on, div)
                    notes.append(Note(clock.time(b), v, b, sound=str(n.pitch), attrs=tuple(attrs)))
                else:
                    if not 0 <= v <= 4:
                        continue
                    b, e = Fraction(n.on, div), Fraction(n.key_off, div)
                    if n.key_off - n.on > cutoff:
                        notes.append(
                            Note(clock.time(b), v, b, clock.time(e), e, "hold", str(n.pitch))
                        )
                    else:
                        notes.append(Note(clock.time(b), v, b, sound=str(n.pitch)))
            if notes:
                notes.sort(key=lambda x: (x.time, x.lane))
                charts.append(
                    Chart(
                        "ch",
                        f"ch-{part}",
                        diff,
                        _diff_level(ini, part),
                        5,
                        notes,
                        instrument=part,
                        file=file,
                        meta=meta,
                    )
                )
    return charts


# ------------------------------------------------------------------------------------ #
# .sng packages and song folders
# ------------------------------------------------------------------------------------ #


def read_sng(data: bytes) -> tuple[dict[str, str], dict[str, bytes]]:
    """(metadata, files) of an `.sng` package (the SngFileFormat by mdsitton, as Chorus
    Encore serves it): header `SNGPKG`, version, a 16-byte XOR mask, metadata pairs, a file
    index, then the files, each byte XORed with `mask[i % 16] ^ (i & 0xFF)`."""
    if data[:6] != b"SNGPKG":
        raise ValueError("not an SNG package")
    pos = 6
    (version,) = struct.unpack_from("<I", data, pos)
    pos += 4
    mask = data[pos : pos + 16]
    pos += 16
    meta_len, meta_count = struct.unpack_from("<QQ", data, pos)
    pos += 16
    meta: dict[str, str] = {}
    for _ in range(meta_count):
        (klen,) = struct.unpack_from("<i", data, pos)
        pos += 4
        key = data[pos : pos + klen].decode("utf-8", "replace")
        pos += klen
        (vlen,) = struct.unpack_from("<i", data, pos)
        pos += 4
        meta[key.lower()] = data[pos : pos + vlen].decode("utf-8", "replace")
        pos += vlen
    idx_len, file_count = struct.unpack_from("<QQ", data, pos)
    pos += 16
    index = []
    for _ in range(file_count):
        nlen = data[pos]
        pos += 1
        name = data[pos : pos + nlen].decode("utf-8", "replace")
        pos += nlen
        size, offset = struct.unpack_from("<QQ", data, pos)
        pos += 16
        index.append((name, size, offset))
    key = bytes(mask[i % 16] ^ i for i in range(256))  # the mask repeats every 256 bytes
    files: dict[str, bytes] = {}
    for name, size, offset in index:
        if "/" in name or "\\" in name or name in ("", ".", ".."):
            raise ValueError(f"unsafe file name in package: {name!r}")
        raw = data[offset : offset + size]
        if len(raw) != size:
            raise ValueError(f"{name}: truncated")
        files[name] = _xor(raw, (key * (size // 256 + 1))[:size])
    meta["_sng_version"] = str(version)
    return meta, files


def _xor(a: bytes, b: bytes) -> bytes:
    import numpy as np

    return (np.frombuffer(a, np.uint8) ^ np.frombuffer(b, np.uint8)).tobytes()


def read_folder(
    files: dict[str, bytes], ini: dict[str, str] | None = None
) -> tuple[list[Chart], list[str]]:
    """Charts and audio stem names from a song's files (a folder, or an `.sng`'s contents)."""
    lower = {k.lower(): k for k in files}
    if ini is None and "song.ini" in lower:
        ini = parse_ini(files[lower["song.ini"]].decode("utf-8", "replace"))
    ini = ini or {}
    if "notes.mid" in lower:
        charts = parse_mid(files[lower["notes.mid"]], ini)
    elif "notes.chart" in lower:
        raw = files[lower["notes.chart"]]
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", "replace")
        charts = parse_chart(text, ini)
    else:
        charts = []
    audio = sorted(
        k for k in files if Path(k).stem.lower() in STEM_NAMES and k.lower().endswith(AUDIO_EXT)
    )
    for c in charts:
        c.audio = audio
    return charts, audio
