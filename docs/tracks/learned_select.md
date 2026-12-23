# L2: opt-in whole-song ranking

L2 is L1 with the 0.5 floor on hard and expert only; easy and normal always fill their budget.
On 278 development songs (out of fold) L1's floor left 6 charts empty and 20 under 10 notes, L2
none, at the same closeness (mean gain at 20 ms +0.073 against +0.072). The replay counts and the
length stress test below were measured on **L1**.

`m2m run SONG --out DIR --profile learned_select` uses the BMS, StepMania and osu! fit;
`learned_select_noosu` uses the BMS and StepMania fit. The default stays `split_wide_pool`.
These profiles require the default analysis, including Beat This! and ADTOF mix activations;
`--bpm`, a supplied tempo map and oracle tempo/events bypass required inputs.

The weights are private, not in Git and not fetched by `m2m setup`. Put `gbdt.txt` (LightGBM
text) and `detect.npz` (float32 `mu`, `sd`, `w0`…`w2`, `b0`…`b2`) under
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
collapse. Keep L1 opt-in. If real songs show the same issue, compare overlapping 60 s
windows with local ranks, rates, distance features and budgets, blending boundary scores
before one nested gap pass. That is a proposed experiment, not applied here.
