"""The m2m command line."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from m2m.jsonio import read_json


def _csv(text: str | None) -> tuple[str, ...]:
    return tuple(x.strip() for x in text.split(",") if x.strip()) if text else ()


# The whole-song charts without the split charts (no Basic Pitch needed; one lane), from the
# lattice's events alone: since the parts' onsets joined the default's whole-song pool
# (2026-12-12, `mix_pool: parts`), these are split_lattice_pool's notes, not the default's.
# holds_kick808_absorb until 2026-12-12, when the osu! winner's tier targets went in.
WHOLE_SONG_PROFILE = "holds_kick808_absorb_osu"


def missing_environments(profile) -> list[tuple[str, str, bool]]:
    """(environment, model id, split only) for each of `profile`'s backends that runs in a
    shared/envs/<name> environment whose Python is missing. A backend module's own
    env_python() decides where that Python is when it has one (it honours the module's
    override variable); otherwise it is shared/envs/<name>/bin/python."""
    import importlib

    from m2m.paths import shared_dir
    from m2m.stages import make_backend

    specs = [
        ("stems", profile.stems),
        ("tempo", profile.tempo),
        *(("events", e) for e in profile.events),
        ("structure", profile.structure),
        ("select", profile.select),
    ]
    out = []
    for stage, spec in specs:
        b = make_backend(stage, spec.backend, spec.params, spec.name)
        env = b.info.environment
        if not env.startswith("shared/envs/"):
            continue
        mod = importlib.import_module(type(b).__module__)
        if hasattr(mod, "env_python"):
            py = Path(mod.env_python())
        else:
            py = shared_dir() / env.removeprefix("shared/") / "bin" / "python"
        if not py.exists():
            out.append((env, b.model_id, bool(getattr(spec, "split_only", False))))
    return out


def environment_help(profile_name: str, missing: list[tuple[str, str, bool]]) -> str:
    """What `m2m run` prints when backend environments are missing: which, and how to set
    them up (`m2m setup`, m2m.envsetup)."""
    lines = [f"profile {profile_name}: backend environments missing (nothing was run):"]
    lines += [f"  {env}/bin/python, for {mid}" for env, mid, _ in missing]
    lines.append(
        f"Set them up once per machine: m2m setup --profile {profile_name} (--dry-run first "
        "shows the download and each model's licence; docs/USAGE.md, 'Setup')."
    )
    if all(split for _, _, split in missing):
        lines.append(
            "Only the split charts need them: --profile "
            f"{WHOLE_SONG_PROFILE} writes the whole-song charts alone."
        )
    return "\n".join(lines)


def cmd_run(a) -> int:
    from m2m.paths import default_work_dir
    from m2m.pipeline import Pipeline, load_profile, with_overrides

    if not Path(a.song).is_file():
        print(f"run: no such file: {a.song}", file=sys.stderr)
        return 2
    try:
        base = load_profile(a.profile)
    except FileNotFoundError:
        from m2m.paths import profiles_dir

        print(
            f"run: no profile {a.profile!r}: the profiles are the .yaml files in "
            f"{profiles_dir()} (docs/USAGE.md, 'Profiles')",
            file=sys.stderr,
        )
        return 2
    profile = with_overrides(
        base,
        bpm=a.bpm,
        offset_ms=a.offset_ms,
        tempo_map=a.tempo_map,
        oracle=_csv(a.oracle),
        tempo_scale="2" if a.double_tempo else "1/2" if a.half_tempo else None,
    )
    if _csv(a.oracle) and not a.truth:
        print("--oracle needs --truth", file=sys.stderr)
        return 2
    if profile.select.backend != base.select.backend and not a.quiet:
        print(
            "note: the learned note selection needs the detected tempo and drums; this run "
            "selects with split_wide_pool's rules",
            file=sys.stderr,
        )
    if missing := missing_environments(profile):  # before minutes of separation, not after
        print(environment_help(profile.name, missing), file=sys.stderr)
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
    lines, level_warned = _tempo_report(res.chart, profile)
    print("\n".join(lines))
    for w in v.get("warnings", []):
        if level_warned and w.startswith("low tempo confidence"):
            continue  # in the beat-level warning above
        print(f"  warning: {w}")
    for e in res.errors:
        print(f"  error: {e}", file=sys.stderr)
    if res.valid and a.export:
        # The run's stems give the vocal stem for pitch lines; they are copied only on request.
        stems = _run_stems_dir(res)
        if a.export_stems and stems is None:
            print("  warning: no separated stems in this run; exporting without them")
        return _export(res.out_dir / "chart.json", Path(a.export), a, stems, a.export_stems)
    return 0 if res.valid else 1


def _run_stems_dir(res) -> Path | None:
    """The run's separated stems: the 10_stems directory of the separator in provenance."""
    models = res.chart.get("provenance", {}).get("models", {})
    for d in sorted((res.work_dir / "10_stems").glob("*/stems.json")):
        meta = read_json(d)
        if meta.get("backend") in models and meta.get("stems"):
            return d.parent
    return None


def _export(chart: Path, out: Path, a, stems_dir: Path | None, copy_stems: bool = True) -> int:
    from m2m.beatmap.export import ExportError, ExportOptions, export_package

    vocal = getattr(a, "vocal_stem", None)
    opts = ExportOptions(
        audio=getattr(a, "audio", "copy"),
        stems_dir=stems_dir,
        copy_stems=copy_stems,
        pitch=getattr(a, "pitch", "auto"),
        vocal_stem=Path(vocal) if vocal else None,
        title=getattr(a, "title", None),
        artist=getattr(a, "artist", None),
        pieces=not getattr(a, "no_pieces", False),
        min_piece_notes=getattr(a, "min_piece_notes", 16),
        gap_ms=getattr(a, "gap_ms", 60.0),
        detail=getattr(a, "detail", "full"),
    )
    had_preview = (out / "preview.html").exists()  # the export removes the stale page
    try:
        res = export_package(chart, out, opts)
    except ExportError as e:
        print(f"export: {e}", file=sys.stderr)
        return 1
    m = res.manifest
    t = m["timing"]["measured"]
    print(
        f"{out / 'manifest.json'}: {len(m['maps'])} maps, {t['times']} times, rounding error "
        f"max {t['max_error_ms']:.3f} ms ("
        + ", ".join(f"{k} ms {v:.0%}" for k, v in t["within_ms"].items())
        + ")"
    )
    for e in m["maps"]:
        checks = ", ".join(f"{k} {v}" for k, v in e["checks"].items())
        print(
            f"  {e['id']:<20} {e['notes']:>5} notes {e['holds']:>4} holds "
            f"{e['nps']:5.2f}/s" + (f"  [{checks}]" if checks else "")
        )
    for p in m["pitch"]:
        print(
            f"  pitch lines {p['file']}: {p['phrases']} phrases, {p['voiced_ms'] / 1000:.1f} s voiced ({p['tracker']})"
        )
    for w in m["warnings"]:
        print(f"  warning: {w}")
    # A preview left by a previous export would show the old maps: refresh it too.
    if getattr(a, "preview", False) or had_preview:
        from m2m.beatmap.preview import write_preview

        print(f"preview: {write_preview(out)}")
    return 0


def cmd_export(a) -> int:
    return _export(Path(a.chart), Path(a.out), a, Path(a.stems) if a.stems else None)


def cmd_preview(a) -> int:
    from m2m.beatmap.loader import BeatmapError
    from m2m.beatmap.preview import PreviewError, write_preview

    root = Path(a.package)
    if root.name == "manifest.json":
        root = root.parent
    try:
        print(write_preview(root, Path(a.out) if a.out else None))
    except (BeatmapError, PreviewError, FileNotFoundError) as e:
        print(f"preview: {e}", file=sys.stderr)
        return 1
    return 0


def _tempo_report(chart: dict, profile) -> tuple[list[str], bool]:
    """Lines on the chart's tempo, and whether they include the beat-level warning: when a
    detected tempo may be at the wrong level (m2m.tempo_level.level_check), how to try twice
    or half of it (`--double-tempo`, `--half-tempo`)."""
    from fractions import Fraction

    from m2m import tempo_level as tl

    tm, sr = chart["tempo_map"], chart["audio"]["sample_rate"]
    bpm = tl.main_bpm(tm, sr)
    n_seg = len(tm["anchors"]) - 1
    segs = f" ({n_seg} segments)" if n_seg > 1 else ""
    if profile.tempo.backend in ("override", "oracle") and "bpm" in profile.tempo.params:
        return [f"  tempo: {tl.bpm_text(bpm)} BPM{segs}, user tempo"], False
    if profile.tempo.backend == "oracle" or profile.tempo.params.get("tempo_map"):
        return [f"  tempo: {tl.bpm_text(bpm)} BPM{segs}, given"], False
    conf = tm.get("confidence")
    conf_text = "" if conf is None else f", confidence {conf:.2f}"
    scale = Fraction(profile.tempo_scale)
    if scale != 1:
        how = "twice" if scale == 2 else "half" if scale == Fraction(1, 2) else f"{scale} x"
        flag = {Fraction(2): " (--double-tempo)", Fraction(1, 2): " (--half-tempo)"}.get(scale, "")
        return [
            f"  tempo: {tl.bpm_text(bpm)} BPM{segs}, {how} the detected "
            f"{tl.bpm_text(bpm / float(scale))}{conf_text}{flag}"
        ], False
    lines = [f"  tempo: {tl.bpm_text(bpm)} BPM{segs} detected{conf_text}"]
    if tl.chosen_double(tm):  # the tempo stage doubled the tracker's level (track O)
        lines[0] += (
            f", twice the tracker's {tl.bpm_text(bpm / 2)} (beat level rule). If the beat you "
            f"hear is {tl.bpm_text(bpm / 2)} BPM, rerun with --half-tempo"
        )
        return lines, False
    chk = tl.level_check(tm, sr)
    if chk is None:
        return lines, False
    order = [("--double-tempo", 2.0), ("--half-tempo", 0.5)]
    if chk["first"] != 2:
        order.reverse()
    tries = " or ".join(f"{flag} ({tl.bpm_text(bpm * f)} BPM)" for flag, f in order)
    lines.append(
        f"  warning: the beat level may be wrong ({'; '.join(chk['reasons'])}). If the beat "
        f"you hear is not {tl.bpm_text(bpm)} BPM, rerun with {tries}; the separation and the "
        "tempo stay cached. Any other tempo: --bpm"
    )
    return lines, True


def cmd_validate(a) -> int:
    from m2m.validate import validate_bytes

    failed = False
    for path in a.files:
        try:
            data = Path(path).read_bytes()
        except OSError as e:
            print(f"{path}: cannot read: {e}", file=sys.stderr)
            failed = True
            continue
        errors = validate_bytes(data, strict=True, snap_tolerance_ms=a.snap_tolerance_ms)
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


def cmd_structref(a) -> int:
    from m2m import tierc_struct
    from m2m.paths import datasets_dir, repo_root

    out = Path(a.out or datasets_dir() / "tier_c_struct")
    index = tierc_struct.generate(out, repo_root())
    print(f"{index['dataset']} -> {out}")
    for item in index["items"]:
        truth = read_json(out / item["truth"])
        print(
            f"  {item['case']}: "
            + " ".join(f"{s['label'][:3]}{s['repeat_cluster'] or ''}" for s in truth["sections"])
        )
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


def cmd_synth808(a) -> int:
    from m2m import synth_808
    from m2m.paths import datasets_dir

    cases = synth_808.CASES
    if a.cases:
        wanted = set(_csv(a.cases))
        cases = tuple(c for c in cases if c.id in wanted)
    out = Path(a.out or datasets_dir() / "tier_a_808")
    print(f"track S 808 set -> {out}")
    index = synth_808.generate(out, cases)
    for cid, info in index["cases"].items():
        print(f"  {cid}: {info['n_kicks']} kicks, {info['duration_s']:.1f} s")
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
            for s in ("stems", "tempo", "events")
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
        mad = rec.get("mad_ms")
        print(
            f"  bias {rec['bias_ms']:+.3f} ms (n={rec.get('n')}, mad "
            f"{'-' if mad is None else f'{mad:.3f}'} ms, "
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
        reuse_work=a.reuse_work,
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
        bpm=a.bpm,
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
    truth = read_json(a.truth) if a.truth else None
    case_json = Path(a.truth).parent / "case.json" if a.truth else None
    spec = read_json(case_json).get("spec") if case_json and case_json.exists() else None
    table = cm.corruption_table(doc, cm.envelope_for(a.chart), truth=truth, case_spec=spec)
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
        "holds",
        *(f"hold_precision_{t}ms" for t in cm.TOLERANCES_MS),
        *(f"hold_recall_{t}ms" for t in cm.TOLERANCES_MS),
        "sustain_coverage",
        "hold_spill",
        "hold_overlap",
        "hold_repeat_consistency",
        "hold_time_share",
        "density_err_holds",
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


def _is_package(path: Path) -> bool:
    return (path.is_dir() and (path / "manifest.json").exists()) or path.name == "manifest.json"


def cmd_audition(a) -> int:
    from m2m import audition

    target = Path(a.chart)
    if _is_package(target):
        from m2m.beatmap.audition import PackageAuditionError, render_map
        from m2m.beatmap.loader import BeatmapError, load_package

        root = target.parent if target.name == "manifest.json" else target
        if a.tier:
            print(
                "audition: --tier is for a chart.json; give a package map with --map",
                file=sys.stderr,
            )
            return 2
        if getattr(a, "pitch", None):
            from m2m.beatmap.audition import render_pitch

            try:
                out = render_pitch(
                    root,
                    a.pitch,
                    Path(a.out) if a.out else None,
                    a.mode,
                    audio=Path(a.audio) if a.audio else None,
                )
            except (PackageAuditionError, BeatmapError) as e:
                print(f"audition: {e}", file=sys.stderr)
                return 1
            print(out)
            return 0
        if not a.map:
            ids = load_package(root).map_ids()
            print(f"audition: give --map, one of: {', '.join(ids)}", file=sys.stderr)
            return 2
        try:
            out = render_map(
                root,
                a.map,
                Path(a.out) if a.out else None,
                a.mode,
                hold_db=a.hold_db,
                holds=not a.no_holds,
                audio=Path(a.audio) if a.audio else None,
            )
        except (PackageAuditionError, BeatmapError) as e:
            print(f"audition: {e}", file=sys.stderr)
            return 1
        print(out)
        return 0
    if a.map or a.audio:
        print("audition: --map and --audio are for a beatmap package directory", file=sys.stderr)
        return 2
    print(
        audition.render(
            target,
            a.tier,
            Path(a.out) if a.out else None,
            a.mode,
            hold_db=a.hold_db,
            holds=not a.no_holds,
        )
    )
    return 0


def cmd_backends(a) -> int:
    from m2m import lattice, ring, sustain
    from m2m import vocal_pitch as vp
    from m2m.stages import REGISTRY, load_backends, load_bias

    load_backends()
    problems = []
    timed = [(mid, info) for mid, info in sorted(lattice.REFINE_RULES.values())]
    # Timing models of the lattice that are no stage backend, listed and checked as the
    # registered ones: (model id, info, how to calibrate). Track E's bass-stem 808 notes and
    # ring-out ends of drums that ring; track G's pitch trackers (the beatmap's pitch lines).
    lattice_models = [
        (sustain.BASS_MODEL_ID, sustain.BASS_INFO, sustain.BASS_CALIBRATE),
        (ring.MODEL_ID, ring.INFO, ring.CALIBRATE),
    ]
    lattice_models += [
        (vp.model_id(k), info, f"{vp.CALIBRATE} --trackers {k}") for k, info in vp.TRACKERS.items()
    ]
    hints = {mid: hint for mid, _i, hint in lattice_models}
    rows = [
        (f"{stage}.{key}", cls.info)
        for stage, items in REGISTRY.items()
        for key, cls in sorted(items.items())
    ]
    for mid, i in rows + [(mid, i) for mid, i, _h in lattice_models]:
        bias = ""
        if i.measures_time:
            timed.append((mid, i))
            b = load_bias(mid, i.version)
            bias = f"  bias {b.bias_ms:+.3f} ms ({b.status}{'' if b.stable else ', unstable'})"
        if mid == sustain.BASS_MODEL_ID and i.measures_time:  # two timing paths, one file
            bias += f"; flux-peak path, attack-start path {sustain.bass_biases()['attack']:+.3f} ms"
        if mid == ring.MODEL_ID and i.measures_time:  # an end bias per class, one file
            by = ring.end_biases()["by_class"]
            bias += "; end bias " + ", ".join(f"{k} {v:+.1f} ms" for k, v in sorted(by.items()))
            bias += "" if ring.DEFAULTS["end_bias"] else " (not removed: lattice.ring.end_bias)"
        if not a.check:
            print(f"{mid:<24} {i.version:<7} {i.license_class:<15} {i.name}{bias}")
    for mid, info in timed:
        b = load_bias(mid, info.version)
        if b.status != "measured":
            hint = hints.get(mid, f"m2m calibrate {mid}")
            problems.append(f"{mid}: timing bias {b.status} (run: {hint})")
    if a.check:  # the profile's environments and weights (m2m setup creates them)
        from m2m import envsetup
        from m2m.paths import shared_dir

        missing = envsetup.problems(envsetup.needs([a.profile], pitch=a.pitch))
        if missing:
            problems.append(f"profile {a.profile}: missing in {shared_dir()}:")
            problems += [f"  {m}" for m in missing]
            problems.append(
                f"run: m2m setup --profile {a.profile}"
                + (f" --pitch {a.pitch}" if a.pitch != "auto" else "")
                + " (--dry-run first: sizes and licences)"
            )
    for msg in problems:
        print(msg, file=sys.stderr)
    if a.check and not problems:
        print(
            f"{len(timed)} timing backends calibrated for their current versions; profile "
            f"{a.profile}'s environments and weights are in place"
        )
    return 1 if a.check and problems else 0


def cmd_setup(a) -> int:
    from m2m import envsetup

    return envsetup.run_setup(
        list(a.profile or ["default"]),
        pitch=a.pitch,
        env_names=list(_csv(a.envs)),
        weights_from=Path(a.weights_from) if a.weights_from else None,
        dry_run=a.dry_run,
    )


def cmd_sepeval(a) -> int:
    from m2m import sepeval
    from m2m.paths import tier_a_dir

    dataset = Path(a.dataset) if a.dataset else tier_a_dir()
    if a.what == "sources":
        rec = sepeval.calibrate_sources(dataset, _csv(a.cases) or sepeval.CALIBRATION_CASES)
        for src, table in rec["biases"]["ms"].items():
            print(f"  {src}: " + ", ".join(f"{k} {v:+.2f}" for k, v in table.items()))
        return 0
    if a.what == "separator":
        for key in _csv(a.separators):
            rec = sepeval.calibrate_separator(
                f"stems.{key}", dataset, _csv(a.cases) or sepeval.CALIBRATION_CASES
            )
            print(f"stems.{key}: bias {rec['bias_ms']:+.3f} ms, stable {rec['stable']}")
        return 0
    if a.what == "matrix" and a.detector == "flux":
        res = sepeval.run_detector_matrix(
            dataset,
            _csv(a.variants) or ("flac",),
            _csv(a.cases) or None,
            _csv(a.separators) or sepeval.SEPARATORS,
            _csv(a.sources) or ("mixture_full", "stem", "hybrid"),
            write=not a.dry_run,
        )
        for variant, r in res.items():
            m = r["metrics"]
            print(
                f"{variant:<36} f1@5 drums {m.get('f1_5ms.drums')} bass {m.get('f1_5ms.bass')}  p95 {m['timing_p95_ms']}"
            )
        return 0
    if a.what == "matrix":
        res = sepeval.run_matrix(
            dataset,
            _csv(a.variants) or ("flac",),
            _csv(a.cases) or None,
            _csv(a.separators) or sepeval.SEPARATORS,
            _csv(a.sources) or sepeval.SOURCES,
            a.jitter_ms,
            write=not a.dry_run,
            substem_bases=_csv(a.substem_bases) or None,
        )
        for variant, r in res.items():
            m = r["metrics"]
            print(
                f"{variant:<32} p95 {m['timing_p95_ms']:.2f}  p99 {m['timing_p99_ms']:.2f}  "
                f"f1@5 {m['f1_5ms']:.3f}  f1@10 {m['f1_10ms']:.3f}  {r.get('_path', '')}"
            )
        return 0
    if a.what == "tierc":
        from m2m.paths import datasets_dir

        songs = _csv(a.cases) or tuple(
            sorted(p.name for p in (datasets_dir() / "user_songs").glob("*.mp3"))
        )
        for name in songs:
            doc = sepeval.tier_c(
                datasets_dir() / "user_songs" / name,
                _csv(a.separators) or ("hpss", "htdemucs_ft", "bs_roformer_sw"),
            )
            print(sepeval.write_diagnostic(f"tierc_{doc['song_id']}", doc))
        return 0
    if a.what == "substems":
        rec = sepeval.calibrate_substems(
            _csv(a.cases) or sepeval.CALIBRATION_CASES, write=not a.dry_run
        )
        print({c: round(v, 3) for c, v in rec["biases_ms"].items()}, rec["n"], rec["missing"])
        return 0
    if a.what == "summary":
        print(
            sepeval.summary_markdown(a.dataset_name or sepeval.tier_a_name(), a.items_sha), end=""
        )
        return 0
    if a.what == "repeat":
        for key in _csv(a.separators):
            for case in _csv(a.cases) or ("song_44",):
                doc = sepeval.repeat_check(key, dataset, case, shift_s=a.shift_s)
                print(sepeval.write_diagnostic(f"repeat_{key}_{case}", doc), doc["deterministic"])
        return 0
    return 2


def cmd_egmd(a) -> int:
    from m2m import egmd
    from m2m.paths import datasets_dir

    subset = Path(a.subset or datasets_dir() / "egmd_subset")
    if a.fetch:
        m = egmd.fetch(subset, a.n, a.seed)
        print(f"fetched {m['bytes_fetched'] / 1e6:.1f} MB into {subset}")
    out = Path(a.out or datasets_dir() / "tier_b_egmd_mix")
    index = egmd.build(subset, out)
    print(f"{len(index['items'])} items in {out}, items_sha256 {index['items_sha256'][:12]}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="m2m", description="MP3 in, rhythm-game chart out.")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run the pipeline on one song")
    r.add_argument("song")
    r.add_argument("--out", required=True, help="writes audio.flac, chart.json, validation.json")
    r.add_argument("--profile", default="default")
    r.add_argument("--work", help="per-song work directories (default ./work or $M2M_WORK)")
    r.add_argument("--force", action="store_true", help="ignore cached stage outputs")
    r.add_argument(
        "--bpm",
        help="bypass tempo detection: exact BPM, e.g. 128 or 93.5; use it when the detected "
        "beat level is not the one you hear (e.g. 75 detected, 150 heard)",
    )
    lvl = r.add_mutually_exclusive_group()
    lvl.add_argument(
        "--double-tempo",
        action="store_true",
        help="twice the detected tempo: each detected beat splits in two (separation, tempo "
        "and other cached stages are reused)",
    )
    lvl.add_argument(
        "--half-tempo",
        action="store_true",
        help="half the detected tempo: every other detected beat (cached stages are reused)",
    )
    r.add_argument("--offset-ms", help="time of the first downbeat in the canonical audio, ms")
    r.add_argument("--tempo-map", help="a tempo_map object or chart file to use as is")
    r.add_argument("--truth", help="ground-truth chart (Tier A truth.chart.json) for oracle stages")
    r.add_argument("--oracle", help="stages fed from --truth: stems,tempo,events,structure")
    r.add_argument("-q", "--quiet", action="store_true")
    r.add_argument("--export", metavar="DIR", help="also write the game's beatmap package here")
    r.add_argument(
        "--export-stems", action="store_true", help="with --export: include the separated stems"
    )
    r.add_argument(
        "--pitch",
        default="auto",
        help="with --export: vocal pitch lines from the run's vocal stem: auto (default "
        "tracker), off, or a tracker (pyin, crepe)",
    )
    r.set_defaults(func=cmd_run)

    ex = sub.add_parser(
        "export", help="write a beatmap package for the game (docs/formats/m2m-beatmap.md)"
    )
    ex.add_argument("chart", help="a chart.json beside its canonical audio")
    ex.add_argument("--out", required=True, help="package directory (new, or a previous package)")
    ex.add_argument(
        "--audio",
        choices=["copy", "wav", "none"],
        default="copy",
        help="copy the canonical FLAC (default), write the same PCM as WAV, or leave it out",
    )
    ex.add_argument("--stems", help="a stems directory (<stem>.flac, stems.json) to include")
    ex.add_argument(
        "--pitch",
        default="auto",
        help="vocal pitch lines for a microphone: auto (the default tracker, when the package "
        "has vocals and a vocal stem is given), off, or a tracker (pyin, crepe)",
    )
    ex.add_argument(
        "--vocal-stem", help="the vocal stem for pitch lines (default: --stems' vocals)"
    )
    ex.add_argument("--title", help="song title (default: the source file's name)")
    ex.add_argument("--artist")
    ex.add_argument("--no-pieces", action="store_true", help="no per-piece drum maps")
    ex.add_argument(
        "--min-piece-notes",
        type=int,
        default=16,
        help="a drum piece gets maps when its hardest tier has this many notes (default 16)",
    )
    ex.add_argument(
        "--gap-ms", type=float, default=60.0, help="short-gap check threshold (default 60)"
    )
    ex.add_argument(
        "--detail",
        choices=["full", "core"],
        default="full",
        help="core: notes carry only time_ms, lane, type, end_time_ms",
    )
    ex.add_argument(
        "--preview",
        action="store_true",
        help="also write preview.html into the package (m2m preview)",
    )
    ex.set_defaults(func=cmd_export)

    pv = sub.add_parser(
        "preview", help="write preview.html: a self-contained page to check a package's maps"
    )
    pv.add_argument("package", help="a beatmap package directory")
    pv.add_argument("--out", help="the page (default: <package>/preview.html)")
    pv.set_defaults(func=cmd_preview)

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

    s8 = sub.add_parser("synth808", help="track S: generate the 808-kick set (tier_a_808)")
    s8.add_argument("--out", help="default shared/datasets/tier_a_808")
    s8.add_argument("--cases", help="comma-separated case ids (default all)")
    s8.set_defaults(func=cmd_synth808)

    sr_ = sub.add_parser(
        "structref", help="track R: build Tier C structure references from the human's answers"
    )
    sr_.add_argument("--out", help="default shared/datasets/tier_c_struct")
    sr_.set_defaults(func=cmd_structref)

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
    b.add_argument(
        "--reuse-work",
        action="store_true",
        help="with --keep-work: reuse cached stages whose keys match (profiles sharing a "
        "separation compute it once); cost adds the reused stages' recorded time",
    )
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
    sb.add_argument("--bpm", help="tempo from the user override at this BPM (as m2m run --bpm)")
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

    au = sub.add_parser(
        "audition", help="render a click overlay for one tier of a chart or one map of a package"
    )
    au.add_argument("chart", help="a chart.json, or a beatmap package directory (with --map)")
    au.add_argument("--tier", help="chart: tier id (default: the hardest)")
    au.add_argument("--map", help="package: map id (e.g. drums.kick.easy)")
    au.add_argument(
        "--pitch",
        metavar="PART",
        help="package: sing a part's pitch lines back as a tone over the song (e.g. vocals)",
    )
    au.add_argument(
        "--audio",
        help="package: audio to use instead of its audio.file (must match audio.pcm_sha256)",
    )
    au.add_argument("--out")
    au.add_argument(
        "--mode", choices=["mix", "split"], default="mix", help="split: music left, clicks right"
    )
    au.add_argument(
        "--hold-db", type=float, default=-20.0, help="level of the tone sounded through each hold"
    )
    au.add_argument("--no-holds", action="store_true", help="clicks only, holds as taps")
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

    bk = sub.add_parser(
        "backends",
        help="list registered backends (and the lattice's lattice.bass808) with licence and bias",
    )
    bk.add_argument(
        "--check",
        action="store_true",
        help="fail if a timing backend has no bias measured for its current version, or if "
        "an environment or weight the profile needs is missing",
    )
    bk.add_argument(
        "--profile", default="default", help="with --check: the profile whose environments to check"
    )
    bk.add_argument(
        "--pitch",
        default="auto",
        help="with --check: the export's pitch tracker to check too: auto (CREPE, when the "
        "profile separates a vocal stem), crepe, pyin, off",
    )
    bk.set_defaults(func=cmd_backends)

    st = sub.add_parser(
        "setup",
        help="create the backend environments a profile needs and fetch their weights",
    )
    st.add_argument(
        "--profile",
        action="append",
        help="a profile to set up (repeatable; default: default)",
    )
    st.add_argument(
        "--pitch",
        default="auto",
        help="the export's pitch tracker to set up too: auto (CREPE, when a profile separates "
        "a vocal stem), crepe, pyin, off",
    )
    st.add_argument("--envs", help="also these environments, by name (comma-separated)")
    st.add_argument(
        "--weights-from",
        metavar="DIR",
        help="another shared directory to take weights from (hard links), e.g. a checkout's "
        "shared/",
    )
    st.add_argument(
        "--dry-run",
        action="store_true",
        help="print what would be created and downloaded, with sizes and licences; change nothing",
    )
    st.set_defaults(func=cmd_setup)

    se = sub.add_parser("sepeval", help="track S: separator x timing-source evaluation")
    se.add_argument(
        "what",
        choices=["sources", "separator", "matrix", "repeat", "summary", "tierc", "substems"],
    )
    se.add_argument("--dataset-name", help="summary: dataset name in the result files")
    se.add_argument("--items-sha", help="summary: only results on this item list")
    se.add_argument("--dataset", help="default shared/datasets/tier_a")
    se.add_argument(
        "--separators", help="comma-separated stems backends (matrix: plus none, oracle)"
    )
    se.add_argument("--sources", help="timing sources (default all)")
    se.add_argument("--cases")
    se.add_argument("--variants", help="default flac")
    se.add_argument("--jitter-ms", type=float, default=10.0)
    se.add_argument("--substem-bases", help="matrix: separators DrumSep splits (source substem)")
    se.add_argument(
        "--detector", choices=["oracle", "flux"], default="oracle", help="matrix: fixed detector"
    )
    se.add_argument(
        "--shift-s", type=float, default=1.2345, help="repeat: delay for the shift test (0: skip)"
    )
    se.add_argument("--dry-run", action="store_true")
    se.set_defaults(func=cmd_sepeval)

    eg = sub.add_parser("egmd", help="track S Tier B: E-GMD drums mixed with synthesized backing")
    eg.add_argument(
        "--fetch", action="store_true", help="download the subset first (range requests)"
    )
    eg.add_argument("--n", type=int, default=16)
    eg.add_argument("--seed", type=int, default=0)
    eg.add_argument("--subset", help="default shared/datasets/egmd_subset")
    eg.add_argument("--out", help="default shared/datasets/tier_b_egmd_mix")
    eg.set_defaults(func=cmd_egmd)

    a = p.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
