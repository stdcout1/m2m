"""The oracle stem backend fits true stems to the canonical length at the end only."""

from pathlib import Path

import numpy as np
import pytest

from m2m.audio import CanonicalAudio, read_pcm16, write_flac16
from m2m.backends.stems_basic import MP3_END_SLACK, OracleStems
from m2m.stages import StageInputs

SR = 44100


def _inputs(tmp_path: Path, mix_len: int, stem: np.ndarray) -> StageInputs:
    truth = tmp_path / "truth"
    write_flac16(truth / "stems" / "drums.flac", stem, SR)
    mix = np.zeros((mix_len, 2), dtype=np.int16)
    audio = CanonicalAudio(path=tmp_path / "audio.flac", pcm=mix, sample_rate=SR)
    return StageInputs(audio=audio, audio_meta={}, work_dir=tmp_path, truth_dir=truth)


def _stem(n: int) -> np.ndarray:
    rng = np.random.default_rng(0)
    return rng.integers(-2000, 2000, size=(n, 2)).astype(np.int16)


@pytest.mark.parametrize("extra", [0, 10, -10, MP3_END_SLACK, -MP3_END_SLACK])
def test_oracle_stem_is_fitted_at_the_end(tmp_path: Path, extra: int) -> None:
    # song_34's MP3s decode 10 samples longer than the FLAC its stems were rendered with.
    stem = _stem(SR)
    inp = _inputs(tmp_path, SR + extra, stem)
    out = tmp_path / "out"
    out.mkdir()
    assert OracleStems().separate(inp, out) == {"drums": "drums.flac"}
    pcm, sr = read_pcm16(out / "drums.flac")
    assert sr == SR and pcm.shape == (SR + extra, 2)
    k = min(SR, SR + extra)
    np.testing.assert_array_equal(pcm[:k], stem[:k])  # the start never moves
    assert not pcm[k:].any()  # padding is silence


@pytest.mark.parametrize("extra", [MP3_END_SLACK + 1, -(MP3_END_SLACK + 1)])
def test_oracle_stem_rejects_more_than_one_frame(tmp_path: Path, extra: int) -> None:
    inp = _inputs(tmp_path, SR + extra, _stem(SR))
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(ValueError, match="not aligned"):
        OracleStems().separate(inp, out)
