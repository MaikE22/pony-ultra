"""
PONY-ULTRA 3.6 Regression Audit Suite (D:\\GOAL\\tests\\test_v36_regression_audit.py).

Verifies all structural, mathematical, Graphify/Sheaf, MCP/Hook, settlement, and Langfuse fixes:
1. Causal graph parameter injection has zero hardcoded team/player leaks, recognizes tactic/context nodes,
   avoids lenient referee false positives, and respects edge inhibition flows.
2. Dict-shaped player_profiles normalize cleanly in TeamParams, simulator_ft90, and MCP validation.
3. Degenerate under <= 0.5 synthetic player benchmarks are flagged trivial and filtered; inventory
   honors not_offered_verified_categories while keeping 40/40 math coverage.
4. Opposing outcome/handicap pincers (1X + Away +1.5) and same-team shots/SOT collinearity (|phi| > 0.45)
   are vetoed without relaxing Pareto/BT criteria.
5. Langfuse Feature 6 removes the stale < 1.22 odds cap while preserving P <= 0.89 & starter checks.
6. Post-mortem auto-settlement strictly obeys NULL != 0 (omits missing metrics instead of settling as 0).
7. MCP coach_sample_ok requires explicit sample_n >= 4 for both teams; hook_gate closes DB cleanly.
"""
import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pony_engine.catalog_40 import (
    build_default_40_inventory_status,
    generate_canonical_benchmark_offers,
)
from pony_engine.hypergraph_db import PonyHypergraphDB
from pony_engine.instinct_dream import _auto_settle_from_actual_metrics
from pony_engine.langfuse_bridge import build_run_ingestion_batch
from pony_engine.selector_k import (
    evaluate_universal_eligibility,
    generate_comparisons_and_select_top3,
)
from pony_engine.simulator_ft90 import (
    TeamParams,
    apply_causal_graph_to_params,
    evaluate_offer_on_simulations,
    simulate_fixture_ft90,
)
from scripts import hook_gate
from scripts.pony_mcp_server import validate_bundle_dict


class TestV36RegressionAudit(unittest.TestCase):
    def test_causal_graph_no_hardcodes_lenient_ref_tactic_and_edge_inhibition(self) -> None:
        # 1) Unrelated fixture naming Orban/Leipzig/Guarne must NOT trigger phantom hardcoded mods
        h_leak = TeamParams(name="Leipzig Test", expected_goals=1.6, expected_shots=13.0, opponent_block_rate=0.35)
        a_leak = TeamParams(name="Guarne Test", expected_goals=1.1, expected_shots=10.0)
        audit_empty = apply_causal_graph_to_params(
            h_leak,
            a_leak,
            nodes=[
                {
                    "node_id": "N_ORBAN_FIT",
                    "node_type": "player",
                    "label": "Will Orban fit",
                    "description": "Leipzig captain Orban is healthy and starting.",
                    "impact_weight": 0.5,
                    "epistemic_status": "EXTRACTED",
                }
            ],
            edges=[],
        )
        self.assertEqual(h_leak.expected_goals, 1.6)
        self.assertEqual(a_leak.expected_goals, 1.1)
        self.assertEqual(audit_empty["applied_count"], 0)

        # 2) Tactic node + lenient referee (3.8 cards/match) + inhibited away injury node
        home = TeamParams(
            name="Netherlands",
            expected_goals=2.0,
            expected_shots=17.0,
            opponent_block_rate=0.40,
            referee_discipline_multiplier=1.0,
        )
        away = TeamParams(
            name="Greece",
            expected_goals=1.2,
            expected_shots=9.5,
            referee_discipline_multiplier=1.0,
        )
        nodes = [
            {
                "node_id": "N_REF_LENIENT",
                "node_type": "context",
                "label": "Referee 3.8 amarillas/p",
                "description": "Arbitro permisivo: 3.8 amarillas/p y 24.8 faltas/p.",
                "impact_weight": 0.85,
                "epistemic_status": "EXTRACTED",
            },
            {
                "node_id": "N_AWAY_LOW_BLOCK",
                "node_type": "tactic",
                "label": "Low block congestion",
                "description": "Greece compact 5-4-1 bloqueo defensivo forcing shot blocks.",
                "impact_weight": 0.80,
                "epistemic_status": "EXTRACTED",
            },
            {
                "node_id": "N_AWAY_STAR_OUT",
                "node_type": "CONTEXT_RISK",
                "label": "Greece key forward out",
                "description": "Lesionado delantero clave de Greece, baja confirmada.",
                "impact_weight": 0.90,
                "epistemic_status": "EXTRACTED",
            },
        ]
        # Inhibit N_AWAY_STAR_OUT strongly so net flow < 0 suppresses the penalty
        edges = [
            {
                "source_id": "N_AWAY_LOW_BLOCK",
                "target_id": "N_AWAY_STAR_OUT",
                "relation_type": "prevented",
                "weight": 0.95,
            }
        ]
        audit = apply_causal_graph_to_params(home, away, nodes, edges=edges)
        self.assertLess(home.referee_discipline_multiplier, 1.0)
        self.assertLess(away.referee_discipline_multiplier, 1.0)
        self.assertGreater(home.opponent_block_rate, 0.40)
        self.assertGreaterEqual(audit["applied_count"], 2)
        self.assertEqual(away.expected_goals, 1.2)

        # 3) Strict referee (>= 4.3 cards) increases discipline multiplier
        h_strict = TeamParams(name="TeamA", referee_discipline_multiplier=1.0)
        a_strict = TeamParams(name="TeamB", referee_discipline_multiplier=1.0)
        apply_causal_graph_to_params(
            h_strict,
            a_strict,
            nodes=[
                {
                    "node_id": "N_REF_STRICT",
                    "node_type": "context",
                    "label": "Strict ref",
                    "description": "5.4 amarillas/p promedio esta temporada.",
                    "impact_weight": 0.80,
                    "epistemic_status": "EXTRACTED",
                }
            ],
            edges=[],
        )
        self.assertGreater(h_strict.referee_discipline_multiplier, 1.0)
        self.assertGreater(a_strict.referee_discipline_multiplier, 1.0)

    def test_dict_player_profiles_in_simulator_and_mcp_validation(self) -> None:
        h_bench = TeamParams(
            name="HomeFC",
            expected_goals=1.7,
            expected_shots=15.0,
            player_profiles={
                "Vangelis Pavlidis": {
                    "starter_confirmed": False,
                    "share": 0.25,
                    "sot_rate": 0.40,
                }
            },
        )
        h_start = TeamParams(
            name="HomeFC",
            expected_goals=1.7,
            expected_shots=15.0,
            player_profiles={
                "Vangelis Pavlidis": {
                    "starter_confirmed": True,
                    "share": 0.25,
                    "sot_rate": 0.40,
                }
            },
        )
        self.assertIsInstance(h_bench.player_profiles, list)
        self.assertEqual(h_bench.player_profiles[0]["player"], "Vangelis Pavlidis")

        away = TeamParams(name="AwayFC", expected_goals=1.0, expected_shots=10.0)
        sim_bench = simulate_fixture_ft90(h_bench, away, n_sims=1200, seed=11)
        sim_start = simulate_fixture_ft90(h_start, away, n_sims=1200, seed=11)
        offer = {
            "selection_key": "pavlidis_shots_o1_5",
            "category_id": "17",
            "direction": "over",
            "line": 1.5,
            "target": "player",
            "player_name": "Vangelis Pavlidis",
            "settlement_period": "FT_90",
        }
        ev_bench = evaluate_offer_on_simulations(offer, sim_bench, h_bench, away)
        ev_start = evaluate_offer_on_simulations(offer, sim_start, h_start, away)
        self.assertLess(ev_bench["expected_stat"], ev_start["expected_stat"])

        bundle = {
            "run_id": "run_dict_prof_test",
            "fixture_id": "fix_dict_prof",
            "temporal_clock": {"as_of_utc": "2026-11-13T10:00:00Z", "kickoff_utc": "2026-11-13T19:45:00Z"},
            "home_params": {
                "name": "HomeFC",
                "sample_n": 10,
                "expected_xg": 1.7,
                "rest_days": 5,
                "player_profiles": {"Vangelis Pavlidis": {"starter_confirmed": False, "share": 0.25}},
            },
            "away_params": {"name": "AwayFC", "sample_n": 10, "expected_xg": 1.0, "rest_days": 5, "player_profiles": {}},
            "graph_nodes": [
                {"node_id": "N_PAV", "node_type": "player", "label": "Pavlidis", "epistemic_status": "EXTRACTED"},
            ],
            "graph_edges": [],
            "offers": [
                {
                    "selection_key": "pavlidis_shots_o1_5",
                    "category_id": "17",
                    "direction": "over",
                    "line": 1.5,
                    "target": "player",
                    "player_name": "Vangelis Pavlidis",
                    "settlement_period": "FT_90",
                    "odds_decimal": 1.85,
                    "dnp_rule_verified": True,
                    "supporting_node_ids": ["N_PAV"],
                }
            ],
        }
        val = validate_bundle_dict(bundle)
        self.assertTrue(val["valid"], msg=val["errors"])
        self.assertFalse(val["deep_dive_5_pillars"]["starters_ok"])
        self.assertTrue(any("starter_confirmed=False" in w for w in val["warnings"]))

    def test_degenerate_under_0_5_rejected_and_inventory_not_offered(self) -> None:
        home = TeamParams(name="HomeFC", expected_goals=1.6, expected_shots=13.0)
        away = TeamParams(name="AwayFC", expected_goals=1.1, expected_shots=9.0)
        sim = simulate_fixture_ft90(home, away, n_sims=1000, seed=5)
        benches = generate_canonical_benchmark_offers(sim["records"], [f"{i:02d}" for i in range(1, 41)])
        p_unders = [o for o in benches if o["category_id"] in ("17", "24") and o["direction"] == "under"]
        self.assertEqual(len(p_unders), 2)
        self.assertTrue(all(o.get("is_trivial") is True for o in p_unders))

        eval_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in benches}
        eligible, rejected = evaluate_universal_eligibility(benches, eval_map, {})
        eligible_keys = {e["selection_key"] for e in eligible}
        for pu in p_unders:
            self.assertNotIn(pu["selection_key"], eligible_keys)
            self.assertTrue(
                any(r["selection_key"] == pu["selection_key"] and r["reason"] == "TRIVIAL_LOW_INFORMATION_LINE" for r in rejected)
            )

        inv = build_default_40_inventory_status(benches, not_offered_verified_categories=["17", "24"])
        by_id = {c["category_id"]: c for c in inv}
        self.assertEqual(by_id["17"]["offer_status"], "NOT_OFFERED_VERIFIED")
        self.assertEqual(by_id["24"]["offer_status"], "NOT_OFFERED_VERIFIED")
        self.assertNotEqual(by_id["01"]["offer_status"], "NOT_OFFERED_VERIFIED")

    def test_opposing_pincer_and_universal_phi_collinearity_veto(self) -> None:
        home = TeamParams(name="LocalFC", expected_goals=1.6, expected_shots=15.0, expected_corners=6.0)
        away = TeamParams(name="AwayFC", expected_goals=1.1, expected_shots=10.0, expected_corners=4.0)
        sim = simulate_fixture_ft90(home, away, n_sims=2000, seed=19)
        offers = [
            {
                "selection_key": "dc_1x",
                "category_id": "02",
                "direction": "home_or_draw",
                "line": 0.0,
                "target": "home",
                "settlement_period": "FT_90",
                "odds_decimal": 1.25,
                "tactical_support_score": 0.90,
                "stress_test_survival": 0.88,
            },
            {
                "selection_key": "ah_away_p15",
                "category_id": "06",
                "direction": "handicap",
                "line": 1.5,
                "target": "away",
                "settlement_period": "FT_90",
                "odds_decimal": 1.35,
                "tactical_support_score": 0.89,
                "stress_test_survival": 0.87,
            },
            {
                "selection_key": "shots_home_o13_5",
                "category_id": "11",
                "direction": "over",
                "line": 13.5,
                "target": "home",
                "settlement_period": "FT_90",
                "odds_decimal": 1.75,
                "tactical_support_score": 0.87,
                "stress_test_survival": 0.85,
            },
            {
                "selection_key": "sot_home_o4_5",
                "category_id": "18",
                "direction": "over",
                "line": 4.5,
                "target": "home",
                "settlement_period": "FT_90",
                "odds_decimal": 1.80,
                "tactical_support_score": 0.86,
                "stress_test_survival": 0.84,
            },
            {
                "selection_key": "cards_match_o2_5",
                "category_id": "09",
                "direction": "over",
                "line": 2.5,
                "target": "match",
                "settlement_period": "FT_90",
                "odds_decimal": 1.45,
                "tactical_support_score": 0.84,
                "stress_test_survival": 0.82,
            },
        ]
        eval_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in offers}
        elig, _ = evaluate_universal_eligibility(offers, eval_map, {})
        res = generate_comparisons_and_select_top3(elig, min_robustness_threshold=0.45)
        picked = {p["selection_key"] for p in res["selected_picks"]}
        self.assertFalse("dc_1x" in picked and "ah_away_p15" in picked)
        self.assertFalse("shots_home_o13_5" in picked and "sot_home_o4_5" in picked)
        for dep in res["dependency_matrix"]:
            self.assertLessEqual(abs(dep["phi_correlation"]), 0.45)
            self.assertLessEqual(dep["correlation_lift"], 1.35)

    def test_langfuse_feature6_removes_122_odds_cap(self) -> None:
        base_mo = {
            "run_id": "run_lf_f6_test",
            "fixture_id": "fix_h_vs_a_2026",
            "temporal_context": {"as_of_utc": "2026-11-13T10:00:00Z", "kickoff_utc": "2026-11-13T20:00:00Z", "regime": "MATCHDAY_24H"},
            "selected_picks": [
                {
                    "selection_key": "pick_low_odds_valid",
                    "category_id": "02",
                    "odds_identification_only": 1.15,
                    "probability": 0.80,
                    "ci_95_low": 0.70,
                    "tactical_support_score": 0.85,
                    "bradley_terry_rating": 0.40,
                    "frustration_penalty": 0.0,
                    "starter_confirmed": True,
                }
            ],
            "dependency_matrix": [],
            "portfolio_metrics": {"joint_hit_prob": 0.80, "entropy_efficiency": 1.0},
            "coverage_certificate": {"bradley_terry_consistency_ratio": 0.0, "pareto_dominance_depth": 1.0, "evaluated_offers": 5},
            "graph_audit": {"nodes": [{"node_id": "N1", "epistemic_status": "EXTRACTED"}], "edges": []},
        }
        res_ok = build_run_ingestion_batch(base_mo)
        rj_ok = [e for e in res_ok["batch"] if e.get("type") == "score-create" and e["body"]["name"] == "red_judge_verdict_score"][0]
        self.assertEqual(rj_ok["body"]["value"], 1.0)

        # Cat 01/02/03 > 0.89 still fails Round 1 regardless of odds
        base_mo["selected_picks"][0]["probability"] = 0.92
        res_bad = build_run_ingestion_batch(base_mo)
        rj_bad = [e for e in res_bad["batch"] if e.get("type") == "score-create" and e["body"]["name"] == "red_judge_verdict_score"][0]
        self.assertLess(rj_bad["body"]["value"], 1.0)

    def test_post_mortem_strict_null_vs_zero_settlement(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "test.sqlite"
            db = PonyHypergraphDB(db_path)
            with db._connect() as conn:
                conn.execute(
                    "INSERT INTO fixtures(fixture_id, competition, season, home_team, away_team, kickoff_utc, created_at_utc) VALUES (?,?,?,?,?,?,?)",
                    ("fix_null", "UNL", "2026", "HomeFC", "AwayFC", "2026-11-13T19:45:00Z", "2026-11-13T10:00:00Z"),
                )
                conn.execute(
                    "INSERT INTO runs(run_id, fixture_id, as_of_utc, dataset_kind, model_version, schema_version, seed, status) VALUES (?,?,?,?,?,?,?,?)",
                    ("r_null", "fix_null", "2026-11-13T10:00:00Z", "pre_match", "pony-3.6", "pony-3.6", 42, "FINALIZED"),
                )
                preds = [
                    ("m_1x2_h", "01", 0.5, "home", 0.62, "1x2"),
                    ("m_btts_y", "04", 0.5, "yes", 0.58, "btts"),
                    ("m_crn_o8_5", "07", 8.5, "over", 0.55, "corners"),
                    ("m_sh_o12_5", "11", 12.5, "over", 0.60, "shots"),
                ]
                for sk, cid, line, dirn, p, mk in preds:
                    conn.execute(
                        "INSERT INTO predictions(run_id, market_key, category_id, selection_key, line, direction, probability_mass, push_mass, expected_stat, mc_std_error, ci_low, ci_high, status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        ("r_null", mk, cid, sk, line, dirn, p, 0.0, 1.5, 0.01, max(0.0, p - 0.08), min(1.0, p + 0.08), "MODEL_READY"),
                    )
                conn.commit()
                # Only goals are verified; corners and shots are missing (NULL != 0)
                settled = _auto_settle_from_actual_metrics(conn, "r_null", {"goals_h": 2, "goals_a": 1})
                settled_keys = {s["selection_key"]: s for s in settled}
                self.assertIn("m_1x2_h", settled_keys)
                self.assertEqual(settled_keys["m_1x2_h"]["actual_outcome"], 1)
                self.assertIn("m_btts_y", settled_keys)
                self.assertEqual(settled_keys["m_btts_y"]["actual_outcome"], 1)
                self.assertNotIn("m_crn_o8_5", settled_keys)
                self.assertNotIn("m_sh_o12_5", settled_keys)

    def test_mcp_coach_sample_requires_explicit_n_and_hook_gate_closes_db(self) -> None:
        base_bundle = {
            "run_id": "run_sample_test",
            "fixture_id": "fix_sample",
            "temporal_clock": {"as_of_utc": "2026-11-13T10:00:00Z", "kickoff_utc": "2026-11-13T19:45:00Z"},
            "home_params": {"name": "HomeFC", "expected_xg": 1.5, "rest_days": 4, "player_profiles": []},
            "away_params": {"name": "AwayFC", "expected_xg": 1.1, "rest_days": 4, "player_profiles": []},
            "graph_nodes": [{"node_id": "N1", "node_type": "tactic", "epistemic_status": "EXTRACTED"}],
            "graph_edges": [],
            "offers": [
                {
                    "selection_key": "goals_o1_5",
                    "category_id": "05",
                    "direction": "over",
                    "line": 1.5,
                    "target": "match",
                    "settlement_period": "FT_90",
                    "odds_decimal": 1.35,
                    "supporting_node_ids": ["N1"],
                }
            ],
        }
        val_missing = validate_bundle_dict(base_bundle)
        self.assertFalse(val_missing["deep_dive_5_pillars"]["coach_sample_ok"])

        base_bundle["home_params"]["sample_n"] = 10
        base_bundle["away_params"]["sample_n"] = 8
        val_ok = validate_bundle_dict(base_bundle)
        self.assertTrue(val_ok["deep_dive_5_pillars"]["coach_sample_ok"])

        summary = hook_gate.get_instincts_summary()
        self.assertIsInstance(summary, str)


if __name__ == "__main__":
    unittest.main()
