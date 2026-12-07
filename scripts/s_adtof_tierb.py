"""Track S: ADTOF's drum hits on Tier B, refined by each timing source (harness script).

The matrices bracket the real case: oracle candidates start +-10 ms off, flux onsets start
on an envelope peak. ADTOF (main's events_adtof, 100 frames per second) is the drum
detector Phase 3 is likely to use; this measures what each timing source does to its times.
Detection: adtof_mix on the mixture, and adtof_drumstem on htdemucs_ft's drum stem; each with
its calibrated bias removed. ADTOF runs under the heavy-job lock, one groove at a time.
Scored class-aware per drum class against the drum truth (metrics.events_song).
Writes shared/results/S/diagnostics/adtof_tierb.json.
Usage: python scripts/s_adtof_tierb.py SCRATCH_DIR (Tier B built by `m2m egmd`; separations
are reused from the track S cache, or run under the heavy-job lock).
"""

import copy
import sys
import time
from collections import defaultdict
from pathlib import Path

from m2m import metrics
from m2m import sepeval as se
from m2m.backends.stems_audio_separator import heavy_lock
from m2m.paths import shared_dir
from m2m.pipeline import git_sha
from m2m.stages import load_bias, make_backend
from m2m.timing_source import DEFAULTS, EnvelopeBank, refine

TB = shared_dir() / "datasets" / "tier_b_egmd_mix"
CASES = ("egmd01", "egmd02", "egmd03", "egmd05", "egmd06", "egmd07", "egmd08")
CELLS = [
    ("raw", None),
    ("none", "mixture_full"),
    ("none", "mixture"),
    ("hpss", "stem"),
    ("htdemucs_ft", "stem"),
    ("htdemucs_ft", "stem_band"),
    ("htdemucs_ft", "hybrid"),
    ("bs_roformer_sw", "stem"),
    ("bs_roformer_sw", "stem_band"),
    ("oracle", "stem"),
    ("oracle", "stem_band"),
]
SCRATCH = Path(sys.argv[1])  # where ADTOF writes its activations


def detect(key, inp, out_dir):
    b = make_backend("events", key, {})
    out_dir.mkdir(parents=True, exist_ok=True)
    with heavy_lock():
        t0 = time.perf_counter()
        rows = b.detect(inp, out_dir)
        wall = time.perf_counter() - t0
    bias = load_bias(f"events.{key}", b.info.version).samples(inp.audio.sample_rate)
    return [{**r, "sample": r["sample"] - bias} for r in rows], wall


cfg = dict(DEFAULTS)
biases = se.load_source_biases()
_, items = se.dataset_items(TB, ("flac",), CASES)
songs = defaultdict(list)
walls = defaultdict(float)
audio_s = 0.0
for item in items:
    it = se.prepare(TB, item, se.work_root())
    sr = it.inp.audio.sample_rate
    audio_s += it.inp.audio.duration_s
    truth = [
        {**e, "class": se.label(e["stem"], e["class"])}
        for e in it.truth["events"]
        if e["stem"] == "drums"
    ]
    mix = EnvelopeBank(it.inp.audio.mono(), sr, cfg)
    outs = {
        k: se.separate(it, k, {}, None) for k in ("hpss", "htdemucs_ft", "bs_roformer_sw", "oracle")
    }
    banks = {k: se.banks_for(o, sr, cfg) for k, o in outs.items()}
    dets = {}
    dets["adtof_mix"], w = detect("adtof_mix", it.inp, SCRATCH / it.id.replace("/", "_") / "mix")
    walls["adtof_mix"] += w
    inp2 = copy.copy(it.inp)
    inp2.stems = {"drums": outs["htdemucs_ft"].stems["drums"]}
    dets["adtof_drumstem(htdemucs_ft)"], w = detect(
        "adtof_drumstem", inp2, SCRATCH / it.id.replace("/", "_") / "drumstem"
    )
    walls["adtof_drumstem(htdemucs_ft)"] += w
    for dname, cands in dets.items():
        for sep, src in CELLS:
            pred = []
            for c in cands:
                if src is None:
                    s = c["sample"]
                else:
                    offs = se.stem_offsets(sep) if sep not in ("oracle", "none") else {}
                    s = refine(
                        c["sample"],
                        "drums",
                        c["class"],
                        src,
                        mix,
                        banks.get(sep, {}),
                        biases,
                        cfg,
                        offs,
                    ).sample
                pred.append({"sample": s, "class": c["class"]})
            songs[(dname, f"{sep}+{src}" if src else "raw")].append(
                metrics.events_song(truth, pred, sr)
            )
    print(it.id, {k: len(v) for k, v in dets.items()}, flush=True)

doc = {
    "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "git_sha": git_sha(),
    "dataset": "tier_b_egmd_mix@0.1.1",
    "items": [i["id"] if "id" in i else i["case"] for i in items],
    "method": "ADTOF drum hits (bias removed) refined by each timing source; class-aware matching "
    "per drum class against the drum truth; per-class timing with no extra bias removal.",
    "adtof_wall_s_per_audio_min": {k: v * 60.0 / audio_s for k, v in walls.items()},
    "cells": {f"{d} | {c}": metrics.aggregate_events(s) for (d, c), s in songs.items()},
}
path = se.write_diagnostic("adtof_tierb", doc)
print(path)


def f(v, n=2):
    return "-" if v is None else f"{v:.{n}f}"


for d in dets:
    print(f"\n{d}\n| cell | f1 5 / 10 / 20 / 50 ms | P / R @5 | kick | snare | hihat | p95 ms |")
    for sep, src in CELLS:
        k = f"{d} | {sep}+{src}" if src else f"{d} | raw"
        m = doc["cells"][k]
        print(
            f"| {k.split(' | ')[1]} | "
            + " / ".join(f(m.get(f"f1_{t}ms"), 3) for t in (5, 10, 20, 50))
            + f" | {f(m.get('precision_5ms'), 3)} / {f(m.get('recall_5ms'), 3)} | "
            + " | ".join(
                f"{f(m.get(f'f1_5ms.{c}'))}/{f(m.get(f'f1_10ms.{c}'))}"
                for c in ("kick", "snare", "hihat")
            )
            + f" | {f(m.get('timing_p95_ms'))} |"
        )
