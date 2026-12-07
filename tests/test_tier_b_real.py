"""Track R: Tier B builders from real annotated sets (Harmonix, SALAMI), on synthetic input."""

from fractions import Fraction as F

import numpy as np

from m2m import structeval
from m2m import tier_b_harmonix as hx
from m2m import tier_b_salami as sl
from m2m.timebase import TempoMap, beat_to_fraction
from m2m.validate import validate

SR = 44100
AUDIO = {
    "canonical_file": "audio.flac",
    "pcm_sha256": "0" * 64,
    "sample_rate": SR,
    "channels": 2,
    "source": {"filename": "x", "sha256": "0" * 64, "codec": "flac", "decoder": "none"},
}


def _beats():
    """Two pickup beats, eight 4/4 bars, one 3/4 bar, eight 4/4 bars; 0.5 s per beat."""
    pos = [3, 4] + [1, 2, 3, 4] * 8 + [1, 2, 3] + [1, 2, 3, 4] * 8
    return [(F(1, 2) + F(i, 2), p) for i, p in enumerate(pos)]


def test_harmonix_truth_tempo_map_and_sections():
    beats = _beats()
    # bar k starts at 1.5 + 2 k s up to bar 8; the 3/4 bar at 17.5 s; then 19.0 + 2 k
    segs = [
        (F(0), "intro"),
        (F("5.45"), "verse"),
        (F("9.6"), "chorus"),
        (F("17.5"), "verse2"),
        (F("27.0"), "chorus"),
        (F("35.0"), "end"),
    ]
    off = 441  # 10 ms
    n = 36 * SR
    tm, secs, notes = hx.truth_from_annotations(beats, segs, off, SR, n)
    # beat 0 is the first downbeat; the pickups are negative
    assert tm["anchors"][0]["beat"] == [-2, 0, 1]
    assert tm["anchors"][2] == {"beat": [0, 0, 1], "sample": round(F("1.5") * SR) + off}
    assert [(s["beat"][0], s["numerator"]) for s in tm["time_signatures"]] == [
        (0, 4),
        (32, 3),
        (35, 4),
    ]
    # the intro, annotated from 0 s, starts on the first downbeat (1.5 s): no bar line before
    starts = [s["start_beat"][0] for s in secs]
    assert starts == [0, 8, 16, 32, 51]
    assert notes["boundaries_merged"] == 0
    assert secs[-1]["end_beat"] == [67, 0, 1]
    assert [s["label"] for s in secs] == ["intro", "verse", "chorus", "verse", "chorus"]
    # clusters from identical raw labels: "verse" and "verse2" differ
    assert [s["repeat_cluster"] for s in secs] == [None, None, "chorus", None, "chorus"]
    assert notes["sections"][2]["moved_to_bar_ms"] == -100.0  # 9.6 s -> bar line at 9.5 s
    doc = hx.truth_chart(tm, secs, {**AUDIO, "num_samples": n}, "test")
    assert validate(doc, strict=True) == []
    # sections land on the annotated downbeats, offset included
    t = TempoMap(tm["anchors"])
    assert t.grid_sample(beat_to_fraction(secs[3]["start_beat"])) == round(F("17.5") * SR) + off


def _music(seconds: float, seed: int) -> np.ndarray:
    """Broadband, non-repeating test signal at 22050 Hz: noise bursts in shifting bands."""
    rng = np.random.default_rng(seed)
    n = int(seconds * hx.SR)
    y = np.zeros(n)
    t = 0
    while t < n:
        dur = int(rng.uniform(0.1, 0.4) * hx.SR)
        f = rng.uniform(100, 6000)
        seg = np.sin(2 * np.pi * f * np.arange(dur) / hx.SR) * np.hanning(dur)
        y[t : t + dur] += seg[: n - t] * rng.uniform(0.2, 1.0)
        y[t : t + dur] += 0.05 * rng.standard_normal(min(dur, n - t))
        t += int(dur * rng.uniform(0.5, 1.0))
    return y


def test_alignment_constant_offset_and_edit():
    y = _music(80.0, 0)
    ref = hx.melspec(y[: int(60 * hx.SR)])
    lead = np.concatenate([_music(3.0, 1), y])  # the download starts 3 s earlier
    a = hx.align(ref, lead)
    assert a["accepted"], a["reason"]
    assert abs(a["offset_s"] - 3.0) < 0.002
    # an insert of 20 s in the middle of the download: windows after it contradict
    cut = int(30 * hx.SR)
    edited = np.concatenate([y[:cut], _music(20.0, 2), y[cut:]])
    b = hx.align(ref, edited)
    assert not b["accepted"] and b["n_contradicting"] >= 1
    pw = hx.piecewise(ref, edited)
    assert pw["accepted"], pw["reason"]
    lags = sorted({p["lag_frames"] for p in pw["pieces"]})
    assert len(lags) == 2 and abs((lags[1] - lags[0]) * hx.HOP / hx.SR - 20.0) < 0.1


def test_salami_sections_and_pseudo_map(tmp_path):
    (tmp_path / "textfile1_uppercase.txt").write_text(
        "0.0\tsilence\n0.0\tZ\n1.0\tA\n11.0\tB\n21.0\tA\n31.0\tA'\n41.0\tZ\n45.0\tEnd\n"
    )
    (tmp_path / "textfile1_functions.txt").write_text(
        "0.0\tSilence\n1.0\tVerse\n11.0\tChorus\n21.0\tVerse\n26.0\tPre-Chorus\n31.0\tSolo\n"
        "41.0\tno_function\n45.0\tEnd\n"
    )
    secs, end = sl.annotator_sections(tmp_path, 1)
    assert end == 45
    assert [float(s["start_s"]) for s in secs] == [0, 1, 11, 21, 26, 31, 41]
    n = 45 * SR
    tm, sections = sl.truth_from_sections(secs, SR, n)
    assert [s["label"] for s in sections] == [
        "silence",
        "verse",
        "chorus",
        "verse",
        "pre-chorus",
        "inst",
        "nofunction",
    ]
    # letters: A repeats (verse, verse, pre-chorus), A' is its own, Z and silence never
    assert [s["repeat_cluster"] for s in sections] == [None, "A", None, "A", "A", None, None]
    t = TempoMap(tm["anchors"])
    assert [t.grid_sample(beat_to_fraction(s["start_beat"])) for s in sections][1:4] == [
        SR,
        11 * SR,
        21 * SR,
    ]
    doc = sl.truth_chart(tm, sections, {**AUDIO, "num_samples": n}, "test")
    assert validate(doc, strict=True) == []
    m = structeval.structure_song(doc, doc, SR)
    assert m["boundary_f_0.5s"] == 1.0 and m["repeat_pair_f"] == 1.0
