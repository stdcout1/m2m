# Clone Hero held-out test of m2m.ring 0.4.0 (track E, version 6): decided before any number

Written 2026-12-12, before the convention check, the snap check or any ring score on tier_h_ch.

## Set
`shared/datasets/tier_h_ch` (track H): 40 songs, 60 s excerpts, true drum stems, Expert pro
drums charts with cymbal flags. No cue of m2m.ring was read off any of them. Charts give names
only; every time comes from the stems.

## 1. Convention check (content-blind, per song, counts only)
On the song's Expert `ch-drums` chart: B = blue cymbals (lane 3, `cymbal`), G = green cymbals
(lane 4, `cymbal`, not `five_lane`). A note of a pad is in a pad run if at least 2 other notes
of the same pad lie within 1 s either side (the ring bench's run rule, per pad).
- Blue on a steady pulse: |B| >= 8, at least 60 % of B in a blue run, and of the successive
  intervals between blue notes in a run, at least 50 % within 5 % of the interval before.
- Green on accents: |G| >= 2 and at least 50 % of G not in a green run.
- A song follows the convention if green is on accents and blue is on a steady pulse or has
  fewer than 8 notes (no ride charted). A song with |G| < 2 has no crash to score: left out,
  counted apart. Every other song is dropped, counted by reason.
Caveat, stated before: a song whose crash is ridden through a section looks like green on a
pulse and is dropped when that section outnumbers the accents.

## 2. Truth times from the stem
Each chart cymbal note (blue: ride; green: crash; yellow: hi-hat) is moved to the true drum
stem's attack: the frame of the largest rise of m2m.ring's band level for its class within
+-50 ms of the chart time. Checked first on tier_b_rock (exact truth): each true cymbal and
hi-hat hit jittered uniformly within +-30 ms, then snapped. The snap is used if at least 90 % of
crash and ride hits land within 5 ms of the exact time; otherwise the true-hit conditions are
not scored and only the detector's hits (paired with the chart names at 50 ms) are.

## 3. Conditions (0.3.1 against 0.4.0, same hits, same truth)
- true stem, true hits: the snapped chart hits, classes only, on the true drum stem;
- true stem, detected: the default (`m2m run --profile default --truth human.json --oracle
  stems`) run on the true stems: its lattice's cymbal and hi-hat hits, rings on the true stem;
- separated, true hits and detected: track H's separations (`work_ch`, profile v3_layered,
  whose events and lattice equal the default's): 10 songs. No separation of my own.
Pairing within 50 ms per class. Truth rings: m2m.ring's truth rules (no crash cues) on the true
drum stem at the snapped hits, pads ending their own rings; no bound by a note alone (none
exists here), so a crash ring over a ridden ride can run long: ends are reported, not decisive.

## 4. Metrics and decision (as version 5)
Primaries: crash recall in a run, of the names and of the holds. Also reported: crash recall as
accents, crash precision, ride recall and precision (names); crash hold precision, ends within
5/10/20/50/100 ms, ride holds per minute. Paired bootstrap over songs, 2000 resamples, seed
20261211 (`scripts/track_e/ring_paired.py`). The gain holds on a condition if the 95 % interval
of 0.4.0 minus 0.3.1 lies above 0; a guard loses if its interval lies on the wrong side of 0.
A condition with under 20 true crashes in a run is reported but cannot decide.

**Deciding condition:** detected hits on the true stem, over the songs that follow the
convention. Separated mixes decide too if they reach 20 crashes in a run.
Reported apart: the electronic and rap songs (case.json genre), and their crashes in a run.

## Added 2026-12-12, after the convention and snap checks, before any ring score on tier_h_ch
- Convention check: 40 songs; 19 follow (9 blue pulse and green accents, 10 no ride charted),
  14 dropped (8 green not on accents, 6 blue not on a steady pulse), 7 no crash (under 2 greens).
- Snap check on tier_b_rock (jitter +-30 ms): within 5 ms crash 0.615 (p95 49 ms), ride 0.900,
  hi-hat (closed) 0.966, kick 0.920. Crash fails the 90 % bar, so as fixed in section 2 the
  true-hit conditions are not scored. Scored: the detector's hits only (true stem; H's
  separations), paired per class within 50 ms with the chart's pads at the chart's times (the
  chart names; the 50 ms window is the only use of its times). With no snapped start there is no
  truth ring: as on RWC-P (no true ends), every charted crash counts as a crash hold and ends are
  not scored. Runs (t_run) are counted on the chart's cymbal times (a 1 s window).
