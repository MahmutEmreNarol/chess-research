import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace

from validation_analysis import dyadic, paired_bootstrap
from validation_data import eligible_transitions
from validation_engine import match
from pilot import write_json


class ValidationTests(unittest.TestCase):
    def test_controls_cannot_overlap_either_half_move(self):
        self.assertEqual(eligible_transitions(10,[SimpleNamespace(ply=4)]), [1,2,6,7,8,9])
        self.assertEqual(eligible_transitions(5,[]),[1,2,3,4])

    def test_dyadic_tracks_shared_players_and_match_weights(self):
        rows=[{"match_id":str(i), "x":i, "y":2*i+1,"white_fide_id":str(i),
               "black_fide_id":str(i+1)} for i in range(6)]
        result=dyadic(rows,"x","y")
        self.assertEqual(result["players"],7)
        self.assertAlmostEqual(result["dyadic_ci_low"],2,places=10)
        self.assertAlmostEqual(result["dyadic_ci_high"],2,places=10)

    def test_crossed_match_bootstrap_reproducible(self):
        rows=[
            {"match_id":"a","control_match_id":"b","x":2},
            {"match_id":"a","control_match_id":"c","x":4},
            {"match_id":"b","control_match_id":"c","x":6},
        ]
        val=paired_bootstrap(rows,"x")
        self.assertAlmostEqual(val["estimate"],4.5)
        self.assertEqual((val["matches"],val["control_matches"]),(2,2))
        self.assertEqual(val,paired_bootstrap(rows,"x"))

    def test_matching_uses_baseline_calipers_and_same_event_priority(self):
        with tempfile.TemporaryDirectory() as directory:
            work=Path(directory)
            for label,cp,quality in (("T",10,3),("near",10,3),("same",100,7),("out",131,3)):
                write_json(work/"screen"/f"{label}.json",{"base":{"white_cp":cp},"quality_50":quality})
            choices=[
                {"id":"out","same_event":True,"distance":0},
                {"id":"same","same_event":True,"distance":1},
                {"id":"near","same_event":False,"distance":0},
            ]
            row={"id":"T","match_id":"m","cohort":"independent","root_color":"white","candidates":choices}
            result,=match([row],work)
            self.assertEqual(result["control_id"],"same")
            self.assertEqual(result["passing"],2)
            result,=match([row|{"candidates":choices[:1]}],work)
            self.assertEqual(result["status"],"unmatched")
