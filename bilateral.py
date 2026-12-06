"""Measure legal opponent positions in the fixed TWIC pilot."""

import argparse
import asyncio
import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter

import chess
import chess.engine

from analyze_space import analyze_root_quality
from pilot import write_json
from research import positive_int

PHASES = {"A": "before", "B": "after", "C": "control"}
SOURCE_SHA = "c3aa023c3bf29f67439de15b7e5ae39e63e0963afaf48a095f823cd0732ff822"
ENGINE_SHA = "a8ccf064cfd6007607106df20459708566e4d94f6e9c1afbcfcdb50f8edc82b6"
GATE = (3, 10, 24, 27, 36, 45, 46, 48, 57, 89)
AUDIT = (3, 89)
DEPTH, THREADS, HASH = 12, 1, 512


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_pilot(directory):
    path = directory / "pilot_100.csv"
    if digest(path) != SOURCE_SHA:
        raise ValueError("Sabit pilot CSV parmak izi değişti.")
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [int(row["pilot_id"]) for row in rows] == list(range(1, 101))
    assert tuple(int(row["pilot_id"]) for row in rows if row["order_check"] == "True") == GATE
    return rows


def quality_member(move, best, threshold):
    if move["cp_loss"] is not None:
        return move["cp_loss"] <= threshold
    return move["mate_result"] is not None and (
        move["mate_result"], move["mate"]
    ) == (best["mate_result"], best["mate"])


def branch_positions(row, label, reverse=False):
    phase = PHASES[label]
    fen = row[f"{phase}_fen"]
    if not fen:
        return
    root = chess.Board(fen)
    root_color = "white" if root.turn else "black"
    if root_color != row["initiator"]:
        raise ValueError(f"{row['pilot_id']} {label}: kök sırası değişti.")
    details = {move["uci"]: move for move in json.loads(row[f"{phase}_quality_moves"])}
    legal = {move.uci(): move for move in root.legal_moves}
    if legal.keys() != details.keys() or len(legal) != int(row[f"perft_{phase}_1"]):
        raise ValueError(f"{row['pilot_id']} {label}: önceki kök kapsamı uyuşmuyor.")
    if not legal:
        return
    best = details[row[f"{phase}_quality_best_uci"]]
    for uci in sorted(legal, reverse=reverse):
        move = legal[uci]
        child = root.copy(stack=False)
        san = root.san(move)
        if san != details[uci]["san"]:
            raise ValueError(f"{row['pilot_id']} {label}: kök SAN uyuşmuyor.")
        child.push(move)
        yield child.copy(stack=False), {
            "scenario": label, "root_fen": fen, "root_uci": uci, "root_san": san,
            "root_color": root_color, "root_cp": details[uci]["cp"],
            "root_mate": details[uci]["mate"], "root_mate_result": details[uci]["mate_result"],
            "root_cp_loss": details[uci]["cp_loss"],
            "root_quality_50": quality_member(details[uci], best, 50),
            "root_best": uci == best["uci"],
            "opponent_fen": child.fen(), "opponent_color": "white" if child.turn else "black",
        }


async def analyze_branch(engine, child, metadata):
    start = perf_counter()
    outcome = child.outcome(claim_draw=False)
    quality = await analyze_root_quality(engine, child, DEPTH)
    return metadata | {
        "terminal": outcome is not None,
        "termination": outcome.termination.name.lower() if outcome is not None else None,
        "no_legal_reply": not quality["legal_count"],
        "seconds": perf_counter() - start,
    } | quality


def configuration(results, command):
    if digest(command) != ENGINE_SHA:
        raise ValueError("Motor dosyası önceki pilotla aynı değil.")
    return {
        "source": digest(results / "pilot_100.csv"), "engine": ENGINE_SHA,
        "protocol": digest(results / "pilot_bilateral_protocol.md"),
        "depth": DEPTH, "threads": THREADS, "hash": HASH, "schema": 1,
    }


async def worker(rows, checkpoint, command, reverse):
    transport, engine = await asyncio.wait_for(chess.engine.popen_uci(str(command)), timeout=10)
    try:
        if engine.id.get("name") != "Stockfish 19":
            raise ValueError(engine.id)
        await engine.configure({"Threads": THREADS, "Hash": HASH})
        for row in rows:
            pid = int(row["pilot_id"])
            directory = checkpoint / f"{pid:03d}"
            if (directory / "done.json").exists():
                continue
            started = perf_counter()
            count = 0
            for label in ("CBA" if reverse else "ABC"):
                for child, metadata in branch_positions(row, label, reverse):
                    path = directory / f"{label}_{metadata['root_uci']}.json"
                    if not path.exists():
                        try:
                            result = await analyze_branch(engine, child, metadata)
                        except Exception as err:
                            raise RuntimeError(f"{pid} {label} {metadata['root_uci']} {child.fen()}") from err
                        write_json(path, result)
                    count += 1
            write_json(directory / "done.json", {"pilot_id": pid, "branches": count})
            print(f"{checkpoint.name} #{pid:03d} | {count} dal | {perf_counter()-started:.2f} sn", flush=True)
        await asyncio.wait_for(engine.quit(), timeout=10)
    finally:
        transport.close()


def read_exchange(checkpoint, pid):
    directory = checkpoint / f"{pid:03d}"
    done = json.loads((directory / "done.json").read_text())
    branches = [json.loads(path.read_text()) for path in sorted(directory.glob("[ABC]_*.json"))]
    if len(branches) != done["branches"]:
        raise ValueError(f"#{pid} kontrol noktası eksik.")
    return branches


def run(args):
    rows = load_pilot(args.results)
    ids = GATE if args.action == "gate" else AUDIT if args.action == "audit" else range(1, 101)
    reverse = args.action == "audit"
    checkpoint = args.work / ("reverse" if reverse else "forward")
    config = configuration(args.results, args.stockfish)
    cfg = checkpoint / "configuration.json"
    if cfg.exists() and json.loads(cfg.read_text()) != config:
        raise ValueError("Kontrol noktası farklı bir ölçüm protokolüne ait.")
    if not cfg.exists():
        write_json(cfg, config)

    if args.action == "full" and not (args.work / "gate_passed.json").is_file():
        raise ValueError("Tam koşudan önce ön doğrulama geçmelidir.")
    chosen = [row for row in rows if int(row["pilot_id"]) in ids]
    if args.shard is not None:
        index, total = args.shard
        asyncio.run(worker(chosen[index::total], checkpoint, args.stockfish, reverse))
        return
    missing = [row for row in chosen if not (checkpoint / f"{int(row['pilot_id']):03d}/done.json").exists()]
    timing_path = args.work / f"{args.action}_timing.json"
    if not missing and timing_path.exists():
        print(timing_path.read_text(), flush=True)
        return
    started = perf_counter()
    count = min(args.workers, len(chosen))
    children = []
    try:
        for index in range(count):
            if any(row in missing for row in chosen[index::count]):
                children.append(subprocess.Popen([
                    sys.executable, __file__, args.action, "--results", str(args.results),
                    "--work", str(args.work), "--stockfish", str(args.stockfish),
                    "--shard", str(index), str(count),
                ]))
        codes = [process.wait() for process in children]
        if any(codes):
            raise RuntimeError(f"Ölçüm işçisi durdu: {codes}")
    finally:
        for process in children:
            if process.poll() is None:
                process.terminate()
                process.wait()
    elapsed = perf_counter() - started
    branches = [item for row in chosen for item in read_exchange(checkpoint, int(row["pilot_id"]))]
    status = {
        "seconds": elapsed, "completed": len(chosen), "new_exchanges": len(missing),
        "workers": count, "positions": len(branches), "replies": sum(item["legal_count"] for item in branches),
        "searched_positions": sum(not item["no_legal_reply"] for item in branches),
        "terminal": sum(item["terminal"] for item in branches),
        "no_legal_reply": sum(item["no_legal_reply"] for item in branches),
    }
    write_json(timing_path, status)
    print(json.dumps(status, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("gate", "audit", "full"))
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--stockfish", type=Path, default=Path("/usr/bin/stockfish"))
    parser.add_argument("--workers", type=positive_int, default=12)
    parser.add_argument("--shard", nargs=2, type=int, help=argparse.SUPPRESS)
    run(parser.parse_args())
