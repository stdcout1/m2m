"""Track V (detect): score one commit's constructed-set benches (construct.sh's `score` step).

For each run suffix (construct<v>+oracle_stems, ...) it takes, per profile, the latest result
file of variant vocal_<name>+<suffix> stamped with --sha, then:
- debias (vocal_bench.py debias --shift-from calibration): each variant's median signed error,
  measured on the calibration group's songs, removed from every song (its own extra shift; the
  pipeline has already removed the backend's calibrated bias); not for a run without
  calibration songs (the separated run on the evaluation group);
- subset (vocal_bench.py subset --group evaluation): the evaluation group's 10 songs;
- ci and rank (scripts/split_bench.py) on four sets: all songs and the evaluation group's, each
  as measured and debiased; with both batches of tier_b_vocal_construct@0.3.0, each batch's
  evaluation songs as well. Rank keys: BENCHMARK.md rule 2 on the tight truth (p95, then F1 at
  10 ms).
Writes <out>/<suffix>.<set>.ci.txt and .rank.txt, <out>/cost.txt (cost.py on --work) and
<out>/files.txt (every input and derived file).

Usage: construct_score.py --dataset D --sha SHA --out DIR --suffixes S1,S2 --profiles P1,P2
                          [--work W]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from vocal_bench import group_items  # noqa: E402

ROOT = HERE.parents[2]
RESULTS = ROOT / "shared" / "results" / "SPLIT"
CI_KEYS = (
    "f1_tight_5ms,f1_tight_10ms,f1_tight_20ms,f1_tight_50ms,timing_p95_ms_tight,"
    "timing_bias_ms_tight,f1_10ms,timing_p95_ms"
)
RANK_KEYS = "timing_p95_ms_tight,f1_tight_10ms"
# tier_b_vocal_construct@0.3.0's two batches, by item id: vocadito (Track01986/flac) and
# VocalSet (Track01929_vs/flac)
BATCHES = {"evaluation_vocadito": r"^Track\d+/", "evaluation_vocalset": r"_vs/"}


def variant(profile: str, suffix: str) -> str:
    return f"vocal_{profile.removeprefix('split_vocal_')}+{suffix}"


def latest(var: str, sha: str) -> Path | None:
    files = sorted((RESULTS / var).glob(f"*_{sha}.split.json"))
    return files[-1] if files else None


def run(args: list[str], dst: Path | None = None) -> str:
    r = subprocess.run([sys.executable, *args], capture_output=True, text=True, check=False)
    text = r.stdout + (f"\n[stderr]\n{r.stderr}" if r.returncode else "")
    if dst is not None:
        dst.write_text(text)
    if r.returncode:
        print(f"{' '.join(args[:2])}: exit {r.returncode}\n{r.stderr}", file=sys.stderr)
    return text


def derived(path: Path, tag: str) -> Path:
    return path.with_name(path.name.replace(".split.json", f"{tag}.split.json"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--suffixes", required=True)
    ap.add_argument("--profiles", required=True)
    ap.add_argument("--work")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    vb, sb = str(HERE / "vocal_bench.py"), str(ROOT / "scripts" / "split_bench.py")
    listing = []
    for suffix in a.suffixes.split(","):
        found = {p: latest(variant(p, suffix), a.sha) for p in a.profiles.split(",")}
        missing = [p for p, f in found.items() if f is None]
        if missing:
            print(f"{suffix}: no result at {a.sha} for {', '.join(missing)}; skipped")
            continue
        names = ",".join(p.removeprefix("split_vocal_") for p in found)
        raw = [found[p] for p in found]
        songs = set(json.loads(raw[0].read_text())["songs"])
        if songs & group_items(Path(a.dataset), "calibration"):
            run(
                [
                    vb,
                    "debias",
                    *map(str, raw),
                    "--dataset",
                    a.dataset,
                    "--shift-from",
                    "calibration",
                ]
            )
            deb = [derived(f, ".debiased_calibration") for f in raw]
        else:  # e.g. the separated run, on the evaluation group's songs only
            deb = []
        run([vb, "subset", *map(str, raw + deb), "--dataset", a.dataset, "--group", "evaluation"])
        sets = {"all": raw, "evaluation": [derived(f, ".evaluation") for f in raw]}
        if deb:
            sets["all_debiased"] = deb
            sets["evaluation_debiased"] = [derived(f, ".evaluation") for f in deb]
        if any("_vs/" in k for k in songs):  # both batches: each batch's evaluation songs too
            for tag, rx in BATCHES.items():
                run([vb, "subset", *map(str, raw + deb), "--dataset", a.dataset,
                     "--group", "evaluation", "--match", rx, "--tag", tag])  # fmt: skip
                sets[tag] = [derived(f, f".{tag}") for f in raw]
                if deb:
                    sets[f"{tag}_debiased"] = [derived(f, f".{tag}") for f in deb]
        for name, files in sets.items():
            fs = list(map(str, files))
            listing += [f"{suffix}.{name}: {f}" for f in fs]
            run(
                [sb, "ci", *fs, "--names", names, "--keys", CI_KEYS],
                out / f"{suffix}.{name}.ci.txt",
            )
            run(
                [sb, "rank", *fs, "--names", names, "--keys", RANK_KEYS],
                out / f"{suffix}.{name}.rank.txt",
            )
        print(f"{suffix}: scored {names}")
    if a.work:
        run([str(HERE / "cost.py"), a.work], out / "cost.txt")
    (out / "files.txt").write_text("\n".join(listing) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
