"""Track E, version 3: the General MIDI note of every drum hit, for sets whose truth names classes only.

    python scripts/track_e/cymbal_pieces.py tier_b_rock tier_b_rock_live tier_b_rwc_p_split

The truth of track B's GigaMIDI renders (m2m.tier_b_gigamidi) and of the RWC-P excerpts
(m2m.tier_b_rwc_p_split) names a drum hit's class (`cymbal`, `hihat`) but not its note, so
crash (49, 57, 55 splash, 52 china) and ride (51, 59, 53 bell) are one class there. Both
builders keep the note-on as `raw_sample`, so the MIDI they read gives each truth event its note
again: the drum notes are timed as the builder times them, and a truth event takes the note(s)
of its class whose note-on is its raw_sample (within 2 samples: RWC-P's excerpt start is stored
rounded to the microsecond).

- GigaMIDI: the file's bytes from the local parquet (by md5, case.json), the excerpt start from
  beat0_tick less LEAD_IN_S, every note on a percussion channel (render's own rule);
- RWC-P: the aligned MIDI of rwc-annotations (the builder's path), tracks on channel 10 or named
  DRUM..., the excerpt start from case.json.

Pedal hi-hat notes (44) are no truth event, but close an open hi-hat: they are listed with
event None. Writes shared/cache/track_e/v3/pieces/<dataset>.json:
{case: {"events": {truth event id: [note, ...]}, "pedal": [sample, ...], "unpaired": n}}.
GigaMIDI is CC BY-NC 4.0 and gated, RWC's annotations CC BY-NC 4.0: the output stays in
shared/cache, never in the repository.
"""

from __future__ import annotations

import argparse
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from m2m import midifile  # noqa: E402
from m2m.jsonio import read_json, write_json  # noqa: E402
from m2m.paths import datasets_dir, shared_dir  # noqa: E402
from m2m.tier_b_slakh_split import GM_DRUMS, TickClock  # noqa: E402

SR = 44100
PEDAL = 44
TOL = 2  # samples


def gigamidi_notes(cases: list[Path]) -> dict[str, list[tuple[int, int]]]:
    """case id -> [(note-on sample, pitch)] of the percussion notes."""
    from m2m import tier_b_gigamidi as g

    cjs = {c.name: read_json(c / "case.json") for c in cases}
    blobs = g.midi_bytes(sorted({cj["md5"] for cj in cjs.values()}))
    out = {}
    for cid, cj in cjs.items():
        song = midifile.parse(blobs[cj["md5"]])
        clock = TickClock(song.tempos, song.division)
        start = clock.seconds(cj["excerpt"]["beat0_tick"]) - Fraction(g.LEAD_IN_S)
        out[cid] = [
            (int(round(float((clock.seconds(n.on) - start) * SR))), n.pitch)
            for n in song.notes
            if n.drum
        ]
    return out


def rwc_notes(cases: list[Path]) -> dict[str, list[tuple[int, int]]]:
    from m2m import tier_b_rwc_p_split as r

    ann = next((datasets_dir() / "rwc_annotations_raw").glob("rwc-annotations-*"))
    out = {}
    for c in cases:
        cj = read_json(c / "case.json")
        midi = r.parse_midi_tracks(
            ann / "01_annotations_preprocessed" / "MIDI_aligned" / "RWC-P" / f"{c.name}.mid"
        )
        clock = TickClock(midi["tempos"], midi["division"])
        start = Fraction(str(cj["excerpt"]["start_s_in_song"]))
        notes = []
        for tr in midi["tracks"]:
            if not (9 in tr.channels or "DRUM" in tr.name.upper()):
                continue
            for nt, _ch in tr.notes:
                notes.append((int(round((clock.seconds(nt.on) - start) * SR)), nt.pitch))
        out[c.name] = notes
    return out


def attach(truth: dict, notes: list[tuple[int, int]]) -> dict:
    by_class: dict[str, list[tuple[int, int]]] = {}
    for s, p in notes:
        c = GM_DRUMS.get(p)
        if c is not None:
            by_class.setdefault(c, []).append((s, p))
    events, unpaired = {}, 0
    for e in truth["events"]:
        if e["stem"] != "drums" or e["class"] not in ("cymbal", "hihat"):
            continue
        got = sorted(
            {p for s, p in by_class.get(e["class"], ()) if abs(s - e["raw_sample"]) <= TOL}
        )
        if got:
            events[e["id"]] = got
        else:
            unpaired += 1
    n = truth["audio"]["num_samples"]
    pedal = sorted(s for s, p in notes if p == PEDAL and 0 <= s < n)
    return {"events": events, "pedal": pedal, "unpaired": unpaired}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("datasets", nargs="+")
    ap.add_argument("--out", default=str(shared_dir() / "cache" / "track_e" / "v3" / "pieces"))
    a = ap.parse_args()
    for ds in a.datasets:
        cases = sorted(p.parent for p in (datasets_dir() / ds).glob("*/case.json"))
        notes = rwc_notes(cases) if ds == "tier_b_rwc_p_split" else gigamidi_notes(cases)
        res = {}
        for c in cases:
            res[c.name] = attach(read_json(c / "truth.chart.json"), notes[c.name])
        write_json(Path(a.out) / f"{ds}.json", res)
        n_ev = sum(len(v["events"]) for v in res.values())
        n_un = sum(v["unpaired"] for v in res.values())
        print(f"{ds}: {len(res)} cases, {n_ev} cymbal/hi-hat events named, {n_un} unpaired")


if __name__ == "__main__":
    main()
