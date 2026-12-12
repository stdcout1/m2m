"""The scorecard: how well our code makes beatmaps, one table per profile and set
(docs/tracks/H/scorecard.md, approved 2026-12-11; docs/DECISIONS.md).

`m2m.scorecard.core` holds the shared pieces (Notes, Song, the registry, band scores); each
family's metrics live in their own module and register themselves on import:

- `closeness`: our tiers against the human charts (m2m.closeness), the event and human ceilings;
- `difficulty`: osu!mania's star rating (ported, MIT), the ladder keys, the groove radar;
- `playability`: hard limits, flams, gap and snap violations, lane rates;
- `musicality`: coverage, loudness following, loop rate, repeat agreement;
- `timing`: our notes against exact truth (Tier A, BMS keysounds) and the onset envelope.

`m2m.scorecard.run` scores a set's items for a list of variants and writes one results file
with per-song rows; `m2m.scorecard.table` prints the table. Headlines (the human, 2026-12-11):
closeness F1 at 50 ms paired by density; the overall number is the seven headlines' band
scores, weighted equally.
"""

from m2m.scorecard.core import KEYS, REGISTRY, Notes, Song, band, band_score, metric  # noqa: F401
