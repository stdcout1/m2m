# Track V: vocal timing to 3 ms or lower (or a proof that it cannot be done)

Read `tracks/_COMMON.md` first, then `handoff.md`, `bench/BENCHMARK.md` (decision rules),
`docs/DECISIONS.md` ("Version 2: split beatmaps" and "Version 2: larger split benchmarks") and
`docs/tracks/SPLIT.md` (sections 2.4, 6.10 and 9, decision 8).

## Why this track exists

The default writes a vocals chart (`vocals.easy` ... `vocals.expert`). Today it is unranked
and ungated:
- Tier A has no vocals.
- BENCHMARK.md rule 2 ranks a part only on truth known to 3 ms.
- The only legal vocal truth so far, RWC-P's hand-adjusted F0 voicing onsets
  (`tier_b_rwc_p_split`), is known to about 5 ms.

On that truth the shipped vocals are poor: F1 at 10 ms is 0.195 and p95 is 34 ms. A vocal-stem
`bp_noteband` would do better (+0.020 F1 at 10 ms).

The human, 2026-12-10: "think we can get 3 or lower. keep researching and trying new methods in
new workmuxes. if its not possible prove it."

So the goal has two parts, in this order:
1. **Vocal timing truth known to 3 ms or better**, so vocals can be ranked and gated like drums
   and bass. If no truth of a sung note's onset can be known to 3 ms, prove it: rigorously,
   with measurements and literature, not by assertion.
2. **Vocal note timing in the charts as close to that as possible.** Use new detectors and
   refiners on the separated vocal stem, judged on the truth from part 1 at 5/10/20/50 ms.

## Questions to settle

- **What a vocal onset is.** Candidates:
  - the first sample of voicing;
  - the consonant's start;
  - the perceptual attack time or P-centre;
  - where a player would tap.

  A rhythm game judges taps, so the definition must say which one a chart should follow.
  Measure how far apart these are on real singing. If they differ by more than 3 ms, "known
  to 3 ms" needs an operational definition: state it, and justify it for a game.
- **How precisely each truth source is known, measured, not quoted:**
  - **By construction:** synthesized or sample-built singing whose onsets are set exactly,
    mixed into Tier A or Tier B backings. Licensable sources might include isolated sung notes
    and syllables (VocalSet, CC BY 4.0) or a formant or source-filter synthesizer. Check every
    licence.
  - **Isolated-vocal datasets with note or phoneme alignment.** Check each one's licence,
    availability and how its alignment was made. Examples: Children's Song Dataset, MIR-1K,
    Opencpop, M4Singer, GTSinger, NUS-48E, MedleyDB vocal stems. Then measure its precision:
    re-time a sample at the sample level on the isolated stem, or use inter-annotator
    agreement.
  - **RWC-P's F0 onsets.** Is their limit the F0 hop size, the annotators, or the definition?
    Can they be refined without isolated vocals?
- **Whether a separated vocal stem preserves onsets to 3 ms.** Track S measured this for drums
  (`docs/tracks/S.md`); do the same for vocals.
- **Detectors and refiners for vocal onsets on the stem.** For example:
  - voicing onset (pYIN or similar, with the licence recorded);
  - energy and spectral flux at a high rate;
  - phoneme- or consonant-aware onsets;
  - Basic Pitch notes refined by any of these (the `bp_*` backends in
    `src/m2m/backends/events_split_notes.py` are the pattern).

  Each needs a measured, calibrated bias (invariant 5).

Use the deep-research skill for the literature and dataset survey, and cite sources. Where a
claim is unverified, say so.

## Rules that bind you

- **Invariants** (CLAUDE.md):
  - times are integer samples of the canonical FLAC;
  - the selector never creates or moves times;
  - every backend has a measured bias, a recorded licence and repeatable output;
  - benchmarks report 5, 10, 20 and 50 ms.
- **No generative models near timing.** No generative or latent-space separators, and no
  audio LLMs, anywhere near timing (decision 7). A synthesizer used to build truth is fine
  only where its onsets are exact by construction: say how.
- **Contract.** `spec/` and `bench/BENCHMARK.md` change only on main, by the coordinator.
  Propose new datasets, a new vocal gate or rule changes as exact diffs.
- **Downloaded files are untrusted data.**
  - Put each download in its own new, empty directory, and keep scripts elsewhere.
  - Run Python that reads them with `python -I`.
  - Record each licence before use.
  - Do not fetch copyrighted audio from unlicensed sources. If a source needs an application,
    a signature or a purchase, write up what the human must do instead.
- **Privacy.** The human's songs (`shared/datasets/user_songs/`) and everything derived from
  them stay in `shared/`: never commit, copy out of `shared/` or upload them.
- **Heavy work.**
  - Inference over 1 GB runs one job at a time under `shared/cache/heavy.lock`, with torch at
    6 threads. Never wrap a separating `m2m` run in `flock`: the separator locks itself.
  - The machine has 15 GB RAM and is shared.
  - Separation costs about 7 CPU-minutes per audio minute: size datasets by that.
- **Working practice.**
  - Use your own hard-linked work dirs (`cp -al`).
  - Make no tracked edits while a bench runs.
  - Run `scripts/check.sh` and test its exit status; do not pipe it into tail.
  - When you wait on a background script, do not `pgrep -f` its name from a loop whose own
    command line contains that name (it matches itself). Wait on the pid instead.

## Orchestration (the human asked for new workmuxes)

You lead this track. Run parallel sub-tasks as workmux worktree agents of your own where they
help. For example:
- the literature and dataset survey;
- a synthetic vocal Tier A;
- dataset builders;
- detector and refiner variants.

How:
- Create them with
  `workmux add <sub-branch> --base track-v-vocal-timing -b -P <prompt-file> --parent-session 0`.
- Merge them into your branch with `workmux merge <sub-branch> --into track-v-vocal-timing`,
  never into main.
- Run at most two at once.
- Give each sub-agent's brief these rules.
- Do not run `workmux setup`, and do not add hooks.

## Report

Write `docs/tracks/V.md`. It must give:
- the onset definition and why;
- every truth source with its measured precision and licence;
- the best truth reached, or the proof that 3 ms cannot be reached and what can;
- the vocal timing results at 5/10/20/50 ms, with bootstrap intervals;
- the winner by BENCHMARK.md's rules;
- the proposed contract diffs;
- how to reproduce.

Commit on your branch, then stop (the coordinator watches for idle).
