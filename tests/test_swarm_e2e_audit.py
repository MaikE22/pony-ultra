"""
Cross-Domain End-to-End Regression Suite for PONY-ULTRA 3.6 Swarm Audit
(`D:\\GOAL\\tests\\test_swarm_e2e_audit.py`).

Verifies seam contracts across all 5 domains:
1. `agents-prompts`: 100% SHA-256 mirror parity (`D:\\GOAL` <-> `DOCFTB`) + zero `model: inherit`.
2. `infra-mcp-hooks` <-> `hypergraph-k2`: inhibitory edge vocabulary (`prevented`/`contradicts`/
   `attenuated`/`inhibited`) and 1:1 `orphan_offers` + referee scaffolding parity.
3. `sim-physics` <-> `telemetry-cli`: `Cat 05` team vs match goals (`goals_h`/`goals_a`/`goals_total`),
   `Cat 01` `direction="win"` + `target="home"/"away"`, and DNP (`0.5 PUSH`) settlement.
4. `telemetry-cli` <-> `hypergraph-k2` <-> `langfuse_bridge`: custom `run_id` lifecycle without
   prior `init-run`, `graph_nodes`/`graph_edges` + `source_node_id`/`target_node_id` normalization,
   `as_of_utc` propagation, `K2` `odds_decimal` invariance, and 21 pre-match Langfuse scores.
"""
import argparse
import copy
import hashlib
import io
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from pathlib import Path
from unittest.mock import patch

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
if str(BASE_DIR / "scripts") not in sys.path:
    sys.path.insert(0, str(BASE_DIR / "scripts"))

from pony_engine import cli, instinct_dream, langfuse_bridge, selector_k, simulator_ft90
from pony_engine.hypergraph_db import PonyHypergraphDB
from scripts import hook_gate, pony_mcp_server

DOCFTB_DIR = Path(r"C:\Users\Jazmin\Documents\DOCFTB")


def _sha256_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _build_full_audit_bundle(fixture_id: str = "fix_swarm_audit_2026-11-24") -> dict:
    home_profiles = [
        {
            "player": "Home GK1",
            "role": "GK",
            "share": 0.0,
            "sot_share": 0.0,
            "gk_save_rate": 0.73,
            "starter_confirmed": False,
            "status": "PROJECTED_STARTER",
            "expected_minutes": 90,
        }
    ] + [
        {
            "player": f"Home Field {i}",
            "role": "ST" if i == 9 else ("CB" if i in (2, 3) else "MF"),
            "share": 0.24 if i == 9 else 0.076,
            "sot_share": 0.28 if i == 9 else 0.072,
            "starter_confirmed": False,
            "status": "PROJECTED_STARTER",
            "expected_minutes": 86,
        }
        for i in range(1, 11)
    ]

    away_profiles = [
        {
            "player": "Away GK1",
            "role": "GK",
            "share": 0.0,
            "sot_share": 0.0,
            "gk_save_rate": 0.71,
            "starter_confirmed": False,
            "status": "PROJECTED_STARTER",
            "expected_minutes": 90,
        }
    ] + [
        {
            "player": f"Away Field {i}",
            "role": "ST" if i == 9 else ("CB" if i in (2, 3) else "MF"),
            "share": 0.22 if i == 9 else 0.078,
            "sot_share": 0.25 if i == 9 else 0.075,
            "starter_confirmed": False,
            "status": "PROJECTED_STARTER",
            "expected_minutes": 85,
        }
        for i in range(1, 11)
    ]

    active_cats = {"01", "05", "06", "07", "09", "17", "25", "26", "40"}
    not_offered = [f"{i:02d}" for i in range(1, 41) if f"{i:02d}" not in active_cats]

    return {
        "fixture_id": fixture_id,
        "competition": "UEFA Champions League",
        "kickoff_utc": "2026-11-24T20:00:00Z",
        "as_of_utc": "2026-11-24T12:00:00Z",
        "n_sims": 600,
        "seed": 42,
        "venue_weather": {"venue": "Audit Arena", "temp_c": 14, "rain_mm": 0.0},
        "referee": {"name": "Istvan Kovacs", "cards_per_match": 4.4, "fouls_per_match": 24.5, "sample_n": 25},
        "home_params": {
            "name": "Home FC",
            "coach": "Coach Alpha",
            "coach_tenure_matches": 18,
            "formation": "4-3-3",
            "sample_n": 14,
            "rest_days": 4,
            "matches_21d": 4,
            "expected_goals": 1.95,
            "expected_xg": 2.02,
            "expected_xga": 1.05,
            "expected_shots": 16.2,
            "expected_shots_against": 10.4,
            "sot_accuracy_rate": 0.36,
            "opponent_block_rate": 0.27,
            "possession_share": 0.61,
            "field_tilt": 0.64,
            "ppda": 9.4,
            "gk_save_rate": 0.73,
            "expected_corners": 6.6,
            "expected_fouls": 10.8,
            "expected_cards": 1.7,
            "expected_tackles": 15.5,
            "expected_passes": 590.0,
            "player_profiles": home_profiles,
        },
        "away_params": {
            "name": "Away SC",
            "coach": "Coach Beta",
            "coach_tenure_matches": 16,
            "formation": "4-2-3-1",
            "sample_n": 14,
            "rest_days": 4,
            "matches_21d": 4,
            "expected_goals": 1.18,
            "expected_xg": 1.22,
            "expected_xga": 1.68,
            "expected_shots": 10.6,
            "expected_shots_against": 15.4,
            "sot_accuracy_rate": 0.34,
            "opponent_block_rate": 0.30,
            "possession_share": 0.39,
            "field_tilt": 0.36,
            "ppda": 12.8,
            "gk_save_rate": 0.71,
            "expected_corners": 4.2,
            "expected_fouls": 13.1,
            "expected_cards": 2.3,
            "expected_tackles": 17.8,
            "expected_passes": 385.0,
            "player_profiles": away_profiles,
        },
        "set_piece_audit": {
            "home_pen_taker": {"player": "Home Field 9", "verified_with_costarters": True},
            "away_pen_taker": {"player": "Away Field 9", "verified_with_costarters": True},
        },
        "not_offered_verified_categories": not_offered,
        "sources": [
            {
                "source_id": "src_opta_1",
                "url": "https://example.com/opta/preview",
                "provider": "Opta",
                "published_at_utc": "2026-11-24T10:00:00Z",
            },
            {
                "source_id": "src_betano_1",
                "url": "https://example.com/betano/lines",
                "provider": "Betano",
                "published_at_utc": "2026-11-24T11:00:00Z",
            },
            {
                "source_id": "src_uefa_1",
                "url": "https://example.com/uefa/referee-appointment",
                "provider": "UEFA",
                "published_at_utc": "2026-11-24T09:00:00Z",
            },
            {
                "source_id": "src_fbref_1",
                "url": "https://example.com/fbref/team-form",
                "provider": "FBref",
                "published_at_utc": "2026-11-24T08:30:00Z",
            },
        ],
        "observations": [
            {
                "subject_id": "home",
                "metric": "expected_xg",
                "value": 2.02,
                "period": "FT_90",
                "provider": "Opta",
                "published_at_utc": "2026-11-24T10:00:00Z",
                "epistemic_tag": "EXTRACTED",
            },
            {
                "subject_id": "away",
                "metric": "expected_xga",
                "value": 1.68,
                "period": "FT_90",
                "provider": "Opta",
                "published_at_utc": "2026-11-24T10:00:00Z",
                "epistemic_tag": "EXTRACTED",
            },
            {
                "subject_id": "match",
                "metric": "expected_passes_total",
                "value": 975.0,
                "period": "FT_90",
                "provider": "Opta",
                "published_at_utc": "2026-11-24T10:00:00Z",
                "epistemic_tag": "EXTRACTED",
            },
            {
                "subject_id": "referee",
                "metric": "fouls_per_match",
                "value": 24.5,
                "period": "FT_90",
                "provider": "UEFA",
                "published_at_utc": "2026-11-24T09:00:00Z",
                "epistemic_tag": "EXTRACTED",
            },
            {
                "subject_id": "home",
                "metric": "expected_corners",
                "value": 6.6,
                "period": "FT_90",
                "provider": "FBref",
                "published_at_utc": "2026-11-24T08:30:00Z",
                "epistemic_tag": "EXTRACTED",
            },
            {
                "subject_id": "away",
                "metric": "expected_corners",
                "value": 4.2,
                "period": "FT_90",
                "provider": "FBref",
                "published_at_utc": "2026-11-24T08:30:00Z",
                "epistemic_tag": "EXTRACTED",
            },
        ],
        "nodes": [
            {
                "node_id": "N_TAC_WIDE_SIEGE",
                "node_type": "tactic",
                "label": "Home wide positional siege & high pass volume",
                "epistemic_tag": "EXTRACTED",
            },
            {
                "node_id": "N_PLAYER_HOME_FIELD_9",
                "node_type": "player",
                "label": "Home Field 9 (ST - primary box target & PK taker)",
                "epistemic_tag": "EXTRACTED",
            },
            {
                "node_id": "N_PLAYER_AWAY_GK1",
                "node_type": "player",
                "label": "Away GK1 (GK - facing high shot volume)",
                "epistemic_tag": "EXTRACTED",
            },
            {
                "node_id": "N_TAC_AWAY_LOW_BLOCK",
                "node_type": "tactic",
                "label": "Away compact block limiting blowouts",
                "epistemic_tag": "EXTRACTED",
            },
            {
                "node_id": "N_REFEREE_KOVACS",
                "node_type": "referee",
                "label": "Árbitro Istvan Kovacs (4.4 cards/m, n=25)",
                "epistemic_tag": "EXTRACTED",
            },
        ],
        "causal_edges": [
            {"source": "N_TAC_WIDE_SIEGE", "target": "cat_01", "relation": "enabled", "weight": 0.80, "epistemic_tag": "EXTRACTED"},
            {"source": "N_TAC_WIDE_SIEGE", "target": "cat_05", "relation": "enabled", "weight": 0.78, "epistemic_tag": "EXTRACTED"},
            {"source": "N_TAC_WIDE_SIEGE", "target": "cat_07", "relation": "caused", "weight": 0.85, "epistemic_tag": "EXTRACTED"},
            {"source": "N_TAC_WIDE_SIEGE", "target": "cat_40", "relation": "supports", "weight": 0.82, "epistemic_tag": "EXTRACTED"},
            {"source": "N_PLAYER_HOME_FIELD_9", "target": "cat_17", "relation": "caused", "weight": 0.84, "epistemic_tag": "EXTRACTED"},
            {"source": "N_PLAYER_AWAY_GK1", "target": "cat_25", "relation": "enabled", "weight": 0.79, "epistemic_tag": "EXTRACTED"},
            {"source": "N_TAC_AWAY_LOW_BLOCK", "target": "cat_06", "relation": "supports", "weight": 0.76, "epistemic_tag": "EXTRACTED"},
            {"source": "N_TAC_AWAY_LOW_BLOCK", "target": "mkt_05_total_o3_5", "relation": "prevented", "weight": 0.72, "epistemic_tag": "EXTRACTED"},
            {"source": "N_TAC_WIDE_SIEGE", "target": "N_TAC_AWAY_LOW_BLOCK", "relation": "contradicts", "weight": 0.65, "epistemic_tag": "EXTRACTED"},
        ],
        "offers": [
            {"selection_key": "mkt_01_home_1", "category_id": "01", "target": "match", "direction": "1", "line": None, "odds_decimal": 1.62, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
            {"selection_key": "mkt_05_total_o1_5", "category_id": "05", "target": "total", "direction": "over", "line": 1.5, "odds_decimal": 1.28, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
            {"selection_key": "mkt_05_total_o3_5", "category_id": "05", "target": "total", "direction": "over", "line": 3.5, "odds_decimal": 2.55, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
            {"selection_key": "mkt_06_away_p1_75", "category_id": "06", "target": "away", "direction": "away", "line": 1.75, "odds_decimal": 1.55, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
            {"selection_key": "mkt_07_corners_o8_5", "category_id": "07", "target": "match", "direction": "over", "line": 8.5, "odds_decimal": 1.50, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
            {"selection_key": "mkt_09_cards_o3_5", "category_id": "09", "target": "match", "direction": "over", "line": 3.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
            {"selection_key": "mkt_17_home9_shots_o1_5", "category_id": "17", "target": "home", "player_name": "Home Field 9", "direction": "over", "line": 1.5, "odds_decimal": 1.48, "dnp_rule_verified": True, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
            {"selection_key": "mkt_25_awaygk_saves_o2_5", "category_id": "25", "target": "away", "player_name": "Away GK1", "direction": "over", "line": 2.5, "odds_decimal": 1.65, "dnp_rule_verified": True, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
            {"selection_key": "mkt_26_fouls_o21_5", "category_id": "26", "target": "total", "direction": "over", "line": 21.5, "odds_decimal": 1.60, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
            {"selection_key": "mkt_40_passes_o910_5", "category_id": "40", "target": "total", "direction": "over", "line": 910.5, "odds_decimal": 1.66, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
        ],
    }


class TestSwarmE2EAudit(unittest.TestCase):
    def test_agents_mirror_sha256_parity_and_no_model_inherit(self) -> None:
        agents_dir = BASE_DIR / ".agents" / "agents"
        agent_files = sorted(agents_dir.glob("*.md"))
        self.assertEqual(len(agent_files), 6)
        for af in agent_files:
            content = af.read_text(encoding="utf-8")
            self.assertNotIn("model: inherit", content, f"{af.name} still contains fixed 'model: inherit'")

        root_agents_md = (BASE_DIR / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("Libertad de Selección de Modelos", root_agents_md)

        if not DOCFTB_DIR.exists():
            return

        pairs = [(BASE_DIR / "AGENTS.md", DOCFTB_DIR / "AGENTS.md")]
        for g_file in sorted((BASE_DIR / ".agents").rglob("*")):
            if g_file.is_file() and "__pycache__" not in g_file.parts:
                rel = g_file.relative_to(BASE_DIR)
                pairs.append((g_file, DOCFTB_DIR / rel))

        self.assertGreaterEqual(len(pairs), 31)
        for g_path, d_path in pairs:
            self.assertTrue(d_path.exists(), f"Missing mirror file in DOCFTB: {d_path}")
            self.assertEqual(
                _sha256_bytes(g_path),
                _sha256_bytes(d_path),
                f"SHA-256 mismatch between {g_path} and {d_path}",
            )

    def test_inhibitory_vocabulary_and_orphan_parity_across_gate_mcp_and_hypergraph(self) -> None:
        bundle = _build_full_audit_bundle()

        # `mkt_09_cards_o3_5` (Cat 09) and `mkt_26_fouls_o21_5` (Cat 26) have NO explicit edge,
        # relying on 1:1 referee scaffolding (`N_REFEREE_KOVACS` -> cat_09, cat_10, cat_26, cat_27, cat_28).
        mcp_res = pony_mcp_server.validate_bundle_dict(bundle)
        self.assertTrue(mcp_res["valid"], f"Expected valid bundle, got errors: {mcp_res.get('errors')}")
        self.assertEqual(mcp_res["orphan_offers_count"], 0)
        self.assertEqual(mcp_res["lazy_agent_flags"], [])
        self.assertGreaterEqual(mcp_res["reasoning_coefficient"], 0.90)

        rc_audit = hook_gate.compute_reasoning_completeness_audit(bundle)
        self.assertGreaterEqual(rc_audit["reasoning_coefficient"], 0.90)
        self.assertNotIn("LAZY_ORPHAN_UNGRAPHED_OFFERS", rc_audit["lazy_agent_flags"])
        self.assertNotIn("LAZY_NO_INHIBITORY_COUNTER_EDGES", rc_audit["lazy_agent_flags"])

        # Verify HypergraphDB normalizes canonical + legacy inhibitory aliases (`prevented`, `contradicts`,
        # `attenuated`, `inhibited`) to negative polarity (-1) and matches 0-orphan referee scaffolding.
        extra_edges = list(bundle["causal_edges"]) + [
            {"source": "N_TAC_AWAY_LOW_BLOCK", "target": "mkt_01_home_1", "relation": "attenuated", "weight": 0.55, "epistemic_tag": "INFERRED"},
            {"source": "N_TAC_AWAY_LOW_BLOCK", "target": "cat_17", "relation": "inhibited", "weight": 0.50, "epistemic_tag": "INFERRED"},
        ]

        with tempfile.TemporaryDirectory() as tmp:
            db = PonyHypergraphDB(db_path=Path(tmp) / "audit_hg.sqlite")
            init_info = db.init_fixture_and_run(
                home_team="Home FC",
                away_team="Away SC",
                competition="UEFA Champions League",
                kickoff_utc=bundle["kickoff_utc"],
                as_of_utc=bundle["as_of_utc"],
            )
            db.load_graph_bundle(
                fixture_id=init_info["fixture_id"],
                run_id=init_info["run_id"],
                nodes=bundle["nodes"],
                edges=extra_edges,
                sources=bundle["sources"],
                observations=bundle["observations"],
                as_of_utc=bundle["as_of_utc"],
            )
            with db._connect() as conn:
                neg_rows = conn.execute(
                    "SELECT target_node_id, relation, polarity FROM causal_edges WHERE run_id = ? AND polarity < 0",
                    (init_info["run_id"],),
                ).fetchall()
            neg_targets = {r["target_node_id"] for r in neg_rows}
            self.assertIn("mkt_05_total_o3_5", neg_targets)
            self.assertIn("N_TAC_AWAY_LOW_BLOCK", neg_targets)
            self.assertIn("mkt_01_home_1", neg_targets)
            self.assertIn("cat_17", neg_targets)

            support_map = db.compute_market_graph_support(init_info["fixture_id"], init_info["run_id"])
            for offer in bundle["offers"]:
                sk = offer["selection_key"]
                cat_node = f"cat_{str(offer['category_id']).zfill(2)}"
                has_sup = (sk in support_map or cat_node in support_map)
                self.assertTrue(has_sup, f"Offer {sk} ({cat_node}) unexpectedly orphaned in HypergraphDB")
            self.assertGreater(support_map["mkt_05_total_o3_5"]["direct_neg"], 0.0)
            self.assertLess(support_map["mkt_05_total_o3_5"]["raw_signal"], 0.0)
            resolved_inh = db.resolve_market_graph_support(
                sel_key="mkt_05_total_o3_5",
                cat_id="05",
                target="total",
                direction="over",
                family="goals_total",
                graph_map=support_map,
                line=3.5,
            )
            self.assertIsNotNone(resolved_inh)
            self.assertLess(resolved_inh["graph_support"], 0.55)
            self.assertLess(resolved_inh["raw_signal"], 0.0)

    def test_cat05_team_vs_total_goals_and_cat01_win_sim_and_dream_settlement(self) -> None:
        bundle = _build_full_audit_bundle()
        home_p, _ = simulator_ft90.team_params_from_config(bundle["home_params"])
        away_p, _ = simulator_ft90.team_params_from_config(bundle["away_params"])
        sim = simulator_ft90.simulate_fixture_ft90(home=home_p, away=away_p, n_sims=600, seed=42)
        self.assertTrue(sim["invariants_ok"])

        test_offers = [
            {"selection_key": "mkt_05_home_goals_over_1_5", "category_id": "05", "target": "home", "direction": "over", "line": 1.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "offer_status": "AVAILABLE"},
            {"selection_key": "mkt_05_away_goals_over_0_5", "category_id": "05", "target": "away", "direction": "over", "line": 0.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "offer_status": "AVAILABLE"},
            {"selection_key": "mkt_05_total_goals_over_2_5", "category_id": "05", "target": "total", "direction": "over", "line": 2.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "offer_status": "AVAILABLE"},
            {"selection_key": "mkt_01_1x2_home", "category_id": "01", "target": "home", "direction": "win", "line": None, "odds_decimal": 1.70, "settlement_period": "FT_90", "offer_status": "AVAILABLE"},
            {"selection_key": "mkt_01_1x2_draw", "category_id": "01", "target": "match", "direction": "x", "line": None, "odds_decimal": 3.80, "settlement_period": "FT_90", "offer_status": "AVAILABLE"},
            {"selection_key": "mkt_01_1x2_away", "category_id": "01", "target": "away", "direction": "win", "line": None, "odds_decimal": 4.60, "settlement_period": "FT_90", "offer_status": "AVAILABLE"},
            {"selection_key": "mkt_17_home_field_9_shots_o1_5", "category_id": "17", "target": "home", "player_name": "Home Field 9", "direction": "over", "line": 1.5, "odds_decimal": 1.50, "dnp_rule_verified": True, "settlement_period": "FT_90", "offer_status": "AVAILABLE"},
        ]

        eval_map = {
            o["selection_key"]: simulator_ft90.evaluate_offer_on_simulations(o, sim, home_p, away_p)
            for o in test_offers
        }
        e_home = eval_map["mkt_05_home_goals_over_1_5"]["expected_stat"]
        e_away = eval_map["mkt_05_away_goals_over_0_5"]["expected_stat"]
        e_tot = eval_map["mkt_05_total_goals_over_2_5"]["expected_stat"]
        self.assertAlmostEqual(e_home + e_away, e_tot, places=2)
        self.assertLess(e_away, e_tot)

        p_h = eval_map["mkt_01_1x2_home"]["probability"]
        p_d = eval_map["mkt_01_1x2_draw"]["probability"]
        p_a = eval_map["mkt_01_1x2_away"]["probability"]
        self.assertGreater(p_h, 0.20)
        self.assertGreater(p_a, 0.05)
        self.assertAlmostEqual(p_h + p_d + p_a, 1.0, places=4)

        # Verify instinct_dream settles Cat 05 home/away/total distinctly and DNP -> 0.5 PUSH
        with tempfile.TemporaryDirectory() as tmp:
            db = PonyHypergraphDB(db_path=Path(tmp) / "dream_cat05.sqlite")
            init_info = db.init_fixture_and_run(
                home_team="Home FC",
                away_team="Away SC",
                competition="UEFA Champions League",
                kickoff_utc=bundle["kickoff_utc"],
                as_of_utc=bundle["as_of_utc"],
            )
            evaluated_list = list(eval_map.values())
            db.persist_run_outputs(
                run_id=init_info["run_id"],
                evaluated=evaluated_list,
                comparisons=[],
                selected=evaluated_list,
                coverage_certificate={"coverage_verified": True},
                dependency_matrix=[],
                receipt_sha256="deadbeef" * 8,
            )
            pm_res = instinct_dream.record_post_mortem_and_dream(
                db=db,
                fixture_id=init_info["fixture_id"],
                run_id=init_info["run_id"],
                actual_metrics={
                    "goals_h": 2,
                    "goals_a": 0,
                    "player_stats": {
                        "Home Field 9": {"shots": 0, "sot": 0, "played": False, "mins_played": 0},
                    },
                },
            )
            self.assertEqual(pm_res["calibration"]["n"], 6)
            self.assertEqual(len(pm_res["evaluated_outcomes"]), 7)
            self.assertIsInstance(pm_res["calibration"]["brier_score"], float)
            settled = {
                item["selection_key"]: item["actual_outcome"]
                for item in pm_res["evaluated_outcomes"]
            }
            self.assertEqual(settled["mkt_05_home_goals_over_1_5"], 1.0)
            self.assertEqual(settled["mkt_05_away_goals_over_0_5"], 0.0)
            self.assertEqual(settled["mkt_05_total_goals_over_2_5"], 0.0)
            self.assertEqual(settled["mkt_01_1x2_home"], 1.0)
            self.assertEqual(settled["mkt_01_1x2_away"], 0.0)
            self.assertEqual(settled["mkt_17_home_field_9_shots_o1_5"], 0.5)

    def test_e2e_custom_run_id_cli_k2_odds_invariance_and_langfuse_contracts(self) -> None:
        raw_bundle = _build_full_audit_bundle(fixture_id="fix_custom_e2e_2026-11-24")
        # Exercise alias keys (`graph_nodes`, `graph_edges`, `source_node_id`, `target_node_id`)
        alias_bundle = copy.deepcopy(raw_bundle)
        alias_bundle["graph_nodes"] = alias_bundle.pop("nodes")
        alias_bundle["graph_edges"] = [
            {
                "source_node_id": e["source"],
                "target_node_id": e["target"],
                "relation": e["relation"],
                "weight": e["weight"],
                "epistemic_tag": e["epistemic_tag"],
            }
            for e in alias_bundle.pop("causal_edges")
        ]

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            run_id = "run_custom_swarm_e2e"
            run_dir = tmp_root / "runs" / run_id
            run_dir.mkdir(parents=True, exist_ok=True)
            bundle_path = run_dir / "input_bundle.json"
            bundle_path.write_text(json.dumps(alias_bundle, indent=2), encoding="utf-8")
            db_path = tmp_root / "memory" / "pony_hypergraph.sqlite"
            db_path.parent.mkdir(parents=True, exist_ok=True)

            env_patch = {
                "PONY_DB_PATH": str(db_path),
                "PONY_DISABLE_LANGFUSE": "1",
                "PONY_DISABLE_SENTRY": "1",
                "SENTRY_DISABLE": "1",
            }
            with patch.dict(os.environ, env_patch, clear=False), patch.object(cli, "BASE_DIR", tmp_root):
                args = argparse.Namespace(
                    run_id=run_id,
                    input_bundle=str(bundle_path),
                    full_json=False,
                    no_langfuse=True,
                    update_workspace_graph=False,
                )
                buf = io.StringIO()
                with redirect_stdout(buf):
                    cli.cmd_run_pipeline(args)

            receipt_path = run_dir / "7_master_receipt.json"
            candidates_path = run_dir / "5_candidates_evaluated.json"
            self.assertTrue(receipt_path.exists())
            self.assertTrue(candidates_path.exists())

            master = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertTrue(master["invariants_ok"])
            self.assertTrue(master["coverage_certificate"]["coverage_verified"])
            self.assertEqual(master["selection_status"], "COMPLETE_TOP_3")
            self.assertEqual(len(master["selected_picks"]), 3)
            self.assertEqual(len({p["canonical_family"] for p in master["selected_picks"]}), 3)
            self.assertLess(master["pipeline_timings_ms"]["total_cpu_ms"], 1800.0)

            # Check SQLite auto-created fixture/run rows and honored historical `as_of_utc`
            with closing(sqlite3.connect(str(db_path))) as conn:
                conn.row_factory = sqlite3.Row
                run_row = conn.execute("SELECT fixture_id, as_of_utc FROM runs WHERE run_id = ?", (run_id,)).fetchone()
                self.assertIsNotNone(run_row)
                self.assertEqual(run_row["as_of_utc"], alias_bundle["as_of_utc"])
                invalid_src = conn.execute(
                    "SELECT COUNT(*) AS c FROM source_registry WHERE as_of_valid = 0"
                ).fetchone()["c"]
                self.assertEqual(invalid_src, 0)

            # Verify K2 selector is 100% invariant to `odds_decimal` permutations
            candidates_payload = json.loads(candidates_path.read_text(encoding="utf-8"))
            elig_orig = candidates_payload["eligible"] if isinstance(candidates_payload, dict) else candidates_payload
            elig_perm = copy.deepcopy(elig_orig)
            reversed_odds = [float(c.get("odds_decimal") or 1.90) for c in reversed(elig_perm)]
            for cand, new_odd in zip(elig_perm, reversed_odds):
                cand["odds_decimal"] = new_odd
                cand["odds_identification_only"] = new_odd

            home_p, _ = simulator_ft90.team_params_from_config(raw_bundle["home_params"])
            away_p, _ = simulator_ft90.team_params_from_config(raw_bundle["away_params"])
            sim = simulator_ft90.simulate_fixture_ft90(home=home_p, away=away_p, n_sims=600, seed=42)
            mask_by_key = {}
            for offer in raw_bundle["offers"]:
                ev = simulator_ft90.evaluate_offer_on_simulations(offer, sim, home_p, away_p)
                mask_by_key[offer["selection_key"]] = (ev.get("_hit_mask", 0), ev.get("_half_win_mask", 0))

            real_elig_a = []
            real_elig_b = []
            for ca, cb in zip(elig_orig, elig_perm):
                if ca["selection_key"] in mask_by_key:
                    hm, hwm = mask_by_key[ca["selection_key"]]
                    ca["_hit_mask"], ca["_half_win_mask"] = hm, hwm
                    cb["_hit_mask"], cb["_half_win_mask"] = hm, hwm
                    real_elig_a.append(ca)
                    real_elig_b.append(cb)

            sel_a = selector_k.generate_comparisons_and_select_top3(real_elig_a)
            sel_b = selector_k.generate_comparisons_and_select_top3(real_elig_b)
            self.assertEqual(
                [p["selection_key"] for p in sel_a["selected_picks"]],
                [p["selection_key"] for p in sel_b["selected_picks"]],
            )
            for pa, pb in zip(sel_a["selected_picks"], sel_b["selected_picks"]):
                self.assertAlmostEqual(pa["universal_robustness_score"], pb["universal_robustness_score"], places=9)
                self.assertAlmostEqual(pa["bradley_terry_rating"], pb["bradley_terry_rating"], places=9)

            # Verify Langfuse pre-match batch generates all 21 canonical score-create events
            batch_info = langfuse_bridge.build_run_ingestion_batch(master, bundle=alias_bundle)
            batch_events = batch_info["batch"] if isinstance(batch_info, dict) else batch_info
            score_events = [ev for ev in batch_events if ev.get("type") == "score-create"]
            self.assertEqual(len(score_events), 21)


if __name__ == "__main__":
    unittest.main()
