import unittest
from collections import Counter

import chess

from depth_stability import build_manifest, compare, members, select


class DepthStabilityTests(unittest.TestCase):
    def test_same_count_can_hide_changed_members(self):
        result = compare({"e2e4", "d2d4"}, {"e2e4", "g1f3"})
        self.assertEqual((result["retained"], result["removed"], result["added"]), (1, 1, 1))
        self.assertAlmostEqual(result["jaccard"], 1 / 3)
        self.assertFalse(result["same_set"])
        self.assertIsNone(compare(set(), set())["jaccard"])

    def test_exact_cp_boundary_and_mate(self):
        def move(uci, loss, mate=None, result=None):
            return {"uci": uci, "cp_loss": loss, "mate": mate, "mate_result": result}

        cp = [move("e2e4", 0), move("d2d4", 50), move("g1f3", 51)]
        self.assertEqual(members({"moves": cp, "best_uci": "e2e4"}), {"e2e4", "d2d4"})
        mates = [move("e2e4", None, 2, "win"), move("d2d4", None, 2, "win"),
                 move("g1f3", None, 3, "win"), move("c2c4", None, -2, "loss")]
        self.assertEqual(members({"moves": mates, "best_uci": "e2e4"}), {"e2e4", "d2d4"})

    def test_sampling_is_order_invariant_and_stratified(self):
        rows = [{"event": str(i // 8), "pilot_id": str(i + 1)} for i in range(40)]
        chosen = select(rows)
        self.assertEqual(chosen, select(reversed(rows)))
        self.assertEqual(Counter(row["event"] for row in chosen), {str(i): 2 for i in range(5)})

    def test_manifest_preserves_missing_control_and_terminal_position(self):
        row = {
            "pilot_id": "1", "match_id": "game", "event": "event",
            "initiator": "white", "bishop_side": "white", "knight_side": "black",
            "before_fen": chess.STARTING_FEN, "perft_before_1": "20",
            "after_fen": "8/8/8/8/8/6k1/5q2/7K w - - 0 1", "perft_after_1": "0",
            "control_fen": "",
        }
        manifest = build_manifest([row])
        self.assertEqual([(job["status"], job["legal_count"]) for job in manifest],
                         [("ok", 20), ("terminal", 0), ("missing", None)])
