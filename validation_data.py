"""Reconstruct all exchanges and rank controls using only baseline features."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import chess
import numpy as np

from bilateral import load_pilot
from bilateral_export import csv_output
from continuation_games import phase
from pilot import collect, write_json

WEIGHTS = np.array([1, 3, 3, 5, 9])
LIMITS = np.array([6, 100, 125, 8, 4, 3, 3])
GATE_PILOT = {3, 10, 27, 45}


def feature(board, meta):
    white = board.turn
    w, b = meta["white_elo"], meta["black_elo"]
    material = [len(board.pieces(t, c)) for c in (True, False) for t in range(1, 6)]
    return [board.fullmove_number, (w+b)/2, (w-b) if white else (b-w),
            board.legal_moves.count(), *material]


def eligible_transitions(length, exchanges):
    occupied = {ply for e in exchanges for ply in (e.ply, e.ply+1)}
    return [i for i in range(1, length) if not {i, i+1} & occupied]


def prepare(project, work, twic):
    results=project/"results"
    out=results/"validation"
    pilot=load_pilot(results)
    pilot_ids={(r["match_id"],int(r["ply"])):int(r["pilot_id"]) for r in pilot}
    pilot_matches={m for m,_ in pilot_ids}
    matches={}
    cases=[]
    candidates=defaultdict(list)

    def accept(meta, game, exchanges, capped):
        moves=list(game.mainline_moves())
        match=meta["match_id"]
        board=game.board()
        feeds=set(eligible_transitions(len(moves), exchanges)) if match not in pilot_matches else set()
        found={e.ply:e for e in exchanges}
        if board.ply()!=0:
            raise ValueError("Başlangıç dışı PGN.")
        matches[match] = {"meta":meta,"initial":board.fen(),"moves":[m.uci() for m in moves]}
        for i,move in enumerate(moves,1):
            if i in feeds or i in found:
                details = {"match_id":match,"start_ply":i,"event":meta["event"],"fen":board.fen(),
                           "root_color":"white" if board.turn else "black","phase":phase(board.fullmove_number),
                           "features":feature(board,meta)}
                if i in found:
                    e=found[i]
                    assert details["fen"]==e.before_fen
                    p=pilot_ids.get((match,i))
                    cases.append(details | {"id":f"T{len(cases)+1:04}","pilot_id":p,
                                           "cohort":"pilot" if p else "pilot_match_other" if match in pilot_matches else "independent",
                                           "bishop_side":"white" if e.bishop_side else "black",
                                           "after_fen":e.after_fen})
                else:
                    candidates[details["root_color"],details["phase"]].append(details)
            board.push(move)

    collect(twic,accept)
    assert len(matches)==842 and len(cases)==932
    selected={}
    for key, rows in candidates.items():
        values=np.array([r["features"] for r in rows])
        events=np.array([r["event"] for r in rows])
        match_ids=np.array([r["match_id"] for r in rows])
        for case in cases:
            if (case["root_color"],case["phase"])!=key:
                continue
            diff=values-np.array(case["features"])
            material=np.abs(diff[:,4:]).sum(axis=1)
            score=np.column_stack((np.abs(diff[:,:4]), material,
                                  abs(diff[:,4:9]@WEIGHTS),abs(diff[:,9:14]@WEIGHTS)))
            valid = np.flatnonzero(np.all(score<=LIMITS,axis=1)&(match_ids!=case["match_id"]))
            distance=((score[valid]/LIMITS)**2).sum(axis=1)
            order=np.argsort(distance,kind="stable")
            slots=[4,2]
            choices=[]
            for i in order:
                idx=valid[i]
                different=int(events[idx]!=case["event"])
                if slots[different]:
                    slots[different]-=1
                    row=rows[idx]
                    cid=f"K{row['match_id']}_{row['start_ply']}"
                    selected[cid]=row|{"id":cid}
                    choices.append({"id":cid,"distance":float(distance[i]),"same_event":not different})
                if not any(slots):
                    break
            case["candidates"]=choices

    write_json(work/"inputs.json",{"cases":cases,"candidates":selected,"matches":matches})
    manifest=[]
    for c in cases:
        meta=matches[c["match_id"]]["meta"]
        manifest.append({k:v for k,v in c.items() if k not in ("features","candidates")} | {
            "static_candidates":len(c["candidates"]), "gate":c["pilot_id"] in GATE_PILOT,
            "eligible_followup_plies":len(matches[c["match_id"]]["moves"])-c["start_ply"]-1,
            **{k:meta[k] for k in ("round","date","white","black","white_fide_id","black_fide_id","white_elo","black_elo","result")},
        })
    csv_output(out/"sample_manifest.csv",manifest)
    print(Counter(c["cohort"] for c in cases),len(selected),"candidate positions",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("project","work","twic"):
        p.add_argument("--"+key,type=Path,required=True)
    args=p.parse_args()
    prepare(args.project,args.work,args.twic)
