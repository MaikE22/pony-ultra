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

    def test_40_of_40_non_colliding_alternative_lines(self) -> None:
        from pony_engine.catalog_40 import (
            CATALOG_BY_ID,
            generate_canonical_benchmark_offers,
        )
        from pony_engine.simulator_ft90 import (
            TeamParams,
            evaluate_offer_on_simulations,
            simulate_fixture_ft90,
        )
        from pony_engine.selector_k import evaluate_universal_eligibility

        home = TeamParams(name="AlphaFC", expected_goals=1.6, expected_shots=13.5, sot_accuracy_rate=0.36)
        away = TeamParams(name="BetaFC", expected_goals=1.1, expected_shots=10.5, sot_accuracy_rate=0.33)
        sim = simulate_fixture_ft90(home, away, n_sims=400, seed=11)
        existing_offers = [
            {
                "selection_key": "mkt_11_home_o13_5",
                "category_id": "11",
                "target": "home",
                "direction": "over",
                "line": 13.5,
                "settlement_period": "FT_90",
                "odds_decimal": 1.85,
                "supporting_node_ids": ["N1"],
            },
            {
                "selection_key": "mkt_12_away_o10_5",
                "category_id": "12",
                "target": "away",
                "direction": "over",
                "line": 10.5,
                "settlement_period": "FT_90",
                "odds_decimal": 1.90,
                "supporting_node_ids": ["N1"],
            },
            {
                "selection_key": "mkt_13_total_o23_5",
                "category_id": "13",
                "target": "match",
                "direction": "over",
                "line": 23.5,
                "settlement_period": "FT_90",
                "odds_decimal": 1.88,
                "supporting_node_ids": ["N1"],
            },
            {
                "selection_key": "mkt_18_home_sot_o4_5",
                "category_id": "18",
                "target": "home",
                "direction": "over",
                "line": 4.5,
                "settlement_period": "FT_90",
                "odds_decimal": 1.82,
                "supporting_node_ids": ["N1"],
            },
            {
                "selection_key": "mkt_19_away_sot_o3_5",
                "category_id": "19",
                "target": "away",
                "direction": "over",
                "line": 3.5,
                "settlement_period": "FT_90",
                "odds_decimal": 1.86,
                "supporting_node_ids": ["N1"],
            },
            {
                "selection_key": "mkt_20_total_sot_o8_5",
                "category_id": "20",
                "target": "match",
                "direction": "over",
                "line": 8.5,
                "settlement_period": "FT_90",
                "odds_decimal": 1.84,
                "supporting_node_ids": ["N1"],
            },
        ]
        all_cats = sorted(CATALOG_BY_ID.keys())
        present_cats = {o["category_id"] for o in existing_offers}
        missing = [c for c in all_cats if c not in present_cats]
        bench = generate_canonical_benchmark_offers(sim["records"], missing, existing_offers=existing_offers)
        full_offers = existing_offers + bench
        evaluated_map = {
            o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in full_offers
        }
        eligible, rejected = evaluate_universal_eligibility(full_offers, evaluated_map, {})
        dup_rej = [r for r in rejected if r.get("reason") == "DUPLICATE_ALTERNATIVE_LINE"]
        self.assertEqual(dup_rej, [])
        alt_cats = {o["category_id"] for o in full_offers if o["category_id"] in ("14", "15", "16", "21", "22", "23")}
        self.assertEqual(alt_cats, {"14", "15", "16", "21", "22", "23"})

    def test_inst_07_xg_divergence_guard(self) -> None:
        from pony_engine.simulator_ft90 import TeamParams, compute_shrunk_and_blended_lambda

        team = TeamParams(
            name="DivergentFC",
            expected_goals=0.75,
            expected_xg=2.04,
            sample_n=4,
            league_prior_goals=1.40,
            shrinkage_k=3.0,
        )
        # With inst_07_xg_divergence_guard: blend shifts to 75% xG / 25% goals and k <= 1.8
        # expected raw = 0.25*0.75 + 0.75*2.04 = 1.7175; shrunk with k=1.8: (4*1.7175 + 1.8*1.4)/(4+1.8) = 1.619
        lam = compute_shrunk_and_blended_lambda(team, shrinkage_k=None)
        self.assertGreater(lam, 1.55)
        self.assertLess(lam, 1.75)

    def test_inst_08_defensive_collapse_and_role_cap(self) -> None:
        from pony_engine.simulator_ft90 import (
            TeamParams,
            apply_causal_graph_to_params,
            simulate_fixture_ft90,
        )

        home = TeamParams(
            name="AttackersFC",
            expected_goals=1.60,
            expected_xg=1.60,
            expected_shots=15.0,
            sot_accuracy_rate=0.35,
            opponent_block_rate=0.32,
            player_profiles=[
                {"player": "FB Wingback", "role": "fb", "shots_per90": 1.2, "share": 0.30, "sot_rate": 0.45, "starter_confirmed": True, "expected_minutes": 90},
            ],
        )
        away = TeamParams(
            name="InjuredBacklineFC",
            expected_goals=1.00,
            expected_xg=1.00,
            expected_shots=10.0,
            sot_accuracy_rate=0.32,
            opponent_block_rate=0.22,
            player_profiles=[],
        )
        nodes = [
            {
                "node_id": "N_DEF_CRISIS_1",
                "node_type": "CONTEXT_RISK",
                "label": "InjuredBacklineFC 3_CBS_OUT DEF_CRISIS en zaga central",
                "epistemic_status": "EXTRACTED",
            },
            {
                "node_id": "N_DEF_CRISIS_2",
                "node_type": "CONTEXT_RISK",
                "label": "InjuredBacklineFC DEFENSIVE_COLLAPSE segunda alerta",
                "epistemic_status": "EXTRACTED",
            },
        ]
        apply_causal_graph_to_params(home, away, nodes, [])
        # Block rate reduced once (-0.04) and SOT accuracy boosted once (+0.025)
        self.assertAlmostEqual(home.opponent_block_rate, 0.28, places=3)
        self.assertAlmostEqual(home.sot_accuracy_rate, 0.375, places=3)

        sim_fb = simulate_fixture_ft90(home, away, n_sims=600, seed=19)
        home_am = TeamParams(
            name="AttackersFC",
            expected_goals=1.60,
            expected_xg=1.60,
            expected_shots=15.0,
            sot_accuracy_rate=0.35,
            opponent_block_rate=0.28,
            player_profiles=[
                {"player": "FB Wingback", "role": "am", "shots_per90": 1.2, "share": 0.30, "sot_rate": 0.45, "starter_confirmed": True, "expected_minutes": 90},
            ],
        )
        sim_am = simulate_fixture_ft90(home_am, away, n_sims=600, seed=19)
        fb_shots = sum(r["players"]["FB Wingback"][0] for r in sim_fb["records"]) / len(sim_fb["records"])
        am_shots = sum(r["players"]["FB Wingback"][0] for r in sim_am["records"]) / len(sim_am["records"])
        self.assertLess(fb_shots, am_shots)

    def test_5_script_halftime_kernel_and_card_overdispersion(self) -> None:
        from pony_engine.simulator_ft90 import TeamParams, simulate_fixture_ft90

        home = TeamParams(name="HeavyFavFC", expected_goals=2.3, expected_xg=2.3, expected_cards=2.2)
        away = TeamParams(name="UnderdogFC", expected_goals=0.8, expected_xg=0.8, expected_cards=2.6)
        sim = simulate_fixture_ft90(home, away, n_sims=800, seed=31)
        expected_scripts = {
            "0_0_DEADLOCK_SIEGE",
            "BALANCED_1_1_FRICTION",
            "HIGH_EVENT_DRAW_TRANSITION",
            "EARLY_BREAKTHROUGH_OPEN",
            "BLOWOUT_MERCY_THROTTLE",
        }
        self.assertEqual(set(sim["script_distribution"].keys()), expected_scripts)
        self.assertGreater(sim["script_distribution"]["BLOWOUT_MERCY_THROTTLE"], 0.0)
        cards = [r["cards_total"] for r in sim["records"]]
        mean_c = sum(cards) / len(cards)
        var_c = sum((c - mean_c) ** 2 for c in cards) / len(cards)
        # Gamma-Poisson card dispersion must exceed pure Binomial/Poisson variance (var > mean)
        self.assertGreater(var_c, mean_c)

    def test_cross_direction_sheaf_conflict_and_db_isolation(self) -> None:
        import os
        from pony_engine.hypergraph_db import get_default_db_path, open_connection

        with tempfile.TemporaryDirectory() as td:
            iso_db = Path(td) / "isolated.sqlite"
            old_env = os.environ.get("PONY_DB_PATH")
            os.environ["PONY_DB_PATH"] = str(iso_db)
            try:
                self.assertEqual(get_default_db_path(), iso_db)
                conn = open_connection()
                try:
                    db = PonyHypergraphDB()
                    self.assertEqual(db.db_path, iso_db)
                    with db._connect() as dconn:
                        dconn.execute(
                            "INSERT INTO fixtures(fixture_id, competition, season, home_team, away_team, kickoff_utc, created_at_utc) VALUES (?,?,?,?,?,?,?)",
                            ("fix_sheaf_cross", "UNL", "2026", "HomeFC", "AwayFC", "2026-11-13T19:45:00Z", "2026-11-13T18:00:00Z"),
                        )
                        dconn.execute(
                            "INSERT INTO runs(run_id, fixture_id, as_of_utc, dataset_kind, model_version, schema_version, seed, status) VALUES (?,?,?,?,?,?,?,?)",
                            ("run_sheaf_cross", "fix_sheaf_cross", "2026-11-13T18:00:00Z", "pre_match", "pony-3.6", "pony-3.6", 42, "INITIALIZED"),
                        )
                        dconn.commit()
                    loaded = db.load_graph_bundle(
                        fixture_id="fix_sheaf_cross",
                        run_id="run_sheaf_cross",
                        nodes=[
                            {"node_id": "N_A", "node_type": "TACTICAL_MECHANISM", "label": "AwayFC dominance", "epistemic_status": "EXTRACTED", "source_id": "fbref_src"},
                            {"node_id": "N_B", "node_type": "CONTEXT_RISK", "label": "HomeFC ah cover", "epistemic_status": "EXTRACTED", "source_id": "fbref_src"},
                        ],
                        edges=[
                            {"source": "N_A", "target": "mkt_06_away_ah_-1_5", "relation": "caused", "weight": 0.9, "epistemic_status": "EXTRACTED"},
                            {"source": "N_B", "target": "mkt_06_home_ah_1_75", "relation": "enabled", "weight": 0.85, "epistemic_status": "EXTRACTED"},
                        ],
                    )
                    self.assertGreaterEqual(loaded["sources_loaded"], 1)
                    contradictions = db.detect_sheaf_contradictions("fix_sheaf_cross", "run_sheaf_cross")
                    statuses = {c["target_node_id"]: c for c in contradictions}
                    self.assertIn("mkt_06_home_ah_1_75", statuses)
                    self.assertEqual(statuses["mkt_06_home_ah_1_75"]["status"], "CROSS_DIRECTION_SHEAF_CONFLICT")
                    self.assertGreaterEqual(statuses["mkt_06_home_ah_1_75"]["frustration_score"], 0.42)
                finally:
                    conn.close()
            finally:
                if old_env is None:
                    os.environ.pop("PONY_DB_PATH", None)
                else:
                    os.environ["PONY_DB_PATH"] = old_env

    def test_mcp_server_ensure_fresh_engine_modules_reloads_cleanly(self) -> None:
        import scripts.pony_mcp_server as mcp_srv

        mcp_srv._LAST_ENGINE_MTIME_NS = 0
        reloaded = mcp_srv._ensure_fresh_engine_modules()
        self.assertTrue(reloaded)
        self.assertGreater(mcp_srv._LAST_ENGINE_MTIME_NS, 0)
        # Immediate repeat check without disk edits must be a fast no-op
        self.assertFalse(mcp_srv._ensure_fresh_engine_modules())
        # Forced reload also succeeds cleanly
        self.assertTrue(mcp_srv._ensure_fresh_engine_modules(force=True))

    def test_def_crisis_node_no_double_xi_bump_and_trailing_pass_boost(self) -> None:
        from pony_engine.simulator_ft90 import (
            TeamParams,
            apply_causal_graph_to_params,
            simulate_fixture_ft90,
        )

        # Single defensive crisis node without fatigue keywords must NOT double-bump xi_uncertainty
        home = TeamParams(
            name="Perú",
            expected_goals=1.38,
            expected_xg=1.32,
            expected_shots=11.8,
            sot_accuracy_rate=0.355,
            opponent_block_rate=0.22,
            xi_uncertainty=0.03,
        )
        away = TeamParams(
            name="Bolivia",
            expected_goals=0.44,
            expected_xg=0.34,
            expected_shots=7.8,
            sot_accuracy_rate=0.34,
            opponent_block_rate=0.303,
            xi_uncertainty=0.04,
        )
        nodes = [
            {
                "node_id": "n_risk_bol_def_crisis_bajas",
                "node_type": "CONTEXT_RISK",
                "label": "Bolivia bajas centrales Haquin Gomez Maraude Medina y Viscarra; 15.75 tiros concedidos",
                "epistemic_status": "EXTRACTED",
            }
        ]
        audit = apply_causal_graph_to_params(home, away, nodes, [])
        self.assertEqual(audit["applied_count"], 1)
        self.assertAlmostEqual(away.xi_uncertainty, 0.055, places=4)
        self.assertAlmostEqual(away.expected_goals, 0.44, places=4)
        self.assertAlmostEqual(home.opponent_block_rate, 0.18, places=4)

        # Fatigue CONTEXT_RISK node without defensive collapse still triggers inst_04_multicomp_rest
        away_fat = TeamParams(name="Bolivia", expected_goals=0.80, xi_uncertainty=0.04)
        home_fat = TeamParams(name="Perú", expected_goals=1.40, xi_uncertainty=0.03)
        fat_nodes = [
            {
                "node_id": "n_risk_bol_fatigue_21d",
                "node_type": "CONTEXT_RISK",
                "label": "Bolivia fatiga calendario 21d viaje largo",
                "epistemic_status": "EXTRACTED",
            }
        ]
        audit_fat = apply_causal_graph_to_params(home_fat, away_fat, fat_nodes, [])
        self.assertEqual(audit_fat["applied_count"], 1)
        self.assertLess(away_fat.expected_goals, 0.80)
        self.assertAlmostEqual(away_fat.xi_uncertainty, 0.055, places=4)

        # Trailing volume boost increases away passes when home leads at halftime (diff_1 > 0)
        h_base = TeamParams(name="HomeFC", expected_goals=2.1, expected_xg=2.1, expected_shots=16.0, sot_accuracy_rate=0.45, expected_passes=420.0)
        a_low = TeamParams(name="AwayFC", expected_goals=0.5, expected_xg=0.5, expected_shots=8.0, expected_passes=380.0, trailing_volume_boost=1.12)
        a_high = TeamParams(name="AwayFC", expected_goals=0.5, expected_xg=0.5, expected_shots=8.0, expected_passes=380.0, trailing_volume_boost=1.42)
        sim_low = simulate_fixture_ft90(h_base, a_low, n_sims=1200, seed=77)
        sim_high = simulate_fixture_ft90(h_base, a_high, n_sims=1200, seed=77)
        self.assertTrue(sim_low["invariants_ok"])
        self.assertTrue(sim_high["invariants_ok"])
        trail_passes_low = [r["passes_a"] for r in sim_low["records"] if r["goals_h_1"] > r["goals_a_1"]]
        trail_passes_high = [r["passes_a"] for r in sim_high["records"] if r["goals_h_1"] > r["goals_a_1"]]
        self.assertGreater(len(trail_passes_low), 50)
        self.assertGreater(sum(trail_passes_high) / len(trail_passes_high), sum(trail_passes_low) / len(trail_passes_low))


class TestV36ForensicFixes(unittest.TestCase):
    """Regression suite covering v3.6 forensic engine, DB schema, selector, and bilingual fixes."""

    def test_team_params_coach_xga_and_opponent_defensive_blend(self) -> None:
        from pony_engine.simulator_ft90 import TeamParams, compute_shrunk_and_blended_lambda

        home = TeamParams(
            name="Norway",
            coach="Stale Solbakken",
            coach_tenure_matches=28,
            expected_goals=1.80,
            expected_xg=1.80,
            expected_xga=1.00,
            sample_n=8,
        )
        weak_def = TeamParams(name="WeakDef", expected_goals=0.90, expected_xga=2.40, sample_n=8)
        strong_def = TeamParams(name="StrongDef", expected_goals=0.90, expected_xga=0.60, sample_n=8)

        self.assertEqual(home.coach, "Stale Solbakken")
        self.assertEqual(home.coach_tenure_matches, 28)
        self.assertEqual(weak_def.expected_xga, 2.40)

        lam_base = compute_shrunk_and_blended_lambda(home)
        lam_vs_weak = compute_shrunk_and_blended_lambda(home, opponent=weak_def, def_weight=0.50)
        lam_vs_strong = compute_shrunk_and_blended_lambda(home, opponent=strong_def, def_weight=0.50)
        self.assertGreater(lam_vs_weak, lam_base)
        self.assertLess(lam_vs_strong, lam_base)

    def test_symmetric_rest_guard_and_fullbacks_def_crisis(self) -> None:
        from pony_engine.simulator_ft90 import TeamParams, apply_causal_graph_to_params

        h_sym = TeamParams(name="Portugal", expected_goals=2.0, xi_uncertainty=0.04, rest_days=3.0, matches_21d=5)
        a_sym = TeamParams(name="Dinamarca", expected_goals=1.4, xi_uncertainty=0.04, rest_days=3.0, matches_21d=5)
        bilat_node = [
            {
                "node_id": "n_risk_sym_rest",
                "node_type": "CONTEXT_RISK",
                "label": "Portugal vs Dinamarca desgaste simetrico 3d descanso",
            }
        ]
        mods = apply_causal_graph_to_params(h_sym, a_sym, nodes=bilat_node, edges=[])
        self.assertEqual(h_sym.expected_goals, 2.0)
        self.assertEqual(a_sym.expected_goals, 1.4)
        self.assertTrue(any("symmetric" in m.lower() for m in mods["modulations"]))

        h_cri = TeamParams(name="Norway", expected_goals=1.8, xi_uncertainty=0.04)
        a_cri = TeamParams(name="Wales", expected_goals=1.0, xi_uncertainty=0.04)
        fb_node = [
            {
                "node_id": "n_wales_fullbacks_out",
                "node_type": "CONTEXT_RISK",
                "label": "Wales bajas en ambos laterales fullbacks titulares fuera",
            }
        ]
        apply_causal_graph_to_params(h_cri, a_cri, nodes=fb_node, edges=[])
        self.assertGreater(h_cri.expected_goals, 1.8)
        self.assertGreater(a_cri.xi_uncertainty, 0.04)

    def test_bilingual_team_slug_date_window_and_composite_pk_no_node_theft(self) -> None:
        from pony_engine.team_aliases import canonical_team_slug

        self.assertEqual(canonical_team_slug("Dinamarca"), canonical_team_slug("Denmark"))
        self.assertEqual(canonical_team_slug("Noruega"), canonical_team_slug("Norway"))
        self.assertEqual(canonical_team_slug("Gales"), canonical_team_slug("Wales"))

        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "v36_composite_pk.sqlite"
            db = PonyHypergraphDB(db_path)

            r1 = db.init_fixture_and_run("Portugal", "Dinamarca", kickoff_utc="2026-11-14T23:30:00Z", seed=1)
            r2 = db.init_fixture_and_run("Portugal", "Denmark", kickoff_utc="2026-11-15T00:30:00Z", seed=2)
            self.assertEqual(r1["fixture_id"], r2["fixture_id"])

            r3 = db.init_fixture_and_run("Noruega", "Gales", kickoff_utc="2026-11-14T19:45:00Z", seed=3)
            self.assertNotEqual(r1["fixture_id"], r3["fixture_id"])

            db.load_graph_bundle(r1["fixture_id"], r1["run_id"], nodes=[{"node_id": "cat_01", "node_type": "MARKET_OUTCOME", "label": "POR-DEN 1X2"}], edges=[])
            db.load_graph_bundle(r3["fixture_id"], r3["run_id"], nodes=[{"node_id": "cat_01", "node_type": "MARKET_OUTCOME", "label": "NOR-WAL 1X2"}], edges=[])

            with db._connect() as conn:
                rows = conn.execute("SELECT fixture_id, label FROM nodes WHERE node_id = 'cat_01'").fetchall()
                labels_by_fix = {row["fixture_id"]: row["label"] for row in rows}
            self.assertEqual(len(labels_by_fix), 2)
            self.assertEqual(labels_by_fix[r1["fixture_id"]], "POR-DEN 1X2")
            self.assertEqual(labels_by_fix[r3["fixture_id"]], "NOR-WAL 1X2")

    def test_dedup_sig_multi_player_and_family_siblings_inheritance(self) -> None:
        from pony_engine.hypergraph_db import resolve_market_graph_support
        from pony_engine.simulator_ft90 import TeamParams, evaluate_offer_on_simulations, simulate_fixture_ft90

        h = TeamParams(
            name="Norway",
            expected_goals=2.0,
            expected_shots=15.0,
            sot_accuracy_rate=0.40,
            player_profiles=[
                {"player": "Erling Haaland", "role": "ST", "share": 0.30, "sot_rate": 0.48, "starter_confirmed": True},
                {"player": "Martin Odegaard", "role": "AM", "share": 0.20, "sot_rate": 0.42, "starter_confirmed": True},
            ],
        )
        a = TeamParams(name="Wales", expected_goals=0.9, expected_shots=9.0, sot_accuracy_rate=0.33)
        sim = simulate_fixture_ft90(h, a, n_sims=600, seed=42)

        o_haal = {"selection_key": "mkt_24_haaland_sot", "category_id": "24", "target": "home", "player_name": "Erling Haaland", "direction": "over", "line": 0.5, "odds_decimal": 1.45, "dnp_rule_verified": True}
        o_ode = {"selection_key": "mkt_24_odegaard_sot", "category_id": "24", "target": "home", "player_name": "Martin Odegaard", "direction": "over", "line": 0.5, "odds_decimal": 1.85, "dnp_rule_verified": True}
        sim_map = {
            o_haal["selection_key"]: evaluate_offer_on_simulations(o_haal, sim, h, a),
            o_ode["selection_key"]: evaluate_offer_on_simulations(o_ode, sim, h, a),
        }
        eligible, rejected = evaluate_universal_eligibility([o_haal, o_ode], sim_map, {})
        self.assertEqual(len(eligible), 2)
        self.assertEqual(len(rejected), 0)

        gmap = {"cat_01": {"graph_support": 0.80, "n_edges": 2}}
        inh = resolve_market_graph_support("mkt_02_1x", "02", "home", "1x", "goals_result", gmap)
        self.assertIsNotNone(inh)
        self.assertEqual(inh["support_source"], "family_inherited")
        self.assertAlmostEqual(inh["graph_support"], 0.72, places=4)

    def test_dnb_conditional_prob_unknown_player_guard_and_benchmark_isolation(self) -> None:
        from pony_engine.simulator_ft90 import TeamParams, evaluate_offer_on_simulations, simulate_fixture_ft90

        h = TeamParams(
            name="Home",
            expected_goals=1.4,
            expected_shots=13.0,
            expected_corners=5.5,
            expected_fouls=11.0,
            player_profiles=[{"player": "Real Striker", "role": "ST", "share": 0.25, "sot_rate": 0.45, "starter_confirmed": True}],
        )
        a = TeamParams(name="Away", expected_goals=1.1, expected_shots=10.0, expected_corners=4.5, expected_fouls=12.0)
        sim = simulate_fixture_ft90(h, a, n_sims=1200, seed=11)

        dnb = {"selection_key": "mkt_03_dnb_home", "category_id": "03", "target": "home", "direction": "home", "odds_decimal": 1.70}
        dnb_eval = evaluate_offer_on_simulations(dnb, sim, h, a)
        self.assertGreater(dnb_eval["push_probability"], 0.10)
        wins = sum(dnb_eval["hit_vector"])
        pushes = round(dnb_eval["push_probability"] * len(dnb_eval["hit_vector"]))
        expected_cond = wins / (len(dnb_eval["hit_vector"]) - pushes)
        self.assertAlmostEqual(dnb_eval["probability"], round(expected_cond, 4), places=3)

        ghost = {"selection_key": "mkt_24_ghost_sot", "category_id": "24", "target": "away", "player_name": "Retired Keeper", "direction": "over", "line": 0.5, "odds_decimal": 1.90, "dnp_rule_verified": True}
        ghost_eval = evaluate_offer_on_simulations(ghost, sim, h, a)
        self.assertEqual(ghost_eval["status"], "NO_DISPONIBLE")

        real_offers = [
            dnb,
            {"selection_key": "mkt_05_goals_over_1_5", "category_id": "05", "target": "total", "direction": "over", "line": 1.5, "odds_decimal": 1.35},
            {"selection_key": "mkt_07_corners_over_7_5", "category_id": "07", "target": "total", "direction": "over", "line": 7.5, "odds_decimal": 1.40},
            {"selection_key": "mkt_26_fouls_over_19_5", "category_id": "26", "target": "total", "direction": "over", "line": 19.5, "odds_decimal": 1.55},
        ]
        synth_not_offered = {
            "selection_key": "mkt_02_match_1x_bench",
            "category_id": "02",
            "target": "home",
            "direction": "1x",
            "odds_decimal": 1.25,
            "is_synthetic_benchmark": True,
            "is_not_offered_benchmark": True,
        }
        all_o = real_offers + [ghost, synth_not_offered]
        sim_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, h, a) for o in all_o}
        elig, rej = evaluate_universal_eligibility(all_o, sim_map, {})
        self.assertTrue(any(r["selection_key"] == "mkt_24_ghost_sot" and r["reason"] == "PLAYER_UNAVAILABLE_NO_DISPONIBLE" for r in rej))
        res = generate_comparisons_and_select_top3(elig, min_robustness_threshold=0.40)
        selected_keys = {p["selection_key"] for p in res["selected_picks"]}
        self.assertEqual(len(selected_keys), 3)
        self.assertNotIn("mkt_02_match_1x_bench", selected_keys)

    def test_goncalo_ramos_poacher_isolation_and_hook_gate_striker_cap(self) -> None:
        import json
        from pony_engine.simulator_ft90 import (
            apply_causal_graph_to_params,
            evaluate_offer_on_simulations,
            simulate_fixture_ft90,
            team_params_from_config,
        )

        local_bundle = BASE_DIR / "runs" / "run_20261114_50cac0015e" / "input_bundle.json"
        ci_bundle = BASE_DIR / "tests" / "fixtures" / "run_20261114_50cac0015e_bundle.json"
        bundle_path = local_bundle if local_bundle.exists() else ci_bundle
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as td:
            db = PonyHypergraphDB(Path(td) / "ramos_iso_test.sqlite")
            init_meta = db.init_fixture_and_run(
                home_team=bundle["home_params"]["name"],
                away_team=bundle["away_params"]["name"],
                competition="UEFA Nations League",
                kickoff_utc=bundle["kickoff_utc"],
                as_of_utc=bundle["as_of_utc"],
            )
            fixture_id = init_meta["fixture_id"]
            run_id = init_meta["run_id"]
            db.load_graph_bundle(
                fixture_id=fixture_id,
                run_id=run_id,
                nodes=bundle.get("nodes", []),
                edges=bundle.get("causal_edges", []),
                sources=bundle.get("sources", []) or [],
                observations=bundle.get("observations", []) or [],
            )
            contradictions_map = {c["target_node_id"]: c for c in db.detect_sheaf_contradictions(fixture_id, run_id)}
            graph_support_map = db.compute_market_graph_support(fixture_id, run_id)
            active_instincts = db.get_active_instincts()

        home, _ = team_params_from_config(bundle["home_params"])
        away, _ = team_params_from_config(bundle["away_params"])
        apply_causal_graph_to_params(
            home,
            away,
            nodes=bundle.get("nodes", []),
            edges=bundle.get("causal_edges", []),
            active_instincts=active_instincts,
        )
        self.assertTrue(home.wide_funnel_attack)
        # +0.055 from n_tac_den_midblock_transitions and -0.04 from n_ctx_denmark_christensen_out -> 0.255
        self.assertAlmostEqual(home.opponent_block_rate, 0.255, places=4)

        sim = simulate_fixture_ft90(home, away, n_sims=2000, seed=42, dixon_coles_rho=-0.09)
        offers = [o for o in bundle["offers"] if str(o.get("offer_status", "AVAILABLE")).upper() != "NOT_OFFERED_VERIFIED"]
        sim_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in offers}

        ramos_eval = sim_map["mkt_24_player_sot_ramos_over_0_5"]
        self.assertTrue(ramos_eval["poacher_isolation_risk"])
        self.assertLess(ramos_eval["probability"], 0.68)
        self.assertLess(ramos_eval["ci_95_low"], 0.52)

        eligible, _ = evaluate_universal_eligibility(offers, sim_map, contradictions_map, graph_support_map)
        res = generate_comparisons_and_select_top3(eligible, min_robustness_threshold=0.52)
        selected_keys = {p["selection_key"] for p in res["selected_picks"]}
        self.assertEqual(len(selected_keys), 3)
        self.assertNotIn("mkt_24_player_sot_ramos_over_0_5", selected_keys)
        eligible_by_key = {c["selection_key"]: c for c in eligible}
        self.assertTrue(eligible_by_key["mkt_24_player_sot_ramos_over_0_5"]["poacher_isolation_risk"])

        # Hard veto guard: even if an isolated non-PK #9 somehow reached the Top-8 frontier,
        # selector_k must still veto it when >=2 robust collective picks exist.
        boosted_ramos = dict(eligible_by_key["mkt_24_player_sot_ramos_over_0_5"])
        boosted_ramos.update(
            {
                "universal_robustness_score": 0.98,
                "tactical_support_score": 0.95,
                "ci_95_low": 0.72,
                "stress_test_survival": 0.95,
                "tail_safety": 0.90,
                "probability": 0.80,
            }
        )
        veto_res = generate_comparisons_and_select_top3(
            [c for c in eligible if c["selection_key"] != "mkt_24_player_sot_ramos_over_0_5"] + [boosted_ramos],
            min_robustness_threshold=0.52,
        )
        self.assertNotIn(
            "mkt_24_player_sot_ramos_over_0_5",
            {p["selection_key"] for p in veto_res["selected_picks"]},
        )
        self.assertTrue(
            any(
                "mkt_24_player_sot_ramos_over_0_5" in r and "poacher_isolation_risk=True" in r
                for r in veto_res["coverage_certificate"]["razones_y_limites"]
            )
        )

        # Pre-hook and MCP validator reject non-PK central striker share > 0.30 and warn when > 0.22
        cap_bad_bundle = {
            "fixture_id": "fix_striker_cap",
            "home_params": {
                "name": "HomeFC",
                "sample_n": 8,
                "expected_xg": 1.6,
                "rest_days": 5,
                "player_profiles": [
                    {"player": "Pure Poacher", "role": "striker", "share": 0.34, "penalty_taker": False, "starter_confirmed": True}
                ],
            },
            "away_params": {"name": "AwayFC", "sample_n": 8, "expected_xg": 1.1, "rest_days": 5, "player_profiles": []},
            "offers": [
                {"selection_key": "mkt_24_poacher_sot", "category_id": "24", "target": "home", "player_name": "Pure Poacher", "direction": "over", "line": 0.5, "odds_decimal": 1.50, "dnp_rule_verified": True}
            ],
        }
        ok_hook, msg_hook = hook_gate._validate_input_bundle_content(json.dumps(cap_bad_bundle))
        self.assertFalse(ok_hook)
        self.assertIn("0.30", msg_hook)
        mcp_bad = validate_bundle_dict(cap_bad_bundle)
        self.assertFalse(mcp_bad["valid"])
        self.assertTrue(any("0.30" in e for e in mcp_bad["errors"]))

        cap_bad_bundle["home_params"]["player_profiles"][0]["share"] = 0.27
        ok_warn_hook, _ = hook_gate._validate_input_bundle_content(json.dumps(cap_bad_bundle))
        self.assertTrue(ok_warn_hook)
        mcp_warn = validate_bundle_dict(cap_bad_bundle)
        self.assertTrue(mcp_warn["valid"])
        self.assertTrue(any("Poacher isolation risk" in w for w in mcp_warn["warnings"]))

        # Loophole fix (a): Degraded Run 2B (omit Ramos role & penalty_taker, remove n_tac_por_wide_funnel_corners)
        # still reconciles role="ST", penalty_taker=False and triggers poacher_isolation_risk + Top-3 exclusion.
        import copy

        degraded_bundle = copy.deepcopy(bundle)
        for p in degraded_bundle["home_params"]["player_profiles"]:
            if "ramos" in str(p.get("player", "")).lower():
                p.pop("role", None)
                p.pop("penalty_taker", None)
                p.pop("is_pk_taker", None)
                p.pop("fk_taker", None)
        degraded_nodes = [n for n in degraded_bundle.get("nodes", []) if n.get("node_id") != "n_tac_por_wide_funnel_corners"]
        degraded_edges = [
            e
            for e in degraded_bundle.get("causal_edges", [])
            if e.get("source_node_id") != "n_tac_por_wide_funnel_corners"
            and e.get("target_node_id") != "n_tac_por_wide_funnel_corners"
        ]
        degraded_bundle["nodes"] = degraded_nodes
        degraded_bundle["causal_edges"] = degraded_edges

        with tempfile.TemporaryDirectory() as td_deg:
            db_deg = PonyHypergraphDB(Path(td_deg) / "ramos_deg_test.sqlite")
            init_deg = db_deg.init_fixture_and_run(
                home_team=degraded_bundle["home_params"]["name"],
                away_team=degraded_bundle["away_params"]["name"],
                competition="UEFA Nations League",
                kickoff_utc=degraded_bundle["kickoff_utc"],
                as_of_utc=degraded_bundle["as_of_utc"],
            )
            db_deg.load_graph_bundle(
                fixture_id=init_deg["fixture_id"],
                run_id=init_deg["run_id"],
                nodes=degraded_nodes,
                edges=degraded_edges,
                sources=degraded_bundle.get("sources", []) or [],
                observations=degraded_bundle.get("observations", []) or [],
            )
            contradictions_deg = {
                c["target_node_id"]: c
                for c in db_deg.detect_sheaf_contradictions(init_deg["fixture_id"], init_deg["run_id"])
            }
            graph_support_deg = db_deg.compute_market_graph_support(init_deg["fixture_id"], init_deg["run_id"])
            instincts_deg = db_deg.get_active_instincts()

        home_deg, _ = team_params_from_config(degraded_bundle["home_params"])
        away_deg, _ = team_params_from_config(degraded_bundle["away_params"])
        apply_causal_graph_to_params(
            home_deg,
            away_deg,
            nodes=degraded_nodes,
            edges=degraded_edges,
            active_instincts=instincts_deg,
            set_piece_info=degraded_bundle.get("set_piece_gate") or degraded_bundle.get("set_piece_audit"),
        )
        ramos_prof_deg = next(
            p for p in home_deg.player_profiles if "ramos" in str(p.get("player", "")).lower()
        )
        self.assertEqual(ramos_prof_deg.get("role"), "ST")
        self.assertFalse(bool(ramos_prof_deg.get("penalty_taker", False)))

        sim_deg = simulate_fixture_ft90(home_deg, away_deg, n_sims=2000, seed=42, dixon_coles_rho=-0.09)
        offers_deg = [
            o for o in degraded_bundle["offers"] if str(o.get("offer_status", "AVAILABLE")).upper() != "NOT_OFFERED_VERIFIED"
        ]
        sim_map_deg = {o["selection_key"]: evaluate_offer_on_simulations(o, sim_deg, home_deg, away_deg) for o in offers_deg}
        ramos_eval_deg = sim_map_deg["mkt_24_player_sot_ramos_over_0_5"]
        self.assertTrue(ramos_eval_deg["poacher_isolation_risk"])
        self.assertLess(ramos_eval_deg["probability"], 0.68)
        self.assertLess(ramos_eval_deg["ci_95_low"], 0.52)

        eligible_deg, _ = evaluate_universal_eligibility(offers_deg, sim_map_deg, contradictions_deg, graph_support_deg)
        res_deg = generate_comparisons_and_select_top3(eligible_deg, min_robustness_threshold=0.52)
        self.assertNotIn("mkt_24_player_sot_ramos_over_0_5", {p["selection_key"] for p in res_deg["selected_picks"]})

        # Loophole fix (b): Pre-hook and MCP reject Pure Poacher (share=0.34, starter_confirmed=True)
        # both when penalty_taker is omitted (role="striker") and when both role and penalty_taker are omitted with PLAYER_ROLE node.
        omit_pk_bundle = copy.deepcopy(cap_bad_bundle)
        omit_pk_bundle["home_params"]["player_profiles"][0] = {
            "player": "Pure Poacher",
            "role": "striker",
            "share": 0.34,
            "starter_confirmed": True,
        }
        ok_omit_pk, msg_omit_pk = hook_gate._validate_input_bundle_content(json.dumps(omit_pk_bundle))
        self.assertFalse(ok_omit_pk)
        self.assertIn("0.30", msg_omit_pk)
        mcp_omit_pk = validate_bundle_dict(omit_pk_bundle)
        self.assertFalse(mcp_omit_pk["valid"])
        self.assertTrue(any("0.30" in e for e in mcp_omit_pk["errors"]))

        omit_both_bundle = copy.deepcopy(omit_pk_bundle)
        omit_both_bundle["home_params"]["player_profiles"][0] = {
            "player": "Pure Poacher",
            "share": 0.34,
            "starter_confirmed": True,
        }
        omit_both_bundle["nodes"] = [
            {
                "node_id": "n_player_poacher_9",
                "node_type": "PLAYER_ROLE",
                "label": "Pure Poacher (ST): referencia #9 central",
            }
        ]
        ok_omit_both, msg_omit_both = hook_gate._validate_input_bundle_content(json.dumps(omit_both_bundle))
        self.assertFalse(ok_omit_both)
        self.assertIn("0.30", msg_omit_both)
        mcp_omit_both = validate_bundle_dict(omit_both_bundle)
        self.assertFalse(mcp_omit_both["valid"])
        self.assertTrue(any("0.30" in e for e in mcp_omit_both["errors"]))

    def test_gk_saves_and_team_alias_target_resolution_and_settlement(self) -> None:
        from pony_engine.instinct_dream import _resolve_saves_stat
        from pony_engine.simulator_ft90 import TeamParams, evaluate_offer_on_simulations, simulate_fixture_ft90

        home = TeamParams(
            name="Austria",
            expected_goals=1.85,
            expected_xg=1.80,
            expected_shots=18.5,
            sot_accuracy_rate=0.38,
            opponent_block_rate=0.22,
            expected_corners=6.8,
            expected_fouls=11.0,
            expected_cards=1.9,
            player_profiles=[
                {"player": "Alexander Schlager", "role": "GK", "share": 0.01, "starter_confirmed": True},
                {"player": "Michael Gregoritsch", "role": "ST", "share": 0.21, "penalty_taker": True, "starter_confirmed": True},
            ],
        )
        away = TeamParams(
            name="Republic of Ireland",
            expected_goals=0.80,
            expected_xg=0.85,
            expected_shots=9.2,
            sot_accuracy_rate=0.33,
            opponent_block_rate=0.24,
            expected_corners=4.1,
            expected_fouls=11.5,
            expected_cards=2.2,
            player_profiles=[
                {"player": "Caoimhín Kelleher", "role": "GK", "share": 0.01, "starter_confirmed": True},
                {"player": "Troy Parrott", "role": "ST", "share": 0.24, "penalty_taker": True, "starter_confirmed": True},
            ],
        )
        sim = simulate_fixture_ft90(home, away, n_sims=600, seed=42)

        off_kelleher_player = {
            "selection_key": "mkt_25_saves_kelleher_over_3_5",
            "category_id": "25",
            "target": "player",
            "player_name": "Caoimhín Kelleher",
            "direction": "over",
            "line": 3.5,
            "odds_decimal": 1.85,
        }
        off_away_saves = {
            "selection_key": "mkt_25_saves_ireland_over_3_5",
            "category_id": "25",
            "target": "Ireland",
            "direction": "over",
            "line": 3.5,
            "odds_decimal": 1.85,
        }
        off_home_saves = {
            "selection_key": "mkt_25_saves_austria_over_2_5",
            "category_id": "25",
            "target": "Austria",
            "direction": "over",
            "line": 2.5,
            "odds_decimal": 1.85,
        }
        off_total_saves = {
            "selection_key": "mkt_25_saves_total_over_5_5",
            "category_id": "25",
            "target": "total",
            "direction": "over",
            "line": 5.5,
            "odds_decimal": 1.85,
        }
        res_k = evaluate_offer_on_simulations(off_kelleher_player, sim, home, away)
        res_ire = evaluate_offer_on_simulations(off_away_saves, sim, home, away)
        res_aut = evaluate_offer_on_simulations(off_home_saves, sim, home, away)
        res_tot = evaluate_offer_on_simulations(off_total_saves, sim, home, away)

        self.assertAlmostEqual(res_k["expected_stat"], res_ire["expected_stat"], places=3)
        self.assertGreater(res_k["expected_stat"], res_aut["expected_stat"])
        self.assertLess(res_k["expected_stat"], res_tot["expected_stat"])
        self.assertAlmostEqual(res_aut["expected_stat"] + res_k["expected_stat"], res_tot["expected_stat"], places=2)

        off_aut_corners = {
            "selection_key": "mkt_08_corners_austria_over_5_5",
            "category_id": "08",
            "target": "Austria",
            "direction": "over",
            "line": 5.5,
            "odds_decimal": 1.80,
        }
        res_cor_aut = evaluate_offer_on_simulations(off_aut_corners, sim, home, away)
        self.assertGreater(res_cor_aut["expected_stat"], 5.5)

        actuals = {
            "saves_h": 7,
            "saves_a": 7,
            "player_stats": {
                "Caoimhín Kelleher": {"position": "GK", "saves": 7},
                "Alexander Schlager": {"position": "GK", "saves": 7},
            },
        }
        self.assertEqual(
            _resolve_saves_stat("mkt_25_saves_kelleher_over_3_5", "Atajadas Caoimhín Kelleher Over 3.5", actuals),
            7.0,
        )


if __name__ == "__main__":
    unittest.main()
