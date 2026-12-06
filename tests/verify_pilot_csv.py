"""Independently check the pilot CSVs and their preselected reverse-order analyses."""

import argparse
import csv
import json
import math
import re
import subprocess
from collections import Counter
from pathlib import Path

import chess


def read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def rank(score):
    if score["mate_result"] == "win":
        return 2, -abs(score["mate"])
    if score["mate_result"] == "loss":
        return 0, abs(score["mate"])
    assert score["mate_result"] is None and score["cp"] is not None
    return 1, score["cp"]


def board_moves(row, prefix, first_san, first_uci, reply_san, reply_uci):
    board = chess.Board(row["before_fen"])
    moves = []
    for san, uci in ((first_san, first_uci), (reply_san, reply_uci)):
        if not row[uci]:
            break
        move = board.parse_uci(row[uci])
        assert board.san(move) == row[san]
        pair = {board.piece_type_at(move.from_square), board.piece_type_at(move.to_square)}
        moves.append((move, pair == {chess.BISHOP, chess.KNIGHT}))
        board.push(move)
        if len(moves) == 1 and prefix == "control":
            assert board.fen() == row["control_intermediate_fen"]
    return board, moves


def check_phase(row, phase):
    board = chess.Board(row[f"{phase}_fen"])
    prefix = f"{phase}_quality_"
    roots = json.loads(row[prefix + "moves"])
    legal = {move.uci(): board.san(move) for move in board.legal_moves}
    assert len(roots) == len(legal) == int(row[prefix + "legal_count"])
    assert {move["uci"]: move["san"] for move in roots} == legal
    assert int(row[f"perft_{phase}_1"]) == len(legal)
    if roots:
        assert row[prefix + "reached_depth"] == "12"
        best = max(sorted(roots, key=lambda item: item["uci"]), key=rank)
        assert row[prefix + "best_uci"] == best["uci"]
    else:
        assert not row[prefix + "reached_depth"] and not row[prefix + "best_uci"]

    for move in roots:
        loss = best["cp"] - move["cp"] if best["cp"] is not None and move["cp"] is not None else None
        assert move["cp_loss"] == loss
        assert loss is None or loss >= 0
    for threshold in (25, 50, 100):
        count = sum(
            move["cp_loss"] <= threshold if move["cp_loss"] is not None else rank(move) == rank(best)
            for move in roots
        )
        assert int(row[prefix + f"count_{threshold}"]) == count
        ratio = row[prefix + f"ratio_{threshold}"]
        assert float(ratio) == count / len(roots) if roots else not ratio

    reached = 1
    for ply in range(1, 5):
        sequences = int(row[f"perft_{phase}_{ply}"])
        mobility = row[f"mobility_{phase}_{ply}"]
        assert float(mobility) == sequences / reached if reached else not mobility
        turn = board.turn if ply % 2 else not board.turn
        field = "turn_control" if phase == "control" else "turn"
        assert row[f"{field}_{ply}"] == ("white" if turn else "black")
        reached = sequences
    if row[f"{phase}_best_uci"]:
        assert board.san(board.parse_uci(row[f"{phase}_best_uci"])) == row[f"{phase}_best_san"]
    return len(roots)


def verify_stockfish_perft(rows, stockfish):
    commands, expected = [], []
    for row in rows:
        for phase in ("before", "after", "control"):
            fen = row[f"{phase}_fen"]
            if not fen:
                continue
            commands.append(f"position fen {fen}")
            for depth in range(1, 5):
                commands.append(f"go perft {depth}")
                expected.append((row["pilot_id"], phase, depth, int(row[f"perft_{phase}_{depth}"])))
    result = subprocess.run(
        [str(stockfish)], input="\n".join([*commands, "quit", ""]),
        capture_output=True, text=True, check=True
    )
    counts = list(map(int, re.findall(r"^Nodes searched: (\d+)$", result.stdout, re.M)))
    for entry, actual in zip(expected, counts, strict=True):
        assert actual == entry[-1], (entry, actual)
    print(f"OK: {len(expected)} perft counts match Stockfish's independent move generator.")


def verify(results, reversed_csv):
    sample = read(results / "pilot_sample.csv")
    full = read(results / "pilot_100.csv")
    summary = read(results / "pilot_summary.csv")
    reversed_rows = read(reversed_csv)
    assert len(sample) == len(full) == len(summary) == 100
    assert len({(row["match_id"], row["ply"]) for row in sample}) == 100
    assert max(Counter(row["match_id"] for row in sample).values()) == 2
    assert sorted(Counter(row["event"] for row in sample).values()) == [20] * 5
    expected_reverse = {row["pilot_id"] for row in sample if row["order_check"] == "True"}
    assert len(expected_reverse) == len(reversed_rows) == 10
    assert {row["pilot_id"] for row in reversed_rows} == expected_reverse
    assert sorted(Counter(row["event"] for row in reversed_rows).values()) == [2] * 5

    root_total = 0
    controls = Counter()
    flags = Counter()
    for row, picked, condensed in zip(full, sample, summary, strict=True):
        label = row["pilot_id"]
        assert all(row[field] == value for field, value in picked.items()), label
        assert (row["white_title"], row["black_title"]) == ("GM", "GM")
        assert min(int(row["white_elo"]), int(row["black_elo"])) >= 2500
        assert row["result"] in {"1-0", "0-1", "1/2-1/2"}
        assert row["verified_time_control"] and row["time_control_source"].startswith("https://")
        assert row["classical_allowlisted"] == "True" and row["time_class"] not in {"rapid", "blitz"}
        assert (row["engine_name"], row["engine_threads"], row["engine_hash_mb"]) == ("Stockfish 19", "1", "512")
        assert (row["engine_search_depth"], row["quality_search_depth"], row["quality_primary_cp"]) == ("22", "12", "50")
        assert (row["max_exchanges_per_game"], row["sample_seed"], row["position_order"]) == ("2", "42", "ABC")

        played, moves = board_moves(row, "after", "first_san", "first_uci", "reply_san", "reply_uci")
        assert len(moves) == 2 and moves[0][0].to_square == moves[1][0].to_square and moves[0][1]
        assert played.fen() == row["after_fen"]
        alternate, moves = board_moves(
            row, "control", "control_first_san", "control_first_uci", "control_reply_san", "control_reply_uci"
        )
        if moves:
            assert not moves[0][1]
        if row["control_fen"]:
            assert row["control_status"] == "available"
            assert alternate.fen() == row["control_fen"] and len(moves) == 2
            assert row["control_reply_bishop_knight_capture"] == str(moves[1][1])
            root_total += check_phase(row, "control")
        else:
            assert row["control_status"] != "available"
            assert not row["control_reply_bishop_knight_capture"] and len(moves) < 2
            assert not row["perft_control_4"] and not row["control_quality_moves"]
            if row["control_status"] == "no_non_exchange_move":
                assert all(
                    {
                        alternate.piece_type_at(move.from_square),
                        alternate.piece_type_at(move.to_square),
                    } == {chess.BISHOP, chess.KNIGHT}
                    for move in alternate.legal_moves
                )
            if row["control_status"] == "no_legal_reply":
                assert not alternate.legal_moves
        flags[row["control_reply_bishop_knight_capture"]] += 1
        controls[row["control_status"]] += 1
        root_total += check_phase(row, "before") + check_phase(row, "after")

        for key, value in condensed.items():
            if key in row:
                assert value == row[key], (label, key)
        before = int(row["perft_before_4"])
        for kind, phase in (("real", "after"), ("control", "control")):
            after = row[f"perft_{phase}_4"]
            reported = condensed[f"perft_4_{kind}_change_pct"]
            if before and after:
                assert math.isclose(float(reported), (int(after) - before) / before * 100)
            else:
                assert not reported

    by_id = {row["pilot_id"]: row for row in full}
    for reverse in reversed_rows:
        assert reverse["position_order"] == "CBA"
        original = by_id[reverse["pilot_id"]]
        assert original.keys() == reverse.keys()
        for field, value in reverse.items():
            if field != "position_order" and not field.endswith("_seconds"):
                assert original[field] == value, (reverse["pilot_id"], field, original[field], value)
    print(f"OK: 100 exchanges; {root_total} legal roots; control status {dict(controls)}; reply flags {dict(flags)}.")
    print("OK: 10 preselected ABC/CBA comparisons match on all measurement fields.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("reversed_csv", type=Path)
    parser.add_argument("--stockfish", type=Path, help="Independently check every perft count")
    args = parser.parse_args()
    verify(args.results, args.reversed_csv)
    if args.stockfish:
        verify_stockfish_perft(read(args.results / "pilot_100.csv"), args.stockfish)
