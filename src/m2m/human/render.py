"""Render a keysounded BMS chart to PCM, sample-exact (track H's tightest human target).

A BMS chart has no audio file: each note and each BGM object (channel 01) triggers its own
keysound. Rendering them ourselves puts every sound at a known sample, so a played note's time
in the render is exact, and the chart says which sounds the composer put on keys.

**Keysounds.** Each `#WAV` file is found case-blind, `\\` read as `/`. If the name as written is
missing, the same stem with `.ogg`, `.wav`, `.flac`, `.mp3`, `.m4a` (in that order) is tried,
as players do: BMS packages often name `.wav` files that ship as `.ogg`. Bemuse's own loader
tries `.ogg`, `.m4a`, `.flac`, `.mp3`, then the name (`bemuse/src/game/loaders/
samples-loader.js`). Every kind of fallback is counted, and so is every missing file. Each
keysound used is decoded once with stage 0's ffmpeg and arguments (`m2m.stage0.decode_args`:
16-bit, own rate and channels, no resampling), cached by the file's SHA-256, the ffmpeg version
and the arguments.

**Rate and channels.** The render's rate is the most common rate among the keysounds it uses
(ties: the higher). A keysound at another rate is resampled with `scipy.signal.resample_poly`
(polyphase FIR, Kaiser window, beta 5): its filter is symmetric and its delay is removed, so
input sample 0 stays at output sample 0 (`click_delay_samples` measures it on a click; the
tests hold it under 0.01 sample). The render has 2 channels if any keysound is stereo (a mono
keysound feeds both at full level), else 1. More than 2 channels: the first two are kept.

**Placement.** A sound whose chart time is t starts at sample `round(t * rate)` (exact
rational time; ties to even): its first decoded sample lands there. BGM and played notes both
sound, as in autoplay; a long note sounds its keysound once, at its start (the reader gives
no sound for a long note's end, nor for an `#LNOBJ` end). Invisible notes (31-49) and mines
are silent. **A new start of the same keysound id cuts the previous one** at the new start's
sample, without a fade: Bemuse's `WaveFactory` stops the old instance of an id when it plays it
again (`bemuse/src/game/audio/wave-factory.js`, `_stopOldExclusiveSound`), as other BMS
players do; ids that name the same file do not cut each other. Two starts of one id at one
sample leave one sound. `#VOLWAV` and per-player volume are ignored (one gain for the song).

**Level.** Sounds are summed in float64; if the sum would clip, the whole render is scaled by
one gain so its peak is 32767/32768; then it is rounded to 16-bit. One gain for the song
moves no time.

**Attack.** Per keysound, on its own decoded samples: the first sample whose absolute value
(the largest over channels) reaches `ATTACK_DB` (-30 dB) relative to the keysound's own peak,
moved to the render's rate by `round(k * rate / own rate)` for a resampled keysound (measured
after resampling it would sit early by the filter's pre-ringing, 7 samples on a step). An
event's attack sample is its start plus that offset, or None if the keysound is silent or the
event is cut before its attack. A truth key can use the note's sample (where the keysound
starts) or its attack (where it is heard).
"""

from __future__ import annotations

import math
import os
import subprocess
import tempfile
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from m2m import audio as audio_io
from m2m import stage0
from m2m.human.bemusepack import BemusePack
from m2m.human.bms import BmsSong
from m2m.jsonio import sha256_bytes, sha256_file, sha256_json

RENDER_VERSION = "0.1.0"
ATTACK_DB = -30.0
FALLBACK_EXTS = (".ogg", ".wav", ".flac", ".mp3", ".m4a")
RESAMPLE = "scipy.signal.resample_poly, window ('kaiser', 5.0), delay compensated (zero phase)"
CUT_RULE = "a new start of the same keysound id cuts the previous one at that sample, no fade"


def name_key(written: str | None) -> str | None:
    """A keysound name compared across charts: case-blind, `/` separators, no extension."""
    if written is None:
        return None
    n = written.strip().replace("\\", "/").lower()
    while n.startswith("./"):
        n = n[2:]
    stem, dot, ext = n.rpartition(".")
    return stem if dot and stem and "/" not in ext else n


def _resolve(written: str, lookup) -> tuple[str | None, str]:
    """(stored name, how): how is exact, case, extension or missing."""
    n = written.strip().replace("\\", "/")
    while n.startswith("./"):
        n = n[2:]
    hit = lookup(n)
    if hit is not None:
        return hit, ("exact" if hit == n else "case")
    stem, dot, ext = n.rpartition(".")
    has_ext = bool(dot and stem and "/" not in ext)
    base = stem if has_ext else n
    for e in FALLBACK_EXTS:
        if has_ext and "." + ext.lower() == e:
            continue
        hit = lookup(base + e)
        if hit is not None:
            return hit, "extension"
    return None, "missing"


class NoKeysounds(ValueError):
    """A chart none of whose keysounds decodes: there is nothing to render."""


class FolderKeysounds:
    """Keysounds as files in a song folder (BMS packages, OutFox Serenity)."""

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self._index: dict[str, Path] = {}
        for p in sorted(self.root.rglob("*")):
            if p.is_file():
                self._index.setdefault(p.relative_to(self.root).as_posix().lower(), p)

    def _lookup(self, n: str) -> str | None:
        p = self._index.get(n.lower())
        return p.relative_to(self.root).as_posix() if p is not None else None

    def resolve(self, written: str) -> tuple[str | None, str]:
        return _resolve(written, self._lookup)

    def sha256(self, stored: str) -> str:
        return sha256_file(self.root / stored)

    def path(self, stored: str, tmp: Path) -> Path:
        return self.root / stored


class PackKeysounds:
    """Keysounds in Bemuse's archives (`m2m.human.bemusepack`)."""

    def __init__(self, pack: BemusePack):
        self.pack = pack

    def _lookup(self, n: str) -> str | None:
        f = self.pack.find(n)
        return f.name if f is not None and self.pack.chunk_available(f.chunk) else None

    def resolve(self, written: str) -> tuple[str | None, str]:
        return _resolve(written, self._lookup)

    def sha256(self, stored: str) -> str:
        return sha256_bytes(self.pack.read(stored))

    def path(self, stored: str, tmp: Path) -> Path:
        out = tmp / (sha256_bytes(stored.encode())[:16] + Path(stored).suffix)
        out.write_bytes(self.pack.read(stored))
        return out


def decode_cached(path: Path, sha: str, cache: Path) -> tuple[np.ndarray, int]:
    """Stage 0's decode of one keysound file (int16, own rate and channels), cached."""
    key = sha256_json(
        {
            "sha256": sha,
            "decoder": stage0.ffmpeg_version(),
            "args": stage0.decode_args("SOURCE", "OUT.flac"),
        }
    )
    out = cache / key[:2] / f"{key}.flac"
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(f"{key}.{os.getpid()}.{threading.get_ident()}.tmp.flac")
        proc = subprocess.run(
            [stage0.ffmpeg_bin(), *stage0.decode_args(str(path), str(tmp))],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not tmp.exists():
            tmp.unlink(missing_ok=True)
            raise stage0.DecodeError(proc.stderr.strip()[-300:])
        os.replace(tmp, out)
    info = sf.info(str(out))
    if 0 < info.frames < 2**62:
        return audio_io.read_pcm16(out)
    # No frames, or a header that leaves the length unknown (ffmpeg's FLAC of a keysound that
    # decodes to nothing): libsndfile cannot seek in it, so ffmpeg reads it as raw s16le.
    raw = subprocess.run(
        [stage0.ffmpeg_bin(), "-nostdin", "-v", "error", "-i", str(out), "-f", "s16le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    pcm = np.frombuffer(raw, dtype="<i2").reshape(-1, info.channels).astype(np.int16)
    return np.ascontiguousarray(pcm), int(info.samplerate)


def to_rate(x: np.ndarray, src: int, dst: int) -> np.ndarray:
    """Resample float (n, ch) from src to dst Hz without delay (module docstring)."""
    if src == dst or x.shape[0] == 0:
        return x
    g = math.gcd(src, dst)
    return resample_poly(x, dst // g, src // g, axis=0)


def click_delay_samples(src: int, dst: int, n: int = 8000) -> float:
    """Delay (output samples) that `to_rate` adds to a click. The click sits at an input sample
    whose output position is an integer (a multiple of src / gcd), so a delay-free resampler
    gives a response symmetric about that sample; the delay is the centroid of the response's
    main lobe (+-2 samples) minus that position."""
    g = math.gcd(src, dst)
    step = src // g
    at = step * max(1, (n // 4) // step)
    x = np.zeros((max(n, 2 * at), 1))
    x[at, 0] = 1.0
    y = to_rate(x, src, dst)[:, 0]
    pos = at * dst // src
    w = np.arange(pos - 2, pos + 3)
    return float(np.sum(w * y[w]) / np.sum(y[w])) - pos


def attack_offset(x: np.ndarray, level_db: float = ATTACK_DB) -> tuple[int | None, float]:
    """(first sample reaching level_db below the peak, peak in dBFS), on float (n, ch)."""
    if x.size == 0:
        return None, -math.inf
    a = np.max(np.abs(x), axis=1)
    peak = float(a.max())
    if peak <= 0:
        return None, -math.inf
    k = int(np.argmax(a >= peak * 10 ** (level_db / 20)))
    return k, 20 * math.log10(peak)


@dataclass
class Keysound:
    name: str  # stored name (file in the folder or in the pack)
    sha256: str
    rate: int  # the file's own rate
    channels: int
    length: int  # samples at the render's rate
    resampled_from: int | None
    attack: int | None  # samples from the keysound's start, at the render's rate
    peak_db: float


@dataclass
class RenderEvent:
    sample: int  # where the keysound's first sample lands
    attack: int | None  # sample of its attack, or None (silent, missing, cut before it)
    keysound: str | None  # stored name, None when missing
    written: str | None  # the #WAV name as written, None when the id has no #WAV
    wav: str  # the chart's id
    kind: str  # bgm | played
    channel: str
    beat: Fraction
    end: int  # first sample after it stops sounding
    cut: bool  # stopped by a new start of its id


@dataclass
class Render:
    pcm: np.ndarray  # int16 (num_samples, channels)
    sample_rate: int
    events: list[RenderEvent]
    keysounds: dict[str, Keysound]
    gain: float
    stats: dict = field(default_factory=dict)

    def rules(self) -> dict:
        return {
            "render_version": RENDER_VERSION,
            "placement": "round(time * rate), exact rational time, ties to even",
            "rate": "most common keysound rate (ties: higher)",
            "resample": RESAMPLE,
            "cut": CUT_RULE,
            "attack_level_db": ATTACK_DB,
            "fallback_extensions": list(FALLBACK_EXTS),
            "decode": "m2m.stage0.decode_args (ffmpeg, 16-bit, own rate and channels)",
            "decoder": stage0.ffmpeg_version(),
        }


def render(
    song: BmsSong,
    keysounds: FolderKeysounds | PackKeysounds,
    cache: str | Path,
    *,
    workers: int = 6,
    attack_db: float = ATTACK_DB,
) -> Render:
    cache = Path(cache)
    raw = [(s, "bgm") for s in song.bgm] + [(s, "played") for s in song.played]
    stats: Counter = Counter()
    stats["events_bgm"] = len(song.bgm)
    stats["events_played"] = len(song.played)

    # Resolve every written name once.
    written_of = {s.wav: song.wavs.get(s.wav) for s, _ in raw}
    resolved: dict[str, tuple[str | None, str]] = {}
    for w in sorted({w for w in written_of.values() if w is not None}):
        resolved[w] = keysounds.resolve(w)
    how = Counter(h for _, h in resolved.values())
    stats["ids_undefined"] = sum(1 for w in written_of.values() if w is None)
    stats["events_id_undefined"] = sum(1 for s, _ in raw if written_of[s.wav] is None)
    stats["names_exact"] = how["exact"]
    stats["names_case_fallback"] = how["case"]
    stats["names_extension_fallback"] = how["extension"]
    stats["names_missing"] = how["missing"]
    stats["events_file_missing"] = sum(
        1
        for s, _ in raw
        if written_of[s.wav] is not None and resolved[written_of[s.wav]][0] is None
    )

    # Decode each keysound used, once.
    stored = sorted({r for r, _ in resolved.values() if r is not None})
    decoded: dict[str, tuple[np.ndarray, int, str]] = {}
    failed: list[str] = []
    with tempfile.TemporaryDirectory(prefix="m2m-ks-") as tmpd:
        tmp = Path(tmpd)

        def one(name: str):
            sha = keysounds.sha256(name)
            try:
                pcm, sr = decode_cached(keysounds.path(name, tmp), sha, cache)
            except stage0.DecodeError:
                return name, None
            return name, (pcm, sr, sha)

        with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
            for name, r in ex.map(one, stored):
                if r is None:
                    failed.append(name)
                else:
                    decoded[name] = r
    if isinstance(keysounds, PackKeysounds):
        keysounds.pack.release()
    stats["keysounds_used"] = len(stored)
    stats["keysounds_undecodable"] = len(failed)
    rates = Counter(sr for _, sr, _ in decoded.values())
    chans = Counter(int(p.shape[1]) for p, _, _ in decoded.values())
    if not rates:
        raise NoKeysounds("no keysound could be decoded")
    rate = max(rates, key=lambda r: (rates[r], r))
    out_ch = min(2, max(chans))
    stats["keysounds_empty"] = sum(1 for p, _, _ in decoded.values() if p.shape[0] == 0)
    stats["keysounds_resampled"] = sum(1 for _, sr, _ in decoded.values() if sr != rate)

    ks: dict[str, Keysound] = {}
    audio: dict[str, np.ndarray] = {}
    for name in sorted(decoded):
        pcm, sr, sha = decoded.pop(name)  # one copy at a time
        x = pcm[:, :out_ch].astype(np.float32) / np.float32(32768)
        if x.shape[1] < out_ch:
            x = np.repeat(x[:, :1], out_ch, axis=1)
        # The attack is measured on the file's own samples, then moved to the render's rate:
        # a resampler's pre-ringing would otherwise put it a few samples early.
        att, peak_db = attack_offset(x, attack_db)
        if att is not None and sr != rate:
            att = round(Fraction(att * rate, sr))
        x = to_rate(x, sr, rate).astype(np.float32, copy=False)
        audio[name] = x
        ks[name] = Keysound(
            name,
            sha,
            sr,
            int(pcm.shape[1]),
            int(x.shape[0]),
            sr if sr != rate else None,
            att,
            peak_db,
        )

    # Place, cut, mix.
    placed = sorted(
        ((round(s.time * rate), s.channel, i, s, kind) for i, (s, kind) in enumerate(raw)),
        key=lambda e: (e[0], e[1], e[2]),
    )
    events: list[RenderEvent] = []
    last_of_id: dict[str, int] = {}
    for sample, ch, _, s, kind in placed:
        w = written_of[s.wav]
        name = resolved[w][0] if w is not None else None
        length = audio[name].shape[0] if name in audio else 0
        ev = RenderEvent(sample, None, name, w, s.wav, kind, ch, s.beat, sample + length, False)
        k = last_of_id.get(s.wav)
        if k is not None and events[k].end > sample:
            events[k].end = sample
            events[k].cut = True
        last_of_id[s.wav] = len(events)
        events.append(ev)
    for ev in events:
        a = ks[ev.keysound].attack if ev.keysound in ks else None
        if a is not None and ev.sample + a < ev.end:
            ev.attack = ev.sample + a
    stats["events_cut"] = sum(ev.cut for ev in events)
    stats["events_cut_before_attack"] = sum(
        1
        for ev in events
        if ev.cut and ev.keysound in ks and ks[ev.keysound].attack is not None and ev.attack is None
    )
    stats["events_before_zero"] = sum(1 for ev in events if ev.sample < 0)

    n = max([ev.end for ev in events if ev.end > ev.sample] + [1])
    acc = np.zeros((n, out_ch), dtype=np.float64)
    for ev in events:
        if ev.keysound not in audio or ev.end <= max(ev.sample, 0):
            continue
        a, b = max(ev.sample, 0), ev.end
        acc[a:b] += audio[ev.keysound][a - ev.sample : b - ev.sample]
    peak = float(np.abs(acc).max()) if acc.size else 0.0
    limit = 32767 / 32768
    gain = 1.0 if peak <= limit else limit / peak
    pcm16 = np.clip(np.round(acc * (gain * 32768)), -32768, 32767).astype(np.int16)
    stats["peak_before_gain_dbfs"] = round(20 * math.log10(peak), 3) if peak > 0 else None
    out = Render(pcm16, rate, events, ks, gain, dict(stats))
    out.stats.update(
        {
            "sample_rate": rate,
            "channels": out_ch,
            "rates": {str(k): v for k, v in sorted(rates.items())},
            "keysound_channels": {str(k): v for k, v in sorted(chans.items())},
            "undecodable": failed[:20],
            "missing": sorted(w for w, (r, _) in resolved.items() if r is None)[:20],
        }
    )
    return out
