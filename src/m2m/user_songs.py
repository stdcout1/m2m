"""The human's own songs (Tier C), which tracked files never name.

Docs call them "user song 1", "user song 2", ...; code and paths use the key `user_song_1`. The
audio stays where the human put it (shared/datasets/user_songs/: never committed, copied or
uploaded). Which file is which song is a local mapping that git ignores: `$M2M_USER_SONGS`, else
`<shared>/user_songs.json` (`m2m.paths.shared_dir`):

    {"user_song_1": {"audio": "datasets/user_songs/<file name>", "token": "<cache name>"}}

- `audio`: the song's file, relative to the shared directory (or absolute).
- `token`: the name the song's work and cache directories were made under before the songs
  were renamed (`shared/cache/track_s/work_<token>`, ...). Docs write those paths with the key
  in its place; scripts that read the directories take the token from here.
"""

from __future__ import annotations

import os
from pathlib import Path

from m2m.jsonio import read_json
from m2m.paths import shared_dir

ENV = "M2M_USER_SONGS"


class UserSongMissing(LookupError):
    pass


def mapping_path() -> Path:
    return Path(os.environ[ENV]) if os.environ.get(ENV) else shared_dir() / "user_songs.json"


def mapping() -> dict:
    p = mapping_path()
    return read_json(p) if p.exists() else {}


def _entry(key: str) -> dict:
    m = mapping()
    if key not in m:
        raise UserSongMissing(
            f"{key.replace('_', ' ')} is not mapped: add "
            f'{{"{key}": {{"audio": "datasets/user_songs/<file>", "token": "<cache name>"}}}} '
            f"to {mapping_path()} (m2m.user_songs; the file stays out of git)"
        )
    return m[key]


def audio(key: str) -> Path:
    """The song's audio file."""
    p = Path(_entry(key)["audio"])
    return p if p.is_absolute() else shared_dir() / p


def token(key: str) -> str:
    """The name the song's cache directories carry."""
    return _entry(key).get("token", key)


def key_of(path: str | Path) -> str | None:
    """The key of the user song whose file `path` names (by folder and file name), or None:
    for scripts that find a song's runs by their recorded source path."""
    p = Path(str(path))
    for key, e in mapping().items():
        a = Path(e["audio"])
        if (p.name, p.parent.name) == (a.name, a.parent.name):
            return key
    return None
