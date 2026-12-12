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

Lanes. Five-fret parts: green 0 .. orange 4, open 5 (`.chart` N 7; in MIDI a green note inside
a Phase Shift open-note SysEx phrase of its difficulty, or, after an `[ENHANCED_OPENS]` text
event, the note one below the difficulty's green: 59, 71, 83, 95). Without that event those
lower notes are hand-position animations and are skipped. A note inside a SysEx tap phrase or
under MIDI note 104 has `tap`; `.chart` N 5 and 6 give `forced` and `tap`.

Drums: kick 0, red 1, yellow 2, blue 3, green 4. The fifth lane of a five-lane kit (`.chart`
N 5; MIDI base + 5: 65, 77, 89, 101), a floor tom, is read as 4 with `five_lane` set. `.chart` N 32
and MIDI 95 (Expert+ double kick) are kept as kicks with `double_kick`. Pro drums: a yellow,
blue or green note is a cymbal unless a tom marker covers it (`.chart` N 66-68 are cymbal
flags; MIDI 110-112 tom markers); the flag is `cymbal`. A chart is read as pro when `song.ini`
says `pro_drums` or when it has those markers at all (only pro charts have them; Chorus
Encore's scanner decides the same way). Rock Band's disco flip (`[mix <d> drums<n>d]` until
the next mix event of difficulty d): the chart's red is the hi-hat and its yellow cymbal the
snare, so they trade lanes here (red 1 becomes a yellow cymbal, a yellow cymbal becomes red)
with `disco_flip` set. After `[ENABLE_CHART_DYNAMICS]`, velocity 127 is `accent` and 1 `ghost`.

Vocals (`PART VOCALS`, MIDI only): one lane, the MIDI pitch in `sound`, the syllables read from
lyric events (or plain text events) at each note's tick and not kept. A `+` syllable is a
slide (`slide`): the voice moves to a new pitch without a new syllable, so it is no new onset;
the note it continues is held to its end. A syllable ending in `#` or `^` is spoken
(`unpitched`): its pitch is a placeholder.

Metadata (title, artist, charter) loses Clone Hero's rich-text tags (`<color=#F00>`).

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


# Clone Hero's rich-text tags (TextMeshPro), which charters put in names: `<color=#F00>x</color>`.
_TAGS = (
    "align|allcaps|alpha|b|br|color|cspace|font|font-weight|gradient|i|indent|line-height|"
    "line-indent|link|lowercase|margin|mark|mspace|nobr|noparse|page|pos|rotate|s|size|"
    "smallcaps|space|sprite|strikethrough|style|sub|sup|u|uppercase|voffset|width"
)
_TAG = re.compile(rf"<\s*/?\s*(?:#|(?:{_TAGS})\b)[^>]*>", re.I)


def strip_tags(text: str) -> str:
    """A name without its rich-text tags (repeated, as nested tags can rebuild one)."""
    prev = None
    while prev != text:
        prev, text = text, _TAG.sub("", text)
    return text.strip()


def _meta(title: str, artist: str, charter: str) -> dict[str, str]:
    return {
        "title": strip_tags(title),
        "artist": strip_tags(artist),
        "charter": strip_tags(charter),
    }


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
    meta = _meta(
        song.get("Name", ini.get("name", "")),
        song.get("Artist", ini.get("artist", "")),
        song.get("Charter", ini.get("charter", "")),
    )
    pro = _truthy(ini.get("pro_drums")) or any(
        re.match(r"\d+\s*=\s*N\s+6[678]\s", ln)
        for name, lines in sec.items()
        if name.endswith("Drums")
        for ln in lines
    )  # cymbal markers exist only in pro drums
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


def midi_extras(data: bytes) -> dict[int, list[tuple[int, str, bytes]]]:
    """Per track, the events `m2m.midifile` skips: `(tick, kind, payload)` with kind `text`
    (meta 0x01), `lyric` (meta 0x05) or `sysex` (the bytes after F0's length). Clone Hero and
    Rock Band put section and mix events in text, vocals' syllables in lyrics (or text), and
    Phase Shift's open-note and tap phrases in SysEx."""
    if data[:4] != b"MThd":
        raise ValueError("not a MIDI file")
    hlen = struct.unpack(">I", data[4:8])[0]
    ntrk = struct.unpack(">H", data[10:12])[0]
    i = 8 + hlen
    out: dict[int, list[tuple[int, str, bytes]]] = {}
    for k in range(ntrk):
        if i + 8 > len(data) or data[i : i + 4] != b"MTrk":
            break
        tlen = struct.unpack(">I", data[i + 4 : i + 8])[0]
        j, end = i + 8, min(len(data), i + 8 + tlen)
        tick, status, evs = 0, 0, []
        try:
            while j < end:
                delta, j = midifile._vlq(data, j)
                tick += delta
                b = data[j]
                if b == 0xFF:
                    mtype = data[j + 1]
                    n, j = midifile._vlq(data, j + 2)
                    if mtype in (0x01, 0x05):
                        evs.append((tick, "text" if mtype == 0x01 else "lyric", data[j : j + n]))
                    j += n
                    if mtype == 0x2F:
                        break
                    continue
                if b in (0xF0, 0xF7):
                    n, j = midifile._vlq(data, j + 1)
                    if b == 0xF0:
                        evs.append((tick, "sysex", data[j : j + n]))
                    j += n
                    continue
                if b & 0x80:
                    status = b
                    j += 1
                elif not status:
                    raise ValueError("running status before any status byte")
                j += 1 if status & 0xF0 in (0xC0, 0xD0) else 2
        except IndexError:
            pass
        out[k] = evs
        i = i + 8 + tlen
    return out


PS_SYSEX = b"PS\x00\x00"  # Phase Shift's SysEx header: then difficulty, phrase type, on/off
PS_OPEN, PS_TAP = 1, 4
DISCO = re.compile(rb"\[?mix[ _]([0-3])[ _]drums\d+([a-z]*)\]?")  # suffix d: disco flip


def _sysex_phrases(evs: list, kind: int) -> dict[int, list[tuple[int, int]]]:
    """Phase Shift SysEx phrases of one type: difficulty index (0 Easy .. 3 Expert) ->
    [(start tick, end tick)]. Difficulty 0xFF means every difficulty."""
    open_at: dict[int, int] = {}
    out: dict[int, list[tuple[int, int]]] = {}
    for tick, k, p in evs:
        if k != "sysex" or not p.startswith(PS_SYSEX) or len(p) < 7 or p[5] != kind:
            continue
        diffs = range(4) if p[4] == 0xFF else (p[4],)
        for d in diffs:
            if p[6]:
                open_at.setdefault(d, tick)
            elif d in open_at:
                out.setdefault(d, []).append((open_at.pop(d), tick))
    return out


def _in_phrase(tick: int, phrases: list[tuple[int, int]]) -> bool:
    return any(s <= tick < e for s, e in phrases)


def _disco_spans(evs: list, last_tick: int) -> dict[int, list[tuple[int, int]]]:
    """Rock Band's disco flip: from a `[mix <diff> drums<n>d]` text event until the next mix
    event of that difficulty, the chart's red and yellow pads trade places (red is the hi-hat
    cymbal, yellow the snare)."""
    marks: dict[int, list[tuple[int, bool]]] = {}
    for tick, k, p in evs:
        if k != "text":
            continue
        m = DISCO.fullmatch(p.strip())
        if m:
            marks.setdefault(int(m.group(1)), []).append((tick, m.group(2) == b"d"))
    out: dict[int, list[tuple[int, int]]] = {}
    for d, ms in marks.items():
        ms.sort()
        for (t, on), nxt in zip(ms, [*ms[1:], (last_tick + 1, False)], strict=True):
            if on:
                out.setdefault(d, []).append((t, nxt[0]))
    return out


def parse_mid(
    data: bytes, ini: dict[str, str] | None = None, file: str = "notes.mid"
) -> list[Chart]:
    ini = ini or {}
    song = midifile.parse(data, per_track=True)  # parts share channel 0
    extras = midi_extras(data)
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
    meta = _meta(
        ini.get("name", ""), ini.get("artist", ""), ini.get("charter", ini.get("frets", ""))
    )

    def note(
        on: int, off: int | None, lane: int, sound: str, attrs: list, release: bool = False
    ) -> Note:
        """A hold when longer than the cutoff; `release` keeps a tap's key-off too."""
        b = Fraction(on, div)
        long = off is not None and off - on > cutoff
        if long or (release and off is not None and off > on):
            e = Fraction(off, div)
            kind = "hold" if long else "tap"
            return Note(clock.time(b), lane, b, clock.time(e), e, kind, sound, tuple(attrs))
        return Note(clock.time(b), lane, b, sound=sound, attrs=tuple(attrs))

    charts = []
    for track, name in song.track_names.items():
        part = MIDI_PARTS.get(name.strip().upper())
        if not part:
            continue
        tnotes = [n for n in song.notes if n.track == track]
        evs = extras.get(track, [])
        texts = {p.strip() for _, k, p in evs if k == "text"}
        if part == "vocals":
            notes = _vocal_notes(tnotes, evs, note)
            if notes:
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
        pro_part = pro or bool(toms)  # tom markers exist only in pro drums
        dynamics = bool(texts & {b"[ENABLE_CHART_DYNAMICS]", b"ENABLE_CHART_DYNAMICS"})
        enhanced_opens = bool(texts & {b"[ENHANCED_OPENS]", b"ENHANCED_OPENS"})
        opens = _sysex_phrases(evs, PS_OPEN)
        taps = _sysex_phrases(evs, PS_TAP)
        tap_notes = [(n.on, n.key_off) for n in tnotes if n.pitch == 104]
        disco = _disco_spans(evs, song.last_tick)
        for di, (diff, base) in enumerate(MIDI_DIFF_BASE.items()):
            notes = []
            for n in tnotes:
                v = n.pitch - base
                attrs: list[tuple[str, str]] = []
                if part == "drums":
                    if diff == "Expert" and n.pitch == 95:
                        v, attrs = 0, [("double_kick", "1")]
                    if v == 5:  # five-lane green (a floor tom), on the four-lane kit's green
                        v, attrs = 4, [("five_lane", "1")]
                    elif not 0 <= v <= 4:
                        continue
                    cymbal = pro_part and v in (2, 3, 4) and ("five_lane", "1") not in attrs
                    if cymbal and any(s <= n.on < e and lane == v for s, e, lane in toms):
                        cymbal = False
                    if _in_phrase(n.on, disco.get(di, [])) and (v == 1 or (v == 2 and cymbal)):
                        # red is the hi-hat, a yellow cymbal the snare (Rock Band's disco flip)
                        v, cymbal = (2, True) if v == 1 else (1, False)
                        attrs.append(("disco_flip", "1"))
                    if cymbal:
                        attrs.append(("cymbal", "1"))
                    if dynamics and n.velocity in (1, 127):
                        attrs.append(("ghost", "1") if n.velocity == 1 else ("accent", "1"))
                    notes.append(note(n.on, None, v, str(n.pitch), attrs))
                else:
                    if enhanced_opens and v == -1:
                        lane = 5
                    elif 0 <= v <= 4:
                        lane = 5 if v == 0 and _in_phrase(n.on, opens.get(di, [])) else v
                    else:
                        continue
                    if lane == 5:
                        attrs.append(("open", "1"))
                    if _in_phrase(n.on, taps.get(di, [])) or any(
                        s <= n.on < e for s, e in tap_notes
                    ):
                        attrs.append(("tap", "1"))
                    notes.append(note(n.on, n.key_off, lane, str(n.pitch), attrs))
            if notes:
                notes.sort(key=lambda x: (x.time, x.lane))
                lanes = 6 if any(x.lane == 5 for x in notes) else 5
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


def _vocal_notes(tnotes: list, evs: list, note) -> list[Note]:
    """PART VOCALS: notes 36-84 with the syllable at their tick (a lyric event, or a text
    event that is not a `[bracketed]` command). A syllable `+` is a slide: the voice glides to
    a new pitch without a new syllable, so it is no new onset. It stays a note with
    `slide` set (its pitch and span are the pitch line's), and the note it continues is held
    to the slide's end. A syllable ending in `#` or `^` is spoken or half-spoken: `unpitched`.
    Syllables themselves are not kept. Every vocal note keeps its release (`end_time`), a tap
    too: a sung note has a length, which a pitch line needs; only a long one is a hold."""
    lyric: dict[int, bytes] = {}
    for tick, k, p in evs:
        p = p.strip()
        if k == "lyric" or (k == "text" and p and not p.startswith(b"[")):
            if k == "lyric" or tick not in lyric:
                lyric[tick] = p
    raw = sorted((n for n in tnotes if 36 <= n.pitch <= 84), key=lambda n: (n.on, n.pitch))
    notes: list[Note] = []
    head = None  # index in `notes` of the note the next slide continues
    end_of: dict[int, int] = {}
    for n in raw:
        syl = lyric.get(n.on, b"")
        attrs = []
        if syl.rstrip(b"$").endswith((b"#", b"^")):
            attrs.append(("unpitched", "1"))
        if syl == b"+" and head is not None:
            attrs.append(("slide", "1"))
            end_of[head] = max(end_of[head], n.key_off)
            notes.append(note(n.on, n.key_off, 0, str(n.pitch), attrs, release=True))
            continue
        notes.append(note(n.on, n.key_off, 0, str(n.pitch), attrs, release=True))
        head = len(notes) - 1
        end_of[head] = n.key_off
    out = []
    for i, x in enumerate(notes):
        if i in end_of:  # a syllable: held to the end of its last slide
            on = raw[i].on
            x = note(on, end_of[i], 0, x.sound, list(x.attrs), release=True)
        out.append(x)
    out.sort(key=lambda x: x.time)
    return out


# ------------------------------------------------------------------------------------ #
# .sng packages and song folders
# ------------------------------------------------------------------------------------ #


class SngTruncated(ValueError):
    """The bytes end inside an `.sng` header: read more (at least `need` bytes)."""

    def __init__(self, need: int):
        super().__init__(f"SNG header needs at least {need} bytes")
        self.need = need


SNG_MAX_FILES = 4096  # a song folder; more is a corrupt or hostile header
SNG_MAX_META = 4096


def read_sng_index(data: bytes) -> dict:
    """The header of an `.sng` package, from its first bytes alone (no file data needed):
    `{"version", "mask", "meta", "files": [(name, size, offset)], "header_end", "total_size"}`.
    `total_size` is where the last file ends. Raises `SngTruncated` if `data` stops inside the
    header, so a reader can fetch the header with a range request before the whole package."""
    if len(data) >= 6 and data[:6] != b"SNGPKG":
        raise ValueError("not an SNG package")

    def need(pos: int, n: int) -> None:
        if pos + n > len(data):
            raise SngTruncated(pos + n)

    need(0, 42)
    pos = 6
    (version,) = struct.unpack_from("<I", data, pos)
    pos += 4
    mask = data[pos : pos + 16]
    pos += 16
    meta_len, meta_count = struct.unpack_from("<QQ", data, pos)
    pos += 16
    if meta_count > SNG_MAX_META:
        raise ValueError(f"SNG metadata count {meta_count} is implausible")
    meta_end = pos - 8 + meta_len  # a section's length counts its own count field
    meta: dict[str, str] = {}
    for _ in range(meta_count):
        need(pos, 4)
        (klen,) = struct.unpack_from("<i", data, pos)
        pos += 4
        need(pos, max(klen, 0) + 4)
        key = data[pos : pos + klen].decode("utf-8", "replace")
        pos += klen
        (vlen,) = struct.unpack_from("<i", data, pos)
        pos += 4
        need(pos, max(vlen, 0))
        meta[key.lower()] = data[pos : pos + vlen].decode("utf-8", "replace")
        pos += vlen
    if pos != meta_end:
        raise ValueError(f"SNG metadata length {meta_len} does not match its pairs")
    need(pos, 16)
    idx_len, file_count = struct.unpack_from("<QQ", data, pos)
    pos += 16
    if file_count > SNG_MAX_FILES:
        raise ValueError(f"SNG file count {file_count} is implausible")
    idx_end = pos - 8 + idx_len
    index = []
    for _ in range(file_count):
        need(pos, 1)
        nlen = data[pos]
        pos += 1
        need(pos, nlen + 16)
        name = data[pos : pos + nlen].decode("utf-8", "replace")
        pos += nlen
        size, offset = struct.unpack_from("<QQ", data, pos)
        pos += 16
        index.append((name, size, offset))
    if pos != idx_end:
        raise ValueError(f"SNG file index length {idx_len} does not match its entries")
    need(pos, 8)
    (data_len,) = struct.unpack_from("<Q", data, pos)
    pos += 8
    for name, size, offset in index:
        if "/" in name or "\\" in name or name in ("", ".", ".."):
            raise ValueError(f"unsafe file name in package: {name!r}")
        if offset < pos or offset + size > pos + data_len:
            raise ValueError(f"{name}: outside the package's data section")
    return {
        "version": version,
        "mask": mask,
        "meta": meta,
        "files": index,
        "header_end": pos,
        "total_size": pos + data_len,
    }


def read_sng(data: bytes) -> tuple[dict[str, str], dict[str, bytes]]:
    """(metadata, files) of an `.sng` package (the SngFileFormat by mdsitton, as Chorus
    Encore serves it): header `SNGPKG`, version, a 16-byte XOR mask, metadata pairs, a file
    index, the data length, then the files, each byte i of a file XORed with
    `mask[i % 16] ^ (i & 0xFF)`. The metadata pairs are `song.ini`'s keys (lower-cased here)."""
    head = read_sng_index(data)
    mask = head["mask"]
    key = bytes(mask[i % 16] ^ i for i in range(256))  # the mask repeats every 256 bytes
    files: dict[str, bytes] = {}
    for name, size, offset in head["files"]:
        raw = data[offset : offset + size]
        if len(raw) != size:
            raise ValueError(f"{name}: truncated")
        files[name] = _xor(raw, (key * (size // 256 + 1))[:size])
    meta = dict(head["meta"])
    meta["_sng_version"] = str(head["version"])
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
