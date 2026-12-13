"""StepMania simfiles: `.sm` and `.ssc` (StepMania 5, OutFox), into `m2m.human.Chart`s.

Timing. `#OFFSET` is the time of beat 0 *negated*: beat 0 sounds at `-OFFSET` seconds of the
audio file (StepMania's own convention, so a positive offset puts beat 0 before the audio
starts). `#BPMS` are `beat=bpm` pairs, `#STOPS` `beat=seconds` (the stop follows the notes
at its beat), `#DELAYS` (.ssc) `beat=seconds` (before the notes at its beat), `#WARPS`
(.ssc) `beat=length`: notes inside a warp are not judged and are dropped, as are notes in a
`#FAKES` span (.ssc, `beat=length`). A `.ssc` chart may
carry its own timing tags after `#NOTEDATA` ("split timing"); each tag it lacks comes from
the song. Packs synced for In The Groove machines sit about 9 ms from "null" sync; that is a
convention offset the builder measures, not something this reader assumes.

MP3 audio (docs/DECISIONS.md, 2026-12-13; docs/tracks/H.md, H13). A chart is timed against the
audio as StepMania decodes it, and StepMania 5's MP3 reader (`RageSoundReader_MP3`) does not
start where stage 0's ffmpeg does: it never trims LAME's encoder delay, and it decodes a CBR
"Info" header frame as one frame of silence (a VBR "Xing" frame it skips). ffmpeg trims the
delay and drops either header frame. So `read` moves every time of a chart over an MP3 earlier
by StepMania's lead, from the file alone (`stepmania_mp3_lead`): ffmpeg's start trim, plus one
frame where ffmpeg drops an Info header frame. No song is fitted; other audio is untouched.

Notes. Measures are separated by `,`; a measure of n rows puts row i at beat
`4 * measure + 4 * i / n`. Per column: `1` tap, `2` hold head, `4` roll head, `3` the tail
of the column's open hold or roll, `L` lift (kept, kind `lift`), `M` mine and `F` fake
(dropped), `K` keysound only (dropped). StepMania 5's per-note extras (`{...}`, `[...]`)
are stripped. OutFox writes some tails as two characters, `D` and a letter (`DL`, a tail
released as a lift): `D` takes the next character, and the pair ends the column's hold. A
hold whose tail is missing is kept as a tap, with a warning.
"""

from __future__ import annotations

import json
import re
import subprocess
from fractions import Fraction
from pathlib import Path

from m2m.human import Chart, Note, decimal
from m2m.human.clock import BeatClock

TIMING_TAGS = ("OFFSET", "BPMS", "STOPS", "DELAYS", "WARPS", "FAKES")


def _tags(text: str) -> list[tuple[str, str]]:
    """(tag, value) in file order. Values may span lines; `//` comments are removed."""
    text = re.sub(r"//[^\n]*", "", text)
    out = []
    for m in re.finditer(
        r"#([A-Za-z0-9_]+)\s*:(.*?)(?:;|(?=\n\s*#[A-Za-z0-9_]+\s*:)|\Z)", text, re.S
    ):
        out.append((m.group(1).upper(), m.group(2).strip()))
    return out


def _pairs(value: str) -> list[tuple[Fraction, Fraction]]:
    out = []
    for item in value.replace("\n", "").split(","):
        item = item.strip()
        if not item:
            continue
        b, _, v = item.partition("=")
        out.append((decimal(b), decimal(v)))
    return out


def _clock(timing: dict[str, str], lead: Fraction = Fraction(0)) -> BeatClock:
    return BeatClock(
        bpms=_pairs(timing.get("BPMS", "")),
        origin=-decimal(timing.get("OFFSET", "0") or "0") - lead,
        stops=[(b, s) for b, s in _pairs(timing.get("STOPS", "")) if s != 0],
        delays=[(b, s) for b, s in _pairs(timing.get("DELAYS", "")) if s != 0],
        warps=[(b, w) for b, w in _pairs(timing.get("WARPS", "")) if w > 0],
    )


def _row_tokens(row: str) -> list[str]:
    return re.findall(r"D.|.", row)


def _notes(
    data: str, clock: BeatClock, warnings: list[str], fakes: list[tuple[Fraction, Fraction]] = ()
) -> tuple[list[Note], int]:
    data = re.sub(r"\{[^}]*\}|\[[^\]]*\]", "", data)
    measures = data.split(",")
    width = 0
    rows_at: list[tuple[Fraction, str]] = []
    for m, block in enumerate(measures):
        rows = [r.strip() for r in block.strip().splitlines() if r.strip()]
        for i, row in enumerate(rows):
            width = max(width, len(_row_tokens(row)))
            rows_at.append((Fraction(4 * m) + Fraction(4 * i, len(rows)), row))
    open_heads: dict[int, tuple[Fraction, str]] = {}
    unjudged: set[int] = set()  # columns whose dropped head still has its tail to come
    notes: list[Note] = []
    dropped_warp = 0
    orphan_tails = 0

    def skipped(beat: Fraction) -> bool:
        return clock.in_warp(beat) or any(fb <= beat < fb + fl for fb, fl in fakes)

    for beat, row in rows_at:
        for col, ch in enumerate(_row_tokens(row)):
            if ch in "0MFK":
                continue
            if ch.startswith("D"):
                ch = "3"
            if ch in "124L":
                if col in open_heads:
                    hb, hk = open_heads.pop(col)
                    warnings.append(
                        f"hold at beat {float(hb):g} col {col} has no tail; kept as a tap"
                    )
                    notes.append(Note(clock.time(hb), col, hb, kind="tap"))
                unjudged.discard(col)
                if skipped(beat):
                    dropped_warp += 1
                    if ch in "24":
                        unjudged.add(col)
                    continue
                if ch == "1":
                    notes.append(Note(clock.time(beat), col, beat))
                elif ch == "L":
                    notes.append(Note(clock.time(beat), col, beat, kind="lift"))
                else:
                    open_heads[col] = (beat, "hold" if ch == "2" else "roll")
            elif ch == "3":
                if col in unjudged:
                    unjudged.discard(col)
                    continue
                if col not in open_heads:
                    orphan_tails += 1  # the tail of a fake hold (OutFox writes them)
                    continue
                hb, hk = open_heads.pop(col)
                notes.append(Note(clock.time(hb), col, hb, clock.time(beat), beat, kind=hk))
            else:
                warnings.append(f"unknown note character {ch!r} at beat {float(beat):g}")
    for col, (hb, _) in open_heads.items():
        warnings.append(f"hold at beat {float(hb):g} col {col} never ends; kept as a tap")
        notes.append(Note(clock.time(hb), col, hb))
    if orphan_tails:
        warnings.append(f"{orphan_tails} tails without a head ignored")
    if dropped_warp:
        warnings.append(f"{dropped_warp} notes inside warps or fakes dropped")
    notes.sort(key=lambda n: (n.time, n.lane))
    return notes, width


def parse(text: str, file: str = "", mp3_leads: dict[str, dict] | None = None) -> list[Chart]:
    """The charts of one simfile's text. `mp3_leads` (music file name -> `stepmania_mp3_lead`)
    moves the charts over those files earlier by StepMania's lead; `read` fills it."""
    tags = _tags(text)
    song: dict[str, str] = {}
    charts: list[Chart] = []
    ssc = any(t == "NOTEDATA" for t, _ in tags)
    blocks: list[dict[str, str]] = []
    cur: dict[str, str] | None = None
    for tag, value in tags:
        if ssc:
            if tag == "NOTEDATA":
                cur = {}
                blocks.append(cur)
            elif cur is None:
                song.setdefault(tag, value)
            else:
                cur[tag] = value
        elif tag == "NOTES":
            parts = value.split(":")
            if len(parts) < 6:
                continue
            blocks.append(
                {
                    "STEPSTYPE": parts[0].strip(),
                    "DESCRIPTION": parts[1].strip(),
                    "DIFFICULTY": parts[2].strip(),
                    "METER": parts[3].strip(),
                    "NOTES": ":".join(parts[5:]),
                }
            )
        else:
            song.setdefault(tag, value)
    meta = {k.lower(): song.get(k, "") for k in ("TITLE", "SUBTITLE", "ARTIST", "CREDIT")}
    audio = [song["MUSIC"]] if song.get("MUSIC") else []
    for b in blocks:
        warnings: list[str] = []
        timing = {k: b.get(k, song.get(k, "")) for k in TIMING_TAGS}
        lead = (mp3_leads or {}).get(b.get("MUSIC") or song.get("MUSIC", ""))
        try:
            clock = _clock(timing, Fraction(lead["samples"], lead["rate"]) if lead else Fraction(0))
        except (ValueError, ZeroDivisionError) as e:
            charts.append(
                Chart(
                    "sm",
                    b.get("STEPSTYPE", "?"),
                    b.get("DIFFICULTY", "?"),
                    None,
                    0,
                    [],
                    file=file,
                    audio=audio,
                    meta=meta,
                    warnings=[f"timing unusable: {e}"],
                )
            )
            continue
        fakes = [(fb, fl) for fb, fl in _pairs(timing.get("FAKES", "")) if fl > 0]
        notes, width = _notes(b.get("NOTES", ""), clock, warnings, fakes)
        try:
            level = float(b.get("METER", "") or "nan")
        except ValueError:
            level = None
        desc = b.get("DESCRIPTION", "") or b.get("CHARTNAME", "")
        diff = b.get("DIFFICULTY", "") or "Edit"
        charts.append(
            Chart(
                source="sm",
                mode=b.get("STEPSTYPE", "") or "unknown",
                difficulty=diff if diff != "Edit" or not desc else f"Edit:{desc}",
                level=level if level == level else None,
                lanes=width,
                notes=notes,
                file=file,
                audio=[b["MUSIC"]] if b.get("MUSIC") else audio,
                meta={
                    **meta,
                    "credit": b.get("CREDIT", meta["credit"]),
                    "description": desc,
                    "split_timing": sorted(k for k in TIMING_TAGS if k in b),
                    **({"stepmania_mp3_lead": lead} if lead else {}),
                },
                warnings=warnings,
            )
        )
    return charts


def read(path: str | Path) -> list[Chart]:
    """The charts of a simfile, timed against the audio as stage 0 decodes it: a chart over an
    MP3 beside the simfile is moved by StepMania's lead (module docstring)."""
    path = Path(path)
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    charts = parse(text, file=path.name)
    leads = {}
    for name in sorted({c.audio[0] for c in charts if c.audio}):
        f = path.parent / name
        if f.suffix.lower() == ".mp3" and f.is_file():
            lead = stepmania_mp3_lead(f)
            if lead and lead["samples"]:
                leads[name] = lead
    return parse(text, file=path.name, mp3_leads=leads) if leads else charts


def _mp3_first_frame(b: bytes) -> tuple[int, int, str | None] | None:
    """(byte offset, samples per frame, "Xing" / "Info" / None) of the first MPEG layer III
    frame after the ID3v2 tags. The tag sits after the side information, as ffmpeg's
    `xing_offtbl` and StepMania's ancillary pointer find it."""
    i = 0
    while b[i : i + 3] == b"ID3" and len(b) >= i + 10:
        size = (b[i + 6] & 127) << 21 | (b[i + 7] & 127) << 14 | (b[i + 8] & 127) << 7
        i += 10 + (size | (b[i + 9] & 127)) + (10 if b[i + 5] & 0x10 else 0)
    while i < len(b) - 4:
        if b[i] == 0xFF and b[i + 1] & 0xE0 == 0xE0:
            version, layer = (b[i + 1] >> 3) & 3, (b[i + 1] >> 1) & 3  # 3: MPEG 1; 1: layer III
            bitrate, rate = b[i + 2] >> 4, (b[i + 2] >> 2) & 3
            if version != 1 and layer == 1 and bitrate not in (0, 15) and rate != 3:
                mono = b[i + 3] >> 6 == 3
                side = (17 if mono else 32) if version == 3 else (9 if mono else 17)
                tag = b[i + 4 + side : i + 8 + side]
                kind = tag.decode("ascii") if tag in (b"Xing", b"Info") else None
                return i, 1152 if version == 3 else 576, kind
        i += 1
    return None


def stepmania_mp3_lead(path: Path) -> dict | None:
    """How many samples StepMania 5 decodes an MP3 ahead of stage 0's ffmpeg, from the file:
    ffmpeg's start trim (LAME's encoder delay plus the decoder's 529, which StepMania keeps),
    plus one frame where the first frame is a CBR "Info" header that ffmpeg drops (StepMania
    decodes it as silence). A Xing frame StepMania skips as ffmpeg does. None: no MP3 frame."""
    from m2m import stage0

    first = _mp3_first_frame(Path(path).read_bytes())
    if first is None:
        return None
    pos, per_frame, header = first
    cmd = [
        stage0.ffprobe_bin(), "-v", "error", "-select_streams", "a:0", "-read_intervals",
        "%+#1", "-show_entries", "stream=start_pts,time_base,sample_rate:packet=pos", "-of",
        "json", str(path),
    ]  # fmt: skip
    probe = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    st = probe["streams"][0]
    rate = int(st["sample_rate"])
    pts = st.get("start_pts")
    trim = Fraction(int(pts)) * Fraction(st["time_base"]) * rate if pts not in (None, "N/A") else 0
    if Fraction(trim).denominator != 1:
        raise ValueError(f"{path}: ffmpeg's start trim is not a whole sample ({trim})")
    dropped = int(probe["packets"][0]["pos"]) > pos
    info = header == "Info" and dropped
    return {
        "samples": int(trim) + (per_frame if info else 0),
        "rate": rate,
        "ffmpeg_start_trim": int(trim),
        "header_frame": header,
        "header_dropped_by_ffmpeg": dropped,
        "info_frame_added": per_frame if info else 0,
    }
