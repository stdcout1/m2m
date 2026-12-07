"""`m2m chartplot`: the lattice and every tier's notes over the onset envelope, per section.

There is no game yet, so selection is judged by eye (this page) and by ear (m2m audition).
One self-contained HTML file, no plotting dependency: one panel per section, time on x.

- Top band: the bias-corrected onset envelope of the canonical audio (gray area); bar lines
  as thin rules, labelled with the bar's beat.
- Lattice rows, one per stem and class: a dot per event, sized by strength. Filled orange when the
  selector may use it (on_grid), hollow gray when off-grid. Its tooltip lists class, beat,
  time, strength, confidence and timing confidence.
- Tier rows, easiest at the top: a tick per note at the time the chart judges it
  (time_basis); holds draw a bar to their end. Darker blue is a harder tier.
- The phrase layer the heuristic selector followed (selection.json beside the chart's work
  directory, when given) is written above each phrase.
"""

from __future__ import annotations

import html
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import chartmetrics
from m2m.jsonio import read_json
from m2m.metrics import note_samples
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction

PX_PER_S = 60.0
LEFT = 132
ROW = 18
ENV_H = 56
TIER_LIGHT = ["#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]  # ordinal ramp, validated
TIER_DARK = ["#1757ac", "#2370cd", "#519ced", "#9dc8f7"]

STYLE = """
.viz-root { color-scheme: light; --surface-1:#ffffff; --text-primary:#191919;
  --text-secondary:#666666; --grid:#e3e3e3; --env:#c9c9c9; --event:#f47230; --muted:#9c9c9c;
  %(tl)s font: 12px system-ui, sans-serif; background: var(--surface-1);
  color: var(--text-primary); margin: 0; padding: 16px; }
@media (prefers-color-scheme: dark) { :root:where(:not([data-theme="light"])) .viz-root {
  color-scheme: dark; --surface-1:#191919; --text-primary:#efefef; --text-secondary:#9c9c9c;
  --grid:#333333; --env:#4a4a4a; --event:#e76624; --muted:#6b6b6b; %(td)s } }
:root[data-theme="dark"] .viz-root { color-scheme: dark; --surface-1:#191919;
  --text-primary:#efefef; --text-secondary:#9c9c9c; --grid:#333333; --env:#4a4a4a;
  --event:#e76624; --muted:#6b6b6b; %(td)s }
h1 { font-size: 16px; margin: 0 0 4px; } h2 { font-size: 13px; margin: 18px 0 4px; }
.meta { color: var(--text-secondary); margin-bottom: 8px; }
.panel { overflow-x: auto; border-top: 1px solid var(--grid); }
.legend span { margin-right: 14px; white-space: nowrap; }
.sw { display: inline-block; width: 10px; height: 10px; border-radius: 2px;
  vertical-align: -1px; margin-right: 4px; }
svg text { fill: var(--text-secondary); font-size: 11px; }
svg .lbl { fill: var(--text-primary); }
svg .bar { stroke: var(--grid); stroke-width: 1; }
svg .env { fill: var(--env); }
svg .ev { fill: var(--event); }
svg .off { fill: none; stroke: var(--muted); stroke-width: 1; }
svg circle:hover, svg rect:hover { stroke: var(--text-primary); stroke-width: 1.5; }
table { border-collapse: collapse; margin-top: 6px; }
td, th { padding: 2px 8px; text-align: right; border-bottom: 1px solid var(--grid); }
th { color: var(--text-secondary); font-weight: normal; }
"""


def _tier_vars(colors: list[str]) -> str:
    return " ".join(f"--tier-{i}:{c};" for i, c in enumerate(colors))


def render(
    chart_path: Path,
    out: Path | None = None,
    selection: Path | None = None,
    sections: list[str] | None = None,
    px_per_s: float = PX_PER_S,
) -> Path:
    chart_path = Path(chart_path)
    doc = read_json(chart_path)
    sr = doc["audio"]["sample_rate"]
    tm = TempoMap(doc["tempo_map"]["anchors"])
    bars = BarGrid(doc["tempo_map"]["time_signatures"])
    env = chartmetrics.envelope_for(chart_path)
    events = doc["events"]
    by_id = {e["id"]: e for e in events}
    charts = sorted(doc["charts"], key=lambda c: c["level"])
    stems = sorted({f"{e['stem']}:{e['class']}" for e in events})  # one row each
    phrases = read_json(selection)["phrases"] if selection and Path(selection).exists() else []

    tier_notes = []
    for c in charts:
        times = note_samples(c, by_id, doc["tempo_map"]) if c["notes"] else np.array([])
        rows = []
        for t, n in zip(times, c["notes"], strict=True):
            end = tm.grid_sample(beat_to_fraction(n["end_beat"])) if n.get("end_beat") else None
            rows.append((int(t), end, n, by_id[n["event"]]))
        tier_notes.append((c, rows))

    secs = doc["sections"] or [
        {"id": "all", "label": "", "start_beat": [0, 0, 1], "end_beat": None, "intensity": None}
    ]
    ref = float(np.percentile(env.values, 99.5)) or 1.0
    parts = []
    for si, s in enumerate(secs):
        if sections and s["id"] not in sections:
            continue
        a = tm.grid_sample(beat_to_fraction(s["start_beat"]))
        if si == 0:
            a = min([a, *(e["sample"] for e in events)] or [a])
        b = (
            tm.grid_sample(beat_to_fraction(s["end_beat"]))
            if s.get("end_beat")
            else doc["audio"]["num_samples"]
        )
        b = min(b, doc["audio"]["num_samples"])
        parts.append(
            _panel(s, a, b, sr, px_per_s, env, ref, tm, bars, events, stems, tier_notes, phrases)
        )

    summary = "".join(
        f"<tr><td style='text-align:left'>{html.escape(c['id'])}</td><td>{c['level']}</td>"
        f"<td>{len(c['notes'])}</td>"
        f"<td>{sum(1 for n in c['notes'] if n['type'] == 'hold')}</td>"
        f"<td>{_fmt(c.get('stats', {}).get('nps'))}</td>"
        f"<td>{_fmt(c.get('stats', {}).get('target_nps'))}</td></tr>"
        for c in charts
    )
    legend = (
        "<div class='legend'><span><i class='sw' style='background:var(--env)'></i>onset "
        "envelope</span><span><i class='sw' style='background:var(--event)'></i>lattice event "
        "(on grid; size = strength)</span><span><i class='sw' style='border:1px solid "
        "var(--muted)'></i>off-grid event</span>"
        + "".join(
            f"<span><i class='sw' style='background:var(--tier-{i})'></i>{html.escape(c['id'])}"
            "</span>"
            for i, (c, _r) in enumerate(tier_notes)
        )
        + "</div>"
    )
    prov = doc["provenance"]["pipeline"]
    page = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        f"<title>chartplot: {html.escape(doc['audio']['source'].get('filename', ''))}</title>"
        f"<style>{STYLE % {'tl': _tier_vars(TIER_LIGHT), 'td': _tier_vars(TIER_DARK)}}</style>"
        "</head><body class='viz-root'>"
        f"<h1>{html.escape(doc['audio']['source'].get('filename', chart_path.name))}</h1>"
        f"<div class='meta'>profile {html.escape(prov.get('profile', ''))}, "
        f"{len(events)} events, {len(secs)} sections. Hover a mark for its event.</div>"
        f"{legend}<table><tr><th style='text-align:left'>tier</th><th>level</th><th>notes</th>"
        f"<th>holds</th><th>notes/s</th><th>target</th></tr>{summary}</table>"
        + "".join(parts)
        + "</body></html>"
    )
    out = Path(out) if out else chart_path.with_name("chartplot.html")
    out.write_text(page, encoding="utf-8")
    return out


def _fmt(v) -> str:
    return "-" if v is None else f"{v:.2f}"


def _panel(s, a, b, sr, pps, env, ref, tm, bars, events, stems, tier_notes, phrases) -> str:
    width = LEFT + max(1, (b - a) / sr * pps) + 12

    def x(sample) -> float:
        return LEFT + (sample - a) / sr * pps

    n_rows = len(stems) + len(tier_notes)
    top_env = 16
    top_rows = top_env + ENV_H + 10
    height = top_rows + n_rows * ROW + 20
    g = []
    # Bar lines.
    first = beat_to_fraction(s["start_beat"]) if s.get("start_beat") else Fraction(0)
    last = tm.beat_exact(b)
    for line in bars.bar_lines(first, last):
        px = x(tm.grid_sample(line))
        if LEFT <= px <= width:
            g.append(
                f"<line class='bar' x1='{px:.1f}' x2='{px:.1f}' y1='{top_env}' y2='{height - 16}'/>"
            )
            g.append(f"<text x='{px + 2:.1f}' y='{height - 4}'>{_beat_text(line)}</text>")
    # Envelope, max-pooled to one value per pixel.
    n_px = int(width - LEFT)
    xs = a + np.arange(n_px + 1) * sr / pps
    vals = np.zeros(n_px)
    for i in range(n_px):
        f0, f1 = env.frame_of(np.array([xs[i], xs[i + 1]]))
        lo, hi = max(0, int(f0)), min(len(env.values), int(np.ceil(f1)) + 1)
        vals[i] = env.values[lo:hi].max() if hi > lo else 0.0
    vals = np.minimum(1.0, vals / ref)
    pts = " ".join(f"{LEFT + i:.0f},{top_env + ENV_H * (1 - v):.1f}" for i, v in enumerate(vals))
    g.append(
        f"<polygon class='env' points='{LEFT},{top_env + ENV_H} {pts} "
        f"{LEFT + n_px},{top_env + ENV_H}'/>"
    )
    g.append(f"<text class='lbl' x='4' y='{top_env + ENV_H / 2 + 4}'>onsets</text>")
    # Phrase layers.
    for ph in phrases:
        pa = tm.grid_sample(beat_to_fraction(ph["start_beat"]))
        if a <= pa < b and ph.get("layer"):
            g.append(
                f"<text x='{x(pa) + 2:.1f}' y='{top_env - 4}'>layer: {html.escape(ph['layer'])}</text>"
            )
    # Lattice rows.
    for r, stem in enumerate(stems):
        y = top_rows + r * ROW + ROW / 2
        g.append(f"<text class='lbl' x='4' y='{y + 4}'>{html.escape(stem)}</text>")
        for e in events:
            if f"{e['stem']}:{e['class']}" != stem or not (a <= e["sample"] < b):
                continue
            rad = 2.5 + 3.5 * float(e["strength"])
            cls = "ev" if e["on_grid"] else "off"
            g.append(
                f"<circle class='{cls}' cx='{x(e['sample']):.1f}' cy='{y}' r='{rad:.1f}'>"
                f"<title>{_event_title(e, sr)}</title></circle>"
            )
    # Tier rows.
    for k, (c, rows) in enumerate(tier_notes):
        y0 = top_rows + (len(stems) + k) * ROW + 3
        g.append(f"<text class='lbl' x='4' y='{y0 + ROW / 2 + 1}'>{html.escape(c['id'])}</text>")
        for t, end, n, e in rows:
            if not (a <= t < b):
                continue
            w = max(3.0, (x(end) - x(t)) if end else 3.0)
            g.append(
                f"<rect x='{x(t) - 1.5:.1f}' y='{y0}' width='{w:.1f}' height='{ROW - 6}' rx='1.5' "
                f"style='fill:var(--tier-{k})'><title>{html.escape(c['id'])} {n['type']}: "
                f"{_event_title(e, sr)}</title></rect>"
            )
    label = html.escape(f"{s['id']} {s.get('label') or ''}".strip())
    extra = []
    if s.get("repeat_cluster"):
        extra.append(f"repeat cluster {html.escape(str(s['repeat_cluster']))}")
    if s.get("intensity") is not None:
        extra.append(f"intensity {s['intensity']:.2f}")
    return (
        f"<h2>{label} <span class='meta'>{', '.join(extra)}, "
        f"{a / sr:.2f} to {b / sr:.2f} s</span></h2><div class='panel'>"
        f"<svg width='{width:.0f}' height='{height}' role='img' aria-label='{label}'>"
        + "".join(g)
        + "</svg></div>"
    )


def _beat_text(beat: Fraction) -> str:
    return str(beat) if beat.denominator == 1 else f"{float(beat):.2f}"


def _event_title(e: dict, sr: int) -> str:
    beat = beat_to_fraction(e["beat"])
    return html.escape(
        f"{e['id']} {e['stem']}:{e['class']} beat {beat} ({e['sample'] / sr:.3f} s, "
        f"residual {e['residual_samples'] * 1000 / sr:+.1f} ms) strength {e['strength']:.2f} "
        f"conf {e['confidence']:.2f} timing {e['timing_confidence']:.2f}"
        + ("" if e["on_grid"] else " OFF-GRID")
    )
