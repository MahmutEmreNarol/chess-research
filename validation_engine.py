"""Checkpointed matching features and paired engine measurements."""

import argparse
import asyncio
import json
import os
import subprocess
import sys
from collections import Counter, OrderedDict
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

import chess
import chess.engine

from analyze_space import analyze_root_quality, evaluate, mobility_by_ply, perft_by_ply
from bilateral import ENGINE_SHA, digest
from bilateral_export import csv_output
from continuation_engine import played_row
from pilot import read_csv, write_json
from validation_data import GATE_PILOT

THRESHOLDS=(25,50,100)


class TargetInfoProtocol(chess.engine.UciProtocol):
    """Skip intermediate quality-depth telemetry while retaining final PV checks."""
    filter_depth = None

    def _line_received(self,line):
        if self.filter_depth and line.startswith("info depth ") and line.split(maxsplit=3)[2] != str(self.filter_depth):
            return
        super()._line_received(line)


class Measurements:
    def __init__(self, engine, project, work):
        self.engine=engine
        self.counts=Counter()
        self.work=work
        results=project/"results"
        self.baseline={int(r["pilot_id"]):r for r in read_csv(results/"pilot_100_bilateral.csv")}
        self.prior_actual={(r["fen"],r["played_uci"]):r for r in read_csv(results/"actual_moves.csv") if r["record_type"]=="move"}
        self.prior_end={r["endpoint_fen"]:r for r in read_csv(results/"post_exchange_performance.csv") if r["endpoint_fen"] and r["color"]=="white"}
        self.quality_cache={}
        self.child_cache=OrderedDict()
        self.base_cache={}
        for row in self.baseline.values():
            for p in ("before","after","control"):
                fen=row[f"{p}_fen"]
                if not fen:
                    continue
                self.base_cache[fen]={"white_cp":nullable(row[f"{p}_white_cp"],int),
                                       "white_mate":nullable(row[f"{p}_white_mate"],int),
                                       "mate_winner":row[f"{p}_mate_winner"] or None}
                self.quality_cache[fen]={"moves":json.loads(row[f"{p}_quality_moves"]),
                                         "best_uci":row[f"{p}_quality_best_uci"] or None,
                                         "legal_count":int(row[f"{p}_quality_legal_count"]),
                                         **{f"{k}_{t}":nullable(row[f"{p}_quality_{k}_{t}"],int if k=="count" else float)
                                            for t in THRESHOLDS for k in ("count","ratio")}}

    async def base(self,board):
        fen=board.fen()
        if fen not in self.base_cache:
            if fen in self.prior_end:
                row=self.prior_end[fen]
                self.base_cache[fen]={"white_cp":nullable(row["end_player_cp"],int),
                                      "white_mate":nullable(row["end_player_mate"],int),
                                      "mate_winner":("white" if row["end_player_mate_result"]=="win" else "black") if row["end_player_mate_result"] else None}
            else:
                self.counts["depth22"]+=1
                result=asdict(await evaluate(self.engine,chess.Board(fen),22))
                self.base_cache[fen]={k:result[k] for k in ("white_cp","white_mate","mate_winner")}
        return self.base_cache[fen]

    async def quality(self, board, kind="quality_child", cache=False):
        fen=board.fen()
        if fen in self.quality_cache:
            self.counts["quality_reused"]+=1
            return self.quality_cache[fen]
        if fen in self.child_cache:
            self.counts["quality_reused"]+=1
            self.child_cache.move_to_end(fen)
            return self.child_cache[fen]
        self.counts[kind]+=bool(board.legal_moves)
        self.engine.filter_depth=12
        try:
            result=await analyze_root_quality(self.engine,chess.Board(fen),12)
        finally:
            self.engine.filter_depth=None
        if cache:
            self.quality_cache[fen]=result
        elif kind=="quality_child":
            self.child_cache[fen]=result
            if len(self.child_cache)>2048:
                self.child_cache.popitem(last=False)
        return result

    async def screen(self, item):
        board=chess.Board(item["fen"])
        base=await self.base(board)
        quality=await self.quality(board,"quality_screen",cache=True)
        return {"base":base,"quality_50":quality["count_50"],"fen":board.fen(),
                "root_quality":quality}

    async def phase(self, board, pid, label, screen=None):
        fen=board.fen()
        if pid in self.baseline:
            row=self.baseline[pid]
            phase="before" if label=="A" else "after"
            assert row[f"{phase}_fen"]==fen
            return {
                "fen":fen, "perft":[int(row[f"perft_{phase}_{d}"]) for d in range(1,5)],
                "root":[int(row[f"{phase}_quality_count_{t}"]) for t in THRESHOLDS],
                "opponent":[nullable(row[f"{label}_opponent_all_count_{t}_mean"],float) for t in THRESHOLDS],
                "root_ratios":[nullable(row[f"{phase}_quality_ratio_{t}"],float) for t in THRESHOLDS],
                "opponent_ratios":[nullable(row[f"{label}_opponent_all_ratio_{t}_mean"],float) for t in THRESHOLDS],
                "base":await self.base(board),"reused":True,
            }
        if screen:
            self.base_cache[fen]=screen["base"]
            self.quality_cache[fen]=screen["root_quality"]
        root=await self.quality(board,"quality_root",cache=True)
        count=perft_by_ply(board,4)
        children=[]
        for move in sorted(board.legal_moves,key=chess.Move.uci):
            board.push(move)
            try:
                children.append(await self.quality(board))
            finally:
                board.pop()
        if len(children)!=count[0] or sum(c["legal_count"] for c in children)!=count[1]:
            raise ValueError("İkinci katman kapsamı Perft ile uyuşmuyor.")
        means=[sum(c[f"count_{t}"] for c in children)/len(children) if children else None for t in THRESHOLDS]
        levels=[[c[f"ratio_{t}"] for c in children if c[f"ratio_{t}"] is not None] for t in THRESHOLDS]
        return {"fen":fen,"perft":count,"root":[root[f"count_{t}"] for t in THRESHOLDS],
                "opponent":means,"root_ratios":[root[f"ratio_{t}"] for t in THRESHOLDS],
                "opponent_ratios":[sum(values)/len(values) if values else None for values in levels],
                "base":await self.base(board),"reused":False}

    async def actual(self, board, ucis):
        moves, ends=[],{}
        for i,uci in enumerate(ucis,1):
            move=board.parse_uci(uci)
            fen=board.fen()
            cached=self.prior_actual.get((fen,uci))
            match={"fen":fen,"ply_from_B":i,"color":"white" if board.turn else "black",
                   "played_uci":uci,"played_san":board.san(move),"reused":cached is not None}
            if cached:
                for key in ("legal_count","cp_loss",*(f"{m}_{t}" for m in ("count","ratio","played_quality") for t in THRESHOLDS)):
                    match[key]=nullable(cached[key],float if key.startswith("ratio") else int)
                match.update({k:nullable(cached[k],int) for k in ("played_cp","best_cp","played_mate","best_mate")})
                match.update({k:cached[k] or None for k in ("best_uci","best_san","played_mate_result","best_mate_result")})
                self.counts["actual_reused"]+=1
            else:
                match.update(played_row(board,move,await self.quality(board,"quality_actual",cache=True)))
            moves.append(match)
            board.push(move)
            if i in (10,20):
                ends[str(i)]=await self.base(board)
        outcome=board.outcome(claim_draw=False)
        return {"moves":moves,"ends":ends,"final_fen":board.fen(),
                "short_window":len(ucis)<20,"termination":outcome.termination.name.lower() if outcome else None}


def nullable(value,cast):
    return cast(value) if value not in ("",None) else None


def paths(work,group,item):
    return work/group/f"{item}.json"


def load_data(work, ids):
    data=json.loads((work/"inputs.json").read_text())
    index={r["id"]:r for r in data["cases"]}|data["candidates"]
    return data,index


async def worker(task, project, work, stockfish, ids):
    data,index=load_data(work,ids)
    transport,engine=await asyncio.wait_for(TargetInfoProtocol.popen(str(stockfish)),timeout=15)
    try:
        await asyncio.wait_for(engine.initialize(),timeout=15)
        assert engine.id["name"]=="Stockfish 19"
        await engine.configure({"Threads":1,"Hash":512})
        runner=Measurements(engine,project,work)
        for id_ in ids:
            dest=paths(work,task,id_)
            if dest.exists():
                continue
            start=perf_counter()
            runner.counts.clear()
            item=index[id_]
            if task=="screen":
                result=await runner.screen(item)
            else:
                game=data["matches"][item["match_id"]]
                board=chess.Board(game["initial"])
                start_at=item["start_ply"]-1
                for move in game["moves"][:start_at]:
                    board.push_uci(move)
                assert board.fen()==item["fen"]
                cached_path=paths(work,"screen",id_)
                cached=json.loads(cached_path.read_text()) if cached_path.exists() else None
                phase_a=await runner.phase(board,item.get("pilot_id"),"A",cached)
                for move in game["moves"][start_at:start_at+2]:
                    board.push_uci(move)
                if item.get("after_fen"):
                    assert item["after_fen"]==board.fen()
                phase_b=await runner.phase(board,item.get("pilot_id"),"B")
                result={"A":phase_a,"B":phase_b,
                        **await runner.actual(board,game["moves"][start_at+2:start_at+22])}
            write_json(dest, result | {"searches":dict(runner.counts),"seconds":perf_counter()-start})
            if task=="measure":
                print(task,id_,dict(runner.counts),flush=True)
        await asyncio.wait_for(engine.quit(),timeout=15)
    finally:
        transport.close()


def launch(task,args,ids):
    ids=[id_ for id_ in dict.fromkeys(ids) if not paths(args.work,task,id_).exists()]
    start=perf_counter()
    count=min(args.workers,len(ids))
    if not count:
        return {"new":0,"seconds":0}
    workers=[subprocess.Popen([sys.executable,__file__,"worker","--project",str(args.project),"--work",str(args.work),
                              "--stockfish",str(args.stockfish),"--task",task,"--ids",",".join(ids[i::count])])
             for i in range(count)]
    try:
        status=[p.wait() for p in workers]
        if any(status):
            raise RuntimeError(f"{task} workers {status}")
    finally:
        for p in workers:
            if p.poll() is None:
                p.terminate(); p.wait()
    return {"new":len(ids),"seconds":perf_counter()-start}


def match(cases,work):
    matches=[]
    for row in cases:
        id_=row["id"]
        original=json.loads(paths(work,"screen",id_).read_text())
        candidates=[]
        tested=0
        for trial in row["candidates"]:
            other=json.loads(paths(work,"screen",trial["id"]).read_text())
            a,b=(val["base"]["white_cp"] for val in (original,other))
            tested+=1
            if a is None or b is None:
                continue
            signed_cp=(b-a)*(1 if row["root_color"]=="white" else -1)
            q=other["quality_50"]-original["quality_50"]
            if abs(signed_cp)<=120 and abs(q)<=5:
                candidates.append(trial | {"cp_diff_control_minus_case":signed_cp,
                                           "q50_diff_control_minus_case":q,
                                           "score":trial["distance"]+(signed_cp/120)**2+(q/5)**2})
        closest=min(candidates,key=lambda r:(not r["same_event"],r["score"],r["id"])) if candidates else None
        matches.append({"exchange_id":id_,"case_match_id":row["match_id"],"cohort":row["cohort"],
                        "screened":tested,"passing":len(candidates),"status":"matched" if closest else "unmatched",
                        **({"control_id":closest["id"],**{k:v for k,v in closest.items() if k!="id"}} if closest else {})})
    return matches


def run(args):
    if args.action=="worker":
        asyncio.run(worker(args.task,args.project,args.work,args.stockfish,args.ids.split(",")))
        return
    if digest(args.stockfish)!=ENGINE_SHA:
        raise ValueError("Stockfish fingerprint mismatch")
    cpu_limit=args.work/"cpu_limit.json"
    if cpu_limit.exists() and hasattr(os,"sched_setaffinity"):
        preferred=set(json.loads(cpu_limit.read_text())["selected"])
        available=os.sched_getaffinity(0) & preferred
        if available:
            os.sched_setaffinity(0,available)
    config={name:digest(path) for name,path in {
        "protocol":args.project/"results/validation/validation_protocol.md",
        "inputs":args.work/"inputs.json","engine":args.stockfish,
    }.items()}
    configfile=args.work/"config.json"
    if configfile.exists() and json.loads(configfile.read_text())!=config:
        raise ValueError("Validation checkpoints incompatible.")
    if not configfile.exists():
        write_json(configfile,config)
    data,index=load_data(args.work,[])
    cases=data["cases"]
    if args.action=="gate":
        cases=[r for r in cases if r.get("pilot_id") in GATE_PILOT]+[r for r in cases if r["cohort"]=="independent"][:2]
    elif not (args.work/"gate.json").exists():
        raise ValueError("Önce süre denemesini tamamlayın.")
    ids=[r["id"] for r in cases]
    screen=launch("screen",args,ids+[t["id"] for r in cases for t in r["candidates"]])
    paired=match(cases,args.work)
    out=args.project/"results"/"validation"
    if args.action!="gate":
        csv_output(out/"matched_controls.csv",[r|{"control_match_id":index[r["control_id"]]["match_id"],
                   "control_start_ply":index[r["control_id"]]["start_ply"],"control_event":index[r["control_id"]]["event"]}
                   if r.get("control_id") else r for r in paired])
    controls=[r["control_id"] for r in paired if r.get("control_id")]
    measured=launch("measure",args,ids+controls)
    summary={"screen":screen,"measure":measured,"cases":len(ids),"controls":len(set(controls)),
             "matched":len(controls),"ids":list(dict.fromkeys(ids+controls))}
    prior=args.work/f"{args.action}.json"
    if (screen["new"] or measured["new"]) or not prior.exists():
        write_json(prior,summary)
    print(summary|{"ids":None},flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("gate","full","worker"))
    for key in ("project","work"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--stockfish",type=Path,default=Path("/usr/bin/stockfish"))
    p.add_argument("--workers",type=int,default=14)
    p.add_argument("--task",help=argparse.SUPPRESS)
    p.add_argument("--ids",help=argparse.SUPPRESS)
    run(p.parse_args())
