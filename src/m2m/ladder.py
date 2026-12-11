"""The tier ladder (track C, version 3; docs/tracks/C.md, "Version 3").

The human: "four, a wider spread, the same steps for every part ... easy about 1 note per
second, expert every note one can hear, hard clearly between" (docs/DECISIONS.md, "Version 2:
the human's game design"). Every part, drum piece and whole-song chart gets its tiers from its
own activity A, its eligible positions per second:

- easy: `easy_nps` (1.0), but at most A / `min_ratio` (3), so even a sparse part spreads;
- expert: A, every eligible position (`all`), or `expert_cap` when one is set and A exceeds it;
- normal and hard: in equal ratios between, easy * r and easy * r^2 with r = (expert / easy)^(1/3).
  `curve` (1.0) bends that: tier k of n sits at easy * (expert / easy)^((k / (n - 1))^curve), so
  below 1 the middle tiers are denser, above 1 sparser, and easy and expert stay (track H's
  closeness search: the human charts' normal and hard are denser than equal ratios give).

A tier's finest subdivision (`max_divisor`) still applies, so an off-grid part may fall short
of normal's target.
"""

from __future__ import annotations

LADDER_KEYS = ("easy_nps", "min_ratio", "expert_cap", "curve")


def ladder_targets(
    activity: float,
    tiers: list[dict],
    easy_nps: float = 1.0,
    min_ratio: float = 3.0,
    expert_cap: float | None = None,
    curve: float = 1.0,
) -> list[dict]:
    """Targets (notes per second) for `tiers` (any order) from a part's activity, its eligible
    positions per second: the easiest at `easy_nps` but at most activity / `min_ratio`, the
    hardest at the activity (`expert_cap` caps it; uncapped it takes every position, `all`),
    the others in equal ratios between (`curve` 1), or bent towards expert (below 1)."""
    if not float(curve) > 0:
        raise ValueError(f"ladder curve must be positive, not {curve!r}")
    order = sorted(tiers, key=lambda t: t["level"])
    n = len(order)
    top = float(activity) if expert_cap is None else min(float(activity), float(expert_cap))
    low = min(float(easy_nps), top / float(min_ratio)) if top > 0 else 0.0
    value: dict[str, float] = {}
    for k, t in enumerate(order):
        v = top if n == 1 or low <= 0 else low * (top / low) ** ((k / (n - 1)) ** float(curve))
        value[t["tier"]] = round(v, 4)
    every = expert_cap is None or float(activity) <= float(expert_cap)
    out = []
    for t in tiers:
        row = {
            "tier": t["tier"],
            "level": t["level"],
            "nps": value[t["tier"]],
            "max_divisor": t.get("max_divisor"),
        }
        if t is order[-1] and every:
            row["all"] = True
        out.append(row)
    return out
