"""Reconstruct the frozen TWIC pool and analyze recorded game results."""

import argparse
from collections import Counter
from pathlib import Path

import chess

from bilateral import load_pilot
from bilateral_export import csv_output
from bilateral_metrics import describe, outcome_for
from continuation_stats import binary_comparison, cluster_mean, holm, logistic, wilson
from pilot import collect, exchange_row, write_json


def phase(move):
    return "01–20" if move <= 20 else "21–40" if move <= 40 else "41+"


def elo_band(gap):
    return "≤−100" if gap <= -100 else "−99…−25" if gap <= -25 else "−24…24" if gap < 25 else "25…99" if gap < 100 else "100+"


def role_rows(meta, exchange, replies, capped):
    row = exchange_row(exchange)
    for role in ("bishop", "knight"):
        color = row[f"{role}_side"]
        opponent = "black" if color == "white" else "white"
        acting = "initiator" if color == row["initiator"] else "recapturer"
        out = outcome_for(meta["result"], color)
        elo = meta[f"{color}_elo"]
        gap = elo - meta[f"{opponent}_elo"]
        yield meta | row | {
            "piece": role, "action": acting, "combined_role": f"{role}_{acting}", "color": color,
            "player": meta[color], "elo": elo, "elo_gap": gap, "elo_band": elo_band(gap),
            "phase": phase(exchange.move_number), "recapture_legal_choices": replies,
            "forced": replies == 1, "cap2": capped, "completion_ply": exchange.ply + 1,
            "outcome": out, "win": int(out == "win"), "draw": int(out == "draw"),
            "loss": int(out == "loss"), "score": {"win": 1, "draw": .5, "loss": 0}[out],
        }


def complete_by(length, completion, landmark):
    return None if length < 2 * landmark else any(p <= 2 * landmark for p in completion)


def reconstruct(twic, results, work):
    frozen = load_pilot(results)
    wanted = {(r["match_id"], int(r["ply"])): r for r in frozen}
    games, roles, tasks = [], [], {}

    def accept(meta, game, exchanges, capped):
        moves = list(game.mainline_moves())
        board = game.board()
        if board.ply() != 0:
            raise ValueError("Landmark tam başlangıçlı PGN gerektirir.")
        completion = [e.ply + 1 for e in exchanges]
        match_result = meta["result"]
        game_row = meta | {
            "ply": len(moves), "full_moves": (len(moves) + 1) // 2, "exchanges": len(exchanges),
            "completion_plies": "|".join(map(str, completion)),
            "average_elo": (meta["white_elo"] + meta["black_elo"]) / 2,
            "abs_elo_gap": abs(meta["white_elo"] - meta["black_elo"]),
            "draw": int(match_result == "1/2-1/2"), "white_win": int(match_result == "1-0"),
            "black_win": int(match_result == "0-1"),
        }
        game_row.update({f"exchange_by_{n}": complete_by(len(moves), completion, n) for n in (20, 30, 40)})
        games.append(game_row)

        starts = {e.ply: e for e in exchanges}
        capped = {e.ply for e in capped}
        for k, move in enumerate(moves, 1):
            board.push(move)
            if k in starts:
                e = starts[k]
                roles.extend(role_rows(meta, e, board.legal_moves.count(), k in capped))
            key = (meta["match_id"], k - 1)
            if key not in wanted:
                continue
            original = wanted[key]
            if board.fen() != original["after_fen"] or moves[k-2].uci() != original["first_uci"] or move.uci() != original["reply_uci"]:
                raise ValueError(f"Pilot B eşleşmedi: {original['pilot_id']}")
            tasks[original["pilot_id"]] = {
                "source": original, "start_fen": game.board().fen(),
                "history": [m.uci() for m in moves[:k]],
                "future": [m.uci() for m in moves[k:k+20]],
                "remaining_plies": len(moves) - k,
            }

    _, stats = collect(twic, accept)
    assert len(games) == 842 and len(roles) == 1864 and len(tasks) == 100
    assert sum(r["cap2"] for r in roles) == 1724
    write_json(work / "tasks.json", tasks)
    write_json(work / "source_checks.json", {"archives": stats["archives"], "matches": len(games), "exchanges": len(roles)//2})
    csv_output(results / "game_exchange_counts.csv", games)
    csv_output(results / "exchange_roles.csv", roles)
    return games, roles


def role_summaries(roles):
    output, comparisons = [], []
    group_keys = ("combined_role", "action", "piece", "color", "elo_band", "phase", "forced")
    for scope in ("all", "cap2"):
        pool = [r for r in roles if scope == "all" or r["cap2"]]
        for dimension in group_keys:
            for level in sorted({r[dimension] for r in pool}):
                group = [r for r in pool if r[dimension] == level]
                for weighted in (False, True):
                    row = {"scope": scope, "dimension": dimension, "level": level, "match_weighted": weighted,
                           "exchange_n": len(group), "matches": len({r["match_id"] for r in group})}
                    for metric in ("win", "draw", "loss", "score"):
                        result = cluster_mean(group, metric, weighted)
                        row.update({f"{metric}_{key}": result.get(key) for key in ("estimate", "ci_low", "ci_high", "median", "sd", "p25", "p75")})
                    output.append(row)
        for key, first, second in (("action", "initiator", "recapturer"), ("piece", "bishop", "knight"), ("color", "white", "black")):
            paired = [{**r, "diff": 2 * r["score"] - 1} for r in pool if r[key] == first]
            for weighted in (False, True):
                comparisons.append({"analysis": "role_score_difference", "scope": scope, "contrast": f"{first}-{second}",
                                    "match_weighted": weighted, **cluster_mean(paired, "diff", weighted)})
        for key, values in (("forced", (False, True)), ("phase", ("01–20","21–40","41+"))):
            for level in values:
                paired = [{**r, "diff": 2*r["score"]-1} for r in pool if r["action"] == "initiator" and r[key] == level]
                comparisons.append({"analysis":"role_score_difference","scope":scope,"contrast":f"initiator-recapturer|{key}={level}",
                                    "match_weighted":True,**cluster_mean(paired,"diff")})
    holm(comparisons)
    return output, comparisons


def draw_group(rows, label, **options):
    n = len(rows)
    draws = sum(r["draw"] for r in rows)
    low, high = wilson(draws, n)
    lengths = describe(r["full_moves"] for r in rows)
    counts = Counter(r["event"] for r in rows)
    return {"kind":"group","level": label, "n": n, "draw_n": draws,
            "draw_rate": draws/n if n else None, "draw_ci_low":low,"draw_ci_high":high,
            "white_win_rate":sum(r["white_win"] for r in rows)/n if n else None,
            "black_win_rate":sum(r["black_win"] for r in rows)/n if n else None,
            "mean_length":lengths["mean"],"median_length":lengths["median"],"sd_length":lengths["sd"],
            "q1_length":lengths["p25"],"q3_length":lengths["p75"],
            "mean_elo":sum(r["average_elo"] for r in rows)/n if n else None,
            "mean_abs_elo_gap":sum(r["abs_elo_gap"] for r in rows)/n if n else None,
            "tournaments":"|".join(f"{key}={value}" for key,value in sorted(counts.items())),**options}


def draw_analysis(games):
    groups = [
        ("none", lambda n: n == 0), ("any", lambda n: n > 0),
        ("one", lambda n: n == 1), ("two", lambda n: n == 2), ("three_plus", lambda n: n >= 3),
    ]
    raw = [draw_group([r for r in games if check(r["exchanges"])], level) for level, check in groups]
    event_rows = [draw_group([r for r in games if r["event"] == ev and check(r["exchanges"])], level, event=ev)
                  for ev in sorted({r["event"] for r in games}) for level, check in groups]
    none, any_group = raw[:2]
    primary = {"kind":"primary","level":"any-none","n":len(games),
               **binary_comparison(any_group["draw_n"], any_group["n"], none["draw_n"], none["n"])}
    events = sorted({r["event"] for r in games})[1:]
    covariates = ["exposed","elo_gap100","elo_mean100",*events]
    for r in games:
        r.update(elo_gap100=r["abs_elo_gap"]/100, elo_mean100=(r["average_elo"]-2600)/100)
        r.update({event: int(r["event"] == event) for event in events})

    def adjusted(rows, key, kind, **meta):
        dataset = [r | {"exposed": int(bool(r[key]))} for r in rows]
        return {"kind":kind,**meta,**logistic(dataset,covariates,"draw")}

    adjusted_main = adjusted(games,"exchanges","adjusted")
    landmarks, tests = [], [adjusted_main]
    for horizon in (20,30,40):
        key = f"exchange_by_{horizon}"
        reached = [r for r in games if r[key] is not None]
        a,b = (draw_group([r for r in reached if r[key] == flag], "any" if flag else "none", landmark=horizon) for flag in (True,False))
        effect = {"kind":"landmark","landmark":horizon,"n":len(reached),
                  **binary_comparison(a["draw_n"],a["n"],b["draw_n"],b["n"])}
        fit = adjusted(reached,key,"landmark_adjusted",landmark=horizon)
        landmarks.extend((a,b,effect,fit))
        tests.extend((effect,fit))
    holm(tests)
    return raw + event_rows + [primary,adjusted_main],landmarks


def run(twic,results,work):
    games,roles = reconstruct(twic,results,work)
    summaries, contrasts = role_summaries(roles)
    draws, landmarks = draw_analysis(games)
    csv_output(results / "exchange_roles_summary.csv", summaries)
    csv_output(results / "draw_comparison.csv", draws)
    csv_output(results / "draw_landmark_analysis.csv", landmarks)
    csv_output(work / "nonengine_outcomes.csv", contrasts)
    print("842 maç ve 932 takas; motorsuz analiz tamamlandı.",flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("twic","results","work"):
        parser.add_argument("--"+key, type=Path, required=True)
    args = parser.parse_args()
    run(args.twic,args.results,args.work)
