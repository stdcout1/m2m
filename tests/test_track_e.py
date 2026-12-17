"""Track E helpers: Tier B alignment and MIDI parsing, ADTOF peak picking."""

import struct

import numpy as np

from m2m import tier_b_egmd as tb
from m2m.backends import events_adtof

SR = 44100


def _clicks(times, n, rng):
    x = rng.normal(0, 1e-4, (n, 2))
    for t in times:
        k = np.arange(400)
        x[t : t + 400, :] += (np.exp(-k / 80) * np.sin(2 * np.pi * 180 * k / SR))[:, None]
    return x


def test_estimate_offset_recovers_a_constant_shift():
    rng = np.random.default_rng(0)
    midi = np.cumsum(rng.integers(int(0.09 * SR), int(0.4 * SR), 80)) + SR
    n = int(midi[-1] + SR)
    for shift_ms in (-61.0, -3.0, 0.0, 17.5):
        shift = round(shift_ms * SR / 1000)
        r = tb.estimate_offset(_clicks(midi + shift, n, rng), SR, midi)
        assert r["reliable"]
        assert abs(r["offset_ms"] - shift_ms) < 0.1, (shift_ms, r)


def _smf(division, events):
    """Type-0 SMF from (delta, bytes) events."""
    body = b""
    for delta, data in events:
        v, out = delta, [delta & 0x7F]
        while v > 0x7F:
            v >>= 7
            out.insert(0, (v & 0x7F) | 0x80)
        body += bytes(out) + data
    body += b"\x00\xff\x2f\x00"
    return (
        b"MThd"
        + struct.pack(">IHHH", 6, 0, 1, division)
        + b"MTrk"
        + struct.pack(">I", len(body))
        + body
    )


def test_parse_midi_note_ons_and_tempo():
    data = _smf(
        480,
        [
            (0, b"\xff\x51\x03" + (500000).to_bytes(3, "big")),  # 120 BPM
            (0, b"\x99\x24\x64"),  # kick, channel 10
            (480, b"\x99\x26\x50"),  # snare one beat later
            (0, b"\x89\x24\x00"),  # note-off: ignored
            (240, b"\x99\x2a\x00"),  # velocity 0 = note-off: ignored
        ],
    )
    m = tb.parse_midi(data)
    assert m["division"] == 480
    assert [(t, p, v) for t, _c, p, v in m["notes"]] == [(0, 36, 100), (480, 38, 80)]
    assert tb.tick_to_seconds(480, m["tempos"], 480) == 0.5


def test_adtof_peak_picker_finds_separate_hits():
    act = np.zeros(300)
    for k, h in ((50, 0.9), (52, 0.5), (120, 0.6), (200, 0.1)):
        act[k] = max(act[k], h)
        act[k - 1] = max(act[k - 1], h / 2)
        act[k + 1] = max(act[k + 1], h / 3)
    peaks = events_adtof.pick_peaks(act, 0.22)
    assert peaks == [50, 120]  # 52 is 20 ms after a larger peak; 200 is under threshold
    assert 49.5 <= events_adtof._subframe(act, 50) < 50.0


# -- version 2: long notes ------------------------------------------------------------------


def _808s(starts, n, sr=SR, decay_s=0.9, f0=55.0):
    """808-like tones (sine, exponential decay), each cut by the next start (synth_808)."""
    x = np.zeros(n)
    for k, s in enumerate(starts):
        stop = starts[k + 1] if k + 1 < len(starts) else n
        t = np.arange(stop - s) / sr
        x[s:stop] += 0.5 * np.sin(2 * np.pi * f0 * t) * np.exp(-t / decay_s)
    return x


def test_sustain_gives_a_hit_the_length_of_the_808_it_starts():
    from m2m import sustain

    cfg = sustain.settings({})
    starts = [SR, SR + 30000, SR + 52000, SR + 90000]
    n = SR * 6
    band = sustain.Band(_808s(starts, n), SR, cfg)
    lengths = sustain.lengths(starts, band, n, cfg)
    want = [30000, 22000, 38000]
    for got, w in zip(lengths[:3], want, strict=True):
        assert got is not None and abs(got - w) < 0.01 * SR, (lengths, want)
    # the last one rings until it falls drop_db (20 dB) under its peak: 0.9 s * ln(10) = 2.07 s
    assert lengths[3] is not None and abs(lengths[3] - 2.07 * SR) < 0.1 * SR, lengths[3]
    # a hit with nothing starting in the bass gets no length
    assert sustain.lengths([SR // 2], band, n, cfg) == [None]


def _bass_notes(notes, n, sr=SR, release_s=0.04):
    """Tier A's bass voice: 10 harmonics at 1/k, 4 ms attack, linear release after note-off."""
    x = np.zeros(n)
    for start, dur, midi, vel in notes:
        f0 = 440.0 * 2 ** ((midi - 69) / 12)
        m = dur + int(release_s * sr)
        t = np.arange(m) / sr
        tone = sum(np.sin(2 * np.pi * k * f0 * t) / k for k in range(1, 11))
        env = np.minimum(1.0, t / 0.004)
        env[dur:] *= np.linspace(1.0, 0.0, m - dur)
        x[start : start + m] += 0.3 * vel * tone * env
    return x


def test_sustain_stops_where_a_staccato_bass_note_stops():
    """E-GMD's bass: eighth notes alternating an octave (velocity 0.8 low, 0.6 high), 0.2 s
    long, the next 20 ms later. The level never falls 10 dB between them, and the flux misses
    the quieter octave (the low note's second harmonic already sounds there), so only the
    shape change ends the kick's sound at the next note."""
    from m2m import sustain

    cfg = sustain.settings({})
    step, dur = 9587, 8628  # 138 BPM eighths, 0.196 s
    notes = [(SR + i * step, dur, *((45, 0.8) if i % 2 == 0 else (57, 0.6))) for i in range(16)]
    n = SR * 6
    band = sustain.Band(_bass_notes(notes, n), SR, cfg)
    kicks = [SR, SR + 8 * step]  # a kick every 2 beats, each on a low note
    rules: list = []
    got = sustain.lengths(kicks, band, n, cfg, rules)
    for length in got:
        assert length is not None and abs(length - step) < 0.03 * SR, (got, step)
    assert rules == ["change", "change"]
    # version 0.1.0's rules ran each over the next note, to the next loud one (a beat)
    old = sustain.settings({"change_cut": None, "next_hit_needs_onset": False, "drop_db": 10.0})
    first = sustain.lengths(kicks, sustain.Band(_bass_notes(notes, n), SR, old), n, old)[0]
    assert first is not None and first > 1.8 * step


def _tier_a_kick(n=int(0.4 * SR)):
    """Tier A's kick (m2m.synth): a sine sweeping from 155 to 45 Hz, decaying over 180 ms."""
    t = np.arange(n) / SR
    phase = 2 * np.pi * np.cumsum(45 + 110 * np.exp(-t / 0.035)) / SR
    return np.sin(phase - phase[0]) * np.exp(-t / 0.18)


def _bleed(x, at, gain=0.1):
    """A kick's bleed into the separated bass stem: the kick 20 dB down, added at `at`."""
    k = _tier_a_kick()
    x[at : at + len(k)] += gain * k[: len(x) - at]
    return x


def test_a_kick_inside_a_held_bass_note_does_not_end_it():
    """struct's trap: a 2-beat bass note with a second kick one beat in, whose bleed reaches
    the bass stem but which starts nothing there. The note goes on through it (the human's
    rule, 2026-12-10), so the first kick's length is the note's and the second gets none."""
    from m2m import sustain

    beat = round(SR * 60 / 145)
    n = SR * 4
    x = _bleed(_bass_notes([(SR, 2 * beat, 36, 0.9)], n), SR + beat)
    kicks = [SR, SR + beat]
    cfg = sustain.settings({})
    rules: list = []
    got = sustain.lengths(kicks, sustain.Band(x, SR, cfg), n, cfg, rules)
    assert got[1] is None  # no sound starts with the second kick
    # the note ends 20 dB down its 40 ms linear release (90 % of it)
    assert abs(got[0] - (2 * beat + 0.036 * SR)) < 0.015 * SR, (got, 2 * beat)
    assert rules[0] == "drop"
    # 0.2.0's start rule took the bleed's onset for a new sound, which ended the note there
    old = sustain.settings({"start_change": None})
    assert sustain.lengths(kicks, sustain.Band(x, SR, old), n, old)[0] == beat
    # with next_hit_needs_onset off, every next kick ends it
    off = sustain.settings({"next_hit_needs_onset": False})
    assert sustain.lengths(kicks, sustain.Band(x, SR, off), n, off)[0] == beat


def test_same_pitch_notes_with_no_gap_are_one_sound():
    """struct's trap chorus: 1.5 and 2 beats at one pitch with no gap, kicks at 0, 1.5 and
    2.5 beats. The tone runs on with no new attack (one sound to the ear), so the first kick's
    length covers both notes and the kicks inside it get none."""
    from m2m import sustain

    beat = round(SR * 60 / 145)
    n = SR * 4
    a, b = round(1.5 * beat), 2 * beat
    x = _bass_notes([(SR, a, 33, 0.9), (SR + a, b, 33, 0.9)], n)
    kicks = [SR, SR + a, SR + a + beat]
    for k in kicks:
        _bleed(x, k)
    cfg = sustain.settings({})
    got = sustain.lengths(kicks, sustain.Band(x, SR, cfg), n, cfg)
    assert got[1:] == [None, None], got
    assert abs(got[0] - (a + b + 0.036 * SR)) < 0.015 * SR, [g and g / beat for g in got]
    # a re-attack at the same pitch (the second note after a 60 ms gap) is a new sound
    gap = round(0.06 * SR)
    y = _bass_notes([(SR, a - gap, 33, 0.9), (SR + a, b, 33, 0.9)], n)
    got = sustain.lengths(kicks[:2], sustain.Band(y, SR, cfg), n, cfg)
    assert got[0] == a and got[1] is not None, got  # the second kick ends the first sound


def _kick(sample, cls="kick", stem="drums", source="events.adtof_mix", **kw):
    e = {"sample": sample, "raw_sample": sample, "stem": stem, "class": cls, "strength": 0.8}
    e.update(confidence=0.8, timing_confidence=1.0, timing_source="stem", source=source, **kw)
    return e


def _808_stem(tmp_path):
    """synth_808's 808s (the pitch sweep from 2.5x the note) on a bass stem: (path, starts,
    num_samples). Starts 0.6, 0.6 and 0.9 s apart (beats 0, 1, 2 and 3.5 at 100 BPM)."""
    from m2m import audio as audio_io
    from m2m import synth_808

    case = synth_808.CASES[0]  # sine_150: decay 0.9 s
    rng = np.random.default_rng(0)
    starts = [SR, SR + 26460, SR + 52920, SR + 92610]
    pitches = [29, 29, 31, 29]
    n = SR * 5
    x = np.zeros(n)
    for k, (s, p) in enumerate(zip(starts, pitches, strict=True)):
        stop = starts[k + 1] if k + 1 < len(starts) else n
        x[s:stop] += 0.5 * synth_808.sound_808(p, stop - s, case, rng)
    path = tmp_path / "bass.flac"
    audio_io.write_flac16(path, np.stack([x, x], axis=1), SR)
    return path, starts, n


def test_bass_events_put_each_808_on_the_bass_stem_at_its_own_attack(tmp_path):
    """Each kick that starts an 808 gives a bass note at the stem's attack (within the 808
    set's calibration), with the 808's length and pitch; a Basic Pitch note 30 ms late merges
    into it (its pitch kept); a kick 12 ms off the stem's attack gives none; and the option is
    off by default."""
    from m2m import sustain

    path, starts, n = _808_stem(tmp_path)
    late = round(0.012 * SR)
    events = [
        _kick(starts[0]),
        _kick(starts[1]),
        _kick(starts[2] + late),  # the drum stem's time 12 ms after the 808's attack
        _kick(starts[3]),
        _kick(starts[1] + round(0.03 * SR), "note", "bass", "events.bp_attack", pitch_midi=41),
    ]
    events[-1].update(confidence=0.3, strength=0.4)
    cfg = sustain.settings({"bass_events": True})
    merged: dict = {}
    stats = sustain.apply(events, {"bass": path}, n, SR, cfg, merged)
    bs = stats["bass_events"]
    assert bs["bias_status"] == "measured"
    assert bs["n"] == 3 and bs["not_at_hit"] == 1 and bs["merged"] == 1, bs
    notes = sorted((e for e in events if e["stem"] == "bass"), key=lambda e: e["sample"])
    assert len(notes) == 3  # the Basic Pitch note was merged, not kept beside
    for e, s in zip(notes, [starts[0], starts[1], starts[3]], strict=True):
        assert abs(e["sample"] - s) <= 0.002 * SR, (e["sample"] - s) / SR * 1000
        assert e["class"] == "note" and e["timing_source"] == "stem"
    assert abs(notes[0]["duration_samples"] - (starts[1] - starts[0])) < 0.01 * SR
    assert notes[0]["pitch_midi"] == 29 and notes[2]["pitch_midi"] == 29
    assert notes[0]["source"] == sustain.BASS_MODEL_ID
    # merged: this time and length, Basic Pitch's pitch and strength, the larger confidence
    m = notes[1]
    assert m["source"] == "events.bp_attack+lattice.bass808" and m["pitch_midi"] == 41
    assert m["confidence"] == 0.8 and m["strength"] == 0.4
    assert notes[0]["strength"] == 0.8  # unmerged: the hit's
    # an attack start carries bp_attack's timing confidence for that rule, a flux peak its prominence
    paths = bs["paths"]
    tconfs = sorted(e["timing_confidence"] for e in notes)
    assert tconfs.count(sustain.ATTACK_TIMING_CONFIDENCE) == paths.get("attack", 0), (paths, tconfs)
    assert merged == {m["source"]: ["events.bp_attack", sustain.BASS_MODEL_ID]}
    # off by default: lengths only
    plain = [_kick(s) for s in starts]
    sustain.apply(plain, {"bass": path}, n, SR, sustain.settings({}))
    assert all(e["stem"] == "drums" for e in plain) and plain[0]["duration_samples"]


def test_the_lattice_puts_bass_events_in_the_split_only_layer(tmp_path):
    """Step 4 of m2m.lattice: the bass-stem 808 notes are split-only. The other events (ids,
    lengths, beats) are the ones bass_events off gives; the notes join the split-only layer,
    merge with its Basic Pitch note there and continue the ids."""
    from fractions import Fraction as F

    from m2m import lattice
    from m2m.audio import CanonicalAudio

    path, starts, n = _808_stem(tmp_path)
    beat = 26460
    tm_doc = {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [0, 0, 1], "sample": SR},
            {"beat": [8, 0, 1], "sample": SR + 8 * beat},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
    }
    audio = CanonicalAudio(None, np.zeros((n, 1), dtype=np.int16), SR)
    kicks = [_kick(s, source="events.a") for s in starts]
    bp = _kick(starts[1] + round(0.03 * SR), "note", "bass", "events.bp_attack", pitch_midi=41)
    cands = [*kicks, {**bp, "split_only": True}]
    for c in cands:
        c.pop("raw_sample"), c.pop("timing_source")
    stems = {"bass": path}

    def build(bass_events: bool):
        sus = {"classes": ["kick"], "stem": "bass", "bass_events": bass_events}
        cfg = lattice.settings({"refine_classes": [], "sustain": sus})
        return lattice.build_layers(audio, tm_doc, [dict(c) for c in cands], stems, cfg)

    off, off_split, _ = build(False)
    on, on_split, stats = build(True)
    assert on == off  # the hits' layer: as without bass events
    ends = [e["sample"] + e["duration_samples"] for e in on]
    assert np.allclose(ends, [*starts[1:], n], atol=0.005 * SR), ends  # each to the next 808
    assert len(off_split) == 1 and len(on_split) == 4  # 4 notes; the BP note merged into one
    assert [e["id"] for e in on_split] == [f"e{len(on) + j:05d}" for j in range(4)]
    assert all(e["stem"] == "bass" and e["class"] == "note" for e in on_split)
    assert [F(*e["beat"][1:]) + e["beat"][0] for e in on_split] == [0, 1, 2, F(7, 2)]
    m = on_split[1]
    assert m["source"] == "events.bp_attack+lattice.bass808" and m["pitch_midi"] == 41
    assert stats["merged_models"] == {m["source"]: ["events.bp_attack", "lattice.bass808"]}
    assert stats["sustain"]["bass_events"]["n"] == 4


def test_no_length_or_end_beat_past_the_audio():
    """A length stops at the audio's last sample, and so does its end_beat (track G found 103
    ends past the audio on Slakh and the 808 set): a length past it is cut there, and an end
    that fits but whose nearest grid position lies past it takes the one below. Ends inside
    the audio keep the nearest grid position."""
    from fractions import Fraction as F

    from m2m import lattice
    from m2m.audio import CanonicalAudio
    from m2m.timebase import TempoMap

    beat = 22050  # 120 BPM
    tm_doc = {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [0, 0, 1], "sample": SR},
            {"beat": [16, 0, 1], "sample": SR + 16 * beat},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
    }
    tm = TempoMap(tm_doc["anchors"])
    last = tm.grid_sample(F(41, 4)) - 50  # 50 samples before a quarter-beat grid position
    n = last + 1
    audio = CanonicalAudio(None, np.zeros((n, 1), dtype=np.int16), SR)
    at = [tm.grid_sample(F(b)) for b in (2, 6, 8)]
    cands = [
        _kick(at[0], duration_samples=beat),  # inside: end at beat 3
        _kick(at[1], duration_samples=10 * beat),  # past the end: cut at the last sample
        _kick(at[2], "note", "bass", "events.bp_attack", duration_samples=last - 10 - at[2]),
    ]
    for c in cands:
        c.pop("raw_sample"), c.pop("timing_source")
    events, _ = lattice.build(audio, tm_doc, cands, {}, lattice.settings({"refine_classes": []}))
    ends = {
        e["sample"]: (e["duration_samples"], F(e["end_beat"][0]) + F(*e["end_beat"][1:]))
        for e in events
    }
    assert ends[at[0]] == (beat, F(3))
    assert ends[at[1]] == (last - at[1], F(10))  # the grid position below the last sample
    # the end fits (10 samples before the last), its nearest grid position (41/4) does not
    assert ends[at[2]] == (last - 10 - at[2], F(10))
    assert all(e["sample"] + e["duration_samples"] <= last for e in events)
    assert all(tm.grid_sample(end) <= last for _d, end in ends.values())
    # without the audio's length (truth builders), the nearest grid position as before
    sn = lattice.Snapper(tm_doc, SR, lattice.settings(None))
    assert sn.end_beat(F(8), last - 10, 1) == F(41, 4)


def test_a_bass_event_runs_through_a_kick_that_starts_no_sound(tmp_path):
    """struct's trap: a 2-beat bass note with a second kick one beat in. The bass note is the
    stem's sound, which goes on: it ends 20 dB down the release, as the kick's own length does
    (with next_hit_needs_onset off, the kick's length stops at the next kick)."""
    from m2m import audio as audio_io
    from m2m import sustain

    beat = round(SR * 60 / 145)
    n = SR * 4
    x = _bass_notes([(SR, 2 * beat, 36, 0.9)], n)
    path = tmp_path / "bass.flac"
    audio_io.write_flac16(path, np.stack([x, x], axis=1), SR)
    events = [_kick(SR), _kick(SR + beat)]
    stats = sustain.apply(events, {"bass": path}, n, SR, sustain.settings({"bass_events": True}))
    assert stats["bass_events"]["n"] == 1, stats
    (note,) = [e for e in events if e["stem"] == "bass"]
    assert abs(note["sample"] - SR) <= 0.002 * SR and note["pitch_midi"] == 36
    end = note["sample"] + note["duration_samples"]
    assert abs(end - (SR + 2 * beat + 0.036 * SR)) < 0.015 * SR, (end - SR) / beat
    assert abs(events[0]["duration_samples"] - (2 * beat + 0.036 * SR)) < 0.015 * SR
    assert "duration_samples" not in events[1]
    events = [_kick(SR), _kick(SR + beat)]
    cfg = sustain.settings({"bass_events": True, "next_hit_needs_onset": False})
    sustain.apply(events, {"bass": path}, n, SR, cfg)
    assert events[0]["duration_samples"] == beat
    (note,) = [e for e in events if e["stem"] == "bass"]
    assert abs(note["sample"] + note["duration_samples"] - end) < 0.002 * SR


def test_a_kick_takes_a_length_only_from_an_808_it_is_one_sound_with(tmp_path):
    """m2m.sustain 0.4.0, step 4. An 808 that is the kick (the drum stem holds no kick) keeps
    its length; a bass guitar's note under a real kick does not (RWC_P037 at 7.51 s); a sine
    808 layered under a real kick keeps it by the sub-bass test (the 808 set's layered_130)."""
    from m2m import audio as audio_io
    from m2m import sustain, synth_808

    n = SR * 4
    beat = round(SR * 60 / 120)
    kick = np.zeros(n)
    kick[SR : SR + int(0.4 * SR)] = 0.8 * _tier_a_kick()
    rng = np.random.default_rng(0)
    sine808 = np.zeros(n)
    sine808[SR : SR + 2 * beat] = 0.5 * synth_808.sound_808(29, 2 * beat, synth_808.CASES[0], rng)
    guitar = _bass_notes([(SR, 2 * beat, 40, 0.9)], n)
    silent = np.zeros(n)

    def run(drums, bass):
        paths = {}
        for name, x in (("drums", drums), ("bass", bass)):
            paths[name] = tmp_path / f"{name}.flac"
            audio_io.write_flac16(paths[name], np.stack([x, x], axis=1), SR)
        events = [_kick(SR)]
        stats = sustain.apply(events, paths, n, SR, sustain.settings({}))
        return events[0].get("duration_samples"), stats["one_sound"]

    length, verdicts = run(silent, sine808)
    assert length and verdicts == {"drum": 1, "sub": 0, "not_one_sound": 0}
    length, verdicts = run(kick, guitar)
    assert length is None and verdicts["not_one_sound"] == 1
    length, verdicts = run(kick, sine808)
    assert length and verdicts["sub"] == 1
    # off: 0.3.0, every sound the kick starts gives it a length
    events = [_kick(SR)]
    paths = {"drums": tmp_path / "drums.flac", "bass": tmp_path / "bass.flac"}
    audio_io.write_flac16(paths["bass"], np.stack([guitar, guitar], axis=1), SR)
    sustain.apply(events, paths, n, SR, sustain.settings({"one_sound": False}))
    assert events[0]["duration_samples"]


def test_lattice_sustain_is_off_by_default_and_validated():
    import pytest

    from m2m import lattice

    assert lattice.settings(None)["sustain"] is None
    s = lattice.settings({"sustain": {"classes": ["kick"]}})["sustain"]
    assert s["stem"] == "bass" and s["drop_db"] == 20.0 and s["change_cut"] == 0.15
    with pytest.raises(ValueError):
        lattice.settings({"sustain": {"no_such_key": 1}})


def test_voice_segments_split_at_pitch_moves_and_fill_short_gaps():
    from m2m.backends.events_sustain import SustainVoice

    b = SustainVoice()
    hop_s = b.params["pyin_hop"] / b.params["pyin_sr"]
    f0 = np.array(
        [220.0] * 40 + [0.0] * 3 + [220.0] * 20 + [330.0] * 30 + [0.0] * 20 + [440.0] * 10
    )
    voiced = f0 > 0
    segs = b.segments(f0, voiced, hop_s)
    # one held A3 across the 3-frame gap (35 ms), then E4, then A4
    assert [round(p) for _a, _b, p in segs] == [57, 64, 69]
    assert segs[0][0] == 0 and abs(segs[0][1] - 63) <= 2
    assert abs(segs[1][0] - 63) <= 2 and segs[1][1] == 93


def test_attack_tells_a_slow_rise_from_a_struck_one():
    from m2m.backends.events_sustain import COMMON, attack

    hop_ms = 5.0

    def frames(ms):
        return max(1, round(ms / hop_ms))

    struck = np.concatenate([np.full(50, -60.0), np.full(100, 0.0)])
    rise, valley, _audible = attack(struck, 60, COMMON, frames)
    assert rise * hop_ms < 20 and valley == 49
    ramp = 20 * np.log10(np.clip(np.arange(1, 101) / 70.0, 1e-3, 1.0))  # 350 ms linear attack
    slow = np.concatenate([np.full(50, -60.0), ramp, np.zeros(50)])
    peak = 50 + 69
    rise, valley, audible = attack(slow, peak, COMMON, frames)
    assert rise * hop_ms > COMMON["soft_rise_ms"]
    # audible attack: within 6 dB of the peak, i.e. half the final amplitude, 175 ms in
    assert abs((audible - 50) * hop_ms - 175) <= 10


def test_m2m_backends_lists_and_checks_lattice_bass808(tmp_path, monkeypatch, capsys):
    """Invariant 5 tooling: `m2m backends` lists lattice.bass808 (no stage backend) with its
    licence and measured bias, and `--check` fails when its calibration is stale or missing,
    naming the script that measures it."""
    import json
    import shutil

    from m2m import cli, sustain
    from m2m.paths import calibration_dir

    cal = tmp_path / "calibration"
    # contents only: an installed package's calibration is read-only (the Nix store)
    shutil.copytree(calibration_dir(), cal, copy_function=shutil.copyfile)
    cal.chmod(0o755)
    monkeypatch.setenv("M2M_CALIBRATION", str(cal))
    rec = json.loads((cal / "lattice.bass808.json").read_text())

    assert cli.main(["backends"]) == 0
    row = next(r for r in capsys.readouterr().out.splitlines() if r.startswith("lattice.bass808"))
    assert sustain.BASS_VERSION in row and sustain.BASS_INFO.license_class in row
    assert f"bias {rec['bias_ms']:+.3f} ms (measured" in row
    assert f"attack-start path {rec['paths']['attack']['bias_ms']:+.3f} ms" in row
    # dsp_only needs no backend environment: the check is the calibration's alone
    assert cli.main(["backends", "--check", "--profile", "dsp_only"]) == 0
    capsys.readouterr()

    (cal / "lattice.bass808.json").write_text(json.dumps({**rec, "version": "0.0.0"}))
    assert cli.main(["backends", "--check", "--profile", "dsp_only"]) == 1
    err = capsys.readouterr().err
    assert "lattice.bass808: timing bias stale" in err and "calibrate_bass808.py" in err
    assert err.count("timing bias") == 1  # the registered backends stay calibrated

    (cal / "lattice.bass808.json").unlink()
    assert cli.main(["backends", "--check", "--profile", "dsp_only"]) == 1
    assert "lattice.bass808: timing bias missing" in capsys.readouterr().err


def _ring_stem(parts, n, seed=0, case=None):
    """A drum stem from (sample, piece, choke sample or None) parts, m2m.synth_ring's sounds
    (the decays of `case`, by default its first case); returns (mono signal, {(sample, piece):
    true end})."""
    from m2m import synth, synth_ring

    case = case or synth_ring.CASES[0]
    rng = np.random.default_rng(seed)
    x = np.zeros(n)
    ends = {}
    for s, piece, choke in parts:
        if piece == "closed_hh":
            note = synth.Note(0, "drums", "hihat", 0.5)
            k = synth.render_sound(note, 0, rng) * 0.5 * synth.GAINS["hihat"]
            x[s : s + len(k)] += k[: n - s]
            continue
        env = synth_ring.envelope(piece, n - s, case)
        if choke is not None:
            c = choke - s
            env[c:] *= np.exp(-np.arange(n - s - c) / SR / synth_ring.CHOKE_TAU_S)
        ends[(s, piece)] = synth_ring.true_end(env, s, None, n)[0]
        x[s:] += synth_ring.carrier(piece, n - s, rng) * env * synth_ring.GAIN[piece]
    return x, ends


def test_ring_lengths_end_at_the_fade_a_choke_or_the_next_hit():
    """m2m.ring: a crash alone ends 20 dB under its peak, a choked one at the choke; an open
    hi-hat ends at the next hi-hat hit; a closed hi-hat, alone or under the crash, gets no
    length, and so does a hi-hat struck with a crash (the cymbal's ring is not its own)."""
    from m2m import ring

    n = SR * 8
    crash, choked, hat_open, hat_next = SR // 2, 4 * SR, int(6.4 * SR), int(6.8 * SR)
    parts = [
        (crash, "crash", None),
        (crash, "closed_hh", None),  # struck with the crash
        (crash + SR // 2, "closed_hh", None),  # under its ring
        (choked, "crash", choked + SR // 2),
        (hat_open, "open_hh", hat_next),
        (hat_next, "closed_hh", None),
    ]
    x, ends = _ring_stem(parts, n)
    hits = [(crash, "cymbal"), (crash, "hihat"), (crash + SR // 2, "hihat"), (choked, "cymbal")]
    hits += [(hat_open, "hihat"), (hat_next, "hihat")]
    cfg = ring.settings({"crash": None})  # every cymbal hit rings (0.2): the end rules alone
    got = ring.lengths(hits, x, SR, n, cfg)
    (l0, r0), (l1, _), (l2, _), (l3, r3), (l4, r4), (l5, _) = got
    assert r0 == "fade" and abs(crash + l0 - ends[(crash, "crash")]) < 0.06 * SR, (l0, r0)
    assert r3 in ("fade", "choke") and abs(choked + l3 - ends[(choked, "crash")]) < 0.05 * SR
    assert r4 == "next_hit" and l4 == hat_next - hat_open
    assert l1 is None and l2 is None and l5 is None, got
    # a hi-hat ring shorter than the hi-hat's minimum (300 ms) is a closed hi-hat's
    short = ring.lengths([(hat_open, "hihat"), (hat_open + SR // 5, "hihat")], x, SR, n, cfg)
    assert short[0] == (None, None) and ring.min_ms(cfg, "hihat") == 300.0
    assert ring.settings({})["classes"] == ["cymbal"]  # the hi-hat is opt-in
    # by pieces (the truth's): the same here; a ride tap does not end a crash's ring
    tap = crash + SR // 4
    y, _ = _ring_stem([(crash, "crash", None), (tap, "crash", None)], n)
    one = ring.lengths([(crash, "cymbal"), (tap, "cymbal")], y, SR, n, cfg)
    two = ring.lengths([(crash, "cymbal"), (tap, "cymbal")], y, SR, n, cfg, None, ["crash", "ride"])
    assert one[0] == (tap - crash, "next_hit") and two[0][1] == "fade"


def test_ring_names_a_crash_a_ridden_crash_and_a_ride_pattern():
    """m2m.ring 0.3 (the human: "Crashes only"): a crash struck with a kick and let ring keeps
    its length; 0.2 gave every hit of a pattern a length. 0.4 (the human: "Long notes, ride
    stays") names every cymbal hit. A ride pattern, a tap every 0.3 s with a kick on each, of
    m2m.synth_ring's ride (0.2.0: it falls 10 to 20 dB in 100 ms, as real rides do): every hit a
    ride, a tap. The same pattern of synth_ring 0.1.0's ride, which falls under 5 dB in 100 ms
    as a crash does: a crash ridden, each hit a crash ringing to the next (0.3 named all but the
    last taps: no room, not alone)."""
    import dataclasses

    from m2m import ring, synth_ring

    n = SR * 8
    crash = SR // 2
    rides = [int(3.0 * SR) + k * int(0.3 * SR) for k in range(12)]
    hits = [(crash, "cymbal")] + [(r, "cymbal") for r in rides]
    kicks = [crash] + rides
    real_ride = synth_ring.CASES[0]
    ridden = dataclasses.replace(real_ride, ride_ping=0.4)  # 0.1.0's ride: a crash's fall
    for case in (real_ride, ridden):
        parts = [(crash, "crash", None)] + [(r, "ride", None) for r in rides]
        x, ends = _ring_stem(parts, n, case=case)
        info: dict = {}
        got = ring.lengths(hits, x, SR, n, ring.settings({}), None, None, kicks, info)
        assert got[0][1] == "fade" and abs(crash + got[0][0] - ends[(crash, "crash")]) < 0.06 * SR
        cues = info["crash"]
        assert cues[0]["votes"] >= 3 and cues[0]["kind"] == "crash"
        assert all(cues[i]["votes"] < 3 for i in range(1, len(hits) - 1))
        if case is real_ride:  # a ride pattern: rides, taps
            assert all(cues[i]["kind"] == "ride" for i in range(1, len(hits))), cues
            assert all(g == (None, None) for g in got[1:]), got
            old = ring.lengths(hits, x, SR, n, ring.settings({"crash": None}))
            assert sum(g[0] is not None for g in old[1:]) >= 6  # 0.2: the ride pattern held
        else:  # ridden: crashes, each to the next
            assert all(cues[i]["kind"] == "crash" for i in range(1, len(hits)))
            assert got[1:-1] == [(int(0.3 * SR), "next_hit")] * (len(hits) - 2), got
            votes_only = {"crash": {"sustain_db": None}}  # 0.3's names
            old = ring.lengths(hits, x, SR, n, ring.settings(votes_only), None, None, kicks)
            assert all(g == (None, None) for g in old[1:-1])
    import pytest

    with pytest.raises(ValueError):
        ring.settings({"crash": {"no_such_cue": 1}})
    assert ring.settings({"crash": {"min_votes": 2}})["crash"]["room_ms"] == 400.0


def test_ring_031_ends_a_crash_struck_again_where_the_band_stops_falling_or_at_the_cap():
    """m2m.ring 0.3.1: 0.3.0's crash rings could run for tens of seconds (a crash ridden on
    eighths, or a hi-hat pattern or bleed holding the band up so the 20 dB fade never came).
    A crash under steady bleed 15 dB down ends where the band stops falling, before its true
    end; the cap ends what nothing else does. A crash struck again on eighths: 0.3.1 ended the
    ring at the first re-strike that sustains and rises 1 to 8 dB (the first here rises 12 dB,
    like another piece); 0.4 names that re-strike a crash, so it ends the ring there too, and
    with one vote (no kick, no room, not alone) it is a tap."""
    import pytest

    from m2m import ring

    n = SR * 8
    crash = SR // 2
    old = {"plateau": None, "max_ms": None, "crash": None}  # 0.3.0's end rules
    x, ends = _ring_stem([(crash, "crash", None)], n)
    true_len = ends[(crash, "crash")] - crash
    cfg = ring.settings({"crash": None})
    lv = ring.BandLevel(x, SR, tuple(cfg["bands_hz"]["cymbal"]), cfg)
    f = crash // lv.hop
    peak = float(lv.level[f : f + lv.frames(cfg["attack_ms"]) + 1].max())
    noise = np.random.default_rng(3).standard_normal(n)
    nlevel = float(ring.BandLevel(noise, SR, (4000.0, 16000.0), cfg).level.mean())
    y = x.copy()
    y[SR:] += noise[SR:] * 10 ** ((peak - 15.0 - nlevel) / 20.0)  # bleed from 1 s, 15 dB down
    hit = [(crash, "cymbal")]
    assert ring.lengths(hit, y, SR, n, ring.settings(old))[0][1] == "audio_end"
    ((length, rule),) = ring.lengths(hit, y, SR, n, cfg)
    assert rule == "plateau" and 0.2 * SR < length < true_len, (length, true_len)
    capped = ring.lengths(hit, y, SR, n, ring.settings({**old, "max_ms": 2000.0}))
    assert capped == [(2 * SR, "cap")]
    assert ring.settings({})["max_ms"] == 4000.0

    re = [crash + int(0.45 * SR) + k * int(0.24 * SR) for k in range(10)]
    z, _ = _ring_stem([(crash, "crash", None)] + [(r, "crash", None) for r in re], n)
    hits = [(crash, "cymbal")] + [(r, "cymbal") for r in re]
    votes2 = {"crash": {"min_votes": 2}}  # the synthetic crash decays too fast for 3 votes
    info: dict = {}
    got = ring.lengths(hits, z, SR, n, ring.settings(votes2), None, None, [crash], info)
    assert got[0] == (re[1] - crash, "next_hit") and info["crash"][1]["rise_db"] > 8.0
    kinds = [info["crash"][i]["kind"] for i in range(len(hits))]
    assert kinds[1] == "ride" and kinds[2] == "crash"  # 12 dB over the ring: another piece
    # struck again on eighths it has one vote (its decay): a crash, and a tap (hold_votes)
    assert info["crash"][2]["votes"] == 1 and got[2] == (None, None)
    # name_votes 2: a crash by sustain alone that would not hold is named a ride
    info2: dict = {}
    nv = ring.settings({"crash": {"min_votes": 2, "name_votes": 2}})
    ring.lengths(hits, z, SR, n, nv, None, None, [crash], info2)
    assert info2["crash"][2]["kind"] == "ride" and info2["crash"][0]["kind"] == "crash"
    assert all(c["kind"] == "ride" for c in info2["crash"].values() if c["votes"] < 2)
    v031 = {"crash": {"min_votes": 2, "sustain_db": None, "restrike_db": 5.0}}
    got = ring.lengths(hits, z, SR, n, ring.settings(v031), None, None, [crash])
    assert got[0] == (re[1] - crash, "next_hit")  # 0.3.1: the re-strike ended it ...
    assert all(g == (None, None) for g in got[1:-1])  # ... and was a tap
    before = ring.lengths(
        hits,
        z,
        SR,
        n,
        ring.settings({**old, "crash": {"min_votes": 2, "sustain_db": None}}),
        None,
        None,
        [crash],
    )
    assert before[0][0] > 2 * SR  # 0.3.0: the crash rang over every re-strike
    c = ring.settings({"crash": {"restrike_db": 5.0}})["crash"]
    assert ring.settings({})["crash"]["restrike_db"] is None  # off since 0.4.0
    assert ring.restrike({"decay_db": 1.0, "rise_db": 4.0}, c)  # stays 3 dB over: struck again
    assert not ring.restrike({"decay_db": 3.0, "rise_db": 4.0}, c)  # back to the ring: a ride
    assert not ring.restrike({"decay_db": 1.0, "rise_db": 12.0}, c)  # a louder, other piece
    assert not ring.restrike({"decay_db": 9.0, "rise_db": 4.0}, c)  # dies away
    # the crash cues do not depend on the end rules: room is measured with 0.3.0's ends
    cues = []
    for st in ({}, {"plateau": None, "max_ms": None}):
        info = {}
        ring.lengths(hit, y, SR, n, ring.settings(st), None, None, [crash], info)
        cues.append(info["crash"][0])
    assert cues[0] == cues[1] and cues[0]["room_ms"] > 4000.0
    with pytest.raises(ValueError):
        ring.settings({"plateau": {"no_such": 1}})


def test_lattice_names_each_cymbal_hit_for_the_ride_lane(tmp_path):
    """m2m.ring 0.4 through the lattice: every cymbal event is named crash or ride in the
    lattice stats (ring -> cymbal -> {event id: name}), where m2m.split reads them, and in
    each cymbal event's `cymbal` field (spec/FORMAT.md). The crash holds, the rides
    under it stay taps."""
    import dataclasses
    import json

    from m2m import audio as audio_io
    from m2m import lattice, ring, split, synth_ring
    from m2m.audio import CanonicalAudio

    n = SR * 6
    crash = SR
    rides = [crash + int(0.25 * SR) * k for k in range(2, 13)]  # let ring 0.5 s: room
    case = dataclasses.replace(synth_ring.CASES[0], ride_tau_s=0.15)
    x, _ = _ring_stem([(crash, "crash", None)] + [(r, "ride", None) for r in rides], n, case=case)
    path = tmp_path / "drums.flac"
    audio_io.write_flac16(path, np.stack([x, x], axis=1) * 0.5, SR)
    beat = int(0.5 * SR)
    tm_doc = {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [0, 0, 1], "sample": 0},
            {"beat": [10, 0, 1], "sample": 10 * beat},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
    }
    audio = CanonicalAudio(None, np.zeros((n, 1), dtype=np.int16), SR)
    cands = [_kick(crash)] + [_kick(s, "cymbal") for s in [crash] + rides]
    for c in cands:
        c.pop("raw_sample"), c.pop("timing_source")
    cfg = lattice.settings({"refine_classes": [], "ring": {}})
    events, _split, stats = lattice.build_layers(audio, tm_doc, cands, {"drums": path}, cfg)
    cy = [e for e in events if e["class"] == "cymbal"]
    names = stats["ring"][ring.LABEL_KEY]
    assert set(names) == {e["id"] for e in cy}
    assert [names[e["id"]] for e in cy] == ["crash"] + ["ride"] * len(rides)
    assert cy[0].get("duration_samples", 0) > 0.5 * SR
    assert not any("duration_samples" in e for e in cy[1:])
    assert all(e[ring.LABEL_KEY] == names[e["id"]] for e in cy)  # the event field, too
    assert not any(ring.LABEL_KEY in e for e in events if e["class"] != "cymbal")
    assert stats["ring"]["crash"]["n_crash"] == 1 and stats["ring"]["crash"]["n_ride"] == 11
    work = tmp_path / "work"
    (work / "35_lattice").mkdir(parents=True)
    (work / "35_lattice" / "lattice.json").write_text(json.dumps(stats))
    assert split.LABELS_KEY == ring.LABEL_KEY and split.cymbal_labels(work) == names
    kinds = [split.drum_piece(e) for e in split.with_cymbal_kinds(events, names)]
    assert kinds.count("ride") == len(rides) and kinds.count("cymbal") == 1


def test_lattice_ring_is_off_by_default_and_validated():
    import pytest

    from m2m import lattice

    assert lattice.settings(None)["ring"] is None
    s = lattice.settings({"ring": {"classes": ["cymbal"]}})["ring"]
    assert s["fade_db"] == 20.0 and s["bands_hz"]["cymbal"] == [4000.0, 16000.0]
    with pytest.raises(ValueError):
        lattice.settings({"ring": {"no_such_key": 1}})
    with pytest.raises(ValueError):
        lattice.settings({"ring": {"classes": ["tom"]}})  # no band for toms


def test_synth_ring_true_end_is_the_20_db_point_or_the_next_hit():
    from m2m import synth_ring

    n = 3 * SR
    case = synth_ring.CASES[0]
    env = synth_ring.envelope("crash", n, case)
    end, rule = synth_ring.true_end(env, 0, None, n)
    k = int(np.argmax(env))
    assert rule == "fade" and env[end] <= 0.1 * env[k] < env[end - 1]
    assert synth_ring.true_end(env, 0, SR // 2, n) == (SR // 2, "next_hit")


def test_tier_a_ring_names_its_cymbals_and_its_ride_falls_as_a_real_one(tmp_path):
    """m2m.synth_ring 0.2.0: the ride falls 10 to 20 dB in the 100 ms after its peak (0.1.0's
    fell under 5 dB, as a crash does, so m2m.ring named its hits crashes), and the truth names
    every cymbal hit (the `cymbal` field) by the piece that rang it. generate_case validates the
    truth (strict) before it writes it."""
    import json

    from m2m import synth_ring

    case = synth_ring.CASES[2]  # fast_160: ride quarters, crashes, open hi-hats; the shortest
    n = int(0.5 * SR)
    for piece, lo, hi in (("ride", 10.0, 20.0), ("crash", 0.0, 6.0)):
        env = synth_ring.envelope(piece, n, case)
        k = int(np.argmax(env))
        fall = 20 * np.log10(env[k] / env[k + int(0.1 * SR)])
        assert lo <= fall <= hi, (piece, fall)
    info = synth_ring.generate_case(case, tmp_path)
    truth = json.loads((tmp_path / case.id / "truth.chart.json").read_text())
    events = truth["events"]
    cy = [e for e in events if e["stem"] == "drums" and e["class"] == "cymbal"]
    named = sorted((e["sample"], e["cymbal"]) for e in cy)
    rung = sorted((g["sample"], g["piece"]) for g in info["rings"] if g["class"] == "cymbal")
    assert named == rung and {p for _s, p in named} == {"crash", "ride"}
    assert not any("cymbal" in e for e in events if e["class"] != "cymbal")
    assert info["generator_version"] == "0.2.0"


def _track_e_script(name: str):
    """A module of scripts/track_e (the analysis scripts are no package)."""
    import importlib.util
    import sys
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "scripts" / "track_e" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"track_e_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_clone_hero_cymbal_colours_and_pads():
    """Version 6: a Clone Hero drum chart follows Rock Band's colours (blue a ride on a steady
    pulse, green crashes on accents), and its cymbal pads become the ring bench's truth names."""
    conv = _track_e_script("ch_convention")
    sr = 1000

    def note(t, lane, cymbal=True, **flags):
        attrs = {**({"cymbal": "1"} if cymbal else {}), **flags}
        return [t, lane, "tap", None, "0", "0", attrs or None]

    ride = [note(i * 500, 3) for i in range(16)]
    crash = [note(i * 4000, 4) for i in range(4)]
    v = conv.verdict({"notes": ride + crash}, sr)
    assert (v["verdict"], v["reason"]) == ("follows", "blue pulse, green accents")
    assert v["blue_steady"] == 1.0 and v["green_accent"] == 1.0
    assert conv.verdict({"notes": crash}, sr)["reason"] == "no ride charted"
    ridden = conv.verdict({"notes": ride + [note(i * 500, 4) for i in range(16)]}, sr)
    assert (ridden["verdict"], ridden["reason"]) == ("dropped", "green not on accents")
    sparse_blue = conv.verdict({"notes": [note(i * 3000, 3) for i in range(8)] + crash}, sr)
    assert sparse_blue["reason"] == "blue not on a steady pulse"
    toms = [note(i * 4000, 4, cymbal=False) for i in range(4)]
    five = [note(i * 4000 + 7, 4, five_lane="1") for i in range(4)]
    assert conv.verdict({"notes": toms + five}, sr)["verdict"] == "no_crash"

    ch = _track_e_script("ring_bench_ch")
    hits, truth = ch.chart_truth(
        {"notes": [note(0, 4), note(0, 3), note(0, 2), note(0, 0, cymbal=False), note(500, 3)]}
    )
    # a crash and a ride at one time are one cymbal hit, named crash; a kick is no pad
    assert hits == [(0, "cymbal"), (0, "hihat"), (500, "cymbal")]
    assert [truth[k][2] for k in hits] == ["crash1", "hihat_closed", "ride"]
    assert all(truth[k][:2] == (None, None) for k in hits)  # no ends: the charts time nothing
