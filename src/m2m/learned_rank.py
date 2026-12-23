"""Frozen L2 inference: two density-conditioned scorers, then nested onset budgets."""

from __future__ import annotations

from io import BytesIO

import numpy as np

TREE_RATES = np.array([0.5, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 10, 12])
DETECTOR_RATES = np.array([1, 2, 3, 4, 5, 6, 8, 10, 12])
SHARES = {"easy": 0.09, "normal": 0.185, "hard": 0.325, "expert": 0.5}
# Easy and normal always fill their budget: a floor there left some charts empty (L1).
FLOORS = {"easy": 0.0, "normal": 0.0, "hard": 0.5, "expert": 0.5}


def tree_scores(
    model: bytes, features: np.ndarray, bps: float, duration: float, expert_count: int
) -> np.ndarray:
    """LightGBM text, just the frozen binary cross-entropy model's numeric <= splits."""
    header, *trees = model.decode().split("\nTree=")
    if not trees or "objective=cross_entropy\n" not in header:
        raise ValueError("learned_select: expected a LightGBM cross-entropy model")
    n = len(features)
    rates = np.repeat(TREE_RATES, n)
    x = np.column_stack(
        [
            np.tile(features, (len(TREE_RATES), 1)),
            rates,
            rates / bps,
            rates * duration / n,
            rates * duration / max(expert_count, 1),
        ]
    ).astype(np.float32)
    score = np.zeros(len(x))
    row = np.arange(len(x))
    for tree in trees:
        fields = dict(
            line.split("=", 1) for line in tree.split("\n\n", 1)[0].splitlines() if "=" in line
        )
        if set(fields["decision_type"].split()) != {"2"}:
            raise ValueError("learned_select: unsupported LightGBM split type")
        feature = np.fromstring(fields["split_feature"], dtype=int, sep=" ")
        threshold = np.fromstring(fields["threshold"], sep=" ")
        left = np.fromstring(fields["left_child"], dtype=int, sep=" ")
        right = np.fromstring(fields["right_child"], dtype=int, sep=" ")
        leaves = np.fromstring(fields["leaf_value"], sep=" ")
        node = np.zeros(len(x), dtype=int)
        active = row
        for _ in range(len(feature)):
            j = node[active]
            node[active] = np.where(x[active, feature[j]] <= threshold[j], left[j], right[j])
            active = active[node[active] >= 0]
            if not len(active):
                break
        else:
            raise ValueError("learned_select: invalid LightGBM tree")
        # LightGBM encodes leaf i as child ~i; leaf values include shrinkage.
        score += leaves[~node]
    return (1 / (1 + np.exp(-score))).reshape(len(TREE_RATES), n).astype(np.float32)


def detector_scores(
    model: bytes, features: np.ndarray, bps: float, event: np.ndarray
) -> np.ndarray:
    """Standardise the detector inputs, append two density features, then ReLU/ReLU/logit."""
    with np.load(BytesIO(model), allow_pickle=False) as data:
        x = np.empty((len(features), features.shape[1] + 2), np.float32)
        x[:, :-2] = ((features - data["mu"]) / data["sd"]).clip(-6, 6)
        layers = [(data[f"w{i}"], data[f"b{i}"]) for i in range(3)]
    out = []
    for rate in DETECTOR_RATES:
        x[:, -2:] = np.clip([3 * np.log(rate / 4), 3 * np.log(rate / bps / 1.5)], -6, 6)
        hidden = x
        for w, b in layers[:-1]:
            hidden = np.maximum(hidden @ w + b, 0)
        w, b = layers[-1]
        logits = (hidden @ w + b)[event, 0]
        out.append(1 / (1 + np.exp(-logits)))
    return np.array(out)


def _probability(scores: np.ndarray, rates: np.ndarray, nps: float) -> np.ndarray:
    """Interpolate a scorer's contribution to the mean in log density, not linear NPS."""
    axis = np.log(rates)
    target = np.clip(np.log(nps), axis[0], axis[-1])
    j = max(1, axis.searchsorted(target))
    w = (target - axis[j - 1]) / (axis[j] - axis[j - 1])
    return (1 - w) * scores[j - 1].astype(float) / 2 + w * scores[j].astype(float) / 2


def choose(
    samples: np.ndarray,
    sr: int,
    duration: float,
    base_count: int,
    trees: np.ndarray,
    detector: np.ndarray,
) -> dict[str, set[int]]:
    """Onset samples by tier. Chord keys count once in the split_wide_pool budget."""
    available = np.ones(len(samples), bool)
    selected = set()
    result = {}
    gap = int(np.ceil(0.035 * sr))  # compare integer distances as in the frozen floor
    for tier, share in SHARES.items():
        budget = round(base_count * 1.1 * share)
        nps = max(0.5, budget / duration)
        p = _probability(trees, TREE_RATES, nps) + _probability(detector, DETECTOR_RATES, nps)
        # The grid is sorted: stable ties prefer the earlier onset.
        for i in np.argsort(-p, kind="stable"):
            if len(selected) >= budget or p[i] < FLOORS[tier]:
                break
            if available[i]:
                sample = int(samples[i])
                selected.add(sample)
                lo = samples.searchsorted(sample - gap, side="right")
                hi = samples.searchsorted(sample + gap, side="left")
                available[lo:hi] = False
        result[tier] = selected.copy()
    return result
