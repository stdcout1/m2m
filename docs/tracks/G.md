# Track G report: game export (m2m-beatmap 1.1.0)

The human asked (2026-12-10) for "an output that is split by instrument and for drums split by
kicks, snares, etc. in the beat map form", in our own neutral JSON, with drums both as one kit
map and as a map per piece, and a format that makes the future integration easy.

## Version 2: the human's game design (format 1.1.0)

The brief (2026-12-10, `docs/DECISIONS.md` "Version 2: the human's game design"): vocals for a
microphone, band and single player, derived-from links, releases. The human's answers it
builds on: band and single player are both first-class; keyboard input with 3 to 5 lanes; the
vocal player picks microphone or buttons; releases are judged loosely (about 100 ms or a
fraction of a beat); the whole-song chart becomes a one-way derivation of the instrument charts,
and the drum chart a derivation of the piece charts (track C builds them). Rebased on main
(1aba759) first, then on bd6e755 after tracks E, C, V and B merged (below, "After the merges").

**Summary.**
- **Format 1.1.0**, all additive: a 1.0 reader reads 1.1 packages. Golden packages, the
  conformance suite (19 cases: 4 new rejects, and new `derived` and `split_v1` packages) and
  both reference readers follow it.
- **Pitch lines for a microphone** (`pitch/vocals.json`): the vocal stem's F0 contour, per
  phrase, one frame every 10 ms, from **CREPE tiny** (torchcrepe 0.0.24, MIT). On RWC-P's 30
  separated vocal stems against AIST's hand-corrected F0, CREPE tiny beats pYIN (librosa, ISC)
  on raw pitch accuracy, 0.881 against 0.841 (+0.040 [+0.023, +0.057]), with voicing tied and a
  similar cost (56 against 48 s per audio minute, under load). Timing bias measured on synthetic
  singing with an exact F0: -1.6 ms, unstable (it varies with pitch over 3.5 ms; reported, not
  tuned away). pYIN stays as `--pitch pyin` (bias +0.25 ms, stable).
- **Voicing gate and phrases** chosen on RWC-P: a second loudness floor, 20 dB under the
  loudest frame within 5 s, cuts voicing false alarms against AIST's lead from 0.51 to 0.19 at
  a recall cost of 0.009, and phrases joined across 250 ms come out as many as the lead's sung
  lines (339 against 362).
- **Microphone judging** suggested per tier (octave folded, +-250 to +-50 cents, 100 or 50 ms
  of slack, full marks at 85 % of a phrase's frames), checked with simulated singers.
- **Band**: `manifest.band.slots[]`, one per part, each listing every map a player of that part
  may choose (any tier), its inputs (`buttons`, plus `microphone` where pitch lines exist), and
  its stem. The guide covers muting a missed part (measured below) and keeping parts in sync.
- **Derived-from links**: `notes[].from: {map, event}`, one way, checked by the exporter and both
  readers. Track C's derived charts get them from the derivation's own rule. Every derived note
  is linked on user song 1 and on user song 2, under all four rules. The canonical shape is a
  contract diff for the coordinator: `docs/tracks/G/derivation-contract.diff`. C's charts,
  converted to it, validate with no error.
- **Releases**: every hold carries `release_window_ms: [early, late]`, the larger of 100 ms and
  a quarter beat plus the measured error of its kind of end, cut at the hold's start and at
  the next note on the lane. `parts[].release.end_accuracy` carries track E's measured end
  accuracy per kind: kick and 808 ends, Basic Pitch bass notes, cymbal ring-outs.
- **Sync point per part**: vocals now mark the vowel onset (track V). Each part states its point
  (`parts[].sync`, `timing.sync_per_part`), and the readers return it per part.

### After the merges (rebased on bd6e755, 2026-12-11)

The coordinator's follow-up: rebase onto main with tracks E, C, V and B merged, and reconcile.

- **Conflicts.**
  - `src/m2m/beatmap/export.py`: kept C's source of the drum-piece maps (`stats.pieces`,
    `source.piece_chart`) beside my canonical piece charts, with the 1.1 additions on top.
    `docs/formats/m2m-beatmap.md` merged without a conflict.
  - `src/m2m/cli.py`: kept E's ring model and my pitch trackers in `m2m backends`.
  - C's `source.piece_chart` was not in the map schema, so a strict check refused it once a
    fixture exercised it. It is in the schema now.
- **Piece maps of a derived kit.** C's exporter still dropped a piece whose hardest tier has
  fewer than 16 notes, as the 1.0 filter does. With C's piece charts that breaks two things: the
  kit notes taken from that piece would link to nothing, and a band splitting the kit by piece
  would miss it. So when the kit is made from piece charts, every piece chart with a note is
  exported, with a warning under 16 notes. On user song 2 that is the tom: 14 notes, in
  expert only, so its easier tiers are empty maps (the check `empty`).
- **Links from C's derivation.** C's charts carry no link field, but the derivation fixes each
  note's source. A whole-song note is the note of its event in the instrument chart of the same
  tier (lead excluded); a kit note is the note of its event in the piece chart of the same tier.
  - The exporter recognises the two derived kinds by `stats.rule`, which only
    `m2m.backends.derive` writes: with `stats.pieces` on a drums chart, or `stats.parts` on a
    whole-song chart, from `select.split_v1`.
  - It links every such note. A note found in no source map, or in several, is an export error.
    The default profile derives nothing, so its packages have no links.
  - Coverage, at bd6e755, `v3_<rule>` profiles, user song 1 at `--bpm 150` and user song 2 with
    its true stems (as C ran them), `shared/cache/track_g/v3/`:

    | Song | Rules | Whole-song notes linked | Kit notes linked | Links checked by the reader |
    |---|---|---|---|---|
    | user song 1 (150 BPM) | layered, prominent, pulse_changes, melody | 1,871 / 1,871 each | 1,610 / 1,610 each | 3,481 each |
    | User song 2 (track B's render `5638e191461f`) | the same four | 2,270 / 2,270 each | 1,199 / 1,199 each | 3,469 each |

    Kit notes come from kick, snare and hi-hat on user song 1, and from all five pieces on the
    render. Whole-song notes come from drums, bass and vocals on user song 1, and from drums, bass
    and guitar on the render (B's renders chart their vocal melody as `other`, which no part
    charts).
- **The derivation contract.** I applied the diff to a copy of bd6e755's `spec/`. It applies,
  and I regenerated it there, so the hunks match bd6e755 exactly; only the offsets moved. Then I
  converted C's eight charts above to its shape (piece charts out of `stats.pieces` into charts
  with `piece`, and `from` on every derived note, by the same rule). Each validates with 0
  errors under the proposed validator: links, the derived-hold rule, piece classes,
  `(instrument, piece, tier)` uniqueness, no cycles. C's charts as they are validate under both
  the current and the proposed spec. **What C's charts would need for the contract** (nothing
  else the diff assumes is missing):
  1. Piece charts as charts of the file: `id` `drums.<piece>.<tier>`, `instrument` `drums`,
     `piece`, `tier`, `level`, `time_basis`, `selector`, `stats`, instead of riding in
     `stats.pieces`. Empty ones can be left out (the tom's easier tiers).
  2. `from: {chart, event}` on each derived note. `Source.chart` in `m2m.backends.derive`
     already holds that chart id (`drums.<piece>.<tier>` for kit notes, the instrument chart's
     id for whole-song notes), so this is one line each in `_derived_notes` and `_kit_notes`.
- **Release accuracy (track E).** `parts[].release.end_accuracy` lists, per kind of end present
  in the part, E's figures from "Ends at a loose tolerance": the test set, pairs, share within
  5/10/20/50/100 ms, and signed median. Each hold names its kind (`end_kind`).
  - The kinds are the lengths from a measured backend: `kick` (one sound with the 808), `808`
    (`lattice.bass808`), `bass_note` (Basic Pitch), and `cymbal` (`lattice.ring`, which is off by
    default, so cymbals only hold when it is on).
  - Guitar, piano, vocal and other Basic Pitch lengths, and hi-hat ring-outs, are counted as
    unmeasured. So are holds the selector stopped at the next note (`selector`), whose end is
    the next press.
  - The window adds the kind's `margin_ms`: kick 4.7 ms (E's measured p95) and 808 5 ms (96.6 %
    within 5 ms; E reports no p95 for it). Basic Pitch bass notes (73 to 76 % within 100 ms) and
    cymbals have no tolerance holding 95 %, so their margin is null and nothing is added.
  - The guide advises not failing those holds on their release. The 1.1 fields
    `end_timing_p95_ms`, `end_timing_measured` and `end_timing_source` are replaced (1.1.0 was
    not released).
  - On user song 1 (layered): the drums' 910 holds are all `kick`, and the bass's 433 are 426 `808`
    and 7 `bass_note`. Of the whole-song chart's 150, 47 were stopped by the selector. On the
    render, no kick holds (sustain 0.4.0: no 808), 53 `bass_note` holds in the bass, and 66
    unmeasured guitar holds.
- **Sync point per part (track V's contract).** `split` now times vocals at the vowel onset,
  and the chart says so in `sync_convention.per_instrument.vocals` (`perceptual_attack`).
  - The manifest copied only the chart-level `sync_reference`, which misstated the vocals.
  - Now `parts[].sync` gives each part its point: its `per_instrument` entry, else the chart's
    own. `timing.sync_per_part` copies the overrides, and `timing.sync_reference` stays the
    chart's own for 1.0 readers.
  - A whole-song or `lead` note marks the point of its own `part` (the note field, now written
    for `lead` too). This matters for C's derived whole-song charts, which carry vocal notes.
  - Both readers return `sync_point(part)` / `syncPoint(part)`, and refuse a manifest whose
    `parts[].sync` contradicts `timing` (reject case `sync_mismatch`, reason `sync`).
  - On user song 1, vocals map to `perceptual_attack` and full, drums and bass to `attack_start`.
- **Conformance.** A new golden package, `split_v1`, is song_34 in split_v1's derived shape: piece
  charts in `stats.pieces`, whole-song charts from the same-tier instrument charts, and a vocals
  part marked `perceptual_attack`. It validates strictly under today's contract. The exporter
  links all 131 of its derived notes. The conformance cases give every part's `sync`, and both
  readers check it.

### Vocals for a microphone

**What a package carries** (`docs/formats/m2m-beatmap.md`, "Pitch lines"): per phrase, columns
of frames (`sample`, `time_ms`, `pitch` as fractional MIDI or null, `voiced`, `confidence`),
the tracker with its licence and bias, its measured accuracy, and suggested judging. A frame's
sample is its analysis window's centre minus the calibrated bias; nothing is smoothed or moved
frame by frame. `m2m.vocal_pitch` measures it; `m2m export` (and `m2m run --export`) run it on
the vocal stem (`--stems`, `--vocal-stem`, or the run's own stems) whenever the chart has a
vocals part. The contour is cached by stem content under `shared/cache/pitch/`.

**Trackers.** Permissive licences only, each in its own environment:

| Tracker | Licence | Environment | Settings |
|---|---|---|---|
| pYIN (librosa 0.11) | ISC | `shared/envs/basic_pitch` (exists for Basic Pitch) | stem decimated to about 22 kHz, hop 256 (512 canonical samples), frame 1024 (46 ms: 2048 smoothed vibrato away), 65 to 1100 Hz |
| CREPE tiny (torchcrepe 0.0.24) | MIT (the weights ship in the package) | `shared/envs/crepe` (CPU torch, 1.4 GB) | 16 kHz, 10 ms hop, Viterbi; voiced where the periodicity (median of 3) is at least 0.21 |

CREPE full was dropped on cost: 446 s for 24 s of audio on this machine under load. Both
trackers share one gate and one phrase rule, chosen by the sweep below (version 0.2.0: unvoiced
45 dB under the stem's loudest frame or 20 dB under the loudest within 5 s; runs under 50 ms
dropped; runs closer than 250 ms joined into a phrase; phrases under 150 ms voiced dropped).
The tracker comparison ran with version 0.1.0's gate (45 dB only, 350 ms), the same for both.

**Synthetic singing with an exact F0** (`scripts/g_pitch_eval.py synth`): six 24 s cases
(low, mid and high voices; detached and legato), from `m2m.synth_vocals`'s voice with two
changes so that its F0 is known at every sample (recorded instantaneous frequency; zero-phase
formant filters), and a slow gain that brings each note to its intended level. Clean, and with
backing bleed at -15 dB. Means over cases, version 0.2.0 (the shipped gate):

| | pYIN clean | CREPE tiny clean | pYIN bleed | CREPE tiny bleed |
|---|---|---|---|---|
| raw pitch accuracy (within 50 c) | 0.789 | 0.831 | 0.817 | 0.729 |
| raw chroma accuracy | 0.909 | 0.887 | 0.908 | 0.789 |
| median abs error (cents) | 5.3 | 10.6 | 5.3 | 11.6 |
| voicing recall / false alarm | 0.985 / 0.005 | 0.932 / 0.004 | 0.961 / 0.300 | 0.823 / 0.236 |
| lag (median over cases) | +0.25 ms (spread 0.75) | -1.62 ms (spread 3.50) | +0.25 ms (0.75) | -1.50 ms (3.00) |

- The clean lags are the calibrations (`src/m2m/calibration/pitch.pyin.json`,
  `pitch.crepe.json`): pYIN +0.25 ms, stable; CREPE tiny -1.625 ms, unstable, from -3.0 ms
  (low legato) to +0.5 ms (high legato): CREPE's lag depends on the pitch.
- pYIN's misses on the clean voice are mostly octave errors on the low voices (chroma 0.909
  against raw 0.789).
- The bleed variant is a stress test (backing at -15 dB in every frame, which a separated stem
  does not have): the lines then follow the backing in a quarter of the voice's rests.
- **The level gain is a fix found on the way.** The first version of the voice let note levels
  spread over 25 to 32 dB within a case (running the formant resonators forward and backward
  squares their response, so a note whose harmonics miss the formants came out far quieter).
  The 0.2.0 gate then unvoiced up to half of the voice, which RWC-P's real stems (compressed
  studio vocals) did not show (recall -0.009). The voice is now levelled to its intended 4.4 dB
  spread; the table and calibrations above are with it. The tracker comparison on RWC-P never
  used the synthetic voice.

**RWC-P vocal stems against AIST's F0** (`scripts/g_pitch_eval.py rwc`; 30 excerpts of 45 s,
track SPLIT's BS-RoFormer stems; RWC-P and its annotations are CC BY-NC 4.0, so only these
statistics are committed). Means over songs, the difference with a 95 % bootstrap over songs:

| | pYIN | CREPE tiny | CREPE - pYIN |
|---|---|---|---|
| raw pitch accuracy | 0.841 | 0.881 | +0.040 [+0.023, +0.057] |
| raw chroma accuracy | 0.854 | 0.891 | +0.037 [+0.022, +0.053] |
| voicing recall | 0.951 | 0.955 | +0.005 [-0.005, +0.014] |
| voicing false alarm | 0.500 | 0.512 | +0.012 [-0.015, +0.040] |
| overall accuracy | 0.737 | 0.760 | +0.023 [+0.007, +0.037] |
| median abs error (cents) | 9.4 | 12.5 | |
| p95 abs error within a semitone (cents) | 55.8 | 46.3 | |
| octave errors (of frames voiced in both) | 1.2 % | 1.1 % | |
| lag against AIST (median, IQR; 0.1.0 calibration) | +8 ms (+7..+9) | 0 ms (-2..+4) | |
| cost per audio minute (load average 20 to 30) | 48 s | 56 s | |

- **Choice: CREPE tiny**, on pitch accuracy where it matters (real separated singing), with
  voicing tied and a similar cost. pYIN is more precise when right (median 9 against 12 cents)
  but wrong more often.
- **Voicing false alarm is about 0.5 for both** with version 0.1.0's gate: half the frames where AIST marks the *lead*
  silent are voiced in the lines. AIST annotates the lead melody only; the stem also holds
  harmonies, backing vocals and reverb tails, which the lines follow. The judging advice
  accounts for it (below), and it is an open item.
- **Timing.** The two trackers, calibrated to agree within about 2 ms on synthetic singing,
  disagree by 8 ms on real singing against AIST, whose own timing is known to about 5 ms
  (DECISIONS.md). So the lines' absolute timing on real singing is uncertain at that level. A
  microphone judge uses windows of 50 ms or more, so this does not matter to the game; track
  V's 3 ms vocal truth would settle it.
- **Voicing onsets** in the lines match only 31 % (CREPE) to 36 % (pYIN) of AIST's onsets
  within 100 ms, because the lines bridge breaths; of the matched ones, 89 to 91 % are within
  50 ms. The lines are not a note-onset detector; the vocal button maps are.

**Lines against the package's own vocal maps** (RWC_P048, exported to
`shared/cache/track_g/v2/rwc_p048_pkg`): the median of the pitch lines over each
`vocals.<tier>` note against that note's `pitch` (Basic Pitch), octave folded, with CREPE tiny
lines (version 0.2.0). Every note of every tier lies under voiced lines. The median difference
is 8 cents; 87 to 94 % of notes are within 50 cents, and within 100 cents the share barely
grows (expert 89.4 % to 90.2 %): the rest differ by more than a semitone, a different voice or
note in one of the two, not intonation. The button maps and the lines tell the same melody.
The 45 s excerpt gives 10 phrases of 1.4 to 5.8 s (version 0.1.0's gate: 4, up to 20 s).

**Voicing gate and phrases** (`scripts/g_pitch_eval.py gates`, CREPE tiny, the same 30
excerpts; the raw tracker output is computed once, every gate applied offline). A frame is
unvoiced under a loudness floor: under the stem's loudest frame (`gN`), or additionally under
the loudest frame within +-L s (`g45 lLsN`). Phrases are compared with AIST's lead by the same
rule (join voiced runs closer than the gap; drop phrases under 150 ms voiced): count, and the
share of phrase starts with a start of the other within 150 ms (R against AIST's, P of ours).

| Gate | Pitch acc. | Voicing recall | False alarm | Overall | Phrases at 250 ms (AIST 362) | Starts R / P |
|---|---|---|---|---|---|---|
| g45 (version 0.1.0) | 0.881 | 0.955 | 0.512 | 0.760 | 178 | 0.42 / 0.84 |
| g30 | 0.879 | 0.953 | 0.374 | 0.802 | 257 | 0.63 / 0.85 |
| g20 | 0.871 | 0.941 | 0.173 | 0.855 | 346 | 0.84 / 0.87 |
| g15 | 0.838 | 0.899 | 0.103 | 0.854 | 381 | 0.87 / 0.83 |
| g45 l2s20 | 0.876 | 0.948 | 0.210 | 0.848 | 330 | 0.79 / 0.86 |
| **g45 l5s20 (shipped, 0.2.0)** | 0.875 | 0.946 | 0.192 | 0.852 | 339 | 0.82 / 0.87 |
| g45 l5s15 | 0.852 | 0.917 | 0.119 | 0.859 | 367 | 0.86 / 0.84 |

At a 150 ms gap AIST gives 680 phrases (the shipped gate 542), at 350 ms 287 (265).
- A stricter floor removes most false alarms (reverb tails and backing vocals far under the
  lead) at almost no cost in recall down to 20 dB; at 15 dB recall and pitch accuracy fall.
- **Shipped: 45 dB under the loudest frame and 20 dB under the loudest frame within 5 s**, with
  **250 ms phrase gaps**. The local floor scores like the global 20 dB floor on these 45 s
  excerpts, and is chosen because a whole song has dynamics an excerpt lacks: a quiet verse is
  measured against itself, not against the loudest chorus. At 250 ms the phrases match AIST's
  in number (339 against 362), about 3.7 s each, a sung line.
- Two parameters chosen on 30 excerpts of one collection (Japanese pop, studio recordings):
  not tested on other genres, live recordings or full songs. The tracker comparison above was
  run with the 0.1.0 gate (45 dB, the same for both trackers); what the false alarm left
  (0.19) is made of was not examined (backing vocals near the lead's level would explain it).

**Judging a microphone** (`scripts/g_pitch_eval.py judge`; the guide's section 8). A judge
scores each voiced frame of the lines: the singer's pitches within +-slack of it, octave folded
to the line (as UltraStar Deluxe does, `src/base/UNote.pas`: its pitch is quantised to
semitones and a hit is within 2, 1 or 0 semitones on easy, medium, hard), hit within a cents
tolerance. Simulated singers on the 30 RWC-P songs against CREPE tiny's lines (shipped gate):
`lead` is AIST's F0 of the lead vocal (a flawless singer), `semitone` that singer a semitone
sharp, `monotone` the lead's median note held throughout. Share of the lines' voiced frames
hit, mean over songs [10th percentile]:

| Slack | Singer | 50 c | 75 c | 100 c | 150 c | 250 c |
|---|---|---|---|---|---|---|
| 0 ms | lead | 0.86 [0.80] | 0.89 [0.83] | 0.89 [0.84] | 0.90 [0.85] | 0.91 [0.86] |
| 50 ms | lead | 0.94 [0.90] | 0.95 [0.91] | 0.95 [0.91] | 0.96 [0.92] | 0.96 [0.93] |
| 50 ms | semitone | 0.38 [0.29] | 0.58 [0.51] | 0.86 [0.83] | 0.95 [0.91] | 0.96 [0.92] |
| 50 ms | monotone | 0.16 [0.08] | 0.22 [0.12] | 0.26 [0.14] | 0.35 [0.18] | 0.55 [0.35] |
| 100 ms | lead | 0.95 [0.92] | 0.96 [0.93] | 0.96 [0.93] | 0.97 [0.93] | 0.97 [0.95] |

Per phrase (349 phrases), a flawless lead singer reaches 85 % of the voiced frames on 94 % of
phrases at +-50 c and 50 ms slack, and on 96 % at +-150 c and 100 ms.
- **Suggested** (the pitch document's `judging`, the guide's table): easy +-250 c and 100 ms,
  normal +-150 c and 100 ms, hard +-75 c and 50 ms, expert +-50 c and 50 ms; full marks for a
  phrase at 85 % of its voiced frames; octave folding; unvoiced frames not judged.
- A slack is needed: without it even the flawless singer hits only 86 % at +-50 c, because the
  lines' voicing edges and timing differ from the lead's.
- Hard and expert separate a semitone error (0.58 and 0.38 against 0.95); easy and normal
  forgive it, as UltraStar's easy and medium do. The monotone singer stays at 16 to 55 %.
- Simulated singers only: no player has sung against the lines yet.

**Audition.** `m2m audition PKG --pitch vocals [--mode split]` sings the lines back as a tone
over the song (two harmonics, silent where unvoiced), to judge them by ear. Rendered for
RWC_P048 (`shared/cache/track_g/v2/rwc_p048_pkg/audition_vocals.pitch.flac`, music left, tone
right); not listened to by the human yet.

### Band and single player

- **`band.slots[]`**: one slot per part except `full` (it plays every instrument) and `lead` (it
  doubles a pitched part): `not_in_band` lists them. A slot holds every map of its part (drum
  piece maps included: one drummer per band), `inputs` (`buttons`; `microphone` too when the
  part has pitch lines), `microphone` (the pitch document) and `stem` (when stems were copied).
  A single player picks any map of the package.
- **Sync** (guide, section 7): every map is timed against the one audio file, so any
  combination stays in sync when every player is judged against one song clock; each player's
  input device has its own latency calibration (a microphone path is usually the slowest).
- **Muting a missed part** (guide, section 6). Measured on Tier A's `song_34` with
  BS-RoFormer stems, SDR against the true mix without the part:

  | Muting | Drums | Bass |
  |---|---|---|
  | play every other stem (no mix) | 21.9 dB | 11.4 dB |
  | mix-minus (the mix plus the part's stem inverted) | 22.8 dB | 10.8 dB |
  | mix-minus with the stem one sample late | 8.3 dB | 10.6 dB |

  The two ways are equally good; mix-minus keeps the mix bit-exact while nobody misses, but
  needs sample-exact alignment, so the guide recommends playing the stems and allows mix-minus
  on a sample clock. The stems sum to the mix within 31.5 dB. The part's leftovers are the
  separator's error either way (the bass stem itself is only 10.5 dB from the true bass).
- `m2m run --export` now always finds the run's stems (for the vocal stem) but copies them into
  the package only with `--export-stems`.

### Derived-from links

- **In the package**: a derived note carries `from: {"map": id, "event": id}`, naming the note
  of that event in another map; `maps[].derived_from` lists the sources per map. One way: the
  source names nothing back, and the exporter refuses cycles, links to a missing map or to no
  (or several) notes of the event, and a derived note at another time than its source where the
  two share a time basis. A derived hold longer than its source is reported (`link_end`).
- **In the canonical chart** (proposed, `docs/tracks/G/derivation-contract.diff`, which
  supersedes `piece-charts-contract.diff`): charts get `piece` (a drums chart of one kit piece),
  notes get `from: {"chart", "event"}`. Validator rule I9 grows: the link names another chart
  with exactly one note of that event; the event is the note's own (or one it merges): a
  derived note never moves; a derived hold comes from a hold and does not end later; no cycles.
  The diff applies to main, and a test applies it to a copy of `spec/`, then validates the
  `derived` fixture chart (valid under the diff, refused by the current spec) and a cycle.
  It does not bump `m2m-chart/0.1`: the schema's `format` is a constant, so a bump would refuse
  every cached chart; the coordinator decides.
- **Exporter support now**: canonical piece charts are exported as `drums.<piece>.<tier>`
  (`source.chart`, no filter). So are C's piece charts in `stats.pieces` (`source.piece_chart`).
  Without either, the 1.0 filter still applies. `from` is translated chart id to map id. C's
  derived charts are linked by their rule (above, "After the merges"). Tested on the `derived` golden fixture: song_34's first 6 s with piece
  charts, kit-to-piece links, a vocals part (bass notes two octaves up) with synthetic pitch
  lines, and whole-song-to-instrument links (139 links in 27 maps).
- The patched validator caught a flaw in my own first fixture: piece notes kept the kit note's
  merged events of other pieces (a kick note merging a hi-hat). A piece chart's notes merge only
  events of their piece.

### Releases

- Per hold, `release_window_ms: [early, late]`: `w = ceil(max(100 ms, beat/4 at the hold's
  end) + margin of its end_kind)`; `early = min(w, hold length)`; `late = min(w, gap to the
  next note on the lane)`, so 0 where the next press is the release (`hold_release`). At 138
  BPM, `w` = 109 ms, and 114 ms for a kick or 808 end.
- `parts[].release`: `base_ms` 100, `beat_fraction` [1, 4], and track E's end accuracy per kind
  (`END_ACCURACY` in `src/m2m/beatmap/export.py`; above, "After the merges").
- The guide: a release inside the window completes the hold; holding past it completes it too;
  an early release scores a partial hold, not a miss.

### Files (version 2)

| File | What |
|---|---|
| `src/m2m/vocal_pitch.py` | Trackers (`TRACKERS`, `PARAMS`, env setup), the gate, phrases, the calibrated bias, the cache. |
| `src/m2m/envs/crepe_runner.py` | The CREPE job runner in `shared/envs/crepe` (pYIN reuses track E's `pyin_runner.py`). |
| `src/m2m/calibration/pitch.{pyin,crepe}.json` | Measured biases; `m2m backends` lists and checks them. |
| `scripts/g_pitch_eval.py` | `synth`, `calibrate`, `rwc`, `gates`, `judge`, `summary`. |
| `src/m2m/beatmap/export.py`, `checks.py` | Links (`check_links`, `link_end`), piece charts, release windows, band, pitch document. |
| `src/m2m/beatmap/loader.py`, `reference/typescript/m2m-beatmap.ts` | `band_slots`/`bandSlots`, `load_pitch`/`loadPitch`, `check_links`/`checkLinks`, link and path checks. |
| `src/m2m/beatmap/audition.py` | `render_pitch`: the pitch lines as a tone. |
| `src/m2m/schemas/beatmap/` | manifest and map 1.1 fields; new `pitch.schema.json` (copies in `docs/formats/m2m-beatmap/`). |
| `src/m2m/beatmap/conformance.py`, `tests/fixtures/beatmap/` | The `derived` and `split_v1` golden packages; reject cases `dangling_link`, `band_unknown_map`, `pitch_unvoiced_with_pitch`, `sync_mismatch`. |
| `tests/test_beatmap_v11.py` | 22 tests: links (canonical and from C's derivation), piece charts, release windows and end kinds, sync points, band, pitch lines, phrases, gate, bias, both trackers (skipped without their env), the cache, the audition, the contract diff. |
| `src/m2m/cli.py` | `--pitch`, `--vocal-stem`; `audition PKG --pitch PART`; trackers in `m2m backends`. |

**Reproduce** (version 2):

```sh
python scripts/g_pitch_eval.py synth --trackers pyin,crepe
python scripts/g_pitch_eval.py calibrate --trackers pyin,crepe
python scripts/g_pitch_eval.py rwc --trackers pyin,crepe
python scripts/g_pitch_eval.py gates --trackers crepe
python scripts/g_pitch_eval.py judge --trackers crepe
python scripts/g_pitch_eval.py summary
W=shared/cache/split/work_rwc_p/8171c74facf0a382   # RWC_P048 (non-commercial: stays in shared/)
m2m export $W/chart.json --out shared/cache/track_g/v2/rwc_p048_pkg --stems $W/10_stems/bs_roformer_sw
m2m audition shared/cache/track_g/v2/rwc_p048_pkg --pitch vocals --mode split
```

### Open items for the coordinator (version 2)

1. **The derivation contract** (`docs/tracks/G/derivation-contract.diff`, regenerated on
   bd6e755): your review against C's code, and whether to bump `m2m-chart/0.1`. C's charts
   need the two changes listed in "After the merges" to carry it. Once they do, the exporter
   takes the links from the chart and the rule-based linking becomes a fallback.
2. **The release margin for Basic Pitch bass ends.** E reports no 95th percentile for them, and
   fewer than 95 % lie within 100 ms, so the windows add nothing and the guide asks for leniency.
   If E publishes per-kind percentiles, `END_ACCURACY` takes them.
3. **Lines follow the whole vocal stem**, backing vocals included (voicing false alarm 0.5
   against AIST's lead). A lead-only line would need a lead/backing split or a lead-melody
   model; the judging advice tolerates it meanwhile.
4. **Ear check** of the pitch lines (`m2m audition PKG --pitch vocals`), to schedule with the
   human.
5. **Track V**: the lines are not an onset detector (31 % of AIST onsets matched). If phrases
   should start where the singer starts, V's vocal onset detector could mark them; per the
   brief, I ask you rather than V.
6. The preview page (`m2m preview`) does not draw pitch lines or band slots yet.

## Version 1 (format 1.0.0)

#### Recommendation

- **Ship `m2m export CHART --out PKG [--preview]`** and **`m2m run ... --export PKG
  [--export-stems]`**, with `m2m audition PKG --map ID` and `m2m preview PKG` to check a map by
  ear and eye.
  They write a package that holds a manifest, one map per (part, tier), the kit map plus one
  map per drum piece and tier, the whole song's tiers, `song.json` (tempo, beats, sections,
  preview, energy) and the audio. The spec is `docs/formats/m2m-beatmap.md` and the game-side
  guide is `docs/formats/m2m-beatmap-integration.md`. Schemas are in `src/m2m/schemas/beatmap/`
  and are published beside the spec.
- **Times are integer ms**, rounded half to even from the exact sample (≤ 0.5 ms). Every note
  also carries its exact `sample` and rational `beat`. On 123,299 exported times over 43 songs,
  the largest error is 0.500 ms and 100 % are within 5, 10, 20 and 50 ms.
- **Drum-piece maps filter the kit map (variant A)**, which beat a per-piece selection (B).
  - A partitions the kit map, keeps every hold the kit chose, and never loses a piece.
  - B gives a cleaner difficulty ladder. But it loses whole pieces (user song 1's snare), keeps only
    49 of the 142 easy 808 holds on user song 1, and 9 to 13 % of its notes are not in the same
    tier's kit map.
  - B is a selection, so it belongs in a selector writing canonical piece charts. It cannot be
    an exporter option without breaking invariant 2. It is kept as a replay script plus an
    exact contract diff for the coordinator: `docs/tracks/G/piece-charts-contract.diff`.
- **The playability checks find no defect the game cannot handle.** On every exported map:
  - `note_in_hold` and `lane_overlap` never fire.
  - `short_gap` (< 60 ms after a tap on the same lane) fires only in expert maps: 0.3 % of
    gaps, which are rolls, flams and grace notes.
  - `hold_release` (an 808 ringing into the next kick) is info and is common. The guide says how
    to judge it.
  - `outside_audio` marks 103 canonical events whose `end_beat` lies past the end of the audio,
    up to 163 ms. This is a pipeline issue, listed under open questions below.

### What was built

| File | What |
|---|---|
| `src/m2m/beatmap/export.py` | Chart to package. This is the only place time is quantised (integer ms). It refuses invalid charts, audio whose PCM hash does not match the chart, and non-empty foreign directories. It measures the rounding error, computes stats, checks, `subset_of` and `same_as`, and copies the audio (or writes WAV, verified against the PCM hash) and the stems. |
| `src/m2m/beatmap/checks.py` | Playability checks and per-map statistics, computed on exact samples. |
| `src/m2m/beatmap/schema.py` | Loads the schemas. `strict` closes every object except `ext`, for tests. |
| `src/m2m/beatmap/loader.py` | Reference reader in one file, standard library only: version gate, SHA-256 verification, `find(part, tier, piece)`. |
| `src/m2m/beatmap/conformance.py` | Golden packages (the spec example, Tier A song_34 and song_tempo_change) and reader cases in `tests/fixtures/beatmap/`, with `conformance.json`: future minor and a tap with an end (ok); future major, wrong format, bad checksum, hold without end, lane out of range, fractional time, unknown note type and a path leaving the package (reject, each with a `reason`). Rebuild with `--write` after a deliberate format change. |
| `docs/formats/m2m-beatmap/reference/typescript/` | The TypeScript reference reader (sub-track `track-g-ts`). |
| `src/m2m/schemas/beatmap/*.schema.json` | manifest, map and song schemas (JSON Schema 2020-12). They are open to unknown fields, and identical copies are kept in `docs/formats/m2m-beatmap/`. |
| `docs/formats/m2m-beatmap.md` | The format: core, layout, conventions, time, documents, checks, integrity, optional extensions, precedents, changelog. |
| `docs/formats/m2m-beatmap-integration.md` | For the game: load, pick a map, the audio clock per engine, latency calibration, judging (windows, chords, holds, releases), drawing, stems, provenance. |
| `tests/test_beatmap.py`, `tests/test_beatmap_ts.py` | 27 tests, and the TypeScript suite (list below). |
| `scripts/g_piece_variants.py` | The per-piece comparison: A, B and B+pin, with `--summary` tables. |
| `scripts/g_export_stats.py` | Exports every chart and summarises the round trip, densities, checks and same-lane gaps per dataset. |

Files changed outside the exporter:
- `src/m2m/cli.py`:
  - the `export` subcommand, plus `run --export DIR` and `--export-stems` (the stems come from
    the run's own `10_stems` directory whose backend is in the chart's provenance);
  - `preview`, `export --preview`, and `audition PKG --map` (a package beside a chart).
- `src/m2m/audition.py`: `render` is split into `overlay()` and `write_mix()`, so a package
  map sounds like a chart tier. Seven chart renders are byte-identical before and after.
- `CLAUDE.md`: four command rows and the code-layout entry.

`spec/` and `bench/BENCHMARK.md` are unchanged; the proposed contract change is a diff file only.

### The format, with a Tier A example

The core, which is all a minimal game needs:
1. Read `manifest.json` and check `format` and the major version.
2. Pick a map from `maps[]`.
3. Play `audio.file` and read `maps/<id>.json`.
4. Each note has `time_ms` (integer, ms since the first sample of the audio file), a `lane`
   (0-based, below `lanes.count`), a `type` (`tap` or `hold`) and, for holds, `end_time_ms`.

Everything else is optional: exact `sample` and `beat`, strength, confidence, piece, pitch,
event id, timing points, beats, sections, energy, checks, hit windows and provenance.

Package of Tier A `song_34` (`tests/fixtures/beatmap/song_34/package/`, exported with
`--audio none`):

```
manifest.json  song.json  maps/
  full.{easy,normal,hard,expert}.json      whole song, 1 lane
  drums.{easy,...}.json                    kit, 5 lanes (kick snare hihat tom cymbal)
  drums.{kick,snare,hihat}.{easy,...}.json pieces, 1 lane each (no tom or cymbal in this song)
  bass.{easy,...}.json                     pitch_rank, 3 to 5 lanes
```

Manifest excerpt:

```json
"timing": {
  "unit": "ms",
  "origin": "time 0 is the first PCM frame of the audio file; no lead-in, no offset",
  "rounding": "round half to even of sample * 1000 / sample_rate",
  "max_rounding_error_ms": 0.5,
  "measured": {"times": 1407, "max_error_ms": 0.496599,
               "within_ms": {"5": 1.0, "10": 1.0, "20": 1.0, "50": 1.0}},
  "sync_reference": "attack_start", "sync_bias_ms": 0
},
"parts": [ ..., {"id": "drums", "tiers": ["easy", "normal", "hard", "expert"],
  "pieces": ["kick", "snare", "hihat"], "timing_p95_ms": 7.7, "timing_measured": true,
  "hit_windows_ms": {"perfect": 28, "great": 58, "good": 98, "miss": 143}, "stem": null}, ...],
"maps": [ ..., {"id": "drums.kick.hard", "file": "maps/drums.kick.hard.json", "sha256": "fa88...",
  "part": "drums", "piece": "kick", "tier": "hard", "level": 7, "difficulty_index": 2,
  "lane_count": 1, "time_basis": "measured", "notes": 36, "holds": 2, "nps": 1.4526,
  "peak_nps": 3.0, "subset_of": "drums.kick.expert", "same_as": null, "checks": {}}, ...]
```

A map's notes, one per line (from `maps/drums.kick.hard.json`):

```json
{"time_ms": 600, "lane": 0, "type": "tap", "sample": 26458, "beat": [0, 0, 1], "event": "e00001", "piece": "kick", "strength": 0.752, "confidence": 0.752, "timing_confidence": 1.0, "on_grid": true},
{"time_ms": 3210, "lane": 0, "type": "hold", "end_time_ms": 3644, "sample": 141561, "end_sample": 160705, "beat": [6, 0, 1], "end_beat": [7, 0, 1], "event": "e00012", "piece": "kick", ...}
```

`song.json` excerpt (138 BPM in 3/4, first beat at 601 ms):

```json
"timing_points": [{"time_ms": 601, "sample": 26488, "beat": [0, 0, 1], "bpm": 138.0,
                   "beat_length_ms": 434.782609, "meter": 3, "meter_denominator": 4}],
"sections": [{"id": "s0", "label": "intro", "start_ms": 601, "end_ms": 3209, ...}, ...]
```

#### Design decisions, and why

| Question | Decision | Reason (precedents in the spec's table) |
|---|---|---|
| Container | A directory with one JSON file per map | Song select reads only the manifest, a map loads on demand, and files diff well. osu! and StepMania also keep one file per difficulty. A zip container is an optional extension. |
| Time unit | Integer ms, rounded half to even, with the exact `sample` and `beat` beside it | Every rhythm game and engine API works in ms. The error of ≤ 0.5 ms is 1/40 of the tightest window (perfect ± 20 ms). Floats would suggest a precision that ms cannot carry and would round differently across languages. Integers compare exactly. The exact sample keeps the pipeline's own timebase for anyone who wants it. |
| Offset | None: 0 ms is the first sample of the shipped audio | osu! and StepMania offsets are a frequent source of sync bugs. Lead-in and latency belong to the game and the player (integration guide). |
| Audio | The canonical FLAC, copied (or verified WAV) | Lossy encoders add delay. The PCM hash ties the package to the chart's timebase. |
| Lanes | `lanes.count`, `scheme` and `names`: drum_kit (5), pitch_rank (3 to 5), single (1) | These are the canonical chart's lanes, and Rock Band and Clone Hero use the same split. A whole-song chart without lanes gets one lane. |
| Note types | `tap` and `hold` (with `end_time_ms`) | These are the only types the pipeline makes. A hold ends at `grid_sample(end_beat)`, the project's convention. |
| Difficulty | `tier`, `level`, `difficulty_index`, `nps`, `peak_nps`, a density curve, `subset_of`, `same_as` | Song select and adaptive difficulty need no map file. |
| Beat grid | `song.json`: tempo anchors, osu!-style `timing_points`, every beat with bar and position, sections, preview, energy | Grid-drawing games need the beats, lighting needs sections and energy, and song select needs the preview. |
| Hit windows | Advisory per part: 20/50/90/135 ms plus the part's measured p95 timing error | A part the pipeline times less precisely (bass, guitar) should not punish the player. |
| Versioning | Semver `format_version`, a `document` type, unknown fields ignored, extensions under `ext` with namespaced keys, a changelog | A reader of 1.x accepts any 1.y. A major bump is the only breaking change. |
| Integrity | SHA-256 of every file in the manifest, the PCM hash of the audio, the canonical chart's hash, byte-identical re-export | The golden packages in the tests are reproduced byte for byte. |

Shipped from the brief's list of future-integration ideas: versioning and compatibility,
namespaced extensions, changelog, published schemas, exact sample and rate, offset convention,
latency guidance, tempo map, timing points, beat and bar lines, sections, preview, energy,
per-note strength, confidence, piece, pitch, event id, exact beat, difficulty data (nps, density
curve, subset relation, identical tiers, holds, suggested windows), optional stems with
checksums, checksums of every file, deterministic output, the Python reference loader, a
conformance suite, golden packages from Tier A, and the integration guide. The TypeScript
reader and the visual preview are described under "Sub-tracks". Left as optional extensions,
with the reasons, in the spec: a zip container, per-part energy, keysounds, lane layouts for
whole-song maps, scroll and visual effects, notes without sound, and lossy audio.

### Ideas tried for the drum-piece maps, with numbers

- **A, filter.** `drums.<piece>.<tier>` holds the notes of `drums.<tier>` whose piece is
  `<piece>`.
- **B, per-piece selection.** The `split_v1` selector (the split profile's parameters, no tier
  pins) is replayed with one drum piece as the instrument. Drum events of the other pieces stay
  in the song, so span and density are measured on the same song. The replay was checked
  first: with all drum pieces it reproduces the chart's `drums.*` notes exactly on all 36 songs
  that have drums.
- **B+pin.** B with the kick's easy tier pinned at 1.5 nps, as the kit's easy tier is.

A piece counts when its hardest tier has at least 16 notes (the presence rule) under that
variant. The columns are:
- *equal*: consecutive tiers with the same events;
- *ratio*: easy notes over expert notes, median over pieces;
- *kick holds, easy (all)*: holds in the kick maps against the holds the kit map gives the
  kick;
- *in kit*: share of a piece map's notes that the kit map of the same tier also plays.

| Dataset | Variant | piece sets | empty maps | equal | ratio | nps easy / normal / hard / expert (median) | kick holds, easy (all) | short gaps | subset of next | in kit |
|---|---|---|---|---|---|---|---|---|---|---|
| user song 1 (150 BPM) | **A** | 3 | 0 of 12 | 4 of 9 | 0.45 | 0.18 / 1.37 / 1.37 / 1.37 | 142 of 142 (348 of 348) | 0 | 9 of 9 | 1.000 |
| | B | 2 | 0 of 8 | 0 of 6 | 0.25 | 0.54 / 0.96 / 1.50 / 2.12 | 49 of 142 (437 of 348) | 0 | 6 of 6 | 0.872 |
| | B+pin | 2 | 0 of 8 | 3 of 6 | 0.63 | 1.05 / 1.34 / 1.71 / 2.13 | 160 of 142 (676 of 348) | 0 | 6 of 6 | 0.870 |
| tier_a (11) | **A** | 15 | 1 of 60 | 17 of 45 | 0.46 | 0.89 / 1.41 / 1.45 / 1.45 | 0 of 0 (10 of 10) | 0 | 45 of 45 | 1.000 |
| | B | 15 | 0 of 60 | 0 of 45 | 0.26 | 0.38 / 0.65 / 0.98 / 1.42 | 0 of 0 (173 of 10) | 0 | 45 of 45 | 0.890 |
| | B+pin | 15 | 0 of 60 | 15 of 45 | 0.26 | 1.09 / 1.41 / 1.45 / 1.45 | 0 of 0 (190 of 10) | 0 | 45 of 45 | 0.858 |
| tier_a_struct (6) | **A** | 18 | 1 of 72 | 16 of 54 | 0.46 | 0.67 / 1.37 / 1.41 / 1.41 | 48 of 48 (58 of 58) | 51 | 54 of 54 | 1.000 |
| | B | 18 | 0 of 72 | 0 of 54 | 0.25 | 0.37 / 0.63 / 0.95 / 1.34 | 26 of 48 (318 of 58) | 2 | 54 of 54 | 0.892 |
| | B+pin | 18 | 0 of 72 | 12 of 54 | 0.29 | 1.11 / 1.23 / 1.37 / 1.37 | 54 of 48 (366 of 58) | 10 | 54 of 54 | 0.865 |
| tier_b_slakh_split (20) | **A** | 48 | 2 of 192 | 29 of 144 | 0.55 | 0.61 / 0.84 / 1.02 / 1.09 | 44 of 44 (355 of 355) | 0 | 144 of 144 | 1.000 |
| | B | 42 | 0 of 168 | 0 of 126 | 0.26 | 0.30 / 0.52 / 0.80 / 1.10 | 22 of 38 (538 of 335) | 0 | 126 of 126 | 0.909 |
| | B+pin | 44 | 0 of 176 | 27 of 132 | 0.31 | 0.57 / 0.73 / 0.95 / 1.11 | 96 of 44 (784 of 355) | 0 | 132 of 132 | 0.895 |
| tier_a_808 (5) | **A** | 10 | 0 of 40 | 7 of 30 | 0.26 | 0.94 / 2.11 / 3.02 / 3.72 | 24 of 24 (36 of 36) | 29 | 30 of 30 | 1.000 |
| | B | 10 | 0 of 40 | 0 of 30 | 0.25 | 0.94 / 1.62 / 2.52 / 3.58 | 10 of 24 (143 of 36) | 29 | 30 of 30 | 0.876 |
| | B+pin | 10 | 0 of 40 | 7 of 30 | 0.38 | 1.40 / 2.02 / 2.73 / 3.58 | 29 of 24 (200 of 36) | 29 | 30 of 30 | 0.858 |

What the numbers say:

- **B's ladder is better.** No two tiers are equal, and easy is a steady quarter of expert,
  where A repeats tiers in 20 to 44 % of pairs. This is A's real weakness: the kit's tiers
  differ by adding other pieces, so one piece can be complete from `normal` up (user song 1 kick:
  215 notes in normal, hard and expert). Its easy tier can also be tiny or empty: the kit's easy
  tier plays snare and cymbal first and rarely the hi-hat.
- **B loses pieces and the human's holds.** Its presence rule runs per piece, so user song 1's snare
  (22 notes in expert) gets no maps, and Slakh loses 6 piece sets. Its kick easy tier keeps only
  49 of the 142 808 holds the kit's easy tier plays on user song 1. Its holds are its own: more in
  total, but other notes. Over all tiers, 9 to 13 % of B's notes are not in the kit map of the
  same tier, so a player who switches between the kit view and a piece view sees different
  songs.
- **Pinning (B+pin) brings back A's flaw.** The pinned kick easy tier reaches the kick's whole
  density, so tiers repeat again (user song 1 kick: 215 in every tier).
- Short gaps are the same in A and B except on tier_a_struct `edm`. There A's snare expert
  plays the kit's 32nd-note snare roll (42 gaps under 60 ms), which B's lower density target
  drops. The roll is in the kit map too, and it is the expert tier's choice.

**Winner: A.** It is the only variant that keeps the kit map's and the human's choices: a
partition, every hold, every piece, the same times. It also needs no contract change.

Two cheap mitigations of A's ladder ship with it:
- `same_as` in the manifest names the next tier when the notes are identical (time, lane, type
  and end), so a game can show one of the two. It counts fewer equal pairs than the table above
  (user song 1 pieces 2 of 9, Tier A 13 of 45, struct 15 of 54, Slakh 22 of 144, 808 5 of 30),
  because the kit makes the same kick a hold in easy and a tap in expert.
- `--min-piece-notes` (16) leaves out pieces too sparse to play alone, with a notice in the
  manifest.

**The loser is not selectable in the exporter.** A selection made in the exporter would put a
second selector outside the selector stage. Per-piece charts must be canonical, so B needs a
chart field `piece`. The exact diff is in `docs/tracks/G/piece-charts-contract.diff`:
- `spec/FORMAT.md`: the field, `(instrument, piece, tier)` unique, and I9.
- The schema: `piece` with the five classes.
- `validate_chart.py`: a piece chart is a drums chart, its events (merged ones included) are of
  that class, and `(instrument, piece, tier)` is unique.

I applied the diff to a scratch copy of `spec/`. There, the contract tests pass (19), all 21
existing charts tried still validate, a kick-only chart built from song_34 validates, and the
three new errors fire on bad input. If the coordinator adopts it, a selector option can write
`drums.<piece>.<tier>` charts. The exporter would then export them as they are, and the filter
would remain the default.

### Round trip (invariant 4)

Exported with defaults from the current `split` charts (flac items) plus user song 1 at 150 BPM. A
"time" is every start and end of a note plus every time in `song.json`, compared with the
exact `sample * 1000 / sample_rate`.

| Dataset | Songs | Maps | Times | Largest error | Within 5 / 10 / 20 / 50 ms |
|---|---|---|---|---|---|
| user song 1 | 1 | 28 | 9,201 | 0.500 ms | 100 % / 100 % / 100 % / 100 % |
| tier_a | 11 | 148 | 10,424 | 0.499 ms | 100 % / 100 % / 100 % / 100 % |
| tier_a_struct | 6 | 144 | 35,504 | 0.499 ms | 100 % / 100 % / 100 % / 100 % |
| tier_b_slakh_split | 20 | 576 | 60,938 | 0.499 ms | 100 % / 100 % / 100 % / 100 % |
| tier_a_808 | 5 | 100 | 7,232 | 0.499 ms | 100 % / 100 % / 100 % / 100 % |

Every map of all 620 canonical charts has the chart's note count. The exporter drops and adds
nothing. Each manifest records its own measurement under `timing.measured`.

### Playability

Thresholds:
- `short_gap` fires under 60 ms after a tap on the same lane. That is a 32nd note at 125 BPM,
  about the fastest repeat a finger plays cleanly on one key.
- A hold counts as released when the next note is less than 60 ms after its end.
- "Inside a hold" is decided on beats: the note's `beat` is before the hold's `end_beat`.

Maps where each check fired (occurrences in brackets):

| Dataset | Maps | empty | short_gap | note_in_hold | hold_release (info) | outside_audio |
|---|---|---|---|---|---|---|
| user song 1 | 28 | 0 | 1 (8) | 0 | 17 (954) | 0 |
| tier_a | 148 | 25 | 1 (1) | 0 | 14 (220) | 0 |
| tier_a_struct | 144 | 1 | 8 (178) | 0 | 18 (287) | 0 |
| tier_b_slakh_split | 576 | 5 | 22 (98) | 0 | 169 (1,042) | 25 |
| tier_a_808 | 100 | 0 | 9 (87) | 0 | 24 (105) | 19 |

`lane_overlap` and `degenerate_hold` never fire. Same-lane gaps after a tap, kit and part maps
(piece and whole-song maps repeat their notes):

| Dataset | Tier | gaps | < 40 ms | < 60 ms | < 100 ms | smallest |
|---|---|---|---|---|---|---|
| user song 1 | hard / expert | 949 / 1,388 | 0 / 1 | 0 / 8 | 27 / 128 | 65.8 / 33.2 ms |
| tier_a | hard / expert | 1,154 / 1,540 | 0 / 0 | 0 / 1 | 0 / 1 | 112.7 / 43.9 ms |
| tier_a_struct | hard / expert | 3,973 / 5,421 | 0 / 1 | 0 / 53 | 20 / 221 | 87.6 / 34.4 ms |
| tier_b_slakh_split | hard / expert | 9,725 / 16,412 | 0 / 40 | 0 / 94 | 26 / 380 | 73.0 / 11.6 ms |
| tier_a_808 | hard / expert | 798 / 1,036 | 0 / 0 | 0 / 29 | 6 / 107 | 93.5 / 49.5 ms |

Easy and normal have no gap under 150 ms anywhere.

- **Empty maps.** 24 of the 25 on Tier A are the whole-song maps of the five click tracks (no
  events in the split profile) and soft_attack (the selector picks none). The other is a piece
  easy tier. Slakh's five are vocals tiers and piece easy tiers.
- **short_gap.** Only expert, 0.3 % of gaps:
  - a 32nd-note snare roll at 126 BPM (tier_a_struct `edm`, gaps of 58 to 60 ms);
  - hi-hat 32nds at 130 BPM (tier_a_808 `layered_130`);
  - guitar and piano notes 11.6 ms apart on Slakh Track00003.
- **note_in_hold.** It fired in 46 maps when "inside" was decided on times with a 10 ms margin
  (piano, guitar, bass, drums, vocals; all `time_basis: measured`). In every case the next note
  was on or after the hold's end beat but sounded 10 to 30 ms before it: a release, not an
  overlap. Deciding on beats removed every one, and no note lies inside a hold by beats.
- **hold_release.** About an 808 or a sustained bass ending on the next note. The guide asks
  the game to accept the next press as the release.
- **outside_audio.** All 44 maps are a last hold whose `end_beat` lies past the end of the
  audio (no note starts outside it). This comes from 103 canonical events (4 on tier_a_808, 99
  on Slakh, 14 of them used as holds), with a median overrun of 36 ms and a maximum of 163 ms.
  The exporter reports it and does not clamp (invariant 2). The guide says to clamp at playback.

### Sub-tracks

Two workmux sub-agents, briefed with the invariants and the privacy rule, at most two at once:

- `track-g-preview` (report `docs/tracks/G-preview.md`, merged): something to check by ear
  and eye.
  - **`m2m audition PKG --map ID`** renders any map of a package, drum pieces included, as a
    click overlay with the chart audition's sound. Clicks sit at the exact `sample` (or within
    0.5 ms for `--detail core`). It refuses audio whose PCM does not match the manifest.
    - Tested: `full.expert`, `drums.hard` and `bass.expert` render sample-identical to
      `m2m audition chart.json --tier <id>`.
    - `drums.kick.hard` renders identical to the kit map cut down to its kicks, 808 holds
      included.
  - **`m2m preview PKG`** (or `m2m export ... --preview`) writes `preview.html`, one
    self-contained page with no network access (about 36 bytes per note). It has a map picker
    with nps and check badges, a note highway with beat and bar lines and sections, an overview
    strip, the checks with clickable examples, and optional note clicks.
    - Opened from disk it uses the audio element's clock and says its sync is approximate.
    - With the audio file loaded into the page it schedules music and clicks on one Web Audio
      clock at exact frames, after checking the decoded PCM against `pcm_sha256`.
    - Its logic is tested under Node with a stubbed DOM: every click lands on its note's frame.
  - **No browser was available, so the page has never been rendered or heard.** The human's
    first check is to export a Tier A song with `--preview`, load `audio.flac`, pick
    `drums.kick.expert` and turn on clicks. They should sound like
    `m2m audition PKG --map drums.kick.expert`.
  - Its proposal 1 was adopted: a re-export removes `preview.html` and `audition_*.flac` of the
    old package, the CLI writes the page again, and the spec says unlisted files are not part of
    the package. Proposal 4 too: the integration guide points at `preview.js` as a worked
    example of one-clock scheduling. Half speed and stem solo were not built.
- `track-g-ts` (report `docs/tracks/G-ts.md`, merged): the TypeScript reader in
  `docs/formats/m2m-beatmap/reference/typescript/`.
  - It has no dependencies and no build step, and Node 22.18+ runs it as is. The core
    (`m2m-beatmap.ts`, `tempo.ts`) uses no engine API: file access and SHA-256 are injected,
    and the exact tempo map uses BigInt rationals.
  - All 13 conformance cases pass, including every `core_sha256`. The tempo arithmetic
    reproduces every beat line, timing point and note sample of the golden packages.
  - `tsc --strict` passes against the ES2022 libraries only.
  - A mutation check (five planted bugs) shows the suite catches each one.
  - `tests/test_beatmap_ts.py` runs the suite under pytest when Node is on the PATH (it is,
    inside `direnv exec`) and skips otherwise.

  Its proposals were adopted, in both readers, the spec and the suite:
  - non-integer times are refused, not truncated;
  - every refusal of the Python reader is a `BeatmapError`;
  - manifest paths must be relative, use `/` and contain no `..`;
  - note `type` is closed in 1.x;
  - `lanes.count` must be at least 1;
  - each reject case carries a machine-readable `reason`;
  - four new cases: `tap_with_end` (ok), `fractional_time`, `unknown_note_type` and
    `path_escape` (reject).

### Tests (`tests/test_beatmap.py` 27, `tests/test_beatmap_preview.py` 21, `tests/test_beatmap_ts.py` 1)

- Golden packages are reproduced byte for byte.
- Round trip within 0.5 ms, and 100 % within 5/10/20/50 ms.
- Every exported document passes the strict schemas, and the published schemas equal the
  package copies.
- Piece maps partition the kit map.
- `subset_of` counts merged events, and `same_as` holds exactly when the notes are identical.
- Conformance cases are accepted, or rejected at the right stage for the stated reason, and a
  future minor version passes the open schema. The loader refuses malformed input only with
  `BeatmapError`. The TypeScript suite runs from pytest.
- Unit tests of each check, including the beat rule.
- Statistics, and half-even rounding.
- Audio copy and WAV, energy, and stems (wrong length left out, uncharted stems flagged).
- Preview and package audition: see the preview sub-track above (21 tests, Node harness
  included).
- Refusal of a foreign directory (and removal of the stale preview and auditions on
  re-export), core detail, the CLI, and a single lane for charts without lanes.

### How to reproduce

```bash
# A per-track work cache (hard links: the lattice stage overwrites shared caches).
cp -al shared/cache/split/work shared/cache/track_g/work

# Current split charts, flac items only (stems come from the cache; no separation runs).
for ds in tier_a tier_a_struct tier_b_slakh_split tier_a_808; do
  python - "$ds" <<'PY' | while read -r case file; do
import json, sys
idx = json.load(open(f"shared/datasets/{sys.argv[1]}/index.json"))
for it in idx["items"]:
    if it["variant"] == "flac":
        print(it["case"], f"shared/datasets/{sys.argv[1]}/{it['file']}")
PY
    m2m run "$file" --out "shared/cache/track_g/charts/$ds/$case" --profile split \
      --work shared/cache/track_g/work -q
  done
done

# Arguments: NAME=CHART for user song 1 (private: results stay under shared/) and every chart.
args="user song 1=shared/cache/phase3/user_song_1_split_bpm150/chart.json"
for d in shared/cache/track_g/charts/*/*/; do
  args="$args $(basename "$(dirname "$d")")/$(basename "$d")=$d/chart.json"
done

# Round trip, densities, checks and gaps (packages without audio).
python scripts/g_export_stats.py $args --out shared/cache/track_g/pkgs

# Piece-map variants A, B, B+pin, then the tables above.
python scripts/g_piece_variants.py $args --out shared/cache/track_g/pieces/all.json
python scripts/g_piece_variants.py x --out shared/cache/track_g/pieces/all.json --summary

# Tests and golden packages.
pytest tests/test_beatmap.py
python -m m2m.beatmap.conformance --write   # only after a deliberate format change

# By ear and eye, on a Tier A song.
m2m export shared/cache/track_g/charts/tier_a/song_34/chart.json --out shared/cache/track_g/song_34_pkg --preview
m2m audition shared/cache/track_g/song_34_pkg --map drums.kick.expert   # writes audition_drums.kick.expert.flac
```

### Open questions and notes for the coordinator

1. **Contract diff for per-piece charts** (`docs/tracks/G/piece-charts-contract.diff`). It is
   only needed if a selector should choose drum pieces by their own density targets. The
   filter is enough for 1.0.0.
2. **`end_beat` past the end of the audio** on 103 events (Slakh and tier_a_808), up to
   163 ms. The stage that sets note ends (track E's lengths, the lattice) could stop at the
   last sample. The validator does not check it today.
3. **soft_attack and the click tracks have empty whole-song charts under `split`.** The
   exporter reports `empty`. It is worth knowing if the game gets such songs.
4. **Licences.** Several models in `provenance.models` are non-commercial. This is fine for the
   human's private game, and is to be revisited before anything is shared. The package carries
   every licence.
5. User song 1: only aggregate statistics appear here. Its package and per-song outputs stay in
   `shared/cache/track_g/`.
