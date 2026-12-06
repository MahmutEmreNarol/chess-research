import unittest
from pathlib import Path
from unittest.mock import AsyncMock

import chess
import chess.engine

from bilateral import analyze_branch, branch_positions, load_pilot, quality_member
from bilateral_export import audit_branch
from bilateral_metrics import (
    CATEGORIES, bishop_eval, category, change, correlation, measure_exchange,
    opponent_distribution, roles, rho,
)
from test_paired_analysis import AnalysisMessages


class BilateralMetricsTests(unittest.TestCase):
    def test_roles_independent_of_color_and_initiator(self):
        for bishop in ("white", "black"):
            knight = "black" if bishop == "white" else "white"
            for initiator in ("white", "black"):
                self.assertEqual(
                    roles({"bishop_side": bishop, "knight_side": knight, "initiator": initiator}),
                    ({"bishop": bishop, "knight": knight}, "bishop" if initiator == bishop else "knight"),
                )

    def test_percent_and_all_nine_categories(self):
        self.assertEqual(change(0, 3), (3, None))
        self.assertEqual(change(None, 3), (None, None))
        self.assertEqual(change(4, 2), (-2, -50))
        self.assertEqual({category(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)}, set(CATEGORIES))
        self.assertEqual(category(0.123, -0.789), "bishop_up__knight_down")
        self.assertIsNone(category(None, 0))

    def test_perspective_including_mate_zero(self):
        self.assertEqual(bishop_eval("35", "", "", "white"), (35, None, None))
        self.assertEqual(bishop_eval("35", "", "", "black"), (-35, None, None))
        self.assertEqual(bishop_eval("", "0", "white", "black"), (None, 0, "loss"))

    def test_ratios_exclude_no_reply_and_use_equal_branch_weight(self):
        def fake(legal, quality):
            return {
                "legal_count": legal, "terminal": not legal, "no_legal_reply": not legal,
                **{f"count_{n}": quality for n in (25, 50, 100)},
            }
        stats = opponent_distribution([fake(1, 1), fake(4, 1), fake(0, 0)])
        self.assertEqual(stats["legal_count_mean"], 5 / 3)
        self.assertEqual(stats["count_50_mean"], 2 / 3)
        self.assertEqual(stats["ratio_50_mean"], 0.625)
        self.assertEqual(stats["count_50_n"], 3)
        self.assertEqual(stats["ratio_50_n"], 2)
        self.assertEqual(stats["no_legal_reply"], 1)

    def test_asymmetry_sign_and_missing_c_on_frozen_exchange(self):
        rows = load_pilot(Path(__file__).resolve().parents[1] / "results")

        def measure(row):
            branches = []
            for label in "ABC":
                for child, meta in branch_positions(row, label):
                    legal = child.legal_moves.count()
                    branches.append(meta | {
                        "legal_count": legal, "terminal": not legal, "no_legal_reply": not legal,
                        **{f"count_{n}": int(bool(legal)) for n in (25, 50, 100)},
                    })
            return measure_exchange(row, branches)

        self.assertGreater(measure(rows[2])["AB_legal_near_asymmetry"], 0)
        self.assertLess(measure(rows[23])["AB_legal_near_asymmetry"], 0)
        row = rows[80]
        result = measure(row)
        self.assertEqual(result["AB_knight_legal_near_pct"], -100)
        self.assertIsNone(result["AB_legal_near_asymmetry"])
        self.assertIsNone(result["AC_legal_near_asymmetry"])
        self.assertIsNone(result["CB_bishop_all_ratio_50_pct"])
        self.assertEqual([result[f"perft_before_{i}"] for i in range(1, 5)], [row[f"perft_before_{i}"] for i in range(1, 5)])

    def test_bootstrap_uses_clusters_and_ignores_incomplete_pairs(self):
        data = [
            {"match_id": "a", "x": 0, "y": 0}, {"match_id": "a", "x": 1, "y": 1},
            {"match_id": "b", "x": 2, "y": 2}, {"match_id": "c", "x": 3, "y": 3},
            {"match_id": "d", "x": None, "y": 4},
        ]
        result = correlation(data, "x", "y", match_weighted=True, repeats=30)
        self.assertAlmostEqual(result["rho"], 1)
        self.assertEqual((result["n"], result["matches"]), (4, 3))
        self.assertGreater(result["bootstrap_valid"], 0)
        self.assertIsNone(rho([1, 1], [0, 1]))


class BilateralBranchTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_push_and_complete_multipv_from_both_perspectives(self):
        rows = load_pilot(Path(__file__).resolve().parents[1] / "results")
        for color in ("white", "black"):
            row = next(r for r in rows if r["initiator"] == color)
            board = chess.Board(row["before_fen"])
            for child, meta in list(branch_positions(row, "A"))[:1]:
                board.push_uci(meta["root_uci"])
                self.assertEqual(child.fen(), board.fen())
                self.assertNotEqual(meta["root_color"], meta["opponent_color"])
                self.assertFalse(child.move_stack)
                engine = AsyncMock()
                engine.analysis.return_value = AnalysisMessages([
                    {"multipv": i, "depth": 12, "pv": [move],
                     "score": chess.engine.PovScore(chess.engine.Cp(i * 25), not child.turn)}
                    for i, move in enumerate(child.legal_moves, 1)
                ])
                result = await analyze_branch(engine, child, meta)
                audit_branch(child, result)
                self.assertEqual(engine.analysis.await_args.kwargs["multipv"], child.legal_moves.count())
                self.assertEqual(max(m["cp"] for m in result["moves"]), -25)
                self.assertEqual([result[f"count_{threshold}"] for threshold in (25, 50, 100)], [2, 3, 5])

    async def test_terminal_mate_contributes_zero_and_no_ratio(self):
        board = chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
        engine = AsyncMock()
        branch = await analyze_branch(engine, board, {})
        self.assertTrue(branch["terminal"])
        self.assertTrue(branch["no_legal_reply"])
        self.assertEqual(branch["termination"], "checkmate")
        self.assertEqual(branch["count_50"], 0)
        self.assertIsNone(branch["ratio_50"])
        engine.analysis.assert_not_awaited()

    def test_quality_root_membership_exact_mate(self):
        best = {"cp_loss": None, "mate": 2, "mate_result": "win"}
        self.assertTrue(quality_member(best, best, 50))
        self.assertFalse(quality_member(best | {"mate": 3}, best, 50))
        self.assertFalse(quality_member(best | {"mate_result": None}, best, 100))
