"""Summarize the pilot without changing its original measurements."""

from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from math import isclose, sqrt
from random import Random
from statistics import mean, median, pstdev

from bilateral import PHASES

ROLES = ("bishop", "knight")
THRESHOLDS = (25, 50, 100)
CONDITIONS = ("all", "quality50", "best")
COMPARISONS = {"AB": ("A", "B"), "AC": ("A", "C"), "CB": ("C", "B")}
CATEGORIES = tuple(f"bishop_{a}__knight_{b}" for a, b in product(("up", "down", "same"), repeat=2))
DIST_FIELDS = ("n", "mean", "median", "min", "max", "sd", "p10", "p25", "p75", "p90")
RESULTS = ("loss", "draw", "win")


def number(value):
    return float(value) if value not in (None, "") else None


def quantile(sorted_values, probability):
    offset = (len(sorted_values) - 1) * probability
    i = int(offset)
    fraction = offset - i
    return sorted_values[i] + fraction * (sorted_values[min(i + 1, len(sorted_values) - 1)] - sorted_values[i])


def describe(values):
    values = sorted(value for value in values if value is not None)
    if not values:
        return dict.fromkeys(DIST_FIELDS) | {"n": 0}
    return {
        "n": len(values), "mean": mean(values), "median": median(values),
        "min": values[0], "max": values[-1], "sd": pstdev(values),
        **{f"p{p}": quantile(values, p / 100) for p in (10, 25, 75, 90)},
    }


def subtract(before, after):
    return None if before is None or after is None else after - before


def change(before, after):
    delta = subtract(before, after)
    return delta, 100 * delta / before if delta is not None and before else None


def category(bishop, knight):
    if bishop is None or knight is None:
        return None

    def direction(value):
        if isclose(value, 0, abs_tol=1e-12):
            return "same"
        return "up" if value > 0 else "down"

    return f"bishop_{direction(bishop)}__knight_{direction(knight)}"


def roles(row):
    colors = {role: row[f"{role}_side"] for role in ROLES}
    if set(colors.values()) != {"white", "black"} or row["initiator"] not in colors.values():
        raise ValueError("Taş veren taraflar veya hamleyi başlatan taraf tutarsız.")
    return colors, next(role for role, color in colors.items() if color == row["initiator"])


def outcome_for(result, color):
    if result == "1/2-1/2":
        return "draw"
    if result not in ("1-0", "0-1"):
        raise ValueError(result)
    return "win" if color == ("white" if result == "1-0" else "black") else "loss"


def bishop_eval(cp, mate, winner, color):
    sign = 1 if color == "white" else -1
    return (
        number(cp) * sign if cp != "" else None,
        int(mate) * sign if mate != "" else None,
        ("win" if winner == color else "loss") if winner else None,
    )


def condition_rows(branches, condition):
    if condition == "all":
        return branches
    return [branch for branch in branches if branch["root_quality_50" if condition == "quality50" else "root_best"]]


def opponent_distribution(branches):
    data = {
        "branches": len(branches), "terminal": sum(b["terminal"] for b in branches),
        "no_legal_reply": sum(b["no_legal_reply"] for b in branches),
    }
    for metric in ("legal_count", *(f"{kind}_{t}" for t in THRESHOLDS for kind in ("count", "ratio"))):
        if metric.startswith("ratio"):
            threshold = int(metric.split("_")[1])
            values = [Fraction(b[f"count_{threshold}"], b["legal_count"]) for b in branches if b["legal_count"]]
            stats = describe(values)
            data.update({f"{metric}_{key}": float(v) if isinstance(v, Fraction) else v for key, v in stats.items()})
        else:
            data.update({f"{metric}_{key}": v for key, v in describe(b[metric] for b in branches).items()})
    return data


def measure_exchange(row, branches):
    result = row.copy()
    colors, initiator = roles(row)
    result["initiator_piece"] = initiator
    for role, color in colors.items():
        result[f"{role}_player"] = row[color]
        result[f"{role}_fide_id"] = row[f"{color}_fide_id"]
        result[f"{role}_outcome"] = outcome_for(row["result"], color)
    by_phase = defaultdict(list)
    for branch in branches:
        by_phase[branch["scenario"]].append(branch)
    for label, phase in PHASES.items():
        present = bool(row[f"{phase}_fen"])
        phase_branches = by_phase[label]
        if len(phase_branches) != (int(row[f"perft_{phase}_1"]) if present else 0):
            raise ValueError(f"{row['pilot_id']} {label}: eksik dal.")
        if present and sum(item["legal_count"] for item in phase_branches) != int(row[f"perft_{phase}_2"]):
            raise ValueError(f"{row['pilot_id']} {label}: Perft 2 tutarsız.")
        cp, mate, winner = bishop_eval(row[f"{phase}_white_cp"], row[f"{phase}_white_mate"], row[f"{phase}_mate_winner"], colors["bishop"])
        result.update({f"{label}_bishop_cp": cp, f"{label}_bishop_mate": mate, f"{label}_bishop_mate_result": winner})
        previous = 1
        for ply in range(1, 5):
            turn = row[f"{'turn_control' if label == 'C' else 'turn'}_{ply}"]
            color = row["initiator"] if ply % 2 else next(c for c in colors.values() if c != row["initiator"])
            role = next(role for role, side in colors.items() if side == color)
            if present and turn != color:
                raise ValueError(f"{row['pilot_id']} {label} d{ply}: hamle sırası tutarsız.")
            count = int(row[f"perft_{phase}_{ply}"]) if present else None
            width = count / previous if previous and count is not None else None
            if width != number(row[f"mobility_{phase}_{ply}"]):
                raise ValueError(f"{row['pilot_id']} {label} d{ply}: önceki Perft oranı tutarsız.")
            result[f"d{ply}_role"] = role
            result[f"d{ply}_color"] = color
            result[f"d{ply}_player"] = row[color]
            result[f"{label}_d{ply}_legal"] = width
            result[f"{label}_{role}_legal_{'near' if ply <= 2 else 'far'}"] = width
            previous = count

        for condition in CONDITIONS:
            distribution = opponent_distribution(condition_rows(phase_branches, condition))
            result.update({f"{label}_opponent_{condition}_{key}": v if present else None for key, v in distribution.items()})
            for role in ROLES:
                root = role == initiator
                for threshold in THRESHOLDS:
                    for metric in ("count", "ratio"):
                        value = number(row[f"{phase}_quality_{metric}_{threshold}"]) if root else distribution[f"{metric}_{threshold}_mean"]
                        result[f"{label}_{role}_{condition}_{metric}_{threshold}"] = value if present else None

    for contrast, (first, second) in COMPARISONS.items():
        result[f"{contrast}_bishop_cp_diff"] = subtract(result[f"{first}_bishop_cp"], result[f"{second}_bishop_cp"])
        result[f"{contrast}_perft4_diff"], result[f"{contrast}_perft4_pct"] = change(
            number(row[f"perft_{PHASES[first]}_4"]),
            number(row[f"perft_{PHASES[second]}_4"]),
        )
        for ply in range(1, 5):
            for suffix, value in zip(("diff", "pct"), change(result[f"{first}_d{ply}_legal"], result[f"{second}_d{ply}_legal"])):
                result[f"{contrast}_d{ply}_legal_{suffix}"] = value
        for metric in ["legal_near", "legal_far", *(f"{c}_{m}_{t}" for c, m, t in product(CONDITIONS, ("count", "ratio"), THRESHOLDS))]:
            for role in ROLES:
                key = f"{role}_{metric}"
                start, end = (result[f"{label}_{key}"] for label in (first, second))
                delta, pct = change(start, end)
                result[f"{contrast}_{key}_diff"] = delta
                result[f"{contrast}_{key}_pct"] = pct
            a, b = (result[f"{contrast}_{role}_{metric}_diff"] for role in ROLES)
            result[f"{contrast}_{metric}_category"] = category(a, b)
            if "ratio" not in metric:
                a, b = (result[f"{contrast}_{role}_{metric}_pct"] for role in ROLES)
            result[f"{contrast}_{metric}_asymmetry"] = subtract(b, a)
        for name, metric in (("D_legal", "legal_near"), ("D_quality", "all_count_50"), ("D_ratio", "all_ratio_50")):
            result[f"{contrast}_{name}"] = result[f"{contrast}_{metric}_asymmetry"]
    for metric in ("legal_near", "legal_far", "all_count_50", "all_ratio_50"):
        result[f"AB_minus_AC_{metric}_asymmetry"] = subtract(
            result[f"AC_{metric}_asymmetry"], result[f"AB_{metric}_asymmetry"]
        )
    return result


def samples(rows):
    cohorts = {
        "pilot": rows,
        "c_available": [r for r in rows if r["control_status"] == "available"],
        "c_without_capture": [r for r in rows if r["control_status"] == "available" and r["control_reply_bishop_knight_capture"] == "False"],
        "perft4_shrinks_AB": [r for r in rows if r["AB_perft4_diff"] is not None and r["AB_perft4_diff"] < 0],
    }
    for scope, pool in cohorts.items():
        for group in ("all", *ROLES):
            yield scope, group, [r for r in pool if group == "all" or r["initiator_piece"] == group]


def distribution_rows(rows):
    def out(metric, pool, **meta):
        return {
            "section": "distribution", "metric": metric, **meta,
            "matches": len({r["match_id"] for r in pool if r[metric] is not None}),
            **describe(r[metric] for r in pool),
        }

    for scope, group, pool in samples(rows):
        bits = {"scope": scope, "initiator_piece": group}
        for label in PHASES:
            for role in ROLES:
                for metric in ("legal_near", "legal_far", *(f"{c}_{m}_{t}" for c, m, t in product(CONDITIONS, ("count", "ratio"), THRESHOLDS))):
                    yield out(f"{label}_{role}_{metric}", pool, **bits, comparison=label)
        contrasts = ("AB",) if scope == "perft4_shrinks_AB" else COMPARISONS
        for comparison in contrasts:
            meta = bits | {"comparison": comparison}
            yield out(f"{comparison}_perft4_pct", pool, **meta)
            yield out(f"{comparison}_bishop_cp_diff", pool, **meta)
            for role, tier, delta in product(ROLES, ("near", "far"), ("diff", "pct")):
                yield out(f"{comparison}_{role}_legal_{tier}_{delta}", pool, **meta)
            for ply, delta in product(range(1, 5), ("diff", "pct")):
                yield out(f"{comparison}_d{ply}_legal_{delta}", pool, **meta)
            metrics = ("legal_near", "legal_far", *(f"{c}_{m}_{t}" for c, m, t in product(CONDITIONS, ("count", "ratio"), THRESHOLDS)))
            for metric in metrics:
                yield out(f"{comparison}_{metric}_asymmetry", pool, **meta)
                for role, delta in product(ROLES, ("diff", "pct")):
                    if metric.startswith("legal"):
                        continue
                    yield out(f"{comparison}_{role}_{metric}_{delta}", pool, **meta)
                key = f"{comparison}_{metric}_category"
                valid = [r for r in pool if r[key] is not None]
                for name in CATEGORIES:
                    selected = [r for r in valid if r[key] == name]
                    yield {
                        "section": "category", "metric": metric, "category": name, **meta,
                        "n": len(selected), "denominator": len(valid),
                        "pct": len(selected) / len(valid) * 100 if valid else None,
                        "matches": len({r["match_id"] for r in selected}),
                    }
                    if metric in ("legal_near", "all_count_50", "all_ratio_50"):
                        yield from outcome_rows(selected, meta | {"metric": metric, "category": name})
        if scope in ("c_available", "c_without_capture"):
            for metric in ("legal_near", "legal_far", "all_count_50", "all_ratio_50"):
                yield out(f"AB_minus_AC_{metric}_asymmetry", pool, **bits | {"comparison": "AB_minus_AC"})
        yield from outcome_rows(pool, bits | {"metric": "all", "category": "all"})


def outcome_rows(rows, meta):
    repetitions = Counter(row["match_id"] for row in rows)
    for role in ROLES:
        for outcome in RESULTS:
            event = [row for row in rows if row[f"{role}_outcome"] == outcome]
            weight = sum((Fraction(1, repetitions[row["match_id"]]) for row in event), Fraction())
            yield {
                "section": "outcome", **meta, "role": role, "outcome": outcome,
                "n": len(event), "denominator": len(rows), "matches": len(repetitions),
                "weighted_n": float(weight),
                "pct": float(100 * weight / len(repetitions)) if repetitions else None,
            }


def ranks(values, weights):
    order = sorted(range(len(values)), key=values.__getitem__)
    result = [0.0] * len(order)
    start = 0
    cumulative = 0.0
    while start < len(order):
        end = start + 1
        while end < len(order) and values[order[start]] == values[order[end]]:
            end += 1
        block_weight = sum(weights[index] for index in order[start:end])
        for index in order[start:end]:
            result[index] = cumulative + block_weight / 2
        cumulative += block_weight
        start = end
    return result


def rho(x, y, weights=None):
    if len(x) < 2:
        return None
    if weights is None:
        weights = [1] * len(x)
    a, b = ranks(x, weights), ranks(y, weights)
    total = sum(weights)
    am = sum(w * v for w, v in zip(weights, a)) / total
    bm = sum(w * v for w, v in zip(weights, b)) / total
    pairs = [(w, u - am, v - bm) for w, u, v in zip(weights, a, b)]
    den = sqrt(sum(w * u * u for w, u, _ in pairs) * sum(w * v * v for w, _, v in pairs))
    return sum(w * u * v for w, u, v in pairs) / den if den else None


def correlation(rows, x, y, match_weighted=False, repeats=2000):
    clusters = defaultdict(list)
    for row in rows:
        if row[x] is not None and row[y] is not None:
            clusters[row["match_id"]].append((row[x], row[y]))
    blocks = list(clusters.values())
    n = sum(map(len, blocks))

    def coefficient(selected):
        xy = [item for block in selected for item in block]
        weights = [1 / len(block) for block in selected for _ in block] if match_weighted else None
        return rho(*zip(*xy), weights=weights) if len(xy) >= 2 else None

    value = coefficient(blocks)
    boot = []
    if len(blocks) >= 3 and value is not None:
        rng = Random(42)
        for _ in range(repeats):
            replicate = coefficient(rng.choices(blocks, k=len(blocks)))
            if replicate is not None:
                boot.append(replicate)
        boot.sort()
    return {
        "n": n, "matches": len(blocks), "rho": value, "bootstrap_valid": len(boot),
        "ci_low": quantile(boot, 0.025) if boot else None,
        "ci_high": quantile(boot, 0.975) if boot else None,
        "match_weighted": match_weighted,
    }


def correlation_rows(rows):
    for row in rows:
        row["bishop_result_score"] = RESULTS.index(row["bishop_outcome"]) / 2
    for scope, group, pool in samples(rows):
        if scope == "perft4_shrinks_AB":
            continue
        contrasts = ("AB",) if scope == "pilot" else ("AB", "AC", "CB", "AB_minus_AC")
        for comparison, metric in product(contrasts, ("legal_near", "legal_far", "all_count_50", "all_ratio_50")):
            x = f"{comparison}_{metric}_asymmetry"
            y = f"{'CB' if comparison == 'AB_minus_AC' else comparison}_bishop_cp_diff"
            yield {
                "scope": scope, "initiator_piece": group, "comparison": comparison, "metric": metric,
                "predictor": x, "response": y, **correlation(pool, x, y),
            }
            if comparison == "AB":
                yield {
                    "scope": scope, "initiator_piece": group, "comparison": comparison, "metric": metric,
                    "predictor": x, "response": "bishop_result_score",
                    **correlation(pool, x, "bishop_result_score", match_weighted=True),
                }
