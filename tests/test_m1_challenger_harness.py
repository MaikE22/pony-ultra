"""
Empirical Challenger Verification Script for Milestone 1 (M1).
Adversarially challenges:
1. Canonical Benchmark Generator (generate_canonical_benchmark_offers)
2. Hierarchical Causal Support Resolution (resolve_market_graph_support)
3. Integration with K2 Selector and Invariants I6
"""
import math
import os
import statistics
import sys
import unittest
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pony_engine.catalog_40 import (
    CANONICAL_40_MARKETS,
    CATALOG_BY_ID,
    canonical_selection_key,
    generate_canonical_benchmark_offers,
)
from pony_engine.hypergraph_db import PonyHypergraphDB, resolve_market_graph_support
from pony_engine.selector_k import evaluate_universal_eligibility
from pony_engine.simulator_ft90 import (
    TeamParams,
    evaluate_offer_on_simulations,
    simulate_fixture_ft90,
)


class TestBenchmarkGeneratorEmpiricalChallenges(unittest.TestCase):
    """Adversarial stress-testing of generate_canonical_benchmark_offers."""

    def setUp(self) -> None:
        self.home = TeamParams(name="Home Team", expected_goals=1.60, expected_shots=13.5, expected_fouls=12.0)
        self.away = TeamParams(name="Away Team", expected_goals=1.10, expected_shots=9.5, expected_fouls=14.0)
        self.sim = simulate_fixture_ft90(self.home, self.away, n_sims=300, seed=42)

    def test_full_40_category_generation_and_metadata(self) -> None:
        """Verify that when all 40 categories are missing, all 40 are generated with valid metadata."""
        all_cids = [m.category_id for m in CANONICAL_40_MARKETS]
        benchmarks = generate_canonical_benchmark_offers(self.sim["records"], all_cids)

        generated_cids = {b["category_id"] for b in benchmarks}
        self.assertEqual(len(generated_cids), 40, f"Expected 40 categories, got {len(generated_cids)}")
        for cid in all_cids:
            self.assertIn(cid, generated_cids, f"Category {cid} missing from generated benchmarks")

        for b in benchmarks:
            cid = b["category_id"]
            spec = CATALOG_BY_ID[cid]
            self.assertTrue(b.get("is_synthetic_benchmark"))
            self.assertEqual(b.get("odds_decimal"), 1.85)
            self.assertEqual(b.get("offer_status"), "AVAILABLE")
            self.assertEqual(b.get("access_status"), "EXPANDED")
            self.assertEqual(b.get("model_status"), "MODEL_READY")
            self.assertTrue(b.get("authentic_offer"))
            self.assertEqual(b.get("period"), "FT_90")
            self.assertEqual(b.get("canonical_family"), spec.family)
            self.assertEqual(b.get("settlement_rule_id"), spec.settlement_rule_id)
            self.assertEqual(b.get("tactical_support_score"), 0.70)

            if cid in ("01", "02", "03", "04"):
                self.assertIsNone(b.get("line"), f"Discrete category {cid} should have None line")
            elif cid == "06":
                line = b.get("line")
                self.assertIsNotNone(line)
                self.assertIn(abs(line), (0.5, 1.5, 2.5), f"Unexpected AH line {line}")
            else:
                line = b.get("line")
                self.assertIsNotNone(line, f"Category {cid} missing line")
                self.assertEqual(line % 0.5, 0.0, f"Line {line} for {cid} is not a half-integer step")
                self.assertGreaterEqual(line, 0.5, f"Line {line} for {cid} is less than 0.5 floor")

    def test_zero_volume_distribution(self) -> None:
        """Verify behavior when simulation records have zero events everywhere."""
        zero_record = {
            "goals_h": 0, "goals_a": 0, "goals_total": 0, "goal_diff": 0,
            "corners_h": 0, "corners_a": 0, "corners_total": 0,
            "cards_h": 0, "cards_a": 0, "cards_total": 0,
            "shots_h": 0, "shots_a": 0, "shots_total": 0,
            "sot_h": 0, "sot_a": 0, "sot_total": 0,
            "saves_h": 0, "saves_a": 0,
            "fouls_h": 0, "fouls_a": 0, "fouls_total": 0,
            "gkicks_h": 0, "gkicks_a": 0, "gkicks_total": 0,
            "throwins_h": 0, "throwins_a": 0, "throwins_total": 0,
            "tackles_h": 0, "tackles_a": 0, "tackles_total": 0,
            "passes_h": 0, "passes_a": 0, "passes_total": 0,
            "players": {"dummy": (0, 0)},
        }
        all_cids = [m.category_id for m in CANONICAL_40_MARKETS]
        benchmarks = generate_canonical_benchmark_offers([zero_record] * 100, all_cids)

        for b in benchmarks:
            line = b.get("line")
            if line is not None and b["category_id"] != "06":
                self.assertEqual(line, 0.5, f"Expected 0.5 line on zero volume for {b['selection_key']}, got {line}")

    def test_massive_volume_distribution(self) -> None:
        """Verify behavior when simulation records have massive values (e.g. 5,000,000)."""
        massive_val = 5000000
        massive_record = {
            "goals_h": massive_val, "goals_a": massive_val, "goals_total": massive_val * 2, "goal_diff": 0,
            "corners_h": massive_val, "corners_a": massive_val, "corners_total": massive_val * 2,
            "cards_h": massive_val, "cards_a": massive_val, "cards_total": massive_val * 2,
            "shots_h": massive_val, "shots_a": massive_val, "shots_total": massive_val * 2,
            "sot_h": massive_val, "sot_a": massive_val, "sot_total": massive_val * 2,
            "saves_h": massive_val, "saves_a": massive_val,
            "fouls_h": massive_val, "fouls_a": massive_val, "fouls_total": massive_val * 2,
            "gkicks_h": massive_val, "gkicks_a": massive_val, "gkicks_total": massive_val * 2,
            "throwins_h": massive_val, "throwins_a": massive_val, "throwins_total": massive_val * 2,
            "tackles_h": massive_val, "tackles_a": massive_val, "tackles_total": massive_val * 2,
            "passes_h": massive_val, "passes_a": massive_val, "passes_total": massive_val * 2,
            "players": {"star": (massive_val, massive_val)},
        }
        all_cids = [m.category_id for m in CANONICAL_40_MARKETS]
        benchmarks = generate_canonical_benchmark_offers([massive_record] * 10, all_cids)
        self.assertGreater(len(benchmarks), 50)
        for b in benchmarks:
            line = b.get("line")
            if line is not None and b["category_id"] not in ("01", "02", "03", "04", "06"):
                self.assertEqual(line % 0.5, 0.0)
                self.assertGreaterEqual(line, massive_val)

    def test_heavy_tail_skewed_distribution(self) -> None:
        """Verify median calculation is robust against severe positive skew (extreme outliers)."""
        normal_records = [{"passes_total": 400.0} for _ in range(99)]
        outlier_record = [{"passes_total": 100000.0}]
        records = normal_records + outlier_record
        benchmarks = generate_canonical_benchmark_offers(records, ["40"])
        self.assertEqual(len(benchmarks), 2)
        self.assertEqual(benchmarks[0]["line"], 400.5)

    def test_empty_and_degenerate_inputs(self) -> None:
        """Verify graceful degradation on empty, None, and invalid records or category IDs."""
        self.assertEqual(generate_canonical_benchmark_offers(self.sim["records"], []), [])
        self.assertEqual(generate_canonical_benchmark_offers(self.sim["records"], None), [])
        self.assertEqual(generate_canonical_benchmark_offers([], ["05", "26"]), [])
        self.assertEqual(generate_canonical_benchmark_offers(self.sim["records"], ["99", -5, "non_existent_key", None]), [])

    def test_adversarial_nan_none_inf_distribution_vulnerability(self) -> None:
        """
        Adversarial challenge: Test defensive filtering against NaN, None, and Inf values.
        Verifies that corrupted simulation inputs degrade safely instead of throwing exceptions.
        """
        # 1. NaN records are filtered and degrade safely without throwing
        bench_nan = generate_canonical_benchmark_offers([{"goals_total": float("nan")}], ["05"])
        self.assertEqual(bench_nan, [])

        # 2. None records are filtered and degrade safely without throwing
        bench_none = generate_canonical_benchmark_offers([{"goals_total": None}], ["05"])
        self.assertEqual(bench_none, [])

        # 3. Inf records are filtered and degrade safely without throwing
        bench_inf = generate_canonical_benchmark_offers([{"goals_total": float("inf")}], ["05"])
        self.assertEqual(bench_inf, [])

        # 4. Mixed corrupted and valid records filter only finite floats
        mixed = [{"goals_total": float("nan")}, {"goals_total": 2.0}, {"goals_total": None}, {"goals_total": 3.0}]
        bench_mixed = generate_canonical_benchmark_offers(mixed, ["05"])
        self.assertEqual(len(bench_mixed), 2)
        self.assertEqual(bench_mixed[0]["line"], 2.5)


class TestHierarchicalSupportResolutionChallenges(unittest.TestCase):
    """Adversarial stress-testing of resolve_market_graph_support."""

    def test_empty_none_and_malformed_graph_maps(self) -> None:
        """Verify that empty, None, or malformed graph maps safely return None without throwing."""
        self.assertIsNone(resolve_market_graph_support("sel", "01", "match", "1", "outcome", {}))
        self.assertIsNone(resolve_market_graph_support("sel", "01", "match", "1", "outcome", None))
        self.assertIsNone(resolve_market_graph_support("sel", "01", "match", "1", "outcome", "not_a_dict"))
        self.assertIsNone(resolve_market_graph_support("sel", "01", "match", "1", "outcome", []))

    def test_malformed_entries_inside_graph_map(self) -> None:
        """Verify handling of entries that are None, not dicts, have n_edges=0, or negative n_edges."""
        malformed_map = {
            "cat_05": None,
            "cat_07": "invalid_string_val",
            "cat_08": {"n_edges": 0, "graph_support": 0.80},
            "cat_09": {"n_edges": -1, "graph_support": 0.80},
            "cat_11": {"n_edges": 2},
        }

        self.assertIsNone(resolve_market_graph_support("mkt_05_total_over_2_5", "05", "total", "over", "goals", malformed_map))
        self.assertIsNone(resolve_market_graph_support("mkt_07_total_over_9_5", "07", "total", "over", "corners", malformed_map))
        self.assertIsNone(resolve_market_graph_support("mkt_08_home_over_4_5", "08", "home", "over", "corners", malformed_map))
        self.assertIsNone(resolve_market_graph_support("mkt_09_total_over_3_5", "09", "total", "over", "cards", malformed_map))

        res_11 = resolve_market_graph_support("mkt_11_home_over_12_5", "11", "home", "over", "shots", malformed_map)
        self.assertIsNotNone(res_11)
        self.assertEqual(res_11.get("n_edges"), 2)

    def test_full_hierarchical_precedence_ladder(self) -> None:
        """
        Verify strict precedence order:
        1. sel_key
        2. mkt_{cat_id}_{target}_{direction}
        3. cat_{cat_id}_{direction}
        4. cat_{cat_id}_{target}
        5. cat_{cat_id}
        6. fam_{family}_{direction}
        7. fam_{family}
        """
        ladder_map = {
            "mkt_26_total_over_24_5": {"graph_support": 0.99, "two_hop_flow": 0.99, "n_edges": 10},
            "mkt_26_total_over": {"graph_support": 0.90, "two_hop_flow": 0.90, "n_edges": 9},
            "cat_26_over": {"graph_support": 0.80, "two_hop_flow": 0.80, "n_edges": 8},
            "cat_26_total": {"graph_support": 0.70, "two_hop_flow": 0.70, "n_edges": 7},
            "cat_26": {"graph_support": 0.60, "two_hop_flow": 0.60, "n_edges": 6},
            "fam_fouls_over": {"graph_support": 0.50, "two_hop_flow": 0.50, "n_edges": 5},
            "fam_fouls": {"graph_support": 0.40, "two_hop_flow": 0.40, "n_edges": 4},
        }

        r1 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", ladder_map)
        self.assertEqual(r1["graph_support"], 0.99)

        del ladder_map["mkt_26_total_over_24_5"]
        r2 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", ladder_map)
        self.assertEqual(r2["graph_support"], 0.90)

        del ladder_map["mkt_26_total_over"]
        r3 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", ladder_map)
        self.assertEqual(r3["graph_support"], 0.80)

        del ladder_map["cat_26_over"]
        r4 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", ladder_map)
        self.assertEqual(r4["graph_support"], 0.70)

        del ladder_map["cat_26_total"]
        r5 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", ladder_map)
        self.assertEqual(r5["graph_support"], 0.60)

        del ladder_map["cat_26"]
        r6 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", ladder_map)
        self.assertEqual(r6["graph_support"], 0.50)

        del ladder_map["fam_fouls_over"]
        r7 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", ladder_map)
        self.assertEqual(r7["graph_support"], 0.40)

        del ladder_map["fam_fouls"]
        r8 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", ladder_map)
        self.assertIsNone(r8)

    def test_no_phantom_support_leakage(self) -> None:
        """
        Verify that support does NOT leak across unrelated categories or families.
        E.g. support for cat_07 (corners) must NEVER be granted to cat_26 (fouls).
        """
        strict_map = {
            "cat_07": {"graph_support": 0.85, "n_edges": 3},
            "fam_corners": {"graph_support": 0.80, "n_edges": 2},
        }

        res_fouls = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", strict_map)
        self.assertIsNone(res_fouls, "Support leaked from corners to fouls!")

        res_corners_team = resolve_market_graph_support("mkt_08_home_over_4_5", "08", "home", "over", "corners", strict_map)
        self.assertIsNotNone(res_corners_team)
        self.assertEqual(res_corners_team["graph_support"], 0.80)

    def test_reproduce_false_orphan_omission_of_cat_target_direction(self) -> None:
        """
        VERIFICATION:
        In resolve_market_graph_support, cat_{cid}_{tgt}_{direc} (e.g. cat_08_away_under)
        is resolved cleanly from candidates.
        """
        m = {"cat_08_away_under": {"graph_support": 0.85, "two_hop_flow": 0.2, "n_edges": 2}}
        res = resolve_market_graph_support("mkt_08_away_under_4_5", "08", "away", "under", "corners", m)
        self.assertIsNotNone(res)
        self.assertEqual(res["graph_support"], 0.85)

    def test_reproduce_false_orphan_case_plus_dots_variation(self) -> None:
        """
        VERIFICATION:
        When a graph node has BOTH uppercase and dots (e.g. MKT_05_TOTAL_OVER_2.5 or CAT_08_AWAY_UNDER_4.5),
        resolve_market_graph_support resolves it cleanly via case- and delimiter-insensitive matching.
        """
        m = {"MKT_05_TOTAL_OVER_2.5": {"graph_support": 0.88, "n_edges": 1}}
        res = resolve_market_graph_support("mkt_05_total_over_2_5", "05", "total", "over", "goal_spread", m)
        self.assertIsNotNone(res)
        self.assertEqual(res["graph_support"], 0.88)


class TestSelectorIntegrationAndOddsFilter(unittest.TestCase):
    """Stress-testing selector_k evaluation and odds filtering."""

    def setUp(self) -> None:
        self.home = TeamParams(name="Home Team", expected_goals=1.60, expected_shots=13.5, expected_fouls=12.0)
        self.away = TeamParams(name="Away Team", expected_goals=1.10, expected_shots=9.5, expected_fouls=14.0)
        self.sim = simulate_fixture_ft90(self.home, self.away, n_sims=300, seed=123)

    def test_odds_below_1_22_accepted_when_informative(self) -> None:
        """Verify that offers with odds < 1.22 are accepted if not trivial."""
        for odds in (1.05, 1.10, 1.15, 1.20):
            offer = {
                "selection_key": f"mkt_25_home_over_0_5_{str(odds).replace('.', '_')}",
                "category_id": "25",
                "direction": "over",
                "line": 0.5,
                "target": "home",
                "odds_decimal": odds,
                "settlement_period": "FT_90",
                "authentic_offer": True,
            }
            sim_eval = evaluate_offer_on_simulations(offer, self.sim, self.home, self.away)
            eval_map = {offer["selection_key"]: sim_eval}
            g_sup = {"cat_25": {"graph_support": 0.85, "n_edges": 1}}

            elig, rej = evaluate_universal_eligibility(
                offers=[offer],
                evaluated_sim_map=eval_map,
                contradictions_by_node={},
                graph_support_by_node=g_sup,
            )
            self.assertEqual(len(elig), 1, f"Offer with odds {odds} was rejected: {rej}")
            self.assertFalse(elig[0]["graph_orphan"])

    def test_trivial_line_rejected_by_probability_in_match_outcome(self) -> None:
        """Verify that in 1x2, DC, DNB, lines with probability > 0.89 are rejected as trivial."""
        offer = {
            "selection_key": "mkt_02_match_1x",
            "category_id": "02",
            "direction": "1x",
            "line": None,
            "target": "match",
            "odds_decimal": 1.05,
            "settlement_period": "FT_90",
            "authentic_offer": True,
        }
        sim_eval = {
            "probability": 0.95,
            "ci_95_low": 0.92,
            "ci_95_high": 0.98,
            "tail_safety": 0.90,
            "stress_test_survival": 0.88,
        }
        eval_map = {offer["selection_key"]: sim_eval}
        elig, rej = evaluate_universal_eligibility(
            offers=[offer],
            evaluated_sim_map=eval_map,
            contradictions_by_node={},
            graph_support_by_node={},
        )
        self.assertEqual(len(elig), 0)
        self.assertTrue(any(r["reason"] == "TRIVIAL_LOW_INFORMATION_LINE" for r in rej))

    def test_reproduce_selector_keyerror_on_missing_graph_support_key(self) -> None:
        """
        VERIFICATION:
        selector_k.py safely accepts contract key `causal_support` and `flow_bridge_score`
        without KeyError, correctly mapping them to graph_causal_support and non-orphan status.
        """
        offer = {
            "selection_key": "mkt_11_home_over_12_5",
            "category_id": "11",
            "direction": "over",
            "line": 12.5,
            "target": "home",
            "odds_decimal": 1.85,
            "settlement_period": "FT_90",
            "authentic_offer": True,
        }
        eval_map = {
            offer["selection_key"]: {
                "probability": 0.5,
                "ci_95_low": 0.45,
                "ci_95_high": 0.55,
                "tail_safety": 0.7,
                "stress_test_survival": 0.7,
            }
        }
        # Graph support map conforming to PROJECT.md interface contract (causal_support, flow_bridge_score)
        g_sup = {"cat_11": {"n_edges": 2, "causal_support": 0.85, "flow_bridge_score": 0.15}}

        eligible, rejected = evaluate_universal_eligibility([offer], eval_map, {}, g_sup)
        self.assertEqual(len(eligible), 1)
        self.assertEqual(eligible[0]["graph_causal_support"], 0.85)
        self.assertEqual(eligible[0]["graph_two_hop_flow"], 0.15)
        self.assertFalse(eligible[0]["graph_orphan"])


if __name__ == "__main__":
    unittest.main()
