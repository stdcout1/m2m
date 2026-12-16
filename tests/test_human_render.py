"""Track H's BMS render: Bemuse archives, keysound placement to the sample, the reader's fixes,
and one synthetic song through the set builder."""

import hashlib
import json
from fractions import Fraction as F

import numpy as np
import pytest
import soundfile as sf

from m2m.human import bms, render, sets
from m2m.human.bemusepack import BemusePack, BemusePackError, payload
from m2m.jsonio import read_json

SR = 44100


# ------------------------------------------------------------------------------------ #
# .bemuse archives
# ------------------------------------------------------------------------------------ #


def _write_pack(assets, files: dict[str, bytes], meta_bytes: bytes = b"", bad_hash=False):
    assets.mkdir(parents=True, exist_ok=True)
    body = b"".join(files.values())
    md5 = hashlib.md5(body).hexdigest()
    head = b"BEMUSEPACK" + len(meta_bytes).to_bytes(4, "little") + meta_bytes
    path = f"ogg.1.{md5[:8]}.bemuse"
    (assets / path).write_bytes(head + body)
    refs, pos = [], 0
    for name, data in files.items():
        refs.append({"name": name, "ref": [0, pos, pos + len(data)]})
        pos += len(data)
    meta = {"files": refs, "refs": [{"path": path, "hash": "0" * 32 if bad_hash else md5}]}
    (assets / "metadata.json").write_text(json.dumps(meta))


def test_bemusepack_reads_files_case_blind(tmp_path):
    _write_pack(tmp_path / "a", {"Kick.ogg": b"OggS-kick", "snare.ogg": b"OggS-sn"}, b"xyz")
    p = BemusePack(tmp_path / "a")
    assert p.read("kick.OGG") == b"OggS-kick"
    assert p.read("snare.ogg") == b"OggS-sn"
    assert p.available("SNARE.ogg") and not p.available("hat.ogg")
    assert p.names() == ["Kick.ogg", "snare.ogg"]


def test_bemusepack_refuses_bad_data(tmp_path):
    _write_pack(tmp_path / "a", {"k.ogg": b"OggS"}, bad_hash=True)
    with pytest.raises(BemusePackError):
        BemusePack(tmp_path / "a").read("k.ogg")
    with pytest.raises(BemusePackError):
        payload(b"NOTAPACK0000")
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "metadata.json").write_text(
        json.dumps({"files": [], "refs": [{"path": "../x.bemuse", "hash": ""}]})
    )
    with pytest.raises(BemusePackError):
        BemusePack(tmp_path / "b")


# ------------------------------------------------------------------------------------ #
# Synthetic keysounds and chart
# ------------------------------------------------------------------------------------ #


def click(n=400, at=10, amp=0.5, ch=1):
    """Silence, then a decaying click whose first sample above -30 dB of the peak is `at`."""
    x = np.zeros((n, ch))
    k = np.arange(n - at)
    x[at:, :] = (amp * np.exp(-k / 60.0))[:, None]
    return x


def write_wav(path, x, sr):
    sf.write(str(path), x, sr, subtype="PCM_16")


@pytest.fixture
def song_dir(tmp_path):
    d = tmp_path / "Vol 1" / "Synth Song (BMS)"
    d.mkdir(parents=True)
    write_wav(d / "kick.wav", click(at=10, amp=0.5), SR)
    write_wav(d / "Snare.wav", click(at=20, amp=0.25, ch=2), SR)  # stereo; named .ogg in charts
    write_wav(d / "bass.wav", click(n=30000, at=5, amp=0.3), SR)  # longer than a beat
    write_wav(d / "low.wav", click(n=300, at=50, amp=0.4), SR // 2)  # resampled 22050 -> 44100
    return d


CHART = """
#PLAYER 1
#TITLE Synth
#BPM 120
#PLAYLEVEL 3
#DIFFICULTY 2
#WAV01 kick.wav
#WAV02 snare.ogg
#WAV03 BASS.wav
#WAV04 low.wav
#WAV05 missing.wav
#BPM01 240
#STOP01 96
#00011:01000200
#00001:03030000
#00001:0000000004
#00016:00000005
#00053:0300000003
#00101:0700
#00108:0001
#00109:00000100
#00111:{m2}
"""
# Measure 0 at 120 BPM: beat b at b/2 s. Channel 11: id 01 at beat 0 (sample 0), id 02 at
# beat 2 (44100). BGM: id 03 at beats 0 and 1 (22050); id 04 at beat 3.2
# (round(1.6 * 44100) = 70560). Scratch (16): id 05 (missing file) at beat 3. Channel 53: long
# note of id 03 from beat 0 to 3.2 (one sound, at 0). Measure 1 (beat 4, 2 s): BGM id 07 (no
# #WAV) at beat 4; tempo 240 from beat 6 (3 s); a stop of 96/192 of a measure = 2 beats at
# 240 = 0.5 s after the notes at beat 6. `{m2}` is channel 11 in measure 1.


def chart_text(m2="00000001"):  # id 01 at beat 7: 3 s + 0.5 s stop + 0.25 s = 165375
    return CHART.replace("{m2}", m2)


def test_render_places_every_keysound_on_its_sample(song_dir, tmp_path):
    s = bms.parse(chart_text(), file="7k.bms")
    r = render.render(s, render.FolderKeysounds(song_dir), tmp_path / "cache", workers=2)
    assert r.sample_rate == SR and r.pcm.shape[1] == 2
    by = {}
    for ev in r.events:
        by.setdefault((ev.wav, ev.kind), []).append(ev)
    assert [e.sample for e in by[("01", "played")]] == [0, 165375]  # beats 0 and 7
    assert [e.sample for e in by[("02", "played")]] == [SR]
    assert [e.sample for e in by[("04", "bgm")]] == [70560]
    assert by[("07", "bgm")][0].keysound is None and by[("05", "played")][0].keysound is None
    # Same id 03: BGM at 0 and 22050, the long note's start at 0 (one sound for the long note).
    e03 = sorted(by[("03", "bgm")] + by[("03", "played")], key=lambda e: (e.sample, e.kind))
    assert [(e.sample, e.kind) for e in e03] == [(0, "bgm"), (0, "played"), (SR // 2, "bgm")]
    assert e03[0].end == 0 and e03[1].end == SR // 2 and e03[1].cut and not e03[2].cut
    # Attacks: offsets 10, 20, 5 at 44100; low.wav's 50 at 22050 is 100 at 44100.
    assert by[("01", "played")][0].attack == 10
    assert by[("02", "played")][0].attack == SR + 20
    assert by[("04", "bgm")][0].attack == 70560 + 100
    assert e03[1].attack == 5
    st = r.stats
    assert st["names_extension_fallback"] == 1  # snare.ogg -> Snare.wav (case too)
    assert st["names_case_fallback"] == 1  # BASS.wav -> bass.wav
    assert st["names_missing"] == 1 and st["events_file_missing"] == 1
    assert st["ids_undefined"] == 1 and st["keysounds_resampled"] == 1
    assert st["events_cut"] == 2  # 03 at 0 twice (one cuts the other), 03 at 0 by 03 at 22050
    assert r.gain == 1.0
    # The PCM: kick's click sample lands exactly at 0 + 10 (nothing else sounds there but bass,
    # cut to nothing at 0 by the long note's start at the same sample).
    kick = sf.read(str(song_dir / "kick.wav"), dtype="int16")[0].astype(int)
    bass = sf.read(str(song_dir / "bass.wav"), dtype="int16")[0].astype(int)
    for c in (0, 1):  # mono keysounds feed both channels
        assert np.array_equal(r.pcm[:400, c].astype(int), kick[:400] + bass[:400])
    assert s.clock.time(F(7)) == F(15, 4)


def test_empty_keysound_renders_silent(song_dir, tmp_path):
    write_wav(song_dir / "empty.wav", np.zeros((0, 1)), SR)  # decodes to no samples
    text = "#BPM 120\n#WAV01 kick.wav\n#WAV02 empty.wav\n#00011:0102\n#00001:02\n"
    r = render.render(bms.parse(text, file="e.bms"), render.FolderKeysounds(song_dir), tmp_path)
    assert r.stats["keysounds_empty"] == 1
    empty = [e for e in r.events if e.keysound == "empty.wav"]
    assert len(empty) == 2 and all(e.attack is None and e.end == e.sample for e in empty)
    assert r.pcm.shape[0] == 400  # the kick alone


def test_resampling_has_no_delay():
    for src, dst in ((22050, 44100), (48000, 44100), (44100, 48000), (32000, 44100)):
        assert abs(render.click_delay_samples(src, dst)) < 0.01


def test_attack_offset_level():
    x = np.zeros((100, 2))
    x[30, 1] = 0.02  # -30 dB of 0.632 is 0.0200
    x[40, 0] = 0.632
    k, peak = render.attack_offset(x, -30.0)
    assert k == 40 or k == 30
    x[30, 1] = 0.021
    assert render.attack_offset(x, -30.0)[0] == 30
    assert render.attack_offset(np.zeros((10, 1)))[0] is None


def test_name_key_and_resolution(song_dir):
    assert render.name_key("Sub\\Kick.WAV") == "sub/kick"
    assert render.name_key("noext") == "noext"
    ks = render.FolderKeysounds(song_dir)
    assert ks.resolve("kick.wav") == ("kick.wav", "exact")
    assert ks.resolve("KICK.wav") == ("kick.wav", "case")
    assert ks.resolve("snare.mp3") == ("Snare.wav", "extension")
    assert ks.resolve("none.wav") == (None, "missing")


# ------------------------------------------------------------------------------------ #
# Reader fixes
# ------------------------------------------------------------------------------------ #


def test_pms_layout_in_bms_file_and_five_buttons():
    nine = "#BPM 120\n#WAV01 a.wav\n#00111:01\n#00125:01\n#00152:0101\n"
    c = bms.parse(nine, file="9X.bms").chart
    assert c.mode == "pms-9k" and sorted(n.lane for n in c.notes) == [0, 1, 8]
    assert any("PMS" in w for w in c.warnings)
    dp = "#BPM 120\n#WAV01 a.wav\n#00111:01\n#00126:01\n"  # 2P scratch: double play
    assert bms.parse(dp, file="dp.bms").chart.mode == "bms-14k"
    five = "#BPM 120\n#WAV01 a.wav\n#00113:01\n#00123:01\n#00115:0001\n"
    c5 = bms.parse(five, file="5b.pms").chart
    assert c5.mode == "pms-5k" and c5.lanes == 5
    assert sorted(n.lane for n in c5.notes) == [0, 2, 4]
    stray = "#BPM 120\n#WAV01 a.wav\n#00111:01\n#00117:01\n"  # PMS has no channel 17
    cs = bms.parse(stray, file="x.pms").chart
    assert len(cs.notes) == 1 and any("without a lane" in w for w in cs.warnings)


# ------------------------------------------------------------------------------------ #
# The set builder on one synthetic song
# ------------------------------------------------------------------------------------ #


def test_build_bms_item(song_dir, tmp_path):
    # 24 more kicks in measure 2, so the one note on a missing file is under 5 % of the notes.
    text = chart_text() + "#00211:" + "01" * 24 + "\n"
    (song_dir / "a.bms").write_text(text)
    # Measure 0 is 0.2 % longer: most notes move by milliseconds, so the chart is excluded.
    shifted = text.replace("#BPM 120", "#BPM 120\n#00002:1.002")
    (song_dir / "b.bms").write_text(shifted.replace("#DIFFICULTY 2", "#DIFFICULTY 4"))
    # The same chart under another title: same mode and difficulty name as a.bms.
    (song_dir / "c.bms").write_text(text.replace("#TITLE Synth", "#TITLE Copy"))
    out = tmp_path / "tier_h_bms"
    sets.build_bms(tmp_path, None, out, tmp_path / "cache", log=lambda *a: None, workers=2)
    index = read_json(out / "index.json")
    assert len(index["items"]) == 1
    item = out / index["items"][0]["id"]
    human, case = read_json(item / "human.json"), read_json(item / "case.json")
    truth = read_json(item / "truth_render.json")
    assert [c["file"] for c in human["charts"]] == ["a.bms", "c.bms"]
    assert [c["id"] for c in human["charts"]] == ["bms.bms-5k.NORMAL", "bms.bms-5k.NORMAL #2"]
    checked = {x["file"]: x for x in case["charts_checked"]}
    assert not checked["b.bms"]["included"] and checked["b.bms"]["notes_on_render_onset"] < 0.95
    assert checked["a.bms"]["notes_on_render_onset"] == pytest.approx(28 / 29, abs=1e-6)
    assert case["convention_offset_ms"] == 0.0 and case["split"] in ("train", "heldout")
    assert truth["sample_rate"] == SR and truth["excerpt_start_sample"] == 0
    f = truth["event_fields"]
    evs = [dict(zip(f, e, strict=True)) for e in truth["events"]]
    # Every note of every chart in human.json starts a render event with its keysound.
    for hc, tc in zip(human["charts"], truth["charts"], strict=True):
        assert [n[0] for n in hc["notes"]] == [n[0] for n in tc["notes"]]
        for s, _lane, j, same in tc["notes"]:
            assert j is not None and evs[j]["sample"] == s and same
    a = next(tc for tc in truth["charts"] if tc["file"] == "a.bms")
    kick = [n for n in a["notes"] if n[0] == 0][0]
    assert evs[kick[2]]["attack_sample"] == 10
    missing = [n for n in a["notes"] if evs[n[2]]["keysound"] is None] if a["notes"] else []
    assert len(missing) == 1  # the scratch note on missing.wav: an event without a keysound


def test_add_bms_one_song_per_team_in_hash_order(song_dir, tmp_path, monkeypatch):
    import hashlib
    import shutil

    from m2m.human import build
    from m2m.jsonio import write_json

    monkeypatch.setattr(build, "splits", lambda: {"version": 2, "train": {}})
    event = tmp_path / "event"
    m2s = iter(["00000001", "00010000", "01000000", "00000100"])  # four different renders
    for team in ("Team A", "Team B"):
        for song in ("one", "two"):
            d = event / team / song
            d.mkdir(parents=True)
            for f in song_dir.iterdir():
                shutil.copy(f, d / f.name)
            (d / "a.bms").write_text(chart_text(next(m2s)) + "#00211:" + "01" * 24 + "\n")
    (event / "Team A" / "one" / "template").mkdir()  # a nested folder is part of its song
    songs = sets.event_bms_songs(event, "ev")
    keys = [s["key"] for s in songs]
    assert keys == ["ev/Team A/one", "ev/Team A/two", "ev/Team B/one", "ev/Team B/two"]
    out = tmp_path / "tier_h_bms"
    write_json(
        out / "index.json",
        {"dataset": "tier_h_bms@0.1.0", "tier": "H", "convention": {"offset_ms": 0.0}, "items": []},
    )
    excluded = {"ev/Team B/one"}

    def h(k):
        return hashlib.sha256(k.encode()).hexdigest()

    left = [k for k in keys if k not in excluded]
    first = {t: min((k for k in left if k.split("/")[1] == t), key=h) for t in ("Team A", "Team B")}
    want = sorted(first.values(), key=h)
    for limit in (1, 2):
        for p in out.iterdir():
            if p.is_dir():
                shutil.rmtree(p)
        write_json(
            out / "index.json",
            {
                "dataset": "tier_h_bms@0.1.0",
                "tier": "H",
                "convention": {"offset_ms": 0.0},
                "items": [],
            },
        )
        new = sets.add_bms(
            songs,
            out,
            tmp_path / "ks",
            "terms",
            "ev",
            limit,
            excluded,
            log=lambda *a: None,
            workers=1,
        )
        got = sorted((c["song"] for c in new.values()), key=h)
        assert got == want[:limit]
        assert all(c["split"] == "heldout" for c in new.values())
        index = read_json(out / "index.json")
        assert len(index["items"]) == limit and index["additions"][-1]["items"] == limit
        assert not any((tmp_path / "ks").iterdir())  # the keysound caches are gone


def test_add_bms_skips_a_song_without_keysounds_and_resumes(song_dir, tmp_path, monkeypatch):
    # Track F: a song none of whose keysounds decodes gives way to its team's next song (it
    # stopped the G2R2018 build), and a rerun reuses an item an interrupted build finished.
    import shutil

    from m2m.human import build
    from m2m.jsonio import write_json

    monkeypatch.setattr(build, "splits", lambda: {"version": 2, "train": {}})
    event = tmp_path / "event"
    for song, m2 in (("one", "00000001"), ("two", "00010000")):
        d = event / "Team" / song
        d.mkdir(parents=True)
        for f in song_dir.iterdir():
            shutil.copy(f, d / f.name)
        (d / "a.bms").write_text(chart_text(m2) + "#00211:" + "01" * 24 + "\n")
    songs = sets.event_bms_songs(event, "ev")
    first, second = sorted(songs, key=lambda s: sets._hash_order(s["key"]))
    for f in first["dir"].glob("*.wav"):
        f.write_bytes(b"not audio at all" * 16)
    out = tmp_path / "tier_h_bms"
    empty = {"dataset": "tier_h_bms@0.1.0", "tier": "H", "convention": {}, "items": []}
    write_json(out / "index.json", empty)

    def add():
        return sets.add_bms(
            songs, out, tmp_path / "ks", "t", "ev", 5, log=lambda *a: None, workers=1
        )

    new = add()
    assert [c["song"] for c in new.values()] == [second["key"]]
    # An interrupted build: the item is on disk, the index never got it. The rerun renders
    # nothing for it.
    write_json(out / "index.json", empty)
    real = sets.bms_song

    def no_render(d, *a, **k):
        assert d != second["dir"], "a finished item was rendered again"
        return real(d, *a, **k)

    monkeypatch.setattr(sets, "bms_song", no_render)
    again = add()
    assert {k: c["song"] for k, c in again.items()} == {k: c["song"] for k, c in new.items()}
    assert [i["song"] for i in read_json(out / "index.json")["items"]] == [second["key"]]


def test_build_bms_item_with_an_undecodable_keysound(song_dir, tmp_path):
    # A keysound file that exists but is not audio: silent, as a missing one, never a KeyError.
    (song_dir / "broken.ogg").write_bytes(b"OggS not really an ogg file" * 8)
    text = chart_text() + "#WAV06 broken.ogg\n#00101:0600\n" + "#00211:" + "01" * 24 + "\n"
    (song_dir / "a.bms").write_text(text)
    out = tmp_path / "tier_h_bms"
    sets.build_bms(tmp_path, None, out, tmp_path / "cache", log=lambda *a: None, workers=2)
    index = read_json(out / "index.json")
    item = out / index["items"][0]["id"]
    case, truth = read_json(item / "case.json"), read_json(item / "truth_render.json")
    assert case["render"]["stats"]["keysounds_undecodable"] == 1
    assert "broken.ogg" not in {k["name"] for k in truth["keysounds"]}
    f = truth["event_fields"]
    evs = [dict(zip(f, e, strict=True)) for e in truth["events"]]
    assert any(e["wav"] == "06" and e["keysound"] is None for e in evs)
