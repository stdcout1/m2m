"""Track F: split version 3 (held-out pools A and B), the second batch's readers, and the tempo
stage alone (m2m.human.build.pool_of, m2m.human.sets.assign_pools, Pipeline(until="tempo"))."""

import importlib.util
import json
import re
from pathlib import Path

import numpy as np
import pytest

from m2m import audio as audio_io
from m2m.human import build, sets
from m2m.jsonio import read_json, write_json
from m2m.pipeline import Pipeline, load_profile

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def registry_file(tmp_path, monkeypatch):
    """A version 2 registry in a temporary file, read through the real (cached) splits()."""
    path = tmp_path / "splits.json"
    monkeypatch.setattr(build, "SPLITS", path)

    def use(train: dict[str, list[str]]) -> None:
        reg = {
            "version": 2,
            "decided": "v2",
            "rule": "r",
            "v1": "v1",
            "train": {s: sorted(build.item_id(s, k) for k in ks) for s, ks in train.items()},
        }
        path.write_text(json.dumps(reg, indent=1) + "\n")
        build.splits.cache_clear()

    yield use
    build.splits.cache_clear()


def _item(out: Path, source: str, key: str) -> dict:
    iid = build.item_id(source, key)
    case = {
        "source": source,
        "song": key,
        "split": build.split_of(source, key),
        "source_pcm_sha256": f"pcm {key}",
    }
    write_json(out / iid / "case.json", case)
    return case


def _set(out: Path, source: str, keys: list[str]) -> None:
    cases = {build.item_id(source, k): _item(out, source, k) for k in keys}
    build.write_index(out, "tier_h_x@0", cases, {"convention": {}})


def test_pools_split_the_new_songs_in_hash_order(registry_file, tmp_path):
    registry_file({"sm": ["t1", "t2"]})
    out = tmp_path / "tier_h_sm"
    _set(out, "sm", ["t1", "t2", "seen1", "seen2"])
    reg = sets.start_split_v3([out], "today")
    assert reg["version"] == 3 and reg["decided"] == "v2; today"
    assert reg["train"] == {"sm": sorted(build.item_id("sm", k) for k in ("t1", "t2"))}
    assert reg["seen_once"] == {"sm": sorted(build.item_id("sm", k) for k in ("seen1", "seen2"))}
    with pytest.raises(SystemExit):
        sets.start_split_v3([out], "again")

    new = [f"new {i}" for i in range(7)]
    _set(out, "sm", ["t1", "t2", "seen1", "seen2", *new])
    got = sets.assign_pools(out, log=lambda *a: None)
    ids = sorted(build.item_id("sm", k) for k in new)
    assert got == {"A": ids[:4], "B": ids[4:]}  # hash order; A takes the odd song
    reg = build.splits()
    assert reg["pools"] == {"A": {"sm": ids[:4]}, "B": {"sm": ids[4:]}}
    for k in new:
        pool = build.pool_of("sm", k)
        assert pool in ("A", "B") and build.split_of("sm", k) == "heldout"
        assert read_json(out / build.item_id("sm", k) / "case.json")["pool"] == pool
    for k in ("t1", "t2", "seen1", "seen2"):
        assert build.pool_of("sm", k) is None
        assert "pool" not in read_json(out / build.item_id("sm", k) / "case.json")
    index = read_json(out / "index.json")
    assert index["split"]["version"] == 3
    assert {i["song"]: i.get("pool") for i in index["items"]} == {
        **{k: None for k in ("t1", "t2", "seen1", "seen2")},
        **{k: build.pool_of("sm", k) for k in new},
    }
    # Pools are made once: a later song is refused, and a repeat changes nothing.
    assert sets.assign_pools(out, log=lambda *a: None) == got
    _set(out, "sm", ["t1", "t2", "seen1", "seen2", *new, "later"])
    with pytest.raises(SystemExit):
        sets.assign_pools(out, log=lambda *a: None)


def test_a_new_item_is_built_with_its_pool(registry_file, tmp_path):
    registry_file({})
    out = tmp_path / "tier_h_bms"
    _set(out, "bms", [])
    sets.start_split_v3([out], "today")
    _set(out, "bms", ["a", "b"])
    sets.assign_pools(out, log=lambda *a: None)
    sr = 8000
    pcm = np.zeros((sr * 3, 1), dtype=np.int16)
    from m2m.human import Chart, Note

    chart = Chart("bms", "bms-7k", "x", None, 8, [Note(time=1, lane=0)])
    case = build.write_item(
        out / build.item_id("bms", "a"),
        dataset="d",
        source="bms",
        song_key="a",
        pcm=pcm,
        sample_rate=sr,
        charts=[chart],
        offset_ms=0.0,
        song_offset=None,
        terms="t",
        inputs={},
        length_s=2,
    )
    assert case["split"] == "heldout" and case["pool"] == build.pool_of("bms", "a")
    assert {build.pool_of("bms", "a"), build.pool_of("bms", "b")} == {"A", "B"}


def test_the_registry_version_3():
    reg = json.loads(build.SPLITS.read_text())
    assert reg["version"] == 3
    train = {(s, i) for s, ids in reg["train"].items() for i in ids}
    seen = {(s, i) for s, ids in reg["seen_once"].items() for i in ids}
    pools = {n: {(s, i) for s, ids in p.items() for i in ids} for n, p in reg["pools"].items()}
    assert set(pools) == {"A", "B"}
    assert not (train & seen) and not (pools["A"] & pools["B"])
    for p in pools.values():
        assert not (p & train) and not (p & seen)
    for by_source in (reg["seen_once"], *reg["pools"].values()):
        for source, ids in by_source.items():
            assert source in ("bms", "ch", "osu", "sm")
            assert ids == sorted(set(ids)) and all(re.fullmatch(r"[0-9a-f]{12}", i) for i in ids)
    # Pool A takes the first half (rounded up) of each set's new songs in hash order.
    for source in reg["pools"]["A"]:
        a, b = reg["pools"]["A"][source], reg["pools"]["B"].get(source, [])
        assert len(a) - len(b) in (0, 1) and (not b or a[-1] < b[0])


SSC = """#VERSION:0.83;
#TITLE:{title};
#MUSIC:{music};
#OFFSET:0;
#BPMS:0=120;
#NOTEDATA:;
#STEPSTYPE:dance-single;
#DIFFICULTY:Challenge;
#METER:9;
#NOTES:
1000
0100
0010
0001
;
"""
SM = """#TITLE:{title};
#MUSIC:{music};
#OFFSET:0;
#BPMS:0=120;
#NOTES:
     dance-single:
     x:
     Hard:
     5:
     0,0,0,0,0:
1000
0000
0000
0000
;
"""


def test_pack_songs_read_the_ssc_and_key_by_pack(tmp_path):
    pack = tmp_path / "raw" / "$recycle.bin"
    both = pack / ")song a"
    both.mkdir(parents=True)
    (both / "a.ssc").write_text(SSC.format(title="A", music="a.ogg"))
    (both / "a.sm").write_text(SM.format(title="A", music="a.ogg"))
    (both / "a.ogg").write_bytes(b"OggS")
    only = pack / ")song b"
    only.mkdir()
    (only / "b.ssc").write_text(SSC.format(title="B", music="b.ogg"))
    (only / "b.ogg").write_bytes(b"OggS")
    silent = pack / ")song c"  # its audio file is missing
    silent.mkdir()
    (silent / "c.ssc").write_text(SSC.format(title="C", music="c.ogg"))
    (pack / "pack.ini").write_text("[Group]\nSyncOffset=NULL\n")
    songs = sets.pack_sm_songs(tmp_path / "raw")
    assert [s["key"] for s in songs] == ["$recycle.bin/)song a", "$recycle.bin/)song b"]
    assert [s["ssc"].name for s in songs] == ["a.ssc", "b.ssc"]  # the .ssc over the .sm
    assert [len(s["charts"][0].notes) for s in songs] == [4, 4]


def test_event_songs_take_each_division_prefix(tmp_path):
    for div in ("overground", "underground"):
        song = tmp_path / div / div / "Team" / "song_ogg"
        (song / "nested").mkdir(parents=True)
        (song / "x.bme").write_text("#TITLE x\n")
        (song / "nested" / "y.bms").write_text("#TITLE y\n")
    keys = [
        s["key"]
        for div, prefix in (
            ("overground", sets.BMS_EVENT_PREFIX["h_fresh_bms2_raw"]),
            ("underground", sets.BMS_EVENT_PREFIX["h_fresh_bms3_raw"]),
        )
        for s in sets.event_bms_songs(tmp_path / div / div, prefix)
    ]
    assert keys == ["g2r2018-overground/Team/song_ogg", "g2r2018-underground/Team/song_ogg"]


def _dedupe_module():
    spec = importlib.util.spec_from_file_location(
        "fresh_dedupe", ROOT / "scripts/track_h/fresh_dedupe.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_dedupe_leaves_out_held_songs_then_copies_within_the_download():
    fd = _dedupe_module()
    held = fd.Held()
    held.add("osu", {"held title"}, ["a0"])
    fresh = [
        {"key": "e", "titles": {"held title"}, "audio": []},
        {"key": "d", "titles": {"x"}, "audio": ["a0"]},
        {"key": "a", "titles": {"same"}, "audio": ["a1"]},
        {"key": "b", "titles": {"same"}, "audio": ["a2"]},  # a's title: a copy
        {"key": "c", "titles": {"other"}, "audio": ["a1"]},  # a's audio: a copy
        {"key": "f", "titles": {""}, "audio": []},
    ]
    r = fd.check("sm", fresh, held)
    assert r["keys"] == {
        "b": "same title in this download",
        "c": "same audio file in this download",
        "d": "same audio file",
        "e": "same title",
    }
    assert r["matched_sources"] == {"osu": 2}
    # Each fresh download is held when a later one is checked, never itself or a later one.
    raws = [raw for _kind, raw in fd.FRESH_RAWS]
    assert raws.index("h_fresh_sm2_raw") < raws.index("h_fresh_bms2_raw")
    assert raws.index("h_fresh_bms2_raw") < raws.index("h_fresh_bms3_raw")
    assert all(r in sets.BMS_EVENT_PREFIX for k, r in fd.FRESH_RAWS if k == "bms")


def test_pipeline_until_tempo_stops_after_the_tempo_stage(tmp_path):
    sr = 22050
    x = np.zeros(sr * 8)
    for i in range(16):  # clicks at 120 BPM
        s = int(i * 0.5 * sr)
        x[s : s + 200] = np.hanning(200)
    pcm = (x * 20000).astype(np.int16)[:, None]
    audio = tmp_path / "clicks.flac"
    audio_io.write_flac16(audio, pcm, sr)
    pipe = Pipeline(load_profile("dsp_only"), tmp_path / "work", until="tempo")
    res = pipe.run(audio)
    assert res.chart_path is None and res.chart == {}
    stages = sorted(p.name for p in res.work_dir.iterdir())
    assert stages == ["00_audio", "10_stems", "20_tempo"]
    (tempo_dir,) = (res.work_dir / "20_tempo").iterdir()
    assert (tempo_dir / "tempo_map.json").exists()
    assert set(pipe.timings) >= {"audio", "tempo"} and "events" not in pipe.timings
    with pytest.raises(ValueError):
        Pipeline(load_profile("dsp_only"), tmp_path / "w2", until="events")
