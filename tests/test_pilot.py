import unittest

import chess

from pilot import control_reply_flag, make_summary


class PilotOutputTests(unittest.TestCase):
    def test_control_reply_marks_both_directions_of_direct_bishop_knight_capture(self):
        examples = (
            ("8/8/8/8/4B3/1k6/1rn5/K7 w - - 0 1", "Bxc2+"),
            ("r2q1rk1/ppp1bppp/1nn5/4p2b/1PB5/2PP1N1P/P2NQPP1/R1B1R1K1 b - - 2 12", "Nxc4"),
        )
        for fen, san in examples:
            with self.subTest(san=san):
                move = chess.Board(fen).parse_san(san)
                self.assertIs(control_reply_flag({
                    "control_intermediate_fen": fen, "control_reply_uci": move.uci()
                }), True)

    def test_control_reply_distinguishes_quiet_and_missing_moves(self):
        board = chess.Board()
        self.assertIs(control_reply_flag({
            "control_intermediate_fen": board.fen(), "control_reply_uci": "e2e4"
        }), False)
        self.assertIsNone(control_reply_flag({"control_reply_uci": None}))

    def test_summary_keeps_real_and_control_perft_changes_separate(self):
        row = make_summary({"perft_before_4": 100, "perft_after_4": 90, "perft_control_4": 120})
        self.assertEqual(row["perft_4_real_change_pct"], -10)
        self.assertEqual(row["perft_4_control_change_pct"], 20)
        missing = make_summary({"perft_before_4": 100, "perft_after_4": 0})
        self.assertEqual(missing["perft_4_real_change_pct"], -100)
        self.assertIsNone(missing["perft_4_control_change_pct"])


if __name__ == "__main__":
    unittest.main()
