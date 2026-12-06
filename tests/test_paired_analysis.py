import io
import random
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import AsyncMock

import chess
import chess.engine
import chess.pgn

from analyze_space import analyze_root_quality, build_control, root_quality_summary
from extract_exchanges import GameFilters, find_exchanges, is_bishop_knight_capture
from research import FINISHED_RESULTS, StudyGameBuilder, load_classical_allowlist, sample_exchanges

from test_research import FIRST_BEFORE, read_pgn


def engine_info(board, move, score, depth=12, rank=1):
    return {
        "score": chess.engine.PovScore(score, board.turn), "pv": [move],
        "depth": depth, "multipv": rank,
    }


class AnalysisMessages:
    def __init__(self, messages):
        self.messages = messages

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    async def __aiter__(self):
        for message in self.messages:
            yield message


class ControlTests(unittest.IsolatedAsyncioTestCase):
    async def test_search_excludes_all_bishop_knight_captures_and_uses_best_reply(self):
        board = chess.Board(FIRST_BEFORE)
        first = board.parse_san("a6")
        excluded = board.parse_san("Nxc4")
        intermediate = board.copy(stack=False)
        intermediate.push(first)
        reply = intermediate.parse_san("a3")
        engine = AsyncMock()
        engine.analyse.side_effect = [
            engine_info(board, first, chess.engine.Cp(20), 22),
            engine_info(intermediate, reply, chess.engine.Cp(15), 22),
        ]

        control = await build_control(engine, board, 22)
        self.assertEqual(control.status, "available")
        self.assertEqual((control.first_san, control.reply_san), ("a6", "a3"))
        self.assertEqual((control.first_uci, control.reply_uci), (first.uci(), reply.uci()))
        self.assertEqual(control.intermediate_fen, intermediate.fen())
        intermediate.push(reply)
        self.assertEqual(control.fen, intermediate.fen())
        self.assertEqual(board.fen(), FIRST_BEFORE)

        first_call, reply_call = engine.analyse.await_args_list
        allowed = set(first_call.kwargs["root_moves"])
        self.assertIn(first, allowed)
        self.assertNotIn(excluded, allowed)
        self.assertEqual(allowed, {m for m in board.legal_moves if not is_bishop_knight_capture(board, m)})
        self.assertIsNone(reply_call.kwargs["root_moves"])
        self.assertNotEqual(first_call.kwargs["game"], reply_call.kwargs["game"])
        self.assertEqual([call.args[1].depth for call in engine.analyse.await_args_list], [22, 22])
        self.assertEqual(engine.configure.await_count, 2)
        self.assertTrue(all(call.args == ({"Clear Hash": None},) for call in engine.configure.await_args_list))

    async def test_missing_control_when_only_legal_move_is_bishop_knight_capture(self):
        board = chess.Board("8/8/8/8/4B3/1k6/1rn5/K7 w - - 0 1")
        self.assertTrue(board.is_valid())
        self.assertEqual([board.san(move) for move in board.legal_moves], ["Bxc2+"])
        engine = AsyncMock()
        control = await build_control(engine, board, 22)
        self.assertEqual(control.status, "no_non_exchange_move")
        self.assertIsNone(control.fen)
        engine.analyse.assert_not_awaited()

    async def test_missing_reply_keeps_intermediate_position(self):
        board = chess.Board("7k/8/5KQ1/8/8/8/8/8 w - - 0 1")
        move = board.parse_san("Qg7#")
        engine = AsyncMock()
        engine.analyse.return_value = engine_info(board, move, chess.engine.Mate(1), 22)
        control = await build_control(engine, board, 22)
        self.assertEqual((control.status, control.first_san), ("no_legal_reply", "Qg7#"))
        self.assertTrue(chess.Board(control.intermediate_fen).is_checkmate())
        self.assertIsNone(control.fen)
        self.assertIsNone(control.reply_uci)
        engine.analyse.assert_awaited_once()


class QualityTests(unittest.IsolatedAsyncioTestCase):
    def test_cp_thresholds_are_inclusive_and_ratios_use_all_legal_moves(self):
        board = chess.Board()
        moves = sorted(board.legal_moves, key=chess.Move.uci)
        cp = [200, 175, 174, 150, 149, 100, 99] + [0] * (len(moves) - 7)
        quality = root_quality_summary(board, dict(zip(moves, map(chess.engine.Cp, cp))))
        self.assertEqual(quality["legal_count"], 20)
        self.assertEqual([quality[f"count_{n}"] for n in (25, 50, 100)], [2, 4, 6])
        self.assertEqual([quality[f"ratio_{n}"] for n in (25, 50, 100)], [0.1, 0.2, 0.3])
        self.assertEqual([entry["cp_loss"] for entry in quality["moves"][:7]], [0, 25, 26, 50, 51, 100, 101])

    def test_mate_order_and_ties_without_cp_surrogate(self):
        board = chess.Board()
        moves = sorted(board.legal_moves, key=chess.Move.uci)
        cases = (
            ([chess.engine.Mate(2), chess.engine.Mate(3), chess.engine.Mate(2), chess.engine.Cp(1500)], 0, 2),
            ([chess.engine.Mate(-1), chess.engine.Mate(-3), chess.engine.Mate(-3), chess.engine.Mate(-2)], 1, 2),
            ([chess.engine.Mate(-2), chess.engine.Cp(-1500), chess.engine.Cp(-1540), chess.engine.Cp(-1700)], 1, 2),
        )
        for first, best_index, count_50 in cases:
            with self.subTest(scores=first):
                scores = first + [chess.engine.Mate(-1)] * (len(moves) - len(first))
                quality = root_quality_summary(board, dict(zip(moves, scores)))
                self.assertEqual(quality["best_uci"], moves[best_index].uci())
                self.assertEqual(quality["count_50"], count_50)
                self.assertIsNone(quality["moves"][0]["cp_loss"])
                self.assertEqual(quality["moves"][0]["mate_result"], "win" if scores[0] > chess.engine.Cp(0) else "loss")

    async def test_multipv_uses_root_player_perspective_and_target_depth(self):
        board = chess.Board(FIRST_BEFORE)
        moves = sorted(board.legal_moves, key=chess.Move.uci)
        messages = [{"depth": 11, "lowerbound": True}]
        for rank, move in enumerate(moves, 1):
            info = engine_info(board, move, chess.engine.Cp(20 * rank), rank=rank)
            info["score"] = chess.engine.PovScore(chess.engine.Cp(20 * rank), chess.WHITE)
            messages.append(info)
        engine = AsyncMock()
        engine.analysis.return_value = AnalysisMessages(messages)
        quality = await analyze_root_quality(engine, board, 12)
        self.assertEqual(quality["best_uci"], moves[0].uci())
        self.assertEqual(quality["moves"][0]["cp"], -20)
        self.assertEqual(quality["moves"][1]["cp_loss"], 20)
        self.assertEqual(quality["count_50"], 3)
        self.assertEqual(quality["reached_depth"], 12)
        self.assertEqual(engine.analysis.await_args.kwargs["multipv"], len(moves))
        self.assertEqual(engine.analysis.await_args.args[1].depth, 12)
        engine.configure.assert_awaited_once_with({"Clear Hash": None})

    async def test_incomplete_duplicate_and_bounded_multipv_raise(self):
        board = chess.Board()
        moves = list(board.legal_moves)
        complete = [
            engine_info(board, move, chess.engine.Cp(0), rank=rank)
            for rank, move in enumerate(moves, 1)
        ]
        for messages in (
            complete[:-1],
            complete[:-1] + [complete[-1] | {"pv": [moves[0]]}],
            complete[:-1] + [complete[-1] | {"upperbound": True}],
        ):
            with self.subTest(last=messages[-1]):
                engine = AsyncMock()
                engine.analysis.return_value = AnalysisMessages(messages)
                with self.assertRaises(chess.engine.EngineError):
                    await analyze_root_quality(engine, board, 12)

    async def test_terminal_root_has_zero_counts_and_missing_ratios(self):
        board = chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
        engine = AsyncMock()
        quality = await analyze_root_quality(engine, board, 12)
        self.assertEqual(quality["legal_count"], 0)
        self.assertEqual(quality["moves"], [])
        self.assertIsNone(quality["best_uci"])
        self.assertIsNone(quality["reached_depth"])
        for threshold in (25, 50, 100):
            self.assertEqual(quality[f"count_{threshold}"], 0)
            self.assertIsNone(quality[f"ratio_{threshold}"])
        engine.analysis.assert_not_awaited()


class SampleTests(unittest.TestCase):
    def test_completed_game_requires_valid_movetext_result(self):
        for tagged, marker, expected in (
            ("1-0", "1-0", True), ("1-0", "*", False),
            ("1-0", "", False), ("0-1", "1-0", False),
            ("*", "*", False), ("*", "1-0", False), (None, "1/2-1/2", True),
        ):
            with self.subTest(tagged=tagged, marker=marker):
                headers = f'[Result "{tagged}"]\n\n' if tagged is not None else ""
                game = chess.pgn.read_game(io.StringIO(headers + f"1. e4 {marker}"), Visitor=StudyGameBuilder)
                self.assertEqual(game.headers["Result"] in FINISHED_RESULTS, expected)

    def test_game_cap_uses_seed_and_preserves_move_order(self):
        reference, = find_exchanges(read_pgn("12... Nxc4 13. Nxc4 *", FIRST_BEFORE))
        exchanges = [replace(reference, ply=index) for index in range(1, 6)]
        expected = sample_exchanges(exchanges, 2, random.Random(42))
        self.assertEqual([exchange.ply for exchange in expected], [1, 5])
        self.assertEqual(sample_exchanges(exchanges, 2, random.Random(42)), expected)
        self.assertNotEqual(sample_exchanges(exchanges, 2, random.Random(1)), expected)
        self.assertEqual(sample_exchanges(exchanges, 5, random.Random(1)), exchanges)

    def test_classical_allowlist_uses_exact_names_and_does_not_override_fast_controls(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "classical.txt"
            path.write_text("# verified source\nTarget\nCup Blitz\n\n", encoding="utf-8")
            filters = GameFilters(classical_allowlist=load_classical_allowlist(path))
            headers = chess.pgn.Game().headers
            headers["Event"] = "Target"
            self.assertTrue(filters.matches(headers))
            headers["TimeControl"] = "900+10"
            self.assertFalse(filters.matches(headers))
            headers["TimeControl"] = "3600"
            headers["Event"] = "Target II"
            self.assertFalse(filters.matches(headers))
            headers["Event"] = "Cup Blitz"
            self.assertFalse(filters.matches(headers))
            path.write_text("# empty\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_classical_allowlist(path)


if __name__ == "__main__":
    unittest.main()
