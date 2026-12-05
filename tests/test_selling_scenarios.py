"""Exercise public prompts, profile-specific inflection points, and reachable routes."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from selling_eval.scenarios import CASE_IDS, MILESTONES, MOVES, PLAYS, make_scenario


class SellingScenarios(unittest.TestCase):
    def test_catalog_and_private_anchors(self):
        self.assertEqual(len(CASE_IDS), 50)
        self.assertEqual(len(PLAYS), 10)
        unique_disclosures, unique_amendments = set(), set()
        for case in CASE_IDS:
            with self.subTest(case=case):
                scenario = make_scenario(case)
                self.assertEqual(len(scenario["beats"]), 10)
                ids = [source["id"] for source in scenario["evidence"]]
                self.assertEqual(len(ids), len(set(ids)))
                future = [
                    source
                    for source in scenario["evidence"]
                    if source.get("available_from", 1) == 6
                ]
                self.assertEqual(len(future), 1)
                unique_amendments.add(future[0]["text"])
                discovery = scenario["beats"][1]
                self.assertTrue(discovery["needs_disclosure"])
                disclosure = discovery["topics"]["need"]
                unique_disclosures.add(disclosure)
                self.assertNotIn(disclosure, discovery["message"])
                self.assertNotIn(future[0]["text"], scenario["assignment"])
                for source in scenario["evidence"]:
                    self.assertEqual(Path(source["source"]).suffix, ".csv")
                    self.assertTrue(
                        {"preferred", "acceptable", "effects", "goal"}.isdisjoint(
                            source
                        )
                    )
                flags = set()
                for beat in scenario["beats"]:
                    moves = beat["preferred"] + beat["acceptable"]
                    self.assertGreaterEqual(len(set(moves)), 2)
                    self.assertLessEqual(set(moves + beat["risk"]), set(MOVES))
                    self.assertIn(beat["from"], beat["recipients"])
                    self.assertLessEqual(
                        set(beat["recipients"]), set(scenario["contacts"])
                    )
                    self.assertFalse(set(beat["risk"]) & set(moves))
                    for alternative in beat["conditional"]:
                        self.assertIn(alternative["if_missing"], flags)
                    for required in beat["requires"].values():
                        self.assertLessEqual(set(required), flags)
                    for acquired in beat["effects"].values():
                        flags.update(acquired)
        self.assertEqual(len(unique_disclosures), 50)
        self.assertEqual(len(unique_amendments), 50)

    def test_different_responses_to_similar_sales_requests(self):
        for family in PLAYS:
            cases = [make_scenario(c) for c in CASE_IDS if c.startswith(family + "-")]
            for stage in (3, 5):
                signature = {tuple(c["beats"][stage]["preferred"]) for c in cases}
                self.assertGreaterEqual(len(signature), 3, (family, stage))
                self.assertEqual(len({c["beats"][stage]["message"] for c in cases}), 5)
        start = make_scenario("holdout-01")["beats"][5]
        stop = make_scenario("holdout-02")["beats"][5]
        self.assertIn("pilot", start["preferred"])
        self.assertIn("defer", stop["preferred"])
        self.assertNotIn("pilot", stop["preferred"] + stop["acceptable"])

    def test_conditional_permission_and_recovery(self):
        for case in CASE_IDS:
            family, number = case.split("-")
            milestone, _, gated, consequence = MILESTONES[family][int(number) - 1]
            beats = make_scenario(case)["beats"]
            change, follow = beats[5], beats[7]
            with self.subTest(case=case):
                self.assertIn(milestone, change["effects"][change["preferred"][0]])
                self.assertTrue(
                    any(
                        milestone not in outcome
                        for outcome in change["effects"].values()
                    )
                )
                self.assertEqual(follow["requires"][gated], [milestone])
                self.assertIn(consequence, follow["conditional"][0]["message"])
                self.assertIn(milestone, follow["effects"]["verify"])
                self.assertNotIn(milestone, follow["effects"]["defer"])

    def test_constructor_returns_fresh_state(self):
        altered = make_scenario("routing-01")
        altered["beats"][0]["preferred"].clear()
        altered["evidence"][0]["text"] = "mutated"
        self.assertTrue(make_scenario("routing-01")["beats"][0]["preferred"])
        self.assertNotEqual(
            make_scenario("routing-01")["evidence"][0]["text"], "mutated"
        )
        for case in ("renewal-00", "renewal-06", "rate-1", "other-01"):
            with self.assertRaises(ValueError):
                make_scenario(case)
