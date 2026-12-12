# Track U: the human's rock recordings

You are track U. Read `CLAUDE.md`, `handoff.md` and `tracks/_COMMON.md` first. Report to the
coordinator in `docs/tracks/U.md` on your branch, then stop. Keep that file short and structured.

## Why

Track B built `m2m.tier_b_user_rock`: GigaMIDI files aligned (`m2m.align`) to the human's
recordings of the rock shortlist, which give note truth on real rock recordings. It is in
`bench/BENCHMARK.md` as `tier_b_user_rock` (truth `truth.aligned_midi`, scored at 20 and 50 ms
only). The recordings have now arrived. This is our first score of the default on real rock
recordings with note-level truth.

## What is there

- **The recordings:** 18 MP3s from the human's own folder `./mp3/` (git-ignored, `c38434f`).
  They are hard-linked into `shared/datasets/user_songs/rock/`, beside a `pairs.json`
  (file → shortlist md5). 16 of the pairs matched by title. The coordinator paired
  "Satisfaction" and "Another Brick In The Wall" by hand.
- **Most are covers, not the original recordings:** karaoke and instrumental re-recordings
  (White Knight, Roq Star, Albert 2 Stone, Dohn Joe and others), three 8-bit chiptune Bowie
  covers, an orchestral Streets of Philadelphia, and a Moby Dick intro/outro rough mix.
- **The audio is private:**
  - Never commit it, copy it out of `shared/`, or upload it.
  - The same goes for anything that contains it: renders, clips, stems.
  - Leave `./mp3/` itself alone.

## 1. The builder rejects 48 kHz recordings

`python -I -m m2m.tier_b_user_rock build` stops on the first file:
`8-Bit Arcade - Queen Bitch.mp3: 48000 Hz; the renders are 44100 Hz`. All 18 files are 48 kHz.
The aligner functions take a rate. The render (`tier_b_gigamidi.render`, which uses the module's
`SR`) and the builder's own `tg.SR` uses do not.

Fix it **without resampling the canonical audio** (invariant 1):
- The canonical FLAC keeps the recording's rate, and every truth time is a sample of it.
- Preferred: render R at the recording's rate, so one clock runs from the MIDI to the truth.
- If that is too invasive: align on a resampled analysis copy and convert each time exactly to
  canonical samples. Then put every later use at the canonical rate:
  - tempo anchors and `display_bpm`;
  - the `Snapper`;
  - durations;
  - `place_onsets` and refinement.
- Test it: the aligner's render benchmark (`m2m.align_eval render`) on a few songs at 48 kHz
  matches its 44.1 kHz precision.
- Bump `BUILDER_VERSION`. Keep Tier A and the other Tier B builders byte-identical; their
  tests show it.

## 2. Build the set

- Build into `shared/datasets/tier_b_user_rock/`.
- Report per song:
  - accepted or rejected, with `align.accept`'s reason and the main diagnostics;
  - notes per part.
- Do not loosen `align.accept` to let more songs in. A rejected arrangement is a finding.
- Check the accepted alignments without reading note lists into your context: use structural
  summaries such as the map's slope range, local-pass lags and the match rate of onsets.
- For 3 accepted songs (pick varied ones), cut clips for the human to judge the truth by ear:
  - 15 s of truth clicks (drums alone, then every part) over the recording;
  - looped twice;
  - music about 15 dB under the clicks;
  - clicks as 25 to 40 ms tone bursts at about −3 dBFS;
  - peak-normalised to −1 dBFS;
  - plus a clicks-only file;
  - saved under `shared/cache/ear_check/<date>/user_rock_truth/`.

  Report peak and RMS, and what to listen for at which second.

## 3. Score the default on it

- Bench the default (`split`) on the built set:
  `m2m bench --profile split --dataset shared/datasets/tier_b_user_rock --track U --variant default`.
  Check the bench's own options first.
- **Separation is heavy:**
  - The separator takes `shared/cache/heavy.lock` itself. Never wrap `m2m` in `flock`.
  - Start only with at least 3 GB of memory available.
  - Track H is running held-out separations under the same lock, so yours queue behind its.
  - Use your own work dir. Never point at another track's.
- Then run selection-only variants with `--reuse-work`, which reuses the cached stages:
  - `split_keys_v7` (the 4-key charts before the osu! winner);
  - `split_onset_gap_piano` (the parts before guitar's and vocals' gaps);
  - once track C's pool change is on main, the new `split` against the profile that keeps the
    old whole-song pool. Rebase first; the coordinator will tell you.
- **Report**, per part and per drum piece:
  - F1, precision and recall at 20 and 50 ms, the tolerances this truth supports;
  - 5 and 10 ms too (invariant 6), marked as finer than the truth's precision;
  - with intervals across songs.
- Compare with the same parts on the GigaMIDI rock renders, if a bench of them exists in
  `shared/results/`. Say what is lost going from renders to real recordings, and which part
  loses most.
- Name the worst part and the likeliest stage to blame: separation, events or selection. Use
  per-stage evidence from the bench's per-item detail.

## Rules

- `spec/` and `bench/BENCHMARK.md` are the coordinator's. Send any diff in your report.
- Run `scripts/check.sh > log; rc=$?` before your last commit and report the exit status.
- No tracked edits while a bench or check.sh runs in your worktree.
- End commit messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
