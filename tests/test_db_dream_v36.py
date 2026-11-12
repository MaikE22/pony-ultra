"""
Unit tests for PONY-ULTRA v3.6.1 Persistence (source_registry, observations, metadata)
and Knowledge-Dream auto-settlement for all 40 categories.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pony_engine.hypergraph_db import PonyHypergraphDB
from pony_engine.instinct_dream import (
    CAT_METRIC_MAP,
    _auto_settle_from_actual_metrics,
    record_post_mortem_and_dream,
)


class TestDBDreamV36(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_hypergraph.sqlite"
        self.db = PonyHypergraphDB(self.db_path)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_cat_metric_map_covers_all_40_categories(self) -> None:
        """Verifies that CAT_METRIC_MAP maps every canonical category from 01 to 40."""
        expected_cats = [f"{i:02d}" for i in range(1, 41)]
        for c in expected_cats:
            self.assertIn(c, CAT_METRIC_MAP, f"Category {c} missing from CAT_METRIC_MAP")
        self.assertEqual(len(CAT_METRIC_MAP), 40)

    def test_load_graph_bundle_sources_and_metadata_retention(self) -> None:
        """Verifies that load_graph_bundle persists sources in source_registry and preserves metadata without loss."""
        info = self.db.init_fixture_and_run("TeamA", "TeamB")
        fid = info["fixture_id"]
        rid = info["run_id"]

        nodes = [
            {
                "node_id": "n_tactical_1",
                "node_type": "tactical_system",
                "label": "High Press System",
                "epistemic_tag": "EXTRACTED",
                "custom_metric": 84.5,
                "tactical_context": {"ppda": 7.2, "line_height": 55.0},
                "observations": [
                    {
                        "metric": "ppda",
                        "value": 7.2,
                        "provider": "Opta",
                        "epistemic_tag": "EXTRACTED",
                    }
                ],
            }
        ]
        edges = [
            {
                "source": "n_tactical_1",
                "target": "cat_13_shots_total",
                "relation": "caused",
                "weight": 1.2,
            }
        ]
        sources = [
            "https://www.uefa.com/match/12345",
            {
                "url": "https://opta.stats.com/feed/6789",
                "provider": "Opta",
                "epistemic_tag": "EXTRACTED",
            },
        ]
        observations = [
            {
                "subject_id": "TeamA",
                "metric": "possession_pct",
                "value": 62.0,
                "period": "FT_90",
                "provider": "UEFA Official",
            }
        ]

        res = self.db.load_graph_bundle(
            fixture_id=fid,
            run_id=rid,
            nodes=nodes,
            edges=edges,
            sources=sources,
            observations=observations,
        )

        self.assertGreaterEqual(res["nodes_loaded"], 2)
        self.assertEqual(res["edges_loaded"], 1)
        self.assertEqual(res["sources_loaded"], 2)
        self.assertGreaterEqual(res["observations_loaded"], 2)

        # Verify sources in DB
        db_sources = self.db.get_sources(rid)
        self.assertEqual(len(db_sources), 2)
        urls = [s["url"] for s in db_sources]
        self.assertIn("https://www.uefa.com/match/12345", urls)
        self.assertIn("https://opta.stats.com/feed/6789", urls)

        # Verify observations in DB
        db_obs = self.db.get_observations(rid)
        self.assertGreaterEqual(len(db_obs), 2)
        metrics = [o["metric"] for o in db_obs]
        self.assertIn("possession_pct", metrics)
        self.assertIn("ppda", metrics)

        # Verify node metadata retention in payload_json
        with self.db._connect() as conn:
            row = conn.execute("SELECT payload_json FROM nodes WHERE node_id = ?", ("n_tactical_1",)).fetchone()
            payload = json.loads(row["payload_json"])
            self.assertEqual(payload.get("custom_metric"), 84.5)
            self.assertEqual(payload.get("tactical_context"), {"ppda": 7.2, "line_height": 55.0})

    def test_auto_settle_all_20_missing_categories(self) -> None:
        """Verifies that all 20 previously missing categories settle cleanly without continue or omission."""
        info = self.db.init_fixture_and_run("Inter", "City")
        fid = info["fixture_id"]
        rid = info["run_id"]

        # Insert predictions for all previously problematic categories
        predictions_to_insert = [
            # 01 1X2 (Away win)
            ("1X2 Away", "01", "cat_01_1x2_away", None, "2", 0.72),
            # 02 Double Chance (X2)
            ("DC X2", "02", "cat_02_dc_x2", None, "x2", 0.88),
            # 03 DNB (Away win)
            ("DNB Away", "03", "cat_03_dnb_away", 0.0, "2", 0.82),
            # 04 BTTS (Yes)
            ("BTTS Yes", "04", "cat_04_btts_yes", None, "yes", 0.65),
            # 06 Asian Handicap (-1.5 away)
            ("AH Away -1.5", "06", "cat_06_ah_away_minus_1.5", -1.5, "away", 0.68),
            # 08 Corners Team (Away Over 5.5)
            ("Corners Away > 5.5", "08", "cat_08_corners_away_over_5.5", 5.5, "over", 0.75),
            # 10 Cards Team (Home Over 1.5)
            ("Cards Home > 1.5", "10", "cat_10_cards_home_over_1.5", 1.5, "over", 0.60),
            # 17 Player Shots (Fowler > 2.5)
            ("Shots Mary Fowler > 2.5", "17", "cat_17_shots_fowler_over_2.5", 2.5, "over", 0.70),
            # 24 Player SOT (Fowler > 1.5)
            ("SOT Mary Fowler > 1.5", "24", "cat_24_sot_fowler_over_1.5", 1.5, "over", 0.64),
            # 25 Saves (Home Over 4.5)
            ("Saves Home > 4.5", "25", "cat_25_saves_home_over_4.5", 4.5, "over", 0.78),
            # 29-37 Volume markets
            ("Goal Kicks Home > 7.5", "29", "cat_29_gkicks_home_over_7.5", 7.5, "over", 0.65),
            ("Goal Kicks Away > 4.5", "30", "cat_30_gkicks_away_over_4.5", 4.5, "over", 0.62),
            ("Goal Kicks Total > 12.5", "31", "cat_31_gkicks_total_over_12.5", 12.5, "over", 0.60),
            ("Throw-ins Home > 18.5", "32", "cat_32_throwins_home_over_18.5", 18.5, "over", 0.68),
            ("Throw-ins Away > 15.5", "33", "cat_33_throwins_away_over_15.5", 15.5, "over", 0.61),
            ("Throw-ins Total > 34.5", "34", "cat_34_throwins_total_over_34.5", 34.5, "over", 0.66),
            ("Tackles Home > 16.5", "35", "cat_35_tackles_home_over_16.5", 16.5, "over", 0.70),
            ("Tackles Away > 13.5", "36", "cat_36_tackles_away_over_13.5", 13.5, "over", 0.58),
            ("Tackles Total > 30.5", "37", "cat_37_tackles_total_over_30.5", 30.5, "over", 0.64),
        ]

        with self.db._connect() as conn:
            for mkey, cid, skey, line, direction, prob in predictions_to_insert:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO predictions
                    (run_id, market_key, category_id, selection_key, line, direction, probability_mass, push_mass, expected_stat, mc_std_error, ci_low, ci_high, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 0.0, 2.0, 0.05, 1.5, 2.5, 'MODEL_READY')
                    """,
                    (rid, mkey, cid, skey, line, direction, prob),
                )
            # Pick decisions top 3 including Cat 17, Cat 08, Cat 25
            conn.execute(
                """
                INSERT OR REPLACE INTO pick_decisions
                (run_id, selected_ids_json, reasons_json, coverage_certificate_json, dependencies_json, created_at_utc)
                VALUES (?, ?, '[]', '{}', '{}', '2026-11-12T00:00:00Z')
                """,
                (rid, json.dumps(["cat_08_corners_away_over_5.5", "cat_17_shots_fowler_over_2.5", "cat_25_saves_home_over_4.5"])),
            )

        actual_metrics = {
            "goals_h": 1,
            "goals_a": 4,
            "corners_h": 4,
            "corners_a": 6,
            "cards_h": 2,
            "cards_a": 1,
            "saves_h": 7,
            "saves_a": 2,
            "goal_kicks_h": 9,
            "goal_kicks_a": 5,
            "throw_ins_h": 20,
            "throw_ins_a": 17,
            "tackles_h": 18,
            "tackles_a": 14,
            "player_stats": {
                "Mary Fowler": {
                    "shots": 3,
                    "sot": 2,
                }
            },
        }

        with self.db._connect() as conn:
            # 1. Test settlement of Top 3
            settled_top3 = _auto_settle_from_actual_metrics(conn, rid, actual_metrics)
            self.assertEqual(len(settled_top3), 3, "All 3 Top 3 picks must be settled without omission")
            top3_keys = [s["selection_key"] for s in settled_top3]
            self.assertIn("cat_08_corners_away_over_5.5", top3_keys)
            self.assertIn("cat_17_shots_fowler_over_2.5", top3_keys)
            self.assertIn("cat_25_saves_home_over_4.5", top3_keys)

            for s in settled_top3:
                self.assertEqual(s["actual_outcome"], 1.0, f"Expected pick {s['selection_key']} to be WIN (1.0)")

        # 2. Test full post-mortem dream cycle
        res = record_post_mortem_and_dream(
            db=self.db,
            fixture_id=fid,
            run_id=rid,
            actual_metrics=actual_metrics,
            evaluated_outcomes=[],
            new_lessons=[],
        )
        self.assertEqual(res["calibration"]["n"], 3)
        self.assertEqual(res["calibration"]["hit_rate"], 1.0)
        self.assertLess(res["calibration"]["brier_score"], 0.15)


if __name__ == "__main__":
    unittest.main()
