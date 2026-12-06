"""Validate and export measurements from the fixed bilateral pilot."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import chess

from bilateral import AUDIT, GATE, PHASES, branch_positions, load_pilot, read_exchange
from bilateral_metrics import THRESHOLDS, correlation_rows, distribution_rows, measure_exchange
from pilot import atomic_write, write_json


def ensure(condition, info):
    if not condition:
        raise ValueError(f"İki taraflı analiz denetimi: {info}")


def rank(entry):
    if entry["mate_result"] == "win":
        return 2, -abs(entry["mate"])
    if entry["mate_result"] == "loss":
        return 0, abs(entry["mate"])
    return 1, entry["cp"]


def audit_branch(board, branch):
    legal = {move.uci(): board.san(move) for move in board.legal_moves}
    details = branch["moves"]
    ensure(len(legal) == len(details) == branch["legal_count"], branch["opponent_fen"])
    ensure(legal == {entry["uci"]: entry["san"] for entry in details}, branch["opponent_fen"])
    ensure(branch["no_legal_reply"] == (not legal), branch["opponent_fen"])
    ensure(branch["terminal"] == (board.outcome(claim_draw=False) is not None), branch["opponent_fen"])
    if legal:
        best = max(sorted(details, key=lambda item: item["uci"]), key=rank)
        ensure(branch["reached_depth"] == 12 and branch["best_uci"] == best["uci"], branch["opponent_fen"])
        for entry in details:
            delta = best["cp"] - entry["cp"] if best["cp"] is not None and entry["cp"] is not None else None
            ensure(entry["cp_loss"] == delta and (delta is None or delta >= 0), entry)
    else:
        ensure(branch["reached_depth"] is None and branch["best_uci"] is None, branch)
    for threshold in THRESHOLDS:
        count = sum(
            item["cp_loss"] <= threshold if item["cp_loss"] is not None else rank(item) == rank(best)
            for item in details
        )
        ensure(branch[f"count_{threshold}"] == count, branch["opponent_fen"])
        ensure(branch[f"ratio_{threshold}"] == (count / len(legal) if legal else None), branch["opponent_fen"])


def validate(row, branches, strict=True):
    observed = {(b["scenario"], b["root_uci"]): b for b in branches}
    ensure(len(observed) == len(branches), row["pilot_id"])
    for label, phase in PHASES.items():
        count_50 = count_best = 0
        total = 0
        for child, metadata in branch_positions(row, label):
            total += 1
            branch = observed.pop((label, metadata["root_uci"]))
            ensure(all(branch[key] == value for key, value in metadata.items()), metadata)
            count_50 += branch["root_quality_50"]
            count_best += branch["root_best"]
            if strict:
                audit_branch(child, branch)
        if row[f"{phase}_fen"]:
            ensure(total == int(row[f"perft_{phase}_1"]), (row["pilot_id"], label))
            ensure(count_50 == int(row[f"{phase}_quality_count_50"]), (row["pilot_id"], label))
            ensure(count_best == bool(total), (row["pilot_id"], label))
    ensure(not observed, row["pilot_id"])
    record = measure_exchange(row, branches)
    ensure(all(record[key] == value for key, value in row.items()), row["pilot_id"])
    return record


def compare_order(work):
    branches = 0
    for pid in AUDIT:
        forward = read_exchange(work / "forward", pid)
        reverse = read_exchange(work / "reverse", pid)
        ensure(len(forward) == len(reverse), pid)
        for first, second in zip(forward, reverse, strict=True):
            ensure(
                {k: v for k, v in first.items() if k != "seconds"} == {k: v for k, v in second.items() if k != "seconds"},
                (pid, first["scenario"], first["root_uci"]),
            )
            branches += 1
    return branches


def csv_output(path, rows):
    def write(stream):
        keys = list(dict.fromkeys(key for row in rows for key in row))
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)

    atomic_write(path, write)


def export(results, work, gate=False):
    rows = load_pilot(results)
    chosen = [row for row in rows if not gate or int(row["pilot_id"]) in GATE]
    measurements, all_branches = [], []
    for row in chosen:
        branches = read_exchange(work / "forward", int(row["pilot_id"]))
        measured = validate(row, branches)
        measurements.append(measured)
        if not gate:
            for branch in branches:
                all_branches.append({
                    "pilot_id": row["pilot_id"], "match_id": row["match_id"], "event": row["event"],
                    "root_player": row[row["initiator"]], "root_piece": measured["initiator_piece"],
                    "opponent_player": row[branch["opponent_color"]],
                    "opponent_piece": measured["d2_role"], "engine_name": row["engine_name"],
                    "threads": 1, "hash_mb": 512, "quality_depth": 12,
                    **branch, "moves": json.dumps(branch["moves"], ensure_ascii=False, separators=(",", ":")),
                })
    audit = compare_order(work)
    if gate:
        timing = json.loads((work / "gate_timing.json").read_text())
        total_branches = sum(int(row[f"perft_{phase}_1"] or 0) for row in rows for phase in PHASES.values())
        estimate = timing["seconds"] * total_branches / timing["positions"]
        future = sum(int(row[f"perft_{phase}_3"] or 0) for row in rows for phase in PHASES.values())
        write_json(work / "gate_passed.json", {
            **timing, "audit_branches": audit, "projected_branches": total_branches,
            "projected_seconds": estimate, "ply4_unmeasured_branches": future,
        })
        print(f"Ön doğrulama geçti. Ters sıra {audit} dal. 100 takas tahmini {estimate/60:.1f} dakika.", flush=True)
        return
    stats = list(distribution_rows(measurements))
    correlations = list(correlation_rows(measurements))
    for suffix, content in (
        ("", measurements), ("_branches", all_branches),
        ("_summary", stats), ("_correlations", correlations),
    ):
        csv_output(results / f"pilot_100_bilateral{suffix}.csv", content)
    print(f"{len(measurements)} takas, {len(all_branches)} dal, {len(stats)} özet, {len(correlations)} korelasyon.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--gate", action="store_true")
    args = parser.parse_args()
    export(args.results, args.work, args.gate)
