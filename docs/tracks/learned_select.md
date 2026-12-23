# L2: learned whole-song ranking, the default since 2026-12-23

L2 is L1 with the 0.5 floor on hard and expert only; easy and normal always fill their budget.
On 278 development songs (out of fold) L1's floor left 6 charts empty and 20 under 10 notes, L2
none, at the same closeness (mean gain at 20 ms +0.073 against +0.072). The replay counts and the
length stress test below were measured on **L1**.

`m2m run SONG --out DIR --profile learned_select` uses the BMS, StepMania and osu! fit;
`learned_select_noosu` uses the BMS and StepMania fit. The default is `learned_select`;
`split_wide_pool` gives the charts of before. L2 needs the default analysis, including the
Beat This! and ADTOF mix activations. `--bpm`, a supplied tempo map and oracle tempo or events
leave those out, so such runs select with `split_wide_pool`.

`learned_select`'s weights are in the package, `src/m2m/weights/learned_select/<weights_sha256>/`
(the human approved publishing them): `gbdt.txt` (LightGBM text) and `detect.npz` (float32 `mu`,
`sd`, `w0`…`w2`, `b0`…`b2`). `learned_select_noosu`'s are not published; put them under
`$M2M_SHARED/weights/learned_select/<weights_sha256>/`. The profile pins the SHA-256 of
`gbdt.txt` followed by `detect.npz` in that order. The selector verifies it even on a cache
hit. No Python objects are loaded, and inference needs neither LightGBM nor scikit-learn.

The baseline selector produces the same part charts and four whole-song **onset** counts
before key assignment. L2 ranks existing event grid samples only. The detector also observes
empty 32nd positions for context, never as candidates. Each tier gets the mean of the two
probability maps interpolated in log density, with cumulative budgets of 9%, 18.5%, 32.5%
and 50% of 1.1 times the sum of the four baseline counts. Keep the previous tier, stop adding
below 0.5 in hard and expert, prefer earlier ties and enforce a 35 ms gap. Use the usual kick/808 hold planner
in fit mode and the same four-key pattern. Easy holds cannot replace onsets, nor can easy or
normal fill gaps after ranking. Both operations would change the frozen selections.

## The sealed test: passed (2026-12-23)

The recipe, the weights and the pass rule were frozen before any sealed chart was read; it ran once.
195 songs: BMS 69 and StepMania 40 (track H's pool B, seen by earlier hand-tuned choices but by
neither model) and osu!mania 86 (never used). Mean onset F1 at 20 ms, density pairing, against
`split_wide_pool`:

| Set | Default | L2 | Gain, 95 % interval | L2 fitted without osu! |
|---|---:|---:|---:|---:|
| BMS | 0.678 | 0.757 | +0.079 [+0.067, +0.093] | +0.080 |
| StepMania | 0.732 | 0.809 | +0.077 [+0.059, +0.094] | +0.080 |
| osu!mania | 0.761 | 0.819 | +0.058 [+0.047, +0.069] | +0.055 |
| Mean | | | +0.071 | +0.071 |

- The rule asked for a mean gain of 0.05, every interval above 0, no empty chart and no limit
  broken. Mean gains at 5, 10 and 50 ms: +0.057, +0.065, +0.063.
- At the default's own note counts the gain is +0.043: better choices. The rest comes from the wider
  spread of tier sizes (easy sparser, expert denser).
- BMS expert notes on a real sound: +0.012 [-0.003, +0.029] at 10 ms, +0.020 at 20 ms, **-0.018
  [-0.025, -0.012] at 50 ms**. With the default's note counts it is +0.009 at 50 ms.
- L1, frozen first, passes too (+0.070) but leaves 4 easy charts under 10 notes; L2 replaced it
  before any sealed song was built.
- All songs are 60 s excerpts. These sealed songs are now spent.

## Real full-length songs (2026-12-23)

L2 on fresh default runs of six RWC-P songs and one user song (160 to 287 s), with
`scripts/learned_select_report.py`. No human charts exist for these, so this shows behaviour, not
accuracy. Raw output: `shared/results/learned_select/full_length.txt`.
- No tier collapses, and density follows the default's from minute to minute.
- Easy is sparser on six of the seven songs, down to about half the default's notes; expert is
  denser on all seven.
- The longest rest in easy grows on two songs (2.5 to 6.6 s, 3.7 to 4.1 s) and shrinks or stays on
  five. The longest is 13.9 s (default 15.6 s, the same song).
- Selection takes 5 to 12 s a song (default 2 to 5 s).

## Development replay, not an accuracy estimate

Compared final grid onsets (chords collapsed) to the frozen reference on 16 development
excerpts per set, selected by shuffling sorted development files with seed 771 and taking
the first 16 per set with detector evidence. The reference used native LightGBM, the fitted
MLP and the frozen floor; replay used canonical audio, active stems and detector outputs.

| Fit | BMS onsets | StepMania | osu! | Exact song-tier sets |
|---|---:|---:|---:|---:|
| All | 15,394 | 15,682 | 14,358 | 192/192 |
| Without osu! | 14,916 | 15,376 | 13,617 | 192/192 |

Each fit matched all 498,290 reference tree probabilities at float32 precision. All 628
part charts per fit matched the default byte for byte. No sealed examples were used.

## Length stress test

Run `python scripts/learned_select_report.py WORK_DIR` on a finished default work directory
(the directory containing `chart.json` and the stage folders). It replays only selection,
reports wall seconds excluding input loading, and does not change the cache. Density counts
onsets per second, not individual chord keys. Rests include the audio boundaries and exclude
sustained time. Hold share is the percentage of positions with a hold.

No finished full-length user runs were available. This **synthetic** 180 s stress test joins
three different 60 s development excerpts (StepMania, osu!, BMS) in that order. Concatenate
canonical PCM, active stems (zeros when absent) and activations; offset events and sections
and join the tempo maps on their 48th-beat ticks. All 5,003 in-range event grid samples were
preserved up to the excerpt offsets. These are not measurements on a real full-length song.

| Profile (selection time) | Tier | Minute 1 | Minute 2 | Minute 3 | Longest rest, s | Holds, % |
|---|---|---:|---:|---:|---:|---:|
| Default (5.38 s) | easy | 1.62 | 1.73 | 2.33 | 6.33 | 0.29 |
| | normal | 2.05 | 1.78 | 3.82 | 6.33 | 0.00 |
| | hard | 3.37 | 1.97 | 5.08 | 4.33 | 0.16 |
| | expert | 3.38 | 2.02 | 5.17 | 4.33 | 0.16 |
| All (11.14 s) | easy | 0.62 | 1.00 | 0.35 | 9.73 | 1.69 |
| | normal | 1.77 | 2.08 | 1.97 | 6.00 | 0.29 |
| | hard | 4.17 | 3.40 | 4.62 | 3.33 | 0.14 |
| | expert | 5.97 | 3.77 | 6.20 | 2.67 | 0.10 |
| Without osu! (9.09 s) | easy | 0.43 | 0.67 | 0.43 | 9.00 | 2.17 |
| | normal | 1.77 | 1.95 | 2.98 | 4.05 | 0.25 |
| | hard | 4.05 | 3.37 | 4.82 | 3.33 | 0.14 |
| | expert | 6.00 | 3.70 | 5.85 | 2.67 | 0.11 |

Middle minute alone → embedded, easy through expert: default unchanged (104, 107, 118,
121); all 45 → 60 (one removed, 16 added), 92 → 125, 151 → 204, 202 → 226; without osu!
28 → 40, 91 → 117, 147 → 202, 201 → 222. All other changes were additions only.

The learned fits redistribute density with context. Easy can become sparse even in a busy
minute, with a longer rest than default. This is not evidence of a uniform end-of-song
collapse. If real songs show the same issue, compare overlapping 60 s
windows with local ranks, rates, distance features and budgets, blending boundary scores
before one nested gap pass. That is a proposed experiment, not applied here.
