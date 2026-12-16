"""Tier H sets: human-made charts with their audio, timed in our canonical samples.

A set lives in `shared/datasets/tier_h_<source>/`: `index.json` and one folder per item with
- `audio.flac`: the item's audio, 16-bit, at the source's own rate: an excerpt of the stage-0
  decode of the chart's audio (or of the mix of its stems, or of a BMS render). Stage 0 decodes
  a FLAC losslessly, so a pipeline run on it keeps these samples, and with them every time;
- `human.json`: every human chart of the song that `modes` selects, notes in samples of
  `audio.flac` (format below);
- `case.json`: source, terms, split, hashes of every input, the convention offset applied and
  the song's own measured offset (a diagnostic, never applied).

**Times (invariant 1).** A note's sample is `round((t + c) * sr) - start`: t its exact time
on the chart's clock (`m2m.human`), c the source's convention offset, start the excerpt's first
sample in the full decode. c is one constant per source and convention, measured on the
set's *train* songs: per song, the lag that best aligns the human onsets with the audio's
onset envelope (stage 6's, bias removed: its peaks are attack starts), and c the median over
songs. Positive c moves the human notes later. Its interval is a bootstrap over songs.

**Split.** Version 1 (2026-12-11): each song train or held out by a hash of its source and
name (30 % held out), fixed before any result was seen. Version 2 (2026-12-13, docs/DECISIONS.md:
the held-out songs had been looked at twice): `splits.json` lists the item ids of every song
built under version 1, all train now; a song not listed is held out from the moment it is built.
The conventions stay measured on version 1's train songs (`convention_keys`), so songs added
later never move them, nor the truth of the items built before.
Version 3 (2026-12-16, track F): train unchanged; the fresh held-out songs of H12/H13, looked at
once in H14, are listed as `seen_once`; the human's second batch of fresh songs is split per set
into two disjoint held-out pools (`pool_of`): A for track O's confirmatory run on the beat level,
B for the next decision about the charts. `sets.assign_pools` fills them once a set is built.

`human.json`: `{"format": "m2m-human/0.2", "sample_rate", "num_samples", "note_fields":
["sample", "lane", "kind", "end_sample", "beat", "sound", "attrs"], "charts": [{"id", "mode",
"difficulty", "level", "lanes", "instrument", "notes": [[...], ...], "slides": [[...], ...]}]}`.
`beat` is the exact rational on the chart's grid as "n/d" (null where the format has none);
`end_sample` is null for taps and is cut at the excerpt's last sample. `sound` is the reader's
(BMS: the keysound file; Clone Hero: the MIDI note or `.chart` value, a vocal note's pitch) and
`attrs` its flags as an object (`cymbal`, `open`, `unpitched`, ...) or null; a tap that has a
release (a short sung note) carries it as `attrs.release_sample`. Notes flagged `slide` (Clone
Hero vocals: a new pitch, no new syllable) are no onsets: they go to `slides`, not `notes`,
which is present only when there are some. Format 0.1 had the first five fields alone; a reader
indexes fields by position, so it reads both.

**Stems.** Where a source ships the parts' own audio (Clone Hero), `stems/<name>.flac` beside
`audio.flac` holds each part over the same samples, named as the pipeline's stems (`drums`,
`bass`, `vocals`, `guitar`, `piano`, `other`), and `audio.flac` is their sum (`mix_parts`).
"""

from __future__ import annotations

import functools
import hashlib
import json
import tempfile
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m import lattice, metrics, stage0, stage6
from m2m.human import READER_VERSION, Chart, frac_str
from m2m.jsonio import read_json, sha256_file, write_json

BUILDER_VERSION = "0.2.0"
HELDOUT_SHARE = 0.3
EXCERPT_S = 60
OFFSET_MAX_LAG_MS = 80.0


SPLITS = Path(__file__).with_name("splits.json")


@functools.cache
def splits() -> dict:
    """The split registry (version 3): {"version", "decided", "rule", "train": {source: [item
    ids]}, "seen_once": {source: [item ids]}, "pools": {"A"|"B": {source: [item ids]}}, ...}."""
    return json.loads(SPLITS.read_text(encoding="utf-8"))


def split_v1(source: str, song_key: str) -> str:
    """Version 1's rule: a hash of the song, 30 % held out (the conventions' songs)."""
    h = int(hashlib.sha256(f"{source}:{song_key}".encode()).hexdigest()[:8], 16)
    return "heldout" if (h % 1000) < HELDOUT_SHARE * 1000 else "train"


def split_of(source: str, song_key: str) -> str:
    """Train if the registry lists the song, else held out: a new song is held out from the
    moment it is built."""
    train = splits()["train"].get(source, ())
    return "train" if item_id(source, song_key) in train else "heldout"


def pool_of(source: str, song_key: str) -> str | None:
    """The held-out pool ("A" or "B") of a song of the second fresh batch (split version 3);
    None for any other song."""
    iid = item_id(source, song_key)
    for name, by_source in splits().get("pools", {}).items():
        if iid in by_source.get(source, ()):
            return name
    return None


def convention_keys(source: str, keys: list[str]) -> list[str]:
    """The songs a set's convention is measured on, frozen at split version 2: those that were
    train under version 1 and are in the registry."""
    listed = set(splits()["train"].get(source, ()))
    return [k for k in keys if item_id(source, k) in listed and split_v1(source, k) == "train"]


def item_id(source: str, song_key: str) -> str:
    return hashlib.sha256(f"{source}:{song_key}".encode()).hexdigest()[:12]


def decode(path: Path, cache_dir: Path) -> tuple[np.ndarray, int, dict]:
    """Stage 0's decode of one audio file, cached by the file's hash."""
    sha = sha256_file(path)
    out = cache_dir / sha[:16]
    meta = stage0.run(path, out, source_sha256=sha)
    pcm, sr = audio_io.read_pcm16(out / stage0.CANONICAL_NAME)
    return pcm, sr, meta


def mix(pcms: list[np.ndarray]) -> np.ndarray:
    """Stems played together from their first samples, summed; scaled down only if it clips."""
    n = max(p.shape[0] for p in pcms)
    ch = max(p.shape[1] for p in pcms)
    acc = np.zeros((n, ch), dtype=np.int64)
    for p in pcms:
        q = p if p.shape[1] == ch else np.repeat(p[:, :1], ch, axis=1)
        acc[: q.shape[0]] += q
    peak = int(np.abs(acc).max()) if acc.size else 0
    if peak > 32767:
        acc = np.round(acc * (32767 / peak)).astype(np.int64)
    return acc.astype(np.int16)


def mix_parts(
    parts: dict[str, list[np.ndarray]],
) -> tuple[np.ndarray, dict[str, np.ndarray], float]:
    """(mix, part stems, gain): each part the sum of its files and the mix the sum of every
    file, all played from their first samples (as `mix`); one gain for all of them, 1 unless
    the mix or a part would clip, so the stems still add up to the mix (within rounding)."""
    pcms = [p for files in parts.values() for p in files]
    n = max(p.shape[0] for p in pcms)
    ch = max(p.shape[1] for p in pcms)
    acc = {}
    for name, files in parts.items():
        a = np.zeros((n, ch), dtype=np.int32)  # up to 65536 int16 files without overflow
        for p in files:
            q = p if p.shape[1] == ch else np.repeat(p[:, :1], ch, axis=1)
            a[: q.shape[0]] += q
        acc[name] = a
    total = sum(acc.values())
    peak = max(int(np.abs(x).max()) for x in [total, *acc.values()])
    gain = min(1.0, 32767 / peak) if peak else 1.0

    def out(x: np.ndarray) -> np.ndarray:
        return (x if gain == 1.0 else np.round(x * gain)).astype(np.int16)

    return out(total), {k: out(v) for k, v in acc.items()}, gain


def onset_samples(
    charts: list[Chart], sample_rate: int, offset_s: Fraction = Fraction(0)
) -> np.ndarray:
    return np.array(
        sorted({round((n.time + offset_s) * sample_rate) for c in charts for n in c.notes}),
        dtype=np.float64,
    )


def song_offset_ms(
    pcm: np.ndarray, sample_rate: int, charts: list[Chart], span: tuple[int, int] | None = None
) -> float | None:
    """Lag (ms) of the human onsets against the audio's attack-start envelope; positive: the
    human notes are late. `span` [a, b) limits it to those samples (the envelope's memory
    grows with the audio: about 2 GB for four minutes at 48 kHz)."""
    lo = 0
    if span is not None:
        lo, hi = max(0, span[0]), min(pcm.shape[0], span[1])
        pcm = pcm[lo:hi]
    a = audio_io.CanonicalAudio(Path("-"), pcm, sample_rate)
    env = stage6.onset_envelope(a, dict(lattice.DEFAULTS))
    s = onset_samples(charts, sample_rate) - lo
    s = s[(s >= 0) & (s < pcm.shape[0])]
    if len(s) < 16:
        return None
    return metrics.anchored_offset_ms(s, env, sample_rate, max_lag_ms=OFFSET_MAX_LAG_MS)


def convention(offsets_ms: list[float]) -> dict:
    v = np.array([x for x in offsets_ms if x is not None], dtype=float)
    if not len(v):
        return {"offset_ms": 0.0, "n_songs": 0}
    rng = np.random.default_rng(0)
    boots = np.median(v[rng.integers(0, len(v), size=(4000, len(v)))], axis=1)
    med = float(np.median(v))
    return {
        "offset_ms": -med,  # applied to the human notes: cancels their measured lag
        "measured_lag_median_ms": med,
        "measured_lag_ci95_ms": [
            float(np.percentile(boots, 2.5)),
            float(np.percentile(boots, 97.5)),
        ],
        "measured_lag_mad_ms": float(np.median(np.abs(v - med))),
        "n_songs": int(len(v)),
    }


def excerpt_window(
    charts: list[Chart],
    sample_rate: int,
    num_samples: int,
    offset_s: Fraction,
    length_s: float = EXCERPT_S,
) -> tuple[int, int]:
    """[start, start + n): `length_s` centred on the middle of the charts' notes."""
    s = onset_samples(charts, sample_rate, offset_s)
    n = min(num_samples, int(round(length_s * sample_rate)))
    if not len(s):
        return 0, n
    mid = (s[0] + s[-1]) / 2
    start = int(round(mid - n / 2))
    start = max(0, min(start, num_samples - n))
    return start, n


KIND = {"tap": "tap", "hold": "hold", "roll": "hold", "lift": "tap"}


def chart_json(c: Chart, sample_rate: int, offset_s: Fraction, start: int, n: int) -> dict:
    notes, slides = [], []
    for x in c.notes:
        s = round((x.time + offset_s) * sample_rate) - start
        if not 0 <= s < n:
            continue
        kind = KIND.get(x.kind, x.kind)
        attrs = dict(x.attrs)
        e = None
        if x.end_time is not None:
            e = min(n - 1, round((x.end_time + offset_s) * sample_rate) - start)
            if e <= s:
                e = None
            elif kind != "hold":  # a release that is no hold (a short sung note)
                attrs["release_sample"], e = e, None
        row = [s, x.lane, kind, e, frac_str(x.beat), x.sound, attrs or None]
        (slides if attrs.get("slide") == "1" else notes).append(row)
    extra = {"slides": slides} if slides else {}
    return {
        "id": c.id,
        "mode": c.mode,
        "difficulty": c.difficulty,
        "level": c.level,
        "lanes": c.lanes,
        "instrument": c.instrument,
        "file": c.file,
        "notes_in_song": len(c.notes),
        "warnings": c.warnings[:20],
        "notes": notes,
        **extra,
    }


def write_item(
    out: Path,
    *,
    dataset: str,
    source: str,
    song_key: str,
    pcm: np.ndarray,
    sample_rate: int,
    charts: list[Chart],
    offset_ms: float,
    song_offset: float | None,
    terms: str,
    inputs: dict[str, str],
    extra: dict | None = None,
    length_s: float = EXCERPT_S,
) -> dict:
    offset_s = Fraction(offset_ms).limit_denominator(10**6) / 1000
    start, n = excerpt_window(charts, sample_rate, pcm.shape[0], offset_s, length_s)
    piece = pcm[start : start + n]
    out.mkdir(parents=True, exist_ok=True)
    audio_io.write_flac16(out / "audio.flac", piece, sample_rate)
    human = {
        "format": "m2m-human/0.2",
        "sample_rate": sample_rate,
        "num_samples": int(n),
        "pcm_sha256": audio_io.pcm_sha256(piece),
        "note_fields": ["sample", "lane", "kind", "end_sample", "beat", "sound", "attrs"],
        "charts": [chart_json(c, sample_rate, offset_s, start, n) for c in charts],
    }
    write_json(out / "human.json", human)
    case = {
        "dataset": dataset,
        "tier": "H",
        "source": source,
        "song": song_key,
        "split": split_of(source, song_key),
        **({"pool": pool} if (pool := pool_of(source, song_key)) else {}),
        "terms": terms,
        "reader_version": READER_VERSION,
        "builder_version": BUILDER_VERSION,
        "inputs_sha256": inputs,
        "source_pcm_sha256": audio_io.pcm_sha256(pcm),
        "excerpt": {
            "start_sample": int(start),
            "num_samples": int(n),
            "source_num_samples": int(pcm.shape[0]),
            "sample_rate": sample_rate,
        },
        "convention_offset_ms": offset_ms,
        "song_measured_lag_ms": song_offset,
        **(extra or {}),
    }
    write_json(out / "case.json", case)
    return case


def write_index(root: Path, dataset: str, cases: dict[str, dict], meta: dict) -> None:
    items = [
        {
            "id": k,
            "file": f"{k}/audio.flac",
            "human": f"{k}/human.json",
            "case": k,
            "variant": "mix",
            "split": v["split"],
            **({"pool": v["pool"]} if v.get("pool") else {}),
            "song": v["song"],
        }
        for k, v in sorted(cases.items())
    ]
    write_json(root / "index.json", {"dataset": dataset, "tier": "H", **meta, "items": items})


def load_item(root: Path, item: str) -> tuple[dict, dict]:
    return read_json(root / item / "human.json"), read_json(root / item / "case.json")


def tmpdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="h-build-"))
