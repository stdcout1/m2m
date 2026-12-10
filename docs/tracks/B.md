# Track B: every genre with equal benchmarks, rock and band first-class

Brief: `tracks/B-band-genres.md`. Status 2026-12-10: **early deliverable for track C** (rendered
rock songs). The full report follows when the per-genre benchmarks have run.

## Early deliverable: five rendered rock songs for track C

Track C asked for a few rock songs to audition its whole-song rules. Five whole songs from the
human's rock shortlist are rendered, each with every part's exact note truth:

| id | artist | title | length | SoundFont | truth events per part | tight / all | LMD-matched |
|---|---|---|---|---|---|---|---|
| `5638e191461f` | AC/DC | Highway to Hell | 187 s | GeneralUser GS | bass 219, drums 451, guitar 1,782, other 329 | 2,329 / 2,781 | yes |
| `4f26469a547f` | Aerosmith | Walk This Way | 199 s | FluidR3 GM | bass 1,648, drums 1,248, guitar 2,078 | 4,649 / 4,974 | no |
| `eaa5802b0cf6` | Creedence Clearwater Revival | Proud Mary | 200 s | GeneralUser GS | bass 795, drums 1,537, guitar 6,403, piano 1,080, other 821 | 10,516 / 10,636 | no |
| `d245dc86a385` | Creedence Clearwater Revival | Fortunate Son | 133 s | GeneralUser GS | bass 426, drums 1,164, guitar 1,086, other 1,038 | 3,714 / 3,714 | no |
| `d14a7883c655` | Pink Floyd | Another Brick in the Wall (Part 2) | 223 s | FluidR3 GM | bass 237, drums 1,459, guitar 1,863, other 185 | 3,671 / 3,744 | yes |

- **Where:** `shared/datasets/tier_b_rock_whole/` (301 MB), laid out like Tier A, so
  `m2m bench --dataset shared/datasets/tier_b_rock_whole` and `m2m run <id>/mix.flac` work. Per
  song:
  - `mix.flac`: 44.1 kHz, 16-bit stereo;
  - `stems/<part>.flac`: drums, bass, guitar, piano, other. They sum to the mix (residual
    −76 dB, the 16-bit rounding), so `--oracle stems` gives the true parts;
  - `truth.chart.json`: the MIDI's tempo map (exact) and one event per note-on;
  - `truth_detail.json`: each event's attack rise and instrument;
  - `case.json`: SoundFont, instruments, levels, room and counts.
- **Checked:** `m2m bench --profile dsp_only` on Fortunate Son reads the set end to end:
  - BPM error 0.002, offset 1.0 ms, every true beat within 10 ms;
  - event timing p95 2.1 ms.
- **Not real singing.** A track named as the vocal melody (Highway to Hell's harmonica-patch
  "Vocal") is rendered with its own General MIDI program and counted as `other`
  (`vocal_line_tracks` in case.json). Pitch bends are not rendered: guitar bends play at the
  written note.
- **Licence: non-commercial research only.** GigaMIDI is CC BY-NC 4.0 and gated. Never commit
  this audio or copy it out of `shared/`.
  - FluidR3 GM is MIT.
  - GeneralUser GS 2.0.3 allows use in music without restriction, but its author cannot vouch
    for every sample's origin.
- **Pairing:** all five are on the human's shortlist, so when the human's recordings arrive
  each will have a rendered twin of the same arrangement.

### How the truth is exact

The usual tools are not exact:

- FluidSynth and most real-time synthesizers start a note at the next 64-sample block, up to
  1.45 ms late, varying note by note.
- Slakh times a whole stem by one measured constant, which leaves legato bass and guitar loose:
  on Highway to Hell the bass's constant comes out at 28 ms by the flux-peak fallback.

What this track does instead:

- **Its own renderer.** `src/m2m/sf2.py` is a SoundFont 2 reader and renderer in numpy. A note
  sounds from its exact MIDI time, to a fraction of a sample; a test checks this at four
  fractional starts.
- **Each note timed on its own.** The builder renders every note again alone. Its time is its
  attack start: the first sample whose trailing 1 ms RMS reaches 10 % of its peak. That is
  SPLIT's definition, applied note by note instead of as a per-stem constant.
- **Tight and soft notes.**
  - A note whose running peak rises from 10 % to 50 % within 25 ms is `truth.render` (tight).
  - Slower swells (strings, pads, some distorted guitars and low bass notes, whose amplitude
    builds over 20 to 50 ms) are `truth.render_soft`. Their onset is ambiguous by more than
    about 10 ms, so they are left out of the tight metrics.

### Code (this commit)

- `src/m2m/midifile.py`: a MIDI reader with each channel's state at every note (program, kit,
  volume, pan), and the sustain pedal.
- `src/m2m/sf2.py`: the SoundFont reader and renderer.
- `src/m2m/tier_b_gigamidi.py`:
  - `catalogue`: whole songs per genre, under the human's rock filter;
  - `build`: per-genre benchmark sets;
  - `whole`: these audition songs.
- `tests/test_tier_b_gigamidi.py`.

Reproduce: `python -m m2m.tier_b_gigamidi whole 5638e191461ff185edb629497ee9f875
4f26469a547f8792b0659463312699f6 eaa5802b0cf689926f9fb2d4872bf13a
d245dc86a385b042ec2921ade9ef7321 d14a7883c6551a6f0db8c27beb73b9b1 --genre rock --out
shared/datasets/tier_b_rock_whole` (about 12 minutes on one core). Needs the SoundFonts in
`shared/models/soundfonts/`; `SOUNDFONTS` in the builder gives their sources and SHA-256.

## What comes next (plan)

Running now, in the background: the catalogue, then the five per-genre sets of items 1 and 2
below (CPU only, no models, about 1 GB; `tier_b_gigamidi build`, into
`shared/datasets/tier_b_{rock,rock_live,pop,electronic,rap}/`).

1. **Per-genre sets, one method:** rock, pop, electronic and rap, 25 excerpts of 60 s each
   (the coordinator prefers 60 s; 2026-12-10), from GigaMIDI's curated styles.
   - Whole songs only: at most 4 per artist.
   - Every file in the Lakh MIDI Dataset's matched set is left out: Slakh2100 rendered those
     files byte for byte (all 171 local Slakh songs are in GigaMIDI under their Lakh md5), and
     Basic Pitch trained on Slakh.
   - Pop and rap are the limits: their whole songs with drums and bass come from 14 and 11
     artists.
2. **`rock_live`:** 25 rock songs whose drums were played in by hand. 90 eligible rock files
   have most drum onsets off any 32nd or 32nd-triplet grid, typically 14 to 24 ms from the
   16th. Their notes are still exact, so this measures rock's main risk (off-grid notes, drift
   without a click) at 5 and 10 ms, which RWC-P's loose MIDI cannot.
3. **Benchmarks** on true and separated stems, whole-song and per-part charts, at 5/10/20/50 ms
   with bootstrap intervals. Run from a detached worktree, so this branch stays editable.
4. **Rock's losses and fixes,** then a MIDI-to-recording aligner for the human's shortlist
   recordings, with its precision measured on rendered songs with a known warp.

## Status, 2026-12-10 evening (interrupted: usage limit)

Done and committed:
- Per-genre sets rebuilt at 60 s: `tier_b_rock` and `tier_b_pop` (25 × 60 s each, 0 LMD-matched;
  `python -I -m m2m.tier_b_gigamidi stats DATASET`); rock_live, electronic and rap are building.
- `truth.render_soft` and `truth.aligned_midi` are loose in splitmetrics; `split_bench.py run
  --results-track B`; `split_bench.py parity` (sets side by side, own-song bootstrap, whole-song
  note precision from the kept charts).
- The aligner (`m2m.align`), its evaluation (`m2m.align_eval render|rwc|mismatch`) and the builder
  for the human's recordings (`m2m.tier_b_user_rock build`), tested end to end on a warped render.
  First numbers (not final): on renders with 8 ms per-note jitter, drums within 5/10/20/50 ms
  0.64/0.78/0.90/0.97 after refinement; pitched parts take the map (guitar 0.28/0.52/0.82/0.93,
  bass 0.21/0.39/0.67/0.96). On RWC_P037 the map puts AIST's beats within 20 ms 81 % and 50 ms
  97 %; vocals against AIST F0 onsets 51 % within 20 ms against Balke's aligned MIDI 59 %.
  So the aligned truth stays loose (20 and 50 ms), as planned.

Left:
- Benches (queue from the detached worktree `.worktrees/track-b-bench` at 638d00c): rock and pop
  with true stems, then rock_live, electronic and rap with true stems, then rock and pop separated.
  Results under shared/results/B/. SPLIT's `split` results at de07f9c (same chart code) serve for
  Slakh, RWC-P and Tier A.
- Calibrate `align.ACCEPT` (contrast limits) from `align_eval mismatch` and the RWC-P run, then
  rerun `align_eval render` (jitter 8 and 0, cut) and `rwc --n 10` on the final code (renders
  cached in shared/cache/track_b_align).
- The parity table, rock's losses, impossibilities, contract diffs and reproduction sections.
