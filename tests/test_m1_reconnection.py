"""
Unit & Behavioral Tests for Milestone 1:
- Canonical Benchmark Generator for 40 Markets (Feature 4 / Solution 1)
- Hierarchical Causal Graph Support Resolution (Feature 5 / Solution 2)
- Preservation of 40 Canonical Market Nodes in SQLite & Graphify (Feature 7 / Solution 3)
- Elimination of Arbitrary Odds Filter < 1.22 (Feature 6 / Solution 4)
"""
import json
import math
import tempfile
import unittest
from pathlib import Path

from pony_engine.catalog_40 import (
    CANONICAL_40_MARKETS,
    CATALOG_BY_ID,
    build_default_40_inventory_status,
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


class TestMilestone1Reconnection(unittest.TestCase):
    def setUp(self) -> None:
        self.home = TeamParams(name="Home Team", expected_goals=1.60, expected_shots=13.5, expected_fouls=12.0)
        self.away = TeamParams(name="Away Team", expected_goals=1.10, expected_shots=9.5, expected_fouls=14.0)
        self.sim = simulate_fixture_ft90(self.home, self.away, n_sims=500, seed=123)

    def test_canonical_benchmark_generation_covers_unoffered_categories(self) -> None:
        """If this test fails, missing market categories cannot generate canonical benchmark lines."""
        missing = ["26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36", "37", "38", "39", "40"]
        benchmarks = generate_canonical_benchmark_offers(self.sim["records"], missing)

        self.assertGreaterEqual(len(benchmarks), len(missing) * 2)
        cids_generated = {b["category_id"] for b in benchmarks}
        for cid in missing:
            self.assertIn(cid, cids_generated)

        for b in benchmarks:
            self.assertTrue(b["is_synthetic_benchmark"])
            self.assertEqual(b["odds_decimal"], 1.85)
            self.assertEqual(b["offer_status"], "AVAILABLE")
            self.assertEqual(b["model_status"], "MODEL_READY")
            self.assertIn(b["direction"], ("over", "under", "1", "x", "2", "1x", "x2", "12", "yes", "no", "home", "away"))
            if b["line"] is not None:
                self.assertEqual(b["line"] % 0.5, 0.0, f"Line {b['line']} not on .5 step for {b['selection_key']}")
                self.assertGreaterEqual(b["line"], 0.5)

    def test_40_market_inventory_achieves_100_percent_coverage_with_benchmarks(self) -> None:
        """If this test fails, 1_market_inventory_40.json cannot guarantee 40/40 markets evaluated."""
        commercial_offers = [
            {"category_id": "01", "direction": "1", "target": "match", "odds_decimal": 1.75, "offer_status": "AVAILABLE"},
            {"category_id": "05", "direction": "over", "line": 2.5, "target": "match", "odds_decimal": 1.95, "offer_status": "AVAILABLE"},
            {"category_id": "07", "direction": "over", "line": 9.5, "target": "match", "odds_decimal": 1.85, "offer_status": "AVAILABLE"},
        ]
        offered_cats = {o["category_id"] for o in commercial_offers}
        missing_cats = [m.category_id for m in CANONICAL_40_MARKETS if m.category_id not in offered_cats]

        benchmarks = generate_canonical_benchmark_offers(self.sim["records"], missing_cats)
        all_offers = commercial_offers + benchmarks

        inv = build_default_40_inventory_status(all_offers)
        self.assertEqual(len(inv), 40)
        lines_count_zero = [r["category_id"] for r in inv if r["lines_count"] == 0]
        self.assertEqual(lines_count_zero, [], f"Categories with 0 lines: {lines_count_zero}")

        for r in inv:
            self.assertEqual(r["offer_status"], "AVAILABLE")
            self.assertEqual(r["model_status"], "MODEL_READY")
            self.assertGreaterEqual(r["lines_count"], 1)

    def test_hierarchical_causal_support_resolution(self) -> None:
        """If this test fails, offers cannot inherit causal support from parent categories or families."""
        graph_map = {
            "cat_26": {"graph_support": 0.84, "two_hop_flow": 0.30, "n_edges": 2},
            "fam_throw_ins": {"graph_support": 0.76, "two_hop_flow": 0.15, "n_edges": 1},
            "mkt_08_away_under": {"graph_support": 0.88, "two_hop_flow": 0.40, "n_edges": 3},
        }

        # 1. Exact match on sub-key
        res_08 = resolve_market_graph_support("mkt_08_away_under_4_5", "08", "away", "under", "corners", graph_map)
        self.assertIsNotNone(res_08)
        self.assertEqual(res_08["graph_support"], 0.88)

        # 2. Inherits from category node cat_26
        res_26 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", graph_map)
        self.assertIsNotNone(res_26)
        self.assertEqual(res_26["graph_support"], 0.84)

        # 3. Inherits from family node fam_throw_ins
        res_32 = resolve_market_graph_support("mkt_32_home_over_18_5", "32", "home", "over", "throw_ins", graph_map)
        self.assertIsNotNone(res_32)
        self.assertEqual(res_32["graph_support"], 0.76)

        # 4. Unknown market returns None
        res_none = resolve_market_graph_support("mkt_99_unknown", "99", "match", "over", "unknown", graph_map)
        self.assertIsNone(res_none)

    def test_elimination_of_arbitrary_odds_rejection(self) -> None:
        """If this test fails, legitimate offers with low odds are rejected instead of using odds for identification."""
        low_odds_offer = {
            "selection_key": "mkt_11_shots_home_over_8_5",
            "category_id": "11",
            "direction": "over",
            "line": 8.5,
            "target": "home",
            "odds_decimal": 1.15,
            "settlement_period": "FT_90",
            "authentic_offer": True,
        }
        sim_eval = evaluate_offer_on_simulations(low_odds_offer, self.sim, self.home, self.away)
        eval_map = {low_odds_offer["selection_key"]: sim_eval}

        g_sup = {
            "cat_11": {"graph_support": 0.85, "two_hop_flow": 0.25, "n_edges": 1},
        }

        elig, rej = evaluate_universal_eligibility(
            offers=[low_odds_offer],
            evaluated_sim_map=eval_map,
            contradictions_by_node={},
            graph_support_by_node=g_sup,
        )

        # Low odds (1.15) should NOT be rejected by TRIVIAL_LOW_INFORMATION_LINE
        self.assertFalse(
            any(r["selection_key"] == low_odds_offer["selection_key"] and r["reason"] == "TRIVIAL_LOW_INFORMATION_LINE" for r in rej),
            "Offer with odds < 1.22 was rejected as trivial despite Rule 3",
        )
        self.assertEqual(len(elig), 1)
        self.assertFalse(elig[0]["graph_orphan"])

    def test_canonical_market_nodes_retained_in_sqlite_and_graphify(self) -> None:
        """If this test fails, the 40 canonical market nodes are pruned as orphans from SQLite or Graphify."""
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "test_db.sqlite"
            db = PonyHypergraphDB(db_path=db_path)

            nodes = [
                {"node_id": "CONTEXT_REFEREE_TEST", "node_type": "context", "label": "Arbitro Principal"},
            ]
            edges = [
                {"source": "CONTEXT_REFEREE_TEST", "target": "cat_09", "relation": "enabled", "weight": 0.90},
            ]

            load_res = db.load_graph_bundle("fixture_test", "run_test", nodes, edges)
            self.assertGreaterEqual(load_res["nodes_loaded"], 40)

            # Confirm all 40 nodes exist in SQLite
            with db._connect() as conn:
                db_nodes = conn.execute("SELECT node_id FROM nodes WHERE fixture_id = 'fixture_test'").fetchall()
                node_ids = {r["node_id"] for r in db_nodes}

            for i in range(1, 41):
                cid = f"cat_{i:02d}"
                self.assertIn(cid, node_ids, f"Node {cid} missing from SQLite nodes table")

            # Confirm all 40 nodes exist in Graphify export
            out_file = Path(td) / "graphify-out" / "graph.json"
            db.export_graphify_json("fixture_test", "run_test", out_file)
            g_data = json.loads(out_file.read_text(encoding="utf-8"))
            exported_ids = {n["id"] for n in g_data["nodes"]}

            for i in range(1, 41):
                cid = f"cat_{i:02d}"
                self.assertIn(cid, exported_ids, f"Node {cid} missing from graphify export")


if __name__ == "__main__":
    unittest.main()
