"""The timing family (docs/tracks/H/scorecard.md, family 1): does every note sit on its sound?

- `keysound_*` (chart, needs truth): our notes against the exact attacks of the BMS renders
  (`truth_render.json`: every sounding keysound's attack, -30 dB of its peak, to the sample;
  docs/tracks/H/bms.md). Attacks, not starts: they are what a detector can hear (the BMS
  sub-agent's suggestion, open with the coordinator). The attacks are grouped into onsets as
  closeness groups notes (20 ms), and our onsets are matched one to one
  (`m2m.metrics._match`). Precision is over our onsets; timing over the pairs at 50 ms.
  Run on the human charts too, as the reference (their notes start where keysounds start).
- `keysound_event_*` (humans, needs truth and events): the same for every event of ours
  before selection, so selection and detection can be told apart.
- `anchored_offset_ms`, `onset_support_{10,20}ms` (chart, intrinsic): against the bias-corrected
  onset envelope (m2m.metrics, m2m.chartmetrics). Our notes come from that envelope, so they
  score high by construction: sanity checks, computed on the human charts as well.

Tier A and Tier B timing (`note_precision_*`, `note_timing_p95_ms`) come from `m2m bench`'s
result files, which the table reads beside these.
"""

from __future__ import annotations

import numpy as np

from m2m import chartmetrics, metrics
from m2m import closeness as cl
from m2m.scorecard.core import Notes, Song, metric

TOLS = (5, 10, 20, 50)


def _attacks(song: Song) -> np.ndarray:
    t = song.truth
    i = t["event_fields"].index("attack_sample")
    # An attack is null where the keysound is silent or missing, or cut before it: no sound.
    a = np.array(sorted({int(e[i]) for e in t["events"] if e[i] is not None}), dtype=np.int64)
    return cl.onsets(a, None, song.sample_rate)[0]


def _timing(est: np.ndarray, ref: np.ndarray, sr: int, prefix: str) -> dict:
    out = {}
    for tol in TOLS:
        m = metrics._match(ref, est, sr, tol)
        out[f"{prefix}precision_{tol}ms"] = len(m) / len(est) if len(est) else None
        out[f"{prefix}recall_{tol}ms"] = len(m) / len(ref) if len(ref) else None
    pairs = metrics._match(ref, est, sr, 50)
    err = np.array([(est[j] - ref[i]) * 1000.0 / sr for i, j in pairs])
    out[f"{prefix}timing_p95_ms"] = float(np.percentile(np.abs(err), 95)) if len(err) else None
    out[f"{prefix}timing_bias_ms"] = float(np.median(err)) if len(err) else None
    return out


def _keys(prefix: str, headline: bool = False) -> dict:
    keys = {}
    for tol in TOLS:
        keys[f"{prefix}precision_{tol}ms"] = ("up", "X")
        keys[f"{prefix}recall_{tol}ms"] = ("info", "X")
    keys[f"{prefix}timing_p95_ms"] = ("down", "X", headline)
    keys[f"{prefix}timing_bias_ms"] = ("zero", "X")
    return keys


@metric("timing", "chart", _keys("keysound_", headline=True), needs=("truth",), corruption="shift")
def keysound(notes: Notes, song: Song) -> dict:
    sr = song.sample_rate
    est = cl.onsets(notes.start, None, sr)[0]
    return _timing(est, _attacks(song), sr, "keysound_")


@metric(
    "timing",
    "humans",
    _keys("keysound_event_"),
    needs=("truth", "events"),
    corruption="shift",
)
def keysound_events(humans: list[Notes], song: Song) -> dict:
    sr = song.sample_rate
    est = cl.onsets(song.events, None, sr)[0]
    return _timing(est, _attacks(song), sr, "keysound_event_")


@metric(
    "timing",
    "chart",
    {
        "anchored_offset_ms": ("zero", "I"),
        "onset_support_10ms": ("up", "I"),
        "onset_support_20ms": ("up", "I"),
    },
    needs=("audio",),
    corruption="shift",
)
def intrinsic_timing(notes: Notes, song: Song) -> dict:
    sr = song.sample_rate
    env = song.envelope()
    s = np.unique(notes.start)
    return {
        "anchored_offset_ms": metrics.anchored_offset_ms(s, env, sr) if len(s) >= 16 else None,
        "onset_support_10ms": chartmetrics.onset_support(s, env, sr, 10),
        "onset_support_20ms": chartmetrics.onset_support(s, env, sr, 20),
    }
