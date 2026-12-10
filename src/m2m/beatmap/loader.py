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
and ignores fields it does not know; it refuses another major version.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

FORMAT = "m2m-beatmap"
READER_MAJOR = 1


class BeatmapError(Exception):
    """The package cannot be read: wrong format, unsupported version, bad checksum."""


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
    try:
        kind = raw["type"]
        end = raw.get("end_time_ms")
        if kind == "hold" and end is None:
            raise BeatmapError(f"hold without end_time_ms at {raw.get('time_ms')}")
        core = ("time_ms", "lane", "type", "end_time_ms")
        return Note(
            int(raw["time_ms"]),
            int(raw["lane"]),
            str(kind),
            None if end is None else int(end),
            {k: v for k, v in raw.items() if k not in core},
        )
    except KeyError as e:
        raise BeatmapError(f"note without {e}") from e


def parse_map(doc: dict, where: str = "map") -> Beatmap:
    _check_header(doc, "map", where)
    lanes = doc["lanes"]
    notes = [parse_note(n) for n in doc["notes"]]
    for n in notes:
        if not 0 <= n.lane < int(lanes["count"]):
            raise BeatmapError(f"{where}: lane {n.lane} outside 0..{lanes['count'] - 1}")
    return Beatmap(
        id=doc["id"],
        part=doc["part"],
        piece=doc.get("piece"),
        tier=doc["tier"],
        level=doc["level"],
        lane_count=int(lanes["count"]),
        lane_names=lanes.get("names"),
        notes=notes,
        doc=doc,
    )


class Package:
    def __init__(self, root: str | Path, verify: bool = True):
        self.root = Path(root)
        self.verify = verify
        path = self.root / "manifest.json"
        if not path.exists():
            raise BeatmapError(f"{self.root}: no manifest.json")
        self.manifest = json.loads(path.read_text(encoding="utf-8"))
        _check_header(self.manifest, "manifest", str(path))
        self.maps = list(self.manifest["maps"])
        self._by_id = {m["id"]: m for m in self.maps}
        self._sums = {f["file"]: f["sha256"] for f in self.manifest.get("files", [])}

    def _read(self, rel: str, expected: str | None = None) -> dict:
        path = self.root / rel
        if self.verify:
            want = expected or self._sums.get(rel)
            if want and _sha256(path) != want:
                raise BeatmapError(f"{path}: sha256 does not match the manifest")
        return json.loads(path.read_text(encoding="utf-8"))

    @property
    def audio_path(self) -> Path | None:
        f = self.manifest["audio"].get("file")
        return self.root / f if f else None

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
        return parse_map(self._read(e["file"], e.get("sha256")), e["file"])

    def song(self) -> dict:
        doc = self._read(self.manifest.get("song_file", "song.json"))
        _check_header(doc, "song", "song.json")
        return doc

    def verify_files(self) -> list[str]:
        """Every file the manifest lists whose checksum does not match (or that is missing)."""
        bad = []
        for f in self.manifest.get("files", []):
            path = self.root / f["file"]
            if not path.exists() or _sha256(path) != f["sha256"]:
                bad.append(f["file"])
        return bad


def load_package(root: str | Path, verify: bool = True) -> Package:
    return Package(root, verify)
