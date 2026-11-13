"""
Empirical Adversarial Stress Harness for Milestone 1 (Challenger 2):
- Invariants I6 Stress Testing (SOT <= Shots, P(1)+P(X)+P(2)==1.0, Monotonicity, Symmetry, Cross-market SOT <= Shots)
- Benchmark Generator Stress Testing (Edge cases, degenerate inputs, 40/40 inventory)
- Hierarchical Graph Support Resolution Stress Testing (7 levels, poison inputs, 0-edge filtering)
- SQLite & Graphify Topological Integrity (40 canonical market nodes, referee edges)
- E2E Pipeline Verification (Real bundles + Zero-commercial synthetic bundle)
"""
import copy
import json
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from typing import Any, Dict, List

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
import pony_engine.cli as pcli


class TestInvariantsI6Stress(unittest.TestCase):
    """Stress tests for mathematical invariants I6 across extreme parameter spaces."""

    def test_i6_randomized_extreme_battery(self) -> None:
        """Run 15 trials with randomized extreme parameters to stress-test I6 invariants."""
        rng = random.Random(999)

        for trial in range(15):
            exp_g_h = rng.uniform(0.1, 4.5)
            exp_g_a = rng.uniform(0.1, 4.5)
            exp_sh_h = rng.uniform(3.0, 30.0)
            exp_sh_a = rng.uniform(3.0, 30.0)
            sot_rate_h = rng.uniform(0.10, 0.70)
            sot_rate_a = rng.uniform(0.10, 0.70)
            block_rate_h = rng.uniform(0.05, 0.55)
            block_rate_a = rng.uniform(0.05, 0.55)
            tvb_h = rng.uniform(1.0, 1.40)
            tvb_a = rng.uniform(1.0, 1.40)
            rho = rng.uniform(-0.18, 0.18)

            home_profiles = [
                {"player": "Striker H", "share": 0.35, "sot_rate": 0.50, "starter_confirmed": True, "expected_minutes": 90},
                {"player": "Sub H", "share": 0.15, "sot_rate": 0.40, "starter_confirmed": False, "expected_minutes": 25},
            ]
            away_profiles = [
                {"player": "Striker A", "share": 0.30, "sot_rate": 0.45, "starter_confirmed": True, "expected_minutes": 90},
            ]

            home = TeamParams(
                name="Home",
                expected_goals=exp_g_h,
                expected_shots=exp_sh_h,
                sot_accuracy_rate=sot_rate_h,
                opponent_block_rate=block_rate_h,
                trailing_volume_boost=tvb_h,
                player_profiles=home_profiles,
            )
            away = TeamParams(
                name="Away",
                expected_goals=exp_g_a,
                expected_shots=exp_sh_a,
                sot_accuracy_rate=sot_rate_a,
                opponent_block_rate=block_rate_a,
                trailing_volume_boost=tvb_a,
                player_profiles=away_profiles,
            )

            sim = simulate_fixture_ft90(home, away, n_sims=300, seed=100 + trial, dixon_coles_rho=rho)
            self.assertTrue(sim["invariants_ok"], f"Trial {trial}: simulation invariants violated: {sim['invariant_errors']}")

            records = sim["records"]

            # 1. Direct record checks: SOT <= Shots and Goals <= SOT
            for r in records:
                self.assertLessEqual(r["sot_h"], r["shots_h"], f"Trial {trial}: Home SOT > Shots")
                self.assertLessEqual(r["sot_a"], r["shots_a"], f"Trial {trial}: Away SOT > Shots")
                self.assertLessEqual(r["sot_total"], r["shots_total"], f"Trial {trial}: Total SOT > Shots")
                self.assertLessEqual(r["goals_h"], r["sot_h"], f"Trial {trial}: Home Goals > SOT")
                self.assertLessEqual(r["goals_a"], r["sot_a"], f"Trial {trial}: Away Goals > SOT")
                for p_name, (p_sh, p_sot) in r.get("players", {}).items():
                    self.assertLessEqual(p_sot, p_sh, f"Trial {trial}: Player {p_name} SOT > Shots")

            # 2. Match outcome probabilities: P(1) + P(X) + P(2) == 1.0
            p1_eval = evaluate_offer_on_simulations({"selection_key": "mkt_01_match_1", "category_id": "01", "direction": "1", "target": "match"}, sim, home, away)
            px_eval = evaluate_offer_on_simulations({"selection_key": "mkt_01_match_x", "category_id": "01", "direction": "x", "target": "match"}, sim, home, away)
            p2_eval = evaluate_offer_on_simulations({"selection_key": "mkt_01_match_2", "category_id": "01", "direction": "2", "target": "match"}, sim, home, away)
            prob_sum_1x2 = p1_eval["probability"] + px_eval["probability"] + p2_eval["probability"]
            self.assertLessEqual(abs(prob_sum_1x2 - 1.0), 2e-4, f"Trial {trial}: P(1)+P(X)+P(2) != 1.0 ({prob_sum_1x2})")

            # 3. Double Chance coherence
            dc_1x = evaluate_offer_on_simulations({"selection_key": "mkt_02_match_1x", "category_id": "02", "direction": "1x", "target": "match"}, sim, home, away)
            dc_x2 = evaluate_offer_on_simulations({"selection_key": "mkt_02_match_x2", "category_id": "02", "direction": "x2", "target": "match"}, sim, home, away)
            dc_12 = evaluate_offer_on_simulations({"selection_key": "mkt_02_match_12", "category_id": "02", "direction": "12", "target": "match"}, sim, home, away)
            self.assertLessEqual(abs(dc_1x["probability"] - (p1_eval["probability"] + px_eval["probability"])), 2e-4)
            self.assertLessEqual(abs(dc_x2["probability"] - (px_eval["probability"] + p2_eval["probability"])), 2e-4)
            self.assertLessEqual(abs(dc_12["probability"] - (p1_eval["probability"] + p2_eval["probability"])), 2e-4)

            # 4. BTTS coherence
            btts_y = evaluate_offer_on_simulations({"selection_key": "mkt_04_match_yes", "category_id": "04", "direction": "yes", "target": "match"}, sim, home, away)
            btts_n = evaluate_offer_on_simulations({"selection_key": "mkt_04_match_no", "category_id": "04", "direction": "no", "target": "match"}, sim, home, away)
            self.assertLessEqual(abs(btts_y["probability"] + btts_n["probability"] - 1.0), 2e-4)

            # 5. Over line monotonicity across lines [0.5, 1.5, 2.5, 3.5, 4.5, 5.5]
            test_cats = ["05", "07", "11", "12", "13", "18", "19", "20", "26"]
            for cid in test_cats:
                prev_prob = 1.0
                for line in [0.5, 1.5, 2.5, 3.5, 4.5, 5.5]:
                    over_eval = evaluate_offer_on_simulations({"selection_key": f"mkt_{cid}_total_over_{line}", "category_id": cid, "direction": "over", "line": line, "target": "total"}, sim, home, away)
                    under_eval = evaluate_offer_on_simulations({"selection_key": f"mkt_{cid}_total_under_{line}", "category_id": cid, "direction": "under", "line": line, "target": "total"}, sim, home, away)

                    # Monotonicity: P(Over L2) <= P(Over L1) for L2 > L1
                    self.assertLessEqual(
                        over_eval["probability"],
                        prev_prob + 1e-6,
                        f"Trial {trial}, Cat {cid}: Non-monotonic Over curve at line {line}",
                    )
                    prev_prob = over_eval["probability"]

                    # Discrete symmetry: P(Over L) + P(Under L) == 1.0 on half-integer L
                    self.assertAlmostEqual(
                        over_eval["probability"] + under_eval["probability"],
                        1.0,
                        places=4,
                        msg=f"Trial {trial}, Cat {cid}: Over + Under != 1.0 at line {line}",
                    )

            # 6. Cross-market invariant: P(SOT > L) <= P(Shots > L) at the same line L
            for line in [1.5, 2.5, 3.5, 4.5, 5.5]:
                shots_tot = evaluate_offer_on_simulations({"selection_key": f"mkt_13_total_over_{line}", "category_id": "13", "direction": "over", "line": line, "target": "total"}, sim, home, away)
                sot_tot = evaluate_offer_on_simulations({"selection_key": f"mkt_20_total_over_{line}", "category_id": "20", "direction": "over", "line": line, "target": "total"}, sim, home, away)
                self.assertLessEqual(
                    sot_tot["probability"],
                    shots_tot["probability"] + 1e-6,
                    f"Trial {trial}: P(SOT > {line}) > P(Shots > {line})",
                )


class TestBenchmarkGeneratorAdversarial(unittest.TestCase):
    """Stress tests for generate_canonical_benchmark_offers."""

    def setUp(self) -> None:
        self.home = TeamParams(name="Home", expected_goals=1.5, expected_shots=12.0)
        self.away = TeamParams(name="Away", expected_goals=1.0, expected_shots=9.0)
        self.sim = simulate_fixture_ft90(self.home, self.away, n_sims=200, seed=42)

    def test_full_missing_40_categories(self) -> None:
        """When all 40 categories are missing, benchmarks must generate offers for all 40."""
        all_cids = [m.category_id for m in CANONICAL_40_MARKETS]
        benchmarks = generate_canonical_benchmark_offers(self.sim["records"], all_cids)

        covered_cids = {b["category_id"] for b in benchmarks}
        for cid in all_cids:
            self.assertIn(cid, covered_cids, f"Category {cid} was not generated by benchmark generator")

        # Every benchmark offer must have is_synthetic_benchmark=True, odds_decimal=1.85, FT_90
        for b in benchmarks:
            self.assertTrue(b.get("is_synthetic_benchmark"))
            self.assertEqual(b.get("odds_decimal"), 1.85)
            self.assertEqual(b.get("period"), "FT_90")
            self.assertIn(b.get("offer_status"), ("AVAILABLE", "EXPANDED"))

    def test_empty_and_degenerate_records(self) -> None:
        """Benchmark generator must survive empty or degenerate simulation records."""
        # Empty records
        empty_res = generate_canonical_benchmark_offers([], ["05", "07", "26"])
        self.assertEqual(empty_res, [])

        # Missing categories list empty
        none_missing = generate_canonical_benchmark_offers(self.sim["records"], [])
        self.assertEqual(none_missing, [])

        # Records with all-zeros
        zero_record = [{
            "goals_total": 0, "goal_diff": 0, "corners_total": 0, "corners_h": 0, "corners_a": 0,
            "cards_total": 0, "cards_h": 0, "shots_h": 0, "shots_a": 0, "shots_total": 0,
            "sot_h": 0, "sot_a": 0, "sot_total": 0, "saves_h": 0, "saves_a": 0, "fouls_total": 0,
            "fouls_h": 0, "fouls_a": 0, "gkicks_h": 0, "gkicks_a": 0, "gkicks_total": 0,
            "throwins_h": 0, "throwins_a": 0, "throwins_total": 0, "tackles_h": 0, "tackles_a": 0,
            "tackles_total": 0, "passes_h": 0, "passes_a": 0, "passes_total": 0, "players": {}
        }]
        res_zero = generate_canonical_benchmark_offers(zero_record, ["05", "07", "26"])
        self.assertGreaterEqual(len(res_zero), 6)
        for b in res_zero:
            if b.get("line") is not None:
                self.assertEqual(b["line"], 0.5, "Line on 0-stat should clamp to 0.5 minimum")

    def test_high_volume_line_rounding(self) -> None:
        """High volume stats must round to nearest half integer line: max(0.5, floor(med) + 0.5)."""
        high_rec = [{"passes_total": 923.4} for _ in range(50)]
        res_high = generate_canonical_benchmark_offers(high_rec, ["40"])
        self.assertEqual(len(res_high), 2)
        for b in res_high:
            self.assertEqual(b["line"], 923.5)


class TestHierarchicalGraphSupportEdgeCases(unittest.TestCase):
    """Stress tests for resolve_market_graph_support."""

    def test_7_level_fallback_hierarchy(self) -> None:
        """Verify fallback from specific selection key down to family."""
        # Level 1: exact sel_key
        gm1 = {"mkt_26_total_over_24_5": {"graph_support": 0.91, "n_edges": 2, "two_hop_flow": 0.3}}
        r1 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", gm1)
        self.assertIsNotNone(r1)
        self.assertEqual(r1["graph_support"], 0.91)

        # Level 2: mkt_{cat}_{target}_{dir}
        gm2 = {"mkt_26_total_over": {"graph_support": 0.88, "n_edges": 1, "two_hop_flow": 0.2}}
        r2 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", gm2)
        self.assertIsNotNone(r2)
        self.assertEqual(r2["graph_support"], 0.88)

        # Level 3: cat_{cat}_{dir}
        gm3 = {"cat_26_over": {"graph_support": 0.85, "n_edges": 1, "two_hop_flow": 0.15}}
        r3 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", gm3)
        self.assertIsNotNone(r3)
        self.assertEqual(r3["graph_support"], 0.85)

        # Level 4: cat_{cat}_{target}
        gm4 = {"cat_26_total": {"graph_support": 0.82, "n_edges": 1, "two_hop_flow": 0.1}}
        r4 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", gm4)
        self.assertIsNotNone(r4)
        self.assertEqual(r4["graph_support"], 0.82)

        # Level 5: cat_{cat}
        gm5 = {"cat_26": {"graph_support": 0.80, "n_edges": 1, "two_hop_flow": 0.1}}
        r5 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", gm5)
        self.assertIsNotNone(r5)
        self.assertEqual(r5["graph_support"], 0.80)

        # Level 6: fam_{family}_{dir}
        gm6 = {"fam_fouls_over": {"graph_support": 0.77, "n_edges": 1, "two_hop_flow": 0.05}}
        r6 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", gm6)
        self.assertIsNotNone(r6)
        self.assertEqual(r6["graph_support"], 0.77)

        # Level 7: fam_{family}
        gm7 = {"fam_fouls": {"graph_support": 0.75, "n_edges": 1, "two_hop_flow": 0.05}}
        r7 = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", gm7)
        self.assertIsNotNone(r7)
        self.assertEqual(r7["graph_support"], 0.75)

    def test_n_edges_zero_ignored(self) -> None:
        """Nodes with n_edges == 0 must NOT provide support and return None."""
        gm = {"cat_26": {"graph_support": 0.80, "n_edges": 0, "two_hop_flow": 0.0}}
        r = resolve_market_graph_support("mkt_26_total_over_24_5", "26", "total", "over", "fouls", gm)
        self.assertIsNone(r)

    def test_poison_inputs(self) -> None:
        """Function must survive None, empty, and malformed inputs."""
        self.assertIsNone(resolve_market_graph_support("", "", "", "", "", {}))
        self.assertIsNone(resolve_market_graph_support(None, None, None, None, None, None))
        self.assertIsNone(resolve_market_graph_support("key", "01", "match", "1", "goals", {"cat_01": "not_a_dict"}))


class TestTopologicalIntegritySQLiteAndGraphify(unittest.TestCase):
    """Stress tests for SQLite nodes and Graphify JSON export."""

    def test_canonical_nodes_and_referee_connections(self) -> None:
        """Verify all 40 canonical nodes and referee connections exist in fresh SQLite & Graphify."""
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "test_hypergraph.sqlite"
            db = PonyHypergraphDB(db_path=db_path)

            referee_node = {
                "node_id": "N_REF_TEST_OFFICIAL",
                "node_type": "context",
                "label": "Árbitro Principal Oficial",
            }
            load_res = db.load_graph_bundle("fixture_topological_test", "run_topo_1", [referee_node], [])

            self.assertGreaterEqual(load_res["nodes_loaded"], 40)

            # Check SQLite
            with db._connect() as conn:
                nodes_in_db = conn.execute(
                    "SELECT node_id, node_type FROM nodes WHERE fixture_id = 'fixture_topological_test'"
                ).fetchall()
                node_ids = {r["node_id"] for r in nodes_in_db}

                for i in range(1, 41):
                    cid = f"cat_{i:02d}"
                    self.assertIn(cid, node_ids, f"Node {cid} missing from SQLite")

                # Check referee edges
                edges_in_db = conn.execute(
                    "SELECT target_node_id, source_node_id, relation FROM causal_edges WHERE fixture_id = 'fixture_topological_test'"
                ).fetchall()
                ref_targets = {r["target_node_id"] for r in edges_in_db if r["source_node_id"] == "N_REF_TEST_OFFICIAL"}
                for disc_cat in ("cat_09", "cat_10", "cat_26", "cat_27", "cat_28"):
                    self.assertIn(disc_cat, ref_targets, f"Referee not connected to {disc_cat}")

            # Check Graphify Export
            out_file = Path(td) / "graphify-out" / "graph.json"
            g_stats = db.export_graphify_json("fixture_topological_test", "run_topo_1", out_file)
            self.assertGreaterEqual(g_stats["nodes"], 41)
            self.assertGreaterEqual(g_stats["links"], 5)

            g_data = json.loads(out_file.read_text(encoding="utf-8"))
            g_node_ids = {n["id"] for n in g_data["nodes"]}
            for i in range(1, 41):
                cid = f"cat_{i:02d}"
                self.assertIn(cid, g_node_ids, f"Node {cid} missing from Graphify export")


class TestPipelineE2EOnBundles(unittest.TestCase):
    """E2E Pipeline execution tests on real and synthetic bundles."""

    def test_pipeline_on_zero_commercial_synthetic_bundle(self) -> None:
        """Adversarial challenge: bundle with ZERO commercial offers. Must synthesize 40/40 benchmarks and finish."""
        with tempfile.TemporaryDirectory() as td:
            run_id = "test_run_zero_commercial"
            run_dir = Path(td) / "runs" / run_id
            run_dir.mkdir(parents=True, exist_ok=True)

            synthetic_bundle = {
                "fixture_id": "fix_synthetic_challenge_2026",
                "run_id": run_id,
                "kickoff_utc": "2026-11-20T20:00:00Z",
                "home_params": {
                    "name": "Team Alpha",
                    "expected_goals": 1.70,
                    "expected_shots": 14.0,
                    "expected_fouls": 11.0,
                },
                "away_params": {
                    "name": "Team Beta",
                    "expected_goals": 1.10,
                    "expected_shots": 9.5,
                    "expected_fouls": 13.0,
                },
                "nodes": [
                    {"node_id": "CONTEXT_REFEREE_MICHAEL_OLIVER", "node_type": "context", "label": "Arbitro Michael Oliver"}
                ],
                "causal_edges": [],
                "offers": [],  # ZERO commercial offers!
            }
            bundle_path = run_dir / "input_bundle.json"
            bundle_path.write_text(json.dumps(synthetic_bundle), encoding="utf-8")

            class Args:
                pass
            args = Args()
            args.run_id = run_id
            args.input_bundle = str(bundle_path)
            args.full_json = False

            orig_base = pcli.BASE_DIR
            pcli.BASE_DIR = Path(td)
            try:
                pcli.cmd_run_pipeline(args)
            finally:
                pcli.BASE_DIR = orig_base
                # Clean up any test records written to the shared DB
                try:
                    import sqlite3
                    from contextlib import closing
                    with closing(sqlite3.connect(pcli.BASE_DIR / "memory" / "pony_hypergraph.sqlite")) as conn:
                        with conn:
                            conn.execute("DELETE FROM nodes WHERE fixture_id = ?", ("fix_synthetic_challenge_2026",))
                            conn.execute("DELETE FROM causal_edges WHERE fixture_id = ?", ("fix_synthetic_challenge_2026",))
                except Exception:
                    pass

            # Verify 1_market_inventory_40.json
            inv_path = run_dir / "1_market_inventory_40.json"
            self.assertTrue(inv_path.exists())
            inv = json.loads(inv_path.read_text(encoding="utf-8"))
            self.assertEqual(len(inv), 40)
            zero_lines = [r for r in inv if r["lines_count"] == 0]
            self.assertEqual(len(zero_lines), 0, f"Categories with 0 lines: {zero_lines}")

            # Verify 7_master_receipt.json
            receipt_path = run_dir / "7_master_receipt.json"
            self.assertTrue(receipt_path.exists())
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertTrue(receipt["coverage_certificate"]["coverage_verified"])
            self.assertGreaterEqual(receipt["coverage_certificate"]["total_elegibles"], 40)
            self.assertTrue(receipt["invariants_ok"])


if __name__ == "__main__":
    unittest.main()
