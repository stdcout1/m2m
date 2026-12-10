"""`m2m audition PKG --map ID`: the click overlay of one map of a beatmap package.

The package counterpart of `m2m.audition` (which renders a tier of a canonical chart), with
the same click, hold tone and release tick (`m2m.audition.overlay`), so a map can be judged by
ear, the per-drum-piece maps included. It only sounds the package's times; it never moves a
note.

Times. A note sounds at its exact `sample` (and a hold ends at its `end_sample`) when the map
carries them (`--detail full`, the default). A map exported with `--detail core` has only
milliseconds: the click then sits at round-half-even(`time_ms` * sample_rate / 1000), within
0.5 ms of the exact sample (the format's stated rounding).

Accents. A note is accented when it is a downbeat: its `beat` lies on a bar line of song.json's
time signatures (the chart audition's rule), or, without `beat`, its time is within
ACCENT_TOL_MS of a song.json beat with `beat_in_bar` 0.

Audio. The package's `audio.file` (or audio given with `audio=`, for a package exported with
`--audio none`), refused unless its decoded PCM matches `audio.pcm_sha256`: a click overlay on
other audio would mislead.
"""

from __future__ import annotations

from bisect import bisect_left
from fractions import Fraction
from pathlib import Path

from m2m import audio as audio_io
from m2m.audition import overlay, write_mix
from m2m.beatmap.loader import Beatmap, Package, load_package
from m2m.timebase import BarGrid, beat_to_fraction

# Without a note's beat, a note this close to a downbeat is accented: the pipeline's on-grid
# snap tolerance (docs/formats/m2m-beatmap.md, notes: `on_grid`).
ACCENT_TOL_MS = 12.0


class PackageAuditionError(ValueError):
    pass


def ms_to_sample(time_ms: int, sample_rate: int) -> int:
    """The sample nearest an integer-ms time: round half to even of time_ms * sr / 1000."""
    return round(Fraction(int(time_ms) * int(sample_rate), 1000))


def note_spans(bm: Beatmap, sample_rate: int) -> tuple[list[int], list[int | None]]:
    """(start sample, end sample or None) of every note, exact where the map has them."""
    starts, ends = [], []
    for n in bm.notes:
        s = n.detail.get("sample")
        starts.append(int(s) if s is not None else ms_to_sample(n.time_ms, sample_rate))
        if n.is_hold:
            e = n.detail.get("end_sample")
            ends.append(int(e) if e is not None else ms_to_sample(n.end_time_ms, sample_rate))
        else:
            ends.append(None)
    return starts, ends


def downbeat_samples(song: dict, sample_rate: int) -> list[int]:
    """Samples of song.json's downbeats (beats with beat_in_bar 0), sorted."""
    out = []
    for b in song.get("beats", []):
        if b.get("beat_in_bar") == 0:
            s = b.get("sample")
            out.append(int(s) if s is not None else ms_to_sample(b["time_ms"], sample_rate))
    return sorted(out)


def note_accents(bm: Beatmap, song: dict, sample_rate: int, starts: list[int]) -> list[bool]:
    """Whether each note is a downbeat (module docstring)."""
    sigs = song.get("tempo", {}).get("time_signatures") or []
    bars = BarGrid(sigs) if sigs else None
    downs = downbeat_samples(song, sample_rate)
    tol = ACCENT_TOL_MS * sample_rate / 1000.0
    out = []
    for n, s in zip(bm.notes, starts, strict=True):
        beat = n.detail.get("beat")
        if beat is not None and bars is not None:
            out.append(bars.is_bar_line(beat_to_fraction(beat)))
            continue
        i = bisect_left(downs, s)
        near = [downs[j] for j in (i - 1, i) if 0 <= j < len(downs)]
        out.append(any(abs(d - s) <= tol for d in near))
    return out


def package_audio(pkg: Package, audio: Path | None = None) -> audio_io.CanonicalAudio:
    """The package's audio (or `audio`), checked against the manifest's timebase."""
    a = pkg.manifest["audio"]
    path = Path(audio) if audio else pkg.audio_path
    if path is None:
        raise PackageAuditionError(
            f"{pkg.root}: the package has no audio (exported with --audio none); give audio "
            "whose decoded PCM matches audio.pcm_sha256"
        )
    if not path.exists():
        raise PackageAuditionError(f"{path} not found")
    loaded = audio_io.load(path)
    if audio_io.pcm_sha256(loaded.pcm) != a["pcm_sha256"]:
        raise PackageAuditionError(f"{path} does not match the package's audio.pcm_sha256")
    if loaded.sample_rate != int(a["sample_rate"]) or loaded.num_samples != int(a["num_samples"]):
        raise PackageAuditionError(f"{path}: sample rate or length differs from the manifest")
    return loaded


def render_map(
    pkg_dir: Path,
    map_id: str,
    out: Path | None = None,
    mode: str = "mix",
    click_db: float = -6.0,
    music_db: float = -3.0,
    hold_db: float = -20.0,
    holds: bool = True,
    audio: Path | None = None,
) -> Path:
    """Render one map of a package as a click overlay; returns the written FLAC's path
    (default: <package>/audition_<map id>.flac)."""
    pkg = load_package(pkg_dir)
    if map_id not in pkg.map_ids():
        raise PackageAuditionError(f"no map {map_id!r} (have {', '.join(pkg.map_ids())})")
    bm = pkg.load_map(map_id)  # checks the map's sha256
    song = pkg.song()
    sound = package_audio(pkg, audio)
    sr = sound.sample_rate
    starts, ends = note_spans(bm, sr)
    accents = note_accents(bm, song, sr, starts)
    hold_spans = [(s, e) for s, e in zip(starts, ends, strict=True) if e is not None]
    clicks = overlay(
        sr,
        sound.num_samples,
        starts,
        accents,
        hold_spans if holds else [],
        click_db=click_db,
        hold_db=hold_db,
    )
    out = Path(out) if out else pkg.root / f"audition_{map_id}.flac"
    return write_mix(out, sound, clicks, mode, music_db)
