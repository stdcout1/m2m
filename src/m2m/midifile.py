"""A standard MIDI file reader for rendering: every note with its channel's state (track B).

`m2m.tier_b_slakh_split.parse_midi` pairs notes and reads tempos, which is all a Slakh stem
needs (its audio exists). To *render* a MIDI file, each note also needs what its channel was set
to when it sounded: program and bank, volume and expression, pan, and the sustain pedal, which
can hold a note past its key release. Channel state is shared by every track that writes to the
channel, so all tracks are merged into one time line first.

Ordering at one tick: program changes and controllers before notes (a file that sets an
instrument at the tick of its first note means that instrument); notes keep their order within
their track (so a note-off and a re-strike at one tick stay paired as written).

Drums: channel 10 (index 9) is the General MIDI percussion channel; a bank select MSB of 120
(GM2) or 127 (XG) makes any channel a percussion channel too. A percussion channel's program
picks the drum kit (bank 128 in a SoundFont).

Times stay in ticks; m2m.tier_b_slakh_split.TickClock turns them into exact seconds.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

DRUM_CHANNEL = 9
DRUM_BANKS = {120, 127}


@dataclass(frozen=True)
class Note:
    on: int  # tick of the note-on
    off: int  # tick the sound is released (key release, or later under the sustain pedal)
    key_off: int  # tick of the key release
    pitch: int
    velocity: int
    channel: int
    track: int
    program: int  # 0-127 at the note-on (the kit number on a percussion channel)
    bank: int  # bank select MSB at the note-on
    drum: bool
    volume: float  # CC7/127 * CC11/127 at the note-on
    pan: int  # CC10 at the note-on (64 is the centre)


@dataclass
class MidiSong:
    fmt: int
    division: int
    tempos: list[tuple[int, int]]  # (tick, microseconds per quarter note)
    sigs: list[tuple[int, int, int]]  # (tick, numerator, denominator power of two)
    notes: list[Note]
    track_names: dict[int, str]
    last_tick: int
    pitch_bends: int = 0  # pitch-bend messages ignored by the renderer (counted)
    warnings: list[str] = field(default_factory=list)


def _vlq(data: bytes, i: int) -> tuple[int, int]:
    v = 0
    for _ in range(4):
        b = data[i]
        i += 1
        v = (v << 7) | (b & 0x7F)
        if not b & 0x80:
            return v, i
    raise ValueError("variable-length quantity longer than 4 bytes")


def _read_events(data: bytes) -> tuple[int, int, int, list[tuple], dict[int, str]]:
    """(format, division, number of tracks, raw events, track names).

    A raw event is (tick, order, track, seq, kind, channel, a, b) with kind one of
    "on", "off", "prog", "cc", "bend", "tempo", "sig"."""
    if data[:4] != b"MThd":
        raise ValueError("not a MIDI file")
    hlen = struct.unpack(">I", data[4:8])[0]
    fmt, ntrk, division = struct.unpack(">HHH", data[8:14])
    if division & 0x8000:
        raise ValueError("SMPTE time division is not supported")
    if division == 0:
        raise ValueError("zero ticks per quarter note")
    i = 8 + hlen
    events: list[tuple] = []
    names: dict[int, str] = {}
    seq = 0
    for k in range(ntrk):
        if i + 8 > len(data):
            break  # a truncated file: keep the tracks read so far
        if data[i : i + 4] != b"MTrk":
            raise ValueError("bad track chunk")
        tlen = struct.unpack(">I", data[i + 4 : i + 8])[0]
        j, end = i + 8, min(len(data), i + 8 + tlen)
        tick, status = 0, 0
        try:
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
                        events.append((tick, 0, k, seq, "tempo", 0, int.from_bytes(body, "big"), 0))
                    elif mtype == 0x58 and n >= 2:
                        events.append((tick, 0, k, seq, "sig", 0, body[0], body[1]))
                    elif mtype == 0x03 and k not in names:
                        names[k] = body.decode("latin-1", "replace").strip()
                    elif mtype == 0x2F:
                        break
                    seq += 1
                    continue
                if b in (0xF0, 0xF7):
                    n, j = _vlq(data, j + 1)
                    j += n
                    continue
                if b & 0x80:
                    status = b
                    j += 1
                elif not status:
                    raise ValueError("running status before any status byte")
                kind, ch = status & 0xF0, status & 0x0F
                nbytes = 1 if kind in (0xC0, 0xD0) else 2
                args = data[j : j + nbytes]
                j += nbytes
                if len(args) < nbytes:
                    break
                if kind == 0x90 and args[1] > 0:
                    events.append((tick, 1, k, seq, "on", ch, args[0], args[1]))
                elif kind in (0x80, 0x90):
                    events.append((tick, 1, k, seq, "off", ch, args[0], 0))
                elif kind == 0xC0:
                    events.append((tick, 0, k, seq, "prog", ch, args[0], 0))
                elif kind == 0xB0:
                    events.append((tick, 0, k, seq, "cc", ch, args[0], args[1]))
                elif kind == 0xE0:
                    events.append((tick, 0, k, seq, "bend", ch, args[0] | (args[1] << 7), 0))
                seq += 1
        except IndexError:
            pass  # a track cut short: keep its events so far
        i = i + 8 + tlen
    events.sort(key=lambda e: (e[0], e[1], e[2], e[3]))
    return fmt, division, ntrk, events, names


def parse(data: bytes, per_track: bool = False) -> MidiSong:
    """Every note of a standard MIDI file with its channel's state (module docstring).

    `per_track`: pair a note-off only with a note of its own track (open notes keyed by
    track, channel and pitch). For files whose tracks are separate parts on one channel, not
    one performance: Clone Hero's `notes.mid` puts every part on channel 0, and its HARM1
    repeats PART VOCALS note for note (track H, docs/tracks/H/instrument.md). The default,
    channel-wide pairing, is what one synth playing the file does (track B's renders)."""
    fmt, division, _ntrk, events, names = _read_events(data)
    program = [0] * 16
    bank = [0] * 16
    volume = [100] * 16
    expression = [127] * 16
    pan = [64] * 16
    pedal = [False] * 16
    # Open notes per (channel, pitch): FIFO of [on, velocity, track, program, bank, drum, vol,
    # pan, pitch]
    sounding: dict[tuple, list[list]] = {}  # (channel, pitch), or (track, channel, pitch)
    held: dict[int, list[tuple[list, int]]] = {}  # channel -> notes released under the pedal
    notes: list[Note] = []
    tempos: list[tuple[int, int]] = []
    sigs: list[tuple[int, int, int]] = []
    bends, last_tick = 0, 0

    def finish(rec: list, key_off: int, off: int, ch: int, pitch: int) -> None:
        on, vel, trk, prog, bnk, drum, vol, pn, _pitch = rec
        notes.append(
            Note(
                on,
                max(off, on + 1),
                max(key_off, on + 1),
                pitch,
                vel,
                ch,
                trk,
                prog,
                bnk,
                drum,
                vol,
                pn,
            )
        )

    for tick, _o, trk, _s, kind, ch, a, b in events:
        last_tick = max(last_tick, tick)
        if kind == "tempo":
            if a > 0:
                tempos.append((tick, a))
        elif kind == "sig":
            sigs.append((tick, a, b))
        elif kind == "prog":
            program[ch] = a
        elif kind == "bend":
            bends += 1
        elif kind == "cc":
            if a == 0:
                bank[ch] = b
            elif a == 7:
                volume[ch] = b
            elif a == 11:
                expression[ch] = b
            elif a == 10:
                pan[ch] = b
            elif a == 64:
                down = b >= 64
                if pedal[ch] and not down:
                    for rec, key_off in held.pop(ch, []):
                        finish(rec, key_off, tick, ch, rec_pitch(rec))
                pedal[ch] = down
            elif a == 121:  # reset all controllers
                volume[ch], expression[ch], pan[ch] = 100, 127, 64
                if pedal[ch]:
                    for rec, key_off in held.pop(ch, []):
                        finish(rec, key_off, tick, ch, rec_pitch(rec))
                pedal[ch] = False
        elif kind == "on":
            key = (trk, ch, a) if per_track else (ch, a)
            # A re-strike of a key still held by the pedal ends the held note now.
            if ch in held:
                keep = []
                for rec, key_off in held[ch]:
                    if rec_pitch(rec) == a:
                        finish(rec, key_off, tick, ch, a)
                    else:
                        keep.append((rec, key_off))
                held[ch] = keep
            stack = sounding.setdefault(key, [])
            if stack:  # re-struck before its note-off: the old note ends here
                finish(stack.pop(0), tick, tick, ch, a)
            drum = ch == DRUM_CHANNEL or bank[ch] in DRUM_BANKS
            vol = (volume[ch] / 127.0) * (expression[ch] / 127.0)
            stack.append([tick, b, trk, program[ch], bank[ch], drum, vol, pan[ch], a])
        elif kind == "off":
            stack = sounding.get((trk, ch, a) if per_track else (ch, a))
            if stack:
                rec = stack.pop(0)
                if pedal[ch] and not rec[5]:
                    held.setdefault(ch, []).append((rec, tick))
                else:
                    finish(rec, tick, tick, ch, a)
    end = last_tick
    for key, stack in sounding.items():
        ch, pitch = key[-2], key[-1]
        for rec in stack:
            finish(rec, end, end, ch, pitch)
    for ch, recs in held.items():
        for rec, key_off in recs:
            finish(rec, key_off, end, ch, rec_pitch(rec))
    notes.sort(key=lambda n: (n.on, n.track, n.channel, n.pitch, n.off))
    return MidiSong(
        fmt=fmt,
        division=division,
        tempos=tempos,
        sigs=sigs,
        notes=notes,
        track_names=names,
        last_tick=last_tick,
        pitch_bends=bends,
    )


def rec_pitch(rec: list) -> int:
    return int(rec[8])
