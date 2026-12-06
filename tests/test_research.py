import io
from pathlib import Path
import unittest
from unittest.mock import AsyncMock

import chess
import chess.engine
import chess.pgn

from analyze_space import evaluate, mobility_by_ply, percent_change, perft_by_ply
from extract_exchanges import GameFilters, find_exchanges, time_class
from research import game_row

FIRST_BEFORE = "r2q1rk1/ppp1bppp/1nn5/4p2b/1PB5/2PP1N1P/P2NQPP1/R1B1R1K1 b - - 2 12"
FIRST_AFTER = "r2q1rk1/ppp1bppp/2n5/4p2b/1PN5/2PP1N1P/P3QPP1/R1B1R1K1 b - - 0 13"
BISHOP_START = "r2q1r1k/ppp1b1pp/1nn2p2/1B6/1P1p2b1/1QP2N2/P2N1PPP/R1B1R1K1 w - - 2 14"


def read_pgn(moves: str, fen: str | None = None) -> chess.pgn.Game:
    tags = f'[SetUp "1"]\n[FEN "{fen}"]\n\n' if fen else ""
    game = chess.pgn.read_game(io.StringIO(tags + moves))
    assert game is not None and not game.errors, game
    return game


class ExchangeTests(unittest.TestCase):
    def test_knight_initiates_first_reference_exchange(self):
        exchange, = find_exchanges(read_pgn("12... Nxc4 13. Nxc4 *", FIRST_BEFORE))
        self.assertEqual((exchange.ply, exchange.move_number), (1, 12))
        self.assertEqual((exchange.first_san, exchange.reply_san), ("Nxc4", "Nxc4"))
        self.assertEqual((exchange.first_uci, exchange.reply_uci), ("b6c4", "d2c4"))
        self.assertEqual(exchange.initiator, chess.BLACK)
        self.assertEqual(exchange.knight_side, chess.BLACK)
        self.assertEqual(exchange.bishop_side, chess.WHITE)
        self.assertEqual((exchange.before_fen, exchange.after_fen), (FIRST_BEFORE, FIRST_AFTER))

    def test_bishop_initiates_and_pawn_recaptures(self):
        exchange, = find_exchanges(read_pgn("14. Bxc6 bxc6 *", BISHOP_START))
        self.assertEqual(exchange.initiator, chess.WHITE)
        self.assertEqual(exchange.bishop_side, chess.WHITE)
        self.assertEqual(exchange.knight_side, chess.BLACK)
        self.assertEqual(exchange.reply_san, "bxc6")
        self.assertEqual(chess.Board(exchange.after_fen).turn, chess.WHITE)

    def test_requires_immediate_recapture_on_same_square(self):
        for moves in ("14. Bxc6 *", "14. Bxc6 Qd6 15. h3 bxc6 *"):
            with self.subTest(moves=moves):
                self.assertEqual(list(find_exchanges(read_pgn(moves, BISHOP_START))), [])

    def test_excludes_variations_and_other_piece_pairs(self):
        games = (
            read_pgn("14. Bxc6 Qd6 (14... bxc6) *", BISHOP_START),
            read_pgn("1. e4 d5 2. exd5 Qxd5 *"),
        )
        for game in games:
            with self.subTest(game=game):
                self.assertEqual(list(find_exchanges(game)), [])


class PerftTests(unittest.TestCase):
    def test_first_yancheng_exchange_regression(self):
        for fen, expected in (
            (FIRST_BEFORE, [36, 1252, 46732, 1733775]),
            (FIRST_AFTER, [35, 1465, 54484, 2242374]),
        ):
            with self.subTest(fen=fen):
                board = chess.Board(fen)
                self.assertEqual(perft_by_ply(board), expected)
                self.assertEqual(board.fen(), fen)
                self.assertEqual(board.move_stack, [])

    def test_initial_position_and_existing_stack(self):
        board = chess.Board()
        self.assertEqual(perft_by_ply(board), [20, 400, 8902, 197281])
        board.push_san("e4")
        fen = board.fen()
        self.assertEqual(perft_by_ply(board, 2), [20, 600])
        self.assertEqual(board.fen(), fen)
        self.assertEqual(board.move_stack, [chess.Move.from_uci("e2e4")])
        self.assertEqual(perft_by_ply(board, 0), [])
        with self.assertRaises(ValueError):
            perft_by_ply(board, -1)

    def test_mobility_uses_all_reached_nodes_including_mates(self):
        board = chess.Board("7k/8/5KQ1/8/8/8/8/8 w - - 0 1")
        counts = []
        for move in board.legal_moves:
            board.push(move)
            counts.append(board.legal_moves.count())
            board.pop()
        self.assertIn(0, counts)
        self.assertGreater(sum(counts), 0)
        self.assertEqual(perft_by_ply(board, 2), [len(counts), sum(counts)])
        self.assertEqual(mobility_by_ply(perft_by_ply(board, 2))[1], sum(counts) / len(counts))

    def test_terminal_position_and_undefined_percent_change(self):
        board = chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
        self.assertTrue(board.is_checkmate())
        self.assertEqual(perft_by_ply(board), [0, 0, 0, 0])
        self.assertEqual(mobility_by_ply(perft_by_ply(board)), [0.0, None, None, None])
        self.assertIsNone(percent_change(0, 2))
        self.assertIsNone(percent_change(2, None))
        self.assertEqual(percent_change(40, 30), -25)


class MetadataTests(unittest.TestCase):
    def test_filters_require_both_players_and_exact_event(self):
        game = chess.pgn.Game()
        game.headers.update(
            Event="Target", WhiteElo="2500", WhiteTitle="GM", BlackElo="2600", BlackTitle="GM"
        )
        filters = GameFilters(("Target", "Other"), 2500, "GM")
        self.assertTrue(filters.matches(game.headers))
        for tag, value in (
            ("BlackTitle", "IM"), ("WhiteTitle", "?"), ("WhiteElo", "2499"),
            ("BlackElo", "?"), ("BlackElo", "0"), ("Event", "Target Blitz"),
        ):
            with self.subTest(tag=tag, value=value):
                headers = game.headers.copy()
                headers[tag] = value
                self.assertFalse(filters.matches(headers))
        self.assertTrue(GameFilters().matches(chess.pgn.Game().headers))

    def test_time_control_boundaries_and_missing_metadata(self):
        cases = [
            ("Open", "600", "blitz"),
            ("Open", "600+1", "rapid"),
            ("Open", "3540+1", "classical"),
            ("Open", "40/3600:1800+30", "classical"),
            ("Open", "300+3", "blitz"),
            ("Open", "900+10", "rapid"),
            ("Open Blitz", "3600", "unknown"),
            ("Open Classical", "300+3", "blitz"),
            ("Open Classical", None, "unknown"),
            ("Open Rapid", "?", "unknown"),
            ("Open", "*180", "unknown"),
            ("Open", "40/3600", "unknown"),
        ]
        for event, control, expected in cases:
            with self.subTest(event=event, control=control):
                headers = chess.pgn.Game().headers
                headers["Event"] = event
                if control is not None:
                    headers["TimeControl"] = control
                self.assertEqual(time_class(headers), expected)
                self.assertEqual(GameFilters(time_classes=("classical",)).matches(headers), expected == "classical")

    def test_missing_values_are_not_imputed(self):
        row = game_row(chess.pgn.Game().headers, Path("sample.pgn"), 1)
        for field in ("white", "white_elo", "black_elo", "date", "time_control"):
            self.assertIsNone(row[field])
        self.assertEqual(row["time_class"], "unknown")


class EngineEvaluationTests(unittest.IsolatedAsyncioTestCase):
    async def test_black_search_is_converted_to_white_centipawns(self):
        board = chess.Board(FIRST_BEFORE)
        engine = AsyncMock()
        move = board.parse_san("Nxc4")
        engine.analyse.return_value = {
            "score": chess.engine.PovScore(chess.engine.Cp(24), chess.BLACK),
            "pv": [move],
            "depth": 22,
        }
        result = await evaluate(engine, board, 22)
        self.assertEqual(result.white_cp, -24)
        self.assertIsNone(result.white_mate)
        self.assertEqual((result.best_san, result.best_uci), ("Nxc4", "b6c4"))
        self.assertEqual(result.reached_depth, 22)
        self.assertEqual(engine.analyse.await_args.args[1].depth, 22)

    async def test_mate_zero_preserves_winner_and_empty_pv(self):
        board = chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
        engine = AsyncMock()
        engine.analyse.return_value = {
            "score": chess.engine.PovScore(chess.engine.Mate(0), chess.BLACK),
        }
        result = await evaluate(engine, board, 22)
        self.assertIsNone(result.white_cp)
        self.assertEqual((result.white_mate, result.mate_winner), (0, "white"))
        self.assertIsNone(result.best_san)
        self.assertIsNone(result.best_uci)


if __name__ == "__main__":
    unittest.main()
