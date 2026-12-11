"""Track E, version 3.1: each crash note of B's renders alone, to bound its true ring.

    python scripts/track_e/crash_iso.py tier_b_rock tier_b_rock_live

The ring truth of B's GigaMIDI renders (scripts/track_e/ring_bench.py) applies m2m.ring's fade
rule to the true drum stem, the whole kit: a hi-hat pattern after a crash keeps the cymbal band
up, so the fade never comes and the truth rings for tens of seconds. Here every crash note
(General MIDI 49, 57, 55 splash, 52 china) that is a truth event is rendered alone, as the
builder renders it (m2m.tier_b_gigamidi.render: its SoundFont, its kit after the case's
drum_kit_map, velocity, note-off, channel volume and pan, exclusive-class cuts within its
instrument), with m2m.sf2, and the voice gives two bounds on its ring:
- `sample_ms`: how long the voice sounds at all: the sample's own length at its pitch, or the
  note-off plus the release if shorter (m2m.sf2.voice_length, the longest of its regions);
- `iso_ms`: m2m.ring's fade (and choke) rule on the voice alone, in the cymbal band: where the
  crash itself is 20 dB under its peak, whatever else the kit plays.
Both count from the note-on (the event's raw_sample). The song's synthetic room is left out: it
is 12 to 17 dB under the dry parts and adds nothing at the 20 dB point.

Writes shared/cache/track_e/v31/iso/<dataset>.json: {case: {truth event id: {"pitch",
"sample_ms", "iso_ms", "iso_rule"}}}. GigaMIDI is CC BY-NC 4.0 and gated: the output stays in
shared/cache, never in the repository.
"""

from __future__ import annotations

import argparse
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from m2m import midifile, ring, sf2  # noqa: E402
from m2m import tier_b_gigamidi as g  # noqa: E402
from m2m.jsonio import read_json, write_json  # noqa: E402
from m2m.paths import datasets_dir, shared_dir  # noqa: E402
from m2m.tier_b_slakh_split import TickClock  # noqa: E402

SR = 44100
CRASH_NOTES = {49, 57, 55, 52}
TOL = 2  # samples, as cymbal_pieces.py


def voices_of(cj: dict, song: midifile.MidiSong) -> list[tuple[int, sf2.Voice]]:
    """(note-on sample, voice) of every percussion note, timed and cut as the builder's."""
    clock = TickClock(song.tempos, song.division)
    start = clock.seconds(cj["excerpt"]["beat0_tick"]) - Fraction(g.LEAD_IN_S)
    kit_map = {int(k): int(v) for k, v in (cj.get("drum_kit_map") or {}).items()}
    sf = g.soundfont(cj["soundfont"]["key"])
    groups: dict[tuple, list[midifile.Note]] = {}
    for nt in song.notes:
        if nt.drum:
            groups.setdefault(g.instrument_key(nt), []).append(nt)
    out = []
    for notes in groups.values():
        vs = []
        for nt in notes:
            t_on = float((clock.seconds(nt.on) - start) * SR)
            t_off = float((clock.seconds(nt.off) - start) * SR)
            prog = kit_map.get(nt.program, nt.program)
            vs.append(
                sf2.Voice(
                    t_on,
                    t_off,
                    nt.pitch,
                    nt.velocity,
                    nt.bank,
                    prog,
                    True,
                    nt.volume,
                    (nt.pan - 64) / 64.0,
                    nt.channel,
                )
            )
        for v in sf2.exclusive_cuts(sf, vs):
            out.append((int(round(v.t_on)), v))
    return out


def alone(sf: sf2.SoundFont, v: sf2.Voice, cfg: dict) -> dict:
    """The voice rendered alone from t_on 0: its sounding length and its own ring."""
    shift = v.t_on
    v0 = sf2.Voice(
        0.0,
        v.t_off - shift,
        v.key,
        v.velocity,
        v.bank,
        v.program,
        v.drum,
        v.gain,
        v.pan,
        v.channel,
        None if v.t_cut is None else v.t_cut - shift,
    )
    bank, program = sf.preset_for(v0.bank, v0.program, True)
    regions = sf.regions(bank, program, v0.key, int(min(127, max(1, v0.velocity))))
    n_sound = max((sf2.voice_length(SR, r, v0) for r in regions), default=0)
    n = n_sound + SR // 2
    buf = np.zeros((n, 2))
    sf2.render_voice(sf, v0, SR, buf)
    x = buf.mean(axis=1)
    lv = ring.BandLevel(x, SR, tuple(cfg["bands_hz"]["cymbal"]), cfg)
    end, rule, _peak = ring.ring_out(0, None, lv, n, cfg)
    return {
        "pitch": v.key,
        "sample_ms": round(n_sound * 1000.0 / SR, 1),
        "iso_ms": None if end is None else round(end * 1000.0 / SR, 1),
        "iso_rule": rule,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("datasets", nargs="+")
    ap.add_argument("--out", default=str(shared_dir() / "cache" / "track_e" / "v31" / "iso"))
    a = ap.parse_args()
    cfg = ring.settings({"crash": None, "plateau": None, "max_ms": None})  # the fade rule alone
    for ds in a.datasets:
        cases = sorted(p.parent for p in (datasets_dir() / ds).glob("*/case.json"))
        cjs = {c.name: read_json(c / "case.json") for c in cases}
        blobs = g.midi_bytes(sorted({cj["md5"] for cj in cjs.values()}))
        res, n_crash = {}, 0
        for c in cases:
            cj = cjs[c.name]
            sf = g.soundfont(cj["soundfont"]["key"])
            voices = [
                (s, v)
                for s, v in voices_of(cj, midifile.parse(blobs[cj["md5"]]))
                if v.key in CRASH_NOTES
            ]
            truth = read_json(c / "truth.chart.json")
            rec = {}
            for e in truth["events"]:
                if e["stem"] != "drums" or e["class"] != "cymbal":
                    continue
                vs = [v for s, v in voices if abs(s - e["raw_sample"]) <= TOL]
                if not vs:
                    continue
                got = [alone(sf, v, cfg) for v in vs]
                # several crash notes at one hit: the longest rings
                rec[e["id"]] = max(got, key=lambda r: (r["iso_ms"] or 0.0, r["sample_ms"]))
                n_crash += 1
            res[c.name] = rec
        write_json(Path(a.out) / f"{ds}.json", res)
        iso = np.array([r["iso_ms"] or 0.0 for v in res.values() for r in v.values()])
        smp = np.array([r["sample_ms"] for v in res.values() for r in v.values()])
        print(
            f"{ds}: {len(res)} cases, {n_crash} crash events; iso ring median "
            f"{np.median(iso):.0f} ms, max {iso.max():.0f} ms; sample length median "
            f"{np.median(smp):.0f} ms, max {smp.max():.0f} ms"
        )


if __name__ == "__main__":
    main()
