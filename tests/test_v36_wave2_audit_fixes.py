"""
Isolated regression & verification suite for all Wave 2.1 PONY-ULTRA 3.6 audit fixes.
Covers: team_aliases, hypergraph_db, simulator_ft90, catalog_40, selector_k,
pony_mcp_server, hook_gate, langfuse_bridge, instinct_dream, and cli.

Strictly isolated: uses TemporaryDirectory + temporary PONY_DB_PATH,
PONY_DISABLE_SENTRY=1, PONY_DISABLE_LANGFUSE=1, and mocked HTTP/subprocess edges.
Zero reads or writes against production SQLite or D:\\GOAL\\runs\\run_*.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import sqlite3
import ssl
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pony_engine import catalog_40, cli, instinct_dream, langfuse_bridge, simulator_ft90
from pony_engine.hypergraph_db import (
    PonyHypergraphDB,
    _assign_tactical_communities,
    _detect_tactical_traps,
    compute_temporal_context,
    resolve_market_graph_support,
)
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
from pony_engine.team_aliases import (
    FIFA_3LETTER_CODES,
    canonical_team_name,
    canonical_team_slug,
    expand_team_alias_tokens,
    resolve_fifa_code,
)
from scripts import hook_gate, pony_mcp_server


class TestV36Wave2AuditFixes(unittest.TestCase):
    def setUp(self) -> None:
        self._env_patch = patch.dict(
            os.environ,
            {
                "PONY_DISABLE_SENTRY": "1",
                "PONY_DISABLE_LANGFUSE": "1",
            },
            clear=False,
        )
        self._env_patch.start()

    def tearDown(self) -> None:
        self._env_patch.stop()

    def test_team_aliases_utf_uefa_and_fifa3_codes(self) -> None:
        self.assertEqual(canonical_team_name("U.S.A."), "usa")
        self.assertEqual(canonical_team_name("EE.UU."), "usa")
        self.assertEqual(canonical_team_name("United States of America"), "usa")
        self.assertEqual(canonical_team_name("Côte d'Ivoire"), "ivory coast")
        self.assertEqual(canonical_team_name("Bosnia-Herzegovina"), "bosnia and herzegovina")
        self.assertEqual(canonical_team_name("Rumanía"), "romania")
        self.assertEqual(canonical_team_name("Bulgaria"), "bulgaria")

        for uefa_team, expected_slug in (
            ("Albania", "albania"),
            ("Cyprus", "cyprus"),
            ("Estonia", "estonia"),
            ("Faroe Islands", "faroe_islands"),
            ("Georgia", "georgia"),
            ("Kosovo", "kosovo"),
            ("Latvia", "latvia"),
            ("Lithuania", "lithuania"),
            ("Malta", "malta"),
            ("Moldova", "moldova"),
            ("Montenegro", "montenegro"),
            ("San Marino", "san_marino"),
            ("Azerbaijan", "azerbaijan"),
            ("Armenia", "armenia"),
            ("Belarus", "belarus"),
            ("Gibraltar", "gibraltar"),
            ("Israel", "israel"),
            ("Kazakhstan", "kazakhstan"),
            ("Liechtenstein", "liechtenstein"),
        ):
            self.assertEqual(canonical_team_slug(uefa_team), expected_slug)

        # Case-insensitive 3-letter FIFA/UEFA/ISO map and disambiguation guards
        self.assertIn("GER", FIFA_3LETTER_CODES)
        self.assertIn("ned", FIFA_3LETTER_CODES)
        self.assertEqual(FIFA_3LETTER_CODES["GrE"], "greece")
        self.assertEqual(resolve_fifa_code("GER"), "germany")
        self.assertEqual(resolve_fifa_code("deu"), "germany")
        self.assertEqual(resolve_fifa_code("NED"), "netherlands")
        self.assertEqual(resolve_fifa_code("nld"), "netherlands")
        self.assertEqual(resolve_fifa_code("SRB"), "serbia")
        self.assertEqual(resolve_fifa_code("ROU"), "romania")
        self.assertEqual(resolve_fifa_code("FRO"), "faroe islands")
        self.assertEqual(resolve_fifa_code("KVX"), "kosovo")
        self.assertEqual(resolve_fifa_code("POR"), "portugal")
        self.assertIsNone(resolve_fifa_code("AND"))
        self.assertEqual(resolve_fifa_code("AND", allow_ambiguous=True), "andorra")
        self.assertTrue(all(len(tok) >= 4 for tok in expand_team_alias_tokens("Portugal")))

    def test_hypergraph_temporal_kickoff_future_leak_dedup_and_traps(self) -> None:
        # 1. Naive UTC timestamps normalized cleanly in compute_temporal_context
        t_24h = compute_temporal_context("2026-11-20T18:00:00", "2026-11-20T20:00:00Z")
        self.assertAlmostEqual(t_24h["hours_to_kickoff"], 2.0, places=3)
        self.assertEqual(t_24h["temporal_regime"], "MATCHDAY_24H")

        t_xi = compute_temporal_context("2026-11-20T19:15:00Z", "2026-11-20T20:00:00")
        self.assertAlmostEqual(t_xi["hours_to_kickoff"], 0.75, places=3)
        self.assertEqual(t_xi["temporal_regime"], "OFFICIAL_XI_WINDOW")

        # 2. Tactical trap & community safeguards
        traps_pos = _detect_tactical_traps(
            [
                {"node_id": "N_POS", "label": "Local domina 61% pos estéril"},
                {"node_id": "N_BLK", "label": "Visitante en LOW_BLOCK compacto"},
                {"node_id": "N_PPDA_MILD", "label": "Presión moderada PPDA 11.2"},
            ],
            [],
        )
        self.assertIn("STERILE_POSSESSION_TRAP", traps_pos)
        self.assertNotIn("HIGH_PRESS_BUILDUP_TRAP", traps_pos)

        traps_hp = _detect_tactical_traps(
            [
                {"node_id": "N_POS", "label": "64% pos local"},
                {"node_id": "N_PPDA_HIGH", "label": "PPDA 9.4 presión intensa"},
            ],
            [],
        )
        self.assertIn("HIGH_PRESS_BUILDUP_TRAP", traps_hp)

        g_nodes = [
            {"id": "N_PLAYER_ALFA", "node_id": "N_PLAYER_ALFA", "node_type": "player", "label": "Alfa"},
            {"id": "N_DUEL_AWAY_VS_ALFA", "node_id": "N_DUEL_AWAY_VS_ALFA", "node_type": "tactical_duel", "label": "Away vs Alfa"},
            {"id": "cat_11_shots", "node_id": "cat_11_shots", "node_type": "market", "label": "cat_11_shots"},
        ]
        g_links = [
            {"source": "N_DUEL_AWAY_VS_ALFA", "target": "N_PLAYER_ALFA"},
            {"source": "N_PLAYER_ALFA", "target": "cat_11_shots"},
        ]
        _assign_tactical_communities(g_nodes, g_links, fixture_id="fix_home_vs_away_2026-11-20")
        by_id = {n["id"]: n for n in g_nodes}
        self.assertEqual(by_id["N_PLAYER_ALFA"]["community"], 1)

        with tempfile.TemporaryDirectory() as td:
            db = PonyHypergraphDB(db_path=Path(td) / "hg_wave2.sqlite")
            first = db.init_fixture_and_run(
                "Greece",
                "Serbia",
                competition="UNL",
                kickoff_utc="2026-11-16T19:45:00Z",
                as_of_utc="2026-11-16T17:15:00Z",
                seed=11,
            )
            for blank_ko in (None, "", "NONE", "UNSPECIFIED"):
                db.init_fixture_and_run(
                    "Greece",
                    "Serbia",
                    competition="UNL",
                    kickoff_utc=blank_ko,
                    as_of_utc="2026-11-16T17:30:00Z",
                    seed=12,
                )
            with db._connect() as conn:
                ko_saved = conn.execute(
                    "SELECT kickoff_utc FROM fixtures WHERE fixture_id = ?",
                    (first["fixture_id"],),
                ).fetchone()["kickoff_utc"]
            self.assertEqual(ko_saved, "2026-11-16T19:45:00Z")

            # load_graph_bundle: future leak flagged as_of_valid=0, duplicate (source_id, url) deduped,
            # colliding source_id with different URLs disambiguated.
            db.load_graph_bundle(
                fixture_id=first["fixture_id"],
                run_id=first["run_id"],
                nodes=[{"node_id": "N_SRC", "node_type": "tactic", "label": "Control"}],
                edges=[{"source": "N_SRC", "target": "mkt_05_total_over_1_5", "relation": "enables", "weight": 0.75, "polarity": 1}],
                sources=[
                    {"source_id": "s_ok", "url": "https://ex.com/ok", "provider": "Opta", "published_at_utc": "2026-11-16T16:00:00Z"},
                    {"source_id": "s_ok", "url": "https://ex.com/ok", "provider": "Opta", "published_at_utc": "2026-11-16T16:00:00Z"},
                    {"source_id": "s_ok", "url": "https://ex.com/alt", "provider": "Betano", "published_at_utc": "2026-11-16T17:00:00Z"},
                    {"source_id": "s_future", "url": "https://ex.com/post", "provider": "FutureFeed", "published_at_utc": "2026-11-16T18:30:00Z"},
                ],
                as_of_utc="2026-11-16T17:15:00Z",
            )
            srcs = {r["source_id"]: r for r in db.get_sources(first["run_id"])}
            self.assertEqual(len(srcs), 3)
            self.assertEqual(srcs["s_ok"]["as_of_valid"], 1)
            self.assertEqual(srcs["s_future"]["as_of_valid"], 0)
            alt_ids = [sid for sid in srcs if sid.startswith("s_ok_")]
            self.assertEqual(len(alt_ids), 1)

    def test_hypergraph_sheaf_ou_dominant_side_sister_line_and_opposite_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = PonyHypergraphDB(db_path=Path(td) / "hg_sheaf_sup.sqlite")
            init_r = db.init_fixture_and_run(
                "Greece",
                "Serbia",
                competition="UNL",
                kickoff_utc="2026-11-16T19:45:00Z",
                as_of_utc="2026-11-16T17:15:00Z",
                seed=42,
            )
            fid, rid = init_r["fixture_id"], init_r["run_id"]
            db.load_graph_bundle(
                fixture_id=fid,
                run_id=rid,
                nodes=[
                    {"node_id": "N_AWAY_SIEGE", "node_type": "tactic", "label": "AWAY HIGH_PRESS SIEGE DOMINANT"},
                    {"node_id": "N_HOME_LOW", "node_type": "tactic", "label": "HOME LOW_BLOCK"},
                ],
                edges=[
                    {"source": "N_AWAY_SIEGE", "target": "mkt_05_total_over_2_5", "relation": "causes", "weight": 0.85, "polarity": 1},
                    {"source": "N_HOME_LOW", "target": "mkt_05_total_under_2_5", "relation": "causes", "weight": 0.65, "polarity": 1},
                    {"source": "N_AWAY_SIEGE", "target": "mkt_07_total_over_8_5", "relation": "enables", "weight": 0.80, "polarity": 1},
                    {"source": "N_HOME_LOW", "target": "mkt_07_total_under_8_5", "relation": "enables", "weight": 0.55, "polarity": 1},
                    {"source": "N_AWAY_SIEGE", "target": "mkt_12_away_shots_over_13_5", "relation": "causes", "weight": 0.78, "polarity": 1},
                    {"source": "N_AWAY_SIEGE", "target": "mkt_11_home_shots_over_11_5", "relation": "enables", "weight": 0.70, "polarity": 1},
                    {"source": "N_HOME_LOW", "target": "mkt_11_home_shots_under_11_5", "relation": "causes", "weight": 0.85, "polarity": 1},
                ],
                observations=[
                    {"subject_id": "away", "metric": "possession_share", "value": 0.65},
                    {"subject_id": "away", "metric": "field_tilt", "value": 0.66},
                ],
            )
            sheaf = db.detect_sheaf_contradictions(fid, rid)
            flagged = {c["target_node_id"]: c for c in sheaf}
            self.assertIn("mkt_05_total_under_2_5", flagged)
            self.assertIn("mkt_07_total_under_8_5", flagged)
            self.assertIn("mkt_11_home_shots_over_11_5", flagged)
            self.assertNotIn("mkt_12_away_shots_over_13_5", flagged)
            self.assertNotIn("mkt_07_total_over_8_5", flagged)

            g_sup = db.compute_market_graph_support(fid, rid)
            self.assertEqual(g_sup["__meta__"]["dominant_side"], "away")

        # Direct resolve_market_graph_support checks for sister_line (0.95x) and opposite_blocked (<=0.45)
        g_map = {
            "mkt_07_total_over_9_5": {"graph_support": 0.80, "direct_pos": 0.80, "direct_neg": 0.0, "n_edges": 2},
            "cat_07": {"graph_support": 0.76, "direct_pos": 0.60, "direct_neg": 0.0, "n_edges": 1},
            "mkt_05_total_under_2_5": {"graph_support": 0.82, "direct_pos": 0.90, "direct_neg": 0.0, "n_edges": 2},
            "cat_05": {"graph_support": 0.78, "direct_pos": 0.70, "direct_neg": 0.0, "n_edges": 1},
        }
        sis = resolve_market_graph_support(
            sel_key="mkt_07_total_over_8_5",
            cat_id="07",
            target="total",
            direction="over",
            family="corners",
            graph_map=g_map,
            line=8.5,
        )
        self.assertIsNotNone(sis)
        self.assertEqual(sis["support_source"], "sister_line")
        self.assertAlmostEqual(sis["graph_support"], round(0.80 * 0.95, 4), places=4)

        opp_c07 = resolve_market_graph_support(
            sel_key="mkt_07_total_under_8_5",
            cat_id="07",
            target="total",
            direction="under",
            family="corners",
            graph_map=g_map,
            line=8.5,
        )
        self.assertIsNotNone(opp_c07)
        self.assertEqual(opp_c07["support_source"], "opposite_blocked")
        self.assertLessEqual(opp_c07["graph_support"], 0.45)

        opp_c05 = resolve_market_graph_support(
            sel_key="mkt_05_total_over_2_5",
            cat_id="05",
            target="total",
            direction="over",
            family="goals",
            graph_map=g_map,
            line=2.5,
        )
        self.assertIsNotNone(opp_c05)
        self.assertEqual(opp_c05["support_source"], "opposite_blocked")
        self.assertLessEqual(opp_c05["graph_support"], 0.45)

    def test_simulator_and_catalog40_wave2_fixes(self) -> None:
        # 1. catalog_40 benchmark Cat 25 carries dnp_rule_verified=True & keywords aligned
        self.assertIn("1t", catalog_40.FORBIDDEN_MARKET_KEYWORDS)
        self.assertIn("1h", catalog_40.FORBIDDEN_MARKET_KEYWORDS)
        bench_sim = simulate_fixture_ft90(TeamParams(name="H", expected_goals=1.5), TeamParams(name="A", expected_goals=1.1), n_sims=200, seed=7)
        cat25_benches = catalog_40.generate_canonical_benchmark_offers(bench_sim["records"], ["25"])
        self.assertTrue(len(cat25_benches) >= 2 and all(o.get("dnp_rule_verified") is True for o in cat25_benches))

        # 2. Integer AH Cat 06 non_push_denom + DNB Cat 03 stress_pushes (both NumPy & pure-Python paths)
        records_dnb = []
        records_ah = []
        for idx in range(100):
            if idx < 20:
                gh_d, ga_d, gh_a, ga_a, t = 1, 1, 2, 1, 0.85
            elif idx < 36:
                gh_d, ga_d, gh_a, ga_a, t = 2, 0, 2, 0, 0.85
            elif idx < 40:
                gh_d, ga_d, gh_a, ga_a, t = 0, 1, 1, 1, 0.85
            elif idx < 50:
                gh_d, ga_d, gh_a, ga_a, t = 0, 0, 1, 0, 1.05
            elif idx < 80:
                gh_d, ga_d, gh_a, ga_a, t = 2, 0, 2, 0, 1.05
            else:
                gh_d, ga_d, gh_a, ga_a, t = 0, 2, 0, 1, 1.05
            records_dnb.append(
                {"tempo": t, "goals_h_1": 0, "goals_a_1": 0, "goals_h": gh_d, "goals_a": ga_d, "goal_diff": gh_d - ga_d, "fouls_total": 22, "players": {}}
            )
            records_ah.append(
                {"tempo": t, "goals_h_1": 0, "goals_a_1": 0, "goals_h": gh_a, "goals_a": ga_a, "goal_diff": gh_a - ga_a, "fouls_total": 22, "players": {}}
            )
        h_det, a_det = TeamParams(name="HomeFC"), TeamParams(name="AwayFC")
        ah_np = evaluate_offer_on_simulations(
            {"selection_key": "ah_h_m1", "category_id": "06", "target": "home", "direction": "home", "line": -1.0},
            {"records": records_ah},
            h_det,
            a_det,
        )
        dnb_np = evaluate_offer_on_simulations(
            {"selection_key": "dnb_h", "category_id": "03", "target": "home", "direction": "home"},
            {"records": records_dnb},
            h_det,
            a_det,
        )
        with patch.object(simulator_ft90, "_np", None):
            ah_py = evaluate_offer_on_simulations(
                {"selection_key": "ah_h_m1", "category_id": "06", "target": "home", "direction": "home", "line": -1.0},
                {"records": records_ah},
                h_det,
                a_det,
            )
            dnb_py = evaluate_offer_on_simulations(
                {"selection_key": "dnb_h", "category_id": "03", "target": "home", "direction": "home"},
                {"records": records_dnb},
                h_det,
                a_det,
            )
        # In records_det: draws=30 -> non_push_denom=70, wins=46 -> prob = 46/70; adverse draws=20, adverse non-push=20 -> p_stress=16/20=0.8
        expected_prob = round(46.0 / 70.0, 4)
        self.assertEqual(ah_np["probability"], expected_prob)
        self.assertEqual(dnb_np["probability"], expected_prob)
        self.assertEqual(ah_py["probability"], expected_prob)
        self.assertEqual(dnb_py["probability"], expected_prob)
        self.assertEqual(ah_np["computed_stress_survival"], dnb_np["computed_stress_survival"])
        self.assertEqual(dnb_np["computed_stress_survival"], dnb_py["computed_stress_survival"])
        self.assertGreater(dnb_np["computed_stress_survival"], 0.65)

        # 3. UNDER tail safety uses skew_adj = 0.0 (symmetric vs exact z_raw)
        skew_records = [
            {
                "tempo": 1.0,
                "goals_h_1": 0,
                "goals_a_1": 0,
                "goals_h": 1,
                "goals_a": 0,
                "goal_diff": 1,
                "fouls_total": 20,
                "corners_total": 12 if i < 15 else 7,
                "players": {},
            }
            for i in range(100)
        ]
        ev_u = evaluate_offer_on_simulations(
            {"selection_key": "c_u_10_5", "category_id": "07", "target": "total", "direction": "under", "line": 10.5},
            {"records": skew_records},
            h_det,
            a_det,
        )
        expected_z = round((10.5 - ev_u["expected_stat"]) / max(0.25, ev_u["std_stat"]), 4)
        self.assertAlmostEqual(ev_u["z_buffer"], expected_z, places=3)
        expected_tail = round(1.0 / (1.0 + math.exp(-1.75 * ev_u["z_buffer"])), 4)
        self.assertAlmostEqual(ev_u["tail_safety"], expected_tail, places=4)

        # 4. Cat 25 group=7 + UNAVAILABLE player status + referee_foul_multiplier vs referee_discipline_multiplier isolation
        dom_h = TeamParams(
            name="Dominant",
            expected_goals=2.0,
            expected_shots=18.0,
            ppda=8.8,
            possession_share=0.66,
            field_tilt=0.65,
            expected_fouls=12.0,
            expected_cards=2.4,
            player_profiles=[
                {"player": "Main GK", "role": "GK", "share": 0.0, "starter_confirmed": True, "expected_minutes": 90},
                {"player": "Out Wing", "role": "W", "share": 0.20, "status": "INJURED", "starter_confirmed": False},
            ],
        )
        sub_a = TeamParams(
            name="Underdog",
            expected_goals=0.8,
            expected_shots=8.0,
            ppda=15.0,
            possession_share=0.34,
            field_tilt=0.35,
            expected_fouls=12.0,
            expected_cards=2.4,
        )
        sim_dom = simulate_fixture_ft90(dom_h, sub_a, n_sims=400, seed=42)

        bal_hi_h = TeamParams(
            name="BalH",
            expected_goals=1.2,
            expected_fouls=12.0,
            expected_cards=2.2,
            referee_foul_multiplier=0.75,
            referee_discipline_multiplier=1.30,
        )
        bal_hi_a = TeamParams(
            name="BalA",
            expected_goals=1.2,
            expected_fouls=12.0,
            expected_cards=2.2,
            referee_foul_multiplier=0.75,
            referee_discipline_multiplier=1.30,
        )
        bal_lo_h = TeamParams(
            name="BalH",
            expected_goals=1.2,
            expected_fouls=12.0,
            expected_cards=2.2,
            referee_foul_multiplier=0.75,
            referee_discipline_multiplier=0.80,
        )
        bal_lo_a = TeamParams(
            name="BalA",
            expected_goals=1.2,
            expected_fouls=12.0,
            expected_cards=2.2,
            referee_foul_multiplier=0.75,
            referee_discipline_multiplier=0.80,
        )
        sim_hi = simulate_fixture_ft90(bal_hi_h, bal_hi_a, n_sims=500, seed=42)
        sim_lo = simulate_fixture_ft90(bal_lo_h, bal_lo_a, n_sims=500, seed=42)
        mean_fouls_hi = sum(r["fouls_h"] for r in sim_hi["records"]) / 500.0
        mean_cards_hi = sum(r["cards_h"] for r in sim_hi["records"]) / 500.0
        mean_cards_lo = sum(r["cards_h"] for r in sim_lo["records"]) / 500.0
        self.assertLess(mean_fouls_hi, 10.5)
        self.assertGreater(mean_cards_hi, mean_cards_lo + 0.70)

        out_ev = evaluate_offer_on_simulations(
            {"selection_key": "mkt_17_out_o0_5", "category_id": "17", "target": "player", "player_name": "Out Wing", "direction": "over", "line": 0.5},
            sim_dom,
            dom_h,
            sub_a,
        )
        self.assertEqual(out_ev["status"], "NO_DISPONIBLE")
        self.assertFalse(out_ev["starter_confirmed"])

        gk_ev = evaluate_offer_on_simulations(
            {"selection_key": "mkt_25_home_o1_5", "category_id": "25", "target": "home", "player_name": "Main GK", "direction": "over", "line": 1.5},
            sim_dom,
            dom_h,
            sub_a,
        )
        self.assertTrue(gk_ev["gk_idle_dominant_trap"])
        self.assertEqual(gk_ev["resolved_player"], "Main GK")
        self.assertAlmostEqual(gk_ev["own_ppda"], 8.8, places=2)
        self.assertLess(gk_ev["rival_effective_shots"], 10.5)

        # 5. MIDBLOCK does NOT block inst_08 -0.04, whereas LOW_BLOCK DOES preserve block without structural collapse
        h_mid = TeamParams(name="Portugal", expected_goals=1.8, expected_corners=6.0, opponent_block_rate=0.24)
        a_mid = TeamParams(name="Denmark", expected_goals=1.0, expected_corners=4.0)
        apply_causal_graph_to_params(
            h_mid,
            a_mid,
            nodes=[
                {"node_id": "n_tac_den_midblock_transitions", "node_type": "tactic", "label": "Midblock Denmark"},
                {"node_id": "n_ctx_denmark_christensen_out", "node_type": "context", "label": "Denmark DEF_CRISIS Christensen out"},
            ],
            edges=[],
        )
        self.assertAlmostEqual(h_mid.opponent_block_rate, 0.254, places=4)

        h_low = TeamParams(name="Portugal", expected_goals=1.8, expected_corners=6.0, opponent_block_rate=0.24)
        a_low = TeamParams(name="Denmark", expected_goals=1.0, expected_corners=4.0)
        apply_causal_graph_to_params(
            h_low,
            a_low,
            nodes=[
                {"node_id": "n_tac_den_low_block", "node_type": "tactic", "label": "LOW_BLOCK Denmark"},
                {"node_id": "n_ctx_denmark_christensen_out", "node_type": "context", "label": "Denmark DEF_CRISIS Christensen out"},
            ],
            edges=[],
        )
        self.assertAlmostEqual(h_low.opponent_block_rate, 0.294, places=4)
        self.assertAlmostEqual(h_low.opponent_block_rate - h_mid.opponent_block_rate, 0.04, places=4)

    def test_selector_k_wave2_fixes(self) -> None:
        # 1. Rival GK causal isolation via player_name + directional Sheaf isolation + Cat 25 dominant veto vs line 0.5 Pickford
        n = 64
        # Deterministic mutually orthogonal masks across 64 trials:
        # m_coll1 (goals): bits 0..47 (P=0.75)
        # m_coll2 (corners): interleaved balanced half-set P=0.75 (0,1,2 in each 4 -> phi=0, lift=1.0)
        # m_gk_dom (saves, line=1.5): bits shifted by 2 -> P=0.75
        # m_gk_05 (saves, line=0.5): low line <= 0.5 exempt from trap veto
        # m_high_lift (cards): hits on SAME subset bits 0..47 as goals (phi=1 or let's craft P_A=0.25, P_B=0.25, Wait: test universal lift>1.35 & phi<=0.45!)
        def _bits(idxs):
            hv = [1 if i in idxs else 0 for i in range(n)]
            mask = 0
            for i, b in enumerate(hv):
                if b:
                    mask |= 1 << i
            return hv, mask

        def _cand(sk, cid, tgt, direc, fam, line, idxs, pname="", gk_trap=False, **extra):
            hv, mask = _bits(idxs)
            prob = len(idxs) / n
            off = {
                "selection_key": sk,
                "category_id": cid,
                "market_title": sk,
                "target": tgt,
                "direction": direc,
                "line": line,
                "odds_decimal": 1.80,
                "authentic_offer": True,
                "dnp_rule_verified": True,
                **({"player_name": pname} if pname else {}),
            }
            sim = {
                "selection_key": sk,
                "category_id": cid,
                "target": tgt,
                "direction": direc.lower(),
                "line": line,
                "resolved_player": pname,
                "status": "OK",
                "probability": prob,
                "ci_95_low": round(max(0.55, prob - 0.06), 4),
                "ci_95_high": min(0.99, prob + 0.06),
                "tail_safety": 0.78,
                "computed_stress_survival": round(prob * 0.92, 4),
                "expected_stat": (line or 1.0) + 1.0,
                "std_stat": 1.2,
                "starter_confirmed": True,
                "gk_idle_dominant_trap": gk_trap,
                "hit_vector": hv,
                "hit_mask": mask,
                "half_win_mask": 0,
                **extra,
            }
            return off, sim

        # Construct A (48/64 = 0.75) and B (32/64 = 0.50 with 30/32 inside A -> Lift = (30/64)/(0.75*0.50)=1.25; let's get Lift>1.35 and phi<=0.45!)
        # For P_A=0.5625 (36/64) and P_B=0.50 (32/64) with overlap 26/64:
        # P(A&B) = 26/64 = 0.40625; Lift = 0.40625 / (0.5625 * 0.50) = 1.444 > 1.35!
        # var_A = 0.5625*0.4375 = 0.24609; var_B = 0.25; cov = 0.40625 - 0.28125 = 0.125; phi = 0.125 / sqrt(0.06152) = 0.504 (>0.45)
        # Try P_A = 0.50 (32/64), P_B = 0.375 (24/64)? No, low CI. Try P_A=0.59375 (38/64), P_B=0.59375 (38/64), overlap 31/64:
        # P(A&B) = 31/64 = 0.484375; Lift = 0.484375 / (0.59375*0.59375) = 1.374 > 1.35!
        # cov = 0.484375 - 0.352539 = 0.131836; var = 0.59375*0.40625 = 0.24121; phi = 0.131836 / 0.24121 = 0.546.
        # Actually whenever P(A) >= 0.55 and P(B) >= 0.55, Lift = (cov + pA*pB)/(pA*pB) = 1 + phi*sqrt((1-pA)(1-pB)/(pA*pB)).
        # If pA=0.55, pB=0.55: max factor sqrt(0.45^2/0.55^2) = 0.818 -> for Lift=1.36, phi = 0.36/0.818 = 0.440 <= 0.45!
        # Let's check exact integers for N=64: pA=35/64=0.546875, pB=35/64=0.546875, overlap k=26/64=0.40625 ->
        # Lift = (26*64)/(35*35) = 1664/1225 = 1.3584 > 1.35!
        # phi = (26*64 - 35*35)/(35*(64-35)) = (1664 - 1225)/(35*29) = 439/1015 = 0.4325 <= 0.45!
        idxs_a = set(range(35))
        idxs_b = set(range(26)) | set(range(35, 44))  # 26 + 9 = 35
        # Orthogonal third index set: every 2nd/3rd across 64 -> ~independent with both A and B (36 bits)
        idxs_orth = {i for i in range(64) if i % 5 in (0, 2, 4)}  # 39/64, evenly distributed across A and B

        o_g, s_g = _cand("mkt_05_total_over_1_5", "05", "match", "OVER", "goals", 1.5, idxs_a)
        o_gu, s_gu = _cand("mkt_05_total_under_1_5", "05", "match", "UNDER", "goals", 1.5, idxs_b)
        o_c, s_c = _cand("mkt_07_total_over_8_5", "07", "match", "OVER", "corners", 8.5, idxs_b)
        o_k, s_k = _cand("mkt_09_total_under_4_5", "09", "cards" if False else "match", "UNDER", "cards", 4.5, idxs_orth)
        o_gk_dom, s_gk_dom = _cand(
            "mkt_25_home_over_1_5",
            "25",
            "home",
            "OVER",
            "saves",
            1.5,
            idxs_orth | {1, 3},
            pname="Dom Keeper",
            gk_trap=True,
            own_ppda=9.0,
            own_possession_share=0.65,
            rival_effective_shots=9.2,
            rival_field_tilt=0.40,
            rival_expected_sot=2.8,
        )
        o_gk_away, s_gk_away = _cand(
            "mkt_25_away_over_0_5",
            "25",
            "away",
            "OVER",
            "saves",
            0.5,
            idxs_orth,
            pname="Pickford Keeper",
            gk_trap=False,
            rival_effective_shots=15.0,
            rival_field_tilt=0.55,
            rival_expected_sot=4.6,
        )

        # Boost probability/CI on A, B, orth so they clear min_robustness_threshold=0.52 cleanly
        for sm in (s_g, s_c, s_k, s_gk_dom, s_gk_away):
            sm["ci_95_low"] = 0.68
            sm["probability"] = max(sm["probability"], 0.74)

        g_support = {
            "__meta__": {"dominant_side": "home", "tactical_traps": ["HIGH_PRESS_BUILDUP_TRAP"], "graphed_player_cats": ["25"]},
            "player_cat:25:dom_keeper": {"graph_support": 0.40, "n_edges": 1},
            "player_cat:25:pickford_keeper": {"graph_support": 0.88, "n_edges": 2, "two_hop_flow": 0.2},
            "mkt_05_total_over_1_5": {"graph_support": 0.86, "n_edges": 2},
            "mkt_05_total_under_1_5": {"graph_support": 0.80, "n_edges": 2},
            "mkt_07_total_over_8_5": {"graph_support": 0.85, "n_edges": 2},
            "mkt_09_total_under_4_5": {"graph_support": 0.84, "n_edges": 2},
        }
        contradictions = {"cat_05_under": {"frustration_score": 0.45}}
        elig, _ = evaluate_universal_eligibility(
            [o_g, o_gu, o_c, o_k, o_gk_dom, o_gk_away],
            {
                "mkt_05_total_over_1_5": s_g,
                "mkt_05_total_under_1_5": s_gu,
                "mkt_07_total_over_8_5": s_c,
                "mkt_09_total_under_4_5": s_k,
                "mkt_25_home_over_1_5": s_gk_dom,
                "mkt_25_away_over_0_5": s_gk_away,
            },
            contradictions,
            graph_support_by_node=g_support,
        )
        by_sk = {e["selection_key"]: e for e in elig}
        # Directional Sheaf only penalizes UNDER, never OVER
        self.assertEqual(by_sk["mkt_05_total_over_1_5"]["frustration_penalty"], 0.0)
        self.assertEqual(by_sk["mkt_05_total_under_1_5"]["frustration_penalty"], 0.45)
        # Rival GK causal isolation via player_name
        self.assertLess(by_sk["mkt_25_home_over_1_5"]["graph_causal_support"], by_sk["mkt_25_away_over_0_5"]["graph_causal_support"])
        self.assertTrue(by_sk["mkt_25_home_over_1_5"]["gk_idle_dominant_trap"])
        self.assertFalse(by_sk["mkt_25_away_over_0_5"]["gk_idle_dominant_trap"])

        sel = generate_comparisons_and_select_top3(elig, min_robustness_threshold=0.52)
        picked = {p["selection_key"] for p in sel["selected_picks"]}
        reasons_joined = "\n".join(sel["coverage_certificate"]["razones_y_limites"])
        # Dominant GK line >= 1.5 vetoed when >=2 non-GK collective picks exist
        self.assertNotIn("mkt_25_home_over_1_5", picked)
        # A (goals) & B (corners) share abs(phi)=0.4325 <= 0.45 yet Lift=1.3584 > 1.35 -> universal Lift veto catches pair!
        self.assertFalse({"mkt_05_total_over_1_5", "mkt_07_total_over_8_5"} <= picked, f"Lift>1.35 pair leaked into Top3: {picked}")
        self.assertIn("Lift=1.36x", reasons_joined)

    def test_hook_gate_and_mcp_server_wave2_fixes(self) -> None:
        # 1. 1:1 orphan parity + not_offered_verified_categories + Cat 06 quarter/sides + market_title + bookmaker/TEMPORAL_FUTURE_LEAK/FIFA 21d + PROJECTED_STARTER window
        bundle_ok = {
            "fixture_id": "fix_ni_roi",
            "competition": "UEFA Nations League",
            "as_of_utc": "2026-11-16T18:00:00Z",
            "kickoff_utc": "2026-11-16T20:45:00Z",  # 2.75h > 1.25h (MATCHDAY_24H)
            "referee": "REFEREE_UNCONFIRMED",
            "home_params": {
                "name": "Northern Ireland",
                "possession_share": 0.62,
                "field_tilt": 0.58,
                "expected_xg": 1.6,
                "expected_xga": 0.9,
                "matches_21d": 4,
                "sample_n": 8,
                "coach": "Michael O'Neill",
                "coach_tenure_matches": 20,
                "player_profiles": [
                    {
                        "player": "Conor Bradley",
                        "role": "FB",
                        "share": 0.09,
                        "starter_confirmed": False,
                        "status": "PROJECTED_STARTER",
                        "expected_minutes": 85,
                    }
                ],
            },
            "away_params": {
                "name": "Republic of Ireland",
                "possession_share": 0.50,
                "field_tilt": 0.42,
                "expected_xg": 1.0,
                "expected_xga": 2.4,
                "opponent_block_rate": 0.27,
                "matches_21d": 2,
                "sample_n": 8,
                "coach": "Heimir Hallgrimsson",
                "coach_tenure_matches": 10,
                "player_profiles": [],
            },
            "sources": [
                {"source_id": "s1", "provider": "Betano", "published_at_utc": "2026-11-16T19:00:00Z"},
                {"source_id": "s2", "provider": "Opta", "published_at_utc": "2026-11-16T17:00:00Z"},
            ],
            "observations": [
                {"subject_id": "home", "metric": "xg", "value": 1.6, "provider": "unknown_feed"},
            ],
            "nodes": [
                {"node_id": "N_PRESS", "node_type": "tactic", "label": "LOW_BLOCK", "epistemic_tag": "EXTRACTED"},
                {"node_id": "N_PLAYER_BRADLEY", "node_type": "player", "label": "Conor Bradley", "epistemic_tag": "EXTRACTED"},
            ],
            "causal_edges": [
                {"source": "N_PRESS", "target": "mkt_06_ah_northern_ireland_-0.25", "relation": "enables", "epistemic_tag": "EXTRACTED"},
                {"source": "N_PLAYER_BRADLEY", "target": "cat_17_bradley", "relation": "enables", "epistemic_tag": "EXTRACTED"},
            ],
            "not_offered_verified_categories": ["02", "03"],
            "offers": [
                {
                    "selection_key": "mkt_06_ah_northern_ireland_-0.25",
                    "category_id": "06",
                    "target": "match",
                    "direction": "handicap",
                    "line": -0.25,
                    "odds_decimal": 1.90,
                    "bookmaker": "UnbackedBook",
                },
                {
                    "selection_key": "mkt_17_conor_bradley_over_0_5",
                    "category_id": "17",
                    "target": "player",
                    "player_name": "Conor Bradley",
                    "direction": "over",
                    "line": 0.5,
                    "odds_decimal": 1.75,
                    "provider": "Betano",
                    "dnp_rule_verified": True,
                },
                {
                    "selection_key": "mkt_07_player_1haaland_corners",
                    "category_id": "07",
                    "target": "total",
                    "direction": "over",
                    "line": 8.5,
                    "odds_decimal": 1.85,
                    "provider": "Betano",
                },
            ],
        }
        ok_hg, _ = hook_gate._validate_input_bundle_content(json.dumps(bundle_ok))
        self.assertTrue(ok_hg)
        v_res = pony_mcp_server.validate_bundle_dict(bundle_ok)
        self.assertTrue(v_res["valid"], v_res["errors"])
        # Only mkt_07_player_1haaland_corners is orphan (mkt_06 connected directly, mkt_17 via N_PLAYER_BRADLEY -> cat_17_bradley)
        self.assertEqual(v_res["orphan_offers_count"], 1)
        self.assertEqual(v_res["offered_categories_count"], 3)
        self.assertEqual(v_res["not_offered_verified_categories_count"], 2)
        self.assertEqual(v_res["unknown_categories_count"], 35)
        # Temporal PROJECTED_STARTER outside 1.25h passes starters_ok=True
        self.assertTrue(v_res["deep_dive_5_pillars"]["starters_ok"])
        self.assertFalse(v_res["deep_dive_5_pillars"]["referee_ok"])
        warns = "\n".join(v_res["warnings"])
        for needle in (
            "Offer provider(s) absent from sources[]: ['UnbackedBook']",
            "Observation provider(s) absent from sources[]: ['unknown_feed']",
            "TEMPORAL_FUTURE_LEAK",
            "Possession share sum=1.120",
            "matches_21d > 3",
            "Away expected_xga=2.40 > 2.2",
            "REFEREE_UNCONFIRMED",
            "left UNKNOWN",
        ):
            self.assertIn(needle, warns)

        # Verify 1:1 orphan parity against PonyHypergraphDB.compute_market_graph_support
        with tempfile.TemporaryDirectory() as td:
            db = PonyHypergraphDB(db_path=Path(td) / "orphan_parity.sqlite")
            db.load_graph_bundle("fix_ni_roi", "run_op", bundle_ok["nodes"], bundle_ok["causal_edges"])
            g_map = db.compute_market_graph_support("fix_ni_roi", "run_op")
            db_orphans = [
                o["selection_key"]
                for o in bundle_ok["offers"]
                if resolve_market_graph_support(
                    sel_key=o["selection_key"],
                    cat_id=o["category_id"],
                    target=o["target"],
                    direction=o["direction"],
                    family="",
                    graph_map=g_map,
                    line=o.get("line"),
                    player_name=o.get("player_name"),
                )
                is None
            ]
            self.assertEqual(len(db_orphans), v_res["orphan_offers_count"])

        # Premature starter_confirmed=True at 2.75h triggers warning + starters_ok=False without valid=False
        b_prem = json.loads(json.dumps(bundle_ok))
        b_prem["home_params"]["player_profiles"][0]["starter_confirmed"] = True
        v_prem = pony_mcp_server.validate_bundle_dict(b_prem)
        self.assertTrue(v_prem["valid"])
        self.assertFalse(v_prem["deep_dive_5_pillars"]["starters_ok"])
        self.assertTrue(any("OFFICIAL_XI_WINDOW" in w for w in v_prem["warnings"]))

        # Bad structural rejections in both hook_gate & pony_mcp_server
        for mut in (
            lambda b: b.update({"not_offered_verified_categories": ["41"]}),
            lambda b: b.update({"not_offered_verified_categories": ["07"]}),
            lambda b: b["offers"][0].update({"line": -0.3}),
            lambda b: b["offers"][0].update({"target": "draw", "direction": "x", "line": -0.5}),
            lambda b: b["offers"][0].update({"selection_key": "mkt_06_ah_ireland_-0.5", "target": "match"}),
            lambda b: b["offers"][2].update({"line": None}),
            lambda b: b["offers"][2].update({"direction": "match"}),
            lambda b: b["offers"][2].update({"market_title": "Corners 1ª Mitad"}),
            lambda b: b["offers"][2].update({"selection_key": "mkt_07_1t_corners"}),
        ):
            bad_b = json.loads(json.dumps(bundle_ok))
            mut(bad_b)
            self.assertFalse(hook_gate._validate_input_bundle_content(json.dumps(bad_b))[0])
            self.assertFalse(pony_mcp_server.validate_bundle_dict(bad_b)["valid"])

        # pony_init_run(as_of_utc=...) & pony_run_pipeline update_workspace_graph guard
        with tempfile.TemporaryDirectory() as td:
            tmp_ws = Path(td)
            tmp_db = tmp_ws / "mcp_guard.sqlite"
            with (
                patch.dict(os.environ, {"PONY_DB_PATH": str(tmp_db)}),
                patch.object(pony_mcp_server, "BASE_DIR", tmp_ws),
                patch.object(pony_mcp_server, "_ensure_fresh_engine_modules", return_value=False),
            ):
                init_info = pony_mcp_server.handle_tool_call(
                    "pony_init_run",
                    {
                        "home": "HomeFC",
                        "away": "AwayFC",
                        "kickoff_utc": "2026-11-20T20:00:00Z",
                        "as_of_utc": "2026-11-20T19:00:00Z",
                        "seed": 5,
                    },
                )
                self.assertEqual(init_info["as_of_utc"], "2026-11-20T19:00:00Z")
                self.assertEqual(init_info["temporal_core"]["temporal_regime"], "OFFICIAL_XI_WINDOW")

                captured = []
                with patch.object(cli, "cmd_run_pipeline", side_effect=lambda ns: captured.append(ns)):
                    pony_mcp_server.handle_tool_call("pony_run_pipeline", {"run_id": init_info["run_id"], "no_langfuse": True})
                    self.assertFalse(captured[-1].update_workspace_graph)
                    pony_mcp_server.handle_tool_call(
                        "pony_run_pipeline",
                        {"run_id": init_info["run_id"], "no_langfuse": True, "update_workspace_graph": True},
                    )
                    self.assertTrue(captured[-1].update_workspace_graph)

    def test_langfuse_bridge_wave2_fixes(self) -> None:
        # 1. Shared SSLContext on _get_http_pool() singleton
        with patch.object(langfuse_bridge, "_HTTP_POOL", None):
            pool1 = langfuse_bridge._get_http_pool()
            pool2 = langfuse_bridge._get_http_pool()
            if pool1 is not None:
                self.assertIs(pool1, pool2)
                ssl_ctx = pool1.connection_pool_kw.get("ssl_context")
                self.assertIsInstance(ssl_ctx, ssl.SSLContext)

        # 2. ensure_score_configs & query_langfuse_metrics filter synthetic test score names
        live_cfg = {"configured": True, "public_key": "pk-unit-1", "secret_key": "sk-unit-1", "host": "https://cloud.langfuse.com"}
        posted_names = []

        def _fake_http_cfgs(method, path, payload=None):
            if method == "GET" and "score-configs" in path:
                return 200, {
                    "data": [
                        {"id": "cfg_test", "name": "test_score", "projectId": "proj_1"},
                        {"id": "cfg_test_b", "name": "test_bool_score", "projectId": "proj_1"},
                        {"id": "cfg_real", "name": "empirical_brier_score", "projectId": "proj_1"},
                    ]
                }
            if method == "POST" and "score-configs" in path:
                posted_names.append(payload["name"])
                return 201, {"id": f"cfg_{payload['name']}", "projectId": "proj_1"}
            return 200, {"data": []}

        with (
            patch.dict(os.environ, {"PONY_DISABLE_LANGFUSE": "0"}),
            patch.object(langfuse_bridge, "_is_ephemeral_or_disabled_test", return_value=False),
            patch.object(langfuse_bridge, "get_langfuse_config", return_value=live_cfg),
            patch.object(langfuse_bridge, "_http_request", side_effect=_fake_http_cfgs),
            patch.object(langfuse_bridge, "_SCORE_CONFIG_CACHE", {}),
            patch.object(langfuse_bridge, "_SCORE_CONFIG_CACHE_BY_CONTEXT", {}),
            patch.object(langfuse_bridge, "_PROJECT_ID", None),
            patch.object(langfuse_bridge, "_PROJECT_ID_BY_CONTEXT", {}),
            patch.object(langfuse_bridge, "_SCORE_CONFIG_ACTIVE_CONTEXT", None),
        ):
            cfg_res = langfuse_bridge.ensure_score_configs(force=False)
            self.assertEqual(cfg_res["status"], "OK")
            self.assertNotIn("test_score", cfg_res["configs"])
            self.assertNotIn("test_bool_score", cfg_res["configs"])
            self.assertIn("empirical_brier_score", cfg_res["configs"])
            self.assertNotIn("empirical_brier_score", posted_names)

        def _fake_http_q(method, path, payload=None):
            if "scores" in path and "v3" in path:
                return 200, {"data": [{"name": "test_score", "value": 1.0}, {"name": "pick_prob_model", "value": 0.74}]}
            if "score-configs" in path:
                return 200, {"data": [{"name": "test_bool_score"}, {"name": "empirical_brier_score"}]}
            return 200, {"data": []}

        with (
            patch.dict(os.environ, {"PONY_DISABLE_LANGFUSE": "0"}),
            patch.object(langfuse_bridge, "_is_ephemeral_or_disabled_test", return_value=False),
            patch.object(langfuse_bridge, "get_langfuse_config", return_value=live_cfg),
            patch.object(langfuse_bridge, "_http_request", side_effect=_fake_http_q),
        ):
            qm = langfuse_bridge.query_langfuse_metrics(limit=5)
            self.assertEqual(qm["scores_count_returned"], 1)
            self.assertEqual(qm["recent_scores"][0]["name"], "pick_prob_model")
            self.assertEqual(qm["score_configs_count_returned"], 1)

        # 3. ingest_post_mortem_scores excludes PUSH/VOID from hit_rate and prioritizes pick_rank in (1, 2, 3)
        ingested_batches = []

        def _fake_http_pm(method, path, payload=None):
            if method == "POST" and "ingestion" in path:
                ingested_batches.append(payload)
                return 207, {"successes": [{"id": e["id"]} for e in payload["batch"]], "errors": []}
            return 200, {}

        pm_outcomes = [
            {"selection_key": "unranked_lose", "category_id": "01", "probability": 0.60, "actual_outcome": 0.0, "settlement_status": "LOSS"},
            {"selection_key": "rank2_push", "category_id": "17", "probability": 0.72, "actual_outcome": 0.5, "settlement_status": "PUSH", "pick_rank": 2},
            {"selection_key": "rank1_win", "category_id": "05", "probability": 0.75, "actual_outcome": 1.0, "settlement_status": "WIN", "pick_rank": 1},
            {"selection_key": "rank3_win", "category_id": "07", "probability": 0.70, "actual_outcome": 1.0, "settlement_status": "WIN", "pick_rank": 3},
        ]
        with (
            patch.dict(os.environ, {"PONY_DISABLE_LANGFUSE": "0"}),
            patch.object(langfuse_bridge, "_is_ephemeral_or_disabled_test", return_value=False),
            patch.object(langfuse_bridge, "get_langfuse_config", return_value=live_cfg),
            patch.object(langfuse_bridge, "_http_request", side_effect=_fake_http_pm),
            patch.object(langfuse_bridge, "_SCORE_CONFIG_CACHE", {"empirical_brier_score": "c1"}),
            patch.object(langfuse_bridge, "_SCORE_CONFIG_CACHE_BY_CONTEXT", {("https://cloud.langfuse.com", "pk-unit-1"): {"empirical_brier_score": "c1"}}),
            patch.object(langfuse_bridge, "_SCORE_CONFIG_ACTIVE_CONTEXT", ("https://cloud.langfuse.com", "pk-unit-1")),
            patch.object(langfuse_bridge, "add_to_annotation_queue", return_value={"ok": True}),
        ):
            pm_sync = langfuse_bridge.ingest_post_mortem_scores(
                run_id="run_20261116_pm_test",
                fixture_id="fix_pm_test",
                calibration_res={"calibration": {"n": 3, "brier_score": 0.16, "log_loss": 0.45}},
                evaluated_outcomes=pm_outcomes,
            )
            self.assertTrue(pm_sync["synced"])
            events = ingested_batches[0]["batch"]
            bodies = [e["body"] for e in events]
            hit_ev = next(b for b in bodies if b["name"] == "empirical_hit_rate")
            self.assertAlmostEqual(hit_ev["value"], round(2.0 / 3.0, 4), places=4)
            pick_comments = [b["comment"] for b in bodies if b["name"] == "pick_empirical_hit"]
            self.assertEqual(len(pick_comments), 2)
            self.assertTrue(any("Pick #1" in c and "rank1_win" in c for c in pick_comments))
            self.assertTrue(any("Pick #3" in c and "rank3_win" in c for c in pick_comments))
            self.assertFalse(any("rank2_push" in c or "unranked_lose" in c for c in pick_comments))

    def test_instinct_dream_dnp_cat25_byname_and_already_audited_preservation(self) -> None:
        self.assertTrue(instinct_dream._is_player_dnp({"minutes": 0}))
        self.assertTrue(instinct_dream._is_player_dnp({"status": "DNP"}))
        self.assertTrue(instinct_dream._is_player_dnp({"dnp": True}))
        self.assertFalse(instinct_dream._is_player_dnp({"minutes": 72, "shots": 2}))

        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            db = PonyHypergraphDB(db_path=tmp_root / "dream_w2.sqlite")
            info = db.init_fixture_and_run(
                "Germany",
                "Netherlands",
                competition="UNL",
                season="2026/27",
                kickoff_utc="2026-11-16T19:45:00Z",
                as_of_utc="2026-11-16T18:00:00Z",
                seed=42,
            )
            rid, fid = info["run_id"], info["fixture_id"]

            run_dir = tmp_root / "runs" / rid
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "input_bundle.json").write_text(
                json.dumps(
                    {
                        "fixture_id": fid,
                        "home_params": {"name": "Germany", "player_profiles": [{"player": "Marc-Andre ter Stegen", "role": "GK"}]},
                        "away_params": {"name": "Netherlands", "player_profiles": [{"player": "Bart Verbruggen", "role": "GK"}]},
                        "offers": [
                            {"selection_key": "mkt_25_verbruggen_o2_5", "category_id": "25", "target": "away", "player_name": "Bart Verbruggen", "direction": "over", "line": 2.5},
                            {"selection_key": "mkt_25_ter_stegen_o1_5", "category_id": "25", "target": "home", "player_name": "Marc-Andre ter Stegen", "direction": "over", "line": 1.5},
                            {"selection_key": "mkt_17_player_dnp", "category_id": "17", "target": "player", "player_name": "Sub Star", "direction": "over", "line": 0.5},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            with db._connect() as conn:
                for sk, cid, ln in (
                    ("mkt_25_verbruggen_o2_5", "25", 2.5),
                    ("mkt_25_ter_stegen_o1_5", "25", 1.5),
                    ("mkt_17_player_dnp", "17", 0.5),
                ):
                    conn.execute(
                        "INSERT INTO predictions (run_id, market_key, category_id, selection_key, line, direction, probability_mass, push_mass, expected_stat, mc_std_error, ci_low, ci_high, status) VALUES (?, ?, ?, ?, ?, 'over', 0.70, 0.0, 2.0, 0.02, 0.60, 0.80, 'MODEL_READY')",
                        (rid, f"cat_{cid}", cid, sk, ln),
                    )
                with patch.object(instinct_dream, "BASE_DIR", tmp_root):
                    settled = instinct_dream._auto_settle_from_actual_metrics(
                        conn,
                        rid,
                        {
                            "goals_h": 5,
                            "goals_a": 0,
                            "player_stats": {
                                "Bart Verbruggen": {"saves": 5, "minutes": 90, "role": "GK"},
                                "Marc-Andre ter Stegen": {"status": "DNP", "minutes": 0, "role": "GK"},
                                "Sub Star": {"minutes": 0, "shots": 0},
                            },
                        },
                        settle_all=True,
                    )
            by_sk = {s["selection_key"]: s for s in settled}
            self.assertEqual((by_sk["mkt_25_verbruggen_o2_5"]["actual_outcome"], by_sk["mkt_25_verbruggen_o2_5"]["settlement_status"]), (1.0, "WIN"))
            self.assertEqual((by_sk["mkt_25_ter_stegen_o1_5"]["actual_outcome"], by_sk["mkt_25_ter_stegen_o1_5"]["settlement_status"]), (0.5, "PUSH"))
            self.assertEqual((by_sk["mkt_17_player_dnp"]["actual_outcome"], by_sk["mkt_17_player_dnp"]["settlement_status"]), (0.5, "PUSH"))

            # record_post_mortem_and_dream idempotency preserves stored actual_metrics & settlement_audit_json
            first_pm = instinct_dream.record_post_mortem_and_dream(
                db=db,
                fixture_id=fid,
                run_id=rid,
                actual_metrics={"goals_h": 5, "goals_a": 0},
                evaluated_outcomes=[{"selection_key": "mkt_25_verbruggen_o2_5", "category_id": "25", "probability": 0.70, "actual_outcome": 1.0}],
            )
            re_pm = instinct_dream.record_post_mortem_and_dream(
                db=db,
                fixture_id=fid,
                run_id=rid,
                actual_metrics={},
                evaluated_outcomes=[],
            )
            self.assertEqual(re_pm["calibration"]["n"], 1)
            self.assertAlmostEqual(re_pm["calibration"]["brier_score"], first_pm["calibration"]["brier_score"], places=5)
            with db._connect() as conn:
                row = conn.execute(
                    "SELECT actual_metrics_json, settlement_audit_json FROM actuals_evaluations WHERE fixture_id = ? AND run_id = ?",
                    (fid, rid),
                ).fetchone()
            self.assertEqual(json.loads(row["actual_metrics_json"]), {"goals_h": 5, "goals_a": 0})
            self.assertEqual(len(json.loads(row["settlement_audit_json"])), 1)

    def test_cli_temporal_check_and_backfill_metadata_idempotency(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.cmd_temporal_check(argparse.Namespace(as_of="2026-11-20T18:30:00Z", kickoff="2026-11-20T19:30:00Z"))
        t_out = json.loads(buf.getvalue())
        self.assertEqual(t_out["temporal_regime"], "OFFICIAL_XI_WINDOW")
        self.assertEqual(t_out["recommended_xi_uncertainty_floor"], 0.015)

        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            db = PonyHypergraphDB(db_path=tmp_root / "backfill_w2.sqlite")
            info = db.init_fixture_and_run(
                "Spain",
                "France",
                competition="PENDING_VERIFICATION",
                kickoff_utc=None,
                as_of_utc="2026-11-16T17:00:00Z",
                seed=7,
            )
            rid, fid = info["run_id"], info["fixture_id"]
            with db._connect() as conn:
                conn.execute("UPDATE instincts SET rule_text = 'Regla obsoleta respaldo de cuota', confidence = 0.77, evidence_count = 9 WHERE instinct_id = 'inst_11_market_line_divergence_guard'")

            r_dir = tmp_root / "runs" / rid
            r_dir.mkdir(parents=True, exist_ok=True)
            (r_dir / "input_bundle.json").write_text(
                json.dumps(
                    {
                        "fixture_id": fid,
                        "competition": "UEFA Nations League",
                        "venue": "Estadio Santiago Bernabeu",
                        "referee": {"name": "Slavko Vincic"},
                        "kickoff_utc": "2026-11-16T19:45:00Z",
                        "sources": [
                            {"source_id": "src_a", "url": "https://opta.ex/1", "provider": "Opta", "published_at_utc": "2026-11-16T15:00:00Z"},
                            {"source_id": "src_a", "url": "https://opta.ex/2", "provider": "Betano", "published_at_utc": "2026-11-16T16:30:00Z"},
                            {"source_id": "src_late", "url": "https://late.ex/1", "provider": "LateFeed", "published_at_utc": "2026-11-16T18:30:00Z"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            res1 = cli.backfill_metadata(db=db, runs_root=tmp_root / "runs")
            self.assertEqual(res1["sources_inserted"], 3)
            self.assertEqual(res1["fixtures_venue_updated"], 1)
            self.assertEqual(res1["fixtures_referee_updated"], 1)
            self.assertEqual(res1["fixtures_competition_updated"], 1)
            self.assertEqual(res1["fixtures_kickoff_updated"], 1)
            self.assertEqual(res1["instincts_rule_text_updated"], 1)

            with db._connect() as conn:
                f_row = conn.execute("SELECT competition, kickoff_utc, venue, referee FROM fixtures WHERE fixture_id = ?", (fid,)).fetchone()
                inst_row = conn.execute("SELECT rule_text, confidence, evidence_count FROM instincts WHERE instinct_id = 'inst_11_market_line_divergence_guard'").fetchone()
                src_late = conn.execute("SELECT as_of_valid FROM source_registry WHERE run_id = ? AND source_id = 'src_late'", (rid,)).fetchone()
            self.assertEqual(dict(f_row), {"competition": "UEFA Nations League", "kickoff_utc": "2026-11-16T19:45:00Z", "venue": "Estadio Santiago Bernabeu", "referee": "Slavko Vincic"})
            self.assertNotIn("respaldo de cuota", inst_row["rule_text"].lower())
            self.assertAlmostEqual(inst_row["confidence"], 0.77, places=4)
            self.assertEqual(inst_row["evidence_count"], 9)
            self.assertEqual(src_late["as_of_valid"], 0)

            # Second pass must be 100% idempotent
            res2 = cli.backfill_metadata(db=db, runs_root=tmp_root / "runs")
            for k in (
                "sources_inserted",
                "sources_temporal_flagged",
                "fixtures_venue_updated",
                "fixtures_referee_updated",
                "fixtures_competition_updated",
                "fixtures_kickoff_updated",
                "instincts_rule_text_updated",
            ):
                self.assertEqual(res2[k], 0, f"Non-idempotent backfill counter {k}={res2[k]}")


if __name__ == "__main__":
    unittest.main()
