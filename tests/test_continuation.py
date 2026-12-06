import unittest

import chess
import chess.engine

from analyze_space import root_quality_summary
from continuation_analysis import options_group, performance
from continuation_engine import played_row, player, states
from continuation_games import complete_by, role_rows
from continuation_stats import binary_comparison, cluster_mean, holm, linear
from extract_exchanges import find_exchanges
from test_research import FIRST_BEFORE, read_pgn


class ContinuationTests(unittest.TestCase):
    def test_actual_followup_preserves_legal_history_order(self):
        initial = chess.Board()
        b = initial.copy()
        for uci in ("e2e4", "e7e5"):
            b.push_uci(uci)
        task = {"start_fen": initial.fen(), "history": ["e2e4", "e7e5"],
                "future": ["g1f3", "b8c6"], "source": {"after_fen": b.fen()}}
        line = list(states(task))
        self.assertEqual([move.uci() if move else None for _, _, move in line], ["g1f3","b8c6",None])
        self.assertEqual([position.turn for _,position,_ in line], [True,False,True])
        self.assertEqual([len(position.move_stack) for _,position,_ in line], [2,3,4])

    def test_piece_color_and_action_are_independent(self):
        e, = find_exchanges(read_pgn("12... Nxc4 13. Nxc4 *", FIRST_BEFORE))
        meta = {"white":"W","black":"B","white_elo":2600,"black_elo":2700,
                "white_fide_id":"1","black_fide_id":"2","result":"0-1"}
        bishop, knight = role_rows(meta, e, 2, True)
        self.assertEqual((bishop["piece"],bishop["color"],bishop["action"],bishop["outcome"]),("bishop","white","recapturer","loss"))
        self.assertEqual((knight["piece"],knight["color"],knight["action"],knight["outcome"]),("knight","black","initiator","win"))
        self.assertEqual(player(knight,"black")["piece"],"knight")

    def test_played_score_inclusive_thresholds_and_mates(self):
        board = chess.Board()
        candidates = sorted(board.legal_moves,key=chess.Move.uci)
        scores = dict.fromkeys(candidates,chess.engine.Cp(-200))
        scores[candidates[0]] = chess.engine.Cp(80)
        scores[candidates[1]] = chess.engine.Cp(30)
        result = played_row(board,candidates[1],root_quality_summary(board,scores))
        self.assertEqual(result["cp_loss"],50)
        self.assertEqual([result[f"played_quality_{n}"] for n in (25,50,100)],[0,1,1])
        scores[candidates[0]] = chess.engine.Mate(2)
        scores[candidates[1]] = chess.engine.Mate(3)
        result = played_row(board,candidates[1],root_quality_summary(board,scores))
        self.assertIsNone(result["cp_loss"])
        self.assertEqual(result["played_quality_100"],0)

    def test_windows_censor_and_normalize_shared_fen(self):
        move = {"cp_loss":10,**{f"played_quality_{n}":1 for n in (25,50,100)},
                **{f"ratio_{n}":.2 for n in (25,50,100)}}
        endpoint = {"white_cp":42,"fen":"shared","terminal":False,"termination":None,
                    "white_mate":None,"mate_winner":None}
        result = performance([move],{"color":"black","B_player_cp":-10},None,2)
        self.assertFalse(result["complete"])
        self.assertIsNone(result["eval_change_cp"])
        self.assertEqual(result["cp_loss_total"],10)
        white = performance([move,move],{"color":"white","B_player_cp":10},endpoint,2)
        black = performance([move,move],{"color":"black","B_player_cp":-10},endpoint,2)
        self.assertEqual(white["endpoint_fen"],black["endpoint_fen"])
        self.assertEqual((white["eval_change_cp"],black["eval_change_cp"]),(32,-32))
        self.assertEqual(white["cp_loss_total"],20)
        terminal = performance([] ,{"color":"white","B_player_cp":None},None,10)
        self.assertIsNone(terminal["cp_loss_total"])

    def test_landmark_never_reads_future_exchange(self):
        self.assertIsNone(complete_by(39,[20],20))
        self.assertFalse(complete_by(120,[41,55,66,72],20))
        self.assertTrue(complete_by(120,[40],20))
        self.assertFalse(complete_by(120,[],40))
        self.assertEqual(options_group(2,-1),"bishop_up")
        self.assertEqual(options_group(0,1),"at_least_one_unchanged")

    def test_match_weight_and_bootstrap_reproducibility(self):
        data=[{"match_id":"a","v":1},{"match_id":"a","v":1},{"match_id":"b","v":0}]
        self.assertEqual(cluster_mean(data,"v")["estimate"],.5)
        self.assertEqual(cluster_mean(data,"v",False)["estimate"],2/3)
        self.assertEqual(cluster_mean(data,"v"),cluster_mean(data,"v"))
        sample=[{"match_id":str(i),"x":i, "y":2*i+1} for i in range(8)]
        self.assertAlmostEqual(linear(sample,"x","y")["estimate"],2)
        self.assertEqual(binary_comparison(1,5,2,5)["test"],"fisher_exact")
        self.assertEqual(binary_comparison(20,40,15,40)["test"],"pearson_chi_square")
        tests=[{"p":.04},{"p":.01},{"p":.03}]
        holm(tests)
        self.assertEqual([r["p_holm"] for r in tests],[.06,.03,.06])
