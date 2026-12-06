"""Summarize actual player behavior, follow-up performance, and outcomes."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from bilateral_export import csv_output
from bilateral_metrics import describe
from continuation_engine import WINDOWS, player, states
from continuation_stats import cluster_mean, holm, linear
from pilot import read_csv


SCORE = {"win":1, "draw":.5, "loss":0}
CATEGORIES = ("both_up","both_down","bishop_up","knight_up","at_least_one_unchanged","missing")


def performance(rows, root, endpoint, horizon):
    losses = [r["cp_loss"] for r in rows if r["cp_loss"] is not None]
    cp = describe(losses)
    complete = len(rows) == horizon and endpoint is not None
    sign = 1 if root["color"] == "white" else -1
    before = root["B_player_cp"]
    after = endpoint["white_cp"] * sign if complete and endpoint["white_cp"] is not None else None
    output = {**root, "horizon":horizon,"observed_moves":len(rows),"complete":complete,
              "missing_moves":horizon-len(rows),"cp_n":cp["n"],"mate_cp_missing":len(rows)-cp["n"],
              **{f"cp_loss_{k}":cp[k] for k in ("mean","median","sd","p25","p75","min","max")},
              "cp_loss_total":sum(losses) if losses else None,
              "endpoint_fen":endpoint["fen"] if complete else None,
              "endpoint_terminal":endpoint["terminal"] if complete else None,
              "endpoint_termination":endpoint["termination"] if complete else None,
              "end_player_cp":after,
              "end_player_mate":sign*endpoint["white_mate"] if complete and endpoint["white_mate"] is not None else None,
              "end_player_mate_result":("win" if endpoint["mate_winner"]==root["color"] else "loss") if complete and endpoint["mate_winner"] else None,
              "eval_change_cp":after-before if before is not None and after is not None else None}
    for t in (25,50,100):
        output[f"preferred_{t}"] = sum(r[f"played_quality_{t}"] for r in rows)/len(rows) if rows else None
        output[f"uniform_{t}"] = sum(r[f"ratio_{t}"] for r in rows)/len(rows) if rows else None
        output[f"preference_minus_uniform_{t}"] = output[f"preferred_{t}"]-output[f"uniform_{t}"] if rows else None
    return output


def options_group(bishop, knight):
    if bishop is None or knight is None:
        return "missing"
    def direction(v): return 0 if abs(v)<1e-12 else 1 if v>0 else -1
    return {(1,1):"both_up",(-1,-1):"both_down",(1,-1):"bishop_up",(-1,1):"knight_up"}.get(
        (direction(bishop),direction(knight)), "at_least_one_unchanged"
    )


def num(row, key):
    return float(row[key]) if row.get(key) not in ("",None) else None


def records(work, results):
    source = {int(r["pilot_id"]): r for r in read_csv(results/"pilot_100_bilateral.csv")}
    tasks = json.loads((work/"tasks.json").read_text())
    all_moves, windows, pilot_roles = [], [], []
    for pid, original in source.items():
        task = tasks[str(pid)]
        directory = work/"checkpoints"/f"{pid:03d}"
        done = json.loads((directory/"done.json").read_text())
        measured = [json.loads(f.read_text()) for f in sorted(directory.glob("move_*.json"))]
        played = [x for x in measured if x["record_type"] == "move"]
        expected = [(ply, board, move) for ply,board,move in states(task) if move]
        assert len(played)==len(expected)==done["observed_plies"]
        for a,(ply,board,move) in zip(played,expected,strict=True):
            assert (a["ply_from_exchange"],a["fen"],a["played_uci"]) == (ply,board.fen(),move.uci())
        common = {"pilot_id":pid,"match_id":original["match_id"],"event":original["event"],
                  "exchange_move_number":int(original["move_number"]),"result":original["result"]}
        group = options_group(num(original,"AB_bishop_all_count_50_diff"),num(original,"AB_knight_all_count_50_diff"))
        for move in measured:
            all_moves.append(common | move | {"options_category":group})
        end = {int(p.stem.split("_")[1]):json.loads(p.read_text()) for p in directory.glob("end_*.json")}
        for color, sign in (("white",1),("black",-1)):
            who = player(original,color)
            other = "black" if color=="white" else "white"
            a, b = num(original,"before_white_cp"), num(original,"after_white_cp")
            gap = who["elo"] - int(original[f"{other}_elo"])
            root = common | who | {
                "options_category":group,"quality_gain":num(original,f"AB_{who['piece']}_all_count_50_diff"),
                "white":int(color=="white"),"score":SCORE[who["outcome"]],"elo_gap100":gap/100,
                "A_player_cp":None if a is None else a*sign,
                "B_player_cp":None if b is None else b*sign,
                "B_player_mate":int(original["after_white_mate"])*sign if original["after_white_mate"] else None,
                "B_player_mate_result":("win" if original["after_mate_winner"]==color else "loss") if original["after_mate_winner"] else None,
                "available_followup_plies":task["remaining_plies"],
            }
            pilot_roles.append(root | {"role_code":.5 if who["role"]=="initiator" else -.5,
                                       "started_with":who["piece"] if who["role"]=="initiator" else ("knight" if who["piece"]=="bishop" else "bishop"),
                                       "A_cp100":None if a is None else a*sign/100,
                                       "stage10":(root["exchange_move_number"]-25)/10})
            for n in WINDOWS:
                observed = [r for r in played[:2*n] if r["color"]==color]
                windows.append(performance(observed,root,end.get(n),n))
    return all_moves,windows,pilot_roles


def preference_summary(moves):
    played = [r for r in moves if r["record_type"] == "move"]
    groups = [("overall","all",played)]
    for key in ("piece","role","color"):
        groups.extend((key,value,[r for r in played if r[key]==value]) for value in sorted({r[key] for r in played}))
    contrasts = []
    for dimension,level,group in groups:
        for n in (1,2,5,10):
            base = [r for r in group if r["player_move_number"]<=n]
            for t in (25,50,100):
                comparisons = [r | {"preference_gap":r[f"played_quality_{t}"]-r[f"ratio_{t}"]} for r in base]
                common = {"section":"preference","dimension":dimension,"level":level,"horizon":n,
                          "threshold":t,"exchanges":len({r["pilot_id"] for r in base})}
                for name,source,metric in (("played",base,f"played_quality_{t}"),("uniform",base,f"ratio_{t}"),("excess",comparisons,"preference_gap"),("cp_loss",base,"cp_loss")):
                    result = cluster_mean(source,metric)
                    if name!="excess":
                        result.pop("p",None)
                    contrasts.append(common | {"metric":name,**result})
    holm(contrasts)
    return contrasts


def categorize_windows(windows):
    output = []
    for horizon in WINDOWS:
        for cat in CATEGORIES:
            for piece in ("bishop","knight"):
                group=[r for r in windows if r["horizon"]==horizon and r["piece"]==piece and r["options_category"]==cat]
                for metric in ("win","draw","loss","preferred_50","cp_loss_mean","eval_change_cp"):
                    pool=[r | {key:int(r["outcome"]==key) for key in ("win","draw","loss")} for r in group]
                    stats=cluster_mean(pool,metric)
                    stats.pop("p",None)
                    output.append({"analysis":"options_category","category":cat,"piece":piece,"horizon":horizon,
                                   "metric":metric,"exchange_n":len(group),"complete_exchanges":sum(r["complete"] for r in group)} | stats)
    return output


def associations(moves, windows, pilot_roles, results):
    played = [r | {"options5":r["count_50"]/5,"option_ratio10":r["ratio_50"]*10}
              for r in moves if r["record_type"]=="move"]
    tests = [
        {"analysis":"move_association", **linear(played,"options5","played_quality_50")},
        {"analysis":"move_association", **linear(played,"options5","cp_loss")},
        {"analysis":"move_association", **linear(played,"option_ratio10","cp_loss")},
    ]
    pairs = defaultdict(dict)
    for r in windows:
        if r["horizon"] == 10 and r["complete"]:
            pairs[r["pilot_id"]][r["piece"]]=r
    contrasts=[]
    for pair in pairs.values():
        if len(pair)!=2:
            continue
        b,k=pair["bishop"],pair["knight"]
        diff=lambda key: None if b[key] is None or k[key] is None else b[key]-k[key]
        contrasts.append({
            "match_id":b["match_id"],"gain_difference":diff("quality_gain"),
            "cp_loss_difference":diff("cp_loss_mean"),"preference_gap10":None if diff("preferred_50") is None else diff("preferred_50")*10,
            "score_difference":diff("score"),"eval_change":b["eval_change_cp"],
            "A_cp100":b["A_player_cp"]/100 if b["A_player_cp"] is not None else None,
            "elo_gap100":b["elo_gap100"],"white":b["white"],"stage10":(b["exchange_move_number"]-25)/10,
        })
    controls=("A_cp100","elo_gap100","white","stage10")
    for x,y in (("gain_difference","cp_loss_difference"),("gain_difference","score_difference"),
                ("gain_difference","eval_change"),("preference_gap10","score_difference")):
        for covariates in ((),controls):
            tests.append({"analysis":"paired_10",**linear(contrasts,x,y,covariates)})
    for group in ("all","bishop","knight"):
        data=[r for r in pilot_roles if group=="all" or r["started_with"]==group]
        for covariates in ((),controls):
            tests.append({"analysis":"pilot_role","group":group,**linear(data,"role_code","score",covariates)})
    # This result is defined by the direction of the option gain, regardless of whether a window completes.
    a = defaultdict(dict)
    for r in pilot_roles:
        a[r["pilot_id"]][r["piece"]]=r
    favored = []
    for pair in a.values():
        b,k=pair["bishop"],pair["knight"]
        if b["quality_gain"] is None or k["quality_gain"] is None or abs(b["quality_gain"]-k["quality_gain"])<1e-12:
            continue
        favored.append(max((b,k),key=lambda r:r["quality_gain"]))
    for scope in ("all","opposite_change"):
        data=[r for r in favored if scope=="all" or r["options_category"] in ("bishop_up","knight_up")]
        for key in ("win","draw","loss","score"):
            rows=[r | {metric:int(r["outcome"]==metric) for metric in ("win","draw","loss")} for r in data]
            tests.append({"analysis":"larger_gain_outcome","scope":scope,"metric":key,"exchange_n":len(data),
                          **cluster_mean(rows,key,null=.5 if key=="score" else 0)})
            if key!="score":
                tests[-1].pop("p",None)
    role_data = []
    for r in read_csv(results/"exchange_roles.csv"):
        if r["action"]=="initiator":
            role_data.append(r | {"started_bishop":int(r["piece"]=="bishop"),"score":float(r["score"]),"cap2":r["cap2"]=="True"})
    for scope in ("all","cap2"):
        data=[r for r in role_data if scope=="all" or r["cap2"]]
        tests.append({"analysis":"start_piece_score_difference","scope":scope,
                      **linear(data,"started_bishop","score")})
    holm(tests)
    return tests


def run(results,work):
    moves,windows,role=records(work,results)
    summary=preference_summary(moves)
    stats=associations(moves,windows,role,results)
    combined = read_csv(work/"nonengine_outcomes.csv") + categorize_windows(windows) + stats
    for name,rows in (("actual_moves.csv",moves),("actual_moves_summary.csv",summary),
                      ("post_exchange_performance.csv",windows),("outcome_statistics.csv",combined)):
        csv_output(results/name,rows)
    print(f"{sum(r['record_type']=='move' for r in moves)} gerçek hamle | {len(windows)} oyuncu penceresi",flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("results","work"):
        parser.add_argument("--"+key,type=Path,required=True)
    args=parser.parse_args()
    run(args.results,args.work)
