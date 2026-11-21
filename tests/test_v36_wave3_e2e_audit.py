import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
if str(BASE_DIR / "scripts") not in sys.path:
    sys.path.insert(0, str(BASE_DIR / "scripts"))


def _minimal_bundle() -> dict:
    return {
        "fixture_id": "fix_wave3_test_2026-11-21",
        "kickoff_utc": "2026-11-21T20:00:00Z",
        "as_of_utc": "2026-11-21T16:00:00Z",
        "venue_weather": {"venue": "Estadio Cuauhtemoc", "temp_c": 18},
        "home_params": {
            "name": "Puebla",
            "coach": "Coach Home",
            "coach_tenure_matches": 10,
            "sample_n": 8,
            "rest_days": 5,
            "matches_21d": 3,
            "expected_goals": 1.35,
            "expected_xg": 1.40,
            "expected_xga": 1.25,
            "expected_shots_against": 13.5,
            "player_profiles": [
                {"player": f"Home P{i}", "role": "GK" if i == 1 else "MF", "share": 0.0 if i == 1 else 0.1, "starter_confirmed": False, "status": "PROJECTED_STARTER", "expected_minutes": 85}
                for i in range(1, 12)
            ],
        },
        "away_params": {
            "name": "San Luis",
            "coach": "Coach Away",
            "coach_tenure_matches": 12,
            "sample_n": 8,
            "rest_days": 5,
            "matches_21d": 3,
            "expected_goals": 1.45,
            "expected_xg": 1.50,
            "expected_xga": 1.15,
            "expected_shots_against": 11.2,
            "player_profiles": [
                {"player": f"Away P{i}", "role": "GK" if i == 1 else "MF", "share": 0.0 if i == 1 else 0.1, "starter_confirmed": False, "status": "PROJECTED_STARTER", "expected_minutes": 85}
                for i in range(1, 12)
            ],
        },
        "set_piece_audit": {"home_pen_taker": {"player": "Home P9", "verified_with_costarters": True}},
        "not_offered_verified_categories": [f"{i:02d}" for i in range(1, 41) if i not in (1, 5, 7, 25)],
        "sources": [
            {"source_id": "src_1", "url": "https://example.com/betano", "provider": "Betano", "published_at_utc": "2026-11-21T15:00:00Z"},
            {"source_id": "src_2", "url": "https://example.com/opta", "provider": "Opta", "published_at_utc": "2026-11-21T14:00:00Z"},
        ],
        "observations": [
            {"subject_id": "home", "metric": "expected_shots_against", "value": 13.5, "period": "FT_90", "provider": "Opta", "published_at_utc": "2026-11-21T14:00:00Z", "epistemic_tag": "EXTRACTED"},
        ],
        "nodes": [
            {"node_id": "n_tac_1", "node_type": "tactic", "label": "Ritmo balanceado", "epistemic_tag": "EXTRACTED"},
        ],
        "causal_edges": [
            {"source": "n_tac_1", "target": "cat_01", "relation": "enabled", "weight": 0.75, "epistemic_tag": "EXTRACTED"},
            {"source": "n_tac_1", "target": "cat_05", "relation": "enabled", "weight": 0.75, "epistemic_tag": "EXTRACTED"},
            {"source": "n_tac_1", "target": "cat_07", "relation": "enabled", "weight": 0.75, "epistemic_tag": "EXTRACTED"},
            {"source": "n_tac_1", "target": "cat_25", "relation": "enabled", "weight": 0.75, "epistemic_tag": "EXTRACTED"},
        ],
        "offers": [
            {"selection_key": "mkt_01_home", "category_id": "01", "target": "match", "direction": "1", "line": None, "odds_decimal": 2.40, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
            {"selection_key": "mkt_05_u35", "category_id": "05", "target": "total", "direction": "under", "line": 3.5, "odds_decimal": 1.40, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
            {"selection_key": "mkt_07_o85", "category_id": "07", "target": "match", "direction": "over", "line": 8.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
            {"selection_key": "mkt_25_home_o25", "category_id": "25", "target": "home", "player_name": "Home P1", "direction": "over", "line": 2.5, "odds_decimal": 1.65, "dnp_rule_verified": True, "settlement_period": "FT_90", "offer_status": "AVAILABLE", "provider": "Betano"},
        ],
    }


class TestWave3E2EAudit(unittest.TestCase):
    def test_sheaf_ou_allows_compatible_bands_and_flags_inversion(self) -> None:
        from pony_engine.hypergraph_db import PonyHypergraphDB

        with tempfile.TemporaryDirectory() as td:
            db = PonyHypergraphDB(Path(td) / "sheaf.sqlite")
            info = db.init_fixture_and_run("Juarez", "Atlas", kickoff_utc="2026-11-21T03:00:00Z", as_of_utc="2026-11-21T00:00:00Z")
            nodes = [
                {"node_id": "n_atk", "node_type": "tactic", "label": "High volume attack"},
                {"node_id": "mkt_05_total_over_1_5", "node_type": "market", "label": "Goals Over 1.5", "category_id": "05", "direction": "over", "line": 1.5},
                {"node_id": "mkt_05_total_under_4_5", "node_type": "market", "label": "Goals Under 4.5", "category_id": "05", "direction": "under", "line": 4.5},
                {"node_id": "mkt_07_total_over_8_5", "node_type": "market", "label": "Corners Over 8.5", "category_id": "07", "direction": "over", "line": 8.5},
                {"node_id": "mkt_07_total_under_9_5", "node_type": "market", "label": "Corners Under 9.5", "category_id": "07", "direction": "under", "line": 9.5},
            ]
            edges = [
                {"source": "n_atk", "target": "mkt_05_total_over_1_5", "relation": "enabled", "weight": 0.8},
                {"source": "n_atk", "target": "mkt_05_total_under_4_5", "relation": "enabled", "weight": 0.8},
                {"source": "n_atk", "target": "mkt_07_total_over_8_5", "relation": "enabled", "weight": 0.8},
                {"source": "n_atk", "target": "mkt_07_total_under_9_5", "relation": "enabled", "weight": 0.8},
            ]
            db.load_graph_bundle(info["fixture_id"], info["run_id"], nodes, edges)
            c_compat = db.detect_sheaf_contradictions(info["fixture_id"], info["run_id"])
            self.assertEqual(c_compat, [])

            # Now test exact mutually impossible inversion Over 3.5 vs Under 2.5
            info2 = db.init_fixture_and_run("Juarez", "Atlas", kickoff_utc="2026-11-21T03:00:00Z", as_of_utc="2026-11-21T00:05:00Z")
            nodes2 = [
                {"node_id": "n_atk", "node_type": "tactic", "label": "Conflict"},
                {"node_id": "mkt_05_o35", "node_type": "market", "label": "Over 3.5", "category_id": "05", "direction": "over", "line": 3.5},
                {"node_id": "mkt_05_u25", "node_type": "market", "label": "Under 2.5", "category_id": "05", "direction": "under", "line": 2.5},
            ]
            edges2 = [
                {"source": "n_atk", "target": "mkt_05_o35", "relation": "enabled", "weight": 0.8},
                {"source": "n_atk", "target": "mkt_05_u25", "relation": "enabled", "weight": 0.8},
            ]
            db.load_graph_bundle(info2["fixture_id"], info2["run_id"], nodes2, edges2)
            c_inv = db.detect_sheaf_contradictions(info2["fixture_id"], info2["run_id"])
            self.assertEqual(len(c_inv), 1)
            self.assertEqual(c_inv[0]["target_node_id"], "mkt_05_u25")
            self.assertGreaterEqual(c_inv[0]["frustration_score"], 0.45)

    def test_cat25_bayern_koln_counterfactual_and_breakdown_fields(self) -> None:
        from pony_engine.catalog_40 import build_default_40_inventory_status
        from pony_engine.cli import format_rtk_compact_digest
        from pony_engine.selector_k import evaluate_universal_eligibility, generate_comparisons_and_select_top3
        from pony_engine.simulator_ft90 import TeamParams, apply_causal_graph_to_params, evaluate_offer_on_simulations, simulate_fixture_ft90

        # Synthetic unit check for rival_block_rate & inst_11 Cat 25 suppression + unconfirmed GK penalty
        home = TeamParams(
            name="Bayern", expected_goals=3.0, expected_xg=3.2, expected_xga=0.9,
            expected_shots=23.5, sot_accuracy_rate=0.40, opponent_block_rate=0.23,
            possession_share=0.68, field_tilt=0.73, ppda=7.9, expected_corners=8.5,
        )
        away = TeamParams(
            name="Koln", expected_goals=1.1, expected_xg=1.3, expected_xga=2.1,
            expected_shots=12.0, sot_accuracy_rate=0.31, opponent_block_rate=0.22,
            possession_share=0.32, field_tilt=0.27, ppda=12.5, expected_corners=3.4,
            player_profiles=[
                {"player": "Marvin Schwabe", "role": "GK", "share": 0.0, "starter_confirmed": False, "status": "PROJECTED_STARTER", "expected_minutes": 90}
            ],
        )
        apply_causal_graph_to_params(
            home, away,
            nodes=[{"node_id": "n_low_block", "node_type": "tactic", "label": "Koln LOW_BLOCK 5-3-2 compact"}],
            edges=[],
        )
        sim = simulate_fixture_ft90(home, away, n_sims=600, seed=42)
        off_15 = {"selection_key": "mkt_25_schwabe_o1_5", "category_id": "25", "target": "away", "player_name": "Marvin Schwabe", "direction": "over", "line": 1.5, "dnp_rule_verified": True}
        off_25 = {"selection_key": "mkt_25_schwabe_o2_5", "category_id": "25", "target": "away", "player_name": "Marvin Schwabe", "direction": "over", "line": 2.5, "dnp_rule_verified": True}
        off_35 = {"selection_key": "mkt_25_schwabe_o3_5", "category_id": "25", "target": "away", "player_name": "Marvin Schwabe", "direction": "over", "line": 3.5, "dnp_rule_verified": True}
        off_45 = {"selection_key": "mkt_25_schwabe_o4_5", "category_id": "25", "target": "away", "player_name": "Marvin Schwabe", "direction": "over", "line": 4.5, "dnp_rule_verified": True}
        off_dc = {"selection_key": "mkt_02_1x", "category_id": "02", "target": "match", "direction": "1x", "line": None}
        off_c = {"selection_key": "mkt_07_o8_5", "category_id": "07", "target": "match", "direction": "over", "line": 8.5}
        off_cards = {"selection_key": "mkt_10_away_o0_5", "category_id": "10", "target": "away", "direction": "over", "line": 0.5}
        off_synth = {"selection_key": "bench_32_o18_5", "category_id": "32", "target": "home", "direction": "over", "line": 18.5, "is_synthetic_benchmark": True}
        offers = [off_15, off_25, off_35, off_45, off_dc, off_c, off_cards, off_synth]
        emap = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in offers}
        self.assertGreaterEqual(emap["mkt_25_schwabe_o1_5"]["rival_block_rate"], 0.27)

        gs = {o["selection_key"]: {"graph_support": 0.85, "n_edges": 2} for o in offers}
        gs["player_cat:25:marvin_schwabe"] = {"graph_support": 0.85, "n_edges": 2}
        gs["__meta__"] = {"has_shot_block_duel": True}
        elig, _ = evaluate_universal_eligibility(offers, emap, {}, graph_support_by_node=gs)
        by_k = {e["selection_key"]: e for e in elig}
        self.assertTrue(by_k["mkt_25_schwabe_o1_5"]["market_line_divergence_warn"])
        self.assertTrue(by_k["mkt_25_schwabe_o2_5"]["market_line_divergence_warn"])
        self.assertTrue(by_k["mkt_25_schwabe_o3_5"]["gk_low_block_wall_trap"])
        self.assertTrue(by_k["mkt_25_schwabe_o4_5"]["gk_low_block_wall_trap"])
        self.assertGreater(by_k["mkt_25_schwabe_o1_5"]["market_divergence_penalty"], 0.0)
        sel = generate_comparisons_and_select_top3(elig, min_robustness_threshold=0.45)
        picked = {p["selection_key"] for p in sel["selected_picks"]}
        for gk_k in ("mkt_25_schwabe_o1_5", "mkt_25_schwabe_o2_5", "mkt_25_schwabe_o3_5", "mkt_25_schwabe_o4_5"):
            self.assertNotIn(gk_k, picked)
        self.assertEqual(picked, {"mkt_02_1x", "mkt_07_o8_5", "mkt_10_away_o0_5"})

        cert = sel["coverage_certificate"]
        self.assertIn("real_elegibles", cert)
        self.assertEqual(cert["synthetic_benchmarks"], 1)
        self.assertFalse(cert["synthetic_fallback_used"])

        inv = build_default_40_inventory_status(offers, not_offered_verified_categories=[f"{i:02d}" for i in range(1, 41) if i not in (2, 7, 10, 25, 32)])
        row_32 = next(r for r in inv if r["category_id"] == "32")
        self.assertEqual(row_32["real_lines_count"], 0)
        self.assertEqual(row_32["synthetic_lines_count"], 1)
        self.assertTrue(row_32["is_benchmark_only"])

        digest = format_rtk_compact_digest({
            "run_id": "run_x", "fixture_id": "fix_x", "n_sims": 600, "invariants_ok": True,
            "selection_status": "COMPLETE_TOP_3",
            "shrunk_lambda_home": 2.4, "shrunk_lambda_away": 1.0, "dixon_coles_rho": -0.05,
            "coverage_certificate": cert, "receipt_sha256": "deadbeef",
        })
        self.assertIn("(real=", digest)
        self.assertIn("synth=1)", digest)

    def test_cli_venue_weather_dict_extraction_and_plain_weather_ignored(self) -> None:
        from pony_engine.cli import _extract_venue_and_referee

        v1, _ = _extract_venue_and_referee({"venue_weather": {"venue": "Estadio Cuauhtemoc", "temp_c": 18}}, {}, [])
        self.assertEqual(v1, "Estadio Cuauhtemoc")
        v2, _ = _extract_venue_and_referee({"weather": "Clear 14C, light breeze"}, {}, [])
        self.assertIsNone(v2)
        v3, _ = _extract_venue_and_referee({"venue": "Allianz Arena", "venue_weather": {"venue": "Ignored"}}, {}, [])
        self.assertEqual(v3, "Allianz Arena")
        v4, _ = _extract_venue_and_referee({}, {}, [{"node_id": "N_CTX_ALT", "node_type": "context_environmental", "label": "Altitud Bogota 2.640 msnm (Estadio Metropolitano de Techo, 14C)"}])
        self.assertEqual(v4, "Estadio Metropolitano de Techo")
        v5, _ = _extract_venue_and_referee({}, {}, [{"node_id": "N_CTX_TURF", "node_type": "context_environmental", "label": "Bravida Arena Gotemburgo (Cesped sintetico)"}])
        self.assertEqual(v5, "Bravida Arena")
        v6, _ = _extract_venue_and_referee({}, {}, [{"node_id": "N_COACH_1", "node_type": "tactical_system", "label": "Dominio territorial en Osman Ahmed Osman Stadium"}])
        self.assertEqual(v6, "Osman Ahmed Osman Stadium")

    def test_team_aliases_liga_mx_ligue1_brasileirao_and_championship(self) -> None:
        from pony_engine.team_aliases import canonical_team_slug

        self.assertEqual(canonical_team_slug("Juarez"), canonical_team_slug("FC Juárez"))
        self.assertEqual(canonical_team_slug("Bravos de Juárez"), "fc_juarez")
        self.assertEqual(canonical_team_slug("San Luis"), canonical_team_slug("Atlético de San Luis"))
        self.assertEqual(canonical_team_slug("Es Troyes AC"), canonical_team_slug("ESTAC Troyes"))
        self.assertEqual(canonical_team_slug("Le Havre AC"), canonical_team_slug("Le Havre"))
        self.assertEqual(canonical_team_slug("Flamengo RJ"), canonical_team_slug("CR Flamengo"))
        self.assertEqual(canonical_team_slug("Coritiba PR"), canonical_team_slug("Coritiba"))
        self.assertEqual(canonical_team_slug("Athletico PR"), canonical_team_slug("Athletico Paranaense"))
        self.assertEqual(canonical_team_slug("Derby"), canonical_team_slug("Derby County"))

    def test_all_12_mcp_tools_isolated_lifecycle(self) -> None:
        import pony_mcp_server

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            old_db = os.environ.get("PONY_DB_PATH")
            old_lf = os.environ.get("PONY_DISABLE_LANGFUSE")
            try:
                os.environ["PONY_DB_PATH"] = str(td_p / "mcp_test.sqlite")
                os.environ["PONY_DISABLE_LANGFUSE"] = "1"
                old_base = pony_mcp_server.BASE_DIR
                pony_mcp_server.BASE_DIR = td_p
                try:
                    t_res = pony_mcp_server.handle_tool_call(
                        "pony_temporal_check",
                        {"as_of_utc": "2026-11-21T18:00:00Z", "kickoff_utc": "2026-11-21T20:00:00Z"},
                    )
                    self.assertEqual(t_res["temporal_regime"], "MATCHDAY_24H")

                    init_res = pony_mcp_server.handle_tool_call(
                        "pony_init_run",
                        {"home": "Juarez", "away": "Atlas", "competition": "Liga MX", "kickoff_utc": "2026-11-21T20:00:00Z", "as_of_utc": "2026-11-21T16:00:00Z"},
                    )
                    self.assertIn("run_id", init_res)
                    self.assertIn("fc_juarez_vs_atlas", init_res["fixture_id"])

                    b_path = td_p / "bundle.json"
                    b_data = _minimal_bundle()
                    b_data["fixture_id"] = init_res["fixture_id"]
                    b_data["run_id"] = init_res["run_id"]
                    b_path.write_text(json.dumps(b_data), encoding="utf-8")
                    v_res = pony_mcp_server.handle_tool_call("pony_validate_bundle", {"bundle_path": str(b_path)})
                    self.assertTrue(v_res["valid"])

                    q_res = pony_mcp_server.handle_tool_call("pony_query_hypergraph", {"fixture_id": init_res["fixture_id"], "run_id": init_res["run_id"]})
                    self.assertGreaterEqual(len(q_res["active_instincts"]), 11)
                finally:
                    pony_mcp_server.BASE_DIR = old_base
            finally:
                if old_db is None:
                    os.environ.pop("PONY_DB_PATH", None)
                else:
                    os.environ["PONY_DB_PATH"] = old_db
                if old_lf is None:
                    os.environ.pop("PONY_DISABLE_LANGFUSE", None)
                else:
                    os.environ["PONY_DISABLE_LANGFUSE"] = old_lf

    def test_mcp_and_hook_gate_wave3_warnings(self) -> None:
        import hook_gate
        import pony_mcp_server

        b = _minimal_bundle()
        b["as_of_utc"] = "2026-11-21T19:30:00Z"  # OFFICIAL_XI_WINDOW (0.5h before KO) with 0 starter_confirmed
        b["home_params"]["player_profiles"] = b["home_params"]["player_profiles"][:5]  # <11
        b["sources"][0]["published_at_utc"] = ""
        del b["set_piece_audit"]
        del b["offers"][3]["dnp_rule_verified"]
        b["offers"][1]["odds_decimal"] = 1.03

        res = pony_mcp_server.validate_bundle_dict(b)
        self.assertTrue(res["valid"])
        joined = "\n".join(res["warnings"])
        self.assertIn("player_profiles declares only 5 players", joined)
        self.assertIn("missing 'published_at_utc'", joined)
        self.assertIn("set_piece_audit", joined)
        self.assertIn("OFFICIAL_XI_WINDOW", joined)
        self.assertIn("1.04", joined)
        self.assertIn("dnp_rule_verified=True", joined)
        self.assertEqual(res["player_profiles_count"]["home"], 5)

        b_post = _minimal_bundle()
        b_post["as_of_utc"] = "2026-11-21T21:00:00Z"  # POST_KICKOFF
        ok, msg = hook_gate._validate_input_bundle_content(json.dumps(b_post))
        self.assertTrue(ok)
        self.assertIn("POST_KICKOFF_AUDIT", msg)

    def test_langfuse_perf_counter_start_ns_invariance(self) -> None:
        from pony_engine import langfuse_bridge

        base_ns = 1_700_000_000_000_000_000
        m_a = {"total_cpu_ms": 200.0, "phase0_temporal_ms": 2.0, "phase4b_graphify_ms": 30.0, "phase5b_simulate_ms": 300.0}
        m_b = {"total_cpu_ms": 1400.0, "phase0_temporal_ms": 25.0, "phase4b_graphify_ms": 1330.0, "phase5b_simulate_ms": 600.0}
        w_a = langfuse_bridge._resolve_span_windows_ns(base_ns, m_a, n_picks=3)
        w_b = langfuse_bridge._resolve_span_windows_ns(base_ns, m_b, n_picks=3)
        for k in ("phase0", "phase1", "phase2", "phase4a", "phase4b", "phase5a", "phase5b", "phase6a", "phase6b"):
            self.assertEqual(w_a[k][0], w_b[k][0], f"start_ns shifted for {k}")
        self.assertEqual(w_b["phase4b"][1] - w_b["phase4b"][0], 1330 * 1_000_000)

    def test_sentry_real_sdk_zero_deprecation_warning(self) -> None:
        code = (
            f"import os, sys; sys.path.insert(0, {repr(str(BASE_DIR))}); "
            "os.environ.pop('PONY_DISABLE_SENTRY', None); "
            "os.environ['SENTRY_DSN'] = 'https://00000000000000000000000000000000@o0.ingest.sentry.io/0'; "
            "os.environ['SENTRY_ENVIRONMENT'] = 'test'; "
            "os.environ['SENTRY_TRACES_SAMPLE_RATE'] = '0.0'; "
            "import pony_engine.sentry_telemetry as st; "
            "st._INITIALIZED = False; "
            "ok = st.init_sentry(component='wave3-test', force=True); "
            "assert ok, 'init_sentry returned False'"
        )
        env = dict(os.environ)
        env.pop("PONY_DISABLE_SENTRY", None)
        proc = subprocess.run(
            [sys.executable, "-W", "error::DeprecationWarning", "-c", code],
            cwd=str(BASE_DIR),
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
        self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr}")

    def test_sqlite_indexes_and_agents_mirror_parity(self) -> None:
        from pony_engine.hypergraph_db import PonyHypergraphDB, _EXPECTED_INDEXES

        self.assertIn("idx_observations_run", _EXPECTED_INDEXES)
        self.assertIn("idx_pick_decisions_run", _EXPECTED_INDEXES)
        with tempfile.TemporaryDirectory() as td:
            db_p = Path(td) / "idx.sqlite"
            PonyHypergraphDB(db_p)
            conn = sqlite3.connect(str(db_p))
            idxs = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()}
            conn.close()
            self.assertIn("idx_observations_run", idxs)
            self.assertIn("idx_pick_decisions_run", idxs)

        docftb = Path(r"c:\Users\Jazmin\Documents\DOCFTB")
        if (docftb / ".agents").is_dir():
            g_map = {p.relative_to(BASE_DIR).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in (BASE_DIR / ".agents").rglob("*") if p.is_file()}
            d_map = {p.relative_to(docftb).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in (docftb / ".agents").rglob("*") if p.is_file()}
            g_map["AGENTS.md"] = hashlib.sha256((BASE_DIR / "AGENTS.md").read_bytes()).hexdigest()
            d_map["AGENTS.md"] = hashlib.sha256((docftb / "AGENTS.md").read_bytes()).hexdigest()
            self.assertEqual(set(g_map.keys()), set(d_map.keys()))
            for k in g_map:
                self.assertEqual(g_map[k], d_map[k], f"SHA-256 mismatch on {k}")

    def test_wave5_expected_shots_against_and_back5_formation_physics(self) -> None:
        from pony_engine.simulator_ft90 import (
            TeamParams,
            apply_causal_graph_to_params,
            compute_effective_team_shots,
        )

        h = TeamParams(name="Home", expected_shots=14.0, sample_n=12)
        a_none = TeamParams(name="AwayNone", expected_shots=11.0, sample_n=12, expected_shots_against=None)
        a_tight = TeamParams(name="AwayTight", expected_shots=11.0, sample_n=12, expected_shots_against=8.5)
        a_porous = TeamParams(name="AwayPorous", expected_shots=11.0, sample_n=12, expected_shots_against=18.5)

        eff_none = compute_effective_team_shots(h, opponent=a_none)
        eff_tight = compute_effective_team_shots(h, opponent=a_tight)
        eff_porous = compute_effective_team_shots(h, opponent=a_porous)
        self.assertLess(eff_tight, eff_none)
        self.assertGreater(eff_porous, eff_none)

        # Monotonicity in expected_shots preserved when expected_shots_against is set
        h_more = TeamParams(name="Home", expected_shots=16.0, sample_n=12)
        self.assertGreater(
            compute_effective_team_shots(h_more, opponent=a_tight),
            eff_tight,
        )

        # Back-5 formation nudges attacker opponent_block_rate when no explicit block node fired
        h_atk = TeamParams(name="Napoli", formation="4-3-3", opponent_block_rate=0.24)
        a_def = TeamParams(name="Torino", formation="5-3-2", opponent_block_rate=0.24)
        res_mod = apply_causal_graph_to_params(h_atk, a_def, nodes=[], edges=[])
        self.assertGreater(h_atk.opponent_block_rate, 0.24)
        self.assertEqual(a_def.opponent_block_rate, 0.24)
        self.assertTrue(any("away.formation=5-3-2" in m for m in res_mod["modulations"]))

    def test_wave5_player_aliases_dnb_direction_and_throwin_stress(self) -> None:
        from pony_engine.selector_k import evaluate_universal_eligibility
        from pony_engine.simulator_ft90 import (
            TeamParams,
            evaluate_offer_on_simulations,
            simulate_fixture_ft90,
        )

        h = TeamParams(
            name="Newcastle United",
            expected_goals=1.55,
            expected_shots=14.0,
            player_profiles=[
                {"player": "Nick Pope", "role": "GK", "share": 0.0, "starter_confirmed": False, "status": "PROJECTED_STARTER", "expected_minutes": 90},
                {"player": "Alexander Isak", "role": "ST", "share": 0.28, "starter_confirmed": False, "status": "PROJECTED_STARTER", "expected_minutes": 86},
            ],
        )
        a = TeamParams(
            name="Arsenal",
            expected_goals=1.60,
            expected_shots=13.5,
            player_profiles=[
                {"player": "David Raya", "role": "GK", "share": 0.0, "starter_confirmed": False, "status": "PROJECTED_STARTER", "expected_minutes": 90},
                {"player": "Bukayo Saka", "role": "RW", "share": 0.24, "starter_confirmed": False, "status": "PROJECTED_STARTER", "expected_minutes": 88},
            ],
        )
        sim = simulate_fixture_ft90(h, a, n_sims=500, seed=77)
        aliases = {"A. Isak": "Alexander Isak", "B. Saka": "Bukayo Saka"}

        # Aliased player offer resolves cleanly instead of NO_DISPONIBLE
        off_alias = {
            "selection_key": "mkt_17_a_isak_o25",
            "category_id": "17",
            "target": "player",
            "player_name": "A. Isak",
            "direction": "over",
            "line": 2.5,
            "odds_decimal": 1.85,
            "dnp_rule_verified": True,
        }
        ev_alias = evaluate_offer_on_simulations(off_alias, sim, h, a, player_aliases=aliases)
        self.assertEqual(ev_alias["status"], "OK")
        self.assertEqual(ev_alias["resolved_player"], "Alexander Isak")
        self.assertGreater(ev_alias["probability"], 0.15)
        self.assertLess(ev_alias["computed_stress_survival"], ev_alias["probability"])

        # Canonical graph node binds through resolved_player ("A. Isak" -> "Alexander Isak") in selector_k
        g_map = {
            "__meta__": {"graphed_player_categories": ["17"]},
            "player_cat:17:alexander_isak": {"n_edges": 2, "causal_support": 0.88, "two_hop_flow": 0.40},
        }
        elig, rej = evaluate_universal_eligibility(
            offers=[off_alias],
            evaluated_sim_map={"mkt_17_a_isak_o25": ev_alias},
            contradictions_by_node={},
            graph_support_by_node=g_map,
        )
        self.assertEqual(rej, [])
        self.assertFalse(elig[0]["graph_orphan"])

        # Cat 03 DNB with direction='dnb' + target='home'/'away' matches direction='home'/'away'
        ev_dnb_dir_h = evaluate_offer_on_simulations(
            {"selection_key": "dnb_h1", "category_id": "03", "target": "home", "direction": "home", "odds_decimal": 1.90},
            sim,
            h,
            a,
        )
        ev_dnb_tag_h = evaluate_offer_on_simulations(
            {"selection_key": "dnb_h2", "category_id": "03", "target": "home", "direction": "dnb", "odds_decimal": 1.90},
            sim,
            h,
            a,
        )
        self.assertEqual(ev_dnb_dir_h["probability"], ev_dnb_tag_h["probability"])
        self.assertGreater(ev_dnb_tag_h["probability"], 0.30)

        # Cat 34 Throw-ins Over has strict Stress < P
        ev_ti = evaluate_offer_on_simulations(
            {"selection_key": "mkt_34_o365", "category_id": "34", "target": "total", "direction": "over", "line": 36.5, "odds_decimal": 1.85},
            sim,
            h,
            a,
        )
        self.assertGreater(ev_ti["probability"], 0.20)
        self.assertLess(ev_ti["computed_stress_survival"], ev_ti["probability"])

    def test_wave5_corrupt_odds_rejected_and_reasoning_coefficient_audit(self) -> None:
        import hook_gate
        import pony_mcp_server

        bad = _minimal_bundle()
        bad["offers"][0]["odds_decimal"] = "not_a_float"
        ok_h, msg_h = hook_gate._validate_input_bundle_content(json.dumps(bad))
        self.assertFalse(ok_h)
        self.assertIn("odds_decimal", msg_h)
        res_bad = pony_mcp_server.validate_bundle_dict(bad)
        self.assertFalse(res_bad["valid"])
        self.assertTrue(any("odds_decimal" in e for e in res_bad["errors"]))

        # Lazy bundle triggers explicit lazy_agent_flags
        lazy = _minimal_bundle()
        lazy["home_params"]["player_profiles"] = lazy["home_params"]["player_profiles"][:4]
        lazy.pop("not_offered_verified_categories", None)
        lazy.pop("set_piece_audit", None)
        res_lazy = pony_mcp_server.validate_bundle_dict(lazy)
        self.assertIn("LAZY_UNKNOWN_CATEGORIES", res_lazy["lazy_agent_flags"])
        self.assertIn("LAZY_INCOMPLETE_22_PROFILES", res_lazy["lazy_agent_flags"])
        self.assertIn("LAZY_SCOUT_MISSING_PILLARS", res_lazy["lazy_agent_flags"])
        self.assertLess(res_lazy["reasoning_coefficient"], 0.75)

        # Elite bundle achieves S_ELITE >= 0.92 with 0 lazy_agent_flags
        elite = _minimal_bundle()
        elite["referee"] = "Michael Oliver"
        for side_k in ("home_params", "away_params"):
            elite[side_k].update(
                {
                    "formation": "4-3-3",
                    "possession_share": 0.50,
                    "field_tilt": 0.50,
                    "ppda": 10.8,
                    "gk_save_rate": 0.71,
                }
            )
        elite["sources"].extend(
            [
                {"source_id": "src_3", "url": "https://example.com/fbref", "provider": "FBref", "published_at_utc": "2026-11-21T13:00:00Z"},
                {"source_id": "src_4", "url": "https://example.com/tm", "provider": "Transfermarkt", "published_at_utc": "2026-11-21T12:00:00Z"},
            ]
        )
        for idx_m, m_name in enumerate(("expected_xg", "expected_xga", "possession_share", "field_tilt", "ppda", "rest_days", "matches_21d"), start=1):
            elite["observations"].append(
                {"subject_id": "home", "metric": m_name, "value": float(idx_m), "period": "FT_90", "provider": "Opta", "published_at_utc": "2026-11-21T14:00:00Z", "epistemic_tag": "EXTRACTED"}
            )
        for idx_n in range(2, 11):
            elite["nodes"].append({"node_id": f"n_tac_{idx_n}", "node_type": "tactic", "label": f"Mechanism {idx_n}", "epistemic_tag": "EXTRACTED"})
        elite["not_offered_verified_categories"] = [f"{i:02d}" for i in range(1, 41) if i not in (1, 5, 7, 11, 25)]
        for idx_e in range(2, 16):
            elite["causal_edges"].append({"source": f"n_tac_{(idx_e % 9) + 1}", "target": "cat_11", "relation": "enabled", "weight": 0.72, "epistemic_tag": "EXTRACTED"})
        elite["causal_edges"].append({"source": "n_tac_2", "target": "cat_05", "relation": "attenuated", "weight": 0.45, "epistemic_tag": "EXTRACTED"})
        for extra_idx in range(1, 15):
            elite["offers"].append(
                {
                    "selection_key": f"mkt_11_o_{extra_idx}",
                    "category_id": "11",
                    "target": "home",
                    "direction": "over",
                    "line": round(7.5 + 0.5 * extra_idx, 1),
                    "odds_decimal": round(1.18 + 0.11 * extra_idx, 2),
                    "settlement_period": "FT_90",
                    "offer_status": "AVAILABLE",
                    "provider": "Betano",
                }
            )
        res_elite = pony_mcp_server.validate_bundle_dict(elite)
        self.assertTrue(res_elite["valid"], f"errors={res_elite['errors']}")
        self.assertEqual(res_elite["lazy_agent_flags"], [])
        self.assertGreaterEqual(res_elite["reasoning_coefficient"], 0.92)
        self.assertEqual(res_elite["reasoning_grade"], "S_ELITE")


if __name__ == "__main__":
    unittest.main()
