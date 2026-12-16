"""Track T: the tempo-map fitting steps in m2m.tempofit, on synthetic beats and clicks."""

from fractions import Fraction

import numpy as np
import pytest

from m2m import tempofit
from m2m.backends.tempo_beat_this import env_python, subframe_peaks
from m2m.backends.tempo_dsp_comb import dp_beats
from m2m.timebase import TempoMap

SR = 44100


def click_track(bpm: str, n_beats: int, lead_s: float = 0.5, accent_every: int = 4, sr=SR):
    """Clicks whose first sample is the beat time; accented clicks are louder and higher."""
    period = 60 * Fraction(sr) / Fraction(bpm)
    s0 = round(Fraction(str(lead_s)) * sr)
    times = [s0 + round(k * period) for k in range(n_beats)]
    n = times[-1] + sr
    x = np.zeros(n)
    m = int(0.03 * sr)
    t = np.arange(m) / sr
    for k, s in enumerate(times):
        acc = k % accent_every == 0
        f, a = (2000.0, 1.0) if acc else (1500.0, 0.6)
        x[s : s + m] += a * np.sin(2 * np.pi * f * t) * np.exp(-t / 0.006)
    return x, np.array(times, dtype=float), period


def test_index_beats_tolerates_missed_and_extra_beats():
    period = 22050.0
    t = 1000 + period * np.arange(40)
    t = np.delete(t, [7, 20, 21])  # missed beats
    t = np.sort(np.append(t, [t[10] + 0.3 * period]))  # an extra beat
    idx, keep = tempofit.index_beats(t)
    k = idx[keep]
    assert np.all(np.diff(k) > 0)
    assert np.allclose(t[keep], 1000 + period * k)
    assert keep.sum() == len(t) - 1


def trap_like_beats(k_end=140, seed=0, sr=SR):
    """Detector beats at 145 BPM as Beat This! gave them on tier_a_struct trap: a hi-hat
    roll read as two beats (0.12 beat early, 0.08 late), then a stretch where the detector
    follows every other beat and misses one of those."""
    period = 60 * sr / 145
    beat = lambda k: 1000 + k * period  # noqa: E731
    det = [beat(k) for k in range(55)]
    for k in range(55, 60):
        det += [beat(k - 0.12), beat(k + 0.08)]
    det += [beat(60)] + [beat(k) for k in range(64, 100, 2)] + [beat(k) for k in range(100, k_end)]
    rng = np.random.default_rng(seed)
    return np.array(det) + rng.normal(0, 0.002 * sr, len(det)), period


def test_index_beats_counts_through_double_detections_and_half_time():
    det, period = trap_like_beats()
    idx, keep = tempofit.index_beats(det)
    k = idx[keep]
    true_k = np.rint((det[keep] - 1000) / period).astype(int)
    assert np.array_equal(k - k[0], true_k - true_k[0])
    assert keep.sum() == len(det) - 5  # one beat of each pair
    late = np.abs((det[keep] - 1000) / period - true_k) < 0.1
    assert late.all()  # of each pair, the beat nearer the grid


def test_fit_segments_splits_only_at_a_real_tempo_change():
    rng = np.random.default_rng(0)
    p = dict(tempofit.FIT_DEFAULTS)
    k = np.arange(120)
    p1, p2 = 60 * SR / 120, 60 * SR / 132
    t = np.where(k < 56, 5000 + k * p1, 5000 + 56 * p1 + (k - 56) * p2)
    jitter = rng.normal(0, 0.006 * SR, len(k))
    fit = tempofit.fit_segments(k, t + jitter, SR, p)
    assert fit.knots and abs(fit.knots[0] - 56) <= 2
    const = 5000 + k * p1 + jitter
    assert tempofit.fit_segments(k, const, SR, p).knots == []


def _slip_case(seg_bpm=None, seg=(150, 178), shift_at=None, seed=3, n=240):
    """Beats at 145 BPM with 8 ms jitter. seg_bpm: a real tempo over beats seg[0]..seg[1]
    (or to the end when seg[1] is None); shift_at: indices from this beat on are one too
    high (the indexing inserted a beat)."""
    rng = np.random.default_rng(seed)
    p0 = 60 * SR / 145
    k = np.arange(n)
    per = np.full(n - 1, p0)
    if seg_bpm is not None:
        a, b = seg[0], n - 1 if seg[1] is None else seg[1]
        per[a:b] = 60 * SR / seg_bpm
    t = 5000 + np.concatenate([[0.0], np.cumsum(per)]) + rng.normal(0, 0.008 * SR, n)
    if shift_at is not None:
        k = np.where(k >= shift_at, k + 1, k)
    return k, t


def test_an_index_slip_is_repaired_not_taken_for_a_tempo_change():
    p = dict(tempofit.FIT_DEFAULTS)
    k, t = _slip_case(shift_at=160)
    fit = tempofit.fit_segments(k, t, SR, p)
    assert len(fit.segments) > 1  # the segmentation alone takes it for a tempo change
    k2, t2, fit2, log = tempofit.repair_slips(k, t, fit, SR, p)
    assert len(fit2.segments) == 1 and len(log) == 1
    assert log[0]["shift"] == -1 and abs(log[0]["beat"] - 161) <= 1
    assert abs(60 * SR / fit2.segments[0].period - 145) < 0.05


@pytest.mark.parametrize(
    "seg_bpm, seg",
    [
        (139.0, (150, 174)),  # slower for 6 bars, back to 145: about one beat fewer
        (151.0, (216, None)),  # faster for the last 24 beats: about one beat more
        (132.0, (150, 190)),  # a larger change, back to 145
    ],
)
def test_a_real_tempo_change_is_not_taken_for_a_slip(seg_bpm, seg):
    p = dict(tempofit.FIT_DEFAULTS)
    k, t = _slip_case(seg_bpm=seg_bpm, seg=seg)
    fit = tempofit.fit_segments(k, t, SR, p)
    assert len(fit.segments) > 1
    _, _, fit2, log = tempofit.repair_slips(k, t, fit, SR, p)
    assert log == [] and len(fit2.segments) == len(fit.segments)


def test_trap_like_detector_beats_give_one_constant_tempo():
    det, period = trap_like_beats(k_end=200)
    x, times, _ = click_track("145", 200, lead_s=1000 / SR)
    env = tempofit.flux_envelope(x, SR)
    loud = tempofit.loudness_db(x, SR)
    p = {**tempofit.FIT_DEFAULTS, "accent_weight": 1.5, "accent_margin_db": 3.0}
    diag, tm = tempofit.fit_tempo_map(det, SR, len(x), env, p, loud=loud)
    assert len(diag["segments"]) == 1 and diag["segments"][0]["exact_bpm"] == "145"
    assert tm["warnings"] == []


def _fit_clicks(bpm: str, n_beats=64, lead_s=0.5, **overrides):
    x, times, period = click_track(bpm, n_beats, lead_s=lead_s)
    rng = np.random.default_rng(1)
    # detector beats: 20 ms frames, a constant 12 ms lag, one spurious beat before the music
    beats = np.round((times + 0.012 * SR) / (0.02 * SR)) * (0.02 * SR)
    beats = np.concatenate([[times[0] - period], beats]) + rng.normal(0, 30, len(beats) + 1)
    beats = beats[beats >= 0]
    env = tempofit.flux_envelope(x, SR)
    loud = tempofit.loudness_db(x, SR)
    p = {**tempofit.FIT_DEFAULTS, "accent_weight": 1.5, "accent_margin_db": 3.0, **overrides}
    diag, tm = tempofit.fit_tempo_map(beats, SR, len(x), env, p, loud=loud)
    return diag, tm, times, period


def test_refined_map_lands_on_the_clicks_with_a_constant_envelope_bias():
    diag, tm, times, period = _fit_clicks("128.37")
    T = TempoMap(tm["anchors"])
    assert tm["kind"] == "piecewise_constant"
    assert diag["segments"][0]["exact_bpm"] is None  # 128 and 128.5 are rejected
    errs = np.array([T.grid_sample(Fraction(k)) - s for k, s in enumerate(times)]) / SR * 1000
    assert abs(float(np.median(errs)) - (-4.0)) < 1.0  # the spectral-flux peak bias
    assert float(np.ptp(errs)) < 0.2  # no drift: the period is right to the sample
    assert abs(float(T.segment_bpm(0, SR)) - 128.37) < 0.001


def test_simple_bpm_is_preferred_and_derived_bpm_is_exact():
    diag, tm, times, period = _fit_clicks("120")
    assert diag["segments"][0]["exact_bpm"] == "120"
    T = TempoMap(tm["anchors"])
    assert T.segment_bpm(0, SR) == 120
    assert tm["anchors"][0]["beat"] == [0, 0, 1]


def test_downbeat_from_the_accent_and_beat0_on_the_first_click():
    diag, tm, times, period = _fit_clicks("150")
    T = TempoMap(tm["anchors"])
    assert tm["time_signatures"][0]["numerator"] == 4
    assert abs(T.grid_sample(Fraction(0)) - times[0]) < 0.006 * SR  # beat 0 = first click


def test_music_starting_at_sample_zero_keeps_its_first_downbeat():
    # the envelope sees the first click about 4 ms before sample 0: it must still be beat 0
    diag, tm, times, period = _fit_clicks("120", lead_s=0.0)
    T = TempoMap(tm["anchors"])
    assert times[0] == 0
    assert abs(T.grid_sample(Fraction(0)) - times[0]) < 0.006 * SR


def test_same_bpm_neighbours_merge_but_a_phase_jump_stays():
    P = 60 * SR / 120
    m = int(0.03 * SR)
    click = np.sin(2 * np.pi * 1500.0 * np.arange(m) / SR) * np.exp(-np.arange(m) / SR / 0.006)
    for jump, merged in ((0.0, True), (0.25 * P, False)):
        times = [int(round(0.5 * SR + k * P + (jump if k >= 40 else 0.0))) for k in range(80)]
        x = np.zeros(times[-1] + SR)
        for t in times:
            x[t : t + m] += click
        env = tempofit.flux_envelope(x, SR)
        a = tempofit.Segment(0, 39, 19.5, times[0] + 19.5 * P, P, None, Fraction(120))
        b = tempofit.Segment(40, 79, 59.5, times[40] + 19.5 * P, P, None, Fraction(120))
        segs, log = tempofit.merge_snapped([a, b], env, SR, dict(tempofit.FIT_DEFAULTS))
        assert (len(segs) == 1) == merged, (jump, log)


def test_without_refinement_the_fit_follows_the_detector():
    diag, tm, times, period = _fit_clicks("120", refine=False, snap_bpm=False)
    T = TempoMap(tm["anchors"])
    err = (T.grid_sample(Fraction(10)) - times[10]) / SR * 1000
    assert 0 < err < 25  # the detector's lag and frame quantisation stay in the map


def test_subframe_peaks_interpolate_between_frames():
    fps = 50.0
    true_s = np.array([1.013, 1.513, 2.007])
    f = np.arange(200)
    logits = np.full(200, -5.0)
    for ts in true_s:
        logits = np.maximum(logits, 6.0 - 40.0 * (f / fps - ts) ** 2 * fps)
    est = subframe_peaks(logits, fps)
    assert len(est) == 3
    assert np.max(np.abs(est - true_s)) < 0.004


def test_dp_beats_follow_a_pulse_train():
    o = np.zeros(3000)
    o[50::50] = 1.0
    beats = dp_beats(o, 50.0, 100.0)
    assert np.all(np.isin(beats[1:-1], np.arange(50, 3000, 50)))


@pytest.mark.skipif(not env_python().exists(), reason="shared/envs/beat_this not installed")
def test_beat_this_backend_end_to_end(tmp_path):
    from m2m import audio as audio_io
    from m2m.stages import StageInputs, make_backend

    x, times, period = click_track("150", 48)
    path = tmp_path / "clicks.flac"
    audio_io.write_flac16(path, np.stack([x, x], axis=1) * 0.5, SR)
    au = audio_io.load(path)
    b = make_backend("tempo", "beat_this")
    raw, tm = b.estimate(StageInputs(audio=au, audio_meta={}, work_dir=tmp_path), tmp_path)
    T = TempoMap(tm["anchors"])
    assert T.segment_bpm(0, SR) == 150
    assert abs(T.grid_sample(Fraction(0)) - times[0]) < 0.006 * SR
    assert raw["fit"]["meter"]["beats_per_bar"] == 4


def _click_inputs(tmp_path, bpm: str, n_beats: int = 48):
    from m2m import audio as audio_io
    from m2m.stages import StageInputs

    x, times, period = click_track(bpm, n_beats)
    path = tmp_path / "clicks.flac"
    audio_io.write_flac16(path, np.stack([x, x], axis=1) * 0.5, SR)
    au = audio_io.load(path)
    return StageInputs(audio=au, audio_meta={}, work_dir=tmp_path), times


def test_override_bpm_only_finds_phase_and_downbeat(tmp_path):
    from m2m.stages import make_backend

    inp, times = _click_inputs(tmp_path, "128")
    _info, tm = make_backend("tempo", "override", {"bpm": "128"}).estimate(inp, tmp_path)
    T = TempoMap(tm["anchors"])
    assert T.segment_bpm(0, SR) == 128
    assert abs(T.grid_sample(Fraction(0)) - times[0]) <= 0.001 * SR  # bias removed


def test_override_offset_only_finds_the_period(tmp_path):
    from m2m.stages import make_backend

    inp, times = _click_inputs(tmp_path, "120")
    params = {"offset_sample": int(times[0])}
    _info, tm = make_backend("tempo", "override", params).estimate(inp, tmp_path)
    T = TempoMap(tm["anchors"])
    assert tm["anchors"][0]["sample"] == int(times[0])
    assert T.segment_bpm(0, SR) == 120


def test_dsp_comb_on_clicks(tmp_path):
    from m2m.stages import make_backend

    inp, times = _click_inputs(tmp_path, "93.5")
    raw, tm = make_backend("tempo", "dsp_comb").estimate(inp, tmp_path)
    T = TempoMap(tm["anchors"])
    assert raw["fit"]["segments"][0]["exact_bpm"] == "187/2"
    assert abs(T.grid_sample(Fraction(0)) - times[0] + 0.004 * SR) < 0.001 * SR


def test_envelope_drift_tells_a_followed_map_from_one_the_music_leaves():
    x, times, period = click_track("120", 64)
    env = tempofit.flux_envelope(x, SR)
    p = dict(tempofit.FIT_DEFAULTS)
    P = float(period)
    on = tempofit.Segment(0, 63, 31.5, float(times[0]) + 31.5 * P, P)
    d_on, _ = tempofit.envelope_drift_ms([on], env, SR, 0, 63, p)
    assert d_on <= 1.5
    # a map at 120.5 BPM centred on the song: the clicks drift +-16 ms against it
    off = tempofit.Segment(0, 63, 31.5, float(times[0]) + 31.5 * P, 60 * SR / 120.5)
    d_off, shifts = tempofit.envelope_drift_ms([off], env, SR, 0, 63, p)
    assert d_off > p["max_drift_ms"], shifts


def test_backbeat_accents_do_not_vote_for_bar_lines():
    bar_accent = np.tile([1.0, 0.0, 0.0, 0.0], 8)
    backbeat = np.tile([0.0, 1.0, 0.0, 1.0], 8)
    assert np.array_equal(tempofit.cancel_backbeat(bar_accent)[2:-2], bar_accent[2:-2])
    assert np.all(tempofit.cancel_backbeat(backbeat)[2:-2] == 0.0)


def _madmom_in_env() -> bool:
    import subprocess

    py = env_python()
    if not py.exists():
        return False
    r = subprocess.run([str(py), "-I", "-c", "import madmom"], capture_output=True, check=False)
    return r.returncode == 0


@pytest.mark.skipif(not _madmom_in_env(), reason="madmom not installed in shared/envs/beat_this")
def test_beat_this_dbn_backend_end_to_end(tmp_path):
    from m2m.stages import make_backend

    inp, times = _click_inputs(tmp_path, "120")
    raw, tm = make_backend("tempo", "beat_this_dbn").estimate(inp, tmp_path)
    T = TempoMap(tm["anchors"])
    assert raw["tracker"]["peaks"] == "dbn" and raw["tracker"]["downbeats"] == "dbn"
    assert raw["tracker"]["madmom"]["commit"]
    assert T.segment_bpm(0, SR) == 120
    assert abs(T.grid_sample(Fraction(0)) - times[0]) < 0.006 * SR
    assert raw["fit"]["meter"]["beats_per_bar"] == 4


def test_bar_line_lookup_marks_beats_near_a_bar_line():
    from m2m.backends.tempo_beat_this import bar_line_lookup

    f = bar_line_lookup(np.array([1.0, 3.0]), SR)
    t = np.array([0.5, 0.98, 1.05, 2.0, 3.02]) * SR
    assert f(t).tolist() == [0.0, 1.0, 0.0, 0.0, 1.0]


# ------------------------------------------------------------------------------------ #
# Beat level (track O): step 4b
# ------------------------------------------------------------------------------------ #


def test_double_segments_keeps_every_measured_beat_and_halves_the_period():
    s = tempofit.Segment(0, 63, 31.5, 1000.0 + 31.5 * 35280.0, 35280.0, 1.0, Fraction(75))
    (d,) = tempofit.double_segments([s])
    assert (d.k0, d.k1, d.bpm_exact) == (0, 126, Fraction(150))
    k = np.arange(64)
    assert np.allclose(d.time(2 * k), s.time(k))
    assert np.allclose(d.time(2 * k + 1), s.time(k + 0.5))
    assert tempofit.segments_bpm([s], SR) == pytest.approx(75.0)


def _level_fit(level):
    x, times, period = click_track("75", 40, lead_s=0.5)
    beats = times + np.random.default_rng(2).normal(0, 30, len(times))
    env = tempofit.flux_envelope(x, SR)
    loud = tempofit.loudness_db(x, SR)
    p = {**tempofit.FIT_DEFAULTS, "accent_weight": 1.5, "accent_margin_db": 3.0}
    diag, tm = tempofit.fit_tempo_map(beats, SR, len(x), env, p, loud=loud, level=level)
    return diag, tm, times


def test_a_doubled_level_keeps_the_measured_beats_and_votes_the_bar_again():
    diag0, tm0, times = _level_fit(lambda segs: (1, {"factor": 1}))
    diag2, tm2, _ = _level_fit(lambda segs: (2, {"factor": 2}))
    T0, T2 = TempoMap(tm0["anchors"]), TempoMap(tm2["anchors"])
    assert T0.segment_bpm(0, SR) == 75 and T2.segment_bpm(0, SR) == 150
    assert tm2["warnings"][0].startswith("beat level: twice the tracker's 75 BPM")
    assert diag2["level"] == {"factor": 2}
    # beat 0 on the first click at both levels, every click a beat of the doubled map
    assert T2.grid_sample(Fraction(0)) == T0.grid_sample(Fraction(0))
    for b in range(30):
        assert abs(T2.grid_sample(Fraction(2 * b)) - T0.grid_sample(Fraction(b))) <= 1
    # the accent every 4 clicks is every 8 beats of the doubled map: still 4/4, on its bar lines
    assert tm2["time_signatures"][0]["numerator"] == 4
    assert abs(T2.grid_sample(Fraction(8)) - times[4]) < 0.006 * SR


def _level_audio(hats_per_beat: int, bpm: float = 75.0, n_beats: int = 40, sr=SR):
    """Kick on every beat, a hi-hat (high-passed noise burst) `hats_per_beat` times a beat."""
    period = 60.0 * sr / bpm
    x = np.zeros(int((n_beats + 1) * period))
    m = int(0.03 * sr)
    t = np.arange(m) / sr
    kick = np.sin(2 * np.pi * 60.0 * t) * np.exp(-t / 0.02)
    noise = np.diff(np.random.default_rng(3).normal(0, 1, m + 1)) * np.exp(-t / 0.004)
    for k in range(n_beats):
        s = int(round(0.5 * sr + k * period))
        x[s : s + m] += kick
        for j in range(hats_per_beat):
            h = int(round(s + j * period / hats_per_beat))
            x[h : h + m] += 0.3 * noise
    seg = tempofit.Segment(0, n_beats - 1, 0.0, 0.5 * sr, period)
    return x, seg


@pytest.mark.parametrize(
    ("hats", "half_logit", "bpm", "doubled"),
    [
        (4, -5.0, 75.0, True),  # trap read at half: hats on the slow 16ths, the tracker hesitates
        (1, -5.0, 75.0, False),  # hats on the beat only: a slow song
        (4, -11.0, 75.0, False),  # the tracker is sure the half-beats are not beats
        (4, -5.0, 100.0, False),  # not slow
    ],
)
def test_level_decision_needs_slow_tempo_hats_and_the_tracker(hats, half_logit, bpm, doubled):
    x, seg = _level_audio(hats, bpm)
    fps = 50.0
    logits = np.full(int(len(x) / SR * fps) + 1, -12.0)
    beat_frames = np.round((seg.tc + np.arange(40) * seg.period) / SR * fps).astype(int)
    half_frames = np.round((seg.tc + (np.arange(40) + 0.5) * seg.period) / SR * fps).astype(int)
    logits[beat_frames[beat_frames < len(logits)]] = 8.0
    logits[half_frames[half_frames < len(logits)]] = half_logit
    env = tempofit.flux_envelope(x, SR)
    hat = tempofit.flux_envelope(x, SR, band_hz=(6000.0, 16000.0))
    p = dict(tempofit.LEVEL_DEFAULTS)
    ev = tempofit.level_evidence([seg], SR, len(x), logits, fps, env, hat, p)
    assert ev["half_logit"] == pytest.approx(half_logit)
    assert ev["tracker_bpm"] == pytest.approx(bpm)
    assert (tempofit.level_decision(ev, p) == 2) == doubled
    assert tempofit.level_decision(ev, {**p, "level_rule": "off"}) == 1
    with pytest.raises(ValueError, match="level_rule"):
        tempofit.level_decision(ev, {**p, "level_rule": "always"})
