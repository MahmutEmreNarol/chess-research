"""Measure the fixed pilot's actual PGN continuations with the existing UCI protocol."""

import argparse
import asyncio
import csv
import json
import subprocess
import sys
from pathlib import Path
from time import perf_counter

import chess
import chess.engine

from analyze_space import analyze_root_quality, evaluate
from bilateral import ENGINE_SHA, GATE, PHASES, digest, quality_member
from bilateral_metrics import outcome_for, roles
from pilot import read_csv, write_json

WINDOWS = (2, 5, 10)


def states(task):
    board = chess.Board(task["start_fen"])
    for uci in task["history"]:
        board.push_uci(uci)
    if board.fen() != task["source"]["after_fen"]:
        raise ValueError("Gerçek devam B FEN'inden başlamıyor.")
    for ply, uci in enumerate(task["future"], 1):
        move = board.parse_uci(uci)
        yield ply, board.copy(), move
        board.push(move)
    yield len(task["future"]) + 1, board, None


def normalize(board):
    return chess.Board(board.fen())


def prepared_reuse(tasks, results, work):
    quality_fens, eval_fens = set(), set()
    for task in tasks.values():
        for ply, board, move in states(task):
            if move:
                quality_fens.add(board.fen())
            if ply - 1 in (4, 10, 20):
                eval_fens.add(board.fen())
    quality, evaluations = {}, {}

    def record(target, fen, result):
        if fen in target and target[fen] != result:
            raise ValueError(f"Önceki uyumlu ölçümlerde çakışma: {fen}")
        target[fen] = result

    for source in read_csv(results / "pilot_100.csv"):
        assert (source["engine_name"],source["engine_threads"],source["engine_hash_mb"],source["engine_search_depth"],source["quality_search_depth"]) == ("Stockfish 19","1","512","22","12")
        for phase in PHASES.values():
            fen = source[f"{phase}_fen"]
            if fen in quality_fens:
                details = json.loads(source[f"{phase}_quality_moves"])
                if not details:
                    continue
                assert source[f"{phase}_quality_reached_depth"] == "12"
                record(quality, fen, {"moves":details,"best_uci":source[f"{phase}_quality_best_uci"],"legal_count":len(details),
                                      **{f"{k}_{t}": (int if k=="count" else float)(source[f"{phase}_quality_{k}_{t}"]) for t in (25,50,100) for k in ("count","ratio")}})
            if fen in eval_fens:
                record(evaluations, fen, {k: (int(source[f"{phase}_{k}"]) if source[f"{phase}_{k}"] else None)
                                         for k in ("white_cp","white_mate")} | {"mate_winner":source[f"{phase}_mate_winner"] or None})
    with (results / "pilot_100_bilateral_branches.csv").open(encoding="utf-8", newline="") as stream:
        for source in csv.DictReader(stream):
            fen = source["opponent_fen"]
            if fen not in quality_fens:
                continue
            assert (source["engine_name"],source["threads"],source["hash_mb"],source["reached_depth"]) == ("Stockfish 19","1","512","12")
            details = json.loads(source["moves"])
            record(quality,fen,{"moves":details,"best_uci":source["best_uci"],"legal_count":len(details),
                                **{f"{k}_{t}":(int if k=="count" else float)(source[f"{k}_{t}"]) for t in (25,50,100) for k in ("count","ratio")}})
    write_json(work / "reuse.json", {"quality":quality,"evaluation":evaluations})


def player(row, color):
    sides, initiator = roles(row)
    piece = next(piece for piece, side in sides.items() if side == color)
    return {
        "color":color, "player":row[color], "piece":piece,
        "elo":int(row[f"{color}_elo"]),
        "fide_id":row[f"{color}_fide_id"],
        "role":"initiator" if piece == initiator else "recapturer",
        "outcome":outcome_for(row["result"],color),
    }


def played_row(board, move, quality):
    details = {m["uci"]:m for m in quality["moves"]}
    legal = {move.uci() for move in board.legal_moves}
    if legal != details.keys() or quality["legal_count"] != len(legal):
        raise ValueError("Gerçek devam MultiPV kapsamı eksik.")
    chosen, best = details[move.uci()], details[quality["best_uci"]]
    return {
        "played_uci": move.uci(), "played_san": board.san(move),
        **{f"{key}_{field}": item.get(field) for key,item in (("played",chosen),("best",best)) for field in ("uci","san","cp","mate","mate_result")},
        "cp_loss":chosen["cp_loss"],"legal_count":len(legal),
        **{f"{key}_{t}":quality[f"{key}_{t}"] for t in (25,50,100) for key in ("count","ratio")},
        **{f"played_quality_{t}":int(quality_member(chosen,best,t)) for t in (25,50,100)},
    }


async def worker(ids, results, work, stockfish):
    tasks = json.loads((work / "tasks.json").read_text())
    reuse = json.loads((work / "reuse.json").read_text())
    transport, engine = await asyncio.wait_for(chess.engine.popen_uci(str(stockfish)), timeout=12)
    try:
        if engine.id.get("name") != "Stockfish 19":
            raise ValueError(engine.id)
        await engine.configure({"Threads":1,"Hash":512})
        for pid in ids:
            task = tasks[str(pid)]
            source = task["source"]
            end_path = work / "checkpoints" / f"{pid:03d}" / "done.json"
            if end_path.exists():
                continue
            directory = end_path.parent
            for ply, board, move in states(task):
                fen = board.fen()
                color = "white" if board.turn else "black"
                played_plies = ply - 1
                outcome = board.outcome(claim_draw=False)
                termination = outcome.termination.name.lower() if outcome else None
                if played_plies in (4, 10, 20):
                    path = directory / f"end_{played_plies//2:02d}.json"
                    if not path.exists():
                        cached = reuse["evaluation"].get(fen)
                        info = await evaluate(engine, normalize(board), 22) if cached is None else None
                        write_json(path, {"fen":fen,"terminal":bool(outcome),"termination":termination,"reused":cached is not None,
                                          **(cached if info is None else {key:getattr(info,key) for key in ("white_cp","white_mate","mate_winner")})})
                path = directory / f"move_{ply:02d}.json"
                if path.exists():
                    continue
                base = {
                    "pilot_id":pid,"match_id":source["match_id"],"event":source["event"],
                    "ply_from_exchange":ply,"player_move_number":(ply+1)//2,
                    "fen":fen,"terminal":bool(outcome),"termination":termination,
                    **player(source,color),
                }
                if move:
                    cached = reuse["quality"].get(fen)
                    quality = cached if cached is not None else await analyze_root_quality(engine, normalize(board), 12)
                    write_json(path, base | {"record_type":"move","reused":cached is not None,**played_row(board,move,quality)})
                elif task["remaining_plies"] <= 20:
                    write_json(path, base | {"record_type":"pgn_end","missing_plies":max(0,20-played_plies),
                                             "legal_count":board.legal_moves.count(),"pgn_result":source["result"]})
            write_json(end_path, {"pilot_id":pid,"observed_plies":len(task["future"])})
            print(f"#{pid:03d} | {len(task['future'])} ply",flush=True)
        await asyncio.wait_for(engine.quit(),timeout=10)
    finally:
        transport.close()


def run(args):
    results, work = args.results, args.work
    if args.ids:
        ids = list(map(int,args.ids.split(",")))
        asyncio.run(worker(ids,results,work,args.stockfish))
        return
    if not (results / "draw_comparison.csv").exists() or not (results / "draw_landmark_analysis.csv").exists():
        raise ValueError("Önce motorsuz analiz tamamlanmalıdır.")
    config = {"engine":digest(args.stockfish),"tasks":digest(work/"tasks.json"),
              "protocol":digest(results/"continuation_protocol.md"),"bilateral":digest(results/"pilot_100_bilateral_branches.csv"),
              "pilot":digest(results/"pilot_100.csv"),"quality_depth":12,"base_depth":22,"threads":1,"hash":512}
    if config["engine"] != ENGINE_SHA:
        raise ValueError("Uygun olmayan Stockfish yürütülebilir dosyası.")
    path = work/"config.json"
    if path.exists() and json.loads(path.read_text()) != config:
        raise ValueError("Kontrol noktası farklı ayarlarla oluşturuldu.")
    if not path.exists():
        write_json(path,config)
    if not (work/"reuse.json").exists():
        prepared_reuse(json.loads((work/"tasks.json").read_text()),results,work)
    if args.action == "full" and not (work/"gate_timing.json").exists():
        raise ValueError("Önce 10 takaslık motor denemesini tamamlayın.")
    selected = list(GATE if args.action == "gate" else range(1,101))
    timing = work/f"{args.action}_timing.json"
    missing = [pid for pid in selected if not (work/"checkpoints"/f"{pid:03d}"/"done.json").exists()]
    if not missing and timing.exists():
        print(timing.read_text(),flush=True)
        return
    start = perf_counter()
    count = min(args.workers,len(missing))
    procs = [
        subprocess.Popen([sys.executable,__file__,args.action,"--results",str(results),"--work",str(work),
                          "--stockfish",str(args.stockfish),"--ids",",".join(map(str,missing[offset::count]))])
        for offset in range(count)
    ]
    try:
        codes = [proc.wait() for proc in procs]
        if any(codes):
            raise RuntimeError(codes)
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.terminate()
                proc.wait()
    elapsed = perf_counter()-start
    status = {"seconds":elapsed,"new_exchanges":len(missing),"workers":count}
    for pattern in ("move_*.json","end_*.json"):
        records = [json.loads(p.read_text()) for pid in selected
                   for p in (work/"checkpoints"/f"{pid:03d}").glob(pattern)]
        observed = [v for v in records if v.get("record_type","move") == "move"]
        status[pattern[:3]] = {"positions":len(observed),"new_searches":sum(not v["reused"] for v in observed),
                              "reused":sum(v["reused"] for v in observed),"legal_moves":sum(v.get("legal_count",0) for v in observed)}
    write_json(timing,status)
    print(json.dumps(status,ensure_ascii=False),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("gate","full"))
    for key in ("results","work"):
        parser.add_argument("--"+key,type=Path,required=True)
    parser.add_argument("--stockfish",type=Path,default=Path("/usr/bin/stockfish"))
    parser.add_argument("--workers",type=int,default=12)
    parser.add_argument("--ids",help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.workers<1:
        parser.error("workers must be positive")
    run(args)
