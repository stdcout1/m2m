"""The m2m command line."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from m2m.jsonio import read_json


def _csv(text: str | None) -> tuple[str, ...]:
    return tuple(x.strip() for x in text.split(",") if x.strip()) if text else ()


def cmd_run(a) -> int:
    from m2m.paths import default_work_dir
    from m2m.pipeline import Pipeline, load_profile, with_overrides

    profile = with_overrides(
        load_profile(a.profile),
        bpm=a.bpm,
        offset_ms=a.offset_ms,
        tempo_map=a.tempo_map,
        oracle=_csv(a.oracle),
    )
    if _csv(a.oracle) and not a.truth:
        print("--oracle needs --truth", file=sys.stderr)
        return 2
    pipe = Pipeline(
        profile,
        Path(a.work or default_work_dir()),
        force=a.force,
        truth=a.truth,
        log=(lambda m: print(m, file=sys.stderr)) if not a.quiet else None,
    )
    res = pipe.run(Path(a.song), Path(a.out))
    v = res.chart["validation"]
    print(
        f"{res.out_dir / 'chart.json'}: {'OK' if res.valid else 'INVALID'}; "
        f"{len(res.chart['events'])} events, "
        + ", ".join(f"{c['id']} {len(c['notes'])}" for c in res.chart["charts"])
    )
    for w in v.get("warnings", []):
        print(f"  warning: {w}")
    for e in res.errors:
        print(f"  error: {e}", file=sys.stderr)
    return 0 if res.valid else 1


def cmd_validate(a) -> int:
    from m2m.validate import validate

    failed = False
    for path in a.files:
        doc = read_json(path)
        errors = validate(doc, strict=True, snap_tolerance_ms=a.snap_tolerance_ms)
        if errors:
            failed = True
            for e in errors:
                print(f"{path}: {e}", file=sys.stderr)
        else:
            print(f"{path}: OK")
    return 1 if failed else 0


def cmd_synth(a) -> int:
    from m2m import synth
    from m2m.paths import tier_a_dir

    cases = synth.CASES
    if a.cases:
        wanted = set(_csv(a.cases))
        cases = tuple(c for c in synth.CASES if c.id in wanted)
        missing = wanted - {c.id for c in cases}
        if missing:
            print(f"unknown cases: {sorted(missing)}", file=sys.stderr)
            return 2
    out = Path(a.out or tier_a_dir())
    print(f"Tier A -> {out}")
    index = synth.generate(out, cases)
    for cid, info in index["cases"].items():
        lags = {k: v["lag_samples"] for k, v in info["decode_alignment"].items()}
        print(f"  {cid}: {info['n_events']} events, {info['duration_s']:.1f} s, decode lag {lags}")
    print(f"{len(index['items'])} items, items_sha256 {index['items_sha256'][:12]}")
    return 0


def cmd_structsynth(a) -> int:
    from m2m import synth_structure
    from m2m.paths import datasets_dir

    cases = synth_structure.CASES
    if a.cases:
        wanted = set(_csv(a.cases))
        cases = tuple(c for c in cases if c.id in wanted)
    out = Path(a.out or datasets_dir() / "tier_a_struct")
    print(f"track R structure set -> {out}")
    index = synth_structure.generate(out, cases)
    for cid, info in index["cases"].items():
        print(f"  {cid}: {info['n_bars']} bars, {info['duration_s']:.1f} s")
    return 0


def cmd_calibrate(a) -> int:
    from m2m import lattice
    from m2m.calibrate import DEFAULT_CASES, calibrate
    from m2m.stages import REGISTRY, load_backends

    load_backends()
    ids = list(a.model_ids)
    if a.all:
        ids = sorted(lattice.REFINE_MODEL_IDS) + [
            f"{s}.{k}"
            for s in ("tempo", "events")
            for k, cls in sorted(REGISTRY[s].items())
            if cls.info.measures_time
        ]
    if not ids:
        print("name model ids (e.g. events.flux) or pass --all", file=sys.stderr)
        return 2
    for mid in ids:
        print(mid)
        rec = calibrate(
            mid,
            Path(a.dataset) if a.dataset else None,
            _csv(a.cases) or DEFAULT_CASES,
            write=not a.dry_run,
        )
        flag = "" if rec["stable"] else "  UNSTABLE"
        print(
            f"  bias {rec['bias_ms']:+.3f} ms (n={rec['n']}, mad {rec['mad_ms']:.3f} ms, "
            f"spread {rec['spread_between_cases_ms']:.3f} ms){flag}"
        )
    return 0


def cmd_bench(a) -> int:
    from m2m.bench import run_bench

    path, result = run_bench(
        a.profile,
        Path(a.dataset) if a.dataset else None,
        _csv(a.variants) or None,
        _csv(a.cases) or None,
        a.track,
        a.variant,
        _csv(a.oracle),
        Path(a.results) if a.results else None,
        Path(a.keep_work) if a.keep_work else None,
        a.notes or "",
    )
    m = result["metrics"]
    print(f"{path}")
    keys = (
        "offset_err_ms",
        "bpm_abs_err",
        "grid_err_ms_p95",
        "downbeat_phase_ok",
        "meter_ok",
        "f1_10ms",
        "timing_p95_ms",
        "gate_timing_p99_ms",
        "density_err",
        "subset_consistency",
    )
    for k in keys:
        print(f"  {k}: {m.get(k)}")
    print(f"  gates_passed: {result.get('gates_passed')}")
    return 0


def cmd_structbench(a) -> int:
    from m2m.structeval import HEADLINE, run_structbench

    path, result, _ = run_structbench(
        a.profile,
        Path(a.dataset) if a.dataset else None,
        _csv(a.variants) or ("flac",),
        _csv(a.cases) or None,
        a.variant,
        _csv(a.oracle) if a.oracle is not None else ("tempo",),
        a.perturb,
        Path(a.work) if a.work else None,
        Path(a.results) if a.results else None,
        a.notes or "",
        write=not a.dry_run,
    )
    print(path or "(dry run, nothing written)")
    for k in HEADLINE:
        v = result["metrics"].get(k)
        print(f"  {k}: {'-' if v is None else f'{v:.3f}'}")
    return 0


def cmd_structreview(a) -> int:
    from m2m import structreview

    for path in structreview.render(Path(a.out_dir)).values():
        print(path)
    return 0


def cmd_leaderboard(a) -> int:
    from m2m import leaderboard
    from m2m.paths import results_dir

    text = leaderboard.generate(Path(a.results or results_dir()), Path(a.out) if a.out else None)
    if not a.out:
        print(text, end="")
    else:
        print(a.out)
    return 0


def cmd_chartcheck(a) -> int:
    from m2m import chartmetrics as cm

    doc = read_json(a.chart)
    truth = read_json(a.truth)["events"] if a.truth else None
    table = cm.corruption_table(doc, cm.envelope_for(a.chart), truth)
    keys = [
        "notes",
        "anchored_offset_ms",
        *(f"note_precision_{t}ms" for t in cm.TOLERANCES_MS),
        "note_timing_bias_ms",
        *(f"onset_support_{t}ms" for t in cm.SUPPORT_TOLERANCES_MS),
        "density_err",
        "subset_consistency",
        "repeat_consistency",
        "downbeat_coverage",
        "supported_notes",
        "layer_purity",
        "pacing_corr",
    ]
    tiers = [c["id"] for c in sorted(doc["charts"], key=lambda c: c["level"])]
    for tier in [a.tier] if a.tier else tiers:
        print(f"== {tier}")
        print(f"{'metric':<22}" + "".join(f"{name[:13]:>14}" for name in table))
        for k in keys:
            vals = [table[name][tier].get(k) for name in table]
            if all(v is None for v in vals):
                continue
            cells = "".join(f"{'-' if v is None else f'{v:.3f}':>14}" for v in vals)
            print(f"{k:<22}{cells}")
    return 0


def cmd_chartplot(a) -> int:
    from m2m import chartplot

    out = chartplot.render(
        Path(a.chart),
        Path(a.out) if a.out else None,
        Path(a.selection) if a.selection else None,
        _csv(a.sections) or None,
        a.px_per_s,
    )
    print(out)
    return 0


def cmd_audition(a) -> int:
    from m2m import audition

    print(audition.render(Path(a.chart), a.tier, Path(a.out) if a.out else None, a.mode))
    return 0


def cmd_backends(a) -> int:
    from m2m import lattice
    from m2m.stages import REGISTRY, load_backends, load_bias

    load_backends()
    problems = []
    timed = [(mid, info) for mid, info in sorted(lattice.REFINE_RULES.values())]
    for stage, items in REGISTRY.items():
        for key, cls in sorted(items.items()):
            i = cls.info
            bias = ""
            if i.measures_time:
                timed.append((f"{stage}.{key}", i))
                b = load_bias(f"{stage}.{key}", i.version)
                bias = f"  bias {b.bias_ms:+.3f} ms ({b.status}{'' if b.stable else ', unstable'})"
            if not a.check:
                print(
                    f"{stage + '.' + key:<24} {i.version:<7} {i.license_class:<15} {i.name}{bias}"
                )
    for mid, info in timed:
        b = load_bias(mid, info.version)
        if b.status != "measured":
            problems.append(f"{mid}: timing bias {b.status} (run: m2m calibrate {mid})")
    for msg in problems:
        print(msg, file=sys.stderr)
    if a.check and not problems:
        print(f"{len(timed)} timing backends calibrated for their current versions")
    return 1 if a.check and problems else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="m2m", description="MP3 in, rhythm-game chart out.")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run the pipeline on one song")
    r.add_argument("song")
    r.add_argument("--out", required=True, help="writes audio.flac, chart.json, validation.json")
    r.add_argument("--profile", default="default")
    r.add_argument("--work", help="per-song work directories (default ./work or $M2M_WORK)")
    r.add_argument("--force", action="store_true", help="ignore cached stage outputs")
    r.add_argument("--bpm", help="bypass tempo detection: exact BPM, e.g. 128 or 93.5")
    r.add_argument("--offset-ms", help="time of the first downbeat in the canonical audio, ms")
    r.add_argument("--tempo-map", help="a tempo_map object or chart file to use as is")
    r.add_argument("--truth", help="ground-truth chart (Tier A truth.chart.json) for oracle stages")
    r.add_argument("--oracle", help="stages fed from --truth: stems,tempo,events,structure")
    r.add_argument("-q", "--quiet", action="store_true")
    r.set_defaults(func=cmd_run)

    v = sub.add_parser("validate", help="validate chart documents (schema + invariants)")
    v.add_argument("files", nargs="+", type=Path)
    v.add_argument("--snap-tolerance-ms", type=float, default=None)
    v.set_defaults(func=cmd_validate)

    s = sub.add_parser("synth", help="generate the Tier A synthetic dataset")
    s.add_argument("--out", help="default shared/datasets/tier_a")
    s.add_argument("--cases", help="comma-separated case ids (default all)")
    s.set_defaults(func=cmd_synth)

    ss = sub.add_parser("structsynth", help="track R: generate the synthetic structure set")
    ss.add_argument("--out", help="default shared/datasets/tier_a_struct")
    ss.add_argument("--cases", help="comma-separated case ids (default all)")
    ss.set_defaults(func=cmd_structsynth)

    c = sub.add_parser("calibrate", help="measure and store backend timing biases")
    c.add_argument("model_ids", nargs="*", help="e.g. events.flux tempo.comb lattice.refine")
    c.add_argument("--all", action="store_true", help="every backend that measures time")
    c.add_argument("--dataset")
    c.add_argument("--cases", help="Tier A cases (default: integer-BPM click tracks)")
    c.add_argument("--dry-run", action="store_true", help="measure without writing")
    c.set_defaults(func=cmd_calibrate)

    b = sub.add_parser("bench", help="benchmark a profile and write a result file")
    b.add_argument("--profile", default="default")
    b.add_argument("--dataset", help="default shared/datasets/tier_a")
    b.add_argument("--variants", help="flac,mp3_128,mp3_320 (default all)")
    b.add_argument("--cases", help="comma-separated case ids (default all)")
    b.add_argument("--track", default="P", choices=["T", "S", "E", "R", "C", "P"])
    b.add_argument("--variant", help="result name (default: the profile name)")
    b.add_argument("--oracle", help="stages fed from ground truth: stems,tempo,events,structure")
    b.add_argument("--results", help="default shared/results")
    b.add_argument("--keep-work", help="keep per-song work directories here")
    b.add_argument("--notes")
    b.set_defaults(func=cmd_bench)

    sb = sub.add_parser("structbench", help="track R: score a profile's sections on Tier A songs")
    sb.add_argument("--profile", default="default")
    sb.add_argument("--dataset", help="default shared/datasets/tier_a")
    sb.add_argument("--variants", help="flac,mp3_128,mp3_320 (default flac)")
    sb.add_argument("--cases", help="comma-separated song case ids (default all songs)")
    sb.add_argument("--variant", help="result name (default: profile + oracles + perturbation)")
    sb.add_argument("--oracle", help="stages fed from ground truth (default: tempo; '' for none)")
    sb.add_argument(
        "--perturb", choices=["shift_beat", "wrong_meter", "double_tempo", "half_tempo"]
    )
    sb.add_argument("--work", help="cached work directories (default shared/cache/track_r/work)")
    sb.add_argument("--results", help="default shared/results")
    sb.add_argument("--notes")
    sb.add_argument("--dry-run", action="store_true", help="score without writing a result")
    sb.set_defaults(func=cmd_structbench)

    sr = sub.add_parser("structreview", help="track R: structure image and summary for a run")
    sr.add_argument("out_dir", help="an m2m run --out directory (audio.flac + chart.json)")
    sr.set_defaults(func=cmd_structreview)

    lb = sub.add_parser("leaderboard", help="rank result files")
    lb.add_argument("--results", help="default shared/results")
    lb.add_argument("--out", help="write markdown here (e.g. docs/LEADERBOARD.md)")
    lb.set_defaults(func=cmd_leaderboard)

    au = sub.add_parser("audition", help="render a click overlay for one tier")
    au.add_argument("chart")
    au.add_argument("--tier", help="tier id (default: the hardest)")
    au.add_argument("--out")
    au.add_argument(
        "--mode", choices=["mix", "split"], default="mix", help="split: music left, clicks right"
    )
    au.set_defaults(func=cmd_audition)

    ck = sub.add_parser(
        "chartcheck", help="track C: chart metrics on a chart and on injected corruptions"
    )
    ck.add_argument("chart", help="a chart.json beside its canonical audio")
    ck.add_argument("--truth", help="ground-truth chart: adds note precision against true onsets")
    ck.add_argument("--tier", help="one tier (default: all)")
    ck.set_defaults(func=cmd_chartcheck)

    cp = sub.add_parser(
        "chartplot", help="track C: lattice and tier notes over the onset envelope, per section"
    )
    cp.add_argument("chart", help="a chart.json beside its canonical audio")
    cp.add_argument("--out", help="HTML file (default: chartplot.html beside the chart)")
    cp.add_argument("--selection", help="the selector's selection.json, to label phrase layers")
    cp.add_argument("--sections", help="comma-separated section ids (default: all)")
    cp.add_argument("--px-per-s", type=float, default=60.0)
    cp.set_defaults(func=cmd_chartplot)

    bk = sub.add_parser("backends", help="list registered backends with licence and bias")
    bk.add_argument(
        "--check",
        action="store_true",
        help="fail if a timing backend has no bias measured for its current version",
    )
    bk.set_defaults(func=cmd_backends)

    a = p.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
