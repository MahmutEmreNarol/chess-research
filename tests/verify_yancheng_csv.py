"""Compare the baseline to the ABC and CBA YanChen pilot runs."""

import argparse
import csv
import json
from pathlib import Path

import chess


def read_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def verify(baseline: Path, abc: Path, cba: Path) -> None:
    old_rows, abc_rows, cba_rows = map(read_rows, (baseline, abc, cba))
    assert len(old_rows) == len(abc_rows) == len(cba_rows) == 4
    legal_roots = 0
    for old, new, reverse in zip(old_rows, abc_rows, cba_rows, strict=True):
        label = f"PGN game {old['game_index']}, ply {old['ply']}"
        for field, value in old.items():
            actual = new[field]
            if field == "source_pgn":
                actual, value = Path(actual).name, Path(value).name
            assert actual == value, (label, field, value, actual)

        assert new.keys() == reverse.keys()
        assert (new["position_order"], reverse["position_order"]) == ("ABC", "CBA")
        for field, value in new.items():
            if field != "position_order" and not field.endswith("_seconds"):
                assert reverse[field] == value, (label, field, value, reverse[field])

        assert new["control_status"] == "available"
        control = chess.Board(new["before_fen"])
        move = control.parse_uci(new["control_first_uci"])
        pieces = {control.piece_type_at(move.from_square), control.piece_type_at(move.to_square)}
        assert pieces != {chess.BISHOP, chess.KNIGHT}, label
        assert control.san(move) == new["control_first_san"]
        control.push(move)
        assert control.fen() == new["control_intermediate_fen"]
        reply = control.parse_uci(new["control_reply_uci"])
        assert control.san(reply) == new["control_reply_san"]
        control.push(reply)
        assert control.fen() == new["control_fen"]

        for phase in ("before", "after", "control"):
            board = chess.Board(new[f"{phase}_fen"])
            prefix = f"{phase}_quality_"
            moves = json.loads(new[prefix + "moves"])
            legal = {move.uci(): board.san(move) for move in board.legal_moves}
            assert len(legal) == len(moves) == int(new[prefix + "legal_count"])
            assert len(legal) == int(new[f"perft_{phase}_1"])
            assert legal == {move["uci"]: move["san"] for move in moves}
            assert new[prefix + "reached_depth"] == new["quality_search_depth"]
            legal_roots += len(moves)

            best = next(move for move in moves if move["uci"] == new[prefix + "best_uci"])
            for move in moves:
                expected_loss = None
                if best["cp"] is not None and move["cp"] is not None:
                    expected_loss = best["cp"] - move["cp"]
                    assert expected_loss >= 0
                assert move["cp_loss"] == expected_loss
            for threshold in (25, 50, 100):
                count = sum(
                    move["cp_loss"] <= threshold if move["cp_loss"] is not None else (
                        move["mate_result"] is not None
                        and (move["mate_result"], move["mate"]) == (best["mate_result"], best["mate"])
                    )
                    for move in moves
                )
                assert int(new[prefix + f"count_{threshold}"]) == count
                assert float(new[prefix + f"ratio_{threshold}"]) == count / len(moves)

    print(f"OK: 4 exchanges, 32 baseline perft values, 12 positions, {legal_roots} legal roots.")
    print("All prior CSV fields match. ABC and CBA agree after excluding order and wall-clock timings.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("abc", type=Path)
    parser.add_argument("cba", type=Path)
    args = parser.parse_args()
    verify(args.baseline, args.abc, args.cba)
