"""Reference reader for m2m-beatmap packages, format 1.x (docs/formats/m2m-beatmap.md).

Standalone: Python 3.9+ standard library only, no m2m imports, so a game can copy this file.

    pkg = load_package("out/pkg")                 # reads and checks manifest.json
    for entry in pkg.maps:                         # song select: no map file is opened
        print(entry["id"], entry["notes"], entry["nps"])
    beatmap = pkg.load_map("drums.kick.easy")      # checks its sha256 by default
    for n in beatmap.notes:
        n.time_ms, n.lane, n.type, n.end_time_ms   # the core: all a game needs
    pkg.audio_path                                 # play this file; time 0 is its first frame

Format 1.1 adds, all optional to use:

    pkg.band_slots                                 # parts several players can take at once
    lines = pkg.load_pitch("vocals")               # pitch lines for a microphone, or None
    for ph in lines.phrases:
        ph.frames.time_ms, ph.frames.pitch         # pitch None where unvoiced
    pkg.check_links()                              # every derived-from link resolves

Format 1.2 makes the reader's checks explicit (docs/formats/m2m-beatmap.md, "JSON encoding",
"Limits", "Security"): every document is read from bytes (UTF-8 without a byte order mark,
unique member names, finite numbers, integers within 2^53 - 1, size and nesting limits), no
file is read through a symbolic link leaving the package, a map's notes are in time order with
exact beats in canonical form, and `audio_path` checks the audio's sha256 before returning it.

Compatibility (the format's policy): a reader of major version 1 reads every 1.y.z document
and ignores fields it does not know; it refuses another major version. It never rounds or
moves a note: a time that is not an integer, a note type other than tap or hold (closed in
1.x), a lane outside the map's lanes or a path leaving the package is refused; so is a band
slot naming no map, a malformed derived-from link or pitch-line frame. Every refusal is a
BeatmapError.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

FORMAT = "m2m-beatmap"
READER_MAJOR = 1
NOTE_TYPES = ("tap", "hold")
VERSION_PATTERN = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
# Limits (format 1.2): a reader refuses a document beyond any of them.
MAX_DOCUMENT_BYTES = 64 * 2**20  # one JSON document of a package
MAX_NOTES = 1_000_000  # notes in one map
MAX_STRING_BYTES = 65_536  # one string (or member name), in UTF-8
MAX_DEPTH = 64  # arrays and objects nested in one another
MAX_INTEGER = 2**53 - 1  # exact in an IEEE 754 double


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


def _unique_members(pairs: list) -> dict:
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise BeatmapError(f"member name {k!r} appears twice in one object")
        obj[k] = v
    return obj


def _no_constant(name: str):
    raise BeatmapError(f"{name} is not a JSON number")


def check_values(doc, where: str = "document") -> None:
    """Every number finite, every integer (a number without a fraction) within 2^53 - 1,
    every string and member name valid Unicode of at most MAX_STRING_BYTES in UTF-8, nesting
    at most MAX_DEPTH deep (format 1.2, "JSON encoding" and "Limits")."""

    def string(s: str, at: str) -> None:
        try:
            size = len(s.encode("utf-8"))
        except UnicodeEncodeError as e:
            raise BeatmapError(f"{where} {at}: string with an unpaired surrogate") from e
        if size > MAX_STRING_BYTES:
            raise BeatmapError(
                f"{where} {at}: string of {size} bytes, over the limit of {MAX_STRING_BYTES}"
            )

    stack = [(doc, "/", 1)]
    while stack:
        v, at, depth = stack.pop()
        if isinstance(v, (dict, list)):
            if depth > MAX_DEPTH:
                raise BeatmapError(f"{where} {at}: nested deeper than {MAX_DEPTH}")
            items = v.items() if isinstance(v, dict) else enumerate(v)
            for k, x in items:
                if isinstance(k, str):
                    string(k, at)
                stack.append((x, f"{at.rstrip('/')}/{k}", depth + 1))
        elif isinstance(v, bool) or v is None:
            continue
        elif isinstance(v, float):
            if not math.isfinite(v):
                raise BeatmapError(f"{where} {at}: {v} is not a finite number")
            if v.is_integer() and abs(v) > MAX_INTEGER:
                raise BeatmapError(f"{where} {at}: integer {v:.0f} outside +-(2^53 - 1)")
        elif isinstance(v, int):
            if abs(v) > MAX_INTEGER:
                raise BeatmapError(f"{where} {at}: integer {v} outside +-(2^53 - 1)")
        elif isinstance(v, str):
            string(v, at)


def parse_json(data: bytes, where: str = "document", max_bytes: int | None = None):
    """One document of a package from its bytes, with the format's encoding rules: at most
    max_bytes, UTF-8 without a byte order mark, one JSON value, unique member names, no NaN
    or Infinity, and check_values."""
    max_bytes = MAX_DOCUMENT_BYTES if max_bytes is None else max_bytes
    if len(data) > max_bytes:
        raise BeatmapError(f"{where}: {len(data)} bytes, over the limit of {max_bytes}")
    if data.startswith(b"\xef\xbb\xbf"):
        raise BeatmapError(f"{where}: starts with a byte order mark")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise BeatmapError(f"{where}: not UTF-8 ({e.reason} at byte {e.start})") from e
    try:
        doc = json.loads(text, object_pairs_hook=_unique_members, parse_constant=_no_constant)
    except BeatmapError as e:
        raise BeatmapError(f"{where}: {e}") from None
    except json.JSONDecodeError as e:
        raise BeatmapError(f"{where}: not JSON ({e})") from e
    except RecursionError as e:
        raise BeatmapError(f"{where}: nested deeper than {MAX_DEPTH}") from e
    check_values(doc, where)
    return doc


def check_beat(beat, what: str) -> None:
    """An exact beat [whole, numerator, denominator] in canonical form: integers,
    0 <= numerator < denominator, in lowest terms, denominator 1 when numerator is 0."""
    if not (isinstance(beat, list) and len(beat) == 3):
        raise BeatmapError(f"{what} {beat!r} is not [whole, numerator, denominator]")
    w, n, d = (_int(x, what) for x in beat)
    if not (0 <= n < d and math.gcd(n, d) == 1 and (n != 0 or d == 1)):
        raise BeatmapError(f"{what} {beat!r} is not in canonical form")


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
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        raise BeatmapError(f"{where}: not an {FORMAT} document")
    version = doc.get("format_version")
    match = VERSION_PATTERN.match(version) if isinstance(version, str) else None
    if match is None:
        raise BeatmapError(
            f"{where}: format_version {version!r} is not readable by a {READER_MAJOR}.x reader "
            "(not MAJOR.MINOR.PATCH)"
        )
    major = int(match.group(1))
    if major != READER_MAJOR:
        raise BeatmapError(
            f"{where}: format {version} is not readable by a {READER_MAJOR}.x reader"
        )
    if doc.get("document") != document:
        raise BeatmapError(f"{where}: expected a {document} document, got {doc.get('document')!r}")


def _point(sync: dict) -> tuple:
    """A sync point's identity: its reference and bias (its note is prose)."""
    return (sync.get("reference"), float(sync.get("bias_ms", 0)))


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _check_link(link) -> None:
    if not (
        isinstance(link, dict)
        and isinstance(link.get("map"), str)
        and isinstance(link.get("event"), str)
    ):
        raise BeatmapError(f"link {link!r} is not {{map, event}}")


def parse_note(raw: dict) -> Note:
    if not isinstance(raw, dict):
        raise BeatmapError(f"a note must be an object, not {raw!r}")
    try:
        if "from" in raw:
            _check_link(raw["from"])
        kind = raw["type"]
        if kind not in NOTE_TYPES:
            raise BeatmapError(f"note type {kind!r} is not tap or hold")
        end = raw.get("end_time_ms")
        if kind == "hold" and end is None:
            raise BeatmapError(f"hold without end_time_ms at {raw.get('time_ms')}")
        for key in ("beat", "end_beat"):
            if key in raw:
                check_beat(raw[key], key)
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
        if not isinstance(doc["notes"], list):
            raise BeatmapError(f"{where}: notes is not an array")
        if len(doc["notes"]) > MAX_NOTES:
            raise BeatmapError(
                f"{where}: {len(doc['notes'])} notes, over the limit of {MAX_NOTES} per map"
            )
        notes = []
        for i, n in enumerate(doc["notes"]):
            try:
                notes.append(parse_note(n))
            except BeatmapError as e:
                raise BeatmapError(f"{where} notes[{i}]: {e}") from e
        for i, n in enumerate(notes):
            if not 0 <= n.lane < count:
                raise BeatmapError(f"{where}: lane {n.lane} outside 0..{count - 1}")
            if i and n.time_ms < notes[i - 1].time_ms:
                raise BeatmapError(
                    f"{where} notes[{i}]: out of order: {n.time_ms} ms after "
                    f"{notes[i - 1].time_ms} ms (notes are sorted by time)"
                )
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


@dataclass
class Frames:
    sample: list[int]
    time_ms: list[int]
    pitch: list[float | None]  # fractional MIDI; None where unvoiced
    voiced: list[int]
    confidence: list[float] | None


@dataclass
class Phrase:
    start_ms: int
    end_ms: int
    frames: Frames
    doc: dict


@dataclass
class PitchLines:
    part: str
    hop_samples: int
    sample_rate: int
    phrases: list[Phrase]
    doc: dict


def parse_pitch(doc: dict, where: str = "pitch") -> PitchLines:
    """A pitch-line document: frame columns of equal length, integer samples hop_samples
    apart, integer times, voiced 0 or 1, a pitch exactly where voiced."""
    _check_header(doc, "pitch", where)
    try:
        if doc["unit"] != "midi":
            raise BeatmapError(f"{where}: pitch unit {doc['unit']!r} is not midi")
        hop = _int(doc["hop_samples"], "hop_samples")
        sr = _int(doc["sample_rate"], "sample_rate")
        phrases = []
        for k, ph in enumerate(doc["phrases"]):
            f = ph["frames"]
            cols = [f["sample"], f["time_ms"], f["pitch"], f["voiced"]]
            conf = f.get("confidence")
            if conf is not None:
                cols.append(conf)
            if any(not isinstance(c, list) for c in cols) or len({len(c) for c in cols}) != 1:
                raise BeatmapError(f"{where} phrase {k}: pitch frame columns differ in length")
            samples = [_int(v, "sample") for v in f["sample"]]
            times = [_int(v, "time_ms") for v in f["time_ms"]]
            if any(b - a != hop for a, b in zip(samples, samples[1:], strict=False)):
                raise BeatmapError(f"{where} phrase {k}: pitch frames are not {hop} samples apart")
            for v, p in zip(f["voiced"], f["pitch"], strict=True):
                if v not in (0, 1) or isinstance(v, bool):
                    raise BeatmapError(
                        f"{where} phrase {k}: pitch frame voiced {v!r} is not 0 or 1"
                    )
                if (p is None) != (v == 0) or (
                    p is not None and (isinstance(p, bool) or not isinstance(p, (int, float)))
                ):
                    raise BeatmapError(f"{where} phrase {k}: pitch frame {p!r} with voiced {v}")
            phrases.append(
                Phrase(
                    _int(ph["start_ms"], "start_ms"),
                    _int(ph["end_ms"], "end_ms"),
                    Frames(samples, times, list(f["pitch"]), list(f["voiced"]), conf),
                    ph,
                )
            )
        return PitchLines(doc["part"], hop, sr, phrases, doc)
    except (KeyError, TypeError) as e:
        raise BeatmapError(f"{where}: malformed pitch lines ({type(e).__name__}: {e})") from e


def _inside(root: Path, path: Path) -> Path:
    """`path` with symbolic links resolved, refused unless it is inside `root` (also
    resolved): a package's files never lead out of its directory."""
    real, base = path.resolve(), root.resolve()
    if real != base and base not in real.parents:
        raise BeatmapError(f"{path}: leaves the package through a symbolic link")
    return real


def _bytes(path: Path) -> bytes:
    """A document's bytes, refused before reading when the file is over the limit."""
    max_bytes = MAX_DOCUMENT_BYTES
    try:
        size = path.stat().st_size
        if size > max_bytes:
            raise BeatmapError(f"{path}: {size} bytes, over the limit of {max_bytes}")
        return path.read_bytes()
    except OSError as e:
        raise BeatmapError(f"{path}: cannot be read ({e.strerror or e})") from e


def _json(path: Path) -> dict:
    return parse_json(_bytes(path), str(path))


class Package:
    def __init__(self, root: str | Path, verify: bool = True):
        self.root = Path(root)
        self.verify = verify
        path = self.root / "manifest.json"
        if not path.exists():
            raise BeatmapError(f"{self.root}: no manifest.json")
        _inside(self.root, path)
        self.manifest = _json(path)
        self._audio_checked: Path | None = None
        _check_header(self.manifest, "manifest", str(path))
        try:
            self.maps = list(self.manifest["maps"])
            self._by_id = {m["id"]: m for m in self.maps}
            files = self.manifest.get("files", [])
            self._sums = {f["file"]: f["sha256"] for f in files}
            for what, names in (
                ("map id", [m["id"] for m in self.maps]),
                ("map file", [m["file"] for m in self.maps if "file" in m]),
                ("files[] entry", [f["file"] for f in files]),
            ):
                if len(set(names)) != len(names):
                    twice = sorted({n for n in names if names.count(n) > 1})
                    raise BeatmapError(f"{path}: duplicate {what} {twice[0]!r}")
            self.band_slots = list((self.manifest.get("band") or {}).get("slots", []))
            for slot in self.band_slots:
                for mid in slot["maps"]:
                    if mid not in self._by_id:
                        raise BeatmapError(
                            f"{path}: band slot {slot['part']!r} names no map {mid!r}"
                        )
                if slot.get("microphone") is not None:
                    check_relative_path(slot["microphone"])
            self.pitch = list(self.manifest.get("pitch") or [])
            for e in self.pitch:
                check_relative_path(e["file"])
            for row in self.manifest.get("parts", []):
                given = row.get("sync")
                want = self._timing_sync(row["id"])
                if given is not None and _point(given) != _point(want):
                    raise BeatmapError(
                        f"{path}: sync point of part {row['id']!r} {_point(given)} differs from "
                        f"the timing block's {_point(want)}"
                    )
        except (KeyError, TypeError) as e:
            raise BeatmapError(f"{path}: malformed manifest ({type(e).__name__}: {e})") from e

    def _file(self, rel: str) -> Path:
        """A file the manifest names: a relative path, inside the package once symbolic
        links are resolved, and present."""
        path = self.root / check_relative_path(rel)
        if not path.is_file():
            raise BeatmapError(f"{path}: missing")
        _inside(self.root, path)
        return path

    def _read(self, rel: str, expected: str | None = None) -> dict:
        path = self._file(rel)
        data = _bytes(path)
        want = expected or self._sums.get(rel)
        if self.verify and want and hashlib.sha256(data).hexdigest() != want:
            raise BeatmapError(f"{path}: sha256 does not match the manifest")
        return parse_json(data, str(path))

    @property
    def audio_path(self) -> Path | None:
        """The audio to play; None when the package carries none. With verify on (the
        default), its bytes are checked against the manifest's sha256 first (once)."""
        audio = self.manifest.get("audio") or {}
        f = audio.get("file")
        if not f:
            return None
        if self._audio_checked is not None:
            return self._audio_checked
        path = self._file(f)
        want = audio.get("sha256") or self._sums.get(f)
        if self.verify and want and _sha256(path) != want:
            raise BeatmapError(f"{path}: sha256 does not match the manifest")
        self._audio_checked = path
        return path

    def _timing_sync(self, part: str) -> dict:
        t = self.manifest.get("timing") or {}
        per = (t.get("sync_per_part") or {}).get(part)
        if per is not None:
            return dict(per)
        return {"reference": t.get("sync_reference"), "bias_ms": t.get("sync_bias_ms", 0)}

    def sync_point(self, part: str) -> dict:
        """What point of a sound a part's times mark: {reference, bias_ms[, note]} (format 1.1:
        a part listed in timing.sync_per_part marks its own, e.g. vocals at the vowel onset;
        every other part timing.sync_reference). For a whole-song or lead note, ask for the
        note's own part (`Note.detail["part"]`)."""
        row = next((p for p in self.manifest.get("parts", []) if p.get("id") == part), None)
        if row is not None and row.get("sync") is not None:
            return dict(row["sync"])
        return self._timing_sync(part)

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

    def load_pitch(self, part: str = "vocals") -> PitchLines | None:
        """The part's pitch lines (format 1.1), or None when the package has none."""
        e = next((p for p in self.pitch if p.get("part") == part), None)
        if e is None:
            return None
        return parse_pitch(self._read(e["file"], e.get("sha256")), e["file"])

    def check_links(self) -> int:
        """Load every map and check every derived-from link (format 1.1): it names a map of
        the package holding exactly one note of that event, at the same time where both maps
        share a time basis. Returns the number of links."""
        maps = {mid: self.load_map(mid) for mid in self.map_ids()}
        by_event = {mid: {n.detail.get("event"): [] for n in bm.notes} for mid, bm in maps.items()}
        for mid, bm in maps.items():
            for n in bm.notes:
                by_event[mid][n.detail.get("event")].append(n)
        count = 0
        for mid, bm in maps.items():
            for n in bm.notes:
                link = n.detail.get("from")
                if link is None:
                    continue
                target = maps.get(link["map"])
                if target is None or link["map"] == mid:
                    raise BeatmapError(
                        f"{mid}: link to map {link['map']!r}, not another map of the package"
                    )
                found = by_event[link["map"]].get(link["event"], [])
                if len(found) != 1:
                    raise BeatmapError(
                        f"{mid}: link to event {link['event']!r} of {link['map']}, which has "
                        f"{len(found)} notes of it"
                    )
                same_basis = bm.doc.get("time_basis") == target.doc.get("time_basis")
                if same_basis and found[0].time_ms != n.time_ms:
                    raise BeatmapError(
                        f"{mid}: link from {n.time_ms} ms to a note at {found[0].time_ms} ms"
                    )
                count += 1
        return count

    def song(self) -> dict:
        doc = self._read(self.manifest.get("song_file", "song.json"))
        _check_header(doc, "song", "song.json")
        return doc

    def verify_files(self) -> list[str]:
        """Every file the manifest lists whose checksum does not match (or that is missing)."""
        bad = []
        for f in self.manifest.get("files", []):
            try:
                path = self._file(f["file"])
            except BeatmapError:
                bad.append(f["file"])
                continue
            if _sha256(path) != f["sha256"]:
                bad.append(f["file"])
        return bad


def load_package(root: str | Path, verify: bool = True) -> Package:
    return Package(root, verify)
