"""
Isolated regression & verification tests for PONY-ULTRA 3.6 hypergraph_db fixes:
1. Cross-run source_registry composite PK (run_id, source_id) + safe migration
2. read_only=True URI mode & zero-write fast path on already-migrated RW DBs
3. STERILE_POSSESSION_TRAP false-positive prevention on low-possession descriptions
4. Explicit LOW_BLOCK/SHOT_BLOCK preservation against DEF_CRISIS
5. Player-specific graph support (player_cat:<cid>:<norm_slug>) & orphan isolation
6. _assign_tactical_communities vs/contra suffix stripping & GK/category Pass-2 voting
7. Sheaf Cat 04 BTTS opposing excitatory edges detection
"""
import hashlib
import json
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pony_engine.catalog_40 import (
    CANONICAL_40_MARKETS,
    CATALOG_BY_ID,
    NUTMEG_SETTLEMENT_DICTIONARY,
    build_default_40_inventory_status,
)
from pony_engine.hypergraph_db import (
    PonyHypergraphDB,
    _assign_tactical_communities,
    _detect_tactical_traps,
    resolve_market_graph_support,
)
from pony_engine.instinct_dream import (
    _auto_settle_from_actual_metrics,
    record_post_mortem_and_dream,
)
from pony_engine.selector_k import (
    _compute_joint_stats,
    _compute_top3_portfolio_stats,
    generate_comparisons_and_select_top3,
)
from pony_engine.simulator_ft90 import (
    TeamParams,
    apply_causal_graph_to_params,
    reconcile_player_profiles_from_context,
    simulate_fixture_ft90,
)


class TestV36GraphDBFixes(unittest.TestCase):
    def test_source_registry_composite_pk_migration_and_cross_run_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "legacy_sources.sqlite"
            raw = sqlite3.connect(str(db_path))
            try:
                raw.execute(
                    "CREATE TABLE fixtures (fixture_id TEXT PRIMARY KEY, competition TEXT, season TEXT, home_team TEXT, away_team TEXT, kickoff_utc TEXT, venue TEXT, referee TEXT DEFAULT 'REFEREE_UNCONFIRMED', status TEXT DEFAULT 'SCHEDULED', created_at_utc TEXT NOT NULL)"
                )
                raw.execute(
                    "CREATE TABLE runs (run_id TEXT PRIMARY KEY, fixture_id TEXT NOT NULL, as_of_utc TEXT NOT NULL, dataset_kind TEXT DEFAULT 'real', model_version TEXT DEFAULT 'pony-ultra-3.6', schema_version TEXT DEFAULT 'pony-3.6', seed INTEGER DEFAULT 42, status TEXT DEFAULT 'INITIALIZED', receipt_sha256 TEXT)"
                )
                raw.execute(
                    "CREATE TABLE source_registry (source_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, url TEXT NOT NULL, provider TEXT NOT NULL, published_at_utc TEXT, captured_at_utc TEXT NOT NULL, as_of_valid INTEGER NOT NULL DEFAULT 1, content_sha256 TEXT NOT NULL, epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED')"
                )
                raw.execute(
                    "CREATE TABLE nodes (node_id TEXT NOT NULL, fixture_id TEXT NOT NULL, run_id TEXT NOT NULL DEFAULT '', node_type TEXT NOT NULL, label TEXT NOT NULL, epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED', payload_json TEXT NOT NULL DEFAULT '{}', source_id TEXT, updated_at_utc TEXT NOT NULL, PRIMARY KEY (fixture_id, run_id, node_id))"
                )
                raw.execute(
                    "INSERT INTO fixtures VALUES ('fix_legacy', 'UNL', '2026', 'Greece', 'Serbia', '2026-11-16T19:45:00Z', NULL, 'REFEREE_UNCONFIRMED', 'SCHEDULED', '2026-11-16T10:00:00Z')"
                )
                raw.execute(
                    "INSERT INTO runs (run_id, fixture_id, as_of_utc) VALUES ('run_leg_1', 'fix_legacy', '2026-11-16T10:00:00Z')"
                )
                raw.execute(
                    "INSERT INTO source_registry VALUES ('src_shared', 'run_leg_1', 'https://example.com/1', 'statz', '2026-11-16T09:00:00Z', '2026-11-16T10:00:00Z', 1, 'abc123', 'EXTRACTED')"
                )
                raw.execute(
                    "INSERT INTO source_registry VALUES ('src_only_1', 'run_leg_1', 'https://example.com/2', 'uefa', '2026-11-16T09:00:00Z', '2026-11-16T10:00:00Z', 1, 'def456', 'EXTRACTED')"
                )
                raw.commit()
            finally:
                raw.close()

            db = PonyHypergraphDB(db_path=db_path)
            with db._connect() as conn:
                sr_cols = conn.execute("PRAGMA table_info('source_registry')").fetchall()
                sr_pk = [r[1] for r in sorted(sr_cols, key=lambda x: int(x[5])) if int(r[5]) > 0]
                self.assertEqual(sr_pk, ["run_id", "source_id"])
                sr_indexes = {r[1] for r in conn.execute("PRAGMA index_list('source_registry')").fetchall()}
                self.assertIn("idx_source_registry_run", sr_indexes)
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM source_registry").fetchone()[0], 2)

            # Now two distinct runs share identical source_id values without overwriting each other
            r_a = db.init_fixture_and_run("Greece", "Serbia", as_of_utc="2026-11-16T17:16:29Z")
            r_b = db.init_fixture_and_run("Germany", "Netherlands", as_of_utc="2026-11-16T18:01:57Z")
            shared_sources = [
                {"source_id": "src_statz_h2h", "url": "https://statz.ai/h2h/1", "provider": "statz_ai"},
                {"source_id": "src_sportsgambler", "url": "https://sportsgambler.com/1", "provider": "sportsgambler"},
            ]
            db.load_graph_bundle(r_a["fixture_id"], r_a["run_id"], [], [], sources=shared_sources)
            db.load_graph_bundle(
                r_b["fixture_id"],
                r_b["run_id"],
                [],
                [],
                sources=[
                    {"source_id": "src_statz_h2h", "url": "https://statz.ai/h2h/2", "provider": "statz_ai"},
                    {"source_id": "src_sportsgambler", "url": "https://sportsgambler.com/2", "provider": "BetMGM"},
                ],
            )
            self.assertEqual(len(db.get_sources(r_a["run_id"])), 2)
            self.assertEqual(len(db.get_sources(r_b["run_id"])), 2)
            self.assertEqual(len(db.get_sources("run_leg_1")), 2)

    def test_read_only_mode_and_zero_write_fast_path(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "zero_write.sqlite"
            db_init = PonyHypergraphDB(db_path=db_path)
            info = db_init.init_fixture_and_run("Arsenal", "Chelsea")
            db_init.load_graph_bundle(
                info["fixture_id"],
                info["run_id"],
                [{"node_id": "n_1", "node_type": "tactic", "label": "High Press"}],
                [{"source": "n_1", "target": "cat_07", "relation": "enabled", "weight": 0.8}],
            )

            h0 = hashlib.sha256(db_path.read_bytes()).hexdigest()
            m0 = db_path.stat().st_mtime_ns
            time.sleep(0.03)

            # RW open on already-migrated DB must skip DDL/seed writes completely
            db_rw = PonyHypergraphDB(db_path=db_path, read_only=False)
            self.assertTrue(db_rw._is_schema_ready())
            self.assertGreaterEqual(len(db_rw.get_active_instincts()), 11)
            self.assertEqual(hashlib.sha256(db_path.read_bytes()).hexdigest(), h0)
            self.assertEqual(db_path.stat().st_mtime_ns, m0)

            # RO mode opens via ?mode=ro, reads cleanly, and rejects writes
            db_ro = PonyHypergraphDB(db_path=db_path, read_only=True)
            self.assertGreaterEqual(len(db_ro.get_active_instincts()), 11)
            self.assertEqual(len(db_ro.list_runs(limit=5)), 1)
            self.assertEqual(len(db_ro.compute_god_nodes(info["fixture_id"], run_id=info["run_id"])), 1)
            self.assertEqual(hashlib.sha256(db_path.read_bytes()).hexdigest(), h0)
            self.assertEqual(db_path.stat().st_mtime_ns, m0)
            with self.assertRaises(sqlite3.OperationalError):
                db_ro.upsert_node("n_fail", info["fixture_id"], "tactic", "Should Fail")

    def test_sterile_possession_trap_low_possession_guards(self) -> None:
        # Low possession / transitional phrases must NOT trigger STERILE_POSSESSION_TRAP
        for desc in (
            "Transición directa Serbia: 49 pases largos VMS, 4/5 partidos anotando pese a 31-44% posesión",
            "Equipo visitante sin posesión en bloque bajo",
            "Bloque reactivo con baja posesión y salidas rápidas",
            "Contraataque vertical con <50% posesión en campo rival",
            "Repliegue directo con 38% de posesión",
        ):
            nodes = [
                {"node_id": "N_TAC_LOW", "node_type": "TACTICAL_MECHANISM", "label": "LOW_BLOCK 5-3-2 compacto"},
                {"node_id": "N_TAC_TRANS", "node_type": "TACTICAL_MECHANISM", "label": desc},
                {"node_id": "N_TAC_PRESS", "node_type": "TACTICAL_MECHANISM", "label": "Presión alta PPDA 9.5"},
            ]
            traps = _detect_tactical_traps(nodes, [])
            self.assertNotIn("STERILE_POSSESSION_TRAP", traps, msg=f"False positive on: {desc}")
            self.assertNotIn("HIGH_PRESS_BUILDUP_TRAP", traps, msg=f"False positive on: {desc}")

        # Genuine high/sterile possession facing low block MUST still trigger STERILE_POSSESSION_TRAP
        sterile_nodes = [
            {"node_id": "N_TAC_POS", "node_type": "TACTICAL_MECHANISM", "label": "68% posesión estéril sin profundidad"},
            {"node_id": "N_TAC_BLK", "node_type": "TACTICAL_MECHANISM", "label": "LOW_BLOCK 5-4-1 rival"},
        ]
        self.assertIn("STERILE_POSSESSION_TRAP", _detect_tactical_traps(sterile_nodes, []))

    def test_explicit_low_block_preserved_against_def_crisis_and_inhibited_blowout(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = PonyHypergraphDB(db_path=Path(td) / "block_duel.sqlite")
            info = db.init_fixture_and_run("Greece", "Serbia", as_of_utc="2026-11-16T17:16:29Z")
            fid, rid = info["fixture_id"], info["run_id"]

            # 1. Explicit LOW_BLOCK + DEF_CRISIS must preserve has_shot_block_duel = True
            db.load_graph_bundle(
                fid,
                rid,
                nodes=[
                    {"node_id": "N_CTX_AWAY_DEF_CRISIS_SRB", "node_type": "CONTEXT_RISK", "label": "Serbia DEF_CRISIS bajas centrales"},
                    {"node_id": "N_TAC_SRB_LOW_BLOCK", "node_type": "TACTICAL_MECHANISM", "label": "Serbia LOW_BLOCK 5-3-2: 28.3% bloqueos"},
                ],
                edges=[{"source": "N_TAC_SRB_LOW_BLOCK", "target": "cat_13", "relation": "caused", "weight": 0.9}],
            )
            sup = db.compute_market_graph_support(fid, rid)
            self.assertTrue(sup["__meta__"]["has_shot_block_duel"])

            # 2. If the explicit LOW_BLOCK node itself is inhibited (-) alongside BLOWOUT, has_shot_block_duel collapses
            r2 = db.init_fixture_and_run("Greece", "Serbia", as_of_utc="2026-11-16T17:30:00Z")["run_id"]
            db.load_graph_bundle(
                fid,
                r2,
                nodes=[
                    {"node_id": "N_BLOWOUT", "node_type": "CONTEXT_RISK", "label": "Riesgo de GOLEADA / BLOWOUT local"},
                    {"node_id": "N_TAC_LOW_BLOCK", "node_type": "TACTICAL_MECHANISM", "label": "LOW_BLOCK visitante"},
                ],
                edges=[
                    {"source": "N_BLOWOUT", "target": "N_TAC_LOW_BLOCK", "relation": "prevented", "weight": 0.95},
                    {"source": "N_BLOWOUT", "target": "cat_05", "relation": "caused", "weight": 0.85},
                ],
            )
            sup2 = db.compute_market_graph_support(fid, r2)
            self.assertFalse(sup2["__meta__"]["has_shot_block_duel"])

    def test_player_specific_graph_support_and_orphan_isolation(self) -> None:
        gre_path = BASE_DIR / "runs" / "run_20261116_798f53c313" / "input_bundle.json"
        if not gre_path.exists():
            self.skipTest("Nov 16 GRE-SRB run bundle not present on disk")
        gre_bundle = json.loads(gre_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            db = PonyHypergraphDB(db_path=Path(td) / "player_spec.sqlite")
            info = db.init_fixture_and_run(
                gre_bundle["home_params"]["name"],
                gre_bundle["away_params"]["name"],
                as_of_utc=gre_bundle["as_of_utc"],
                kickoff_utc=gre_bundle["kickoff_utc"],
            )
            fid, rid = info["fixture_id"], info["run_id"]
            db.load_graph_bundle(
                fid,
                rid,
                gre_bundle["nodes"],
                gre_bundle["causal_edges"],
                sources=gre_bundle["sources"],
                observations=gre_bundle["observations"],
            )
            sup = db.compute_market_graph_support(fid, rid)
            self.assertEqual(sup["__meta__"]["graphed_player_cats"], ["17", "24", "25"])
            self.assertIn("player_cat:24:christos_tzolis", sup)
            self.assertIn("player_cat:24:anastasios_bakasetas", sup)
            self.assertLess(sup["cat_24"]["graph_support"], 0.90)
            self.assertGreater(
                sup["player_cat:24:christos_tzolis"]["graph_support"],
                sup["player_cat:24:anastasios_bakasetas"]["graph_support"],
            )

            # Graphed players resolve to player_specific; un-graphed players return None (orphan)
            tzolis_res = resolve_market_graph_support(
                "mkt_24_christos_tzolis_over_0_5", "24", "Christos Tzolis", "over", "sot_player", sup, line=0.5
            )
            self.assertIsNotNone(tzolis_res)
            self.assertEqual(tzolis_res["support_source"], "player_specific")
            self.assertAlmostEqual(
                tzolis_res["graph_support"],
                sup["player_cat:24:christos_tzolis"]["graph_support"],
                places=4,
            )

            bakasetas_res = resolve_market_graph_support(
                "mkt_24_tasos_bakasetas_over_0_5", "24", "Tasos Bakasetas", "over", "sot_player", sup, line=0.5
            )
            self.assertIsNotNone(bakasetas_res)
            self.assertAlmostEqual(
                bakasetas_res["graph_support"],
                sup["player_cat:24:anastasios_bakasetas"]["graph_support"],
                places=4,
            )

            for ungraphed_key, ungraphed_name in (
                ("mkt_24_tasos_douvikas_over_0_5", "Tasos Douvikas"),
                ("mkt_24_aleksandar_mitrovic_over_0_5", "Aleksandar Mitrovic"),
                ("mkt_24_luka_jovic_over_0_5", "Luka Jovic"),
                ("mkt_24_andrews_tetteh_over_0_5", "Andrews Tetteh"),
            ):
                self.assertIsNone(
                    resolve_market_graph_support(ungraphed_key, "24", ungraphed_name, "over", "sot_player", sup, line=0.5),
                    msg=f"Un-graphed player {ungraphed_name} leaked teammate Cat 24 support!",
                )

            # Shared surname guard: Sergej Milinkovic-Savic must NOT inherit Vanja Milinkovic-Savic's Cat 25 support
            self.assertIsNone(
                resolve_market_graph_support(
                    "mkt_25_sergej_over_0_5",
                    "25",
                    "away",
                    "over",
                    "saves",
                    sup,
                    line=0.5,
                    player_name="Sergej Milinkovic-Savic",
                )
            )
            # Graphed GK Vanja resolves when passed explicitly; un-graphed GK Tzolakis returns None
            vanja_res = resolve_market_graph_support(
                "mkt_25_away_over_3_5",
                "25",
                "away",
                "over",
                "saves",
                sup,
                line=3.5,
                player_name="Vanja Milinkovic-Savic",
            )
            self.assertIsNotNone(vanja_res)
            self.assertIsNone(
                resolve_market_graph_support(
                    "mkt_25_home_over_2_5",
                    "25",
                    "home",
                    "over",
                    "saves",
                    sup,
                    line=2.5,
                    player_name="Konstantinos Tzolakis",
                )
            )

            # Backwards-compatible mock without graphed_player_cats still resolves cat_24
            mock_sup = {"cat_24": {"graph_support": 0.81, "n_edges": 2}}
            mock_res = resolve_market_graph_support(
                "mkt_24_any_player_over_0_5", "24", "Any Player", "over", "sot_player", mock_sup, line=0.5
            )
            self.assertIsNotNone(mock_res)
            self.assertEqual(mock_res["graph_support"], 0.81)

    def test_communities_vs_suffix_and_gk_opposing_attack_on_nov16_bundles(self) -> None:
        nov16_targets = (
            (
                "run_20261116_798f53c313",
                {"N_PLAYER_TZOLIS", "N_PLAYER_PAVLIDIS", "N_PLAYER_BAKASETAS", "N_PLAYER_KARETSAS", "N_PLAYER_TSIMIKAS", "N_PLAYER_TZOLAKIS"},
                {"N_PLAYER_TADIC", "N_PLAYER_SAMARDZIC", "N_PLAYER_CVETKOVIC", "N_PLAYER_VANJA_MS"},
            ),
            (
                "run_20261116_bf6ab1d92a",
                {"N_PLAYER_WIRTZ", "N_PLAYER_HAVERTZ", "N_PLAYER_GRUDA", "N_PLAYER_SCHERHANT", "N_PLAYER_KIMMICH", "N_PLAYER_TER_STEGEN"},
                {"N_PLAYER_REIJNDERS", "N_PLAYER_GAKPO", "N_PLAYER_MALEN", "N_PLAYER_SUMMERVILLE", "N_PLAYER_VERBRUGGEN"},
            ),
        )
        if not all((BASE_DIR / "runs" / rid / "input_bundle.json").exists() for rid, _, _ in nov16_targets):
            self.skipTest("Nov 16 run bundles not present on disk")
        with tempfile.TemporaryDirectory() as td:
            db = PonyHypergraphDB(db_path=Path(td) / "comm_test.sqlite")
            for rid, expected_home, expected_away in nov16_targets:
                b = json.loads((BASE_DIR / "runs" / rid / "input_bundle.json").read_text(encoding="utf-8"))
                info = db.init_fixture_and_run(
                    b["home_params"]["name"],
                    b["away_params"]["name"],
                    as_of_utc=b["as_of_utc"],
                    kickoff_utc=b["kickoff_utc"],
                )
                fid = info["fixture_id"]
                db.load_graph_bundle(fid, rid, b["nodes"], b["causal_edges"])
                g_out = Path(td) / f"{rid}_graph.json"
                db.export_graphify_json(fid, rid, g_out)
                g_data = json.loads(g_out.read_text(encoding="utf-8"))
                comm_by_id = {n["id"]: n["community"] for n in g_data["nodes"]}
                for nid in expected_home:
                    self.assertEqual(comm_by_id[nid], 1, msg=f"{rid}: expected {nid} in Home (1), got {comm_by_id[nid]}")
                for nid in expected_away:
                    self.assertEqual(comm_by_id[nid], 2, msg=f"{rid}: expected {nid} in Away (2), got {comm_by_id[nid]}")

    def test_sheaf_cat04_btts_contradiction_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = PonyHypergraphDB(db_path=Path(td) / "sheaf_btts.sqlite")
            info = db.init_fixture_and_run("Greece", "Serbia")
            fid, rid = info["fixture_id"], info["run_id"]
            db.load_graph_bundle(
                fid,
                rid,
                nodes=[
                    {"node_id": "N_ATTACK", "node_type": "TACTICAL", "label": "Transición directa"},
                    {"node_id": "N_DEF", "node_type": "CONTEXT_RISK", "label": "Bajas atacantes"},
                ],
                edges=[
                    {"source": "N_ATTACK", "target": "mkt_04_match_yes", "relation": "enabled", "weight": 0.76},
                    {"source": "N_DEF", "target": "mkt_04_match_no", "relation": "enabled", "weight": 0.75},
                ],
            )
            contradictions = db.detect_sheaf_contradictions(fid, rid)
            by_tgt = {c["target_node_id"]: c for c in contradictions}
            self.assertIn("mkt_04_match_no", by_tgt)
            self.assertEqual(by_tgt["mkt_04_match_no"]["status"], "CROSS_DIRECTION_SHEAF_CONFLICT")
            self.assertGreaterEqual(by_tgt["mkt_04_match_no"]["frustration_score"], 0.42)
            self.assertNotIn("mkt_04_match_yes", by_tgt)

    def test_temp_copy_of_live_db_migration_zero_data_loss(self) -> None:
        live_db = BASE_DIR / "memory" / "pony_hypergraph.sqlite"
        if not live_db.exists():
            self.skipTest("Live sqlite absent")
        with tempfile.TemporaryDirectory() as td:
            live_copy = Path(td) / "live_copy.sqlite"
            src = sqlite3.connect(f"{live_db.resolve().as_uri()}?mode=ro", uri=True)
            dst = sqlite3.connect(str(live_copy))
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()

            raw = sqlite3.connect(str(live_copy))
            try:
                pre_counts = {
                    tbl: raw.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
                    for tbl in ("fixtures", "runs", "source_registry", "nodes", "causal_edges", "observations", "predictions", "instincts")
                }
            finally:
                raw.close()

            db = PonyHypergraphDB(db_path=live_copy)
            with db._connect() as conn:
                post_counts = {
                    tbl: conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
                    for tbl in ("fixtures", "runs", "source_registry", "nodes", "causal_edges", "observations", "predictions", "instincts")
                }
                sr_cols = conn.execute("PRAGMA table_info('source_registry')").fetchall()
                sr_pk = [r[1] for r in sorted(sr_cols, key=lambda x: int(x[5])) if int(r[5]) > 0]
            self.assertEqual(post_counts, pre_counts)
            self.assertEqual(sr_pk, ["run_id", "source_id"])

    def test_f04_portfolio_stats_half_win_mask_and_dnb_push_consistency(self) -> None:
        # 16-trial orthogonal factorial design:
        # Pick A (AH +0.25): trials 0..7 full win (8/16), 8..11 half win (4/16), 12..15 loss (4/16) -> eff_p_a = (8 + 2)/16 = 0.625, cond prob = 10/14
        # Pick B (DNB): trials where (t % 4) in (0, 1) win (8/16), (t % 4) == 2 push (4/16), (t % 4) == 3 loss (4/16) -> eff_p_b = 8/16 = 0.50, cond prob = 8/12
        # Pick C (O/U): trials where (t % 2) == 0 win (8/16) -> eff_p_c = 0.50
        # Because A depends on t // 4, B on (t % 4) // 2 + parity, C on t % 2, wait: let's make A, B, C strictly independent across 16 trials!
        # Let trial t in 0..15 encode (a_state in 0..3 [0,1=full,2=hw,3=loss], b_state in 0..1 [0=win,1=loss/push], c_state in 0..1) -> let's use 32 trials:
        # t = 8*a + 4*b_grp + 2*c + d (wait: 4 * 4 * 2 = 32 trials: a in {0,1,2,3}, b in {0,1,2,3}, c in {0,1})
        n_sims = 32
        m_a = hw_a = m_b = m_c = 0
        for a in range(4):        # 0,1 = full win; 2 = half win; 3 = full loss -> eff_p_a = (16 + 0.5*8)/32 = 0.625
            for b in range(4):    # 0,1 = win; 2 = push; 3 = loss -> eff_p_b = 16/32 = 0.50, push_b = 0.25, cond_prob_b = 2/3
                for c in range(2):  # 0 = win; 1 = loss -> eff_p_c = 0.50
                    idx = (a << 3) | (b << 1) | c
                    if a in (0, 1):
                        m_a |= (1 << idx)
                    elif a == 2:
                        hw_a |= (1 << idx)
                    if b in (0, 1):
                        m_b |= (1 << idx)
                    if c == 0:
                        m_c |= (1 << idx)

        cand_ah = {
            "selection_key": "mkt_06_home_p025",
            "category_id": "06",
            "canonical_family": "goals_handicap",
            "target": "home",
            "direction": "home",
            "probability": round(10.0 / 14.0, 6),
            "push_probability": 0.125,
            "hit_mask": m_a,
            "half_win_mask": hw_a,
            "n_sims": n_sims,
        }
        cand_dnb = {
            "selection_key": "mkt_03_home",
            "category_id": "03",
            "canonical_family": "goals_result",
            "target": "home",
            "direction": "home",
            "probability": round(2.0 / 3.0, 6),
            "push_probability": 0.25,
            "hit_mask": m_b,
            "half_win_mask": 0,
            "n_sims": n_sims,
        }
        cand_ou = {
            "selection_key": "mkt_07_corners_o8_5",
            "category_id": "07",
            "canonical_family": "corners",
            "target": "match",
            "direction": "over",
            "probability": 0.5,
            "push_probability": 0.0,
            "hit_mask": m_c,
            "half_win_mask": 0,
            "n_sims": n_sims,
        }

        j2 = _compute_joint_stats(cand_ah, cand_dnb)
        s2 = _compute_top3_portfolio_stats([cand_ah, cand_dnb])
        self.assertIsNotNone(j2)
        self.assertAlmostEqual(s2["top3_joint_hit_prob"], round(j2["p_ab"], 4), places=4)
        self.assertAlmostEqual(s2["indep_joint_prob"], round(j2["indep_p"], 4), places=4)
        self.assertAlmostEqual(s2["joint_3way_lift"], round(j2["lift"], 3), places=3)
        self.assertAlmostEqual(s2["joint_3way_lift"], 1.0, places=3)
        self.assertAlmostEqual(s2["top3_all_fail_prob"], round((1.0 - 0.625) * (1.0 - 0.50), 4), places=4)
        self.assertLessEqual(s2["portfolio_entropy_efficiency"], 1.0)
        self.assertAlmostEqual(s2["portfolio_entropy_efficiency"], 1.0, places=4)

        s3 = _compute_top3_portfolio_stats([cand_ah, cand_dnb, cand_ou])
        self.assertAlmostEqual(s3["indep_joint_prob"], round(0.625 * 0.50 * 0.50, 4), places=4)
        self.assertAlmostEqual(s3["top3_joint_hit_prob"], round(0.625 * 0.50 * 0.50, 4), places=4)
        self.assertAlmostEqual(s3["joint_3way_lift"], 1.0, places=3)
        self.assertAlmostEqual(s3["top3_all_fail_prob"], round((1.0 - 0.625) * 0.50 * 0.50, 4), places=4)
        self.assertAlmostEqual(s3["portfolio_entropy_efficiency"], 1.0, places=4)

        # Fallback without masks still respects push_probability
        cand_dnb_nomask = {k: v for k, v in cand_dnb.items() if k not in ("hit_mask", "half_win_mask", "n_sims")}
        cand_ou_nomask = {k: v for k, v in cand_ou.items() if k not in ("hit_mask", "half_win_mask", "n_sims")}
        s2_nomask = _compute_top3_portfolio_stats([cand_dnb_nomask, cand_ou_nomask])
        self.assertAlmostEqual(s2_nomask["indep_joint_prob"], 0.25, places=4)
        self.assertAlmostEqual(s2_nomask["top3_all_fail_prob"], 0.25, places=4)

    def test_f05_simulator_null_player_profile_fields_do_not_crash(self) -> None:
        home = TeamParams(
            name="NullHome",
            expected_goals=1.5,
            expected_shots=13.0,
            player_profiles=[
                {"player": "Null Per90", "role": "ST", "shots_per90": None, "sot_per90": None},
                {"player": "Null Share", "role": "W", "share": None, "sot_rate": None, "expected_minutes": None},
            ],
        )
        away = TeamParams(name="NullAway", expected_goals=1.1, expected_shots=10.0)
        sim = simulate_fixture_ft90(home, away, n_sims=200, seed=7)
        self.assertTrue(sim["invariants_ok"])

    def test_f06_f07_f08_instinct_dream_cat02_ou_direction_and_idempotency(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = PonyHypergraphDB(db_path=Path(td) / "dream_fixes.sqlite")
            info = db.init_fixture_and_run("HomeFC", "AwayFC")
            fid, rid = info["fixture_id"], info["run_id"]

            preds = [
                # F-06: selection_key has "1x2" substring before "_x2"
                ("DC 1x2 X2", "02", "mkt_02_1x2_x2", None, "x2", 0.65),
                ("DC 1x2 X2 Fallback", "02", "mkt_02_1x2_x2_fb", None, "", 0.60),
                # F-07: invalid directions across O/U branches must be skipped, not marked LOSS
                ("Direct Invalid", "05", "direct_invalid_ou", 2.5, "both", 0.55),
                ("Player Shots Invalid", "17", "mkt_17_player_alpha_invalid", 1.5, "invalid", 0.55),
                ("GK Saves Invalid", "25", "mkt_25_home_invalid", 2.5, "bogus", 0.55),
                ("Team Corners Invalid", "08", "mkt_08_home_invalid", 4.5, "", 0.55),
                ("Total Goals Invalid", "05", "mkt_05_match_invalid", 2.5, "sideways", 0.55),
                ("Valid Goals Over", "05", "mkt_05_match_over_2_5", 2.5, "over", 0.62),
            ]
            with db._connect() as conn:
                for mkey, cid, skey, line, direction, prob in preds:
                    conn.execute(
                        """
                        INSERT INTO predictions
                        (run_id, market_key, category_id, selection_key, line, direction, probability_mass, push_mass, expected_stat, mc_std_error, ci_low, ci_high, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, 0.0, 2.0, 0.05, 0.5, 0.7, 'MODEL_READY')
                        """,
                        (rid, mkey, cid, skey, line, direction, prob),
                    )
                conn.commit()

                actuals = {
                    "goals_h": 1,
                    "goals_a": 2,
                    "corners_h": 5,
                    "corners_a": 4,
                    "saves_h": 3,
                    "saves_a": 2,
                    "direct_invalid_ou": 4.0,
                    "player_stats": {"Player Alpha": {"shots": 3, "sot": 2}},
                }
                settled = _auto_settle_from_actual_metrics(conn, rid, actuals)

            by_key = {s["selection_key"]: s for s in settled}
            # F-06 assertions (away won 1-2 -> X2 is WIN, not 1X LOSS)
            self.assertEqual(by_key["mkt_02_1x2_x2"]["actual_outcome"], 1.0)
            self.assertEqual(by_key["mkt_02_1x2_x2"]["settlement_status"], "WIN")
            self.assertEqual(by_key["mkt_02_1x2_x2_fb"]["actual_outcome"], 1.0)

            # F-07 assertions: all 5 invalid-direction O/U picks skipped
            for invalid_key in (
                "direct_invalid_ou",
                "mkt_17_player_alpha_invalid",
                "mkt_25_home_invalid",
                "mkt_08_home_invalid",
                "mkt_05_match_invalid",
            ):
                self.assertNotIn(invalid_key, by_key)
            self.assertEqual(by_key["mkt_05_match_over_2_5"]["actual_outcome"], 1.0)

            # F-08 assertions: re-auditing (fid, rid) with new_lessons must be idempotent
            lessons = [{"pattern_key": "f08_idempotent_lesson", "rule_text": "Test idempotency", "confidence_delta": 0.08}]
            r1 = record_post_mortem_and_dream(db, fid, rid, actuals, [], lessons)
            self.assertFalse(r1["already_audited"])
            with db._connect() as conn:
                row1 = conn.execute(
                    "SELECT confidence, evidence_count FROM instincts WHERE pattern_key = ?",
                    ("f08_idempotent_lesson",),
                ).fetchone()
            self.assertEqual(row1["evidence_count"], 1)

            r2 = record_post_mortem_and_dream(db, fid, rid, actuals, [], lessons)
            self.assertTrue(r2["already_audited"])
            with db._connect() as conn:
                row2 = conn.execute(
                    "SELECT confidence, evidence_count FROM instincts WHERE pattern_key = ?",
                    ("f08_idempotent_lesson",),
                ).fetchone()
            self.assertEqual(row2["evidence_count"], 1)
            self.assertEqual(row2["confidence"], row1["confidence"])

    def test_f09_word_boundary_fatigue_and_verified_pen_taker_cleanup(self) -> None:
        # "USA" must not match "PAUSA", and "at home of" in description must not trigger m_h
        home = TeamParams(
            name="USA",
            expected_goals=1.6,
            player_profiles=[
                {"player": "Christian Pulisic", "role": "W", "share": 0.22, "penalty_taker": True, "is_pk_taker": True},
                {"player": "Folarin Balogun", "role": "ST", "share": 0.20, "penalty_taker": False},
            ],
        )
        away = TeamParams(name="Mexico", expected_goals=1.4)
        apply_causal_graph_to_params(
            home,
            away,
            nodes=[
                {
                    "node_id": "N_CTX_AWAY_FATIGUE",
                    "node_type": "CONTEXT_RISK",
                    "label": "Fatiga Mexico tras pausa FIFA",
                    "description": "Played at home of rival with short rest",
                }
            ],
            edges=[],
            set_piece_info={
                "home_pen_taker": {"player": "Folarin Balogun", "verified_with_costarters": True, "epistemic_tag": "EXTRACTED"}
            },
        )
        self.assertLess(away.expected_goals, 1.4)
        self.assertEqual(home.expected_goals, 1.6)
        h_profs = {p["player"]: p for p in home.player_profiles}
        self.assertTrue(h_profs["Folarin Balogun"]["penalty_taker"])
        self.assertFalse(h_profs["Christian Pulisic"]["penalty_taker"])
        self.assertFalse(h_profs["Christian Pulisic"]["is_pk_taker"])

    def test_f10_catalog40_blocked_preserved_and_all_settlement_rules_present(self) -> None:
        inv = build_default_40_inventory_status(
            observed_offers=[{"category_id": "25", "offer_status": "BLOCKED", "access_status": "INACCESSIBLE"}],
            not_offered_verified_categories=["ALL_OTHER"],
        )
        by_id = {r["category_id"]: r for r in inv}
        self.assertEqual(by_id["25"]["offer_status"], "BLOCKED")
        self.assertEqual(by_id["25"]["access_status"], "INACCESSIBLE")
        self.assertEqual(by_id["29"]["offer_status"], "NOT_OFFERED_VERIFIED")

        expected_new_rules = {
            "FT90_GOALS_REG",
            "FT90_DNB_PUSH",
            "FT90_BTTS",
            "FT90_GOALS_OU",
            "FT90_ASIAN_5STATE",
            "OPTA_FOULS_CONCEDED",
            "OPTA_GOAL_KICKS_TAKEN",
            "OPTA_THROW_INS_TAKEN",
            "OPTA_PASSES_ATTEMPTED",
        }
        self.assertTrue(expected_new_rules.issubset(set(NUTMEG_SETTLEMENT_DICTIONARY.keys())))
        for spec in CANONICAL_40_MARKETS:
            self.assertIn(spec.settlement_rule_id, NUTMEG_SETTLEMENT_DICTIONARY, msg=spec.category_id)


if __name__ == "__main__":
    unittest.main()
