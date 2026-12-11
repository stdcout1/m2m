"""BMS / BME / BML / PMS (Be-Music Source): keysounded charts, into `m2m.human` objects.

A BMS file is a list of measures. A data line `#mmmcc:xxyy...` puts the ids `xx`, `yy`, ...
evenly across measure `mmm` on channel `cc` (`00` is empty). A measure is 4 beats times its
length (channel 02, a decimal; 1 by default). Channels read here:

- 01 BGM: keysounds that play by themselves (several lines per measure are layers);
- 03 tempo change, the BPM in hex; 08 tempo change through `#BPMxx` (or `#EXBPMxx`);
- 09 stop through `#STOPxx`, in 192nds of a 4/4 measure (`value / 48` beats at the tempo of
  the moment), after the notes at its position;
- 11-19 player 1 and 21-29 player 2 visible notes; 51-59 and 61-69 long notes (`#LNTYPE 1`:
  a pair of ids is start and end). `#LNOBJ xx`: a visible note `xx` ends the long note begun
  by the previous note of its lane, and does not sound;
- ignored: 04/06/07 BGA, 31-49 invisible notes (they sound only when hit, so autoplay is
  silent), D1-E9 mines.

Every played note and every BGM id names a keysound file (`#WAVxx`). Ids are base 36, case
blind, unless `#BASE 62`. Lanes: BMS scratch (16 or 26) is lane 0 of its side and keys 1-7
are 11-15 and 18-19; PMS's nine buttons are 11-15 then 22-25. A PMS chart that uses only
the middle five buttons (13-15, 22-23: pop'n's five-button mode) is `pms-5k` with lanes 0-4.
A `.bms`/`.bme`/`.bml` file whose notes fit PMS's nine buttons and use a 2P key is read as
PMS (a warning says so). A note on a channel with no lane in its mode is dropped, counted in
a warning, and gives no sound. Control flow (`#RANDOM`,
`#IF`, `#ELSE`, `#ENDIF`, `#SWITCH` ...) is resolved deterministically: every random value is
1, and a warning says so.

Times are exact (`m2m.human.clock`) on the chart's own clock: 0 s is the start of measure 0,
where every BMS player starts. A keysounded chart has no audio file: `m2m.human.render`
plays the keysounds at these times, so every note's time in the render is exact.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from fractions import Fraction
from pathlib import Path

from m2m.human import Chart, Note, decimal
from m2m.human.clock import BeatClock

DIFFICULTY_NAMES = {1: "BEGINNER", 2: "NORMAL", 3: "HYPER", 4: "ANOTHER", 5: "INSANE"}
BMS_LANES = {"16": 0, "11": 1, "12": 2, "13": 3, "14": 4, "15": 5, "18": 6, "19": 7, "17": 8}
PMS_LANES = {"11": 0, "12": 1, "13": 2, "14": 3, "15": 4, "22": 5, "23": 6, "24": 7, "25": 8}


@dataclass
class Sound:
    time: Fraction
    beat: Fraction
    wav: str  # the keysound's id
    channel: str


@dataclass
class BmsSong:
    headers: dict[str, str]
    wavs: dict[str, str]  # id -> file name as written
    clock: BeatClock
    bgm: list[Sound]
    played: list[Sound]  # the sounds of played notes (each note's start)
    chart: Chart
    warnings: list[str] = field(default_factory=list)


def _resolve_control(lines: list[str], warnings: list[str]) -> list[str]:
    """Keep the lines a player would read with every random value 1."""
    out: list[str] = []
    rand_stack: list[int] = []
    # Each #IF level: (this branch active, some branch already taken)
    if_stack: list[tuple[bool, bool]] = []
    sw_stack: list[dict] = []
    seen_random = False

    def active() -> bool:
        return all(a for a, _ in if_stack) and all(s["on"] for s in sw_stack)

    for line in lines:
        u = line.upper()
        cmd = u.split()[0] if u.split() else ""
        arg = line.split()[1] if len(line.split()) > 1 else ""
        if cmd in ("#RANDOM", "#SETRANDOM", "#RONDAM"):
            seen_random = True
            rand_stack.append(1)
        elif cmd == "#ENDRANDOM":
            if rand_stack:
                rand_stack.pop()
        elif cmd == "#IF":
            val = rand_stack[-1] if rand_stack else 1
            take = arg.strip() == str(val)
            if_stack.append((take, take))
        elif cmd == "#ELSEIF":
            if if_stack:
                _, taken = if_stack[-1]
                val = rand_stack[-1] if rand_stack else 1
                take = not taken and arg.strip() == str(val)
                if_stack[-1] = (take, taken or take)
        elif cmd == "#ELSE":
            if if_stack:
                _, taken = if_stack[-1]
                if_stack[-1] = (not taken, True)
        elif cmd in ("#ENDIF", "#END"):
            if if_stack:
                if_stack.pop()
        elif cmd == "#SWITCH":
            seen_random = True
            sw_stack.append({"val": 1, "on": False, "matched": False})
        elif cmd == "#CASE" and sw_stack:
            s = sw_stack[-1]
            if not s["matched"] and arg.strip() == str(s["val"]):
                s["on"] = s["matched"] = True
        elif cmd == "#SKIP" and sw_stack:
            sw_stack[-1]["on"] = False
        elif cmd == "#DEF" and sw_stack:
            s = sw_stack[-1]
            if not s["matched"]:
                s["on"] = s["matched"] = True
        elif cmd == "#ENDSW":
            if sw_stack:
                sw_stack.pop()
        elif active():
            out.append(line)
    if seen_random:
        warnings.append("random branches resolved with every random value 1")
    return out


def _ids(data: str) -> list[str]:
    data = re.sub(r"\s", "", data)
    if len(data) % 2:
        data = data[:-1]
    return [data[i : i + 2] for i in range(0, len(data), 2)]


def parse(text: str, file: str = "") -> BmsSong:
    warnings: list[str] = []
    raw = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("#")]
    lines = _resolve_control(raw, warnings)
    headers: dict[str, str] = {}
    data: list[tuple[int, str, str]] = []  # (measure, channel, data)
    for ln in lines:
        m = re.match(r"#(\d{3})([0-9A-Za-z]{2}):(.*)$", ln)
        if m:
            data.append((int(m.group(1)), m.group(2).upper(), m.group(3).strip()))
            continue
        m = re.match(r"#([A-Za-z0-9]+)(?:[ \t:]+(.*))?$", ln)
        if m:
            headers[m.group(1).upper()] = (m.group(2) or "").strip()  # the last one wins
    base62 = headers.get("BASE", "").strip() == "62"

    def norm(i: str) -> str:
        return i if base62 else i.upper()

    wavs = {k[3:5]: v for k, v in headers.items() if k.startswith("WAV") and len(k) == 5}
    if base62:  # header keys were upper-cased; read the ids again with their case
        wavs = {}
        for ln in lines:
            m = re.match(r"#WAV([0-9A-Za-z]{2})[ \t]+(.*)$", ln, re.I)
            if m:
                wavs[m.group(1)] = m.group(2).strip()
    ext_bpm = {k[-2:]: v for k, v in headers.items() if re.fullmatch(r"(EX)?BPM[0-9A-Z]{2}", k)}
    stop_def = {k[-2:]: v for k, v in headers.items() if re.fullmatch(r"STOP[0-9A-Z]{2}", k)}

    # Measure lengths and starting beats.
    lengths: dict[int, Fraction] = {}
    last = 0
    for meas, ch, d in data:
        last = max(last, meas)
        if ch == "02":
            try:
                lengths[meas] = decimal(d)
            except (ValueError, ZeroDivisionError):
                warnings.append(f"measure {meas}: length {d!r} unreadable")
    starts = [Fraction(0)]
    for meas in range(last + 1):
        starts.append(starts[-1] + 4 * lengths.get(meas, Fraction(1)))

    def beat_of(meas: int, i: int, n: int) -> Fraction:
        return starts[meas] + 4 * lengths.get(meas, Fraction(1)) * Fraction(i, n)

    # Positions of ids per channel line.
    events: list[tuple[Fraction, str, str]] = []  # (beat, channel, id)
    for meas, ch, d in data:
        if ch == "02":
            continue
        ids = _ids(d)
        for i, x in enumerate(ids):
            if x != "00":
                events.append((beat_of(meas, i, len(ids)), ch, x if ch == "03" else norm(x)))

    bpm0 = decimal(headers.get("BPM", "130") or "130")
    bpms: list[tuple[Fraction, Fraction]] = [(Fraction(0), bpm0)]
    stops_beats: list[tuple[Fraction, Fraction]] = []
    for b, ch, x in events:
        if ch == "03":
            bpms.append((b, Fraction(int(x, 16))))
        elif ch == "08":
            if x in ext_bpm:
                bpms.append((b, decimal(ext_bpm[x])))
            else:
                warnings.append(f"#BPM{x} undefined")
        elif ch == "09":
            if x in stop_def:
                stops_beats.append((b, Fraction(int(decimal(stop_def[x])), 48)))
            else:
                warnings.append(f"#STOP{x} undefined")
    bpms = [(b, v) for b, v in bpms if v > 0] or [(Fraction(0), bpm0)]
    # A stop's length in seconds uses the tempo at its beat.
    probe = BeatClock(bpms)
    stops = [(b, length * 60 / probe.bpm_at(b)) for b, length in stops_beats]
    clock = BeatClock(bpms, stops=stops)

    pms = file.lower().endswith(".pms")
    # A .bms/.bme/.bml whose notes use only PMS's nine buttons (1P keys 1-5, 2P keys 2-5) and
    # at least one 2P key is a nine-button chart in a BMS file (OutFox Serenity's
    # "9X_Telperion.bms"): read it as PMS, not as a 14-key double-play chart.
    sides = {
        ("1" if ch[0] in "15" else "2") + ch[1]
        for _, ch, _ in events
        if ch[0] in "1256" and ch[1] in "123456789"
    }
    if not pms and sides and sides <= set(PMS_LANES) and any(c[0] == "2" for c in sides):
        pms = True
        warnings.append("BMS file with PMS's nine-button layout (1P 1-5, 2P 2-5): read as PMS")
    lnobj = norm(headers["LNOBJ"]) if headers.get("LNOBJ") else None
    if headers.get("LNTYPE", "1").strip() not in ("", "1"):
        warnings.append(f"#LNTYPE {headers['LNTYPE']} read as 1")

    def lane_of(ch: str) -> int | None:
        side, key = ch[0], ch[1]
        if side in "56":
            side = "1" if side == "5" else "2"
        if pms:
            return PMS_LANES.get(side + key)
        base = BMS_LANES.get("1" + key)
        return None if base is None else base + (9 if side == "2" else 0)

    bgm: list[Sound] = []
    played: list[Sound] = []
    notes: list[Note] = []
    open_ln: dict[str, tuple[Fraction, str]] = {}  # channel -> (beat, id)
    last_note_at: dict[int, int] = {}  # lane -> index in notes of the lane's last note
    no_lane = 0
    events.sort(key=lambda e: (e[0], e[1]))
    for b, ch, x in events:
        if ch == "01":
            bgm.append(Sound(clock.time(b), b, x, ch))
        elif ch[0] in "12" and ch[1] in "123456789":
            lane = lane_of(ch)
            if lane is None:
                no_lane += 1
                continue
            if lnobj and x == lnobj:
                k = last_note_at.get(lane)
                if k is None:
                    warnings.append(f"LNOBJ end without a start at beat {float(b):g}")
                    continue
                n = notes[k]
                notes[k] = Note(n.time, n.lane, n.beat, clock.time(b), b, "hold", n.sound)
                continue
            played.append(Sound(clock.time(b), b, x, ch))
            last_note_at[lane] = len(notes)
            notes.append(Note(clock.time(b), lane, b, sound=wavs.get(x, x)))
        elif ch[0] in "56" and ch[1] in "123456789":
            lane = lane_of(ch)
            if lane is None:
                no_lane += 1
                continue
            if ch in open_ln:
                sb, sx = open_ln.pop(ch)
                notes.append(
                    Note(clock.time(sb), lane, sb, clock.time(b), b, "hold", wavs.get(sx, sx))
                )
            else:
                open_ln[ch] = (b, x)
                played.append(Sound(clock.time(b), b, x, ch))
    for ch, (sb, sx) in open_ln.items():
        warnings.append(f"long note on {ch} at beat {float(sb):g} never ends; kept as a tap")
        notes.append(Note(clock.time(sb), lane_of(ch) or 0, sb, sound=wavs.get(sx, sx)))
    notes.sort(key=lambda n: (n.time, n.lane))
    missing = sorted({s.wav for s in bgm + played if s.wav not in wavs})
    if missing:
        warnings.append(f"{len(missing)} ids without #WAV")
    try:
        level = float(decimal(headers.get("PLAYLEVEL", "")))
    except (ValueError, ZeroDivisionError):
        level = None
    diff_num = headers.get("DIFFICULTY", "").strip()
    if no_lane:
        warnings.append(f"{no_lane} notes on channels without a lane: dropped (and silent)")
    used = {n.lane for n in notes}
    if pms and used and used <= {2, 3, 4, 5, 6}:
        # Pop'n's five-button mode uses the middle five buttons (PMS lanes 2-6): lanes 0-4.
        mode, lanes = "pms-5k", 5
        notes = [replace(n, lane=n.lane - 2) for n in notes]
    elif pms:
        mode, lanes = "pms-9k", 9
    elif any(lane >= 9 for lane in used):
        mode, lanes = "bms-14k", 18
    elif used & {6, 7}:
        mode, lanes = "bms-7k", 8
    else:
        mode, lanes = "bms-5k", 6
    chart = Chart(
        source="bms",
        mode=mode,
        difficulty=DIFFICULTY_NAMES.get(int(diff_num), diff_num)
        if diff_num.isdigit()
        else (diff_num or Path(file).stem),
        level=level,
        lanes=lanes,
        notes=notes,
        file=file,
        meta={
            "title": headers.get("TITLE", ""),
            "subtitle": headers.get("SUBTITLE", ""),
            "artist": headers.get("ARTIST", ""),
            "subartist": headers.get("SUBARTIST", ""),
            "bgm_sounds": len(bgm),
            "played_sounds": len(played),
        },
        warnings=warnings,
    )
    return BmsSong(headers, wavs, clock, bgm, played, chart, warnings)


def read(path: str | Path) -> BmsSong:
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "cp932"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("cp932", errors="replace")
    return parse(text, file=Path(path).name)
