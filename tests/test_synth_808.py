"""Track S's 808 set (m2m.synth_808): kicks are 808s on the drum stem, truth at the tone's
first sample, and every case's truth validates strictly."""

import numpy as np

from m2m import synth_808
from m2m.jsonio import read_json
from m2m.timebase import TempoMap, beat_to_fraction


def test_808_starts_at_its_truth_sample():
    case = synth_808.CASES[0]
    rng = np.random.default_rng(0)
    x = synth_808.sound_808(33, synth_808.SR, case, rng)
    assert x[0] == 0.0 and np.abs(x[: int(0.002 * synth_808.SR)]).max() > 0.05


def test_808_case_truth(tmp_path):
    case = synth_808.CASES[0]
    info = synth_808.generate_case(case, tmp_path)  # raises if the truth does not validate
    truth = read_json(tmp_path / case.id / "truth.chart.json")
    kicks = [e for e in truth["events"] if e["class"] == "kick"]
    assert len(kicks) == info["n_kicks"] > 40
    assert all(e["stem"] == "drums" and "pitch_midi" not in e for e in kicks)
    tm = TempoMap(truth["tempo_map"]["anchors"])
    assert all(e["sample"] == tm.grid_sample(beat_to_fraction(e["beat"])) for e in kicks)
    # The 808's sub-bass is in the true drum stem, not the bass stem.
    from m2m.audio import read_pcm16

    drums, _ = read_pcm16(tmp_path / case.id / "stems" / "drums.flac")
    bass, _ = read_pcm16(tmp_path / case.id / "stems" / "bass.flac")
    assert np.abs(drums).max() > 1000 and np.abs(bass).max() == 0
