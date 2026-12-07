"""`m2m structreview`: a picture and a text summary of a chart's structure, for a human.

For songs without ground truth (Tier C) the track R brief asks for a per-song text summary
and an image of the self-similarity matrix with boundaries. Given a pipeline output
directory (audio.flac + chart.json), this recomputes the bar features and similarity of
`bars_selfsim` on the chart's own tempo map, and writes:

  structure.png   the bar self-similarity matrix (brighter = more similar), section
                  boundaries as lines, a colour strip per repeat cluster along the top and
                  left, and beneath it the boundary novelty (white) and bar intensity
                  (orange) curves, one column per bar
  structure.svg   the same image with section labels, bar numbers and times
  structure.txt   one line per section (bars, time, label, cluster, intensity,
                  confidence), the strongest off-diagonal repeats, and warnings

No plotting library: the PNG is written with zlib, the SVG embeds it.
"""

from __future__ import annotations

import base64
import struct
import zlib
from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m import structure as st
from m2m.jsonio import read_json
from m2m.timebase import beat_to_fraction

PALETTE = [
    (230, 159, 0),
    (86, 180, 233),
    (0, 158, 115),
    (240, 228, 66),
    (0, 114, 178),
    (213, 94, 0),
    (204, 121, 167),
    (160, 160, 160),
]


def write_png(path: Path, rgb: np.ndarray) -> None:
    """8-bit RGB PNG from an (h, w, 3) uint8 array."""
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    Path(path).write_bytes(png)


def _mmss(seconds: float) -> str:
    m, s = divmod(max(seconds, 0.0), 60)
    return f"{int(m)}:{s:04.1f}"


def _colormap(x: np.ndarray) -> np.ndarray:
    """Dark blue -> teal -> yellow, for values in [0, 1]."""
    stops = np.array([[10, 12, 40], [30, 70, 120], [40, 150, 140], [180, 210, 80], [250, 240, 140]])
    x = np.clip(x, 0, 1) * (len(stops) - 1)
    i = np.minimum(x.astype(int), len(stops) - 2)
    t = (x - i)[..., None]
    return ((1 - t) * stops[i] + t * stops[i + 1]).astype(np.uint8)


def analyse_output(out_dir: Path, params: dict | None = None) -> dict:
    from m2m.backends.structure_selfsim import BarsSelfSim, analyse
    from m2m.stages import StageInputs

    chart = read_json(out_dir / "chart.json")
    audio = audio_io.load(out_dir / chart["audio"]["canonical_file"])
    inp = StageInputs(
        audio=audio,
        audio_meta={},
        work_dir=out_dir,
        tempo_map=chart["tempo_map"],
        events=chart["events"],
    )
    a = analyse(inp, {**BarsSelfSim.defaults, **(params or {})})
    a["chart"] = chart
    a["sr"] = audio.sample_rate
    return a


def render(out_dir: Path, scale: int | None = None) -> dict[str, Path]:
    out_dir = Path(out_dir)
    a = analyse_output(out_dir)
    chart, bars, S, nov, bar_int, sr = (
        a["chart"],
        a["bars"],
        a["sims"]["all"],
        a["novelty"]["all"],
        a["bar_int"],
        a["sr"],
    )
    n = bars.n
    scale = scale or max(4, min(12, 720 // max(n, 1)))
    sections = chart["sections"]
    # Section of each bar (by bar-line beat), cluster colours
    starts = [beat_to_fraction(s["start_beat"]) for s in sections]
    bar_sec = []
    for i in range(n):
        b = bars.lines[i]
        k = max([j for j, s0 in enumerate(starts) if s0 <= b], default=None)
        bar_sec.append(k)
    clusters = sorted({s["repeat_cluster"] for s in sections if s.get("repeat_cluster")})
    colour = {c: PALETTE[i % len(PALETTE)] for i, c in enumerate(clusters)}
    cuts = sorted({i for i in range(n) if i == 0 or bar_sec[i] != bar_sec[i - 1]} | {n})

    strip, gap, curve_h = 3 * scale // 2 + 2, 4, 60
    size = n * scale
    W, H = strip + size, strip + size + gap + curve_h
    img = np.zeros((H, W, 3), dtype=np.uint8)
    # Contrast stretched to this song: 5th percentile of non-silent pairs -> dark, 1 -> bright.
    live = ~a["features"].silent
    lo = float(np.percentile(S[np.ix_(live, live)], 5)) if live.sum() > 1 else 0.0
    Sv = np.clip((S - lo) / max(1.0 - lo, 1e-6), 0, 1)
    img[strip : strip + size, strip:] = np.kron(
        _colormap(Sv), np.ones((scale, scale, 1), dtype=np.uint8)
    )
    for i in range(n):
        k = bar_sec[i]
        c = sections[k].get("repeat_cluster") if k is not None else None
        rgb = colour.get(c, (60, 60, 60))
        img[: strip - 2, strip + i * scale : strip + (i + 1) * scale] = rgb
        img[strip + i * scale : strip + (i + 1) * scale, : strip - 2] = rgb
    for c in cuts:
        x = strip + min(c * scale, size - 1)
        img[strip : strip + size, x] = (255, 60, 60)
        img[strip + min(c * scale, size - 1), strip:] = (255, 60, 60)
    # Curves: novelty (white bars) and intensity (orange line), one column per bar
    y0 = strip + size + gap
    nv = np.clip(nov / max(np.max(nov), 1e-9), 0, 1)
    bi = (bar_int - bar_int.min()) / (np.ptp(bar_int) or 1.0)
    for i in range(n + 1):
        h = int(round(nv[i] * (curve_h - 2)))
        x = strip + min(i * scale, size - 1)
        img[y0 + curve_h - h : y0 + curve_h, x] = (230, 230, 230)
    for i in range(n):
        y = y0 + curve_h - 1 - int(round(bi[i] * (curve_h - 2)))
        img[y : y + 2, strip + i * scale : strip + (i + 1) * scale] = (250, 150, 30)

    png = out_dir / "structure.png"
    write_png(png, img)

    # SVG with labels
    pad_l, pad_t, pad_r, pad_b = 60, 30, 160, 40
    b64 = base64.b64encode(png.read_bytes()).decode("ascii")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W + pad_l + pad_r}" '
        f'height="{H + pad_t + pad_b}" font-family="sans-serif" font-size="11">',
        '<rect width="100%" height="100%" fill="#111"/>',
        f'<image x="{pad_l}" y="{pad_t}" width="{W}" height="{H}" href="data:image/png;base64,{b64}"/>',
    ]
    for k, s in enumerate(sections):
        a0 = next((i for i in range(n) if bar_sec[i] == k), None)
        if a0 is None:
            continue
        y = pad_t + strip + a0 * scale + 10
        t = bars.bounds[a0] / sr
        txt = f"{s['label']} {s.get('repeat_cluster') or '-'} I={s.get('intensity', 0):.2f}"
        parts.append(
            f'<text x="{pad_l + W + 6}" y="{y}" fill="#ddd">bar {a0} {_mmss(t)} {txt}</text>'
        )
    for i in range(0, n + 1, 8):
        x = pad_l + strip + i * scale
        parts.append(f'<text x="{x}" y="{pad_t - 6}" fill="#aaa" text-anchor="middle">{i}</text>')
    parts.append(
        f'<text x="{pad_l}" y="{pad_t + H + 16}" fill="#aaa">colour scale: 5th percentile of this '
        f"song's bar similarities (dark) to identical (bright). white: boundary novelty; orange: "
        f"bar intensity; red lines: section boundaries; strips: repeat clusters</text>"
    )
    parts.append("</svg>")
    svg = out_dir / "structure.svg"
    svg.write_text("\n".join(parts), encoding="utf-8")

    # Text summary
    tm = chart["tempo_map"]
    bpm = [a.get("display_bpm") for a in tm["anchors"] if a.get("display_bpm")]
    lines = [
        f"song: {chart['audio']['source'].get('filename', '?')}",
        f"duration {_mmss(chart['audio']['num_samples'] / sr)}, {n} bars of "
        f"{tm['time_signatures'][0]['numerator']} beats, tempo {', '.join(bpm) or '?'} BPM, "
        f"tempo confidence {tm.get('confidence', '?')}",
        f"structure backend: {chart['provenance']['pipeline']['profile']} / "
        f"{next((k for k in chart['provenance']['models'] if k.startswith('structure.')), '?')}",
        "",
        f"{'id':<4} {'bars':>9} {'len':>4} {'start':>7}  {'label':<10} {'clu':<4} {'int':>5} {'conf':>5}",
    ]
    for k, s in enumerate(sections):
        idx = [i for i in range(n) if bar_sec[i] == k]
        if not idx:
            continue
        a0, a1 = idx[0], idx[-1] + 1
        lines.append(
            f"{s['id']:<4} {a0:>4}-{a1:<4} {a1 - a0:>4} {_mmss(bars.bounds[a0] / sr):>7}  "
            f"{s['label']:<10} {s.get('repeat_cluster') or '-':<4} "
            f"{s.get('intensity', float('nan')):>5.2f} {s.get('confidence', float('nan')):>5.2f}"
        )
    # Strongest repeats: diagonal runs of high similarity at lag >= 2 bars
    med, p90 = st.song_scale(S, a["features"].silent)
    thr = med + 0.5 * (1 - med)
    runs = []
    for lag in range(2, n):
        d = np.array([S[i, i + lag] for i in range(n - lag)])
        i = 0
        while i < len(d):
            if d[i] >= thr:
                j = i
                while j < len(d) and d[j] >= thr:
                    j += 1
                if j - i >= 4:
                    runs.append((j - i, i, i + lag, float(d[i:j].mean())))
                i = j
            else:
                i += 1
    runs.sort(key=lambda r: (-r[0], -r[3]))
    lines += [
        "",
        f"similarity: background median {med:.2f}, p90 {p90:.2f}; repeat threshold {thr:.2f}",
    ]
    lines.append("longest repeated runs (bars a.. repeat at b.., length, mean similarity):")
    for length, i, j, m in runs[:10]:
        lines.append(f"  bars {i}-{i + length} = bars {j}-{j + length}  ({length} bars, {m:.2f})")
    short = [
        s
        for s in sections
        if (beat_to_fraction(s["end_beat"]) - beat_to_fraction(s["start_beat"]))
        < 2 * tm["time_signatures"][0]["numerator"]
    ]
    warn = []
    if short:
        warn.append(f"{len(short)} section(s) shorter than two bars")
    if tm.get("confidence") is not None and tm["confidence"] < 0.6:
        warn.append(
            f"low tempo confidence {tm['confidence']}: bar lines, and so boundaries, may be off"
        )
    if not clusters:
        warn.append("no repeated material found")
    # The peak label (chorus / drop) goes to the most intense repeated cluster; when the
    # runner-up is nearly as intense, which one wins is close to arbitrary.
    by_cluster: dict[str, list[float]] = {}
    for s in sections:
        if s.get("repeat_cluster") and s.get("intensity") is not None:
            by_cluster.setdefault(s["repeat_cluster"], []).append(s["intensity"])
    means = sorted(((float(np.mean(v)), c) for c, v in by_cluster.items()), reverse=True)
    if len(means) >= 2 and means[0][0] - means[1][0] < 0.1:
        warn.append(
            f"peak label uncertain: cluster {means[0][1]} mean intensity {means[0][0]:.2f}, "
            f"cluster {means[1][1]} {means[1][0]:.2f}"
        )
    lines += ["", "warnings: " + ("; ".join(warn) if warn else "none")]
    txt = out_dir / "structure.txt"
    txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"png": png, "svg": svg, "txt": txt}
