"""
Comprehensive regression suite for all PONY-ULTRA 3.6 forensic & mathematical fixes.
Strictly isolated (temp PONY_DB_PATH, 100% mocked network, zero mutation of production SQLite).
"""
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pony_engine import langfuse_bridge
from pony_engine.hypergraph_db import PonyHypergraphDB, _assign_tactical_communities
from pony_engine.instinct_dream import (
    _auto_settle_from_actual_metrics,
    record_post_mortem_and_dream,
)
from pony_engine.selector_k import (
    _compute_joint_stats,
    evaluate_universal_eligibility,
    fit_bradley_terry_mle,
    generate_comparisons_and_select_top3,
)
from pony_engine.simulator_ft90 import (
    TeamParams,
    _extract_player_clauses,
    _normalize_player_slug,
    apply_causal_graph_to_params,
    compute_effective_team_shots,
    evaluate_offer_on_simulations,
    simulate_fixture_ft90,
)
from pony_engine.team_aliases import canonical_team_slug, fold_identifier
from scripts.hook_gate import _validate_input_bundle_content
from scripts.pony_mcp_server import validate_bundle_dict


class TestAuditFixesV36(unittest.TestCase):
    def test_unicode_transliteration_and_club_aliases(self) -> None:
        self.assertEqual(fold_identifier("Martin Ødegaard"), "martin odegaard")
        self.assertEqual(_normalize_player_slug("Łukasz Fabiański"), "lukasz fabianski")
        self.assertEqual(_normalize_player_slug("Weiß / Ægir"), "weiss aegir")
        self.assertEqual(canonical_team_slug("1. FC Köln"), "fc_koln")
        self.assertEqual(canonical_team_slug("Cologne"), "fc_koln")

    def test_ah_quarter_line_half_win_mask_keeps_conditional_prob_le_1(self) -> None:
        home = TeamParams(name="HomeFC", expected_goals=1.4, expected_shots=12.0)
        away = TeamParams(name="AwayFC", expected_goals=1.1, expected_shots=10.0)
        sim = simulate_fixture_ft90(home, away, n_sims=2000, seed=42)
        ah_p25 = evaluate_offer_on_simulations(
            {"selection_key": "ah_home_p25", "category_id": "06", "target": "home", "direction": "handicap", "line": 0.25},
            sim,
            home,
            away,
        )
        u25 = evaluate_offer_on_simulations(
            {"selection_key": "goals_u25", "category_id": "05", "target": "match", "direction": "under", "line": 2.5},
            sim,
            home,
            away,
        )
        self.assertEqual(ah_p25["n_sims"], 2000)
        self.assertGreater(ah_p25["half_win_mask"].bit_count(), 0)
        self.assertEqual(ah_p25["hit_mask"] & ah_p25["half_win_mask"], 0)
        js = _compute_joint_stats(ah_p25, u25)
        self.assertIsNotNone(js)
        self.assertLessEqual(js["p_b_given_a"], 1.0)
        self.assertGreaterEqual(js["phi"], -1.0)
        self.assertLessEqual(js["phi"], 1.0)

    def test_shared_token_ireland_disambiguation_and_cat02_variants(self) -> None:
        home = TeamParams(name="Northern Ireland", expected_goals=1.3, expected_shots=11.0)
        away = TeamParams(name="Republic of Ireland", expected_goals=1.0, expected_shots=9.5)
        sim = simulate_fixture_ft90(home, away, n_sims=1000, seed=7)
        ni_ah = evaluate_offer_on_simulations(
            {"selection_key": "mkt_06_ah_northern_ireland_-0.5", "category_id": "06", "target": "match", "direction": "handicap", "line": -0.5},
            sim,
            home,
            away,
        )
        roi_ah = evaluate_offer_on_simulations(
            {"selection_key": "mkt_06_ah_republic_of_ireland_0.5", "category_id": "06", "target": "match", "direction": "handicap", "line": 0.5},
            sim,
            home,
            away,
        )
        ambig = evaluate_offer_on_simulations(
            {"selection_key": "mkt_06_ah_ireland_-0.5", "category_id": "06", "target": "match", "direction": "handicap", "line": -0.5},
            sim,
            home,
            away,
        )
        dc_1x = evaluate_offer_on_simulations(
            {"selection_key": "mkt_02_1x", "category_id": "02", "target": "match", "direction": "home_or_draw"},
            sim,
            home,
            away,
        )
        self.assertEqual(ni_ah["status"], "OK")
        self.assertEqual(roi_ah["status"], "OK")
        self.assertAlmostEqual(ni_ah["probability"] + roi_ah["probability"], 1.0, places=3)
        self.assertEqual(ambig["status"], "NO_DISPONIBLE")
        self.assertGreater(dc_1x["probability"], 0.50)

    def test_player_sot_low_bias_and_list_profile_normalization(self) -> None:
        home = TeamParams(
            name="Home",
            expected_goals=2.1,
            expected_shots=15.0,
            sot_accuracy_rate=0.40,
            player_profiles=[
                {"player_name": "Aaron", "shots_per90": 3.0, "sot_per90": 1.2, "starter_projected": True},
                {"name": "Zack", "shots_per90": 3.0, "sot_per90": 1.2, "starter_projected": True},
            ],
        )
        away = TeamParams(
            name="Away",
            expected_goals=0.8,
            expected_shots=9.0,
            player_profiles=[{"player_name": "GK Away", "role": "GK", "starter_confirmed": False}],
        )
        self.assertEqual(home.player_profiles[0]["player"], "Aaron")
        self.assertIn("sot_rate", home.player_profiles[0])
        sim = simulate_fixture_ft90(home, away, n_sims=4000, seed=11)
        sh_a = sum(r["players"]["Aaron"][0] for r in sim["records"]) / 4000.0
        sot_a = sum(r["players"]["Aaron"][1] for r in sim["records"]) / 4000.0
        sot_z = sum(r["players"]["Zack"][1] for r in sim["records"]) / 4000.0
        bias = (sot_a / (sh_a * 0.40)) - 1.0
        self.assertLess(abs(bias), 0.05, f"Excessive player SOT bias={bias:.3f}")
        self.assertLess(abs(sot_a - sot_z), 0.06)

        gk_eval = evaluate_offer_on_simulations(
            {"selection_key": "gk_away_saves", "category_id": "25", "target": "away", "direction": "over", "line": 3.5},
            sim,
            home,
            away,
        )
        self.assertFalse(gk_eval["starter_confirmed"])

    def test_effective_shots_smooth_monotone_and_h5_away_lead_not_adverse(self) -> None:
        opp = TeamParams(name="Opp", expected_xga=0.75, possession_share=0.62)
        s6 = compute_effective_team_shots(TeamParams(name="T", expected_shots=16.0, sample_n=6), opp)
        s7 = compute_effective_team_shots(TeamParams(name="T", expected_shots=16.0, sample_n=7), opp)
        self.assertLess(abs(s7 - s6), 0.35)
        vals = [
            compute_effective_team_shots(TeamParams(name="T", expected_shots=x, possession_share=0.38, field_tilt=0.35), opp)
            for x in (9.5, 11.6, 13.0, 14.5, 16.0)
        ]
        self.assertEqual(vals, sorted(vals))
        self.assertTrue(all(vals[i] < vals[i + 1] for i in range(len(vals) - 1)))

        # Verify H5 does not count Away 2-0 HT lead as adverse for Away -1.5
        fake_records = [{"tempo": 1.0, "goals_h_1": 0, "goals_a_1": 2, "goals_h": 0, "goals_a": 2, "goal_diff": -2} for _ in range(30)]
        ev_ah = evaluate_offer_on_simulations(
            {"selection_key": "away_ah_m15", "category_id": "06", "target": "away", "direction": "handicap", "line": -1.5},
            {"records": fake_records},
            TeamParams(name="Home"),
            TeamParams(name="Away"),
        )
        self.assertEqual(ev_ah["computed_stress_survival"], 0.96)

    def test_clause_extraction_word_boundaries_and_negations(self) -> None:
        clauses = _extract_player_clauses(
            "Bernardo Silva (AM) genera juego interior ; Rival Player",
            "BERNARDO SILVA",
            "SILVA",
            ["SILVA", "AM"],
        )
        self.assertTrue(any("(AM)" in c for c in clauses))

        h = TeamParams(name="Inter", opponent_block_rate=0.20, referee_discipline_multiplier=1.0)
        a = TeamParams(name="Milan", opponent_block_rate=0.20, referee_discipline_multiplier=1.0)
        apply_causal_graph_to_params(
            h,
            a,
            nodes=[
                {"node_id": "N_TACTIC_INTERIOR", "node_type": "TACTIC", "label": "Juego interior ordenado"},
                {"node_id": "N_NO_BLOCK_AWAY", "node_type": "TACTIC", "label": "Sin bloque bajo visitante"},
                {"node_id": "N_REF_STRICT", "node_type": "REFEREE", "label": "Arbitro no permisivo 4.8 tarjetas"},
            ],
            edges=[],
        )
        self.assertEqual(a.opponent_block_rate, 0.20)
        self.assertGreater(h.referee_discipline_multiplier, 1.0)

    def test_selector_inst11_pareto_isolation_period_and_bt_ties(self) -> None:
        # BT_CR == 0 on exact ties
        _, cr = fit_bradley_terry_mle(
            [
                {"selection_key": f"k{i}", "ci_95_low": 0.70, "tactical_support_score": 0.80, "tail_safety": 0.75, "stress_test_survival": 0.75, "frustration_penalty": 0.0, "universal_robustness_score": 0.75}
                for i in range(4)
            ]
        )
        self.assertEqual(cr, 0.0)

        # Period "1T" rejected even without settlement_period
        home = TeamParams(name="H", expected_goals=2.2, expected_shots=17.0, expected_corners=6.5)
        away = TeamParams(name="A", expected_goals=0.8, expected_shots=8.0, expected_corners=3.5)
        sim = simulate_fixture_ft90(home, away, n_sims=1000, seed=5)
        offers = [
            {"selection_key": "shots_o11_5", "category_id": "11", "direction": "over", "line": 11.5, "target": "home", "period": "FT_90", "tactical_support_score": 0.85},
            {"selection_key": "bad_1t_goals", "category_id": "05", "direction": "over", "line": 1.5, "target": "match", "period": "1T", "tactical_support_score": 0.85},
        ]
        eval_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in offers}
        elig, rej = evaluate_universal_eligibility(offers, eval_map, {})
        self.assertTrue(any(r["selection_key"] == "bad_1t_goals" and r["reason"] == "FORBIDDEN_PERIOD_NOT_FT90" for r in rej))
        shots_c = next(e for e in elig if e["selection_key"] == "shots_o11_5")
        self.assertFalse(shots_c["market_line_divergence_warn"])
        self.assertEqual(shots_c["market_divergence_penalty"], 0.0)

        # Synthetic NOT_OFFERED benchmark must not block real GK Cat 25 from family Pareto optimality
        synth_gk = {
            "selection_key": "bench_gk_away",
            "category_id": "25",
            "canonical_family": "saves",
            "target": "away",
            "player_name": "Bench GK",
            "direction": "over",
            "line": 2.5,
            "probability": 0.90,
            "ci_95_low": 0.86,
            "tactical_support_score": 0.90,
            "tail_safety": 0.90,
            "stress_test_survival": 0.90,
            "frustration_penalty": 0.0,
            "universal_robustness_score": 0.89,
            "is_not_offered_benchmark": True,
            "is_synthetic_benchmark": True,
            "hit_mask": (1 << 8) - 1,
            "n_sims": 8,
        }
        real_gk = {
            "selection_key": "real_gk_home",
            "category_id": "25",
            "canonical_family": "saves",
            "target": "home",
            "player_name": "Real GK",
            "direction": "over",
            "line": 2.5,
            "probability": 0.72,
            "ci_95_low": 0.65,
            "tactical_support_score": 0.80,
            "tail_safety": 0.72,
            "stress_test_survival": 0.72,
            "frustration_penalty": 0.0,
            "universal_robustness_score": 0.72,
            "hit_mask": 0b11111000,
            "n_sims": 8,
        }
        real_c1 = {
            "selection_key": "real_corners_o75",
            "category_id": "07",
            "canonical_family": "corners",
            "target": "match",
            "direction": "over",
            "line": 7.5,
            "probability": 0.75,
            "ci_95_low": 0.68,
            "tactical_support_score": 0.82,
            "tail_safety": 0.74,
            "stress_test_survival": 0.74,
            "frustration_penalty": 0.0,
            "universal_robustness_score": 0.74,
            "hit_mask": 0b10101111,
            "n_sims": 8,
        }
        real_c2 = {
            "selection_key": "real_cards_o35",
            "category_id": "09",
            "canonical_family": "cards",
            "target": "match",
            "direction": "over",
            "line": 3.5,
            "probability": 0.71,
            "ci_95_low": 0.64,
            "tactical_support_score": 0.79,
            "tail_safety": 0.70,
            "stress_test_survival": 0.71,
            "frustration_penalty": 0.0,
            "universal_robustness_score": 0.71,
            "hit_mask": 0b01011101,
            "n_sims": 8,
        }
        sel_res = generate_comparisons_and_select_top3([synth_gk, real_gk, real_c1, real_c2], min_robustness_threshold=0.50)
        top_keys = [p["selection_key"] for p in sel_res["selected_picks"]]
        self.assertIn("real_gk_home", top_keys)
        self.assertNotIn("bench_gk_away", top_keys)

    def test_hook_gate_and_mcp_validation_strictness(self) -> None:
        bad_none = {
            "fixture_id": "fix_x",
            "home_params": {"name": "H", "player_profiles": None},
            "away_params": {"name": "A", "player_profiles": []},
            "offers": [],
        }
        ok_none, _ = _validate_input_bundle_content(json.dumps(bad_none))
        self.assertTrue(ok_none)

        fake_player_bundle = {
            "fixture_id": "fix_x",
            "home_params": {"name": "H", "player_profiles": [{"player_name": "Real Player", "share": 0.25, "role": "ST"}]},
            "away_params": {"name": "A", "player_profiles": []},
            "offers": [
                {"selection_key": "fake_s", "category_id": "17", "target": "player", "player_name": "Invented Ghost", "direction": "over", "line": 1.5, "settlement_period": "FT_90", "odds_decimal": 1.85},
            ],
        }
        ok_fake, _ = _validate_input_bundle_content(json.dumps(fake_player_bundle))
        self.assertFalse(ok_fake)

        bad_period_bundle = {
            "fixture_id": "fix_x",
            "home_params": {"name": "H", "player_profiles": []},
            "away_params": {"name": "A", "player_profiles": []},
            "offers": [
                {"selection_key": "half_goals", "category_id": "05", "target": "match", "direction": "over", "line": 0.5, "period": "1T", "odds_decimal": 1.40},
            ],
        }
        ok_1t, _ = _validate_input_bundle_content(json.dumps(bad_period_bundle))
        self.assertFalse(ok_1t)
        mcp_res = validate_bundle_dict(
            {
                "fixture_id": "fix_y",
                "home_params": {"name": "H", "sample_n": 8},
                "away_params": {"name": "A", "sample_n": 8},
                "causal_edges": [],
                "offers": [
                    {"selection_key": "g_o15", "category_id": "05", "target": "match", "direction": "over", "line": 1.5, "settlement_period": "FT_90", "odds_decimal": 1.40},
                ],
            }
        )
        self.assertEqual(mcp_res["orphan_offers_count"], 1)
        self.assertFalse(mcp_res["deep_dive_5_pillars"]["referee_ok"])
        self.assertFalse(mcp_res["deep_dive_5_pillars"]["xg_block_ok"])

    def test_hypergraph_multirun_nodes_communities_sheaf_and_blowout_inhibition(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "test_audit_hg.sqlite"
            # 1. Create a legacy schema without run_id in nodes PK, then run auto-migration
            raw = sqlite3.connect(str(db_path))
            try:
                raw.execute("CREATE TABLE fixtures (fixture_id TEXT PRIMARY KEY, competition TEXT, season TEXT, home_team TEXT, away_team TEXT, kickoff_utc TEXT, created_at_utc TEXT)")
                raw.execute("CREATE TABLE runs (run_id TEXT PRIMARY KEY, fixture_id TEXT, as_of_utc TEXT, dataset_kind TEXT, model_version TEXT, schema_version TEXT, seed INTEGER, status TEXT, receipt_sha256 TEXT)")
                raw.execute("CREATE TABLE nodes (node_id TEXT NOT NULL, fixture_id TEXT NOT NULL, node_type TEXT NOT NULL, label TEXT NOT NULL, epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED', payload_json TEXT NOT NULL DEFAULT '{}', source_id TEXT, updated_at_utc TEXT NOT NULL, PRIMARY KEY (fixture_id, node_id))")
                raw.execute("INSERT INTO fixtures VALUES ('fix_a', 'L1', '2026', 'Home', 'Away', '2026-11-16T20:00:00Z', '2026-11-16T10:00:00Z')")
                raw.execute("INSERT INTO runs VALUES ('run_old', 'fix_a', '2026-11-16T10:00:00Z', 'pre_match', '3.6', '3.6', 42, 'DONE', '')")
                raw.execute("INSERT INTO nodes VALUES ('n_legacy', 'fix_a', 'tactic', 'Legacy node', 'EXTRACTED', '{}', NULL, '2026-11-16T10:00:00Z')")
                raw.commit()
            finally:
                raw.close()

            db = PonyHypergraphDB(db_path=db_path)
            r1 = db.init_fixture_and_run("HomeFC", "AwayFC", as_of_utc="2026-11-16T11:00:00Z")["run_id"]
            r2 = db.init_fixture_and_run("HomeFC", "AwayFC", as_of_utc="2026-11-16T12:00:00Z")["run_id"]
            fid = canonical_team_slug("HomeFC") + "_vs_" + canonical_team_slug("AwayFC")
            fid = f"fix_{fid}_2026-11-16"

            db.load_graph_bundle(
                fixture_id=fid,
                run_id=r1,
                nodes=[{"node_id": "N_RUN1_ONLY", "node_type": "tactic", "label": "Run 1 tactical wall"}],
                edges=[{"source": "N_RUN1_ONLY", "target": "cat_09_over_3_5", "relation": "caused"}],
            )
            db.load_graph_bundle(
                fixture_id=fid,
                run_id=r2,
                nodes=[
                    {"node_id": "n_blowout_risk", "node_type": "risk", "label": "Blowout risk"},
                    {"node_id": "n_low_block", "node_type": "tactic", "label": "Bloque bajo rival"},
                ],
                edges=[
                    {"source": "n_low_block", "target": "n_blowout_risk", "relation": "prevented", "polarity": -1},
                    {"source": "n_low_block", "target": "cat_06_ah_home_plus_1_5", "relation": "enabled"},
                    {"source": "n_low_block", "target": "cat_06_ah_away_plus_1_5", "relation": "enabled"},
                    {"source": "n_low_block", "target": "mkt_05_open_play", "relation": "enabled"},
                    {"source": "n_low_block", "target": "cat_05_under_3_5", "relation": "enabled"},
                ],
            )
            r1_nodes, _ = db.get_run_graph_for_params(fid, r1)
            self.assertTrue(any(n["node_id"] == "N_RUN1_ONLY" for n in r1_nodes))
            sup_r2 = db.compute_market_graph_support(fid, r2)
            # Inhibited n_blowout_risk must not cancel has_shot_block_duel
            self.assertTrue(sup_r2["__meta__"]["has_shot_block_duel"])
            # Home +1.5 vs Away +1.5 must be compatible; _open must not falsely match _o Over
            contradictions = db.detect_sheaf_contradictions(fid, r2)
            self.assertEqual(contradictions, [])

        # Communities check for cat_32_saques_banda_home and same-team players
        g_nodes = [
            {"id": "cat_32_saques_banda_home", "node_type": "market", "label": "Saques de banda Home"},
            {"id": "p_home_1", "node_type": "player", "label": "Home Star 1"},
            {"id": "p_home_2", "node_type": "player", "label": "Home Star 2"},
        ]
        g_links = [
            {"source": "p_home_1", "target": "cat_32_saques_banda_home"},
            {"source": "p_home_2", "target": "cat_32_saques_banda_home"},
        ]
        _assign_tactical_communities(g_nodes, g_links, fixture_id="fix_a_vs_b_2026-11-16")
        comm_map = {n["id"]: n["community"] for n in g_nodes}
        self.assertEqual(comm_map["cat_32_saques_banda_home"], 3)
        self.assertEqual(comm_map["p_home_1"], comm_map["p_home_2"])

    def test_instinct_dream_tunisia_ambiguous_martinez_idempotency_and_null_safety(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = PonyHypergraphDB(db_path=Path(td) / "test_dream_fixes.sqlite")
            info = db.init_fixture_and_run("Northern Ireland", "Tunisia")
            fid, rid = info["fixture_id"], info["run_id"]
            with db._connect() as conn:
                preds = [
                    ("BTTS No Tunisia", "04", "mkt_04_tunisia_no", None, "no", 0.70),
                    ("Josef Martinez Shots", "17", "mkt_17_josef_martinez_over_1_5", 1.5, "over", 0.68),
                    ("Shots Over NoneFallback", "17", "mkt_17_none_shots", 1.5, "over", 0.60),
                    ("Total Goals Over 2.5", "05", "mkt_05_over_2_5", 2.5, "over", 0.72),
                    ("Ambiguous AH", "06", "mkt_06_ah_unknown", -0.5, "handicap", 0.60),
                ]
                for mk, cid, sk, ln, dr, pr in preds:
                    conn.execute(
                        "INSERT INTO predictions VALUES (?, ?, ?, ?, ?, ?, ?, 0, 1.5, 0.05, 0.5, 0.8, 'MODEL_READY')",
                        (rid, mk, cid, sk, ln, dr, pr),
                    )
                actuals = {
                    "goals_h": 2,
                    "goals_a": 0,
                    "goals_total": None,
                    "mkt_17_none_shots": None,
                    "player_stats": {
                        "Jackson Martinez": {"shots": 4, "sot": 2},
                        "Josef Martinez": {"shots": 1, "sot": 0},
                    },
                }
                settled = _auto_settle_from_actual_metrics(conn, rid, actuals)
            by_k = {s["selection_key"]: s for s in settled}
            self.assertEqual(by_k["mkt_04_tunisia_no"]["actual_outcome"], 1.0)
            self.assertEqual(by_k["mkt_17_josef_martinez_over_1_5"]["actual_outcome"], 0.0)
            self.assertEqual(by_k["mkt_05_over_2_5"]["actual_outcome"], 0.0)
            self.assertNotIn("mkt_06_ah_unknown", by_k)

            # Dream collision-free IDs + idempotency + no unrelated inflation to 0.99
            before = {r["pattern_key"]: r["confidence"] for r in db.get_active_instincts()}
            res1 = record_post_mortem_and_dream(
                db=db,
                fixture_id=fid,
                run_id=rid,
                actual_metrics=actuals,
                evaluated_outcomes=[{"selection_key": "mkt_04_tunisia_no", "category_id": "04", "probability": 0.90, "actual_outcome": 1.0}],
                new_lessons=[
                    {"pattern_key": "common_long_prefix_lesson_one_v1", "rule_text": "Rule 1", "confidence_delta": 0.05},
                    {"pattern_key": "common_long_prefix_lesson_two_v2", "rule_text": "Rule 2", "confidence_delta": 0.05},
                ],
            )
            self.assertFalse(res1["already_audited"])
            after1 = {r["pattern_key"]: r["confidence"] for r in db.get_active_instincts()}
            # Calendar/blocked instincts unrelated to Cat 04 must stay untouched
            self.assertEqual(after1["calendar_all_competitions_21d"], before["calendar_all_competitions_21d"])
            # Repeat call must be strictly idempotent
            res2 = record_post_mortem_and_dream(
                db=db,
                fixture_id=fid,
                run_id=rid,
                actual_metrics=actuals,
                evaluated_outcomes=[{"selection_key": "mkt_04_tunisia_no", "category_id": "04", "probability": 0.90, "actual_outcome": 1.0}],
                new_lessons=[],
            )
            self.assertTrue(res2["already_audited"])
            self.assertEqual(
                {r["pattern_key"]: r["confidence"] for r in db.get_active_instincts()},
                after1,
            )

    def test_langfuse_bridge_deterministic_timestamps_207_errors_and_queue_id(self) -> None:
        master = {
            "run_id": "run_20261116_determ01",
            "fixture_id": "fix_a_vs_b_2026-11-16",
            "temporal_core": {"as_of_utc": "2026-11-16T12:00:00Z", "kickoff_utc": "2026-11-16T19:45:00Z"},
            "coverage_certificate": {"bradley_terry_consistency_ratio": 0.0, "no_resueltas": 0},
            "selected_picks": [],
        }
        b1 = langfuse_bridge.build_run_ingestion_batch(master)
        b2 = langfuse_bridge.build_run_ingestion_batch(master)
        self.assertEqual(
            b1["otlp_payload"]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["startTimeUnixNano"],
            b2["otlp_payload"]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["startTimeUnixNano"],
        )
        rj_score = next(s["body"]["value"] for s in b1["batch"] if s["body"]["name"] == "red_judge_verdict_score")
        self.assertEqual(rj_score, 0.0)
        self.assertFalse(langfuse_bridge._ingestion_succeeded(207, {"errors": [{"status": 400}]}))
        self.assertTrue(langfuse_bridge._ingestion_succeeded(207, {"errors": []}))
        with patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "pk-lf-real-prod", "PONY_DISABLE_LANGFUSE": "1"}):
            self.assertTrue(langfuse_bridge._is_ephemeral_or_disabled_test("run_test_123", {"public_key": "pk-lf-real-prod"}))

        captured_queue_objs = []

        def fake_req(method, path, payload=None, **_kwargs):
            if "annotation-queues" in path and method == "POST" and "/items" in path:
                captured_queue_objs.append(payload)
                return 201, {"id": "item_1"}
            if "annotation-queues" in path and method == "GET":
                return 200, {"data": [{"name": "pony-post-mortem-review", "id": "cmw_queue_123456789012345"}]}
            return 201, {"successes": [{"status": 201}]}

        with patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "pk-lf-mock", "LANGFUSE_SECRET_KEY": "sk-lf-mock"}), patch(
            "pony_engine.langfuse_bridge._http_request", side_effect=fake_req
        ):
            pm_res = langfuse_bridge.ingest_post_mortem_scores(
                "run_pm_queue_32hex",
                "fix_a_vs_b",
                {"calibration": {"brier_score": 0.30, "log_loss": 0.70, "n": 1}},
                [{"pick_rank": 1, "selection_key": "k1", "category_id": "05", "probability": 0.70, "actual_outcome": 0.0}],
            )
            self.assertTrue(pm_res["synced"])
            self.assertEqual(len(captured_queue_objs), 1)
            self.assertEqual(captured_queue_objs[0]["objectType"], "TRACE")
            self.assertEqual(len(captured_queue_objs[0]["objectId"]), 32)
            self.assertEqual(captured_queue_objs[0]["objectId"], pm_res["trace_id"])

    def test_all_40_canonical_markets_end_to_end_pipeline_and_post_mortem(self) -> None:
        import argparse
        from pony_engine import cli
        from pony_engine.catalog_40 import CANONICAL_40_MARKETS

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            (td_path / "runs").mkdir(parents=True, exist_ok=True)
            (td_path / "graphify-out").mkdir(parents=True, exist_ok=True)
            db_path = td_path / "e2e_40.sqlite"
            old_db_env = os.environ.get("PONY_DB_PATH")
            os.environ["PONY_DB_PATH"] = str(db_path)
            try:
                db = PonyHypergraphDB(db_path=db_path)
                init_info = db.init_fixture_and_run(
                    home_team="Arsenal",
                    away_team="Bayern Munich",
                    competition="UEFA Champions League",
                    kickoff_utc="2026-11-20T20:00:00Z",
                    as_of_utc="2026-11-20T19:15:00Z",
                    seed=77,
                )
                run_id = init_info["run_id"]
                fix_id = init_info["fixture_id"]
                run_dir = td_path / "runs" / run_id
                run_dir.mkdir(parents=True, exist_ok=True)
                (run_dir / "0_fixture.json").write_text(json.dumps(init_info, indent=2), encoding="utf-8")

                offers = [
                    {"selection_key": "mkt_01_match_home", "category_id": "01", "target": "match", "direction": "home", "odds_decimal": 2.15, "authentic_offer": True, "period": "FT_90", "settlement_period": "FT_90"},
                    {"selection_key": "mkt_04_btts_yes", "category_id": "04", "target": "match", "direction": "yes", "odds_decimal": 1.68, "authentic_offer": True, "period": "FT_90", "settlement_period": "FT_90"},
                    {"selection_key": "mkt_05_match_over_2_5", "category_id": "05", "target": "match", "direction": "over", "line": 2.5, "odds_decimal": 1.78, "authentic_offer": True, "period": "FT_90", "settlement_period": "FT_90"},
                    {"selection_key": "mkt_07_match_over_9_5", "category_id": "07", "target": "match", "direction": "over", "line": 9.5, "odds_decimal": 1.85, "authentic_offer": True, "period": "FT_90", "settlement_period": "FT_90"},
                    {"selection_key": "mkt_09_match_over_3_5", "category_id": "09", "target": "match", "direction": "over", "line": 3.5, "odds_decimal": 1.82, "authentic_offer": True, "period": "FT_90", "settlement_period": "FT_90"},
                    {"selection_key": "mkt_11_home_over_13_5", "category_id": "11", "target": "home", "direction": "over", "line": 13.5, "odds_decimal": 1.88, "authentic_offer": True, "period": "FT_90", "settlement_period": "FT_90"},
                    {"selection_key": "mkt_17_bukayo_saka_over_1_5", "category_id": "17", "target": "Bukayo Saka", "player_name": "Bukayo Saka", "direction": "over", "line": 1.5, "odds_decimal": 1.72, "authentic_offer": True, "dnp_rule_verified": True, "period": "FT_90", "settlement_period": "FT_90"},
                    {"selection_key": "mkt_24_bukayo_saka_over_0_5", "category_id": "24", "target": "Bukayo Saka", "player_name": "Bukayo Saka", "direction": "over", "line": 0.5, "odds_decimal": 1.75, "authentic_offer": True, "dnp_rule_verified": True, "period": "FT_90", "settlement_period": "FT_90"},
                    {"selection_key": "mkt_25_home_over_2_5", "category_id": "25", "target": "home", "player_name": "David Raya", "direction": "over", "line": 2.5, "odds_decimal": 1.83, "authentic_offer": True, "period": "FT_90", "settlement_period": "FT_90"},
                    {"selection_key": "mkt_29_away_over_7_5", "category_id": "29", "target": "home", "direction": "over", "line": 7.5, "odds_decimal": 1.85, "authentic_offer": True, "period": "FT_90", "settlement_period": "FT_90"},
                    {"selection_key": "mkt_34_match_over_36_5", "category_id": "34", "target": "match", "direction": "over", "line": 36.5, "odds_decimal": 1.85, "authentic_offer": True, "period": "FT_90", "settlement_period": "FT_90"},
                    {"selection_key": "mkt_37_match_over_30_5", "category_id": "37", "target": "match", "direction": "over", "line": 30.5, "odds_decimal": 1.85, "authentic_offer": True, "period": "FT_90", "settlement_period": "FT_90"},
                    {"selection_key": "mkt_40_match_over_920_5", "category_id": "40", "target": "match", "direction": "over", "line": 920.5, "odds_decimal": 1.85, "authentic_offer": True, "period": "FT_90", "settlement_period": "FT_90"},
                ]
                nodes = [
                    {"node_id": "n_home_press", "node_type": "tactic", "label": "High Press Arsenal", "epistemic_tag": "EXTRACTED"},
                    {"node_id": "n_ref", "node_type": "context", "label": "Referee Clement Turpin", "epistemic_tag": "EXTRACTED"},
                    *[
                        {"node_id": o["selection_key"], "node_type": "market", "label": o["selection_key"], "epistemic_tag": "CALCULATED"}
                        for o in offers
                    ],
                ]
                edges = [
                    {
                        "source": "n_home_press",
                        "target": o["selection_key"],
                        "relation": "enables",
                        "polarity": 1,
                        "confidence": 0.80,
                        "epistemic_tag": "EXTRACTED",
                    }
                    for o in offers
                ] + [
                    {
                        "source": "n_ref",
                        "target": "mkt_09_match_over_3_5",
                        "relation": "causes",
                        "polarity": 1,
                        "confidence": 0.85,
                        "epistemic_tag": "EXTRACTED",
                    }
                ]
                bundle = {
                    "run_id": run_id,
                    "fixture_id": fix_id,
                    "competition": "UEFA Champions League",
                    "as_of_utc": "2026-11-20T19:15:00Z",
                    "kickoff_utc": "2026-11-20T20:00:00Z",
                    "n_sims": 600,
                    "seed": 77,
                    "referee": {"name": "Clement Turpin", "epistemic_tag": "EXTRACTED", "avg_cards": 4.2},
                    "home_params": {
                        "name": "Arsenal",
                        "expected_goals": 1.75,
                        "expected_xg": 1.72,
                        "expected_xga": 1.12,
                        "expected_shots": 14.8,
                        "sot_accuracy_rate": 0.35,
                        "opponent_block_rate": 0.25,
                        "expected_corners": 6.1,
                        "expected_fouls": 11.2,
                        "expected_cards": 2.0,
                        "expected_tackles": 17.5,
                        "expected_throw_ins": 19.0,
                        "expected_passes": 510.0,
                        "possession_share": 0.54,
                        "ppda": 9.4,
                        "field_tilt": 0.56,
                        "gk_save_rate": 0.72,
                        "sample_n": 10,
                        "rest_days": 5,
                        "matches_21d": 4,
                        "coach_name": "Mikel Arteta",
                        "coach_tenure_matches": 120,
                        "player_profiles": [
                            {"player_name": "Bukayo Saka", "role": "RW", "shots_per90": 3.4, "sot_per90": 1.35, "starter_confirmed": True, "expected_minutes": 86},
                            {"player_name": "David Raya", "role": "GK", "shots_per90": 0.0, "sot_per90": 0.0, "starter_confirmed": True, "expected_minutes": 90},
                        ],
                    },
                    "away_params": {
                        "name": "Bayern Munich",
                        "expected_goals": 1.45,
                        "expected_xg": 1.48,
                        "expected_xga": 1.35,
                        "expected_shots": 13.6,
                        "sot_accuracy_rate": 0.36,
                        "opponent_block_rate": 0.24,
                        "expected_corners": 5.3,
                        "expected_fouls": 10.8,
                        "expected_cards": 2.1,
                        "expected_tackles": 16.0,
                        "expected_throw_ins": 18.5,
                        "expected_passes": 485.0,
                        "possession_share": 0.46,
                        "ppda": 10.2,
                        "field_tilt": 0.44,
                        "gk_save_rate": 0.71,
                        "sample_n": 10,
                        "rest_days": 5,
                        "matches_21d": 4,
                        "coach_name": "Vincent Kompany",
                        "coach_tenure_matches": 45,
                        "player_profiles": [
                            {"player_name": "Harry Kane", "role": "ST", "shots_per90": 3.8, "sot_per90": 1.65, "starter_confirmed": True, "expected_minutes": 88},
                            {"player_name": "Manuel Neuer", "role": "GK", "shots_per90": 0.0, "sot_per90": 0.0, "starter_confirmed": True, "expected_minutes": 90},
                        ],
                    },
                    "offers": offers,
                    "nodes": nodes,
                    "causal_edges": edges,
                }
                bundle_file = run_dir / "input_bundle.json"
                bundle_file.write_text(json.dumps(bundle, indent=2), encoding="utf-8")

                val_res = validate_bundle_dict(bundle)
                self.assertTrue(val_res["valid"], msg=f"validate_bundle_dict errors: {val_res}")

                with patch.object(cli, "BASE_DIR", td_path):
                    ns = argparse.Namespace(run_id=run_id, input_bundle=str(bundle_file), full_json=False, no_langfuse=True)
                    cli.cmd_run_pipeline(ns)

                inv_40 = json.loads((run_dir / "1_market_inventory_40.json").read_text(encoding="utf-8"))
                self.assertEqual(len(inv_40), 40)
                present_cats = {c["category_id"] for c in inv_40 if c["lines_count"] > 0 and c["model_status"] == "MODEL_READY"}
                self.assertEqual(present_cats, {m.category_id for m in CANONICAL_40_MARKETS})

                receipt = json.loads((run_dir / "7_master_receipt.json").read_text(encoding="utf-8"))
                self.assertTrue(receipt["invariants_ok"])
                self.assertTrue(receipt["coverage_certificate"]["coverage_verified"])
                self.assertEqual(receipt["selection_status"], "COMPLETE_TOP_3")
                self.assertTrue((run_dir / "graphify-out" / "graph.json").is_file())

                ev_data = json.loads((run_dir / "5_candidates_evaluated.json").read_text(encoding="utf-8"))
                self.assertGreaterEqual(ev_data["eligible_count"], 35)
                for row in ev_data["eligible"]:
                    self.assertGreaterEqual(row["probability"], 0.0)
                    self.assertLessEqual(row["probability"], 1.0)
                    self.assertGreaterEqual(row["std_stat"], 0.0)

                by_cat = {r["category_id"]: r for r in ev_data["eligible"]}
                self.assertIn("17", by_cat)
                self.assertIn("24", by_cat)
                self.assertLessEqual(by_cat["24"]["expected_stat"], by_cat["17"]["expected_stat"])
                if "11" in by_cat and "18" in by_cat:
                    self.assertLessEqual(by_cat["18"]["expected_stat"], by_cat["11"]["expected_stat"])

                pm_res = record_post_mortem_and_dream(
                    db=db,
                    fixture_id=fix_id,
                    run_id=run_id,
                    actual_metrics={
                        "goals_h": 2, "goals_a": 1,
                        "corners_h": 6, "corners_a": 4,
                        "cards_h": 2, "cards_a": 3,
                        "shots_h": 15, "shots_a": 11,
                        "sot_h": 6, "sot_a": 4,
                        "saves_h": 3, "saves_a": 4,
                        "fouls_h": 10, "fouls_a": 12,
                        "goal_kicks_h": 8, "goal_kicks_a": 9,
                        "throw_ins_h": 20, "throw_ins_a": 18,
                        "tackles_h": 18, "tackles_a": 16,
                        "passes_h": 520, "passes_a": 470,
                        "players": {"Bukayo Saka": {"shots": 3, "sot": 2, "started": True}},
                    },
                    evaluated_outcomes=[],
                    new_lessons=[],
                )
                self.assertIn("calibration", pm_res)
                self.assertGreater(pm_res["calibration"]["n"], 0)
            finally:
                if old_db_env is None:
                    os.environ.pop("PONY_DB_PATH", None)
                else:
                    os.environ["PONY_DB_PATH"] = old_db_env

    def test_non_numeric_actuals_and_unkeyed_offer_edge_guards(self) -> None:
        from pony_engine.instinct_dream import _resolve_saves_stat

        # Non-numeric actual_metrics in saves and standard categories must not raise TypeError or ValueError
        self.assertIsNone(
            _resolve_saves_stat("mkt_25_saves_total", "saves", {"saves_h": "N/A", "saves_a": 3}, set(), set())
        )
        with tempfile.TemporaryDirectory() as td:
            tdb = PonyHypergraphDB(db_path=Path(td) / "edge_settle.sqlite")
            init_meta = tdb.init_fixture_and_run("HomeFC", "AwayFC", "Test Cup", "2026/27")
            rid = init_meta["run_id"]
            with tdb._connect() as c:
                c.execute(
                    "INSERT INTO predictions (run_id, market_key, category_id, selection_key, line, direction, probability_mass, push_mass, expected_stat, mc_std_error, ci_low, ci_high, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (rid, "corners_totales", "07", "mkt_07_corners_over_8_5", 8.5, "over", 0.65, 0.0, 9.2, 0.01, 0.55, 0.75, "MODEL_READY"),
                )
                c.execute(
                    "INSERT INTO predictions (run_id, market_key, category_id, selection_key, line, direction, probability_mass, push_mass, expected_stat, mc_std_error, ci_low, ci_high, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (rid, "goles_mas_menos", "05", "mkt_05_goals_over_2_5", 2.5, "over", 0.60, 0.0, 2.8, 0.01, 0.50, 0.70, "MODEL_READY"),
                )
                settled = _auto_settle_from_actual_metrics(
                    c,
                    rid,
                    {"corners_total": "N/A", "goals_h": 2, "goals_a": 1, "goals_total": 3},
                )
        self.assertEqual(len(settled), 1)
        self.assertEqual(settled[0]["selection_key"], "mkt_05_goals_over_2_5")
        self.assertEqual(settled[0]["actual_outcome"], 1.0)

        # Unkeyed offer dict must not raise KeyError in evaluate_offer_on_simulations
        home = TeamParams(name="HomeFC", expected_goals=1.4, expected_shots=12.0)
        away = TeamParams(name="AwayFC", expected_goals=1.1, expected_shots=10.0)
        sim = simulate_fixture_ft90(home, away, n_sims=200, seed=11)
        eval_res = evaluate_offer_on_simulations(
            {"category_id": "05", "target": "total", "direction": "over", "line": 2.5},
            sim,
            home,
            away,
        )
        self.assertEqual(eval_res["selection_key"], "")
        self.assertGreaterEqual(eval_res["probability"], 0.0)


if __name__ == "__main__":
    unittest.main()
