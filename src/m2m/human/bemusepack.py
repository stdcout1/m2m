"""Bemuse's keysound archives (`assets/metadata.json` and `assets/*.bemuse`), unpacked by parsing.

Bemuse's music repository (github.com/bemusic/music, branch `gh-pages`) ships each song's
keysounds packed into chunks of about 1.4 MB, so a browser loads a song in a few requests.
The format, read from Bemuse's own source (github.com/bemusic/bemuse at 4bf3e7d, 2026-12-11):

- `packages/bemuse-tools/src/bemuse-packer.js` (`BemusePacker.write`, `_writeBin`): a chunk
  file is the 10 bytes `BEMUSEPACK`, a little-endian uint32 metadata length (the packer always
  writes 0), that many metadata bytes, then the *payload*: the packed files' bytes one after
  another. The chunk's name is `<kind>.<n>.<first 8 hex digits of the payload's MD5>.bemuse`.
- `packages/bemuse-tools/src/payload.js`: a file's `[start, end)` are byte offsets into the
  payload, and the MD5 is taken over the payload only (not the header).
- `bemuse/src/resources/bemuse-package.ts` (`getPayload`): the reader skips 14 plus the
  metadata length; it looks names up case-blind (`name.toLowerCase()`).
- `website/docs/bemusepack.md`: `metadata.json` is `{"files": [{"name", "ref": [chunk index,
  start, end]}], "refs": [{"path", "hash", "size"?}]}`.
- `packages/bemuse-tools/src/packer.js` and `audio.js`: every keysound was re-encoded to Ogg
  Vorbis by SoX before packing (`sox <in> -t ogg -C 3 -`, forced even for `.ogg` inputs), so
  the archives hold Bemuse's re-encodes, not the composer's files. The repository also holds
  `m4a.*`/`mp3.*` chunks of the same sounds and `bga.*` chunks of images; track H downloads
  only the `ogg.*` chunks, so names in other chunks are listed but not readable here.

This module only reads bytes. Chunk paths must be plain file names inside the assets folder;
a payload whose MD5 does not match its `hash` is refused.
"""

from __future__ import annotations

import hashlib
import json
import struct
from dataclasses import dataclass
from pathlib import Path

MAGIC = b"BEMUSEPACK"
HEADER = len(MAGIC) + 4


class BemusePackError(ValueError):
    pass


@dataclass(frozen=True)
class PackedFile:
    name: str
    chunk: int
    start: int
    end: int


def payload(data: bytes) -> bytes:
    """The payload of one chunk file's bytes."""
    if data[: len(MAGIC)] != MAGIC:
        raise BemusePackError("not a .bemuse chunk (no BEMUSEPACK signature)")
    if len(data) < HEADER:
        raise BemusePackError("truncated .bemuse header")
    (meta_len,) = struct.unpack("<I", data[len(MAGIC) : HEADER])
    if HEADER + meta_len > len(data):
        raise BemusePackError("metadata length past the end of the chunk")
    return data[HEADER + meta_len :]


class BemusePack:
    """One song's archives: `BemusePack(song_dir / "assets")`."""

    def __init__(self, assets: str | Path, verify: bool = True):
        self.assets = Path(assets)
        meta = json.loads((self.assets / "metadata.json").read_bytes())
        self.refs: list[dict] = list(meta.get("refs") or [])
        for r in self.refs:
            p = str(r.get("path", ""))
            if not p or "/" in p or "\\" in p or p in (".", ".."):
                raise BemusePackError(f"chunk path {p!r} is not a plain file name")
        self.files: list[PackedFile] = []
        for f in meta.get("files") or []:
            ref = f.get("ref") or []
            if len(ref) != 3 or not all(isinstance(x, int) for x in ref):
                raise BemusePackError(f"bad ref for {f.get('name')!r}: {ref!r}")
            i, a, b = ref
            if not 0 <= i < len(self.refs) or not 0 <= a <= b:
                raise BemusePackError(f"ref out of range for {f.get('name')!r}: {ref!r}")
            self.files.append(PackedFile(str(f["name"]), i, a, b))
        self.verify = verify
        self._by_name: dict[str, PackedFile] = {}
        for f in self.files:  # case-blind as Bemuse's reader; the first of a name wins
            self._by_name.setdefault(f.name.lower(), f)
        self._payloads: dict[int, bytes] = {}

    def chunk_path(self, i: int) -> Path:
        return self.assets / self.refs[i]["path"]

    def chunk_available(self, i: int) -> bool:
        return self.chunk_path(i).is_file()

    def find(self, name: str) -> PackedFile | None:
        return self._by_name.get(name.lower())

    def available(self, name: str) -> bool:
        f = self.find(name)
        return f is not None and self.chunk_available(f.chunk)

    def names(self, available_only: bool = True) -> list[str]:
        return [f.name for f in self.files if not available_only or self.chunk_available(f.chunk)]

    def chunk_payload(self, i: int) -> bytes:
        if i not in self._payloads:
            data = payload(self.chunk_path(i).read_bytes())
            want = str(self.refs[i].get("hash", "")).lower()
            if self.verify and want and hashlib.md5(data).hexdigest() != want:
                raise BemusePackError(f"{self.refs[i]['path']}: payload MD5 does not match")
            self._payloads[i] = data
        return self._payloads[i]

    def read(self, name: str) -> bytes:
        f = self.find(name)
        if f is None:
            raise KeyError(name)
        data = self.chunk_payload(f.chunk)
        if f.end > len(data):
            raise BemusePackError(f"{f.name}: bytes {f.start}-{f.end} past the payload's end")
        return data[f.start : f.end]

    def release(self) -> None:
        """Drop cached payloads."""
        self._payloads.clear()
