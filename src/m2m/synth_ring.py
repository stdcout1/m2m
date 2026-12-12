"""Track E's cymbal set: songs with crashes, rides and open hi-hats whose ring-outs are exact.

Tier A has no cymbal and no open hi-hat (its hi-hat is a 70 ms closed one). This set measures
the ring-out lengths of m2m.ring against ends known by construction. Every ringing hit is a
stationary carrier (noise and inharmonic partials, a piece's own) times an amplitude envelope
the generator knows, so its power in any band follows the envelope squared, and its true end
is the first of:
- `fade`: the first sample after the envelope's peak where it is at most a tenth of the peak
  (20 dB under it, the human's fade rule);
- `choke`: the same point when a choke multiplies the envelope by exp(-(t - c) / 6 ms) from
  the choke time c (a hand on a crash; an open hi-hat closed by the pedal at the next hi-hat
  hit, 4 ms);
- `next_hit`: the next hit of the same piece (a crash re-struck, the next ride tap). Crash and
  ride are different pieces: a ride tap does not end a crash's ring.
Truth events: crash and ride are `cymbal`, named by the event field `cymbal` (`crash` or
`ride`, version 0.2.0), open and closed hi-hats `hihat` (the drum detector's classes), on the
`drums` stem, timed at the first sample of the sound. A ringing
hit carries duration_samples to its true end and end_beat (the nearest 1/16 beat after its
beat); a closed hi-hat carries none. case.json lists every ringing hit with its piece, end
rule and end sample.

Cases (16 bars: intro 2, verse 6, chorus 6, outro 2; Tier A's kick, snare, closed hi-hat,
bass and pad):
- rock_120  crash 0.9 s decay; chorus: ride eighths under a crash every 2 bars, a third of the
            crashes choked; verse: closed eighths, an open hi-hat on the last eighth of every
            other bar and on beat 2's "and" (each closed by the next hi-hat hit)
- pop_96    slower, longer crash (1.2 s) and ride (1.8 s), crashes alone in the chorus (no
            ride pattern), open hi-hats on every bar's last eighth
- fast_160  short crash (0.6 s) and open hi-hat (0.3 s), ride quarters in the chorus
A ride's envelope is mostly its ping (90 % of it decays in 30 ms): it falls 10 to 20 dB in the
100 ms after its peak, as a real ride does, and its wash rings on 20 dB down (version 0.2.0;
0.1.0's ride fell 3 to 5 dB, as a crash does, so m2m.ring named most of its hits crashes).
Intro: one crash rings out. Outro: a crash choked on beat 2 (a stop), then a crash that rings
out into the 3 s tail.

Written to shared/datasets/tier_a_ring/ in Tier A's layout (index.json, case directories with
mix.flac, mix.320.mp3, stems/, truth.chart.json, case.json), so `m2m bench --dataset` runs on
it. Not a benchmark contract: Tier A stays the gate.
"""

from __future__ import annotations

import shutil
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from m2m import audio as audio_io
from m2m import synth
from m2m.jsonio import sha256_file, sha256_json, write_json
from m2m.timebase import TempoMap, fraction_to_beat
from m2m.validate import validate

GENERATOR_VERSION = "0.2.0"  # 0.2.0: a ride that falls as a real one; cymbal events named
SR = synth.SR
VARIANTS = {"flac": "mix.flac", "mp3_320": "mix.320.mp3"}
FORM = (("intro", 2), ("verse", 6), ("chorus", 6), ("outro", 2))
INTENSITY = {"intro": 0.3, "verse": 0.6, "chorus": 1.0, "outro": 0.3}
ROOTS = (45, 41, 48, 43)
F = Fraction
FADE = 0.1  # amplitude: 20 dB under the peak
CHOKE_TAU_S = 0.006
PEDAL_TAU_S = 0.004
PIECE_CLASS = {"crash": "cymbal", "ride": "cymbal", "open_hh": "hihat", "closed_hh": "hihat"}
RINGING = ("crash", "ride", "open_hh")
GAIN = {"crash": 0.32, "ride": 0.18, "open_hh": 0.22}


@dataclass(frozen=True)
class CaseRing:
    id: str
    bpm: str
    crash_tau_s: float = 0.9
    ride_tau_s: float = 1.4
    # the share of a ride's first, fast decay (its ping): a real ride falls 10 to 20 dB in the
    # 100 ms after its peak and its wash rings on lower (0.2.0; 0.1.0's 0.4 fell 3 to 5 dB, as a
    # crash does). 0.9 falls 11 to 17 dB in eighths (m2m.ring's decay cue), 15 alone.
    ride_ping: float = 0.9
    open_tau_s: float = 0.45
    ride: str = "eighths"  # eighths | quarters | none (the chorus's ride pattern)
    choke_every: int = 3  # every n-th chorus crash is choked on beat 2 (0: none)
    open_every: int = 2  # an open hi-hat on the last eighth of every n-th verse bar
    seed: int = 0
    lead_in_s: float = 0.6
    tail_s: float = 3.0


CASES: tuple[CaseRing, ...] = (
    CaseRing("rock_120", "120", seed=901),
    CaseRing("pop_96", "96", crash_tau_s=1.2, ride_tau_s=1.8, ride="none", open_every=1, seed=902),
    CaseRing(
        "fast_160",
        "160",
        crash_tau_s=0.6,
        open_tau_s=0.3,
        ride="quarters",
        choke_every=2,
        seed=903,
    ),
)


@dataclass
class Hit:
    beat: Fraction
    stem: str
    cls: str  # kick | snare | hihat | note | pad | crash | ride | open_hh | closed_hh
    vel: float
    pitch: int | None = None
    dur_beats: Fraction | None = None
    pan: float = 0.0
    choke: Fraction | None = None  # beat of a choke (crash)
    sample: int = 0


def spec_of(case: CaseRing) -> synth.CaseSpec:
    return synth.CaseSpec(
        case.id,
        "song",
        ((0, case.bpm),),
        form=FORM,
        seed=case.seed,
        lead_in_s=case.lead_in_s,
        tail_s=case.tail_s,
    )


def score(case: CaseRing) -> tuple[list[Hit], list[dict]]:
    rng = np.random.default_rng(case.seed)
    hits: list[Hit] = []
    sections = []
    bar0 = 0
    n_crash = 0
    for si, (label, bars) in enumerate(FORM):
        for j in range(bars):
            base = F(4 * (bar0 + j))
            root = ROOTS[j % len(ROOTS)]
            hits.append(Hit(base, "drums", "kick", 0.9))
            hits.append(Hit(base + 2, "drums", "kick", 0.85))
            if label in ("verse", "chorus") and rng.random() < 0.5:
                hits.append(Hit(base + F(5, 2), "drums", "kick", 0.7))
            if label != "intro":
                hits.append(Hit(base + 1, "drums", "snare", 0.8, pan=-0.1))
                hits.append(Hit(base + 3, "drums", "snare", 0.85, pan=-0.1))
            for p in (root + 24, root + 27, root + 31):
                hits.append(Hit(base, "other", "pad", 0.3, p, F(4), pan=0.2))
            hits.append(Hit(base, "bass", "note", 0.8, root - 12, F(1)))
            hits.append(Hit(base + 2, "bass", "note", 0.75, root - 12, F(1)))
            if label == "intro":
                if j == 0:
                    hits.append(Hit(base, "drums", "crash", 0.9, pan=-0.3))
                for k in range(8):
                    hits.append(Hit(base + F(k, 2), "drums", "closed_hh", 0.5, pan=0.3))
            elif label == "verse":
                open_bar = case.open_every and j % case.open_every == case.open_every - 1
                for k in range(8):
                    b = base + F(k, 2)
                    if open_bar and k == 7:
                        hits.append(Hit(b, "drums", "open_hh", 0.7, pan=0.3))
                    elif j % 3 == 1 and k == 3:  # an open hi-hat on beat 2's "and"
                        hits.append(Hit(b, "drums", "open_hh", 0.6, pan=0.3))
                    else:
                        hits.append(
                            Hit(b, "drums", "closed_hh", 0.45 + 0.1 * (k % 2 == 0), pan=0.3)
                        )
                if j == 0:
                    hits.append(Hit(base, "drums", "crash", 0.85, pan=-0.3))
            elif label == "chorus":
                step = {"eighths": F(1, 2), "quarters": F(1), "none": None}[case.ride]
                if step is not None:
                    b = F(0)
                    while b < 4:
                        hits.append(
                            Hit(base + b, "drums", "ride", 0.55 + 0.1 * (b % 1 == 0), pan=0.35)
                        )
                        b += step
                else:
                    for k in range(8):
                        hits.append(Hit(base + F(k, 2), "drums", "closed_hh", 0.5, pan=0.3))
                if j % 2 == 0:
                    n_crash += 1
                    choke = None
                    if case.choke_every and n_crash % case.choke_every == 0:
                        choke = base + 2
                    hits.append(Hit(base, "drums", "crash", 0.9, pan=-0.3, choke=choke))
            else:  # outro: a stop (crash choked on beat 2), then a crash that rings out
                if j == 0:
                    hits.append(Hit(base, "drums", "crash", 0.95, pan=-0.3, choke=base + 1))
                else:
                    hits.append(Hit(base, "drums", "crash", 0.9, pan=-0.3))
        sections.append(
            {
                "id": f"s{si}",
                "start_beat": fraction_to_beat(F(4 * bar0)),
                "end_beat": fraction_to_beat(F(4 * (bar0 + bars))),
                "label": label,
                "label_source": "truth",
                "repeat_cluster": None,
                "intensity": INTENSITY[label],
                "confidence": 1.0,
            }
        )
        bar0 += bars
    return hits, sections


def _noise(n: int, rng: np.random.Generator, lo: float | None, hi: float | None) -> np.ndarray:
    x = rng.standard_normal(n)
    if lo is not None and hi is not None:
        sos = butter(2, [lo, hi], btype="bandpass", fs=SR, output="sos")
    elif lo is not None:
        sos = butter(2, lo, btype="highpass", fs=SR, output="sos")
    else:
        return x
    return sosfilt(sos, x)


def _partials(n: int, rng: np.random.Generator, k: int, lo: float, hi: float) -> np.ndarray:
    t = np.arange(n) / SR
    fs = np.exp(rng.uniform(np.log(lo), np.log(hi), k))
    amps = rng.uniform(0.3, 1.0, k)
    ph = rng.uniform(0, 2 * np.pi, k)
    return sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in zip(fs, amps, ph, strict=True))


def _unit(x: np.ndarray) -> np.ndarray:
    return x / max(float(np.sqrt(np.mean(x**2))), 1e-12)


def carrier(piece: str, n: int, rng: np.random.Generator) -> np.ndarray:
    """A piece's stationary sound, unit RMS."""
    if piece == "crash":
        x = _unit(_noise(n, rng, 300.0, None)) + 1.5 * _unit(_noise(n, rng, 3000.0, 10000.0))
        x += 0.5 * _unit(_partials(n, rng, 16, 300.0, 9000.0))
    elif piece == "ride":
        x = _unit(_partials(n, rng, 10, 350.0, 6000.0)) + 0.6 * _unit(
            _noise(n, rng, 2000.0, 12000.0)
        )
    elif piece == "open_hh":
        x = _unit(_noise(n, rng, 5000.0, None)) + 0.5 * _unit(_noise(n, rng, 8000.0, 14000.0))
    else:
        raise ValueError(piece)
    return _unit(x)


def envelope(piece: str, n: int, case: CaseRing) -> np.ndarray:
    """A piece's amplitude envelope from its first sample: a short ramp, a fast and a slow
    exponential decay."""
    t = np.arange(n) / SR
    fast, a, slow, ramp = {
        "crash": (0.06, 0.5, case.crash_tau_s, 0.001),
        "ride": (0.03, case.ride_ping, case.ride_tau_s, 0.0005),
        "open_hh": (0.02, 0.3, case.open_tau_s, 0.0003),
    }[piece]
    return np.minimum(1.0, t / ramp) * (a * np.exp(-t / fast) + (1 - a) * np.exp(-t / slow))


def true_end(env: np.ndarray, start: int, nxt: int | None, length: int) -> tuple[int, str]:
    """(end sample, rule) of a ringing hit whose envelope env starts at start (choke applied)."""
    k = int(np.argmax(env))
    below = np.flatnonzero(env[k:] <= FADE * env[k])
    end, rule = (start + k + int(below[0]), "fade") if len(below) else (length - 1, "audio_end")
    if nxt is not None and nxt < end:
        end, rule = nxt, "next_hit"
    return min(end, length - 1), rule


def render(case: CaseRing) -> tuple[synth.Rendered, list[dict]]:
    spec = spec_of(case)
    hits, sections = score(case)
    tm_doc = synth.truth_tempo_map(spec)
    tm = TempoMap(tm_doc["anchors"])
    rng = np.random.default_rng(case.seed + 1000)
    for h in hits:
        h.sample = tm.grid_sample(h.beat)
    length = tm_doc["anchors"][-1]["sample"] + int(case.tail_s * SR)
    stems = {s: np.zeros((length, 2)) for s in synth.STEMS}
    hh = sorted(h.sample for h in hits if h.cls in ("open_hh", "closed_hh"))
    rings = []
    for h in sorted(hits, key=lambda h: (h.sample, h.stem, h.cls, h.pitch or 0)):
        if h.cls in RINGING:
            n = length - h.sample
            env = envelope(h.cls, n, case)
            choked = None
            if h.cls == "crash" and h.choke is not None:
                choked, tau = tm.grid_sample(h.choke), CHOKE_TAU_S
            elif h.cls == "open_hh":  # the pedal closes it at the next hi-hat hit
                choked, tau = next((s for s in hh if s > h.sample), None), PEDAL_TAU_S
            if choked is not None:
                c = choked - h.sample
                env[c:] *= np.exp(-np.arange(n - c) / SR / tau)
            same = [g.sample for g in hits if g.cls == h.cls and g.sample > h.sample]
            nxt = min(same) if same and h.cls != "open_hh" else None
            end, rule = true_end(env, h.sample, nxt, length)
            if choked is not None and rule == "fade" and end >= choked:
                rule = "choke"
            # the sound itself: past -80 dB it is cut (silence, inaudible)
            last = np.flatnonzero(env > 1e-4 * env.max())
            m = int(last[-1]) + 1 if len(last) else n
            sound = carrier(h.cls, m, rng) * env[:m] * h.vel * GAIN[h.cls]
            rings.append(
                {
                    "sample": h.sample,
                    "piece": h.cls,
                    "class": PIECE_CLASS[h.cls],
                    "end_sample": int(end),
                    "end_rule": rule,
                    "choke_sample": None if choked is None else int(choked),
                }
            )
        else:
            cls = "hihat" if h.cls == "closed_hh" else h.cls
            dur = 0
            if h.dur_beats is not None:
                dur = tm.grid_sample(h.beat + h.dur_beats) - tm.grid_sample(h.beat)
            note = synth.Note(h.beat, h.stem, cls, h.vel, h.pitch, h.dur_beats, h.pan)
            sound = synth.render_sound(note, dur, rng) * h.vel * synth.GAINS[cls]
        end = min(length, h.sample + len(sound))
        stems[h.stem][h.sample : end] += synth._pan(sound[: end - h.sample], h.pan)
    mix = sum(stems.values())
    peak_db = rng.uniform(-3.0, -1.0)
    scale = 10 ** (peak_db / 20) / max(np.abs(mix).max(), 1e-9)
    stems = {s: x * scale for s, x in stems.items()}
    notes = [
        synth.Note(
            h.beat,
            h.stem,
            PIECE_CLASS.get(h.cls, h.cls),
            min(1.0, h.vel),
            None if h.stem == "drums" else h.pitch,
            h.dur_beats,
            h.pan,
            h.sample,
        )
        for h in hits
    ]
    rendered = synth.Rendered(stems, mix * scale, notes, tm_doc, sections, {})
    return rendered, sorted(rings, key=lambda r: (r["sample"], r["piece"]))


def truth_events(r: synth.Rendered, rings: list[dict]) -> list[dict]:
    """Tier A's truth events, with each ringing hit's length to its true end, and each
    cymbal hit named crash or ride (its `cymbal` field)."""
    tm = TempoMap(r.tempo_map["anchors"])
    events = synth.truth_events(r.notes, r.tempo_map)
    # (sample, class) -> its rings, the longest first: a crash and a ride struck together are
    # two cymbal events at one sample, the crash's ring on the first
    by: dict[tuple[int, str], list[dict]] = {}
    for g in sorted(rings, key=lambda g: g["sample"] - g["end_sample"]):
        by.setdefault((g["sample"], g["class"]), []).append(g)
    for e in events:
        todo = by.get((e["sample"], e["class"])) if e["stem"] == "drums" else None
        if not todo:
            continue
        g = todo.pop(0)
        if e["class"] == "cymbal":  # the hit's piece (spec/FORMAT.md, `cymbal`)
            e["cymbal"] = g["piece"]
        e["duration_samples"] = g["end_sample"] - e["sample"]
        beat = F(e["beat"][0]) + F(e["beat"][1], e["beat"][2])
        end, _ = tm.snap(g["end_sample"], 16)
        e["end_beat"] = fraction_to_beat(max(end, beat + F(1, 16)))
    return events


def generate_case(case: CaseRing, root: Path) -> dict:
    d = Path(root) / case.id
    if d.exists():
        shutil.rmtree(d)
    (d / "stems").mkdir(parents=True)
    r, rings = render(case)
    for s, x in r.stems.items():
        audio_io.write_flac16(d / "stems" / f"{s}.flac", x, SR)
    audio_io.write_flac16(d / "mix.flac", r.mix, SR)
    pcm, _ = audio_io.read_pcm16(d / "mix.flac")
    synth.encode_mp3(d / "mix.flac", d / "mix.320.mp3", 320)
    truth = {
        "format": "m2m-chart/0.1",
        "comment": f"Track E cymbal case {case.id} (m2m.synth_ring {GENERATOR_VERSION}).",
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
                "decoder": "none (lossless original written by m2m.synth_ring)",
            },
        },
        "sync_convention": {
            "reference": "attack_start",
            "bias_ms": 0,
            "note": "Ground truth: the first sample of each synthesized sound; a ringing "
            "hit's end is its envelope's 20 dB point, a choke's, or the next hit of the same "
            "piece (m2m.synth_ring).",
        },
        "tempo_map": r.tempo_map,
        "sections": r.sections,
        "events": truth_events(r, rings),
        "charts": [],
        "provenance": {
            "pipeline": {
                "name": "m2m.synth_ring",
                "version": GENERATOR_VERSION,
                "profile": "tier_a_ring",
                "config_sha256": sha256_json(asdict(case)),
            },
            "models": {
                "truth.synth": {
                    "name": "m2m track E cymbal generator",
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
        "n_rings": len(rings),
        "rings_by_rule": {
            k: sum(1 for g in rings if g["end_rule"] == k)
            for k in ("fade", "choke", "next_hit", "audio_end")
        },
        "duration_s": pcm.shape[0] / SR,
        "rings": rings,
    }
    write_json(d / "case.json", info)
    return info


def generate(root: Path, cases=CASES, log=print) -> dict:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    items, summaries = [], {}
    for case in cases:
        log(f"  {case.id}")
        info = generate_case(case, root)
        summaries[case.id] = {
            k: info[k] for k in ("n_events", "n_rings", "rings_by_rule", "duration_s")
        }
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
    index = {
        "dataset": f"tier_a_ring@{GENERATOR_VERSION}",
        "tier": "A",
        "generator_version": GENERATOR_VERSION,
        "cases": summaries,
        "items": items,
        "items_sha256": synth.items_sha256(i["id"] for i in items),
    }
    write_json(root / "index.json", index)
    return index


def main(argv: list[str] | None = None) -> int:
    import argparse

    from m2m.paths import datasets_dir

    ap = argparse.ArgumentParser(description="track E: generate the cymbal set (tier_a_ring)")
    ap.add_argument("--out", default=str(datasets_dir() / "tier_a_ring"))
    ap.add_argument("--cases", nargs="*", help="case ids (default: all)")
    a = ap.parse_args(argv)
    cases = [c for c in CASES if not a.cases or c.id in a.cases]
    index = generate(Path(a.out), cases)
    print(f"wrote {len(index['items'])} items to {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
