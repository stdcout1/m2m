"""m2m.replay: a selection replayed on a cached song gives the selector's own charts."""

from __future__ import annotations

import json

import numpy as np

from m2m import audio as audio_io
from m2m import replay
from m2m.stages import make_backend
from test_selection import N_BEATS, ORIGIN, SPB, SR, sections, tempo_map
from test_split import events_with_guitar, run_split


def cached_song(root):
    """A work dir as a run leaves it, without stems: audio, the lattice's events, chart.json."""
    n = ORIGIN + N_BEATS * SPB + SR
    (root / "00_audio").mkdir(parents=True)
    audio_io.write_flac16(root / "00_audio" / "audio.flac", np.zeros((n, 1), dtype=np.int16), SR)
    (root / "35_lattice").mkdir()
    (root / "35_lattice" / "events.json").write_text(json.dumps(events_with_guitar()))
    chart = {"tempo_map": tempo_map(), "sections": sections(), "provenance": {"models": {}}}
    (root / "chart.json").write_text(json.dumps(chart))
    return root


def test_replay_is_the_selectors_own_charts(tmp_path):
    song = cached_song(tmp_path / "song")
    params = {"instruments": ["drums", "guitar"]}
    got = replay.replay(song, "split", params)
    spec = replay.load_profile("split").select
    want, _inp, _ = run_split(tmp_path / "direct", events_with_guitar(), {**spec.params, **params})
    assert [c["id"] for c in got] == [c["id"] for c in want]
    assert [c["notes"] for c in got] == [c["notes"] for c in want]
    assert sorted(p.name for p in song.iterdir()) == ["00_audio", "35_lattice", "chart.json"]
    assert make_backend("select", spec.backend, {}).key == "split_v1"


def test_whole_song_gives_one_rules_tiers(tmp_path):
    song = cached_song(tmp_path / "song")
    a = replay.whole_song(song, "layered")
    b = replay.whole_song(song, "pulse_lead", {"derive": {"lead_share": 0.5}})
    assert sorted(a) == sorted(b) == sorted(replay.TIERS)
    for c in (*a.values(), *b.values()):
        assert all("from" in n for n in c["notes"])


def test_whole_song_merges_the_ladder_key_by_key(tmp_path, monkeypatch):
    song = cached_song(tmp_path / "song")
    seen = []
    real = replay.replay
    monkeypatch.setattr(
        replay, "replay", lambda w, prof, params: seen.append(params) or real(w, prof, params)
    )
    ladder = replay.load_profile("v3_layered").select.params["ladder"]
    sparse = replay.whole_song(song, "layered")
    dense = replay.whole_song(song, "layered", {"ladder": {"easy_nps": 3.0}})
    assert seen[1]["ladder"] == {**ladder, "easy_nps": 3.0}
    assert seen[0]["ladder"] == ladder and seen[0]["mix_rule"] == "layered"
    assert len(dense["easy"]["notes"]) > len(sparse["easy"]["notes"])
