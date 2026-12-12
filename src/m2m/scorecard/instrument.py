"""The scorecard's per-instrument family against Clone Hero's part charts: the drum pads, each
pad's notes, and the vocal pitch line (docs/tracks/H/scorecard.md, family 6; report:
docs/tracks/H/instrument.md).

The runner pairs each Clone Hero part chart with our map of the same instrument, by name and by
density (m2m.scorecard.run.pairings), and calls every `pair` metric on those pairs and on the
whole-song pairs. Each metric here returns {} unless both charts are of its instrument. The
closeness family's keys (`close_f1_*ms`, `close_hold_*`) apply to the part pairs unchanged.

**Pads** (`PADS`: kick, snare, cymbals, toms), defined once here:
- ours, a `drum_kit` map: the lane's piece (m2m.split.DRUM_LANES: kick 0, snare 1, hihat 2,
  tom 3, cymbal 4; with track C's ride lane the ride plays on lane 2), and the piece's pad
  (`PIECE_PAD`): hi-hat, ride and crash are all `cymbals`;
- theirs, Clone Hero pro drums as m2m.human.clonehero reads them: lane 0 the kick, 1 the red
  pad (snare; Rock Band's disco flip already undone by the reader), 2 to 4 yellow, blue and
  green, a cymbal where the note carries `cymbal` and a tom otherwise (a tom marker, or the
  five-lane kit's floor tom). Which cymbal (Rock Band's pro-drum practice reads yellow as the
  hi-hat, blue the ride, green the crash) is kept apart only in the confusion (`FINE`).
A chart read as non-pro (no note of any of the song's drum charts carries `cymbal`) cannot tell
a cymbal from a tom, so the pad keys skip it.

- `close_drum_pad_agreement` (pair): over onset pairs matched one to one at 50 ms
  (m2m.closeness's onsets: notes within 20 ms of the first are one; m2m.metrics._match), the
  share of our pads at a matched onset that are among theirs at its partner (each onset's
  pads as a set). `close_drum_pad_recall`: the same share over their pads. Agreement alone
  rewards one pad everywhere (a hi-hat under every onset); recall catches that.
  `pad_confusion` gives the confusion between pads (with `none`) for the report.
- `close_piece_f1_{5,10,20,50}ms@<pad>` (pair): our notes of one pad against theirs,
  m2m.closeness.song over the human drum chart's span. None where neither chart, or no human
  note, has the pad.
- `close_drum_pad_ceiling_*`, `close_piece_ceiling_f1_*ms@<pad>` (humans): the same between
  the song's Clone Hero drum charts adjacent in difficulty (the easier in our place), mean over
  the adjacent pairs: what two of one charter's tiers agree on.

**Vocal pitch** (pair, our `vocals.<tier>` with Clone Hero's vocal chart): our pitch line is
m2m.vocal_pitch's pYIN contour of the run's vocal stem (10_stems; calibrated bias removed,
cached by content in shared/cache/pitch), the same for every tier. Theirs: each sung note's
MIDI pitch (`sound`) from its onset to its release (`end_sample`, or `attrs.release_sample` for
a tap), a slide's pitch over the slide's own span (it overrides the syllable it continues,
which the reader holds to the slide's end), `unpitched` notes masked out. Frames are our
contour's, over the human chart's span (first onset - 1 s to last release + 1 s):
- `close_pitch_voicing_f1`: F1 over frames between "we say voiced" and "they chart a pitched
  note"; frames inside an unpitched (spoken) note count neither way;
- `close_pitch_cents_mad`: the median absolute difference in cents over frames both voice,
  after a whole-song octave check: our contour moves by the whole octaves nearest the median
  difference (`close_pitch_octave_shift`, info), as Rock Band charts a part in a convenient
  octave and judges a singer in any octave;
- None where the chart has fewer than `MIN_PITCHED` pitched notes (rap and screamed parts are
  mostly `unpitched`), where its pitched notes' median length is under `MIN_NOTE_MS` (no
  releases: before ff2c651, m2m.midifile paired a note-off with a note-on of the same channel
  and pitch in any track, so where HARM1 doubles PART VOCALS every vocal note ended one tick
  after it started; a guard now, which no rebuilt chart trips: docs/tracks/H/instrument.md),
  or with fewer than `MIN_FRAMES` frames both voice (cents).
The contour comes from `song.extra["pitch_contour"]` (a vocal_pitch.Contour), else
`song.extra["vocal_stem"]`, else the run's stems under `song.extra["work_dir"]`.

Human charts' attrs come from `notes.attrs` where core.Notes carries them, else from the item's
human.json in core.from_human's order; slides always from the document:
`song.extra["human_doc"]`, else `human.json` beside the item's audio.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from m2m import closeness as cl
from m2m import split
from m2m.metrics import _match
from m2m.scorecard.core import Notes, Song, metric

TOLS = cl.TOLERANCES_MS
MATCH_MS = 50
PADS = ("kick", "snare", "cymbals", "toms")
PIECE_PAD = {
    "kick": "kick",
    "snare": "snare",
    "hihat": "cymbals",
    split.RIDE: "cymbals",
    "cymbal": "cymbals",
    "tom": "toms",
}
OUR_LANE_PAD = {lane: PIECE_PAD[piece] for piece, lane in split.DRUM_LANES.items()}
OUR_LANE_FINE = {lane: piece for piece, lane in split.DRUM_LANES.items()}  # ride shares hihat's
CH_CYMBAL_FINE = {2: "hihat", 3: "ride", 4: "crash"}  # Rock Band pro-drum practice
FINE_PAD = {"hihat": "cymbals", "ride": "cymbals", "crash": "cymbals", "cymbal": "cymbals"}
PITCH_TRACKER = "pyin"
MIN_PITCHED = 8
MIN_NOTE_MS = 20.0
MIN_FRAMES = 50


# ------------------------------------------------------------------------------------ #
# Human charts' raw fields (sound, attrs, slides)
# ------------------------------------------------------------------------------------ #


def _human_doc(song: Song) -> dict:
    doc = song.extra.get("human_doc")
    if doc is None:
        from m2m.jsonio import read_json

        doc = read_json(Path(song.audio_path).parent / "human.json")
        song.extra["human_doc"] = doc
    return doc


def _raw_chart(human: Notes, song: Song) -> dict:
    return next(c for c in _human_doc(song)["charts"] if c["id"] == human.id)


def _sorted_raw(c: dict) -> list:
    """The chart's notes in core.from_human's order (start, then lane)."""
    return sorted(c["notes"], key=lambda n: (n[0], n[1] if n[1] is not None else -1))


def _attrs(human: Notes, song: Song) -> list[dict]:
    """Each note's attrs ({} for none), aligned with the Notes' order."""
    got = getattr(human, "attrs", None)
    if got is None:
        rows = _sorted_raw(_raw_chart(human, song))
        if [r[0] for r in rows] != human.start.tolist():
            raise ValueError(f"{human.id}: human.json does not match the chart's notes")
        got = [(r[6] if len(r) > 6 else None) for r in rows]
    return [a or {} for a in got]


def _song_is_pro(song: Song) -> bool:
    """Any note of any of the song's drum charts carries a cymbal flag."""
    key = "_instrument_pro"
    if key not in song.extra:
        song.extra[key] = any(
            len(n) > 6 and (n[6] or {}).get("cymbal")
            for c in _human_doc(song)["charts"]
            if c.get("instrument") == "drums"
            for n in c["notes"]
        )
    return bool(song.extra[key])


# ------------------------------------------------------------------------------------ #
# Pads
# ------------------------------------------------------------------------------------ #


def our_pads(n: Notes, fine: bool = False) -> np.ndarray:
    """The pad of each note of one of our drum_kit maps ('' off the kit)."""
    table = OUR_LANE_FINE if fine else OUR_LANE_PAD
    return np.array([table.get(int(x), "") for x in n.lane], dtype=object)


def human_pads(n: Notes, attrs: list[dict], fine: bool = False) -> np.ndarray:
    """The pad of each note of a Clone Hero pro drums chart."""
    out = []
    for lane, a in zip(n.lane.tolist(), attrs, strict=True):
        if lane == 0:
            out.append("kick")
        elif lane == 1:
            out.append("snare")
        elif lane in (2, 3, 4):
            cym = bool(a.get("cymbal"))
            if fine:
                out.append(CH_CYMBAL_FINE[lane] if cym else "tom")
            else:
                out.append("cymbals" if cym else "toms")
        else:
            out.append("")
    return np.array(out, dtype=object)


def _onset_sets(start: np.ndarray, pads: np.ndarray, sr: int, span) -> tuple[np.ndarray, list]:
    """Onsets (m2m.closeness.onsets of the notes in the span) and each onset's set of pads."""
    k = (start >= span[0]) & (start <= span[1])
    s, p = start[k], pads[k]
    o = cl.onsets(s, None, sr)[0]
    sets: list[set] = [set() for _ in o]
    if len(o):
        for i, pad in zip(np.searchsorted(o, s, side="right") - 1, p, strict=True):
            if pad:
                sets[int(i)].add(pad)
    return o, sets


def _pad_pairs(o_start, o_pads, h_start, h_pads, sr: int, span):
    o, o_sets = _onset_sets(o_start, o_pads, sr, span)
    h, h_sets = _onset_sets(h_start, h_pads, sr, span)
    return [(h_sets[i], o_sets[j]) for i, j in _match(h, o, sr, MATCH_MS)]


def _pad_scores(o_start, o_pads, h_start, h_pads, sr: int, span) -> dict:
    pairs = _pad_pairs(o_start, o_pads, h_start, h_pads, sr, span)
    inter = sum(len(hs & os_) for hs, os_ in pairs)
    n_o = sum(len(os_) for _, os_ in pairs)
    n_h = sum(len(hs) for hs, _ in pairs)
    out = {
        "agreement": inter / n_o if n_o else None,
        "recall": inter / n_h if n_h else None,
    }
    for pad in PADS:
        r = cl.song(
            {"start": o_start[o_pads == pad]}, {"start": h_start[h_pads == pad]}, sr, span=span
        )
        for t in TOLS:
            out[f"f1_{t}ms@{pad}"] = r[f"f1_{t}ms"]
    return out


def pad_confusion(
    o_start, o_pads, h_start, h_pads, sr: int, span, labels: tuple[str, ...] = PADS
) -> np.ndarray:
    """Counts at onsets matched at 50 ms, rows ours, columns theirs, `labels` then `none`:
    a pad both have is on the diagonal; the rest of each side are paired in label order, and
    what is left over pairs with `none`."""
    idx = {p: i for i, p in enumerate(labels)}
    none = len(labels)
    m = np.zeros((none + 1, none + 1), dtype=np.int64)
    for hs, os_ in _pad_pairs(o_start, o_pads, h_start, h_pads, sr, span):
        for p in hs & os_:
            m[idx[p], idx[p]] += 1
        ro = sorted(os_ - hs, key=idx.get)
        rh = sorted(hs - os_, key=idx.get)
        for k in range(max(len(ro), len(rh))):
            a = idx[ro[k]] if k < len(ro) else none
            b = idx[rh[k]] if k < len(rh) else none
            m[a, b] += 1
    return m


def _span(h: Notes, sr: int) -> tuple[int, int]:
    return int(h.start.min()) - sr, int(h.start.max()) + sr


def _is_drum_pair(ours: Notes, human: Notes) -> bool:
    return (
        human.instrument == "drums"
        and ours.instrument == "drums"
        and not ours.piece
        and ours.n_lanes == len(split.DRUM_LANES)
        and len(human) > 0
    )


PAD_KEYS = {
    "close_drum_pad_agreement": (
        "up",
        "H",
        False,
        "our pads at onsets matched at 50 ms that are among theirs",
    ),
    "close_drum_pad_recall": ("up", "H", False, "their pads at matched onsets that we have"),
}
PIECE_KEYS = {
    f"close_piece_f1_{t}ms@{pad}": ("up", "H", False, f"F1 of our {pad} notes against theirs")
    for pad in PADS
    for t in TOLS
}


@metric(
    "instrument",
    "pair",
    {**PAD_KEYS, **PIECE_KEYS},
    corruption="pads: shuffle_lanes, mirror_lanes (shift, drop, double leave them: by design); "
    "pieces: shift, drop, double, shuffle_lanes, mirror_lanes",
)
def drum_pads(ours: Notes, human: Notes, song: Song) -> dict:
    if not _is_drum_pair(ours, human) or not _song_is_pro(song):
        return {}
    sr = song.sample_rate
    hp = human_pads(human, _attrs(human, song))
    r = _pad_scores(ours.start, our_pads(ours), human.start, hp, sr, _span(human, sr))
    out = {"close_drum_pad_agreement": r["agreement"], "close_drum_pad_recall": r["recall"]}
    for pad in PADS:
        for t in TOLS:
            out[f"close_piece_f1_{t}ms@{pad}"] = r[f"f1_{t}ms@{pad}"]
    return out


@metric(
    "instrument",
    "humans",
    {
        "close_drum_pad_ceiling_agreement": ("info", "H"),
        "close_drum_pad_ceiling_recall": ("info", "H"),
        **{f"close_piece_ceiling_f1_{t}ms@{pad}": ("info", "H") for pad in PADS for t in TOLS},
    },
    corruption="none: human charts only",
)
def drum_pad_ceiling(humans: list[Notes], song: Song) -> dict:
    drums = [h for h in humans if h.instrument == "drums" and len(h)]
    if len(drums) < 2 or not _song_is_pro(song):
        return {}
    sr = song.sample_rate
    hs = sorted(drums, key=lambda h: (h.level or 0, len(h)))
    rows = []
    for a, b in zip(hs, hs[1:], strict=False):
        pa, pb = human_pads(a, _attrs(a, song)), human_pads(b, _attrs(b, song))
        rows.append(_pad_scores(a.start, pa, b.start, pb, sr, _span(b, sr)))

    def mean(k):
        v = [r[k] for r in rows if r[k] is not None]
        return float(np.mean(v)) if v else None

    out = {
        "close_drum_pad_ceiling_agreement": mean("agreement"),
        "close_drum_pad_ceiling_recall": mean("recall"),
    }
    for pad in PADS:
        for t in TOLS:
            out[f"close_piece_ceiling_f1_{t}ms@{pad}"] = mean(f"f1_{t}ms@{pad}")
    return out


# ------------------------------------------------------------------------------------ #
# Vocal pitch
# ------------------------------------------------------------------------------------ #


def human_line(c: dict) -> list[tuple[int, int, float, bool]]:
    """A Clone Hero vocal chart's segments (start, release, MIDI pitch, pitched), notes then
    slides, by start: a later segment overrides an earlier one where they overlap."""
    segs = []
    for row in [*c["notes"], *c.get("slides", [])]:
        a = (row[6] if len(row) > 6 else None) or {}
        end = row[3] if row[3] is not None else a.get("release_sample")
        if end is None or end <= row[0] or row[5] is None:
            continue
        segs.append((int(row[0]), int(end), float(row[5]), not a.get("unpitched")))
    return sorted(segs, key=lambda s: s[0])


def pitch_scores(
    samples: np.ndarray, voiced: np.ndarray, midi: np.ndarray, segs: list, sr: int
) -> dict:
    """Our contour (frame samples, voiced, MIDI with NaN where unvoiced) against a chart's
    segments (human_line), over its span padded by 1 s (`sr` samples). Keys:
    voicing_{precision,recall,f1}, cents_mad, octave_shift, cents_mad_unshifted, within_50c,
    n_frames, n_both, n_pitched, median_note_ms."""
    lens = [e - s for s, e, _, pitched in segs if pitched]
    out: dict = {"n_pitched": len(lens)}
    if len(lens) < MIN_PITCHED:
        return out
    out["median_note_ms"] = float(np.median(lens)) * 1000 / sr
    if out["median_note_ms"] < MIN_NOTE_MS:
        return out
    h_midi = np.full(len(samples), np.nan)
    state = np.zeros(len(samples), dtype=np.int8)  # 0 none, 1 pitched, 2 unpitched
    for s, e, p, pitched in segs:
        i, j = np.searchsorted(samples, [s, e], side="left")
        h_midi[i:j] = p
        state[i:j] = 1 if pitched else 2
    lo, hi = segs[0][0] - sr, max(s[1] for s in segs) + sr
    in_span = (samples >= lo) & (samples <= hi)
    scored = in_span & (state != 2)
    hv = scored & (state == 1)
    ov = scored & voiced & np.isfinite(midi)
    tp = int((hv & ov).sum())
    fp = int((ov & ~hv).sum())
    fn = int((hv & ~ov).sum())
    out["n_frames"] = int(scored.sum())
    out["voicing_precision"] = tp / (tp + fp) if tp + fp else None
    out["voicing_recall"] = tp / (tp + fn) if tp + fn else None
    out["voicing_f1"] = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None
    both = hv & ov
    out["n_both"] = int(both.sum())
    if both.sum() < MIN_FRAMES:
        return out
    d = midi[both] - h_midi[both]
    k = int(np.round(np.median(d) / 12.0))
    dk = d - 12 * k
    out["octave_shift"] = k
    out["cents_mad"] = float(np.median(np.abs(dk)) * 100)
    out["cents_mad_unshifted"] = float(np.median(np.abs(d)) * 100)
    out["within_50c"] = float(np.mean(np.abs(dk) <= 0.5))
    return out


def _vocal_stem(work_dir) -> Path | None:
    from m2m import replay
    from m2m.jsonio import read_json

    work_dir = Path(work_dir)
    chart_path = work_dir / "chart.json"
    chart = read_json(chart_path) if chart_path.exists() else {}
    d = replay._stems_dir(work_dir, chart)
    stem = d / "vocals.flac" if d is not None else None
    return stem if stem is not None and stem.exists() else None


def our_contour(song: Song):
    """Our pitch line of the song (m2m.vocal_pitch, pYIN), computed once per song."""
    c = song.extra.get("pitch_contour")
    if c is None:
        from m2m import vocal_pitch as vp

        stem = song.extra.get("vocal_stem")
        if stem is None and song.extra.get("work_dir") is not None:
            stem = _vocal_stem(song.extra["work_dir"])
        if stem is None:
            raise ValueError(
                "no vocal stem: set song.extra['work_dir'] (the run's work dir) or 'vocal_stem'"
            )
        c = vp.track_file(Path(stem), PITCH_TRACKER)
        song.extra["pitch_contour"] = c
    if c.sample_rate != song.sample_rate:
        raise ValueError(f"contour at {c.sample_rate} Hz, song at {song.sample_rate} Hz")
    return c


def vocal_pitch_detail(human: Notes, song: Song) -> dict:
    """Every pitch number of our line against one human vocal chart (pitch_scores' keys)."""
    c = our_contour(song)
    segs = human_line(_raw_chart(human, song))
    return pitch_scores(c.samples, c.voiced, c.midi, segs, song.sample_rate)


@metric(
    "instrument",
    "pair",
    {
        "close_pitch_cents_mad": (
            "down",
            "H",
            False,
            "median |our pitch - their note| in cents where both voice",
        ),
        "close_pitch_voicing_f1": ("up", "H", False, "frame F1 of voiced against charted"),
        "close_pitch_octave_shift": ("info", "H", False, "octaves our line moved, whole song"),
    },
    corruption="contour: transpose +1 semitone (cents), +1 octave (unchanged, shift 1), "
    "time shift, unvoice half, voice all (voicing)",
)
def vocal_pitch(ours: Notes, human: Notes, song: Song) -> dict:
    if human.instrument != "vocals" or ours.instrument != "vocals":
        return {}
    r = vocal_pitch_detail(human, song)
    return {
        "close_pitch_cents_mad": r.get("cents_mad"),
        "close_pitch_voicing_f1": r.get("voicing_f1"),
        "close_pitch_octave_shift": r.get("octave_shift"),
    }
