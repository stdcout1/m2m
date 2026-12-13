"""The scorecard's per-instrument family (m2m.scorecard.instrument): every key under the
corruption that guards it, on synthetic charts (always) and on a real Clone Hero song's charts
(skipped where the data is absent, as on a fresh clone)."""

import copy
import json
from pathlib import Path

import numpy as np
import pytest

from m2m import vocal_pitch as vp
from m2m.scorecard import core, corrupt, instrument

ROOT = Path(__file__).resolve().parents[1]
CH = ROOT / "shared" / "datasets" / "tier_h_ch"
WORK_CH = ROOT / "shared" / "cache" / "track_h" / "work_ch"
SR = 48000
BEAT = 24000  # 120 BPM
TOLS = (5, 10, 20, 50)


# ------------------------------------------------------------------------------------ #
# Synthetic drums: a Clone Hero pro chart and our drum_kit map of the same hits
# ------------------------------------------------------------------------------------ #

# piece -> (Clone Hero lane, cymbal flag), (our drum_kit lane)
CH_OF = {
    "kick": (0, False),
    "snare": (1, False),
    "hihat": (2, True),
    "ride": (3, True),
    "crash": (4, True),
    "tom_hi": (2, False),
    "tom_floor": (4, False),
}
OURS_OF = {"kick": 0, "snare": 1, "hihat": 2, "ride": 2, "crash": 4, "tom_hi": 3, "tom_floor": 3}


def kit_hits(bars: int = 16) -> list[tuple[int, str]]:
    """Rock: hi-hat (ride in bars 8-11) on eighths, kick on 1 and 3, snare on 2 and 4, a crash
    on each fourth bar's one, a tom fill on each fourth bar's last beat."""
    hits = []
    for bar in range(bars):
        b0 = 2 * SR + bar * 4 * BEAT
        fill = bar % 4 == 3
        for e in range(8):
            t = b0 + e * BEAT // 2
            if fill and e >= 6:
                hits.append((t, "tom_hi" if e == 6 else "tom_floor"))
                continue
            hits.append((t, "ride" if 8 <= bar < 12 else "hihat"))
        for beat, piece in ((0, "kick"), (1, "snare"), (2, "kick"), (3, "snare")):
            hits.append((b0 + beat * BEAT, piece))
        if bar % 4 == 0:
            hits.append((b0, "crash"))
    return sorted(hits)


def ch_drum_chart(hits, cid="ch.drums.Expert", diff="Expert", flags=True) -> dict:
    notes = []
    for t, piece in hits:
        lane, cym = CH_OF[piece]
        notes.append([t, lane, "tap", None, None, "96", {"cymbal": "1"} if cym and flags else None])
    return {
        "id": cid,
        "mode": "ch-drums",
        "difficulty": diff,
        "level": 2.0,
        "lanes": 5,
        "instrument": "drums",
        "notes": notes,
    }


def our_drums(hits, tier="expert") -> core.Notes:
    hits = sorted(hits, key=lambda h: (h[0], OURS_OF[h[1]]))
    return core.Notes(
        id=f"drums.{tier}",
        source="ours",
        sample_rate=SR,
        start=np.array([t for t, _ in hits], dtype=np.int64),
        end=np.full(len(hits), -1, dtype=np.int64),
        lane=np.array([OURS_OF[p] for _, p in hits], dtype=np.int64),
        n_lanes=5,
        tier=tier,
        instrument="drums",
    )


def drum_song(charts: list[dict]) -> core.Song:
    return core.Song(
        item="syn",
        sample_rate=SR,
        num_samples=60 * SR,
        audio_path=None,
        extra={"human_doc": {"charts": charts}},
    )


def human_of(c: dict) -> core.Notes:
    return core.from_human(c, SR, "expert")


def pads(ours, human, song) -> dict:
    return instrument.drum_pads(ours, human, song)


def test_drum_pads_perfect_and_off_instrument():
    hits = kit_hits()
    c = ch_drum_chart(hits)
    song, h, o = drum_song([c]), human_of(c), our_drums(hits)
    r = pads(o, h, song)
    assert r["close_drum_pad_agreement"] == 1.0 and r["close_drum_pad_recall"] == 1.0
    for pad in instrument.PADS:
        for t in TOLS:
            assert r[f"close_piece_f1_{t}ms@{pad}"] == 1.0
    assert set(r) == {k.name for k in core.REGISTRY["drum_pads"].keys}
    # Off the instrument, and a whole-song tier: nothing.
    whole = copy.copy(o)
    whole.instrument, whole.n_lanes = None, None
    whole.lane = np.full(len(o), -1)
    assert pads(whole, h, song) == {}
    vox = copy.copy(h)
    vox.instrument = "vocals"
    assert pads(o, vox, song) == {}
    # A chart with no cymbal flag anywhere in the song cannot tell a cymbal from a tom.
    plain = ch_drum_chart(hits, flags=False)
    assert pads(o, human_of(plain), drum_song([plain])) == {}


def _drops(base: dict, bad: dict, keys) -> None:
    for k in keys:
        assert bad[k] is not None and bad[k] < base[k] - 0.05, (k, base[k], bad[k])


def _same(base: dict, bad: dict, keys, tol=0.02) -> None:
    for k in keys:
        assert abs(bad[k] - base[k]) <= tol, (k, base[k], bad[k])


PAD_KEYS = ("close_drum_pad_agreement", "close_drum_pad_recall")


def check_pad_corruptions(o: core.Notes, h: core.Notes, song: core.Song) -> None:
    """Every pad key moves the right way under its corruptions."""
    base = pads(o, h, song)
    present = [p for p in instrument.PADS if base[f"close_piece_f1_50ms@{p}"] is not None]
    assert {"kick", "snare", "cymbals"} <= set(present)
    f1_50 = [f"close_piece_f1_50ms@{p}" for p in present]
    # Lanes: pads and pieces fall.
    for bad in (corrupt.shuffle_lanes(o), corrupt.mirror_lanes(o)):
        r = pads(o if bad is None else bad, h, song)
        _drops(base, r, PAD_KEYS)
        assert np.mean([r[k] for k in f1_50]) < np.mean([base[k] for k in f1_50]) - 0.2
    # Shifts: each piece falls at the tolerances under the shift; pads hold while onsets match.
    for ms, gone in ((15, (5, 10)), (30, (5, 10, 20)), (60, TOLS)):
        r = pads(corrupt.shift(o, ms), h, song)
        _drops(base, r, [f"close_piece_f1_{t}ms@{p}" for p in present for t in gone])
        if ms < 50:
            _same(base, r, PAD_KEYS)
    # Drop and double: pieces fall; pads at the onsets still matched hold. double() at its
    # default puts a chord note's double one sample after it (half way to the next note, the
    # chord's own), inside the onset: no damage on a drum kit, so a fixed gap here.
    for bad in (corrupt.drop(o, 0.5), corrupt.double(o, gap_ms=60)):
        r = pads(bad, h, song)
        _drops(base, r, f1_50)
        assert r["close_drum_pad_agreement"] >= base["close_drum_pad_agreement"] - 0.05


def test_drum_pad_corruptions_synthetic():
    hits = kit_hits()
    c = ch_drum_chart(hits)
    check_pad_corruptions(our_drums(hits), human_of(c), drum_song([c]))


def test_one_pad_everywhere_is_caught_by_recall():
    hits = kit_hits()
    c = ch_drum_chart(hits)
    o = our_drums(hits)
    hats = copy.copy(o)
    hats.lane = np.full(len(o), 2)  # every hit on the hi-hat
    r = pads(hats, human_of(c), drum_song([c]))
    assert r["close_drum_pad_agreement"] > 0.9  # a cymbal of theirs at all but the tom fills
    assert r["close_drum_pad_recall"] < 0.7


def test_pad_confusion_counts_swaps():
    hits = kit_hits()
    c = ch_drum_chart(hits)
    h = human_of(c)
    hp = instrument.human_pads(h, instrument._attrs(h, drum_song([c])))
    o = our_drums(hits)
    span = (0, 60 * SR)
    m = instrument.pad_confusion(o.start, instrument.our_pads(o), h.start, hp, SR, span)
    assert m.trace() == m.sum() and m[-1, -1] == 0
    toms = copy.copy(o)
    toms.lane = np.where(o.lane == 2, 3, o.lane)  # our hi-hats and rides become toms
    m2 = instrument.pad_confusion(toms.start, instrument.our_pads(toms), h.start, hp, SR, span)
    i = {p: k for k, p in enumerate(instrument.PADS)}
    assert m2[i["toms"], i["cymbals"]] > 0.5 * m[i["cymbals"], i["cymbals"]]
    fine = instrument.human_pads(h, instrument._attrs(h, drum_song([c])), fine=True)
    assert set(fine) == {"kick", "snare", "hihat", "ride", "crash", "tom"}


def test_ceiling_between_human_tiers():
    hits = kit_hits()
    # Hard leaves out the hi-hat under each kick and snare: their pads differ at shared onsets.
    on_beat = {t for t, p in hits if p in ("kick", "snare")}
    hard_hits = [x for x in hits if not (x[1] in ("hihat", "ride") and x[0] in on_beat)]
    expert, hard = ch_drum_chart(hits), ch_drum_chart(hard_hits, "ch.drums.Hard", "Hard")
    song = drum_song([hard, expert])
    hs = [human_of(hard), human_of(expert)]
    r = instrument.drum_pad_ceiling(hs, song)
    assert r["close_drum_pad_ceiling_agreement"] == 1.0
    assert r["close_drum_pad_ceiling_recall"] < 1.0
    assert r["close_piece_ceiling_f1_50ms@kick"] == 1.0
    assert r["close_piece_ceiling_f1_50ms@cymbals"] < 1.0
    assert instrument.drum_pad_ceiling(hs[:1], song) == {}


def test_attrs_follow_from_humans_order():
    c = ch_drum_chart(kit_hits(2))
    c["notes"] = c["notes"][::-1]  # file order need not be time order
    h = human_of(c)
    a = instrument._attrs(h, drum_song([c]))
    want = [bool(n[6]) for n in sorted(c["notes"], key=lambda n: (n[0], n[1]))]
    assert [bool(x.get("cymbal")) for x in a] == want


# ------------------------------------------------------------------------------------ #
# Synthetic vocals: a Clone Hero vocal chart and a contour of it
# ------------------------------------------------------------------------------------ #

HOP = 512


def vocal_chart(n=32, unpitched=(5, 6), cid="ch.vocals.Expert") -> dict:
    """Notes of 400 ms with 150 ms gaps over a melody; some taps with a release, one slide."""
    notes, slides = [], []
    melody = [60, 62, 64, 65, 67, 65, 64, 62]
    for i in range(n):
        s = SR + i * int(0.55 * SR)
        e = s + int(0.4 * SR)
        attrs = {"unpitched": "1"} if i in unpitched else None
        if i % 3 == 0:
            notes.append(
                [
                    s,
                    0,
                    "tap",
                    None,
                    None,
                    str(melody[i % 8]),
                    {**(attrs or {}), "release_sample": e},
                ]
            )
        else:
            notes.append([s, 0, "hold", e, None, str(melody[i % 8]), attrs])
    # One slide: the last note continues up a fourth over 200 ms more (the reader holds it).
    last = notes[-1]
    end = (last[3] or last[6]["release_sample"]) + int(0.2 * SR)
    slides.append(
        [end - int(0.2 * SR), 0, "hold", end, None, str(int(last[5]) + 5), {"slide": "1"}]
    )
    if last[3] is not None:
        last[3] = end
    else:
        last[6]["release_sample"] = end
    return {
        "id": cid,
        "mode": "ch-vocals",
        "difficulty": "Expert",
        "level": 3.0,
        "lanes": 1,
        "instrument": "vocals",
        "notes": notes,
        "slides": slides,
    }


def contour_of(c: dict, vibrato_cents: float = 20.0, seed: int = 0) -> vp.Contour:
    """An exact pitch line of the chart (every segment, slides over their syllable), with a
    5 Hz vibrato; spoken notes voiced at a random pitch."""
    segs = instrument.human_line(c)
    n = 62 * SR // HOP
    samples = np.arange(n) * HOP
    midi = np.full(n, np.nan)
    for s, e, p, pitched in segs:
        i, j = np.searchsorted(samples, [s, e])
        midi[i:j] = p if pitched else 50 + np.random.default_rng(seed).random() * 10
    t = samples / SR
    midi = midi + vibrato_cents / 100 * np.sin(2 * np.pi * 5 * t)
    voiced = np.isfinite(midi)
    f0 = np.where(voiced, 440 * 2 ** ((np.nan_to_num(midi) - 69) / 12), 0.0)
    return vp.Contour("pyin", SR, HOP, 0, f0, voiced, voiced.astype(float), 0.0, "given")


def _cont(c: vp.Contour, **kw) -> vp.Contour:
    d = copy.copy(c)
    for k, v in kw.items():
        setattr(d, k, v)
    return d


def transpose(c: vp.Contour, semis: float) -> vp.Contour:
    return _cont(c, f0_hz=np.where(c.voiced, c.f0_hz * 2 ** (semis / 12), 0.0))


def late(c: vp.Contour, ms: float) -> vp.Contour:
    return _cont(c, first=c.first + int(ms * c.sample_rate / 1000))


def unvoice(c: vp.Contour, share: float, seed: int = 0) -> vp.Contour:
    v = c.voiced & (np.random.default_rng(seed).random(len(c.voiced)) >= share)
    return _cont(c, voiced=v, f0_hz=np.where(v, c.f0_hz, 0.0))


def voice_all(c: vp.Contour) -> vp.Contour:
    return _cont(c, voiced=np.ones(len(c.voiced), bool), f0_hz=np.where(c.voiced, c.f0_hz, 220.0))


def vocal_song(c: dict, contour: vp.Contour) -> core.Song:
    return core.Song(
        item="syn",
        sample_rate=SR,
        num_samples=62 * SR,
        audio_path=None,
        extra={"human_doc": {"charts": [c]}, "pitch_contour": contour},
    )


def our_vocals(tier="expert") -> core.Notes:
    e = np.zeros(0, dtype=np.int64)
    return core.Notes(
        f"vocals.{tier}", "ours", SR, e, e, e, n_lanes=5, tier=tier, instrument="vocals"
    )


def pitch(c: dict, contour: vp.Contour) -> dict:
    return instrument.vocal_pitch(
        our_vocals(), core.from_human(c, SR, "expert"), vocal_song(c, contour)
    )


def check_pitch_corruptions(c: dict, exact: vp.Contour) -> None:
    base = pitch(c, exact)
    assert base["close_pitch_voicing_f1"] > 0.97
    assert base["close_pitch_cents_mad"] < 25 and base["close_pitch_octave_shift"] == 0
    # A semitone up: cents rise by about 100.
    up = pitch(c, transpose(exact, 1))
    assert up["close_pitch_cents_mad"] > base["close_pitch_cents_mad"] + 60
    assert up["close_pitch_voicing_f1"] == pytest.approx(base["close_pitch_voicing_f1"])
    # An octave up: the octave check absorbs it, and says so.
    octv = pitch(c, transpose(exact, 12))
    assert octv["close_pitch_cents_mad"] == pytest.approx(base["close_pitch_cents_mad"], abs=1)
    assert octv["close_pitch_octave_shift"] == 1
    # Late by 150 ms, half unvoiced, everything voiced: voicing falls.
    for bad in (late(exact, 150), unvoice(exact, 0.5), voice_all(exact)):
        r = pitch(c, bad)
        assert r["close_pitch_voicing_f1"] < base["close_pitch_voicing_f1"] - 0.1


def test_vocal_pitch_corruptions_synthetic():
    c = vocal_chart()
    check_pitch_corruptions(c, contour_of(c))


def test_vocal_pitch_masks_spoken_and_needs_pitched_notes():
    c = vocal_chart()
    exact = contour_of(c)
    d = instrument.vocal_pitch_detail(core.from_human(c, SR, "expert"), vocal_song(c, exact))
    assert d["voicing_precision"] == pytest.approx(1.0) and d["n_pitched"] == 31
    # The slide's own pitch is the line over its span: drop it and the cents rise there.
    no_slide = {**c, "slides": []}
    d2 = instrument.vocal_pitch_detail(
        core.from_human(no_slide, SR, "expert"), vocal_song(no_slide, exact)
    )
    assert d2["within_50c"] < d["within_50c"]
    spoken = vocal_chart(unpitched=tuple(range(26)))
    r = pitch(spoken, contour_of(spoken))
    assert r["close_pitch_cents_mad"] is None and r["close_pitch_voicing_f1"] is None
    o = our_drums(kit_hits(2))
    assert instrument.vocal_pitch(o, core.from_human(c, SR, "expert"), vocal_song(c, exact)) == {}


def test_vocal_pitch_skips_charts_without_releases():
    """Every note one tick long (the reader's merged MIDI pairing where HARM1 doubles the lead):
    no pitch line to judge against."""
    c = vocal_chart()
    exact = contour_of(c)
    for n in c["notes"]:
        if n[3] is not None:
            n[3] = n[0] + 48
        else:
            n[6]["release_sample"] = n[0] + 48
    r = pitch(c, exact)
    assert r["close_pitch_voicing_f1"] is None and r["close_pitch_cents_mad"] is None


def test_vocal_pitch_needs_a_stem():
    c = vocal_chart()
    song = vocal_song(c, contour_of(c))
    del song.extra["pitch_contour"]
    with pytest.raises(ValueError, match="no vocal stem"):
        instrument.vocal_pitch(our_vocals(), core.from_human(c, SR, "expert"), song)


def test_registry_keys():
    keys = {
        k
        for m in ("drum_pads", "drum_pad_ceiling", "vocal_pitch")
        for k in (x.name for x in core.REGISTRY[m].keys)
    }
    assert "close_piece_f1_10ms@toms" in keys and "close_pitch_cents_mad" in keys
    assert all(core.KEYS[k].family == "instrument" for k in keys)
    assert core.KEYS["close_pitch_cents_mad"].direction == "down"
    assert all(core.REGISTRY[m].corruption for m in ("drum_pads", "vocal_pitch"))


# ------------------------------------------------------------------------------------ #
# A real Clone Hero song (skipped where the data is absent)
# ------------------------------------------------------------------------------------ #


def _ch_items():
    ix = CH / "index.json"
    if not ix.exists():
        pytest.skip("tier_h_ch is absent")
    return json.loads(ix.read_text())["items"]


def _real(pred):
    """The first train item whose human.json has a chart satisfying `pred`."""
    for it in _ch_items():
        if it["split"] != "train":
            continue
        doc = json.loads((CH / it["human"]).read_text())
        for c in doc["charts"]:
            if pred(c, doc):
                return it, doc, c
    pytest.skip("no Clone Hero chart fits")


def _ours_from_ch(h: core.Notes, attrs: list[dict]) -> core.Notes:
    """Their drum chart on our drum_kit lanes: a cymbal on lane 2 the hi-hat (2), other cymbals
    the crash (4), every tom our tom (3)."""
    lane = []
    for x, a in zip(h.lane.tolist(), attrs, strict=True):
        if x in (0, 1):
            lane.append(x)
        else:
            lane.append((2 if x == 2 else 4) if a.get("cymbal") else 3)
    o = copy.copy(h)
    o.source, o.instrument, o.n_lanes = "ours", "drums", 5
    o.lane = np.array(lane, dtype=np.int64)
    return corrupt._sorted(o)


def test_drum_pad_corruptions_real_chart():
    def pro_expert(c, doc):
        return (
            c["mode"] == "ch-drums"
            and c["difficulty"] == "Expert"
            and any((n[6] or {}).get("cymbal") for n in c["notes"])
        )

    it, doc, c = _real(pro_expert)
    song = core.Song(
        it["id"], doc["sample_rate"], doc["num_samples"], CH / it["file"], extra={"human_doc": doc}
    )
    h = core.from_human(c, doc["sample_rate"], "expert")
    o = _ours_from_ch(h, instrument._attrs(h, song))
    base = pads(o, h, song)
    assert base["close_drum_pad_agreement"] == 1.0 and base["close_drum_pad_recall"] == 1.0
    check_pad_corruptions(o, h, song)


def test_our_real_drums_chart_moves_under_corruption():
    log = WORK_CH / "runs.jsonl"
    if not log.exists():
        pytest.skip("no Clone Hero runs of ours yet")
    items = {i["id"]: i for i in _ch_items()}
    for line in log.read_text().splitlines():
        r = json.loads(line)
        chart = ROOT / r.get("work", "") / "chart.json"
        # Train songs only: no test reads a held-out song's run.
        if r.get("ok") and items.get(r["item"], {}).get("split") == "train" and chart.exists():
            break
    else:
        pytest.skip("no finished Clone Hero run of ours")
    it = items[r["item"]]
    doc = json.loads((CH / it["human"]).read_text())
    ours_doc = json.loads(chart.read_text())
    if not any(c["id"] == "drums.expert" for c in ours_doc["charts"]):
        pytest.skip("the run has no drums map")
    song = core.Song(
        it["id"], doc["sample_rate"], doc["num_samples"], CH / it["file"], extra={"human_doc": doc}
    )
    h = next(x for x in core.humans(doc) if x.instrument == "drums" and x.tier == "expert")
    o = core.ours(ours_doc, "drums.expert")
    base = pads(o, h, song)
    if not base:
        pytest.skip("the song's drums are not pro")
    r = pads(corrupt.shuffle_lanes(o), h, song)
    assert r["close_drum_pad_agreement"] < base["close_drum_pad_agreement"]
    r = pads(corrupt.shift(o, 60), h, song)
    assert r["close_piece_f1_50ms@kick"] < base["close_piece_f1_50ms@kick"]


def test_vocal_pitch_corruptions_real_chart():
    def pitched_vocals(c, doc):
        if c["mode"] != "ch-vocals":
            return False
        return sum(1 for s in instrument.human_line(c) if s[3]) >= 40

    it, doc, c = _real(pitched_vocals)
    exact = contour_of(c)
    exact = _cont(
        exact,
        f0_hz=exact.f0_hz[: doc["num_samples"] // HOP],
        voiced=exact.voiced[: doc["num_samples"] // HOP],
    )
    song = core.Song(
        it["id"],
        doc["sample_rate"],
        doc["num_samples"],
        CH / it["file"],
        extra={"human_doc": doc, "pitch_contour": exact},
    )
    h = core.from_human(c, doc["sample_rate"], "expert")
    base = instrument.vocal_pitch(our_vocals(), h, song)
    assert base["close_pitch_voicing_f1"] > 0.9

    def score(con):
        return instrument.vocal_pitch(
            our_vocals(),
            h,
            core.Song(
                it["id"],
                SR,
                doc["num_samples"],
                None,
                extra={"human_doc": doc, "pitch_contour": con},
            ),
        )

    assert score(transpose(exact, 1))["close_pitch_cents_mad"] > base["close_pitch_cents_mad"] + 60
    assert score(transpose(exact, -12))["close_pitch_octave_shift"] == -1
    for bad in (late(exact, 150), unvoice(exact, 0.5), voice_all(exact)):
        assert score(bad)["close_pitch_voicing_f1"] < base["close_pitch_voicing_f1"] - 0.1
