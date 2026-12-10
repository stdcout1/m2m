"""Reference reader for m2m-beatmap packages, format 1.x (docs/formats/m2m-beatmap.md).

Standalone: Python 3.9+ standard library only, no m2m imports, so a game can copy this file.

    pkg = load_package("out/pkg")                 # reads and checks manifest.json
    for entry in pkg.maps:                         # song select: no map file is opened
        print(entry["id"], entry["notes"], entry["nps"])
    beatmap = pkg.load_map("drums.kick.easy")      # checks its sha256 by default
    for n in beatmap.notes:
        n.time_ms, n.lane, n.type, n.end_time_ms   # the core: all a game needs
    pkg.audio_path                                 # play this file; time 0 is its first frame

Compatibility (the format's policy): a reader of major version 1 reads every 1.y document
and ignores fields it does not know; it refuses another major version. It never rounds or
moves a note: a time that is not an integer, a note type other than tap or hold (closed in
1.x), a lane outside the map's lanes or a path leaving the package is refused. Every refusal
is a BeatmapError.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

FORMAT = "m2m-beatmap"
READER_MAJOR = 1
NOTE_TYPES = ("tap", "hold")


class BeatmapError(Exception):
    """The package cannot be read: wrong format or version, bad checksum, a malformed
    document or note, a missing file, a path leaving the package."""


def _int(value, what: str) -> int:
    """An integer field: JSON 1000 or 1000.0, never 1000.7 (a reader does not round)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BeatmapError(f"{what} {value!r} is not an integer")
    if isinstance(value, float):
        if not value.is_integer():
            raise BeatmapError(f"{what} {value!r} is not an integer")
        return int(value)
    return value


def check_relative_path(rel: str, where: str = "manifest.json") -> str:
    """A path named in a manifest: relative to it, with '/', never leaving the package."""
    if (
        not isinstance(rel, str)
        or rel == ""
        or rel.startswith("/")
        or "\\" in rel
        or re.match(r"^[A-Za-z]:", rel)
        or ".." in rel.split("/")
    ):
        raise BeatmapError(f"{where}: path {rel!r} leaves the package")
    return rel


@dataclass(frozen=True)
class Note:
    time_ms: int
    lane: int
    type: str  # "tap" or "hold"
    end_time_ms: int | None = None  # holds only
    detail: dict = field(default_factory=dict, compare=False, repr=False)  # every other field

    @property
    def is_hold(self) -> bool:
        return self.type == "hold"


@dataclass
class Beatmap:
    id: str
    part: str
    piece: str | None
    tier: str
    level: float
    lane_count: int
    lane_names: list | None
    notes: list[Note]
    doc: dict  # the whole document, as read


def _check_header(doc: dict, document: str, where: str) -> None:
    if doc.get("format") != FORMAT:
        raise BeatmapError(f"{where}: not an {FORMAT} document")
    version = str(doc.get("format_version", ""))
    try:
        major = int(version.split(".")[0])
    except ValueError as e:
        raise BeatmapError(f"{where}: bad format_version {version!r}") from e
    if major != READER_MAJOR:
        raise BeatmapError(
            f"{where}: format {version} is not readable by a {READER_MAJOR}.x reader"
        )
    if doc.get("document") != document:
        raise BeatmapError(f"{where}: expected a {document} document, got {doc.get('document')!r}")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def parse_note(raw: dict) -> Note:
    if not isinstance(raw, dict):
        raise BeatmapError(f"a note must be an object, not {raw!r}")
    try:
        kind = raw["type"]
        if kind not in NOTE_TYPES:
            raise BeatmapError(f"note type {kind!r} is not tap or hold")
        end = raw.get("end_time_ms")
        if kind == "hold" and end is None:
            raise BeatmapError(f"hold without end_time_ms at {raw.get('time_ms')}")
        core = ("time_ms", "lane", "type", "end_time_ms")
        return Note(
            _int(raw["time_ms"], "time_ms"),
            _int(raw["lane"], "lane"),
            kind,
            None if end is None else _int(end, "end_time_ms"),
            {k: v for k, v in raw.items() if k not in core},
        )
    except KeyError as e:
        raise BeatmapError(f"note without {e}") from e


def parse_map(doc: dict, where: str = "map") -> Beatmap:
    _check_header(doc, "map", where)
    try:
        lanes = doc["lanes"]
        count = _int(lanes["count"], "lanes.count")
        if count < 1:
            raise BeatmapError(f"{where}: lanes.count {count} is not >= 1")
        notes = []
        for i, n in enumerate(doc["notes"]):
            try:
                notes.append(parse_note(n))
            except BeatmapError as e:
                raise BeatmapError(f"{where} notes[{i}]: {e}") from e
        for n in notes:
            if not 0 <= n.lane < count:
                raise BeatmapError(f"{where}: lane {n.lane} outside 0..{count - 1}")
        return Beatmap(
            id=doc["id"],
            part=doc["part"],
            piece=doc.get("piece"),
            tier=doc["tier"],
            level=doc["level"],
            lane_count=count,
            lane_names=lanes.get("names"),
            notes=notes,
            doc=doc,
        )
    except (KeyError, TypeError) as e:
        raise BeatmapError(f"{where}: malformed map ({type(e).__name__}: {e})") from e


def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as e:
        raise BeatmapError(f"{path}: cannot be read ({e.strerror or e})") from e
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise BeatmapError(f"{path}: not JSON ({e})") from e


class Package:
    def __init__(self, root: str | Path, verify: bool = True):
        self.root = Path(root)
        self.verify = verify
        path = self.root / "manifest.json"
        if not path.exists():
            raise BeatmapError(f"{self.root}: no manifest.json")
        self.manifest = _json(path)
        _check_header(self.manifest, "manifest", str(path))
        try:
            self.maps = list(self.manifest["maps"])
            self._by_id = {m["id"]: m for m in self.maps}
            self._sums = {f["file"]: f["sha256"] for f in self.manifest.get("files", [])}
        except (KeyError, TypeError) as e:
            raise BeatmapError(f"{path}: malformed manifest ({type(e).__name__}: {e})") from e

    def _read(self, rel: str, expected: str | None = None) -> dict:
        path = self.root / check_relative_path(rel)
        if self.verify:
            want = expected or self._sums.get(rel)
            if not path.is_file():
                raise BeatmapError(f"{path}: missing")
            if want and _sha256(path) != want:
                raise BeatmapError(f"{path}: sha256 does not match the manifest")
        return _json(path)

    @property
    def audio_path(self) -> Path | None:
        f = (self.manifest.get("audio") or {}).get("file")
        return self.root / check_relative_path(f) if f else None

    def map_ids(self) -> list[str]:
        return [m["id"] for m in self.maps]

    def entry(self, map_id: str) -> dict:
        try:
            return self._by_id[map_id]
        except KeyError as e:
            raise BeatmapError(f"no map {map_id!r}") from e

    def find(self, part: str, tier: str, piece: str | None = None) -> dict:
        for m in self.maps:
            if m["part"] == part and m["tier"] == tier and m.get("piece") == piece:
                return m
        raise BeatmapError(f"no map for part {part!r}, piece {piece!r}, tier {tier!r}")

    def load_map(self, map_id: str) -> Beatmap:
        e = self.entry(map_id)
        if "file" not in e:
            raise BeatmapError(f"map {map_id!r} has no file")
        return parse_map(self._read(e["file"], e.get("sha256")), e["file"])

    def song(self) -> dict:
        doc = self._read(self.manifest.get("song_file", "song.json"))
        _check_header(doc, "song", "song.json")
        return doc

    def verify_files(self) -> list[str]:
        """Every file the manifest lists whose checksum does not match (or that is missing)."""
        bad = []
        for f in self.manifest.get("files", []):
            try:
                path = self.root / check_relative_path(f["file"])
            except BeatmapError:
                bad.append(f["file"])
                continue
            if not path.is_file() or _sha256(path) != f["sha256"]:
                bad.append(f["file"])
        return bad


def load_package(root: str | Path, verify: bool = True) -> Package:
    return Package(root, verify)
