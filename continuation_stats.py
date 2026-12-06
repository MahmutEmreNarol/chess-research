"""Small statistical helpers for the continuation analyses."""

from collections import Counter, defaultdict
from math import comb, erfc, exp, sqrt

import numpy as np

from bilateral_metrics import describe

REPEATS = 2000
Z = 1.959963984540054


def holm(rows):
    eligible = sorted((row for row in rows if row.get("p") is not None), key=lambda row: row["p"])
    lower = 0
    for rank, row in enumerate(eligible):
        lower = max(lower, min(1, (len(eligible) - rank) * row["p"]))
        row["p_holm"] = lower


def limits(values):
    finite = np.asarray(values)[np.isfinite(values)]
    return (float(np.quantile(finite, .025)), float(np.quantile(finite, .975))) if finite.size else (None, None)


def bootstrap_p(boot, estimate, null=0):
    if not len(boot):
        return None
    return float((np.count_nonzero(np.abs(boot - estimate) >= abs(estimate - null) - 1e-12) + 1) / (len(boot) + 1))


def grouped(rows, key, match_weight=True):
    pairs = defaultdict(list)
    for row in rows:
        if row.get(key) is not None:
            pairs[row["match_id"]].append(float(row[key]))
    totals = np.array([(sum(v) / len(v), 1) if match_weight else (sum(v), len(v)) for v in pairs.values()])
    return pairs, totals


def cluster_mean(rows, key, match_weight=True, null=0, *, repeats=REPEATS):
    pairs, totals = grouped(rows, key, match_weight)
    if not pairs:
        return {"n": 0, "matches": 0}
    values = [x for entries in pairs.values() for x in entries]
    estimate = float(totals[:, 0].sum() / totals[:, 1].sum())
    k = len(pairs)
    result = describe(values) | {"matches": k, "estimate": estimate}
    if k < 2:
        return result
    counts = np.random.default_rng(42).multinomial(k, np.full(k, 1 / k), repeats)
    boot = (counts @ totals[:, 0]) / (counts @ totals[:, 1])
    low, high = limits(boot)
    return result | {"ci_low": low, "ci_high": high, "p": bootstrap_p(boot, estimate, null)}


def wilson(k, n):
    if not n:
        return None, None
    rate = k / n
    divisor = 1 + Z * Z / n
    center = (rate + Z * Z / (2 * n)) / divisor
    delta = Z * sqrt(rate * (1 - rate) / n + Z * Z / (4 * n * n)) / divisor
    return max(0, center - delta), min(1, center + delta)


def binary_comparison(a, n1, b, n0):
    table = np.array([[a, n1 - a], [b, n0 - b]], dtype=float)
    if not n1 or not n0:
        return {"test": "empty_group"}
    expected = np.outer(table.sum(axis=1), table.sum(axis=0)) / (n1 + n0)
    if np.min(expected) >= 5:
        chi = float(np.sum((table - expected) ** 2 / expected))
        p = erfc(sqrt(chi / 2))
        test = "pearson_chi_square"
    else:
        success = a + b
        denom = comb(n1 + n0, success)
        observed = comb(n1, a) * comb(n0, b)
        p = sum(v for i in range(max(0, success - n0), min(success, n1) + 1)
                if (v := comb(n1, i) * comb(n0, success - i)) <= observed) / denom
        test = "fisher_exact"
    r1, r0 = a / n1, b / n0
    rng = np.random.default_rng(42)
    c = rng.binomial(n1, r1, REPEATS) / n1
    d = rng.binomial(n0, r0, REPEATS) / n0
    with np.errstate(divide="ignore", invalid="ignore"):
        boot = (100 * (c - d), c / d, c * (1 - d) / (d * (1 - c)))
    values = (100 * (r1 - r0), r1 / r0 if r0 else None, r1 * (1 - r0) / (r0 * (1 - r1)) if r0 and r1 < 1 else None)
    return {
        "test": test, "p": float(p),
        **{key: value for metric, estimate, draws in zip(("difference_pp", "risk_ratio", "odds_ratio"), values, boot)
           for key, value in zip((metric, f"{metric}_ci_low", f"{metric}_ci_high", f"{metric}_bootstrap_valid"),
                                 (estimate, *limits(draws), int(np.isfinite(draws).sum())))},
    }


def logistic(rows, predictors, outcome):
    complete = [r for r in rows if all(r.get(k) is not None for k in (*predictors, outcome))]
    x = np.array([[1, *(r[k] for k in predictors)] for r in complete], dtype=float)
    y = np.array([r[outcome] for r in complete], dtype=float)
    if len(y) <= len(predictors) + 1 or len(set(y)) != 2 or np.linalg.matrix_rank(x) != x.shape[1]:
        return {"n": len(y), "status": "inadequate_design"}
    def fit(weights):
        beta = np.zeros(x.shape[1])
        for _ in range(80):
            probability = 1 / (1 + np.exp(-np.clip(x @ beta, -35, 35)))
            information = x.T @ ((weights * probability * (1 - probability))[:, None] * x)
            step = np.linalg.solve(information, x.T @ (weights * (y - probability)))
            beta += step
            if max(abs(beta)) > 20:
                return None, "possible_separation"
            if max(abs(step)) < 1e-9:
                return float(beta[1]), "ok"
        return None, "no_convergence"

    def safe_fit(weights):
        try:
            return fit(weights)
        except (ValueError, np.linalg.LinAlgError):
            return None, "singular"

    coefficient, status = safe_fit(np.ones(len(y)))
    if coefficient is None:
        return {"n": len(y), "status": status}
    mult = np.random.default_rng(42).multinomial(len(y), np.full(len(y), 1 / len(y)), REPEATS)
    draws = np.array([value for weights in mult if (value := safe_fit(weights)[0]) is not None])
    low, high = limits(draws)
    return {"n": len(y), "status": "ok", "odds_ratio": exp(coefficient),
            "odds_ratio_ci_low": exp(low) if low is not None else None,
            "odds_ratio_ci_high": exp(high) if high is not None else None,
            "p": bootstrap_p(draws, coefficient), "test": "logistic_match_bootstrap",
            "bootstrap_valid": len(draws)}


def linear(rows, predictor, outcome, controls=(), *, repeats=REPEATS):
    complete = [r for r in rows if all(r.get(k) is not None for k in (predictor, outcome, *controls))]
    counts = Counter(row["match_id"] for row in complete)
    result = {"n": len(complete), "matches": len(counts), "predictor": predictor,
              "response": outcome, "controls": "|".join(controls)}
    if len(counts) < len(controls) + 4:
        return result | {"status": "inadequate_design"}
    x = np.array([[1, r[predictor], *(r[c] for c in controls)] for r in complete], dtype=float)
    y = np.array([r[outcome] for r in complete])
    w = np.array([1 / counts[r["match_id"]] for r in complete])
    indices = {key: i for i, key in enumerate(counts)}
    ids = np.array([indices[r["match_id"]] for r in complete])
    k, width = len(counts), x.shape[1]
    lhs = np.zeros((k, width, width))
    rhs = np.zeros((k, width))
    np.add.at(lhs, ids, np.einsum("ni,nj,n->nij", x, x, w))
    np.add.at(rhs, ids, x * (y * w)[:, None])
    if np.linalg.matrix_rank(x) < width:
        return result | {"status": "singular"}
    beta = np.linalg.solve(lhs.sum(axis=0), rhs.sum(axis=0))[1]
    mult = np.random.default_rng(42).multinomial(k, np.full(k, 1 / k), repeats)
    matrices = (mult @ lhs.reshape(k, -1)).reshape(-1, width, width)
    targets = mult @ rhs
    valid = np.linalg.matrix_rank(matrices) == width
    boot = np.linalg.solve(matrices[valid], targets[valid, :, None])[:, 1, 0]
    low, high = limits(boot)
    p = bootstrap_p(boot, beta)
    return result | {"estimate": float(beta), "ci_low": low, "ci_high": high,
                     "p": float(p) if p is not None else None, "bootstrap_valid": len(boot), "status": "ok"}
