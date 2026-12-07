"""Track R's synthetic structure set: Tier A sounds, longer and more varied song forms.

Tier A (m2m.synth) has one 20-bar pop form in every song case, with 2-bar intro and outro
and no pre-chorus, bridge, build or drop. That cannot tell a structure backend's phrase
prior or its labels apart. This set keeps Tier A's sound generator and exact ground truth
(the truth chart validates strictly) and varies what structure analysis depends on:

- pop_long      intro, verse, pre-chorus, chorus x3, bridge, key change on the last chorus
- edm           intro, build, drop, breakdown, build, drop, outro: drums drop out in the
                build and breakdown, the drop is the peak
- trap          one 4-bar chord loop through the whole song; sections differ only in
                drums, 808 and vocal (the hard case: chroma alone sees one section)
- waltz         3/4
- irregular     2-, 6- and 8-bar sections and a pickup: phrase lengths off the 4/8 grid
- pop_varied    a varied repeat (other drum pattern), two choruses back to back,
                compression and humanised drums

Truth labels follow spec/FORMAT.md's vocabulary. A label used by two or more sections
gets a repeat cluster (sections with the same label carry the same material; a variation
keeps the cluster, as SALAMI's prime mark would). Truth intensity is set per label from
the arrangement, so only its ranks are meaningful.

Written to shared/datasets/tier_a_struct/ with an index.json in Tier A's layout, so
`m2m structbench --dataset shared/datasets/tier_a_struct` runs on it. Not a benchmark
contract: the coordinator's Tier A stays the gate.
"""

from __future__ import annotations

import shutil
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m import synth
from m2m.jsonio import sha256_file, sha256_json, write_json
from m2m.timebase import TempoMap, fraction_to_beat
from m2m.validate import validate

GENERATOR_VERSION = "0.2.0"  # 0.2.0: outros no longer reuse the intro's drums and chords
SR = synth.SR
VARIANTS = {"flac": "mix.flac", "mp3_320": "mix.320.mp3"}

INTENSITY = {
    "intro": 0.2,
    "verse": 0.5,
    "pre-chorus": 0.65,
    "chorus": 0.9,
    "bridge": 0.4,
    "inst": 0.7,
    "build": 0.55,
    "drop": 1.0,
    "breakdown": 0.25,
    "outro": 0.15,
}
# Chord loops as semitone offsets from the key root (A minor: i VI III VII etc.)
PROGRESSIONS = {
    "intro": (0, 8, 3, 10),
    "verse": (0, 8, 3, 10),
    "pre-chorus": (5, 7, 5, 7),
    "chorus": (8, 10, 0, 0),
    "bridge": (5, 3, 8, 7),
    "inst": (8, 10, 0, 0),
    "build": (5, 5, 7, 7),
    "drop": (0, 0, 8, 10),
    "breakdown": (8, 3, 10, 5),
    "outro": (5, 10, 0, 0),
}
KEY_ROOT = 45  # A2


@dataclass(frozen=True)
class StructCase:
    id: str
    bpm: str
    style: str  # pop | edm | trap | waltz
    form: tuple[tuple[str, int, int], ...]  # (label, bars, variation): 0 exact, 1 key up, 2 drums
    beats_per_bar: int = 4
    shared_progression: bool = False
    pickup_beats: int = 0
    seed: int = 0
    reverb: float = 0.1
    compress: bool = False
    humanize_ms: float = 0.0
    lead_in_s: float = 0.6
    tail_s: float = 1.5

    def tier_a_spec(self) -> synth.CaseSpec:
        return synth.CaseSpec(
            self.id,
            "song",
            ((0, self.bpm),),
            beats_per_bar=self.beats_per_bar,
            form=tuple((lab, bars) for lab, bars, _ in self.form),
            pickup_beats=self.pickup_beats,
            seed=self.seed,
            lead_in_s=self.lead_in_s,
            tail_s=self.tail_s,
        )


CASES: tuple[StructCase, ...] = (
    StructCase(
        "pop_long",
        "118",
        "pop",
        (
            ("intro", 4, 0),
            ("verse", 8, 0),
            ("pre-chorus", 4, 0),
            ("chorus", 8, 0),
            ("verse", 8, 0),
            ("pre-chorus", 4, 0),
            ("chorus", 8, 0),
            ("bridge", 8, 0),
            ("chorus", 8, 1),
            ("outro", 4, 0),
        ),
        seed=101,
    ),
    StructCase(
        "edm",
        "126",
        "edm",
        (
            ("intro", 8, 0),
            ("build", 8, 0),
            ("drop", 16, 0),
            ("breakdown", 8, 0),
            ("build", 8, 0),
            ("drop", 16, 0),
            ("outro", 8, 0),
        ),
        seed=102,
        compress=True,
    ),
    StructCase(
        "trap",
        "145",
        "trap",
        (
            ("intro", 4, 0),
            ("chorus", 8, 0),
            ("verse", 16, 0),
            ("chorus", 8, 0),
            ("verse", 16, 0),
            ("chorus", 8, 0),
            ("outro", 4, 0),
        ),
        shared_progression=True,
        seed=103,
        reverb=0.15,
    ),
    StructCase(
        "waltz",
        "150",
        "waltz",
        (
            ("intro", 4, 0),
            ("verse", 8, 0),
            ("chorus", 8, 0),
            ("verse", 8, 0),
            ("chorus", 8, 0),
            ("bridge", 8, 0),
            ("chorus", 8, 0),
            ("outro", 4, 0),
        ),
        beats_per_bar=3,
        seed=104,
    ),
    StructCase(
        "irregular",
        "100",
        "pop",
        (
            ("intro", 2, 0),
            ("verse", 6, 0),
            ("chorus", 8, 0),
            ("verse", 6, 0),
            ("chorus", 8, 0),
            ("inst", 4, 0),
            ("chorus", 8, 0),
            ("outro", 2, 0),
        ),
        pickup_beats=1,
        seed=105,
    ),
    StructCase(
        "pop_varied",
        "132",
        "pop",
        (
            ("intro", 4, 0),
            ("verse", 8, 0),
            ("chorus", 8, 0),
            ("verse", 8, 2),
            ("chorus", 8, 0),
            ("chorus", 8, 1),
            ("outro", 4, 0),
        ),
        seed=106,
        compress=True,
        humanize_ms=2.0,
    ),
)


# ------------------------------------------------------------------------------------ #
# Score
# ------------------------------------------------------------------------------------ #

F = Fraction
Hit = tuple[Fraction, str, float, float]  # beat in bar, class, velocity, pan


def _hats(bpb: int, step: Fraction, base: float, offbeat_only: bool = False) -> list[Hit]:
    out, b = [], F(0)
    while b < bpb:
        on_beat = b.denominator == 1
        if not (offbeat_only and on_beat):
            out.append((b, "hihat", base * (1.0 if on_beat else 0.7), 0.3))
        b += step
    return out


def bar_drums(case: StructCase, label: str, j: int, bars: int, variation: int, rng) -> list[Hit]:
    """Drum hits of bar j (0-based) of a section."""
    bpb, style, last = case.beats_per_bar, case.style, j == bars - 1
    h: list[Hit] = []
    if style == "waltz":
        if label == "intro":
            h += [(F(0), "kick", 0.7, 0.0)] + _hats(bpb, F(1), 0.4)
        elif label == "outro":
            h += [(F(0), "kick", 0.7, 0.0), (F(0), "hihat", 0.4, 0.3)]
        elif label == "verse":
            h += [(F(0), "kick", 0.9, 0.0), (F(1), "snare", 0.6, 0.0), (F(2), "snare", 0.55, 0.0)]
            h += _hats(bpb, F(1, 2), 0.45)
        elif label == "chorus":
            h += [(F(0), "kick", 1.0, 0.0), (F(2), "kick", 0.7, 0.0)]
            h += [(F(1), "snare", 0.85, 0.0), (F(2), "snare", 0.7, 0.0)]
            h += _hats(bpb, F(1, 4), 0.5)
        elif label == "bridge":
            h += [(F(0), "kick", 0.8, 0.0)] + _hats(bpb, F(1), 0.35)
        return h
    if style == "edm":
        if label == "intro":
            h += [(F(k), "kick", 0.95, 0.0) for k in range(bpb)]
            h += _hats(bpb, F(1, 2), 0.5, offbeat_only=True)
        elif label == "outro":
            h += [(F(k), "kick", 0.9, 0.0) for k in range(bpb)]
        elif label == "build":
            # Snare roll that doubles its rate every quarter of the build; no kick.
            step = F(1, 2 ** (1 + min(3, 4 * j // max(bars, 1))))
            b = F(0)
            while b < bpb:
                h.append((b, "snare", 0.2 + 0.4 * (j + float(b) / bpb) / bars, 0.0))
                b += step
            h += _hats(bpb, F(1, 2), 0.35)
        elif label == "drop":
            h += [(F(k), "kick", 1.0, 0.0) for k in range(bpb)]
            h += [(F(1), "snare", 0.95, 0.0), (F(3), "snare", 0.95, 0.0)]
            h += _hats(bpb, F(1, 4), 0.55)
        return h
    if style == "trap":
        if label == "intro":
            h += _hats(bpb, F(1, 2), 0.4)
        elif label == "chorus":
            h += [
                (F(0), "kick", 1.0, 0.0),
                (F(3, 2), "kick", 0.85, 0.0),
                (F(5, 2), "kick", 0.8, 0.0),
            ]
            h += [(F(2), "snare", 0.95, 0.0)]
            h += _hats(bpb, F(1, 4), 0.5)
            if j % 2 == 1:  # hi-hat roll in 32nds on the last beat of every other bar
                h += [(F(3) + F(k, 8), "hihat", 0.35, 0.3) for k in range(1, 8, 2)]
        elif label == "verse":
            h += [(F(0), "kick", 0.95, 0.0), (F(7, 4), "kick", 0.7, 0.0)]
            h += [(F(2), "snare", 0.9, 0.0)]
            h += _hats(bpb, F(1, 2), 0.45)
        elif label == "outro":
            h += [(F(0), "kick", 0.7, 0.0)] + _hats(bpb, F(1), 0.35)
        return h
    # pop
    if label == "intro":
        h += [(F(0), "kick", 0.75, 0.0)] + _hats(bpb, F(1), 0.4)
    elif label == "outro":
        h += [(F(0), "kick", 0.75, 0.0), (F(0), "hihat", 0.4, 0.3)]
    elif label == "verse":
        h += [(F(0), "kick", 0.95, 0.0), (F(2), "kick", 0.85, 0.0)]
        h += [(F(1), "snare", 0.85, 0.0), (F(3), "snare", 0.85, 0.0)]
        if rng.random() < 0.5:
            h.append((F(5, 2), "kick", 0.6, 0.0))
        if variation == 2:  # varied repeat: busier kick, open 16ths at bar ends
            h += [(F(3, 2), "kick", 0.7, 0.0), (F(7, 2), "kick", 0.6, 0.0)]
            h += [(F(3) + F(k, 4), "hihat", 0.35, 0.3) for k in (1, 3)]
        h += _hats(bpb, F(1, 2), 0.5)
    elif label == "pre-chorus":
        h += [(F(k, 2), "kick", 0.7, 0.0) for k in range(0, 2 * bpb, 2)]
        h += [(F(3), "snare", 0.8, 0.0)]
        if last:
            h += [(F(k, 2), "snare", 0.5 + 0.06 * k, 0.0) for k in range(2 * bpb)]
        h += _hats(bpb, F(1, 2), 0.45)
    elif label in ("chorus", "inst"):
        h += [(F(k), "kick", 1.0 if k == 0 else 0.9, 0.0) for k in range(bpb)]
        h += [(F(k), "snare", 0.95, 0.0) for k in range(1, bpb, 2)]
        h += _hats(bpb, F(1, 4), 0.5)
        if last:
            h += [(F(3) + F(k, 4), "snare", 0.55 + 0.1 * k, 0.0) for k in range(1, 4)]
    elif label == "bridge":
        h += [(F(0), "kick", 0.85, 0.0), (F(2), "snare", 0.8, 0.0)]
        h += _hats(bpb, F(1), 0.4)
    return h


def score(case: StructCase) -> tuple[list[synth.Note], list[dict]]:
    """Notes (beats; samples filled later) and truth sections."""
    Note = synth.Note
    rng_master = np.random.default_rng(case.seed)
    bpb = case.beats_per_bar
    notes: list[Note] = []
    sections: list[dict] = []
    counts: dict[str, int] = {}
    for lab, _, _ in case.form:
        counts[lab] = counts.get(lab, 0) + 1
    seeds: dict[str, int] = {}
    bar0 = 0
    for si, (label, bars, variation) in enumerate(case.form):
        if label not in seeds:
            seeds[label] = int(rng_master.integers(1 << 30))
        rng = np.random.default_rng(seeds[label])  # same label, same material
        prog = PROGRESSIONS["verse" if case.shared_progression else label]
        key = KEY_ROOT + (2 if variation == 1 else 0)
        # An 8-bar melody per label: two 4-bar phrases, the second answers the first.
        phrase = [
            (F(int(rng.integers(0, 2 * bpb)), 2), int(rng.choice(synth.SCALE))) for _ in range(8)
        ]
        answer = [
            (F(int(rng.integers(0, 2 * bpb)), 2), int(rng.choice(synth.SCALE))) for _ in range(8)
        ]
        vocal = [
            (F(int(rng.integers(0, bpb))), int(rng.choice(synth.SCALE)) - 12) for _ in range(8)
        ]
        drum_rng_state = int(rng.integers(1 << 30))
        for j in range(bars):
            base = F((bar0 + j) * bpb)
            root = key + prog[j % len(prog)]
            drng = np.random.default_rng(drum_rng_state + j % 4)
            for b, cls, vel, pan in bar_drums(case, label, j, bars, variation, drng):
                notes.append(Note(base + b, "drums", cls, vel, pan=pan))
            line = phrase if (j // 4) % 2 == 0 else phrase[:4] + answer[4:]
            pair = line[2 * (j % 4) : 2 * (j % 4) + 2]
            st = case.style
            # Bass
            if st == "trap" and label in ("chorus", "verse"):
                for b in (F(0), F(3, 2)) if label == "chorus" else (F(0),):
                    dur = F(3, 2) if b == 0 else F(2)
                    notes.append(Note(base + b, "bass", "note", 0.9, root - 12, dur))
            elif label in ("verse", "bridge") or (st == "waltz" and label == "chorus"):
                for k in range(bpb):
                    notes.append(Note(base + k, "bass", "note", 0.8, root, F(9, 10)))
            elif label == "drop":  # pumping 8ths with a sub octave on the offbeats
                for k in range(2 * bpb):
                    p = root - 12 if k % 2 else root
                    notes.append(Note(base + F(k, 2), "bass", "note", 1.0, p, F(9, 20)))
            elif label in ("chorus", "inst", "pre-chorus"):
                step = F(1, 2)
                b = F(0)
                while b < bpb:
                    p = root + (12 if (b * 2) % 2 == 1 else 0)
                    notes.append(Note(base + b, "bass", "note", 0.85, p, step * F(9, 10)))
                    b += step
            # Pads (other stem)
            pad_vel = {"breakdown": 0.5, "build": 0.4, "intro": 0.35}.get(label, 0.3)
            for p in (root + 24, root + 27, root + 31):
                notes.append(Note(base, "other", "pad", pad_vel, p, F(bpb), pan=0.2))
            # Lead (other stem): chorus-like sections
            if label in ("chorus", "drop", "inst", "breakdown"):
                for b, p in sorted(set(pair)):
                    if b < bpb:
                        notes.append(
                            Note(
                                base + b, "other", "note", 0.7, p + (key - KEY_ROOT), F(1, 2), -0.3
                            )
                        )
            # Vocal: verse and chorus, a slower line, on its own stem
            if label in ("verse", "chorus", "pre-chorus", "bridge") and st != "edm":
                for b, p in sorted(set(vocal[2 * (j % 4) : 2 * (j % 4) + 2])):
                    if b < bpb:
                        notes.append(
                            Note(base + b, "vocals", "bowed", 0.6, p + (key - KEY_ROOT), F(1), 0.0)
                        )
        sections.append(
            {
                "id": f"s{si}",
                "start_beat": fraction_to_beat(F(bar0 * bpb)),
                "end_beat": fraction_to_beat(F((bar0 + bars) * bpb)),
                "label": label,
                "label_source": "truth",
                "repeat_cluster": label if counts[label] > 1 else None,
                "intensity": INTENSITY[label],
                "confidence": 1.0,
            }
        )
        bar0 += bars
    if case.pickup_beats:
        for k in range(case.pickup_beats * 2):
            b = F(-case.pickup_beats) + F(k, 2)
            notes.append(Note(b, "drums", "snare", 0.5 + 0.1 * k, pan=0.0))
    return notes, sections


# ------------------------------------------------------------------------------------ #
# Render and write (mirrors m2m.synth.render / generate_case)
# ------------------------------------------------------------------------------------ #


def render(case: StructCase) -> synth.Rendered:
    spec = case.tier_a_spec()
    notes, sections = score(case)
    tm_doc = synth.truth_tempo_map(spec)
    tm = TempoMap(tm_doc["anchors"])
    rng = np.random.default_rng(case.seed + 1000)
    class_gain = {c: g * 10 ** (rng.uniform(-2, 2) / 20) for c, g in synth.GAINS.items()}
    jitter_sd = case.humanize_ms * SR / 1000.0
    for n in notes:
        n.sample = tm.grid_sample(n.beat)
        if jitter_sd > 0 and n.stem == "drums":
            n.sample += int(
                np.clip(np.round(rng.normal(0, jitter_sd)), -3 * jitter_sd, 3 * jitter_sd)
            )
    length = tm_doc["anchors"][-1]["sample"] + int(case.tail_s * SR)
    stems = {s: np.zeros((length, 2)) for s in synth.STEMS}
    for n in sorted(notes, key=lambda n: (n.sample, n.stem, n.cls, n.pitch or 0)):
        dur = 0
        if n.dur_beats is not None:
            dur = tm.grid_sample(n.beat + n.dur_beats) - tm.grid_sample(n.beat)
        sound = synth.render_sound(n, dur, rng) * n.vel * class_gain[n.cls]
        end = min(length, n.sample + len(sound))
        stems[n.stem][n.sample : end] += synth._pan(sound[: end - n.sample], n.pan)
    if case.reverb > 0:
        for s in ("drums", "bass", "other", "vocals"):
            stems[s] = synth._reverb(stems[s], case.reverb, rng)
    mix = sum(stems.values())
    info = {}
    if case.compress:
        gain = synth._compressor_gain(mix)[:, None]
        stems = {s: x * gain for s, x in stems.items()}
        mix = sum(stems.values())
        info["compression_min_gain_db"] = float(20 * np.log10(gain.min()))
    peak_db = rng.uniform(-4.0, -1.0)
    scale = 10 ** (peak_db / 20) / max(np.abs(mix).max(), 1e-9)
    stems = {s: x * scale for s, x in stems.items()}
    return synth.Rendered(stems, mix * scale, notes, tm_doc, sections, info)


def generate_case(case: StructCase, root: Path) -> dict:
    d = Path(root) / case.id
    if d.exists():
        shutil.rmtree(d)
    (d / "stems").mkdir(parents=True)
    r = render(case)
    for s, x in r.stems.items():
        audio_io.write_flac16(d / "stems" / f"{s}.flac", x, SR)
    audio_io.write_flac16(d / "mix.flac", r.mix, SR)
    pcm, _ = audio_io.read_pcm16(d / "mix.flac")
    synth.encode_mp3(d / "mix.flac", d / "mix.320.mp3", 320)
    truth = {
        "format": "m2m-chart/0.1",
        "comment": f"Track R synthetic structure case {case.id} "
        f"(m2m.synth_structure {GENERATOR_VERSION}).",
        "audio": {
            "canonical_file": "mix.flac",
            "pcm_sha256": audio_io.pcm_sha256(pcm),
            "sample_rate": SR,
            "channels": int(pcm.shape[1]),
            "num_samples": int(pcm.shape[0]),
            "source": {
                "filename": "mix.flac",
                "sha256": sha256_file(d / "mix.flac"),
                "codec": "flac",
                "decoder": "none (lossless original written by m2m.synth_structure)",
            },
        },
        "sync_convention": {
            "reference": "attack_start",
            "bias_ms": 0,
            "note": "Ground truth: the first sample of each synthesized sound.",
        },
        "tempo_map": r.tempo_map,
        "sections": r.sections,
        "events": synth.truth_events(r.notes, r.tempo_map),
        "charts": [],
        "provenance": {
            "pipeline": {
                "name": "m2m.synth_structure",
                "version": GENERATOR_VERSION,
                "profile": "tier_a_struct",
                "config_sha256": sha256_json(asdict(case)),
            },
            "models": {
                "truth.synth": {
                    "name": "m2m track R structure generator",
                    "version": GENERATOR_VERSION,
                    "role": "ground truth",
                    "license": "MIT",
                }
            },
            "created_utc": synth.GENERATED_UTC,
        },
    }
    errors = validate(truth, strict=True, snap_tolerance_ms=synth.TAU_MS)
    if errors:
        raise AssertionError(f"truth for {case.id} does not validate: {errors[:5]}")
    write_json(d / "truth.chart.json", truth)
    info = {
        "id": case.id,
        "generator_version": GENERATOR_VERSION,
        "spec": asdict(case),
        "n_events": len(truth["events"]),
        "duration_s": pcm.shape[0] / SR,
        "n_bars": sum(b for _, b, _ in case.form),
        **r.info,
    }
    write_json(d / "case.json", info)
    return info


def generate(root: Path, cases=CASES, log=print) -> dict:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    cases = list(cases)
    items, summaries = [], {}
    # Regenerating a subset keeps the other cases already on disk.
    old_index = root / "index.json"
    if old_index.exists():
        from m2m.jsonio import read_json

        old = read_json(old_index)
        if old.get("generator_version") == GENERATOR_VERSION:
            fresh = {c.id for c in cases}
            known = {c.id for c in CASES}
            summaries = {k: v for k, v in old["cases"].items() if k not in fresh and k in known}
            items = [i for i in old["items"] if i["case"] in summaries]
    for case in cases:
        log(f"  {case.id}")
        info = generate_case(case, root)
        summaries[case.id] = {k: info[k] for k in ("n_events", "duration_s", "n_bars")}
        for variant, fname in VARIANTS.items():
            items.append(
                {
                    "id": f"{case.id}/{variant}",
                    "case": case.id,
                    "variant": variant,
                    "file": f"{case.id}/{fname}",
                    "truth": f"{case.id}/truth.chart.json",
                    "kind": "song",
                    "soft": False,
                }
            )
    order = {c.id: k for k, c in enumerate(CASES)}
    items.sort(key=lambda i: (order.get(i["case"], 99), i["variant"]))
    summaries = dict(sorted(summaries.items(), key=lambda kv: order.get(kv[0], 99)))
    index = {
        "dataset": f"tier_a_struct@{GENERATOR_VERSION}",
        "tier": "A",
        "generator_version": GENERATOR_VERSION,
        "cases": summaries,
        "items": items,
        "items_sha256": synth.items_sha256(i["id"] for i in items),
    }
    write_json(root / "index.json", index)
    return index
