"""m2m.user_songs: tracked code names the human's songs only by key; a local mapping that git
ignores says which file each key is."""

import json

import pytest

from m2m import user_songs


def test_keys_resolve_through_the_local_mapping(tmp_path, monkeypatch):
    shared = tmp_path / "shared"
    (shared / "datasets" / "user_songs").mkdir(parents=True)
    song = shared / "datasets" / "user_songs" / "a song.mp3"
    song.write_bytes(b"not audio")
    mapping = tmp_path / "local.json"
    mapping.write_text(
        json.dumps({"user_song_1": {"audio": "datasets/user_songs/a song.mp3", "token": "a_song"}})
    )
    monkeypatch.setenv("M2M_SHARED", str(shared))
    monkeypatch.setenv(user_songs.ENV, str(mapping))

    assert user_songs.audio("user_song_1") == song
    assert user_songs.token("user_song_1") == "a_song"
    # a run's recorded source, from any checkout or the shared directory's real path
    assert user_songs.key_of("/elsewhere/shared/datasets/user_songs/a song.mp3") == "user_song_1"
    assert user_songs.key_of(shared / "datasets" / "tier_a" / "a song.mp3") is None
    with pytest.raises(user_songs.UserSongMissing, match="user song 2 is not mapped"):
        user_songs.audio("user_song_2")


def test_no_mapping_means_no_user_songs(tmp_path, monkeypatch):
    monkeypatch.setenv(user_songs.ENV, str(tmp_path / "absent.json"))
    assert user_songs.mapping() == {}
    assert user_songs.key_of("shared/datasets/user_songs/x.mp3") is None
    with pytest.raises(user_songs.UserSongMissing):
        user_songs.token("user_song_1")
