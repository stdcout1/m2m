"""The scorecard's musicality family (m2m.scorecard.musicality): each key moves the right way
under the corruption that guards it, on a synthetic song (always) and on real songs (skipped
when the data is absent, as on a fresh clone). docs/tracks/H/musicality.md has the full table.
"""

import copy
import json
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from m2m.audio import CanonicalAudio
from m2m.scorecard import core, corrupt
from m2m.scorecard import musicality as mu
from m2m.timebase import BarGrid, TempoMap

# ------------------------------------------------------------------------------------ #
# A synthetic song: 32 bars at 120 BPM, eight 4-bar sections of four loudness kinds
# ------------------------------------------------------------------------------------ #

SR = 16000
SPB = SR // 2  # samples per beat at 120 BPM
BAR = 4 * SPB
KINDS = ["quiet", "quiet", "loud", "loud", "medium", "medium", "silent", "loud"]
GAIN_DB = {"quiet": -24.0, "medium": -10.0, "loud": 0.0}
CLUSTER = {"quiet": "Q", "loud": "A", "medium": "M"}
INTENSITY = {"quiet": 0.2, "medium": 0.5, "loud": 1.0, "silent": 0.0}
PART = {"quiet": "piano", "medium": "bass", "loud": "drums"}
F = Fraction
# Four different bars per kind (positions in beats); a section of a kind plays them in order.
BARS = {
    "loud": [
        [F(k, 2) for k in range(8)],
        [F(0), F(3, 4), F(1), F(3, 2), F(2), F(9, 4), F(5, 2), F(3), F(7, 2)],
        [F(0), F(1, 2), F(1), F(4, 3), F(5, 3), F(2), F(3), F(7, 2)],
        [F(0), F(1, 4), F(1, 2), F(1), F(2), F(5, 2), F(3), F(13, 4), F(15, 4)],
    ],
    "medium": [
        [F(0), F(1), F(2), F(3)],
        [F(0), F(1), F(3, 2), F(2), F(3)],
        [F(0), F(1), F(2), F(5, 2), F(3)],
        [F(0), F(1, 2), F(1), F(2), F(3)],
    ],
    "quiet": [[F(0), F(2)], [F(0), F(2), F(3)], [F(0), F(3, 2)], [F(0), F(2)]],
    "silent": [[], [], [], []],
}


def _tempo_map() -> dict:
    return {
        "anchors": [
            {"beat": [0, 0, 1], "sample": 0},
            {"beat": [128, 0, 1], "sample": 128 * SPB},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
    }


def _sections() -> list[dict]:
    return [
        {
            "start_beat": [16 * i, 0, 1],
            "end_beat": [16 * (i + 1), 0, 1],
            "repeat_cluster": CLUSTER.get(kind),
            "intensity": INTENSITY[kind],
        }
        for i, kind in enumerate(KINDS)
    ]


def _audio(seed: int = 0) -> np.ndarray:
    """A noise burst on every beat over a held tone, at each section's gain; silent: zeros."""
    rng = np.random.default_rng(seed)
    n = len(KINDS) * 4 * BAR
    x = np.zeros(n)
    t = np.arange(SPB) / SR
    burst = np.exp(-t / 0.05) * rng.standard_normal(SPB)
    tone = 0.3 * np.sin(2 * np.pi * 220 * t)
    for b in range(n // SPB):
        kind = KINDS[b // 16]
        if kind == "silent":
            continue
        x[b * SPB : (b + 1) * SPB] = 10 ** (GAIN_DB[kind] / 20) * 0.5 * (burst + tone)
    return x


def _notes(drop_in: dict[int, int] | None = None, jitter: int = 24, seed: int = 1) -> core.Notes:
    """Our synthetic chart: each section plays its kind's four bars, with notes `drop_in`
    (section -> note index) left out, so repeats are close but not exact; measured times
    jitter around the grid as ours do."""
    drop_in = {3: 2, 7: 5} if drop_in is None else drop_in
    rng = np.random.default_rng(seed)
    tm = TempoMap(_tempo_map()["anchors"])
    rows = []
    for i, kind in enumerate(KINDS):
        k = 0
        for j in range(4):
            for pos in BARS[kind][j]:
                if drop_in.get(i) != k:
                    b = F(16 * i + 4 * j) + pos
                    s = tm.grid_sample(b) + int(rng.integers(-jitter, jitter + 1))
                    rows.append((max(s, 0), b, kind))
                k += 1
    return core.Notes(
        id="expert",
        source="ours",
        sample_rate=SR,
        start=np.array([r[0] for r in rows], dtype=np.int64),
        end=np.full(len(rows), -1, dtype=np.int64),
        lane=np.full(len(rows), -1, dtype=np.int64),
        beat=[r[1] for r in rows],
        end_beat=[None] * len(rows),
        part=[PART[r[2]] for r in rows],
        tier="expert",
    )


def _human() -> core.Notes:
    """A human chart of the synthetic song: other notes, repeats as close as ours, on its own
    grid with a constant 14 ms offset (as one StepMania charter's), no measured jitter."""
    n = _notes(drop_in={3: 4, 7: 1}, jitter=0)
    h = copy.copy(n)
    h.id, h.source, h.part, h.end_beat = "human-expert", "human", None, None
    h.start = n.start + int(0.014 * SR)
    h.beat = [b + 1 for b in n.beat]  # its own grid: beat 0 is ours' beat -1
    return h


def _song() -> core.Song:
    x = _audio()
    pcm = np.round(np.clip(x, -1, 1 - 1 / 32768) * 32767).astype(np.int16)
    song = core.Song(
        item="synthetic",
        sample_rate=SR,
        num_samples=len(x),
        audio_path=Path("synthetic.flac"),
        tempo_map=_tempo_map(),
        sections=_sections(),
    )
    song._audio = CanonicalAudio(Path("synthetic.flac"), np.stack([pcm, pcm], axis=1), SR)
    n = _notes()
    song.extra["events"] = [
        {"sample": int(s), "stem": p, "confidence": 0.9}
        for s, p in zip(n.start.tolist(), n.part, strict=True)
    ]
    return song


@pytest.fixture(scope="module")
def syn():
    return _song(), _notes(), _human()


def _bar_loop(n: core.Notes, song: core.Song) -> core.Notes:
    """corrupt.loop_bar with our bar, from the first bar line at or after the first note."""
    tm = TempoMap(song.tempo_map["anchors"])
    bars = BarGrid(song.tempo_map["time_signatures"])
    b0 = bars.bar_start(tm.beat_exact(int(n.start[0])))
    if tm.grid_sample(b0) < n.start[0]:
        b0 += bars.numerator_at(b0)
    first = tm.grid_sample(b0)
    return corrupt.loop_bar(n, tm.grid_sample(b0 + bars.numerator_at(b0)) - first, first)


def _shuffle_parts(n: core.Notes, seed: int = 0) -> core.Notes:
    """Every note on a random one of the chart's stems (a local corruption for layer_purity)."""
    rng = np.random.default_rng(seed)
    stems = sorted({p for p in n.part if p})
    out = copy.copy(n)
    out.part = [stems[i] for i in rng.integers(0, len(stems), len(n))]
    return out


# ------------------------------------------------------------------------------------ #
# Synthetic tests
# ------------------------------------------------------------------------------------ #


def test_k_weighting_reproduces_bs1770_table():
    # ITU-R BS.1770-4, Tables 1 and 2: the 48 kHz coefficients.
    (b1, a1), (b2, a2) = mu.k_weighting(48000)
    assert b1 == pytest.approx([1.53512485958697, -2.69169618940638, 1.19839281085285], abs=1e-9)
    assert a1 == pytest.approx([1.0, -1.69065929318241, 0.73248077421585], abs=1e-9)
    assert b2 == pytest.approx([1.0, -2.0, 1.0])
    assert a2 == pytest.approx([1.0, -1.99004745483398, 0.99007225036621], abs=1e-9)


def test_level_finds_the_silent_and_loud_sections(syn):
    song, _, _ = syn
    lv = mu.level(song)
    assert mu.level(song) is lv  # computed once per song
    per_section = len(lv.silent) // len(KINDS)
    sil = lv.silent.reshape(len(KINDS), per_section).mean(axis=1)
    loud = lv.loud.reshape(len(KINDS), per_section).mean(axis=1)
    assert sil[6] > 0.85 and sil[[0, 1, 2, 3, 4, 5, 7]].max() < 0.1
    assert loud[[2, 3, 7]].min() > 0.9 and loud[[0, 1, 6]].max() < 0.1


def test_coverage_under_drop_and_into_silence(syn):
    song, n, _ = syn
    base = mu.coverage(n, song)
    assert base["notes_in_silence"] == 0.0
    assert base["coverage_gap_s"] < 1.0
    assert mu.coverage(corrupt.drop(n, 0.5), song)["coverage_gap_s"] > base["coverage_gap_s"]
    moved = mu.coverage(corrupt.into_silence(n, song.mono(), 0.5), song)
    assert moved["notes_in_silence"] > 0.3
    assert moved["coverage_gap_s"] > base["coverage_gap_s"]
    assert mu.coverage(corrupt.drop(n, 1.0), song)["notes_in_silence"] is None


def test_loudness_corr_under_reverse_density_and_loop(syn):
    song, n, _ = syn
    base = mu.loudness(n, song)["loudness_corr"]
    assert base > 0.6
    assert mu.loudness(corrupt.reverse_density(n), song)["loudness_corr"] < base - 0.5
    assert mu.loudness(_bar_loop(n, song), song)["loudness_corr"] < 0.2
    assert len(mu.windows(song)) == 32  # our bars, where the song has a tempo map
    no_map = copy.copy(song)
    no_map.tempo_map, no_map.extra = None, {}
    assert len(mu.windows(no_map)) == 32  # else 2 s windows (one bar here)


def test_loop_rate_under_loop_and_its_guard(syn):
    song, n, human = syn
    base = mu.loops(n, song)["loop_rate"]
    looped = mu.loops(_bar_loop(n, song), song)["loop_rate"]
    assert 0.0 <= base < 0.8 < looped
    # The human chart on its own grid gives the same rate as on ours (same intervals).
    no_map = copy.copy(song)
    no_map.tempo_map, no_map.extra = None, {}
    assert mu.loops(human, no_map)["loop_rate"] == pytest.approx(mu.loops(human, song)["loop_rate"])
    band = (base - 0.1, base + 0.1)
    assert mu.flagged("loop_rate", looped, band) is True
    assert mu.flagged("loop_rate", base, band) is False
    assert mu.flagged("coverage_gap_s", looped, band) is None


def test_ioi_bins_follow_chartgeneval():
    assert mu.snap_ioi_bin(0.5) == "b05"
    assert mu.snap_ioi_bin(0.55) == "b05"  # 10 % from 1/2
    assert mu.snap_ioi_bin(0.585) == "b06"  # nearer 2/3 relatively, as ChartGenEval's argmin
    assert mu.snap_ioi_bin(1.22) == "off"  # 22 % from 1, 19 % from 1.5
    assert mu.snap_ioi_bin(1 / 24) == "short"
    assert mu.snap_ioi_bin(9.0) == "long"
    assert mu.snap_ioi_bin(0.0) == "bad"
    assert mu.repeat_4gram_rate(["start", "a", "a", "a", "a", "a"]) == pytest.approx(1 / 3)
    assert mu.repeat_4gram_rate(["a", "b"]) is None


def test_repeat_consistency_rises_under_a_loop_and_falls_when_thinned(syn):
    song, n, _ = syn
    base = mu.our_grid(n, song)["repeat_consistency"]
    assert 0.5 < base < 1.0
    # The known wrong way (scorecard plan, inventory section 7): a loop raises it.
    looped = _bar_loop(n, song)
    assert mu.our_grid(looped, song)["repeat_consistency"] > base
    assert mu.our_grid(corrupt.drop(n, 0.5), song)["repeat_consistency"] < base
    # ... so it is flagged by its guard where the loop shows in loop_rate.
    assert mu.GUARDS["repeat_consistency"]["partner"] == "loop_rate"
    lr = mu.loops(looped, song)["loop_rate"]
    assert mu.flagged("repeat_consistency", lr, (0.3, 0.7)) is True


def test_grid_beats_snap_a_human_chart_with_a_constant_offset(syn):
    song, n, human = syn
    assert mu.grid_offset(human.start.tolist(), song) == int(0.014 * SR)
    # Its 14 ms offset taken out, every human note lands on its grid position on ours.
    assert mu.grid_beats(human, song) == [b - 1 for b in human.beat]
    # Ours keep their own beats, whatever their measured times.
    assert mu.grid_beats(n, song) == n.beat


def test_close_repeat_agreement_under_drop(syn):
    song, n, human = syn
    base = mu.repeat_agreement(n, human, song)["close_repeat_agreement"]
    assert base > 0.9
    assert mu.repeat_agreement(corrupt.drop(n, 0.5), human, song)["close_repeat_agreement"] < (
        base - 0.2
    )


def test_pacing_downbeats_and_layers(syn):
    song, n, _ = syn
    base = mu.our_grid(n, song)
    assert base["pacing_corr"] > 0.9
    rev = mu.our_grid(corrupt.reverse_density(n), song)["pacing_corr"]
    assert rev < base["pacing_corr"] - 0.5
    assert base["downbeat_coverage"] == pytest.approx(28 / 32)  # the silent bars have none
    assert mu.our_grid(corrupt.drop(n, 0.5), song)["downbeat_coverage"] < base["downbeat_coverage"]
    assert base["layer_purity"] == 1.0
    assert mu.our_grid(_shuffle_parts(n), song)["layer_purity"] < 0.6
    # Human charts have no stems: no layer purity.
    assert mu.our_grid(_human(), song)["layer_purity"] is None


def test_supported_notes_under_double_and_into_silence(syn):
    song, n, human = syn
    assert mu.supported(n, song) == {"supported_notes": 1.0, "supported_notes_share": 1.0}
    doubled = mu.supported(corrupt.double(n), song)
    assert doubled["supported_notes"] == 0.0 and doubled["supported_notes_share"] == 0.5
    moved = mu.supported(corrupt.into_silence(n, song.mono(), 0.5), song)
    assert moved["supported_notes"] == 0.0
    assert mu.supported(human, song)["supported_notes"] is None


def test_subset_consistency_under_swap_tiers(syn):
    song, n, _ = syn
    hard = corrupt.drop(n, 0.3, seed=1)
    normal = corrupt.drop(hard, 0.3, seed=2)
    easy = corrupt.drop(normal, 0.3, seed=3)
    tiers = {"easy": easy, "normal": normal, "hard": hard, "expert": n}
    assert mu.subset(tiers, [], song) == {
        "subset_consistency": 1.0,
        "subset_consistency_share": 1.0,
    }
    bad = mu.subset(corrupt.swap_tiers(tiers), [], song)
    assert bad["subset_consistency"] == 0.0 and bad["subset_consistency_share"] < 0.5


def test_registry_entries():
    keys = {k: v for k, v in core.KEYS.items() if v.family == mu.FAMILY}
    plan = {
        "coverage_gap_s": ("down", "I"),
        "notes_in_silence": ("down", "I"),
        "loudness_corr": ("up", "I"),
        "repeat_consistency": ("up", "S"),
        "loop_rate": ("band", "B"),
        "close_repeat_agreement": ("up", "H"),
        "pacing_corr": ("up", "S"),
        "downbeat_coverage": ("band", "S"),
        "layer_purity": ("info", "I"),
        "subset_consistency": ("check", "I"),
        "supported_notes": ("check", "I"),
    }
    for k, (d, ref) in plan.items():
        assert (keys[k].direction, keys[k].ref) == (d, ref), k
    assert {k for k, v in keys.items() if v.headline} == {"coverage_gap_s", "notes_in_silence"}
    for m in core.REGISTRY.values():
        if m.family == mu.FAMILY:
            assert m.corruption, m.name
    assert set(mu.GUARDS) <= set(keys)


# ------------------------------------------------------------------------------------ #
# Real songs (skipped without the data)
# ------------------------------------------------------------------------------------ #

DATA = Path("shared/datasets")
WORK = Path("shared/cache/track_h/work_sm")


def _read(path: Path, tries: int = 5):
    import time

    from m2m.jsonio import read_json

    for k in range(tries):
        try:
            return read_json(path)
        except (json.JSONDecodeError, ValueError):
            if k == tries - 1:
                raise
            time.sleep(1.0)


def _real_songs(n_songs: int = 3):
    """Up to n StepMania train songs with our chart: (song, whole-song tiers, humans)."""
    if not (WORK / "runs.jsonl").exists() or not (DATA / "tier_h_sm" / "index.json").exists():
        pytest.skip("track H's StepMania set and charts are absent")
    set_dir = DATA / "tier_h_sm"
    index = {i["id"]: i for i in _read(set_dir / "index.json")["items"]}
    work = {}
    for line in (WORK / "runs.jsonl").read_text().splitlines():
        r = json.loads(line)
        # Train songs only: the held-out songs' runs are cached too, and no test reads them.
        if r.get("ok") and r["item"] in index and index[r["item"]]["split"] == "train":
            work[r["item"]] = Path(r["work"])
    out = []
    for item in sorted(work):
        p = work[item] / "chart.json"
        if not p.exists():
            continue
        doc = _read(p)
        song = core.song(set_dir, index[item], doc)
        song.extra["chart_doc"] = doc
        out.append((song, core.whole_song(doc), core.humans(_read(set_dir / index[item]["human"]))))
        if len(out) == n_songs:
            break
    if not out:
        pytest.skip("no StepMania song has our chart yet")
    return out


@pytest.fixture(scope="module")
def real():
    return _real_songs()


def _means(real, fn, key, damage=None):
    """Mean over (song, tier) of a chart key, on our tiers as they are and as damaged."""
    before, after = [], []
    for song, tiers, _ in real:
        for n in tiers.values():
            if len(n) < 8:
                continue
            b, a = fn(n, song)[key], fn(damage(n, song), song)[key]
            if b is not None and a is not None:
                before.append(b)
                after.append(a)
    assert before, key
    return float(np.mean(before)), float(np.mean(after))


def test_real_coverage_gap(real):
    b, a = _means(real, mu.coverage, "coverage_gap_s", lambda n, s: corrupt.drop(n, 0.5))
    assert a > b
    b, a = _means(
        real, mu.coverage, "coverage_gap_s", lambda n, s: corrupt.into_silence(n, s.mono())
    )
    assert a > b


def test_real_loudness_corr(real):
    b, a = _means(real, mu.loudness, "loudness_corr", lambda n, s: corrupt.reverse_density(n))
    assert a < b
    b, a = _means(real, mu.loudness, "loudness_corr", _bar_loop)
    assert a < b


def test_real_loop_rate_and_repeat_consistency(real):
    b, a = _means(real, mu.loops, "loop_rate", _bar_loop)
    assert a > b + 0.3
    # Our tiers sit under the human charts' rates; a loop lands above most of them.
    human = [mu.loops(h, s)["loop_rate"] for s, _, hs in real for h in hs]
    human = [x for x in human if x is not None]
    assert b < np.median(human) < a
    b, a = _means(real, mu.our_grid, "pacing_corr", _bar_loop)
    assert a < b


def test_real_repeat_consistency_and_agreement(real):
    b, a = _means(real, mu.our_grid, "downbeat_coverage", lambda n, s: corrupt.drop(n, 0.5))
    assert a < b
    vals = []
    for song, tiers, humans in real:
        for h in humans:
            if h.tier in tiers:
                base = mu.repeat_agreement(tiers[h.tier], h, song)["close_repeat_agreement"]
                bad = mu.repeat_agreement(corrupt.drop(tiers[h.tier], 0.5), h, song)
                if base is not None and bad["close_repeat_agreement"] is not None:
                    vals.append((base, bad["close_repeat_agreement"]))
    if not vals:
        pytest.skip("no repeat cluster in these songs' analysis")
    assert np.mean([x for _, x in vals]) < np.mean([b for b, _ in vals])


def test_real_supported_and_subset(real):
    song, tiers, _ = real[0]
    for n in tiers.values():
        if len(n):
            assert mu.supported(n, song)["supported_notes_share"] is not None
            assert mu.supported(corrupt.double(n), song)["supported_notes_share"] < 0.75
    if {"easy", "expert"} <= set(tiers):
        assert mu.subset(corrupt.swap_tiers(tiers), [], song)["subset_consistency"] == 0.0


def test_real_notes_in_silence():
    """On a Clone Hero song whose excerpt holds near-silent audio (6 % of it), with a human
    chart: moving half its notes into the quietest frames puts some into silence."""
    set_dir = DATA / "tier_h_ch"
    if not (set_dir / "index.json").exists():
        pytest.skip("track H's Clone Hero set is absent")
    items = {i["id"]: i for i in _read(set_dir / "index.json")["items"]}
    if "d7acedeb194d" not in items:
        pytest.skip("the Clone Hero song with silence is absent")
    it = items["d7acedeb194d"]
    song = core.song(set_dir, it)
    human = max(core.humans(_read(set_dir / it["human"])), key=len)
    assert mu.coverage(human, song)["notes_in_silence"] == 0.0
    moved = mu.coverage(corrupt.into_silence(human, song.mono(), 0.5), song)
    assert moved["notes_in_silence"] > 0.0


def test_guard_rule_matches_the_band_edge():
    band = core.band([0.5, 0.6, 0.7, 0.8, 0.9, 0.95])
    assert mu.flagged("repeat_consistency", band[1] + 0.01, band) is True
    assert mu.flagged("repeat_consistency", band[1], band) is False
    assert mu.flagged("repeat_consistency", None, band) is None
