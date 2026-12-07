"""Stage 0: decode the input once into the canonical FLAC (handoff, "Stage notes").

The canonical file's sample 0 is the time origin for everything downstream. Nothing else
in the pipeline opens the source file. Decoding uses the ffmpeg pinned by flake.lock
($M2M_FFMPEG in the dev shell); its exact version and command go into the chart.

- 16-bit FLAC at the source's sample rate and channel count; no resampling, no dither
  (swresample's default), first audio stream only, no metadata, bit-exact muxing so the
  file's bytes depend only on the samples and the ffmpeg version.
- Loudness (EBU R128) is measured for later normalisation of a separator's input copy.
  The canonical file is never modified.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
from functools import cache
from pathlib import Path

from m2m import audio as audio_io
from m2m.jsonio import sha256_bytes, sha256_file, sha256_json

CANONICAL_NAME = "audio.flac"


class DecodeError(RuntimeError):
    pass


def ffmpeg_bin() -> str:
    path = os.environ.get("M2M_FFMPEG") or shutil.which("ffmpeg")
    if not path:
        raise DecodeError("ffmpeg not found: enter the dev shell (direnv) or set M2M_FFMPEG")
    return path


def ffprobe_bin() -> str:
    path = os.environ.get("M2M_FFPROBE") or shutil.which("ffprobe")
    if not path:
        raise DecodeError("ffprobe not found: enter the dev shell (direnv) or set M2M_FFPROBE")
    return path


@cache
def ffmpeg_version(binary: str | None = None) -> str:
    """'ffmpeg 9.0.2' from the first line of `ffmpeg -version`."""
    out = subprocess.run(
        [binary or ffmpeg_bin(), "-hide_banner", "-version"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    m = re.match(r"ffmpeg version (\S+)", out)
    if not m:
        raise DecodeError(f"cannot parse ffmpeg version from: {out[:200]!r}")
    return f"ffmpeg {m.group(1)}"


@cache
def ffmpeg_license(binary: str | None = None) -> str:
    out = subprocess.run(
        [binary or ffmpeg_bin(), "-hide_banner", "-version"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    gpl = "--enable-gpl" in out
    v3 = "--enable-version3" in out
    if gpl:
        return "GPL-3.0-or-later" if v3 else "GPL-2.0-or-later"
    return "LGPL-3.0-or-later" if v3 else "LGPL-2.1-or-later"


def decode_args(source_name: str, out_name: str) -> list[str]:
    """The ffmpeg arguments, without the binary. Recorded verbatim in the chart."""
    return [
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        source_name,
        "-map",
        "0:a:0",
        "-map_metadata",
        "-1",
        "-c:a",
        "flac",
        "-sample_fmt",
        "s16",
        "-fflags",
        "+bitexact",
        "-flags:a",
        "+bitexact",
        out_name,
    ]


def probe(source: Path) -> dict:
    """Facts about the source's first audio stream, for the record."""
    out = subprocess.run(
        [
            ffprobe_bin(),
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_name,sample_rate,channels,bit_rate:format=format_name,duration",
            "-of",
            "json",
            str(source),
        ],
        capture_output=True,
        text=True,
    )
    if out.returncode != 0:
        raise DecodeError(f"ffprobe failed on {source}: {out.stderr.strip()}")
    info = json.loads(out.stdout)
    streams = info.get("streams") or []
    if not streams:
        raise DecodeError(f"{source} has no audio stream")
    s, f = streams[0], info.get("format", {})

    def num(v, kind):
        try:
            return kind(v)
        except (TypeError, ValueError):
            return None

    return {
        "codec": s.get("codec_name"),
        "sample_rate": num(s.get("sample_rate"), int),
        "channels": num(s.get("channels"), int),
        "bit_rate": num(s.get("bit_rate"), int),
        "format": f.get("format_name"),
        "duration_s": num(f.get("duration"), float),
    }


def loudness(flac: Path) -> dict:
    """Integrated loudness, loudness range and true peak via ffmpeg's ebur128 filter."""
    out = subprocess.run(
        [
            ffmpeg_bin(),
            "-nostdin",
            "-hide_banner",
            "-nostats",
            "-i",
            str(flac),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    )
    if out.returncode != 0:
        raise DecodeError(f"loudness measurement failed: {out.stderr[-500:]}")
    summary = out.stderr[out.stderr.rfind("Summary:") :]

    def field(label: str) -> float | None:
        m = re.search(rf"{label}:\s+(-?inf|-?\d+(?:\.\d+)?)", summary)
        if not m or "inf" in m.group(1):
            return None
        return float(m.group(1))

    return {
        "integrated_lufs": field("I"),
        "loudness_range_lu": field("LRA"),
        "true_peak_dbtp": field("Peak"),
        "method": "ffmpeg ebur128 (EBU R128), peak=true",
    }


def code_sha256() -> str:
    return sha256_file(Path(__file__))


def cache_key(source_sha256: str) -> str:
    return sha256_json(
        {
            "stage": "audio",
            "source_sha256": source_sha256,
            "decoder": ffmpeg_version(),
            "args": decode_args("SOURCE", CANONICAL_NAME),
            "code": code_sha256(),
        }
    )


def run(source: Path, out_dir: Path, source_sha256: str | None = None, force: bool = False) -> dict:
    """Decode `source` into out_dir/audio.flac and write out_dir/audio.json. Cached by hash."""
    source = Path(source)
    out_dir = Path(out_dir)
    source_sha256 = source_sha256 or sha256_file(source)
    key = cache_key(source_sha256)
    meta_path = out_dir / "audio.json"
    flac_path = out_dir / CANONICAL_NAME

    if not force and meta_path.exists() and flac_path.exists():
        from m2m.jsonio import read_json

        meta = read_json(meta_path)
        if meta.get("cache_key") == key and meta.get("flac_sha256") == sha256_file(flac_path):
            return meta

    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / (CANONICAL_NAME + ".tmp.flac")
    tmp.unlink(missing_ok=True)
    binary = ffmpeg_bin()
    args = decode_args(str(source), str(tmp))
    proc = subprocess.run([binary, *args], capture_output=True, text=True)
    if proc.returncode != 0:
        tmp.unlink(missing_ok=True)
        raise DecodeError(f"ffmpeg could not decode {source}: {proc.stderr.strip()}")
    os.replace(tmp, flac_path)

    pcm, sample_rate = audio_io.read_pcm16(flac_path)
    if pcm.shape[0] == 0:
        raise DecodeError(f"{source} decoded to zero samples")
    stream = probe(source)
    recorded_cmd = shlex.join(["ffmpeg", *decode_args(source.name, CANONICAL_NAME)])

    meta = {
        "audio": {
            "canonical_file": CANONICAL_NAME,
            "pcm_sha256": audio_io.pcm_sha256(pcm),
            "sample_rate": sample_rate,
            "channels": int(pcm.shape[1]),
            "num_samples": int(pcm.shape[0]),
            "source": {
                "filename": source.name,
                "sha256": source_sha256,
                "codec": stream["codec"] or "unknown",
                "decoder": ffmpeg_version(),
                "decode_command": recorded_cmd,
            },
        },
        "song_id": source_sha256[:16],
        "source_stream": stream,
        "loudness": loudness(flac_path),
        "decoder": {
            "name": "FFmpeg",
            "version": ffmpeg_version(),
            "license": ffmpeg_license(),
            "binary_sha256": sha256_bytes(Path(binary).resolve().read_bytes()),
        },
        "cache_key": key,
        "flac_sha256": sha256_file(flac_path),
    }
    from m2m.jsonio import write_json

    write_json(meta_path, meta)
    return meta
