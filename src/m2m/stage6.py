"""Stage 6: validation (handoff, "Stage notes").

Schema and invariants; each chart's global offset against the audio's onset envelope; the
distribution of residual_samples; density per tier against its target; subset consistency
between tiers; the share of notes with weak support; warnings. The summary goes into
chart.json under `validation`, the detail into validation.json.
"""

from __future__ import annotations

import numpy as np

from m2m import lattice, metrics, split
from m2m.audio import CanonicalAudio
from m2m.dsp import Envelope
from m2m.validate import validate


def onset_envelope(audio: CanonicalAudio, lattice_cfg: dict) -> Envelope:
    """The refinement envelope with its measured bias removed: peaks sit on attack starts."""
    env = lattice.refine_envelope(audio.mono(), audio.sample_rate, lattice_cfg)
    bias = lattice.refine_bias().samples(audio.sample_rate)
    return Envelope(env.values, env.hop, env.offset - bias)


def run(
    chart: dict, audio: CanonicalAudio, lattice_cfg: dict, notices: list[str]
) -> tuple[dict, dict]:
    sr = audio.sample_rate
    errors = validate(chart, strict=True, snap_tolerance_ms=lattice_cfg["tau_ms"])
    events = chart["events"]
    by_id = {e["id"]: e for e in events}
    env = onset_envelope(audio, lattice_cfg)

    residual_ms = (
        np.abs([e["residual_samples"] for e in events]) * 1000.0 / sr if events else np.array([])
    )
    residual = (
        {
            "median_abs": float(np.median(residual_ms)),
            "p95_abs": float(np.percentile(residual_ms, 95)),
            "p99_abs": float(np.percentile(residual_ms, 99)),
        }
        if residual_ms.size
        else {}
    )

    charts = sorted(chart["charts"], key=lambda c: c["level"])
    per_chart = {}
    for c in charts:
        stats = c.get("stats", {})
        o = metrics.one_per_event(c)  # a keys chord is one onset
        samples = metrics.note_samples(o, by_id, chart["tempo_map"]) if o["notes"] else np.array([])
        per_chart[c["id"]] = {
            "notes": len(c["notes"]),
            "offset_ms": metrics.anchored_offset_ms(samples, env, sr),
            "density_err": metrics.density_err(
                len(o["notes"]), stats.get("span_s", 0.0), stats.get("target_nps", 0.0)
            ),
            "supported_notes": metrics.supported_notes(
                o, by_id, stats.get("support_threshold", 0.5)
            ),
            "repeat_consistency": metrics.repeat_consistency(o, by_id, chart["sections"]),
        }
    # Tiers are consecutive within one instrument (m2m.split: "bass.easy" < "bass.normal").
    for easier, harder in split.consecutive_tiers(charts):
        per_chart[easier["id"]]["subset_of_next"] = metrics.subset_consistency(easier, harder)

    main = split.main_chart(charts)
    if main is not None and main["notes"]:
        global_offset = per_chart[main["id"]]["offset_ms"]
    else:
        on_grid = np.array([e["sample"] for e in events if e["on_grid"]], dtype=np.float64)
        global_offset = metrics.anchored_offset_ms(on_grid, env, sr)

    warnings = list(notices)
    off_grid = sum(1 for e in events if not e["on_grid"])
    if off_grid:
        warnings.append(f"{off_grid} of {len(events)} events are off-grid")
    tm = chart["tempo_map"]
    if tm.get("confidence") is not None and tm["confidence"] < 0.5:
        warnings.append(f"low tempo confidence {tm['confidence']:.2f}")
    if len(tm["anchors"]) > 2 and tm["kind"] == "piecewise_constant":
        warnings.append(f"tempo changes: {len(tm['anchors']) - 1} constant-tempo segments")
    warnings += [f"tempo map: {w}" for w in tm.get("warnings", [])]
    for cid, info in per_chart.items():
        if info["supported_notes"] is not None and info["supported_notes"] < 0.8:
            warnings.append(
                f"chart {cid}: only {info['supported_notes']:.0%} of notes are well supported"
            )
    if errors:
        warnings.append(f"{len(errors)} validation errors")

    summary = {
        "global_offset_ms": global_offset,
        "residual_ms": residual,
        "warnings": warnings,
        "valid": not errors,
        "charts": {
            cid: {k: v for k, v in info.items() if v is not None} for cid, info in per_chart.items()
        },
    }
    if summary["global_offset_ms"] is None:
        del summary["global_offset_ms"]
    detail = {
        "valid": not errors,
        "errors": errors,
        "checked": [
            "schema (spec/canonical-chart.schema.json)",
            f"invariants I1-I9 (spec/FORMAT.md) with on_grid tolerance {lattice_cfg['tau_ms']} ms",
            "global offset of each chart against the bias-corrected onset envelope",
            "residual_samples distribution",
            "density per tier against target",
            "subset consistency between consecutive tiers",
            "share of well-supported notes",
            "repeat consistency within repeat clusters",
        ],
        "global_offset_ms": global_offset,
        "residual_ms": residual,
        "charts": per_chart,
        "events": {
            "total": len(events),
            "off_grid": off_grid,
            "by_source": _count(events, "source"),
            "by_stem": _count(events, "stem"),
            "by_class": _count(events, "class"),
            "by_timing_source": _count(events, "timing_source"),
            "by_snap_divisor": {
                str(k): v for k, v in sorted(_count(events, "snap_divisor").items())
            },
        },
        "warnings": warnings,
    }
    return summary, detail


def _count(rows: list[dict], key: str) -> dict:
    out: dict = {}
    for r in rows:
        out[r[key]] = out.get(r[key], 0) + 1
    return dict(sorted(out.items(), key=lambda kv: str(kv[0])))
