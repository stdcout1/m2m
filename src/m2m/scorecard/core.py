"""The scorecard's shared core: one chart's notes as arrays, a song's context, the score registry
and the band score (docs/tracks/H/scorecard.md).

**Notes.** One chart, ours or a human's, in integer samples of the item's canonical audio
(`audio.flac`). Every array has one entry per note, sorted by start: `start`, `end` (-1 for a
tap), `lane` (-1 where the chart has no lanes: our whole-song tiers until track C's 4-key
assignment), `beat` and `end_beat` (exact Fractions, or None where the format has no beat:
osu!), `part` (our notes: the stem the note's event came from; humans: None). A chord is
several notes at one start. Nothing here moves or rounds a time.

**Song.** What a score may need besides the chart: the sample rate and length, the audio and
stage 6's onset envelope (loaded lazily, once per song), our tempo map and sections (for our
charts), the set's exact truth where it has one (BMS: `truth_render.json`).

**Scores** are registered by family modules (`difficulty`, `playability`, `musicality`, ...) with
`@metric(...)`. A metric is one function returning several keys, of one kind:
- `chart`: f(notes, song) -> {key: value}. Run on our tiers and on every human chart, so a
  `band` key has the human charts' distribution to compare with;
- `pair`: f(ours, human, song) -> {key: value}. Our tier against one human chart, for each
  pairing (by name and by density);
- `ladder`: f(tiers, humans, song) -> {key: value}. A song's four tiers together (tier ->
  Notes), with the song's human charts;
- `humans`: f(humans, song) -> {key: value}. The human charts alone (ceilings, a rating's
  agreement with the human labels), once per song whatever the variant.

Each key declares a direction:
- `up`, `down`: higher or lower is better;
- `zero`, `one`: nearest that value is best;
- `band`: inside the human charts' 10th to 90th percentile for the same tier;
- `check`: pass or fail (1 or 0);
- `info`: no better value.

Each key also declares a reference, as the plan marks it: `X` exact truth, `H` a human chart,
`B` the human band, `S` our own analysis (self-referential), `I` intrinsic.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import numpy as np

FAMILIES = ("timing", "closeness", "difficulty", "playability", "musicality", "instrument", "cost")
DIRECTIONS = ("up", "down", "zero", "one", "band", "check", "info")
REFS = ("X", "H", "B", "S", "I")
KINDS = ("chart", "pair", "ladder", "humans")
TIERS = ("easy", "normal", "hard", "expert")


# ------------------------------------------------------------------------------------ #
# Notes and songs
# ------------------------------------------------------------------------------------ #


@dataclass
class Notes:
    id: str
    source: str  # "ours" or "human"
    sample_rate: int
    start: np.ndarray  # int64, sorted
    end: np.ndarray  # int64, -1 for a tap
    lane: np.ndarray  # int64, -1 where the chart has no lanes
    beat: list[Fraction | None] | None = None
    end_beat: list[Fraction | None] | None = None
    part: list[str | None] | None = None
    n_lanes: int | None = None  # the chart's lane count (4 for osu!mania 4K and StepMania)
    tier: str | None = None  # ours: our tier; humans: the tier their difficulty's name maps to
    difficulty: str | None = None  # humans: the chart's own difficulty name
    level: float | None = None  # humans: the chart's own level (SM meter, BMS level)
    mode: str | None = None  # humans: the chart's mode ("dance-single", "mania-4k", ...)
    sound: list | None = None  # humans: human.json's `sound` per note (keysound, MIDI note, pitch)
    attrs: list | None = None  # humans: human.json's `attrs` per note (cymbal, open, ...) or None
    instrument: str | None = None  # a part's chart: our instrument name (Clone Hero's mapped)
    piece: str | None = None  # ours: a drum piece's chart

    def __len__(self) -> int:
        return len(self.start)

    @property
    def seconds(self) -> np.ndarray:
        return self.start / self.sample_rate

    @property
    def holds(self) -> np.ndarray:
        return self.end > self.start


@dataclass
class Song:
    item: str
    sample_rate: int
    num_samples: int
    audio_path: Path
    tempo_map: dict | None = None  # ours (chart.json)
    sections: list | None = None  # ours (chart.json)
    truth: dict | None = None  # BMS: truth_render.json
    events: np.ndarray | None = None  # ours: every event's sample (all stems), sorted
    extra: dict = field(default_factory=dict)
    _audio: object = None
    _env: object = None
    _mono: object = None

    def audio(self):
        """The canonical audio (m2m.audio CanonicalAudio), loaded once."""
        if self._audio is None:
            from m2m import audio as audio_io

            self._audio = audio_io.load(self.audio_path)
        return self._audio

    def mono(self) -> np.ndarray:
        """The mono mixdown, computed once."""
        if self._mono is None:
            self._mono = self.audio().mono()
        return self._mono

    def envelope(self):
        """Stage 6's bias-corrected onset envelope of the audio (m2m.stage6), computed once."""
        if self._env is None:
            from m2m import lattice, stage6

            self._env = stage6.onset_envelope(self.audio(), lattice.settings(None))
        return self._env


# ------------------------------------------------------------------------------------ #
# Converters
# ------------------------------------------------------------------------------------ #


def _frac(x) -> Fraction | None:
    return None if x is None else Fraction(x)


# Clone Hero's part names to ours (docs/tracks/H/ch.md: `rhythm` is the bass on the songs that
# chart it; keys play as our piano part, an open question with the coordinator).
HUMAN_PART = {"keys": "piano", "rhythm": "bass"}


def from_human(c: dict, sample_rate: int, tier: str | None = None) -> Notes:
    """One chart of a Tier H item's human.json (formats m2m-human/0.1 and 0.2)."""
    notes = sorted(c["notes"], key=lambda n: (n[0], n[1] if n[1] is not None else -1))
    return Notes(
        id=c["id"],
        source="human",
        sample_rate=sample_rate,
        start=np.array([n[0] for n in notes], dtype=np.int64),
        end=np.array([n[3] if n[3] is not None else -1 for n in notes], dtype=np.int64),
        lane=np.array([n[1] if n[1] is not None else -1 for n in notes], dtype=np.int64),
        beat=[_frac(n[4]) for n in notes],
        end_beat=None,
        sound=[n[5] if len(n) > 5 else None for n in notes],
        attrs=[n[6] if len(n) > 6 else None for n in notes],
        n_lanes=c.get("lanes"),
        tier=tier,
        difficulty=c.get("difficulty"),
        level=c.get("level"),
        mode=c.get("mode"),
        instrument=HUMAN_PART.get(c.get("instrument"), c.get("instrument")),
    )


def ours(doc: dict, chart_id: str) -> Notes:
    """One chart of a canonical chart document (chart.json) by id."""
    chart = next(c for c in doc["charts"] if c["id"] == chart_id)
    return from_ours(chart, doc["events"], doc["tempo_map"], doc["audio"]["sample_rate"])


def whole_song(doc: dict) -> dict[str, Notes]:
    """Our whole-song tiers (charts with no instrument or piece), tier -> Notes."""
    return {
        c["tier"]: from_ours(c, doc["events"], doc["tempo_map"], doc["audio"]["sample_rate"])
        for c in doc["charts"]
        if not c.get("instrument") and not c.get("piece") and c.get("tier") in TIERS
    }


def from_ours(chart: dict, events: list[dict], tempo_map: dict, sample_rate: int) -> Notes:
    """One chart of ours (a canonical chart's `charts[]` entry), its notes at the time a player
    is judged against (its `time_basis`), with exact beats and the event's stem as part."""
    from m2m.timebase import TempoMap, beat_to_fraction

    by_id = {e["id"]: e for e in events}
    tm = TempoMap(tempo_map["anchors"])
    rows = []
    for n in chart["notes"]:
        ev = by_id[n["event"]]
        b = beat_to_fraction(ev["beat"])
        s = tm.grid_sample(b) if chart.get("time_basis") == "grid" else ev["sample"]
        eb = beat_to_fraction(n["end_beat"]) if n.get("end_beat") else None
        e = tm.grid_sample(eb) if eb is not None else -1
        lane = n.get("lane")
        rows.append((int(s), int(e), -1 if lane is None else int(lane), b, eb, ev.get("stem")))
    rows.sort(key=lambda r: (r[0], r[2]))
    lanes = chart.get("lanes")
    n_lanes = lanes.get("count") if isinstance(lanes, dict) else None
    return Notes(
        id=chart["id"],
        source="ours",
        sample_rate=sample_rate,
        start=np.array([r[0] for r in rows], dtype=np.int64),
        end=np.array([r[1] for r in rows], dtype=np.int64),
        lane=np.array([r[2] for r in rows], dtype=np.int64),
        beat=[r[3] for r in rows],
        end_beat=[r[4] for r in rows],
        part=[r[5] for r in rows],
        n_lanes=n_lanes,
        tier=chart.get("tier") or chart["id"].rsplit(".", 1)[-1],
        instrument=chart.get("instrument"),
        piece=chart.get("piece"),
    )


def humans(human_doc: dict, modes: tuple[str, ...] = (), min_notes: int = 16) -> list[Notes]:
    """A Tier H item's human charts in the given modes (all if empty) with at least
    `min_notes` notes in the excerpt, each with the tier its difficulty name maps to
    (m2m.closeness.tier_by_name; None for an unnamed chart)."""
    from m2m.closeness import tier_by_name

    sr = human_doc["sample_rate"]
    out = []
    for c in human_doc["charts"]:
        if (modes and c["mode"] not in modes) or len(c["notes"]) < min_notes:
            continue
        out.append(from_human(c, sr, tier_by_name(c.get("difficulty") or "")))
    return out


def song(set_dir: Path, item: dict, chart_doc: dict | None = None) -> Song:
    """A Tier H item's Song: its canonical audio, and our tempo map and sections when a chart
    document of ours is given. Exact truth (BMS) is attached when the item has it."""
    from m2m.jsonio import read_json

    set_dir = Path(set_dir)
    audio_path = set_dir / item["file"]
    hdoc = read_json(set_dir / item["human"])
    truth_path = audio_path.parent / "truth_render.json"
    return Song(
        item=item["id"],
        sample_rate=hdoc["sample_rate"],
        num_samples=hdoc["num_samples"],
        audio_path=audio_path,
        tempo_map=(chart_doc or {}).get("tempo_map"),
        sections=(chart_doc or {}).get("sections"),
        truth=read_json(truth_path) if truth_path.exists() else None,
    )


# ------------------------------------------------------------------------------------ #
# Registry
# ------------------------------------------------------------------------------------ #


@dataclass(frozen=True)
class Key:
    name: str
    family: str
    direction: str
    ref: str
    headline: bool = False
    doc: str = ""


@dataclass(frozen=True)
class Metric:
    name: str
    family: str
    kind: str
    keys: tuple[Key, ...]
    fn: Callable
    needs: tuple[str, ...] = ()  # NEEDS
    corruption: str = ""  # the corruption test that guards it (tests/test_scorecard_*.py)


REGISTRY: dict[str, Metric] = {}
KEYS: dict[str, Key] = {}


def metric(
    family: str,
    kind: str,
    keys: dict[str, tuple],
    needs: tuple[str, ...] = (),
    corruption: str = "",
    name: str | None = None,
):
    """Register a metric function. `keys`: key -> (direction, ref) or (direction, ref,
    headline) or (direction, ref, headline, doc). A key name is unique across the scorecard."""
    if family not in FAMILIES or kind not in KINDS:
        raise ValueError(f"bad family or kind: {family}, {kind}")
    if any(n not in NEEDS for n in needs):
        raise ValueError(f"unknown needs {needs}")

    def deco(fn: Callable) -> Callable:
        ks = []
        for k, spec in keys.items():
            direction, ref, *rest = spec
            headline = bool(rest[0]) if rest else False
            doc = rest[1] if len(rest) > 1 else ""
            if direction not in DIRECTIONS or ref not in REFS:
                raise ValueError(f"{k}: bad direction or ref {direction}, {ref}")
            if k in KEYS:
                raise ValueError(f"key {k} registered twice")
            key = Key(k, family, direction, ref, headline, doc)
            KEYS[k] = key
            ks.append(key)
        m = Metric(name or fn.__name__, family, kind, tuple(ks), fn, tuple(needs), corruption)
        if m.name in REGISTRY:
            for k in ks:
                del KEYS[k.name]
            raise ValueError(f"metric {m.name} registered twice")
        REGISTRY[m.name] = m
        return fn

    return deco


NEEDS = ("lanes", "beats", "holds", "audio", "tempo_map", "sections", "truth", "events")


def unmet(needs: tuple[str, ...], notes: Notes | None, song: Song) -> list[str]:
    """The needs a metric has that this chart and song cannot meet (the runner then skips the
    metric for it and records why). `lanes`: the chart has lanes; `beats`: every note has an
    exact beat; `holds`: the chart has holds; `audio`: always met; `tempo_map`, `sections`:
    ours; `truth`: the set has exact truth (BMS); `events`: our events' samples."""
    out = []
    for need in needs:
        if need == "lanes":
            ok = notes is not None and bool(notes.n_lanes) and bool(np.all(notes.lane >= 0))
        elif need == "beats":
            ok = (
                notes is not None
                and notes.beat is not None
                and all(b is not None for b in notes.beat)
            )
        elif need == "holds":
            ok = notes is not None and bool(notes.holds.any())
        elif need == "audio":
            ok = True
        elif need in ("tempo_map", "sections", "truth", "events"):
            ok = getattr(song, need) is not None
        else:
            raise ValueError(f"unknown need {need}")
        if not ok:
            out.append(need)
    return out


# ------------------------------------------------------------------------------------ #
# Band scores (ChartGenEval's form, arXiv 2607.12857; docs/tracks/H/scorecard_survey.md)
# ------------------------------------------------------------------------------------ #


def band(values: list[float], lo_q: float = 10.0, hi_q: float = 90.0) -> tuple[float, float] | None:
    """The human band: the 10th and 90th percentiles of the human charts' values."""
    v = [x for x in values if x is not None and np.isfinite(x)]
    if len(v) < 5:
        return None
    return float(np.percentile(v, lo_q)), float(np.percentile(v, hi_q))


def band_score(x: float | None, b: tuple[float, float] | None) -> float | None:
    """1 inside the band; outside, 1 / (1 + d²) with d the distance past the nearer edge over
    half the band's width (ChartGenEval's s(x))."""
    if x is None or b is None:
        return None
    lo, hi = b
    h = (hi - lo) / 2 or 1e-9
    d = (lo - x) / h if x < lo else (x - hi) / h if x > hi else 0.0
    return 1.0 / (1.0 + d * d)
