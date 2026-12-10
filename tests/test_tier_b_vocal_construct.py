"""m2m.tier_b_vocal_construct: the constructed vocal benchmark's plan and helpers."""

from __future__ import annotations

import numpy as np
import pytest

from m2m import tier_b_vocal_construct as vc
from m2m.jsonio import read_json


def test_match_is_one_to_one_closest_first():
    pairs = vc.match([1.00, 1.05, 3.0], [1.04, 2.0, 3.2], 0.1)
    assert pairs == [(1, 0)]  # 1.05-1.04 beats 1.00-1.04; 3.0-3.2 is too far


def test_merged_notes_average_pairs_and_keep_the_rest():
    a1 = [(1.00, 440.0, 0.5), (2.00, 220.0, 0.3)]
    a2 = [(1.02, 440.0, 0.6), (5.00, 330.0, 0.2)]
    notes = vc.merged_notes(a1, a2)
    assert [round(n["onset"], 3) for n in notes] == [1.01, 2.0, 5.0]
    assert notes[0]["both"] and not notes[1]["both"] and not notes[2]["both"]
    assert notes[0]["end"] == pytest.approx(1.62)
    assert notes[0]["midi"] == pytest.approx(69.0)
    assert notes[1]["A2"] is None and notes[2]["A1"] is None


def test_phrases_split_at_gaps_and_stay_in_the_gaps():
    def note(t, d):
        return {"onset": t, "end": t + d, "midi": 60.0}

    notes = [note(1.0, 0.4), note(1.5, 0.4), note(3.0, 0.5), note(3.6, 0.3)]
    ph = vc.phrases_of(notes, int(5.0 * vc.SR))
    assert [p["notes"] for p in ph] == [[0, 1], [2, 3]]
    gap = 3.0 - 1.9
    assert ph[0]["a"] == int(round((1.0 - vc.PRE_S) * vc.SR))
    assert ph[0]["b"] == int(round((1.9 + min(vc.POST_S, gap / 2)) * vc.SR))
    assert ph[0]["b"] <= ph[1]["a"]


def test_fades_are_ramps_at_both_ends():
    w = vc.fades(10000)
    k = int(round(vc.FADE_S * vc.SR))
    assert w[0] == 0.0 and w[-1] == 0.0 and np.all(w[k:-k] == 1.0)


@pytest.fixture(scope="module")
def manifest():
    if not vc.MANIFEST.exists():
        pytest.skip("no manifest")
    return read_json(vc.MANIFEST)


def _groups_of(manifest, song):
    if song.get("source") is None:
        return manifest["groups"]
    return next(b for b in manifest["batches"] if b["name"] == song["source"])["groups"]


def test_manifest_groups_are_disjoint_and_songs_use_their_group(manifest):
    cal = set(manifest["groups"]["calibration"])
    ev = set(manifest["groups"]["evaluation"])
    for b in manifest.get("batches", []):
        assert not (set(b["groups"]["calibration"]) | set(b["groups"]["evaluation"])) & (cal | ev)
        cal |= set(b["groups"]["calibration"])
        ev |= set(b["groups"]["evaluation"])
    assert cal and ev and not cal & ev
    batch1 = [s for s in manifest["songs"] if s.get("source") is None]
    assert 20 <= len(batch1) <= 30
    for song in manifest["songs"]:
        group = _groups_of(manifest, song)[song["group"]]
        assert {p["singer"] for p in song["phrases"]} <= set(group)


def test_manifest_backings_never_cross_groups(manifest):
    seen: dict[str, str] = {}
    for song in manifest["songs"]:
        b = song.get("backing", song["case"])
        assert seen.setdefault(b, song["group"]) == song["group"]
    assert len({s["case"] for s in manifest["songs"]}) == len(manifest["songs"])


def test_manifest_phrases_fit_once_without_overlap(manifest):
    used = set()
    lo, hi = manifest["gain_db"]
    for song in manifest["songs"]:
        assert lo <= song["gain_db"] <= hi
        spans = sorted((p["dst"], p["dst"] + p["b"] - p["a"]) for p in song["phrases"])
        assert spans[0][0] >= 0 and spans[-1][1] <= song["num_samples"]
        assert all(a[1] <= b[0] for a, b in zip(spans[:-1], spans[1:], strict=True))
        for p in song["phrases"]:
            assert p["shift"] == p["dst"] - p["a"]  # a shift by whole samples, nothing else
            assert p["beat_sample"] == p["place"] + p["shift"]
            key = (p["track"], p["phrase"])
            assert key not in used
            used.add(key)
