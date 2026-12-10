# Track V: vocal timing to 3 ms (status: in progress, 2026-12-10 18:15)

Interrupted by a usage limit before the final report. This note says what is done and what is left.

## Done
- **Literature and dataset survey.** Notes are in `docs/tracks/V/research_notes/`. The report
  is `docs/tracks/V/reports/Vocal onset timing truth.md`. Findings:
  - No published truth of a real sung onset is known to 3 ms.
  - Singers, accompanists and tappers converge on the vowel onset.
  - RWC-P's AIST F0 is a 10 ms grid with an undocumented frame convention.
- **Onset definition (the lead's decision).** The chart time is the vowel onset under a named
  relative-level criterion:
  - the vowel band's (400–3000 Hz) voiced power first reaches 10 dB below the attack peak
    (Vos & Rasch 1981 put the perceived onset 7–15 dB below the maximum);
  - a legato note is timed at its pitch-transition midpoint.
- **Sub-task truth** (branch `track-v-truth`, report `docs/tracks/V/truth.md` there; not merged
  yet). It holds:
  - the labeller `m2m.vocal_ref` 0.2.0;
  - the synthetic set `vocal_syllables`, exact by construction;
  - the constructed benchmark `tier_b_vocal_construct`: vocadito phrases (CC BY 4.0) over
    Slakh test-split backings, 20 songs, calibration and evaluation groups by singer. Truth
    0.2.1 is built at `shared/cache/track_v/truth/build_0.2.1`: 736 tight notes.

  Measured so far:
  - Synthetic, robust notes: 100 % within 3 ms dry, 93 % in a room or with noise 20 dB down.
  - Real singing: no outside reference at 3 ms. vocadito's annotators share starting points,
    and their p95 disagreement is 41 ms.
  - On real singing, precision is shown by consistency: the time is independent of the hint
    (99.6 % within 3 ms), of polarity and of noise.
  - RWC-P simulation: a 10 ms F0 truth is ±5 ms at best.
- **Sub-task detect** (branch `track-v-detect`, report `docs/tracks/V/detect.md` there; not
  merged yet). Three backends: `vocal_bp_periodic`, `vocal_voicing` and `vocal_bp_vop`.
  - On RWC-P's held-out songs (dev harness), `vocal_voicing` reaches F1t@10 0.52 and p95t
    20 ms; the shipped `split` vocals reach 0.195 and 34.2 ms.
  - Calibration is on the constructed set's calibration singers. Biases are −3 to +2 ms and
    flagged unstable.

## Left
1. Separation of the 10 evaluation songs. The work dir is `shared/cache/track_v/truth/split_work`;
   5 of 10 were done at 18:15, at about 35 min per song under load.
2. Detect: bench every variant and `split` on build_0.2.1, both separated (cp -al of
   split_work) and on true stems. Then the rule-2 rank, with bootstrap intervals, at 5, 10,
   20 and 50 ms.
3. Truth: section 6 (does the separated stem keep vocal onsets), sections 4.5–4.7, and the
   contract proposals. The VocalSet batch is on hold.
4. Merge both branches into this one with `workmux merge <branch> --into
   track-v-vocal-timing`. Then write this report in full: definition, sources, results,
   winner, contract diffs, reproduction.
