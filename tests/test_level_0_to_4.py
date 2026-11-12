"""
Suite de Pruebas Deterministas Nivel 0 a Nivel 7 para PONY-ULTRA 3.1 (D:\\GOAL).
Verifica los 16 repositorios integrados (Categorías A, B, C y D):
- Nivel 0: Catálogo exacto de 40 mercados canónicos (IDs 01 a 40), prohibición de 1T/2T/HT-FT y diccionario Nutmeg (withqwerty/nutmeg).
- Nivel 1: Hándicap asiático de 5 estados, Dixon-Coles (tau_rho), Shrinkage Bayesiano + mezcla xG, bloqueos a córners y transición de marcador (SKM).
- Nivel 2: Grafo Causal SQLite-WAL, Reloj Temporal (Temporal-Core), God Nodes con puente de flujo 2-saltos (xT Flow Bridge) y Ciclos Frustrados Sheaf (Recall).
- Nivel 3: Prevención del par opuesto Más/Menos, deduplicación de alternativas (14->11, 21->18) y bloqueo automático por frustración Sheaf >= 0.40.
- Nivel 4: Frontera de Pareto 4D (coin-or/frontier), Torneo Bradley-Terry MLE (fried-catfish, CR < 0.10) y Certificado de Cobertura 100% K2.
- Nivel 6: Consolidación post-partido (Brier Score, Log-Loss, Dream Mode).
- Nivel 7: Compresor RTK Compact Digest (<40 líneas, 0 lecturas redundantes).
"""
import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pony_engine.catalog_40 import (
    CANONICAL_40_MARKETS,
    asian_handicap_5_state,
    build_default_40_inventory_status,
    get_settlement_definition,
    is_period_allowed,
    validate_catalog_exact_40,
)
from pony_engine.cli import format_rtk_compact_digest
from pony_engine.hypergraph_db import PonyHypergraphDB, compute_temporal_context
from pony_engine.instinct_dream import record_post_mortem_and_dream
from pony_engine.selector_k import (
    evaluate_universal_eligibility,
    generate_comparisons_and_select_top3,
)
from pony_engine.simulator_ft90 import (
    TeamParams,
    compute_shrunk_and_blended_lambda,
    dixon_coles_tau,
    evaluate_offer_on_simulations,
    simulate_fixture_ft90,
)


class TestPonyUltraEngineV31(unittest.TestCase):
    def test_level_0_catalog_exact_40_period_guard_and_nutmeg_dictionary(self) -> None:
        ok, errs = validate_catalog_exact_40()
        self.assertTrue(ok, f"Catalog errors: {errs}")
        self.assertEqual(len(CANONICAL_40_MARKETS), 40)
        self.assertTrue(is_period_allowed("FT_90"))
        self.assertFalse(is_period_allowed("1T"))
        self.assertFalse(is_period_allowed("2T"))
        self.assertFalse(is_period_allowed("HT/FT"))

        inv = build_default_40_inventory_status([])
        self.assertEqual(len(inv), 40)
        self.assertIn("settlement_rule_id", inv[0])

        # Verify Nutmeg distinction between Total Shots (17) and SOT (24)
        def_17 = get_settlement_definition("17")
        def_24 = get_settlement_definition("24")
        self.assertTrue(def_17["counts_blocked_shots"])
        self.assertFalse(def_24["counts_blocked_shots"])

    def test_level_1_dixon_coles_shrinkage_and_simulation_invariants(self) -> None:
        self.assertEqual(asian_handicap_5_state(0, -0.25), "HALF_LOSS")
        self.assertEqual(asian_handicap_5_state(0, 0.25), "HALF_WIN")
        self.assertEqual(asian_handicap_5_state(1, -1.0), "PUSH")
        self.assertEqual(asian_handicap_5_state(2, -0.75), "FULL_WIN")
        self.assertEqual(asian_handicap_5_state(1, -0.75), "HALF_WIN")

        # Verify Dixon-Coles low-score dependence (rho < 0 increases 0-0 and 1-1 weight)
        self.assertGreater(dixon_coles_tau(0, 0, 1.4, 1.1, -0.11), 1.0)
        self.assertGreater(dixon_coles_tau(1, 1, 1.4, 1.1, -0.11), 1.0)
        self.assertLess(dixon_coles_tau(1, 0, 1.4, 1.1, -0.11), 1.0)

        # Verify Empirical Bayes shrinkage + xG blend
        test_team = TeamParams(
            name="TestClub",
            expected_goals=2.2,
            expected_xg=1.6,
            sample_n=5,
        )
        blended = compute_shrunk_and_blended_lambda(
            team=test_team,
            league_prior_goals=1.4,
            shrinkage_k=5.0,
            xg_blend_weight=0.50,
        )
        # Raw blend is 0.5*2.2 + 0.5*1.6 = 1.90; with n=5, k=5 shrinkage (w=0.5) toward 1.4 -> 1.65
        self.assertAlmostEqual(blended, 1.65, places=3)

        home = TeamParams(
            name="Arsenal",
            expected_goals=1.75,
            expected_xg=1.68,
            expected_shots=15.0,
            sot_accuracy_rate=0.38,
            opponent_block_rate=0.26,
            trailing_volume_boost=0.15,
            expected_corners=6.2,
            player_profiles=[{"player": "Saka", "share": 0.25, "sot_rate": 0.42}],
        )
        away = TeamParams(
            name="Chelsea",
            expected_goals=1.10,
            expected_xg=1.18,
            expected_shots=11.0,
            sot_accuracy_rate=0.34,
            opponent_block_rate=0.24,
            trailing_volume_boost=0.14,
            expected_corners=4.5,
            player_profiles=[{"player": "Palmer", "share": 0.28, "sot_rate": 0.40}],
        )
        sim = simulate_fixture_ft90(home, away, n_sims=2000, seed=99)
        self.assertTrue(sim["invariants_ok"], f"Invariants failed: {sim['invariant_errors']}")
        self.assertGreater(sum(r["off_target_or_blocked_h"] for r in sim["records"]), 0)
        self.assertGreater(sim["shrunk_lambda_home"], 0.0)

        # Check 1X2 probabilities sum to 1.0
        p1 = evaluate_offer_on_simulations({"selection_key": "1", "category_id": "01", "direction": "1"}, sim, home, away)["probability"]
        px = evaluate_offer_on_simulations({"selection_key": "X", "category_id": "01", "direction": "x"}, sim, home, away)["probability"]
        p2 = evaluate_offer_on_simulations({"selection_key": "2", "category_id": "01", "direction": "2"}, sim, home, away)["probability"]
        self.assertAlmostEqual(p1 + px + p2, 1.0, places=4)

        # Check Over line monotonicity: P(Shots > 20.5) >= P(Shots > 24.5)
        p_over_20 = evaluate_offer_on_simulations(
            {"selection_key": "sh_o_20.5", "category_id": "13", "direction": "over", "line": 20.5}, sim, home, away
        )["probability"]
        p_over_24 = evaluate_offer_on_simulations(
            {"selection_key": "sh_o_24.5", "category_id": "13", "direction": "over", "line": 24.5}, sim, home, away
        )["probability"]
        self.assertGreaterEqual(p_over_20, p_over_24)

    def test_level_2_temporal_core_xt_bridge_and_sheaf_contradiction(self) -> None:
        t_ctx = compute_temporal_context("2026-11-09T13:45:00Z", "2026-11-09T14:30:00Z")
        self.assertEqual(t_ctx["temporal_regime"], "OFFICIAL_XI_WINDOW")
        self.assertEqual(t_ctx["recommended_xi_uncertainty_floor"], 0.015)

        t_early = compute_temporal_context("2026-11-06T10:00:00Z", "2026-11-09T14:30:00Z")
        self.assertEqual(t_early["temporal_regime"], "EARLY_LOOKAHEAD_48H_PLUS")

        with tempfile.TemporaryDirectory() as tmp:
            db = PonyHypergraphDB(Path(tmp) / "test_graph.sqlite")
            info = db.init_fixture_and_run("Barcelona", "Real Madrid", competition="LaLiga", kickoff_utc="2026-11-09T20:00:00Z")
            fid = info["fixture_id"]
            rid = info["run_id"]

            db.upsert_node("n_high_line", fid, "tactical", "Línea defensiva adelantada", "EXTRACTED")
            db.upsert_node("n_wing_bridge", fid, "player", "Extremo desbordador", "EXTRACTED")
            db.upsert_node("n_low_block", fid, "tactical", "Repliegue intensivo visitante", "INFERRED")
            db.upsert_node("mkt_07_corners_o9.5", fid, "market", "Córners Totales > 9.5", "CALCULATED")

            # 2-hop flow: n_high_line -> n_wing_bridge -> mkt_07_corners_o9.5
            db.add_causal_edge(fid, rid, "n_high_line", "n_wing_bridge", "enabled", "Aísla 1v1 en banda", weight=0.9)
            db.add_causal_edge(fid, rid, "n_wing_bridge", "mkt_07_corners_o9.5", "caused", "Centros constantes forzando despejes", weight=0.9)
            db.add_causal_edge(fid, rid, "n_low_block", "mkt_07_corners_o9.5", "prevented", "Pérdidas en mediocampo antes de llegar a banda", weight=0.8)

            gods = db.compute_god_nodes(fid, top_k=4)
            bridge_node = next(g for g in gods if g["node_id"] == "n_wing_bridge")
            self.assertGreater(bridge_node["flow_bridge_score"], 0.0)

            contradictions = db.detect_sheaf_contradictions(fid, rid)
            self.assertEqual(len(contradictions), 1)
            self.assertEqual(contradictions[0]["target_node_id"], "mkt_07_corners_o9.5")
            self.assertEqual(contradictions[0]["status"], "CRITICAL_CONFLICT")

    def test_level_3_and_4_pareto_bradley_terry_and_sheaf_auto_block(self) -> None:
        home = TeamParams(name="LocalFC", expected_goals=1.8, expected_shots=16.0, expected_corners=6.5)
        away = TeamParams(name="AwayFC", expected_goals=0.9, expected_shots=9.0, expected_corners=3.5)
        sim = simulate_fixture_ft90(home, away, n_sims=2000, seed=7)

        offers = [
            {
                "selection_key": "c_home_over_4.5",
                "category_id": "08",
                "direction": "over",
                "line": 4.5,
                "target": "home",
                "settlement_period": "FT_90",
                "tactical_support_score": 0.85,
                "stress_test_survival": 0.82,
            },
            {
                "selection_key": "c_home_under_8.5_trap",
                "category_id": "08",
                "direction": "under",
                "line": 8.5,
                "target": "home",
                "settlement_period": "FT_90",
                "tactical_support_score": 0.84,
                "stress_test_survival": 0.80,
            },
            {
                "selection_key": "shots_home_over_12.5",
                "category_id": "11",
                "direction": "over",
                "line": 12.5,
                "target": "home",
                "settlement_period": "FT_90",
                "tactical_support_score": 0.88,
                "stress_test_survival": 0.85,
            },
            {
                "selection_key": "shots_home_alt_dup_over_12.5",
                "category_id": "14",
                "direction": "over",
                "line": 12.5,
                "target": "home",
                "settlement_period": "FT_90",
                "tactical_support_score": 0.88,
                "stress_test_survival": 0.85,
            },
            {
                "selection_key": "sot_home_over_4.5_strong_hidden",
                "category_id": "18",
                "direction": "over",
                "line": 4.5,
                "target": "home",
                "settlement_period": "FT_90",
                "tactical_support_score": 0.94,
                "stress_test_survival": 0.92,
            },
            {
                "selection_key": "conflicted_high_prob_trap",
                "category_id": "07",
                "direction": "over",
                "line": 7.5,
                "target": "match",
                "settlement_period": "FT_90",
                "tactical_support_score": 0.95,
                "stress_test_survival": 0.90,
            },
        ]

        eval_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in offers}
        # Inject critical Sheaf frustration into conflicted_high_prob_trap
        contradictions_map = {"conflicted_high_prob_trap": {"frustration_score": 0.45}}
        eligible, rejected = evaluate_universal_eligibility(offers, eval_map, contradictions_map)

        # Verify alternative mirror duplicate was rejected
        self.assertEqual(len(rejected), 1)
        self.assertEqual(rejected[0]["reason"], "DUPLICATE_ALTERNATIVE_LINE")

        res = generate_comparisons_and_select_top3(eligible, min_robustness_threshold=0.50)
        cert = res["coverage_certificate"]
        self.assertEqual(cert["total_elegibles"], cert["evaluadas_universalmente"])
        self.assertEqual(cert["unexamined_capable_of_beating_pick3"], 0)
        self.assertLess(cert["bradley_terry_consistency_ratio"], 0.10)
        self.assertGreaterEqual(cert["pareto_optimal_count"], 1)

        picked_keys = [p["selection_key"] for p in res["selected_picks"]]
        # Strong candidate at the end must be discovered
        self.assertIn("sot_home_over_4.5_strong_hidden", picked_keys)
        # Sheaf conflicted candidate must be blocked from Top 3
        self.assertNotIn("conflicted_high_prob_trap", picked_keys)
        # Both Over 4.5 and Under 8.5 on Home Corners cannot be simultaneously selected
        self.assertFalse("c_home_over_4.5" in picked_keys and "c_home_under_8.5_trap" in picked_keys)

    def test_level_6_calibration_and_dream_consolidation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = PonyHypergraphDB(Path(tmp) / "test_dream.sqlite")
            info = db.init_fixture_and_run("Inter", "Milan")
            res = record_post_mortem_and_dream(
                db=db,
                fixture_id=info["fixture_id"],
                run_id=info["run_id"],
                actual_metrics={"goals_h": 2, "goals_a": 1},
                evaluated_outcomes=[
                    {"probability": 0.75, "actual_outcome": 1},
                    {"probability": 0.68, "actual_outcome": 1},
                    {"probability": 0.60, "actual_outcome": 0},
                ],
                new_lessons=[
                    {
                        "pattern_key": "derby_wingback_overload",
                        "rule_text": "En derbis con carrileros largos, la tasa de centros al segundo palo sube +22%.",
                        "confidence_delta": 0.12,
                    }
                ],
            )
            self.assertEqual(res["calibration"]["n"], 3)
            self.assertGreaterEqual(res["active_instincts_count"], 7)

    def test_level_7_rtk_compact_digest_generation(self) -> None:
        sample_receipt = {
            "run_id": "run_test_31",
            "fixture_id": "fix_test",
            "n_sims": 5000,
            "invariants_ok": True,
            "shrunk_lambda_home": 1.52,
            "shrunk_lambda_away": 1.68,
            "dixon_coles_rho": -0.11,
            "receipt_sha256": "abcdef1234567890abcdef1234567890",
            "selection_status": "COMPLETE_TOP_3",
            "coverage_certificate": {
                "total_elegibles": 44,
                "evaluadas_universalmente": 44,
                "pareto_optimal_count": 5,
                "potenciales_top3": 18,
                "pairwise_comparisons_count": 153,
                "bradley_terry_consistency_ratio": 0.0,
                "no_resueltas": 0,
                "unexamined_capable_of_beating_pick3": 0,
                "coverage_verified": True,
                "razones_y_limites": [],
            },
            "selected_picks": [
                {
                    "pick_rank": 1,
                    "selection_key": "mkt_17_test",
                    "category_id": "17",
                    "market_title": "Test Market",
                    "probability": 0.85,
                    "expected_stat": 3.8,
                    "ci_95_low": 0.84,
                    "ci_95_high": 0.86,
                    "bradley_terry_rating": 0.195,
                    "odds_identification_only": 1.65,
                    "settlement_rule": "Opta",
                    "uncertainty_bands": {"sample_n": 10},
                }
            ],
            "pareto_frontier_top8": [],
            "dependency_matrix": [],
            "god_nodes": [
                {
                    "node_id": "N_TEST",
                    "node_type": "player",
                    "epistemic_tag": "EXTRACTED",
                    "degree": 4,
                    "excitatory_mass": 3.5,
                    "flow_bridge_score": 1.8,
                    "label": "Test Node",
                }
            ],
            "sheaf_contradictions": [],
        }
        digest = format_rtk_compact_digest(sample_receipt)
        lines = digest.strip().splitlines()
        self.assertLessEqual(len(lines), 40)
        self.assertIn("RTK COMPACT DIGEST | PONY-ULTRA 3.4", digest)
        self.assertIn("BT_CR=0.0", digest)

    def test_level_8_graph_to_selector_bridge_and_graphify_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db = PonyHypergraphDB(tmp_path / "bridge.sqlite")
            info = db.init_fixture_and_run("Arsenal", "Bayern", kickoff_utc="2026-11-09T20:00:00Z")
            fid = info["fixture_id"]
            rid = info["run_id"]

            nodes = [
                {"node_id": "N_COACH_PRESS", "node_type": "COACH", "label": "Presión alta", "epistemic_tag": "EXTRACTED"},
                {"node_id": "N_WING_BRIDGE", "node_type": "PLAYER", "label": "Saka 1v1", "epistemic_tag": "EXTRACTED"},
            ]
            edges = [
                {"source": "N_COACH_PRESS", "target": "N_WING_BRIDGE", "relation": "enabled", "why": "Aísla banda derecha", "weight": 1.2, "epistemic_tag": "EXTRACTED"},
                {"source": "N_WING_BRIDGE", "target": "mkt_07_corners_over_9.5", "relation": "caused", "why": "Centros bloqueados a córner", "weight": 1.3, "epistemic_tag": "EXTRACTED"},
            ]
            db.load_graph_bundle(fid, rid, nodes, edges)

            g_support = db.compute_market_graph_support(fid, rid)
            self.assertIn("mkt_07_corners_over_9.5", g_support)
            self.assertGreater(g_support["mkt_07_corners_over_9.5"]["graph_support"], 0.80)
            self.assertGreater(g_support["mkt_07_corners_over_9.5"]["two_hop_flow"], 0.0)

            g_out = tmp_path / "graphify-out" / "graph.json"
            exp_stats = db.export_graphify_json(fid, rid, g_out)
            self.assertTrue(g_out.exists())
            self.assertGreaterEqual(exp_stats["nodes"], 3)
            self.assertEqual(exp_stats["links"], 2)

            home = TeamParams(name="Arsenal", expected_corners=6.2)
            away = TeamParams(name="Bayern", expected_corners=5.1)
            sim = simulate_fixture_ft90(home, away, n_sims=1000, seed=11)
            offer = {
                "selection_key": "mkt_07_corners_over_9.5",
                "category_id": "07",
                "direction": "over",
                "line": 9.5,
                "target": "match",
                "settlement_period": "FT_90",
                "tactical_support_score": 0.60,
                "stress_test_survival": 0.80,
            }
            eval_map = {"mkt_07_corners_over_9.5": evaluate_offer_on_simulations(offer, sim, home, away)}
            eligible, _ = evaluate_universal_eligibility([offer], eval_map, {}, graph_support_by_node=g_support)
            # Because graph_support > 0.80, blended tactical_support_score must be strictly greater than raw 0.60
            self.assertGreater(eligible[0]["tactical_support_score"], 0.60)
            self.assertGreater(eligible[0]["graph_causal_support"], 0.80)

    def test_level_9_mcp_server_and_pretool_hook_gate(self) -> None:
        from scripts.hook_gate import _validate_input_bundle_content
        from scripts.pony_mcp_server import handle_tool_call

        bad_bundle = {
            "fixture_id": "fix_1",
            "home_params": {"name": "A"},
            "away_params": {"name": "B"},
            "offers": [
                {"selection_key": "mkt_01_1t_home", "category_id": "01", "settlement_period": "1T"}
            ],
        }
        import json as _json
        ok_bad, msg_bad = _validate_input_bundle_content(_json.dumps(bad_bundle))
        self.assertFalse(ok_bad)
        self.assertIn("FT_90", msg_bad)

        good_bundle = {
            "fixture_id": "fix_1",
            "home_params": {"name": "A"},
            "away_params": {"name": "B"},
            "offers": [
                {"selection_key": "mkt_01_home", "category_id": "01", "settlement_period": "FT_90"}
            ],
        }
        ok_good, _ = _validate_input_bundle_content(_json.dumps(good_bundle))
        self.assertTrue(ok_good)

        t_res = handle_tool_call("pony_temporal_check", {"as_of_utc": "2026-11-09T13:30:00Z", "kickoff_utc": "2026-11-09T14:30:00Z"})
        self.assertEqual(t_res["temporal_regime"], "OFFICIAL_XI_WINDOW")

    def test_level_10_v33_graph_orphan_phi_collinearity_and_2phase_sim(self) -> None:
        from pony_engine.simulator_ft90 import apply_causal_graph_to_params

        home = TeamParams(name="Koln", expected_goals=1.35, expected_corners=6.0, opponent_block_rate=0.25)
        away = TeamParams(name="Leipzig", expected_goals=1.95, expected_corners=5.8, opponent_block_rate=0.22)
        nodes = [
            {"node_id": "N_ORBAN_LUKEBA_SHOT_BLOCK", "node_type": "TACTICAL_DUEL", "label": "Bloqueo Orban/Lukeba"},
            {"node_id": "N_TACTIC_WIDE_FUNNEL_CORNERS", "node_type": "TACTICAL_MECHANISM", "label": "Embudo exterior"},
            {"node_id": "N_RBL_AWAY_FRAGILITY", "node_type": "CONTEXT_RISK", "label": "Leipzig fatiga visitante"},
        ]
        mod_res = apply_causal_graph_to_params(home, away, nodes, [])
        self.assertEqual(mod_res["applied_count"], 3)
        self.assertGreater(home.opponent_block_rate, 0.25)
        self.assertGreater(home.expected_corners, 6.0)
        self.assertLess(away.expected_goals, 1.95)

    def test_level_11_vendor_only_high_star_repos(self) -> None:
        vendor_dir = BASE_DIR / "vendor"
        allowed_1000plus = {
            "Agent-Reach",
            "caveman",
            "codegraph",
            "Continuous-Claude-v3",
            "graphify",
            "i-have-adhd",
            "ponytail",
            "rtk",
            "skills",
            "superpowers",
        }
        actual_dirs = {d.name for d in vendor_dir.iterdir() if d.is_dir()}
        self.assertEqual(actual_dirs, allowed_1000plus)

    def test_level_12_v34_bugfixes_and_langfuse_bridge(self) -> None:
        from pony_engine.langfuse_bridge import build_run_ingestion_batch
        from pony_engine.simulator_ft90 import apply_causal_graph_to_params

        # 1. Single-lock block rate + referee exclusion + NFKD + Altitude/Heat
        home = TeamParams(name="Mushuc Runa", expected_goals=1.45, expected_shots=13.0, opponent_block_rate=0.28)
        away = TeamParams(name="Delfín SC", expected_goals=1.05, expected_shots=9.5, opponent_block_rate=0.24)
        nodes = [
            {"node_id": "N_COACH_LOW_BLOCK", "node_type": "TACTICAL_SYSTEM", "label": "Bloque bajo visitante"},
            {"node_id": "N_DUEL_SHOT_BLOCK", "node_type": "TACTICAL_DUEL", "label": "Bloqueo central visitante"},
            {"node_id": "N_REFEREE_RIGOR", "node_type": "CONTEXT_REFEREE", "label": "Árbitro rigor en bloque medio"},
            {"node_id": "N_CONTEXT_DELFIN_FATIGUE", "node_type": "CONTEXT_RISK", "label": "Desgaste de Delfin en ascenso"},
            {"node_id": "N_CONTEXT_ALTITUDE_3250", "node_type": "CONTEXT_ENVIRONMENTAL", "label": "Altitud 3250 msnm Echaleche"},
        ]
        apply_causal_graph_to_params(home, away, nodes, [])
        # Block rate must only be incremented ONCE (0.28 + 0.054 <= 0.335), never double/triple counted
        self.assertLessEqual(home.opponent_block_rate, 0.336)
        # Altitude & Delfin fatigue must boost shots and reduce away expected goals
        self.assertGreater(home.expected_shots, 13.0)
        self.assertLess(away.expected_goals, 1.05)

        # 2. Trivial odds filter (<1.22) and Hard Orphan Veto in Top 3
        sim = simulate_fixture_ft90(home, away, n_sims=1000, seed=42)
        offers = [
            {"selection_key": "trivial_1x", "category_id": "02", "direction": "1x", "target": "match", "odds_decimal": 1.12, "settlement_period": "FT_90"},
            {"selection_key": "orphan_high", "category_id": "05", "direction": "under", "line": 3.5, "target": "match", "odds_decimal": 1.45, "settlement_period": "FT_90"},
            {"selection_key": "backed_1", "category_id": "08", "direction": "over", "line": 4.5, "target": "home", "odds_decimal": 1.55, "settlement_period": "FT_90"},
            {"selection_key": "backed_2", "category_id": "11", "direction": "over", "line": 11.5, "target": "home", "odds_decimal": 1.65, "settlement_period": "FT_90"},
            {"selection_key": "backed_3", "category_id": "09", "direction": "over", "line": 3.5, "target": "match", "odds_decimal": 1.60, "settlement_period": "FT_90"},
        ]
        eval_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in offers}
        g_sup = {
            "__meta__": {"has_shot_block_duel": True, "total_edges": 3},
            "backed_1": {"graph_support": 0.88, "two_hop_flow": 0.5, "n_edges": 2},
            "backed_2": {"graph_support": 0.87, "two_hop_flow": 0.4, "n_edges": 2},
            "backed_3": {"graph_support": 0.86, "two_hop_flow": 0.3, "n_edges": 1},
        }
        elig, rej = evaluate_universal_eligibility(offers, eval_map, {}, graph_support_by_node=g_sup)
        self.assertTrue(any(r["selection_key"] == "trivial_1x" and r["reason"] == "TRIVIAL_LOW_INFORMATION_LINE" for r in rej))
        sel_res = generate_comparisons_and_select_top3(elig, min_robustness_threshold=0.45)
        top_keys = [p["selection_key"] for p in sel_res["selected_picks"]]
        self.assertNotIn("orphan_high", top_keys)

        # 3. Langfuse OTLP v4 + Scores batch construction
        batch_info = build_run_ingestion_batch(
            {
                "run_id": "run_test_lf",
                "fixture_id": "fix_mushuc_runa_vs_delfin_sc_2026-11-09",
                "n_sims": 1000,
                "invariants_ok": True,
                "shrunk_lambda_home": 1.4,
                "shrunk_lambda_away": 0.9,
                "dixon_coles_rho": -0.07,
                "receipt_sha256": "1234567890abcdef",
                "selection_status": sel_res["status"],
                "selected_picks": sel_res["selected_picks"],
                "pareto_frontier_top8": sel_res["pareto_frontier_top8"],
                "dependency_matrix": sel_res["dependency_matrix"],
                "coverage_certificate": sel_res["coverage_certificate"],
                "god_nodes": [],
                "sheaf_contradictions": [],
            }
        )
        self.assertEqual(len(batch_info["trace_id"]), 32)
        self.assertEqual(len(batch_info["root_span_id"]), 16)
        self.assertGreaterEqual(batch_info["spans_count"], 10)
        self.assertGreaterEqual(batch_info["scores_count"], 13)
        self.assertIn("resourceSpans", batch_info["otlp_payload"])

    def test_level_13_v35_swarm_upgrades(self) -> None:
        from pony_engine.instinct_dream import compute_brier_and_logloss
        from pony_engine.langfuse_bridge import build_run_ingestion_batch
        from pony_engine.simulator_ft90 import apply_causal_graph_to_params
        from scripts.pony_mcp_server import validate_bundle_dict

        # 0. Phase 0-4 upgrades: Temporal-Core UNSPECIFIED & POST_KICKOFF_AUDIT + 40-market NOT_OFFERED_VERIFIED
        t_unspec = compute_temporal_context("2026-11-10T12:00:00Z", "UNSPECIFIED")
        self.assertEqual(t_unspec["temporal_regime"], "STANDARD_PRE_MATCH")
        self.assertEqual(t_unspec["recommended_xi_uncertainty_floor"], 0.065)

        t_post = compute_temporal_context("2026-11-10T16:00:00Z", "2026-11-10T14:00:00Z")
        self.assertEqual(t_post["temporal_regime"], "POST_KICKOFF_AUDIT")
        self.assertTrue(t_post.get("temporal_leakage_warning", False))

        inv_40 = build_default_40_inventory_status(
            [{"selection_key": "mkt_32_placeholder", "category_id": "32", "offer_status": "NOT_OFFERED_VERIFIED"}],
            verified_not_offered_categories=["33"],
        )
        cat_32 = next(x for x in inv_40 if x["category_id"] == "32")
        cat_33 = next(x for x in inv_40 if x["category_id"] == "33")
        self.assertEqual(cat_32["lines_count"], 0)
        self.assertEqual(cat_32["offer_status"], "NOT_OFFERED_VERIFIED")
        self.assertEqual(cat_33["lines_count"], 0)
        self.assertEqual(cat_33["offer_status"], "NOT_OFFERED_VERIFIED")

        # 1. Validate bundle monotonic odds check, epistemic_extracted_ratio, and 5-pillar deep dive
        bad_monotonic_bundle = {
            "fixture_id": "fix_mono",
            "home_params": {"name": "HomeFC", "expected_xg": 1.6, "sample_n": 8, "rest_days": 5},
            "away_params": {"name": "AwayFC", "expected_xg": 1.1, "sample_n": 8, "rest_days": 4},
            "nodes": [
                {"node_id": "N_REF", "node_type": "CONTEXT_REFEREE", "label": "Referee strict", "epistemic_tag": "EXTRACTED"},
                {"node_id": "N_TAC", "node_type": "TACTICAL", "label": "High press", "epistemic_tag": "INFERRED"},
            ],
            "causal_edges": [
                {"source": "N_REF", "target": "mkt_11_o11", "relation": "caused", "why": "Direct", "epistemic_tag": "EXTRACTED"}
            ],
            "offers": [
                {"selection_key": "mkt_11_o11", "category_id": "11", "direction": "over", "line": 11.5, "target": "home", "odds_decimal": 1.85, "settlement_period": "FT_90"},
                {"selection_key": "mkt_14_o13", "category_id": "14", "direction": "over", "line": 13.5, "target": "home", "odds_decimal": 1.65, "settlement_period": "FT_90"},
            ],
        }
        v_res = validate_bundle_dict(bad_monotonic_bundle)
        self.assertFalse(v_res["valid"])
        self.assertTrue(any("Non-monotonic OVER odds" in e for e in v_res["errors"]))
        self.assertAlmostEqual(v_res["epistemic_extracted_ratio"], 2 / 3, places=3)
        self.assertIn("deep_dive_5_pillars", v_res)
        self.assertTrue(v_res["deep_dive_5_pillars"]["coach_sample_ok"])
        self.assertTrue(v_res["deep_dive_5_pillars"]["xg_block_ok"])

        # 2. Verify Pareto 4D z-normalization, pareto_dominance_depth, 3-way POPCNT portfolio stats, and coupled collinearity guard
        home = TeamParams(
            name="Tecnico",
            expected_goals=1.55,
            expected_xg=1.50,
            expected_shots=14.5,
            expected_corners=5.8,
            player_profiles=[{"player": "Delgado", "share": 0.48, "sot_rate": 0.40}],
        )
        away = TeamParams(name="Manta", expected_goals=0.95, expected_xg=0.98, expected_shots=9.2, expected_corners=3.8)
        sim = simulate_fixture_ft90(home, away, n_sims=1200, seed=42)
        offers = [
            {"selection_key": "c_home_o4.5", "category_id": "08", "direction": "over", "line": 4.5, "target": "home", "odds_decimal": 1.62, "settlement_period": "FT_90", "tactical_support_score": 0.88},
            {"selection_key": "sh_home_o11.5", "category_id": "14", "direction": "over", "line": 11.5, "target": "home", "odds_decimal": 1.68, "settlement_period": "FT_90", "tactical_support_score": 0.87},
            {"selection_key": "sh_delgado_o2.5", "category_id": "17", "direction": "over", "line": 2.5, "target": "Delgado", "odds_decimal": 1.72, "settlement_period": "FT_90", "tactical_support_score": 0.86, "dnp_rule_verified": True},
            {"selection_key": "cards_tot_u4.5", "category_id": "09", "direction": "under", "line": 4.5, "target": "match", "odds_decimal": 1.60, "settlement_period": "FT_90", "tactical_support_score": 0.85},
        ]
        eval_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in offers}
        elig, _ = evaluate_universal_eligibility(offers, eval_map, {})
        sel_res = generate_comparisons_and_select_top3(elig, min_robustness_threshold=0.45)

        self.assertIn("portfolio_metrics", sel_res)
        pm = sel_res["portfolio_metrics"]
        self.assertGreater(pm["top3_joint_hit_prob"], 0.0)
        self.assertGreaterEqual(pm["top3_at_least_2_prob"], pm["top3_joint_hit_prob"])
        self.assertGreater(pm["portfolio_entropy_efficiency"], 0.0)
        self.assertGreater(pm["pareto_dominance_depth"], 0.0)
        for d in sel_res["dependency_matrix"]:
            if "phi_correlation" in d:
                self.assertLessEqual(abs(d["phi_correlation"]), 0.45)
                self.assertLessEqual(d["correlation_lift"], 1.35)

        # 3. Verify Brier Skill Score (BSS), ECE, and Langfuse v4 new portfolio & Grill-Me scores
        cal = compute_brier_and_logloss([
            {"probability": 0.80, "actual_outcome": 1.0},
            {"probability": 0.75, "actual_outcome": 1.0},
            {"probability": 0.70, "actual_outcome": 0.75},
        ])
        self.assertIn("brier_skill_score", cal)
        self.assertIn("ece", cal)
        self.assertGreater(cal["brier_skill_score"], 0.50)

        lf_batch = build_run_ingestion_batch(
            {
                "run_id": "run_test_v35",
                "fixture_id": "fix_tecnico_vs_manta",
                "n_sims": 1200,
                "invariants_ok": True,
                "shrunk_lambda_home": 1.5,
                "shrunk_lambda_away": 0.95,
                "dixon_coles_rho": -0.07,
                "receipt_sha256": "abcdef1234567890",
                "selection_status": sel_res["status"],
                "selected_picks": sel_res["selected_picks"],
                "pareto_frontier_top8": sel_res["pareto_frontier_top8"],
                "dependency_matrix": sel_res["dependency_matrix"],
                "portfolio_metrics": sel_res["portfolio_metrics"],
                "coverage_certificate": sel_res["coverage_certificate"],
                "god_nodes": [],
                "sheaf_contradictions": [],
            },
            bundle=bad_monotonic_bundle,
        )
        score_names = {s["body"]["name"] for s in lf_batch["batch"]}
        for expected_score in (
            "top3_joint_hit_prob",
            "top3_portfolio_entropy",
            "pareto_dominance_depth",
            "epistemic_extracted_ratio",
            "red_judge_verdict_score",
        ):
            self.assertIn(expected_score, score_names)


if __name__ == "__main__":
    unittest.main()
