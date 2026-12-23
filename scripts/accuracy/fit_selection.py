"""Can a better ranking of the same candidates beat the current selection? Song-grouped folds.

Usage: fit_selection.py POS.npz [POS.npz ...]   (from position_table.py; needs scikit-learn)

Every method picks exactly as many positions as the current tier did in that chart, so only the
ranking differs. `current` is the shipped selector. F1 is against all human onsets, at 20 ms.
Intervals: 95 % bootstrap over songs of the paired difference from `current`.
"""

import sys

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

parts = []
for i, f in enumerate(sys.argv[1:]):
    d = np.load(f)
    x = d["x"].copy()
    x[:, 0] += 1000 * i
    parts.append(x)
cols = list(d["cols"])
x = np.vstack(parts)
C = {c: i for i, c in enumerate(cols)}
song, y = x[:, 0].astype(int), x[:, C["label"]].astype(int)
charts = {}
for i, key in enumerate(zip(song, x[:, 1].astype(int), strict=True)):
    charts.setdefault(key, []).append(i)
charts = {k: np.array(v) for k, v in charts.items()}
f0 = C["c_kick"]
base = x[:, f0:]
target = np.zeros(len(x))  # the density asked for: our tier's, never the human's
for ix in charts.values():
    span = np.ptp(x[ix, C["sample"]]) / 44100
    target[ix] = x[ix, C["chosen"]].sum() / max(span, 1)


def g(c):
    return x[:, C[c]]


def linear_features():
    on, den, ph = g("on_grid"), g("den"), g("phase")
    grid = [
        on * (g("bar") > 0),
        on * (den == 1) * (ph == 2),
        on * (den == 1),
        on * (den == 2),
        on * (den == 4),
        on * ((den == 3) | (den == 6)),
        1 - on,
    ]
    cont = [base[:, j] for j in range(base.shape[1]) if cols[f0 + j] not in ("bar", "den", "phase")]
    a = np.column_stack(grid + cont)
    lt = np.log(np.maximum(target, 0.2))[:, None]
    return np.hstack([a, a * lt, lt])


tree = np.column_stack([base, target])
lin = linear_features()
songs = np.unique(song)
rng = np.random.default_rng(0)
fold_of = dict(zip(rng.permutation(songs), np.arange(len(songs)) % 5, strict=True))
fold = np.array([fold_of[s] for s in song])
score = {"linear": np.zeros(len(x)), "trees": np.zeros(len(x)), "random": rng.random(len(x))}
for k in range(5):
    tr, te = fold != k, fold == k
    m = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=2000))
    m.fit(lin[tr], y[tr])
    score["linear"][te] = m.decision_function(lin[te])
    m = HistGradientBoostingClassifier(
        max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=100, random_state=0
    )
    m.fit(tree[tr], y[tr])
    score["trees"][te] = m.predict_proba(tree[te])[:, 1]


def pick(ix, s, k, gap=0.06):
    t = x[ix, C["sample"]] / 44100
    out = []
    for j in np.argsort(-s[ix], kind="stable"):
        if len(out) >= k:
            break
        if all(abs(t[j] - t[o]) >= gap for o in out):
            out.append(j)
    return ix[out]


f1 = {m: {} for m in ("current", *score, "oracle")}
for (s, _c), ix in charts.items():
    k, n = int(x[ix, C["chosen"]].sum()), x[ix[0], C["n_human"]]
    if not k:
        continue
    f1["current"].setdefault(s, []).append(2 * (y[ix] * x[ix, C["chosen"]]).sum() / (k + n))
    for m, v in score.items():
        f1[m].setdefault(s, []).append(2 * y[pick(ix, v, k)].sum() / (k + n))
    f1["oracle"].setdefault(s, []).append(2 * min(k, y[ix].sum()) / (k + n))
cur = np.array([np.mean(f1["current"][s]) for s in sorted(f1["current"])])
print(f"{len(cur)} songs, {len(charts)} charts, {len(x)} rows")
for m in f1:
    v = np.array([np.mean(f1[m][s]) for s in sorted(f1[m])])
    d = v - cur
    b = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(4000)]
    lo, hi = np.percentile(b, [2.5, 97.5])
    print(
        f"  {m:8s} F1@20 {v.mean():.3f}  vs current {d.mean():+.3f} [{lo:+.3f}, {hi:+.3f}]  wins {(d > 0).sum()}/{len(d)}"
    )
