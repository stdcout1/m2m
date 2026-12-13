"""Track H's split, version 2 (m2m.human.build.split_of, src/m2m/human/splits.json; H12)."""

import argparse
import importlib.util
import json
import re
from pathlib import Path

import pytest

from m2m.human import build, sets
from m2m.jsonio import read_json, write_json

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def registry(monkeypatch):
    def use(train: dict[str, list[str]]):
        reg = {
            "version": 2,
            "train": {s: [build.item_id(s, k) for k in ks] for s, ks in train.items()},
        }
        monkeypatch.setattr(build, "splits", lambda: reg)

    return use


def test_listed_songs_are_train_and_new_songs_held_out(registry):
    registry({"sm": ["old a", "old b"]})
    assert build.split_of("sm", "old a") == "train"
    assert build.split_of("sm", "old b") == "train"
    assert build.split_of("sm", "new c") == "heldout"
    assert build.split_of("ch", "old a") == "heldout"  # per source


def test_convention_songs_are_frozen(registry):
    keys = [f"song {i}" for i in range(40)]
    registry({"sm": keys})
    v1_train = [k for k in keys if build.split_v1("sm", k) == "train"]
    assert 0 < len(v1_train) < len(keys)
    # A later song never joins the convention's songs, whatever its version 1 hash says.
    later = [f"later {i}" for i in range(20)]
    assert any(build.split_v1("sm", k) == "train" for k in later)
    assert build.convention_keys("sm", keys + later) == v1_train


def _fake_set(out: Path, source: str, keys: list[str], split: str) -> None:
    items = []
    for k in keys:
        iid = build.item_id(source, k)
        write_json(
            out / iid / "case.json",
            {"source": source, "song": k, "split": split, "source_pcm_sha256": f"pcm {k}"},
        )
        items.append({"id": iid, "case": iid, "split": split, "song": k})
    write_json(
        out / "index.json", {"dataset": "tier_h_x@0", "tier": "H", "convention": {}, "items": items}
    )


def test_resplit_moves_old_held_out_songs_to_train(registry, tmp_path):
    registry({"sm": ["a", "b"]})
    out = tmp_path / "tier_h_sm"
    _fake_set(out, "sm", ["a", "b", "c"], "heldout")
    moved = sets.resplit(out, log=lambda *a: None)
    assert moved == {"heldout -> train": 2}
    index = read_json(out / "index.json")
    assert {it["song"]: it["split"] for it in index["items"]} == {
        "a": "train",
        "b": "train",
        "c": "heldout",
    }
    assert read_json(out / build.item_id("sm", "a") / "case.json")["split"] == "train"
    assert index["split"]["version"] == 2


def test_added_items_keep_the_set(registry, tmp_path):
    registry({"sm": ["a"]})
    out = tmp_path / "tier_h_sm"
    _fake_set(out, "sm", ["a"], "train")
    index = read_json(out / "index.json")
    assert sets._known_pcm(out, index) == {"pcm a": build.item_id("sm", "a")}
    nid = build.item_id("sm", "n")
    new = {nid: {"source": "sm", "song": "n", "split": build.split_of("sm", "n")}}
    write_json(out / nid / "case.json", new[nid])
    sets._add_to_index(out, index, new, {"raw": "r", "items": 1})
    got = read_json(out / "index.json")
    assert {it["song"]: it["split"] for it in got["items"]} == {"a": "train", "n": "heldout"}
    assert got["additions"] == [{"raw": "r", "items": 1}] and got["convention"] == {}


def test_the_registry():
    reg = json.loads(build.SPLITS.read_text())
    assert reg["version"] == 2
    for source, ids in reg["train"].items():
        assert source in ("bms", "ch", "osu", "sm")
        assert ids == sorted(set(ids)) and all(re.fullmatch(r"[0-9a-f]{12}", i) for i in ids)


def test_chorus_seed_leaves_out_earlier_songs_and_artists(tmp_path):
    spec = importlib.util.spec_from_file_location("chorus", ROOT / "scripts/track_h/chorus.py")
    chorus = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(chorus)
    old = tmp_path / "old"
    (old / "search").mkdir(parents=True)
    (old / "search" / "rock.json").write_text("{}")
    (old / "probes.json").write_text("{}")
    song = {"md5": "1" * 32, "artist": "Band (Live)", "title": "Song"}
    (old / "manifest.json").write_text(json.dumps({"songs": [song]}))
    cands = [
        song,
        {"md5": "2" * 32, "artist": "band", "title": "Other"},  # same artist
        {"md5": "3" * 32, "artist": "Else", "title": "Third"},
    ]
    (old / "candidates.json").write_text(json.dumps(cands))
    chorus.RAW = tmp_path / "new"
    chorus.cmd_seed(argparse.Namespace(from_="old"))
    kept = json.loads((tmp_path / "new" / "candidates.json").read_text())
    assert [r["md5"] for r in kept] == ["3" * 32]
    assert (tmp_path / "new" / "search" / "rock.json").exists()
    with pytest.raises(SystemExit):
        chorus.cmd_seed(argparse.Namespace(from_="old"))  # not empty any more
