"""Track S: energy flags, HPSS alignment, timing sources, resampling, E-GMD helpers."""

import struct

import numpy as np

from m2m import dsp, egmd, separation
from m2m.backends.stems_hpss import hpss_channel
from m2m.timing_source import BANDS_HZ, DEFAULTS, BiasTable, EnvelopeBank, band_bins, refine

SR = 44100


def clicks(n: int, at: list[int], freq: float = 1500.0) -> np.ndarray:
    x = np.zeros(n)
    t = np.arange(int(0.03 * SR)) / SR
    burst = np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.006)
    for s in at:
        x[s : s + len(burst)] += burst[: n - s]
    return x


def test_energy_flags_catch_silence_and_bleed():
    rng = np.random.default_rng(0)
    mix = rng.standard_normal(SR * 4) * 0.1
    real = separation.stem_energy(mix * 0.5, mix, SR)
    assert real["energy"] and real["weak_reasons"] == []
    silent = separation.stem_energy(np.zeros_like(mix), mix, SR)
    assert not silent["energy"] and silent["rms_dbfs"] == -200.0
    bleed = separation.stem_energy(mix * 10 ** (-35 / 20), mix, SR)  # far above -60 dBFS
    assert bleed["rms_dbfs"] > separation.STEM_ENERGY_FLOOR_DBFS
    assert not bleed["energy"] and bleed["active_fraction"] == 0.0


def test_stem_flags_keep_quiet_drums_in_a_bass_heavy_mix():
    from m2m import stem_flags

    rng = np.random.default_rng(0)
    n = SR * 4
    t = np.arange(n) / SR
    sub = 0.5 * np.sin(2 * np.pi * 50 * t)  # an 808-like bass, far louder than the hats
    hats = np.diff(rng.standard_normal(n + 1)) * (np.arange(n) % (SR // 4) < 800) * 0.042
    bed = np.diff(rng.standard_normal(n + 1)) * 0.016  # other treble content (vocals, synths)
    mix = sub + hats + bed
    old = separation.stem_energy(hats, mix, SR)
    new = stem_flags.stem_energy(hats, mix, SR)
    assert old["rel_db"] < -24 and not old["energy"]  # the full-band rule drops them
    assert new["energy"] and new["best_band_rel_db"] > -6, new
    for x, ok in ((mix * 0.5, True), (np.zeros(n), False), (mix * 10 ** (-35 / 20), False)):
        r = stem_flags.stem_energy(x, mix, SR)
        assert r["energy"] is ok, r
    bleed = stem_flags.stem_energy(mix * 10 ** (-35 / 20), mix, SR)
    assert bleed["rms_dbfs"] > stem_flags.STEM_ENERGY_FLOOR_DBFS and bleed["active_fraction"] == 0


def test_input_gain_is_capped_by_peak():
    loud = {"integrated_lufs": -7.0}
    assert separation.input_gain_db(loud, 1.0, -14.0) == -7.0
    quiet = {"integrated_lufs": -30.0}
    assert abs(separation.input_gain_db(quiet, 0.5, -14.0) - (-1.0 - 20 * np.log10(0.5))) < 1e-9
    assert separation.input_gain_db(loud, 1.0, None) == 0.0


def test_resampling_keeps_attacks_in_place():
    x = clicks(SR, [11025, 22050])
    y = separation.resample(x, SR, 48000)
    back = separation.resample(y, 48000, SR, n_out=len(x))
    assert len(back) == len(x)
    for s in (11025, 22050):
        env_x = np.abs(x[s - 200 : s + 200])
        env_b = np.abs(back[s - 200 : s + 200])
        assert abs(int(np.argmax(env_b)) - int(np.argmax(env_x))) <= 1


def test_hpss_reconstructs_and_is_aligned():
    rng = np.random.default_rng(1)
    n = SR * 2
    t = np.arange(n) / SR
    tone = 0.2 * np.sin(2 * np.pi * 220 * t)
    hits = clicks(n, [5000, 30000, 60000], freq=4000) + 0.05 * rng.standard_normal(n) * (
        np.arange(n) % 22050 < 300
    )
    x = tone + hits
    harm, perc = hpss_channel(x, 2048, 512, 31, 31, 2.0, 1.0)
    assert len(harm) == len(perc) == n
    assert np.max(np.abs(harm + perc - x)) < 1e-6  # soft masks sum to one (float32 masks)
    # The percussive part peaks at the clicks, the harmonic part holds the tone.
    assert np.sum(perc[4900:6400] ** 2) > 5 * np.sum(harm[4900:6400] ** 2) * 0.1
    assert np.sum(harm[40000:50000] ** 2) > 10 * np.sum(perc[40000:50000] ** 2)


def test_envelope_bank_matches_spectral_flux():
    x = clicks(SR, [4000, 20000, 33000]) + 0.01 * np.random.default_rng(2).standard_normal(SR)
    bank = EnvelopeBank(x, SR, DEFAULTS)
    hop = bank.hop
    ref = dsp.spectral_flux(x, 512, hop)
    np.testing.assert_allclose(bank.envelope(None).values, ref.values, rtol=1e-4, atol=1e-3)
    band = BANDS_HZ["snare"]
    lo, hi = band_bins(band, 512, SR)
    ref_b = dsp.spectral_flux(x, 512, hop, band=(lo, hi))
    np.testing.assert_allclose(bank.envelope(band).values, ref_b.values, rtol=1e-4, atol=1e-3)


def test_refine_sources_and_hybrid_agreement():
    n = SR
    at = 22050
    stem = clicks(n, [at])
    mix = stem + 0.3 * clicks(n, [at + 3000], freq=900)  # another sound 68 ms later
    cfg = dict(DEFAULTS)
    mix_bank, stem_bank = EnvelopeBank(mix, SR, cfg), EnvelopeBank(stem, SR, cfg)
    zero = BiasTable()
    s = refine(at + 300, "drums", "onset", "stem", mix_bank, {"drums": stem_bank}, zero, cfg)
    m = refine(
        at + 300, "drums", "onset", "mixture_full", mix_bank, {"drums": stem_bank}, zero, cfg
    )
    assert s.source == "stem" and m.source == "mixture_full"
    assert abs(s.sample - m.sample) <= 2  # the same peak in both signals
    h = refine(at + 300, "drums", "onset", "hybrid", mix_bank, {"drums": stem_bank}, zero, cfg)
    assert (
        h.source == "mixture" and h.agreement_ms is not None and h.agreement_ms <= cfg["agree_ms"]
    )
    # A bias of +2 ms (peak late) moves the result 2 ms earlier.
    late = BiasTable({"stem": {"*": 2.0}})
    s2 = refine(at + 300, "drums", "onset", "stem", mix_bank, {"drums": stem_bank}, late, cfg)
    assert abs((s.sample - s2.sample) - round(2.0 * SR / 1000)) <= 1
    # No stem: stem sources fall back to the mixture, as the lattice does.
    f = refine(at + 300, "bass", "note", "stem", mix_bank, {"drums": stem_bank}, zero, cfg)
    assert f.source == "mixture_full"


def _midi_bytes(tpb: int, us_per_beat: int, notes: list[tuple[int, int, int]]) -> bytes:
    def varlen(v: int) -> bytes:
        out = [v & 0x7F]
        v >>= 7
        while v:
            out.append((v & 0x7F) | 0x80)
            v >>= 7
        return bytes(reversed(out))

    ev = varlen(0) + b"\xff\x51\x03" + us_per_beat.to_bytes(3, "big")
    last = 0
    for tick, note, vel in notes:
        ev += varlen(tick - last) + bytes([0x99, note, vel])
        ev += varlen(0) + bytes([note, 0])  # running status, note-off as velocity 0
        last = tick
    ev += varlen(0) + b"\xff\x2f\x00"
    return b"MThd" + struct.pack(">IHHH", 6, 0, 1, tpb) + b"MTrk" + struct.pack(">I", len(ev)) + ev


def test_midi_parser_and_drum_truth(tmp_path):
    p = tmp_path / "x.mid"
    p.write_bytes(
        _midi_bytes(
            480, 500000, [(0, 36, 100), (240, 42, 80), (480, 38, 90), (480, 44, 50), (960, 36, 3)]
        )
    )
    m = egmd.read_midi(p)
    assert m["ticks_per_beat"] == 480 and m["tempos"] == [(0, 500000)]
    assert [n[1] for n in m["notes"]] == [36, 42, 38, 44, 36]
    f = egmd.tick_to_seconds(m)
    assert f(480) == 0.5 and f(240) == 0.25
    truth, skipped = egmd.drum_truth(m, SR * 2)
    assert [(e["sample"], e["class"]) for e in truth] == [
        (0, "kick"),
        (11025, "hihat"),
        (22050, "snare"),
    ]
    assert skipped["excluded"] == 1 and skipped["low_velocity"] == 1


def test_limiter_respects_ceiling():
    rng = np.random.default_rng(3)
    x = rng.standard_normal((SR, 2)) * 0.3
    x[10000:10100] *= 8
    g = egmd.limiter_gain(x, ceiling=0.9)
    assert g.max() <= 1.0 and g.min() > 0
    assert np.max(np.abs(x * g[:, None])) <= 0.9 + 1e-9


def test_lattice_timing_source_hook(tmp_path):
    from m2m import audio as audio_io
    from m2m import lattice
    from m2m.audio import CanonicalAudio

    n = SR * 3
    hits = [SR // 2 + k * (SR // 2) for k in range(4)]  # 120 BPM quarter notes
    drums = clicks(n, hits, freq=3000)
    mix = drums + 0.2 * np.sin(2 * np.pi * 110 * np.arange(n) / SR)
    pcm = np.round(np.clip(np.stack([mix, mix], 1) * 0.5, -1, 1) * 32767).astype(np.int16)
    audio = CanonicalAudio(None, pcm, SR)
    audio_io.write_flac16(tmp_path / "drums.flac", np.stack([drums, drums], 1) * 0.5, SR)
    tm = {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [0, 0, 1], "sample": SR // 2},
            {"beat": [4, 0, 1], "sample": SR // 2 + 2 * SR},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
    }
    cands = [
        {
            "sample": s + 150,
            "stem": "drums",
            "class": "snare",
            "strength": 1.0,
            "confidence": 1.0,
            "source": "x",
        }
        for s in hits
    ]
    out = {}
    for rule in (None, "stem", "mixture_full", "hybrid"):
        cfg = lattice.settings({"timing_source": rule})
        events, stats = lattice.build(
            audio, tm, cands, {"drums": tmp_path / "drums.flac"}, cfg, {"drums": 0.0}
        )
        assert stats["timing_source_rule"] == rule
        out[rule] = [e["sample"] for e in events]
        assert {e["timing_source"] for e in events} <= {"stem", "mixture"}
    # All rules find the same attack on a clean hit (within the biases' differences, ~1 ms).
    for rule in ("stem", "mixture_full", "hybrid"):
        assert max(abs(a - b) for a, b in zip(out[rule], out[None], strict=True)) <= 60


def test_band_guard_keeps_the_detector_time_when_the_stem_lacks_the_band():
    """An 808 whose sub-bass went to the bass stem: the drum stem's kick band holds bleed
    only, so stem_band would time the kick on noise; the guard keeps the detector's time."""
    import pytest

    from m2m import lattice

    rng = np.random.default_rng(1)
    n = SR * 3
    hits = [SR // 2 + k * (SR // 2) for k in range(4)]
    t = np.arange(int(0.4 * SR)) / SR
    tone = np.sin(2 * np.pi * np.cumsum(50 + 60 * np.exp(-t / 0.02)) / SR) * np.exp(-t / 0.3)
    sub = np.zeros(n)
    for s in hits:
        sub[s : s + len(tone)] += tone
    hats = clicks(n, [s + SR // 4 for s in hits], freq=9000)
    mix = sub + hats
    without = hats + 1e-4 * rng.standard_normal(n)  # the drum stem: hats and bleed
    with_kick = sub + hats
    cfg = dict(DEFAULTS)
    biases = BiasTable()
    mb = EnvelopeBank(mix, SR, cfg)
    for stem_x, expect_guard in ((without, True), (with_kick, False)):
        banks = {"drums": EnvelopeBank(stem_x, SR, cfg)}
        for s in hits:
            start = s + 200  # the detector is 4.5 ms late
            plain = refine(start, "drums", "kick", "stem_band", mb, banks, biases, cfg)
            r = refine(start, "drums", "kick", "stem_band", mb, banks, biases, cfg, None, -20.0)
            assert r.guarded is expect_guard
            if expect_guard:
                assert r.sample == start and r.source == "detector" and r.band_rel_db < -40
            else:
                assert r == plain and abs(r.sample - s) < 0.008 * SR  # no bias table here
    # Lattice settings: the guard needs stem or stem_band and a number.
    assert lattice.settings({"timing_source": "stem_band", "timing_band_floor_db": -20})
    for bad in (
        {"timing_band_floor_db": -20},
        {"timing_source": "hybrid", "timing_band_floor_db": -20},
        {"timing_source": "stem_band", "timing_band_floor_db": "low"},
    ):
        with pytest.raises(ValueError):
            lattice.settings(bad)


def _kick(n_ramp: int, ramp_db: float = 60.0) -> np.ndarray:
    """A 150 -> 50 Hz kick whose level rises log-linearly over n_ramp samples before its
    peak (0: a sharp attack), like a separator's pre-echo; the attack peak sits at n_ramp."""
    t = np.arange(int(0.3 * SR) + n_ramp) / SR
    tone = np.sin(2 * np.pi * np.cumsum(50 + 100 * np.exp(-t / 0.01)) / SR)
    env = np.exp(-np.maximum(t - n_ramp / SR, 0) / 0.15)
    if n_ramp:
        env[:n_ramp] = 10 ** (-ramp_db * (1 - np.arange(n_ramp) / n_ramp) / 20)
    return tone * env


def test_level_gate_skips_a_quiet_pre_echo_and_leaves_clean_hits_alone(tmp_path):
    """A kick layered on an 808: the separator's drum stem rises from silence over ~20 ms
    before the kick, and the log flux peaks on that first quiet rise. The level gate takes
    the peak where the band is loud just after it."""
    import pytest

    from m2m import audio as audio_io
    from m2m import lattice
    from m2m.audio import CanonicalAudio

    n = SR * 3
    hits = [SR // 2 + k * (SR // 2) for k in range(4)]
    ramp = int(0.022 * SR)  # the pre-echo starts 18 ms before the attack (4 ms rise)
    smeared, sharp = np.zeros(n), np.zeros(n)
    for s in hits:
        k = _kick(ramp)
        smeared[s - ramp + int(0.004 * SR) : s - ramp + int(0.004 * SR) + len(k)] += k
        k = _kick(0)
        sharp[s : s + len(k)] += k
    cfg = dict(DEFAULTS)
    biases = BiasTable()  # no biases: a clean kick's stem_band peak is ~4 ms before its attack
    mb = EnvelopeBank(sharp, SR, cfg)
    for s in hits:
        banks = {"drums": EnvelopeBank(smeared, SR, cfg)}
        plain = refine(s + 100, "drums", "kick", "stem_band", mb, banks, biases, cfg)
        gated = refine(
            s + 100, "drums", "kick", "stem_band", mb, banks, biases, cfg, None, None, 15.0
        )
        assert plain.sample < s - 0.010 * SR  # on the pre-echo
        assert gated.level_gated and abs(gated.sample - s) < 0.006 * SR
        banks = {"drums": EnvelopeBank(sharp, SR, cfg)}
        plain = refine(s + 100, "drums", "kick", "stem_band", mb, banks, biases, cfg)
        gated = refine(
            s + 100, "drums", "kick", "stem_band", mb, banks, biases, cfg, None, None, 15.0
        )
        assert gated == plain and not gated.level_gated
    # Through the lattice: counted per class in the stats.
    pcm = np.round(np.clip(np.stack([sharp, sharp], 1) * 0.5, -1, 1) * 32767).astype(np.int16)
    audio_io.write_flac16(tmp_path / "drums.flac", np.stack([smeared, smeared], 1) * 0.5, SR)
    tm = {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [0, 0, 1], "sample": SR // 2},
            {"beat": [4, 0, 1], "sample": SR // 2 + 2 * SR},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
    }
    cands = [
        {
            "sample": s,
            "stem": "drums",
            "class": "kick",
            "strength": 1.0,
            "confidence": 1.0,
            "source": "x",
        }
        for s in hits
    ]
    for gate, moved in ((None, None), (15, 4)):
        cfg_l = lattice.settings({"timing_source": "stem_band", "timing_level_gate_db": gate})
        _events, stats = lattice.build(
            CanonicalAudio(None, pcm, SR),
            tm,
            cands,
            {"drums": tmp_path / "drums.flac"},
            cfg_l,
            {"drums": 0.0},
        )
        if moved is None:
            assert stats["level_gate"] is None
        else:
            assert stats["level_gate"] == {"gate_db": 15, "n_moved": 4, "by_class": {"kick": 4}}
    for bad in (
        {"timing_level_gate_db": 15},
        {"timing_source": "hybrid", "timing_level_gate_db": 15},
        {"timing_source": "stem_band", "timing_level_gate_db": 0},
        {"timing_source": "stem_band", "timing_level_gate_db": True},
    ):
        with pytest.raises(ValueError):
            lattice.settings(bad)


def test_clean_song_drops_soft_candidates_too():
    from m2m.sepeval import clean_song

    truth = [
        {"sample": 1000, "class": "kick"},
        {"sample": 5000, "class": "other_pad"},
    ]
    pred = [{"sample": 1000, "class": "kick"}, {"sample": 5400, "class": "other_pad"}]
    tp, fp, fn = clean_song(truth, pred, SR)["counts"][5]
    assert (tp, fp, fn) == (1, 0, 0)


def test_onset_truth_merges_coincident_hits():
    from m2m.sepeval import onset_truth

    ev = [
        {"sample": 1000, "stem": "drums", "class": "kick"},
        {"sample": 1000, "stem": "drums", "class": "hihat"},
        {"sample": 1100, "stem": "drums", "class": "snare"},  # 2.3 ms later: same onset
        {"sample": 1300, "stem": "drums", "class": "snare"},  # 6.8 ms after the first: new
        {"sample": 1000, "stem": "bass", "class": "note"},
    ]
    assert [e["sample"] for e in onset_truth(ev, "drums", SR)] == [1000, 1300]
    assert [e["class"] for e in onset_truth(ev, "bass", SR)] == ["bass"]


def test_substem_source_separates_a_flam():
    # Kick and hi-hat 12 ms apart, as a drummer plays them. On the whole drum stem the
    # hi-hat event snaps to the louder kick; on its own sub-stem it keeps its time.
    n, at, flam = SR, 22050, int(0.012 * SR)
    kick = 1.0 * clicks(n, [at], freq=2500)  # the beater click is broadband
    hat = 0.05 * clicks(n, [at + flam], freq=9000)
    cfg = dict(DEFAULTS)
    banks = {
        "drums": EnvelopeBank(kick + hat, SR, cfg),
        "drums:kick": EnvelopeBank(kick, SR, cfg),
        "drums:hh": EnvelopeBank(hat, SR, cfg),
    }
    mix_bank, zero = EnvelopeBank(kick + hat, SR, cfg), BiasTable()
    whole = refine(at + flam, "drums", "hihat", "stem", mix_bank, banks, zero, cfg)
    sub = refine(at + flam, "drums", "hihat", "substem", mix_bank, banks, zero, cfg)
    assert sub.source == "substem"
    assert abs(sub.sample - (at + flam)) < abs(whole.sample - (at + flam))
    assert abs(sub.sample - (at + flam)) <= 0.004 * SR
    # A class without a sub-stem falls back to the stem rule.
    assert refine(at, "drums", "onset", "substem", mix_bank, banks, zero, cfg).source == "stem"
