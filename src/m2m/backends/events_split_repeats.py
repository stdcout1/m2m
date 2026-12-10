"""Track B: bass notes that repeat a pitch, split where the bass stem attacks again.

On the rock renders (docs/tracks/B.md, "Rock's losses"), 43 % of bass notes repeat the
previous pitch within 400 ms, and Basic Pitch 0.4.0 returns many such runs as one long note:
with true stems, the `split` profile's bass charts found 40 % of repeated notes at 50 ms (18 %
of those under 200 ms apart) against 64 % of the notes that change pitch; on the Slakh test
split, with few fast repeats, 74 % and 75 %.

`bp_attack_split` is `bp_attack` (m2m.backends.events_split_notes) with one step before the
timing. On the stems in `split_stems` (bass), a Basic Pitch note is cut at each SuperFlux onset
of the stem inside it (dsp_onsets' detector, as bp_fluxpair pairs), when

- the onset is at least `min_gap_ms` after the note's start (or the previous cut) and
  `min_tail_ms` before its end,
- no other note of the stem starts within `clear_ms` of it (that note is the onset), and
- the stem's power shows an attack there: bp_attack's `attack_starts` finds a quiet point before
  it with the peak `split_rise_db` over it.

The pieces keep the note's pitch, amplitude and onset confidence; each starts at its onset and
ends where the next starts, the last at the note's end. Then bp_attack times every note, the
new ones included. Other stems' notes are bp_attack's, unchanged. timing.json says, per stem,
how many notes were cut and into how many.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np

from m2m.backends import events_basic_pitch as ebp
from m2m.backends import events_split_notes as esn
from m2m.jsonio import write_json
from m2m.stages import StageInputs, register


@register
class BpAttackSplit(esn.BpAttack):
    key = "bp_attack_split"
    info = esn._info(
        "Basic Pitch 0.4.0 notes, bass notes cut at the stem's re-attacks, timed as bp_attack",
        "pitched notes with durations, per stem; repeated bass notes split; start where the "
        "stem's power rises",
        "Model nmp.onnx bundled with basic-pitch 0.4.0 (Apache-2.0); SuperFlux: dsp_onsets (MIT); "
        "attack start and splitting: own code (MIT).",
    )
    defaults = {
        **esn.BpAttack.defaults,
        "split_stems": ["bass"],
        "min_gap_ms": 60.0,
        "min_tail_ms": 30.0,
        "clear_ms": 30.0,
        "split_rise_db": 6.0,
    }

    def code_files(self) -> list[Path]:
        return sorted({*super().code_files(), Path(__file__)})

    def split_repeats(
        self, stem: str, x: np.ndarray, sr: int, notes: list[esn.Note]
    ) -> tuple[list[esn.Note], dict]:
        p = self.params
        if stem not in p["split_stems"] or not notes:
            return notes, {}
        ms = sr / 1000.0
        onsets, _strengths = esn.superflux_onsets(x, sr, stem)
        starts = np.sort(np.array([n.start for n in notes], dtype=np.float64))
        out: list[esn.Note] = []
        cut_notes = pieces = 0
        for n in notes:
            lo, hi = n.start + p["min_gap_ms"] * ms, n.end - p["min_tail_ms"] * ms
            cands = [float(c) for c in onsets[(onsets > lo) & (onsets < hi)]]
            cands = [c for c in cands if not np.any(np.abs(starts - c) <= p["clear_ms"] * ms)]
            if cands:
                att = esn.attack_starts(x, sr, cands, {**p, "min_rise_db": p["split_rise_db"]})
                cands = [c for c, a in zip(cands, att, strict=True) if a is not None]
            cuts, last = [], n.start
            for c in cands:
                if c - last >= p["min_gap_ms"] * ms:
                    cuts.append(c)
                    last = c
            if not cuts:
                out.append(n)
                continue
            cut_notes += 1
            pieces += len(cuts) + 1
            edges = [n.start, *cuts, n.end]
            out.append(replace(n, end=cuts[0]))
            for a, b in zip(edges[1:-1], edges[2:], strict=True):
                out.append(replace(n, start=a, end=b, ctx=None))
        out.sort(key=lambda m: m.start)
        return out, {"notes_cut": cut_notes, "pieces": pieces, "notes_before": len(notes)}

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        # _RetimedBasicPitch.detect with split_repeats before the timing.
        p = self.params
        sr = inp.audio.sample_rate
        signals = esn.stem_signals(inp, p)
        if not signals:
            return []
        result = esn.run_basic_pitch(signals, sr, p, out_dir, esn.CONTEXT_FRAMES)
        rows, diag = [], {}
        for name, notes in esn.parse_notes(result, sr).items():
            cls = "vocal_note" if name == "vocals" else ebp.PITCHED.get(name, "note")
            notes, split_info = self.split_repeats(name, signals[name], sr, notes)
            times, how, info = self.note_times(name, signals[name], sr, notes)
            diag[name] = {
                **info,
                "split": split_info,
                "counts": {h: how.count(h) for h in sorted(set(how))},
                "notes": [
                    [int(round(n.start)), int(round(t)), n.pitch, h]
                    for n, t, h in zip(notes, times, how, strict=True)
                ],
            }
            for n, t in zip(notes, times, strict=True):
                start = int(round(t))
                row = {
                    "sample": start,
                    "bp_sample": int(round(n.start)),
                    "stem": name,
                    "class": cls,
                    "pitch_midi": int(n.pitch),
                    "strength": float(np.clip(n.amp, 0.0, 1.0)),
                    "confidence": float(np.clip(n.onset, 0.0, 1.0)),
                    "timing_confidence": 0.3,
                }
                dur = int(round(n.end)) - start
                if dur > 0:
                    row["duration_samples"] = dur
                rows.append(row)
        write_json(out_dir / "timing.json", {"backend": self.key, "stems": diag})
        (out_dir / "notes.json").unlink(missing_ok=True)
        return rows
