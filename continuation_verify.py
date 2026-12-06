"""Verify frozen files, replayed moves, and independent search repeatability."""

import argparse
import asyncio
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from time import time

import chess
import chess.engine

from analyze_space import analyze_root_quality, evaluate
from bilateral import ENGINE_SHA, SOURCE_SHA, digest
from continuation_engine import played_row
from pilot import read_csv, write_json

SAMPLE_SHA = "3b46ecbd7e12d97af61b70ad91edc6719c899f30a0ccc70126099e9c9673851b"


async def rerun(paths, endpoint, stockfish):
    transport, engine = await asyncio.wait_for(chess.engine.popen_uci(str(stockfish)), timeout=10)
    try:
        await engine.configure({"Threads":1,"Hash":512})
        for row in paths:
            board=chess.Board(row["fen"])
            move=board.parse_uci(row["played_uci"])
            result=played_row(board,move,await analyze_root_quality(engine,board,12))
            assert all(row[key]==value for key,value in result.items())
        board=chess.Board(endpoint["fen"])
        computed=await evaluate(engine,board,22)
        assert (computed.white_cp,computed.white_mate,computed.mate_winner) == (
            endpoint["white_cp"],endpoint["white_mate"],endpoint["mate_winner"])
        await asyncio.wait_for(engine.quit(),timeout=10)
    finally:
        transport.close()


def verify(results,work,stockfish):
    assert digest(stockfish)==ENGINE_SHA
    assert digest(results/"pilot_100.csv")==SOURCE_SHA
    assert digest(results/"pilot_sample.csv")==SAMPLE_SHA
    games=read_csv(results/"game_exchange_counts.csv")
    assert len(games)==len({r["match_id"] for r in games})==842
    assert sum(int(r["exchanges"]) for r in games)==932
    assert any(int(r["exchanges"])>3 for r in games)
    assert sum(int(r["exchanges"])==0 for r in games)==276
    archive_source=json.loads((work/"source_checks.json").read_text())["archives"]
    expected=json.loads((work.parent/"pilot"/"collection.json").read_text())["archives"] if (work.parent/"pilot"/"collection.json").exists() else archive_source
    assert archive_source==expected
    played=read_csv(results/"actual_moves.csv")
    assert sum(r["record_type"]=="move" for r in played)==1842
    counts=Counter(r["pilot_id"] for r in played if r["record_type"]=="move")
    assert max(counts.values())==20
    windows=read_csv(results/"post_exchange_performance.csv")
    assert len(windows)==600
    groups={}
    for r in windows:
        if r["complete"]=="True":
            key=r["pilot_id"],r["horizon"]
            groups.setdefault(key,[]).append(r)
        else:
            assert not r["endpoint_fen"] and not r["eval_change_cp"]
    for group in groups.values():
        a,b=group
        assert a["endpoint_fen"]==b["endpoint_fen"]
        if a["eval_change_cp"] and b["eval_change_cp"]:
            assert float(a["eval_change_cp"]) == -float(b["eval_change_cp"])

    paths = sorted((work/"checkpoints").glob("*/move_*.json"))
    examples={}
    for p in paths:
        data=json.loads(p.read_text())
        if data["record_type"]=="move":
            examples.setdefault((data["color"],data["reused"]),data)
        if len(examples)==4:
            break
    assert len(examples)==4
    ending=json.loads(next((work/"checkpoints").glob("*/end_02.json")).read_text())
    first=list(examples.values())
    asyncio.run(rerun(first,ending,stockfish))
    asyncio.run(rerun(reversed(first),ending,stockfish))
    gate=work/"gate_timing.json"
    previous=(digest(gate), gate.stat().st_mtime_ns)
    subprocess.run([sys.executable,str(Path(__file__).with_name("continuation_engine.py")),"gate",
                    "--results",str(results),"--work",str(work),"--stockfish",str(stockfish)],
                   check=True,capture_output=True)
    assert previous==(digest(gate),gate.stat().st_mtime_ns)
    write_json(work/"repeatability.json",{"comparisons":10,"new_engine_searches":10})
    existing=work/"wall.json"
    if not existing.exists():
        protocol_time=(results/"continuation_protocol.md").stat().st_mtime
        source_time=(work/"source_checks.json").stat().st_mtime
        start=source_time
        # For the original run, its contemporaneous protocol is the recorded start.
        if os.environ.get("CONTINUATION_ORIGINAL_RUN")=="1":
            start=protocol_time
        write_json(existing,{"total_seconds":time()-start})
    print("100 devam, 600 oyuncu penceresi, 10 bağımsız yeniden arama; doğrulandı.",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("results","work"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--stockfish",type=Path,default=Path("/usr/bin/stockfish"))
    a=p.parse_args()
    verify(a.results,a.work,a.stockfish)
