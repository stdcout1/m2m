"""`m2m bench`: run a profile over a dataset and write one result file (bench/BENCHMARK.md).

Results go to shared/results/<track>/<variant>/<UTC timestamp>_<git short sha>.json and
must match bench/result.schema.json. Every run starts from an empty work directory, so
timings are honest and nothing is served from cache.

Event metrics and the event timing gate are the whole-song charts': a profile with split-only
event backends (track SPLIT) writes their events into the file for its per-instrument charts,
and they are left out here. Split charts take the event gate per instrument instead
(BENCHMARK.md, decision rule 1; `scripts/split_bench.py gate`).
"""

from __future__ import annotations

import resource
import shutil
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from m2m import chartmetrics, lattice, metrics, ring, stage0, sustain
from m2m.jsonio import read_json, utc_now, write_json
from m2m.paths import results_dir, shared_dir, tier_a_dir
from m2m.pipeline import Pipeline, git_sha, load_profile, with_overrides
from m2m.stages import LICENSE_CLASSES, BackendInfo, make_backend
from m2m.synth import items_sha256
from m2m.validate import result_errors

GATES = {"offset_abs_ms": 3.0, "bpm_abs_err": 0.01, "timing_p99_ms": 12.0}

# The licences stage0.ffmpeg_license() reports. Each allows commercial use, and the classes
# concern use, not copyleft, so the decoder is `permissive` (DECISIONS, "Licences":
# `permissive_only` holds ffmpeg under GPL-3.0-or-later). Any other licence is `unverified`.
FFMPEG_PERMISSIVE = frozenset(
    {"GPL-2.0-or-later", "GPL-3.0-or-later", "LGPL-2.1-or-later", "LGPL-3.0-or-later"}
)


def profile_backends(profile) -> list[tuple[str, BackendInfo]]:
    """(model id, metadata) of everything a run of the profile records in provenance.models,
    but for merged duplicate events (`a+b`, whose licences are their parts').

    In the pipeline's order: the stage 0 decoder (this machine's ffmpeg, the one a decode's
    cache key names); stems, tempo and events; the lattice's refinement rule, its 808 notes
    (`sustain.bass_events`) and ring-outs (`ring`) where switched on; structure; the selector
    and the backends it runs inside (`inner_backends`). Keep it in step with Pipeline.run:
    tests/test_bench_license.py compares it with a run's provenance.
    """
    lic = stage0.ffmpeg_license()
    found = {
        "audio.ffmpeg": BackendInfo(
            name="FFmpeg",
            version=stage0.ffmpeg_version().removeprefix("ffmpeg "),
            role="decoder (stage 0)",
            license=lic,
            license_class="permissive" if lic in FFMPEG_PERMISSIVE else "unverified",
        )
    }

    def add(stage: str, spec):
        b = make_backend(stage, spec.backend, spec.params, spec.name)
        found.setdefault(b.model_id, b.info)
        return b

    add("stems", profile.stems)
    add("tempo", profile.tempo)
    for e in profile.events:
        add("events", e)
    cfg = profile.lattice
    found.setdefault(lattice.refine_model_id(cfg), lattice.refine_info(cfg))
    if (cfg.get("sustain") or {}).get("bass_events"):
        found.setdefault(sustain.BASS_MODEL_ID, sustain.BASS_INFO)
    if cfg.get("ring"):
        found.setdefault(ring.MODEL_ID, ring.INFO)
    add("structure", profile.structure)
    for inner in add("select", profile.select).inner_backends():
        found.setdefault(inner.model_id, inner.info)
    return list(found.items())


def profile_license_class(profile) -> tuple[str, list[dict], bool]:
    """Most restrictive licence class, the component list, and whether any backend has weights,
    over every component a run records (profile_backends)."""
    parts = profile_backends(profile)
    worst = max(LICENSE_CLASSES.index(info.license_class) for _, info in parts)
    components = [
        {"name": mid, "version": info.version, "license": info.license} for mid, info in parts
    ]
    weights = any(info.weights_sha256 is not None for _, info in parts)
    return LICENSE_CLASSES[worst], components, weights


def _peak_rss_mb() -> float:
    self_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    child_kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return max(self_kb, child_kb) / 1024.0


def run_bench(
    profile_name: str,
    dataset: Path | None = None,
    variants: tuple[str, ...] | None = None,
    cases: tuple[str, ...] | None = None,
    track: str = "P",
    variant: str | None = None,
    oracle: tuple[str, ...] = (),
    out_root: Path | None = None,
    keep_work: Path | None = None,
    notes: str = "",
    log=print,
    reuse_work: bool = False,
) -> tuple[Path, dict]:
    """Benchmark one profile on a dataset and write a result file.

    `reuse_work` (needs `keep_work`): serve stages from the work directory's cache when
    their keys match, instead of recomputing every stage. Profiles that share a stage (a
    separation, say) then compute it once. Cost stays each profile's own: a reused stage
    adds the compute time recorded when it was computed."""
    if reuse_work and not keep_work:
        raise ValueError("reuse_work needs keep_work (a shared work directory)")
    dataset = Path(dataset or tier_a_dir())
    index = read_json(dataset / "index.json")
    items = [
        i
        for i in index["items"]
        if (not variants or i["variant"] in variants) and (not cases or i["case"] in cases)
    ]
    if not items:
        raise ValueError("no dataset items match the selection")
    profile = with_overrides(load_profile(profile_name), oracle=oracle)
    variant = variant or profile.name + "".join(f"+oracle_{s}" for s in oracle)
    license_class, components, has_weights = profile_license_class(profile)

    work = (
        Path(keep_work) if keep_work else Path(tempfile.mkdtemp(prefix="bench-", dir=_cache_dir()))
    )
    tempo_songs, ev_songs, raw_songs, clean_songs, chart_rows = [], [], [], [], []
    tier_rows: dict[str, list[dict]] = {}  # track C chart metrics, per tier
    per_song_f1, per_song_offset, per_song_bpm, gate_fail = [], [], [], []
    per_song_counts_10ms = []  # (tp, fp, fn): the pooled F1's interval
    wall, audio_s = 0.0, 0.0
    cost_s, unrecorded = 0.0, set()  # wall plus reused stages' recorded compute time
    item_rows: list[dict] = []
    try:
        for item in items:
            truth_path = dataset / item["truth"]
            truth = read_json(truth_path)
            t0 = time.perf_counter()
            pipe = Pipeline(profile, work, force=not reuse_work, truth=truth_path)
            res = pipe.run(dataset / item["file"])
            item_wall = time.perf_counter() - t0
            wall += item_wall
            reused = sum(v for v in pipe.reused_s.values() if v is not None)
            unrecorded |= {k for k, v in pipe.reused_s.items() if v is None}
            cost_s += item_wall + reused
            chart = res.chart
            sr, n = chart["audio"]["sample_rate"], chart["audio"]["num_samples"]
            audio_s += n / sr
            if not res.valid:
                raise RuntimeError(f"{item['id']}: chart does not validate: {res.errors[:3]}")

            # The whole-song charts' events: split-only events serve per-instrument charts
            # only (module docstring).
            events = [ev for ev in chart["events"] if ev["id"] not in res.split_event_ids]
            t = metrics.tempo_song(chart["tempo_map"], truth["tempo_map"], sr, n)
            e = metrics.events_song(truth["events"], events, sr, "sample")
            r = metrics.events_song(truth["events"], events, sr, "raw_sample")
            tempo_songs.append(t)
            ev_songs.append(e)
            raw_songs.append(r)
            per_song_f1.append(metrics.aggregate_events([e])["f1_10ms"])
            per_song_counts_10ms.append(e["counts"][10])
            per_song_offset.append(t["offset_err_ms"])
            per_song_bpm.append(t["bpm_abs_err"])
            soft = bool(item.get("soft", False))  # real-music sets (Harmonix) have no flag
            if not soft:
                c = metrics.events_song(
                    truth["events"],
                    events,
                    sr,
                    "sample",
                    exclude_classes=metrics.SOFT_CLASSES,
                )
                clean_songs.append(c)
                if abs(t["offset_err_ms"]) > GATES["offset_abs_ms"]:
                    gate_fail.append(f"{item['id']}: offset {t['offset_err_ms']:.2f} ms")
                if t["bpm_abs_err"] is not None and t["bpm_abs_err"] > GATES["bpm_abs_err"]:
                    gate_fail.append(f"{item['id']}: BPM error {t['bpm_abs_err']:.4f}")
                if not t["downbeat_phase_ok"]:
                    gate_fail.append(f"{item['id']}: downbeat phase")
                if not t["meter_ok"]:
                    gate_fail.append(f"{item['id']}: metre")
            # The whole-song charts' validation rows: a split profile's split charts have
            # their own metrics (scripts/split_bench.py), as its event metrics are the
            # whole-song charts' events.
            chart_rows.extend(
                row
                for cid, row in chart["validation"].get("charts", {}).items()
                if chartmetrics.is_whole_song(cid)
            )
            if chart["charts"]:
                env = chartmetrics.envelope_for(res.chart_path)
                case_json = truth_path.parent / "case.json"
                spec = read_json(case_json).get("spec") if case_json.exists() else None
                rows = chartmetrics.chart_song(chart, env, truth=truth, case_spec=spec)
                for tier, row in rows.items():
                    tier_rows.setdefault(tier, []).append(row)
            song_events = metrics.aggregate_events([e])
            item_rows.append(
                {
                    "id": item["id"],
                    "soft": soft,
                    "wall_s": item_wall,
                    **({"reused_s": reused} if reuse_work else {}),
                    **{
                        k: t[k]
                        for k in (
                            "offset_err_ms",
                            "beat_offset_err_ms",
                            "bpm_abs_err",
                            "bpm_ratio",
                            "downbeat_phase_ok",
                            "meter_ok",
                            "octave_ok",
                        )
                    },
                    **{
                        k: song_events[k]
                        for k in ("f1_10ms", "f1_50ms", "timing_bias_ms", "timing_p95_ms")
                    },
                    "n_events": len(events),
                    **(
                        {"n_split_only_events": len(res.split_event_ids)}
                        if res.split_event_ids
                        else {}
                    ),
                    "warnings": chart["validation"].get("warnings", []),
                }
            )
            log(
                f"  {item['id']}: offset {t['offset_err_ms']:+.2f} ms, bpm err {t['bpm_abs_err']:.4f}, "
                f"f1@10ms {per_song_f1[-1] if per_song_f1[-1] is not None else float('nan'):.3f}"
            )
    finally:
        if not keep_work:
            shutil.rmtree(work, ignore_errors=True)

    m: dict[str, float | None] = {}
    m.update(metrics.aggregate_tempo(tempo_songs))
    m.update(metrics.aggregate_events(ev_songs))
    m.update(metrics.aggregate_events(raw_songs, prefix="raw_"))
    clean = metrics.aggregate_events(clean_songs) if clean_songs else {}
    m["gate_timing_p99_ms"] = clean.get("timing_p99_ms")

    def mean_of(key):
        vals = [row[key] for row in chart_rows if row.get(key) is not None]
        return float(np.mean(vals)) if vals else None

    m["anchored_offset_ms"] = mean_of("offset_ms")
    m["density_err"] = mean_of("density_err")
    m["subset_consistency"] = mean_of("subset_of_next")
    m["repeat_consistency"] = mean_of("repeat_consistency")
    m["supported_notes"] = mean_of("supported_notes")
    m.update(chartmetrics.aggregate_bench(tier_rows))

    if m["gate_timing_p99_ms"] is None or m["gate_timing_p99_ms"] >= GATES["timing_p99_ms"]:
        gate_fail.append(f"clean-case event timing p99 {m['gate_timing_p99_ms']} ms")
    tier = index.get("tier", "A")
    gates_passed = not gate_fail if tier == "A" else None

    intervals = {}
    for key, vals in (
        ("offset_err_ms", per_song_offset),
        ("bpm_abs_err", per_song_bpm),
    ):
        ci = metrics.bootstrap_ci(vals)
        if ci:
            intervals[key] = ci
    # f1_10ms is pooled over songs (aggregate_events), so its interval resamples songs and
    # pools each draw (track H's finding: the per-song mean's interval need not contain it).
    ci = metrics.bootstrap_pooled_f1(per_song_counts_10ms)
    if ci:
        intervals["f1_10ms"] = ci

    result = {
        "schema": "m2m-bench-result/0.1",
        "track": track,
        "variant": variant,
        "profile": profile.name,
        "git_sha": git_sha(),
        "created_utc": utc_now(),
        "dataset": {
            "name": index["dataset"],
            "tier": tier,
            "n_items": len(items),
            "items_sha256": items_sha256(i["id"] for i in items),
        },
        "metrics": {k: (None if v is None else float(v)) for k, v in m.items()},
        "intervals": intervals,
        "cost": {
            "wall_s_per_audio_min": cost_s / (audio_s / 60.0),
            "device": "cpu",
            "peak_rss_mb": _peak_rss_mb(),
            "peak_vram_mb": None,
            "download_mb": None if has_weights else 0.0,
        },
        "license_class": license_class,
        "components": components,
        "notes": "; ".join(
            x
            for x in [
                notes,
                *(
                    [
                        "stages reused from a shared work directory; cost adds their recorded "
                        "compute time"
                        + (
                            f" (none recorded for {', '.join(sorted(unrecorded))}: a lower bound)"
                            if unrecorded
                            else ""
                        )
                    ]
                    if reuse_work
                    else []
                ),
                *(f"gate failed: {g}" for g in gate_fail[:20]),
            ]
            if x
        ),
    }
    if gates_passed is not None:
        result["gates_passed"] = gates_passed
    errors = result_errors(result)
    if errors:
        raise RuntimeError(f"result does not match bench/result.schema.json: {errors[:5]}")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = Path(out_root or results_dir()) / track / variant / f"{stamp}_{git_sha()}.json"
    write_json(path, result)
    # Per-item detail beside the result (the result schema allows aggregates only).
    write_json(
        path.with_name(path.stem + ".items.json"),
        {"result": path.name, "variant": variant, "items": item_rows},
    )
    return path, result


def _cache_dir() -> Path:
    d = shared_dir() / "cache"
    d.mkdir(parents=True, exist_ok=True)
    return d
