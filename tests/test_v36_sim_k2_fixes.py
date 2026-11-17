"""
Regression & correctness suite for PONY-ULTRA 3.6 Simulator & Selector K2 fixes:
1. Bilateral WIDE_FUNNEL corner/throw-in modulation only applies to the owning team (or both when generic).
2. starter_confirmed=False with explicit PROJECTED_STARTER status and expected_minutes >= 55 uses gentle pre-XI rotation risk;
   non-projected-starter or low-minute profiles preserve the legacy 25%/55%/20% distribution.
3. Set-piece override: pk_unverified=True invalidates penalty_taker/is_pk_taker; verified fk_taker clears mismatched teammates.
4. Cat 06 Asian Handicap uses non-push denominator (n - pushes), keeping .0/.25/.5/.75 strictly monotone & symmetric.
5. Selector K2: Cat 01/02/03/06 incompatible selection wording, Cat 25 GK saves dnp_rule_verified + PROJECTED_STARTER alignment,
   and pick_rank (1/2/3/None) written onto all eligible items.
6. Hot-loop optimization: order-invariance, pure-Python vs vectorized eval parity, fast clause extraction, and Nov-16 bundle verification.
"""
import copy
import json
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pony_engine import simulator_ft90
from pony_engine.selector_k import (
    evaluate_universal_eligibility,
    generate_comparisons_and_select_top3,
)
from pony_engine.simulator_ft90 import (
    TeamParams,
    _extract_player_clauses,
    _is_pk_or_fk_taker,
    apply_causal_graph_to_params,
    evaluate_offer_on_simulations,
    reconcile_player_profiles_from_context,
    simulate_fixture_ft90,
    team_params_from_config,
)


class TestV36SimK2Fixes(unittest.TestCase):
    def test_bilateral_wide_funnel_targets_owner_only_and_generic_both(self) -> None:
        # Home-owned WIDE_FUNNEL must boost ONLY home corners & throw-ins
        h1 = TeamParams(name="Greece", expected_corners=5.0, expected_throw_ins=20.0)
        a1 = TeamParams(name="Serbia", expected_corners=4.0, expected_throw_ins=18.0)
        apply_causal_graph_to_params(
            h1,
            a1,
            nodes=[
                {
                    "node_id": "N_TAC_GRE_WIDE_FUNNEL",
                    "node_type": "TACTICAL_MECHANISM",
                    "label": "WIDE_FUNNEL Grecia banda izquierda Tsimikas-Tzolis",
                }
            ],
            edges=[],
        )
        self.assertTrue(h1.wide_funnel_attack)
        self.assertFalse(a1.wide_funnel_attack)
        self.assertAlmostEqual(h1.expected_corners, round(5.0 * 1.03, 3), places=4)
        self.assertAlmostEqual(h1.expected_throw_ins, round(20.0 * 1.025, 3), places=4)
        self.assertEqual(a1.expected_corners, 4.0)
        self.assertEqual(a1.expected_throw_ins, 18.0)

        # Away-owned WIDE_FUNNEL must boost ONLY away
        h2 = TeamParams(name="Germany", expected_corners=6.0, expected_throw_ins=19.0)
        a2 = TeamParams(name="Netherlands", expected_corners=4.9, expected_throw_ins=17.0)
        apply_causal_graph_to_params(
            h2,
            a2,
            nodes=[
                {
                    "node_id": "N_TAC_NED_WIDE_FUNNEL",
                    "node_type": "TACTICAL_MECHANISM",
                    "label": "WIDE_FUNNEL Netherlands por banda derecha",
                }
            ],
            edges=[],
        )
        self.assertFalse(h2.wide_funnel_attack)
        self.assertTrue(a2.wide_funnel_attack)
        self.assertEqual(h2.expected_corners, 6.0)
        self.assertEqual(h2.expected_throw_ins, 19.0)
        self.assertAlmostEqual(a2.expected_corners, round(4.9 * 1.03, 3), places=4)
        self.assertAlmostEqual(a2.expected_throw_ins, round(17.0 * 1.025, 3), places=4)

        # Generic unowned WIDE_FUNNEL_CORNERS boosts both sides (preserves test_level_10)
        h3 = TeamParams(name="Koln", expected_corners=6.0, expected_throw_ins=20.0)
        a3 = TeamParams(name="Leipzig", expected_corners=5.8, expected_throw_ins=18.0)
        apply_causal_graph_to_params(
            h3,
            a3,
            nodes=[
                {
                    "node_id": "N_TACTIC_WIDE_FUNNEL_CORNERS",
                    "node_type": "TACTICAL_MECHANISM",
                    "label": "Embudo exterior",
                }
            ],
            edges=[],
        )
        self.assertTrue(h3.wide_funnel_attack)
        self.assertTrue(a3.wide_funnel_attack)
        self.assertGreater(h3.expected_corners, 6.0)
        self.assertGreater(a3.expected_corners, 5.8)

    def test_projected_starter_gentle_rotation_vs_legacy_crushing(self) -> None:
        away = TeamParams(name="AwayFC", expected_goals=1.0, expected_shots=10.0)

        h_conf = TeamParams(
            name="HomeFC",
            expected_goals=1.9,
            expected_shots=16.0,
            player_profiles=[
                {"player": "Florian Wirtz", "role": "AM", "share": 0.22, "sot_rate": 0.40, "starter_confirmed": True, "expected_minutes": 84, "status": "PROJECTED_STARTER"},
            ],
        )
        h_proj = TeamParams(
            name="HomeFC",
            expected_goals=1.9,
            expected_shots=16.0,
            player_profiles=[
                {"player": "Florian Wirtz", "role": "AM", "share": 0.22, "sot_rate": 0.40, "starter_confirmed": False, "expected_minutes": 84, "status": "PROJECTED_STARTER"},
            ],
        )
        h_low_mins = TeamParams(
            name="HomeFC",
            expected_goals=1.9,
            expected_shots=16.0,
            player_profiles=[
                {"player": "Florian Wirtz", "role": "AM", "share": 0.22, "sot_rate": 0.40, "starter_confirmed": False, "expected_minutes": 40, "status": "PROJECTED_STARTER"},
            ],
        )
        h_bench = TeamParams(
            name="HomeFC",
            expected_goals=1.9,
            expected_shots=16.0,
            player_profiles=[
                {"player": "Florian Wirtz", "role": "AM", "share": 0.22, "sot_rate": 0.40, "starter_confirmed": False, "expected_minutes": 84, "status": "BENCH"},
            ],
        )

        sim_conf = simulate_fixture_ft90(h_conf, away, n_sims=1200, seed=42)
        sim_proj = simulate_fixture_ft90(h_proj, away, n_sims=1200, seed=42)
        sim_low = simulate_fixture_ft90(h_low_mins, away, n_sims=1200, seed=42)
        sim_bench = simulate_fixture_ft90(h_bench, away, n_sims=1200, seed=42)

        offer = {
            "selection_key": "mkt_17_wirtz_o1_5",
            "category_id": "17",
            "target": "player",
            "player_name": "Florian Wirtz",
            "direction": "over",
            "line": 1.5,
        }
        ev_conf = evaluate_offer_on_simulations(offer, sim_conf, h_conf, away)
        ev_proj = evaluate_offer_on_simulations(offer, sim_proj, h_proj, away)
        ev_low = evaluate_offer_on_simulations(offer, sim_low, h_low_mins, away)
        ev_bench = evaluate_offer_on_simulations(offer, sim_bench, h_bench, away)

        # Gentle rotation risk keeps projected starter shots slightly below confirmed starter (>= 85%), not ~48%
        self.assertLess(ev_proj["expected_stat"], ev_conf["expected_stat"])
        self.assertGreater(ev_proj["expected_stat"], 0.82 * ev_conf["expected_stat"])
        # Low-minute (<55) or non-projected-starter (BENCH) keeps legacy heavier compression
        self.assertLess(ev_low["expected_stat"], 0.72 * ev_conf["expected_stat"])
        self.assertLess(ev_bench["expected_stat"], 0.72 * ev_conf["expected_stat"])

    def test_set_piece_override_pk_unverified_and_fk_cleanup(self) -> None:
        self.assertFalse(_is_pk_or_fk_taker({"penalty_taker": True, "pk_unverified": True}))
        self.assertFalse(_is_pk_or_fk_taker({"is_pk_taker": True, "pk_unverified": True}))
        self.assertTrue(_is_pk_or_fk_taker({"penalty_taker": False, "pk_unverified": True, "fk_taker": True}))

        home = TeamParams(
            name="Greece",
            opponent_block_rate=0.29,
            player_profiles=[
                {"player": "Anastasios Bakasetas", "role": "AM", "share": 0.14, "penalty_taker": True, "is_pk_taker": True, "fk_taker": True},
                {"player": "Christos Tzolis", "role": "W", "share": 0.23, "penalty_taker": False, "fk_taker": True},
                {"player": "Kostas Tsimikas", "role": "FB", "share": 0.06, "penalty_taker": False, "fk_taker": True},
                {"player": "Vangelis Pavlidis", "role": "ST", "share": 0.20, "penalty_taker": True, "fk_taker": False},
            ],
        )
        away = TeamParams(
            name="Serbia",
            player_profiles=[
                {"player": "Dušan Tadić", "role": "AM", "share": 0.16, "penalty_taker": True, "fk_taker": True},
                {"player": "Lazar Samardžić", "role": "AM", "share": 0.14, "penalty_taker": False, "fk_taker": True},
            ],
        )
        sp_gate = {
            "home_pen_taker": {"player": "Vangelis Pavlidis", "verified_with_costarters": False, "epistemic_tag": "AMBIGUOUS"},
            "home_fk_taker": {"player": "Kostas Tsimikas", "verified_with_costarters": True, "epistemic_tag": "EXTRACTED"},
            "away_pen_taker": {"player": "Dušan Tadić", "verified_with_costarters": False, "epistemic_tag": "AMBIGUOUS"},
            "away_fk_taker": {"player": "Dušan Tadić", "verified_with_costarters": False, "epistemic_tag": "INFERRED"},
        }
        mods = reconcile_player_profiles_from_context(home, away, set_piece_info=sp_gate)
        self.assertGreater(len(mods), 0)

        h_by_name = {p["player"]: p for p in home.player_profiles}
        a_by_name = {p["player"]: p for p in away.player_profiles}

        # Unverified PK must enforce pk_unverified=True and penalty_taker=False even when input JSON said True
        self.assertTrue(h_by_name["Vangelis Pavlidis"]["pk_unverified"])
        self.assertFalse(h_by_name["Vangelis Pavlidis"]["penalty_taker"])
        self.assertFalse(_is_pk_or_fk_taker(h_by_name["Vangelis Pavlidis"]))
        self.assertTrue(a_by_name["Dušan Tadić"]["pk_unverified"])
        self.assertFalse(a_by_name["Dušan Tadić"]["penalty_taker"])

        # Verified home_fk_taker clears mismatched fk_taker=True on Tzolis & Bakasetas
        self.assertTrue(h_by_name["Kostas Tsimikas"]["fk_taker"])
        self.assertFalse(h_by_name["Christos Tzolis"]["fk_taker"])
        self.assertFalse(h_by_name["Anastasios Bakasetas"]["fk_taker"])

        # Unverified away_fk_taker does NOT clear Samardžić
        self.assertTrue(a_by_name["Lazar Samardžić"]["fk_taker"])

    def test_cat06_asian_handicap_push_exclusion_monotonicity_and_symmetry(self) -> None:
        home = TeamParams(name="FavFC", expected_goals=1.85, expected_shots=15.0)
        away = TeamParams(name="DogFC", expected_goals=0.90, expected_shots=9.0)
        sim = simulate_fixture_ft90(home, away, n_sims=2000, seed=42)
        self.assertTrue(sim["invariants_ok"])

        lines_h = [-0.5, -0.75, -1.0, -1.25, -1.5]
        evals_h = {
            ln: evaluate_offer_on_simulations(
                {"selection_key": f"ah_h_{ln}", "category_id": "06", "target": "home", "direction": "home", "line": ln},
                sim,
                home,
                away,
            )
            for ln in lines_h
        }
        evals_a = {
            -ln: evaluate_offer_on_simulations(
                {"selection_key": f"ah_a_{-ln}", "category_id": "06", "target": "away", "direction": "away", "line": -ln},
                sim,
                home,
                away,
            )
            for ln in lines_h
        }

        probs_h = [evals_h[ln]["probability"] for ln in lines_h]
        # Strict monotone decrease across -0.5 > -0.75 > -1.0 > -1.25 > -1.5 (no -1.0 == -1.5 collision!)
        for i in range(len(probs_h) - 1):
            self.assertGreater(probs_h[i], probs_h[i + 1], f"Non-monotone AH probs: {list(zip(lines_h, probs_h))}")

        self.assertGreater(evals_h[-1.0]["push_probability"], 0.10)
        self.assertGreater(evals_h[-1.25]["push_probability"], 0.05)

        # Opposing AH lines sum cleanly to 1.0 under non-push denominator
        for ln in lines_h:
            self.assertAlmostEqual(evals_h[ln]["probability"] + evals_a[-ln]["probability"], 1.0, places=3)

        # Check pure-Python fallback parity vs numpy path on Cat 06 .25/.0/.75
        with patch.object(simulator_ft90, "_np", None):
            py_h1 = evaluate_offer_on_simulations(
                {"selection_key": "ah_h_-1.0", "category_id": "06", "target": "home", "direction": "home", "line": -1.0},
                sim,
                home,
                away,
            )
            py_h125 = evaluate_offer_on_simulations(
                {"selection_key": "ah_h_-1.25", "category_id": "06", "target": "home", "direction": "home", "line": -1.25},
                sim,
                home,
                away,
            )
        self.assertEqual(py_h1["probability"], evals_h[-1.0]["probability"])
        self.assertEqual(py_h1["hit_mask"], evals_h[-1.0]["hit_mask"])
        self.assertEqual(py_h125["probability"], evals_h[-1.25]["probability"])
        self.assertEqual(py_h125["half_win_mask"], evals_h[-1.25]["half_win_mask"])

    def test_selector_k2_cat01_06_wording_cat25_gk_alignment_and_pick_rank(self) -> None:
        home = TeamParams(
            name="Germany",
            expected_goals=1.8,
            expected_shots=15.0,
            expected_corners=6.0,
            player_profiles=[
                {"player": "Florian Wirtz", "role": "AM", "share": 0.25, "sot_rate": 0.42, "starter_confirmed": False, "expected_minutes": 84, "status": "PROJECTED_STARTER"},
                {"player": "Manuel Neuer", "role": "GK", "share": 0.0, "starter_confirmed": True, "expected_minutes": 90, "status": "PROJECTED_STARTER"},
            ],
        )
        away = TeamParams(
            name="Netherlands",
            expected_goals=1.3,
            expected_shots=12.0,
            expected_corners=4.5,
            player_profiles=[
                {"player": "Bart Verbruggen", "role": "GK", "share": 0.0, "starter_confirmed": False, "expected_minutes": 90, "status": "PROJECTED_STARTER"},
            ],
        )
        sim = simulate_fixture_ft90(home, away, n_sims=1000, seed=42)

        # 1. Verify evaluate_offer_on_simulations propagates player_status and dnp_rule_verified
        gk_offer = {
            "selection_key": "mkt_25_away_over_1_5",
            "category_id": "25",
            "target": "away",
            "player_name": "Bart Verbruggen",
            "direction": "over",
            "line": 1.5,
            "odds_decimal": 1.40,
            "dnp_rule_verified": True,
            "tactical_support_score": 0.94,
        }
        gk_eval = evaluate_offer_on_simulations(gk_offer, sim, home, away)
        self.assertFalse(gk_eval["starter_confirmed"])
        self.assertEqual(gk_eval["player_status"], "PROJECTED_STARTER")
        self.assertTrue(gk_eval["dnp_rule_verified"])

        # Outfield unconfirmed projected starter still gets vetoed in K2 when >= 2 collective picks exist
        wirtz_offer = {
            "selection_key": "mkt_17_wirtz_o0_5",
            "category_id": "17",
            "target": "player",
            "player_name": "Florian Wirtz",
            "direction": "over",
            "line": 0.5,
            "odds_decimal": 1.35,
            "dnp_rule_verified": True,
            "tactical_support_score": 0.96,
        }
        offers = [
            gk_offer,
            wirtz_offer,
            {"selection_key": "mkt_05_goals_o1_5", "category_id": "05", "target": "match", "direction": "over", "line": 1.5, "odds_decimal": 1.30, "tactical_support_score": 0.90},
            {"selection_key": "mkt_07_corners_o7_5", "category_id": "07", "target": "match", "direction": "over", "line": 7.5, "odds_decimal": 1.45, "tactical_support_score": 0.89},
            {"selection_key": "mkt_01_home", "category_id": "01", "target": "match", "direction": "home", "odds_decimal": 1.95, "tactical_support_score": 0.88},
            {"selection_key": "mkt_01_away", "category_id": "01", "target": "match", "direction": "away", "odds_decimal": 3.50, "tactical_support_score": 0.87},
        ]
        eval_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in offers}
        elig, _ = evaluate_universal_eligibility(offers, eval_map, {})
        res = generate_comparisons_and_select_top3(elig, min_robustness_threshold=0.40)

        picked_keys = [p["selection_key"] for p in res["selected_picks"]]
        self.assertIn("mkt_25_away_over_1_5", picked_keys)
        self.assertNotIn("mkt_17_wirtz_o0_5", picked_keys)
        self.assertTrue(
            any("mkt_17_wirtz_o0_5" in r and "starter_confirmed=False" in r for r in res["coverage_certificate"]["razones_y_limites"])
        )

        # Verify pick_rank is set on ALL eligible items (1/2/3 or None)
        ranks = [e["pick_rank"] for e in elig if "pick_rank" in e]
        self.assertEqual(len(ranks), len(elig))
        self.assertEqual(sorted(r for r in ranks if r is not None), [1, 2, 3])
        self.assertEqual(sum(1 for r in ranks if r is None), len(elig) - 3)

        # Verify Cat 01/02/03/06 rejection wording never says "par opuesto Más/Menos"
        synth_cands = [
            {
                "selection_key": "cat01_h",
                "category_id": "01",
                "canonical_family": "goals_result",
                "target": "match",
                "direction": "home",
                "probability": 0.72,
                "ci_95_low": 0.65,
                "tactical_support_score": 0.90,
                "tail_safety": 0.80,
                "stress_test_survival": 0.75,
                "frustration_penalty": 0.0,
                "universal_robustness_score": 0.82,
                "hit_mask": 0b11111100,
                "n_sims": 8,
            },
            {
                "selection_key": "cat01_x",
                "category_id": "01",
                "canonical_family": "goals_result",
                "target": "match",
                "direction": "draw",
                "probability": 0.68,
                "ci_95_low": 0.60,
                "tactical_support_score": 0.88,
                "tail_safety": 0.78,
                "stress_test_survival": 0.70,
                "frustration_penalty": 0.0,
                "universal_robustness_score": 0.79,
                "hit_mask": 0b00000011,
                "n_sims": 8,
            },
            {
                "selection_key": "cat07_o8",
                "category_id": "07",
                "canonical_family": "corners",
                "target": "match",
                "direction": "over",
                "probability": 0.70,
                "ci_95_low": 0.62,
                "tactical_support_score": 0.85,
                "tail_safety": 0.75,
                "stress_test_survival": 0.72,
                "frustration_penalty": 0.0,
                "universal_robustness_score": 0.76,
                "hit_mask": 0b10101010,
                "n_sims": 8,
            },
            {
                "selection_key": "cat09_o3",
                "category_id": "09",
                "canonical_family": "cards",
                "target": "match",
                "direction": "over",
                "probability": 0.66,
                "ci_95_low": 0.58,
                "tactical_support_score": 0.84,
                "tail_safety": 0.72,
                "stress_test_survival": 0.70,
                "frustration_penalty": 0.0,
                "universal_robustness_score": 0.74,
                "hit_mask": 0b01011010,
                "n_sims": 8,
            },
        ]
        sel_01 = generate_comparisons_and_select_top3(synth_cands, min_robustness_threshold=0.40)
        reasons_01 = sel_01["coverage_certificate"]["razones_y_limites"]
        self.assertTrue(
            any("selección incompatible en Cat 01 (match)" in r for r in reasons_01),
            f"Expected incompatible Cat 01 wording, got: {reasons_01}",
        )
        self.assertFalse(any("par opuesto Más/Menos" in r for r in reasons_01))

        # Cat 25 with dnp_rule_verified=False or status=BENCH must STILL be vetoed when >=2 collective picks exist
        gk_unverified = dict(gk_eval, selection_key="mkt_25_unver", dnp_rule_verified=False)
        gk_bench = dict(gk_eval, selection_key="mkt_25_bench", player_status="BENCH")
        elig_gk_veto, _ = evaluate_universal_eligibility(
            [
                dict(gk_offer, selection_key="mkt_25_unver", dnp_rule_verified=True),
                dict(gk_offer, selection_key="mkt_25_bench"),
                offers[2],
                offers[3],
                offers[4],
            ],
            {
                "mkt_25_unver": gk_unverified,
                "mkt_25_bench": gk_bench,
                "mkt_05_goals_o1_5": eval_map["mkt_05_goals_o1_5"],
                "mkt_07_corners_o7_5": eval_map["mkt_07_corners_o7_5"],
                "mkt_01_home": eval_map["mkt_01_home"],
            },
            {},
        )
        # Re-assert dnp_rule_verified=False on candidate after K1 merge for testing K2 gate directly
        for c in elig_gk_veto:
            if c["selection_key"] == "mkt_25_unver":
                c["dnp_rule_verified"] = False
        res_veto = generate_comparisons_and_select_top3(elig_gk_veto, min_robustness_threshold=0.40)
        veto_picked = {p["selection_key"] for p in res_veto["selected_picks"]}
        self.assertNotIn("mkt_25_unver", veto_picked)
        self.assertNotIn("mkt_25_bench", veto_picked)

    def test_order_invariance_numpy_python_parity_and_fast_clauses(self) -> None:
        profs = [
            {"player": "Alpha Striker", "role": "ST", "share": 0.24, "sot_rate": 0.44, "starter_confirmed": True},
            {"player": "Beta Winger", "role": "W", "share": 0.20, "sot_rate": 0.38, "starter_confirmed": False, "expected_minutes": 75, "status": "PROJECTED_STARTER"},
            {"player": "Gamma Mid", "role": "AM", "share": 0.16, "sot_rate": 0.35, "starter_confirmed": True},
            {"player": "Delta Fullback", "role": "FB", "share": 0.08, "sot_rate": 0.25, "starter_confirmed": True},
        ]
        h1 = TeamParams(name="HomeFC", expected_goals=1.8, expected_shots=15.0, player_profiles=profs)
        h2 = TeamParams(name="HomeFC", expected_goals=1.8, expected_shots=15.0, player_profiles=list(reversed(profs)))
        a = TeamParams(name="AwayFC", expected_goals=1.0, expected_shots=10.0)

        sim1 = simulate_fixture_ft90(h1, a, n_sims=300, seed=42)
        sim2 = simulate_fixture_ft90(h2, a, n_sims=300, seed=42)
        self.assertEqual(sim1["records"], sim2["records"])
        self.assertEqual(sim1["script_distribution"], sim2["script_distribution"])

        # Pure-Python vs Numpy parity across multiple categories
        test_offers = [
            {"selection_key": "o01", "category_id": "01", "target": "match", "direction": "home"},
            {"selection_key": "o02", "category_id": "02", "target": "match", "direction": "1x"},
            {"selection_key": "o03", "category_id": "03", "target": "home", "direction": "home"},
            {"selection_key": "o04", "category_id": "04", "target": "match", "direction": "yes"},
            {"selection_key": "o05", "category_id": "05", "target": "match", "direction": "over", "line": 2.5},
            {"selection_key": "o06", "category_id": "06", "target": "home", "direction": "home", "line": -0.75},
            {"selection_key": "o17", "category_id": "17", "target": "player", "player_name": "Alpha Striker", "direction": "over", "line": 1.5},
            {"selection_key": "o38", "category_id": "38", "target": "home", "direction": "under", "line": 480.5},
        ]
        np_evals = {o["selection_key"]: evaluate_offer_on_simulations(o, sim1, h1, a) for o in test_offers}
        with patch.object(simulator_ft90, "_np", None):
            py_evals = {o["selection_key"]: evaluate_offer_on_simulations(o, sim1, h1, a) for o in test_offers}
        for k in np_evals:
            self.assertEqual(np_evals[k]["probability"], py_evals[k]["probability"], msg=k)
            self.assertEqual(np_evals[k]["hit_mask"], py_evals[k]["hit_mask"], msg=k)
            self.assertEqual(np_evals[k]["half_win_mask"], py_evals[k]["half_win_mask"], msg=k)
            self.assertEqual(np_evals[k]["hit_vector"], py_evals[k]["hit_vector"], msg=k)
            self.assertAlmostEqual(np_evals[k]["expected_stat"], py_evals[k]["expected_stat"], places=3, msg=k)
            self.assertAlmostEqual(np_evals[k]["std_stat"], py_evals[k]["std_stat"], places=3, msg=k)

        # Fast clause extraction sanity & latency check
        clauses = _extract_player_clauses("Alpha Striker (ST) remata ; Beta Winger (W) desborda", "ALPHA STRIKER", "STRIKER", ["BETA WINGER", "WINGER"])
        self.assertEqual(len(clauses), 1)
        self.assertIn("(ST)", clauses[0])
        self.assertNotIn("DESBORDA", clauses[0])

    def test_nov16_bundles_readonly_correctness_and_speed_smoke(self) -> None:
        gre_path = BASE_DIR / "runs" / "run_20261116_798f53c313" / "input_bundle.json"
        ger_path = BASE_DIR / "runs" / "run_20261116_bf6ab1d92a" / "input_bundle.json"
        if not (gre_path.exists() and ger_path.exists()):
            self.skipTest("Nov 16 run bundles not present on disk")

        # GRE-SRB verification
        b_gre = copy.deepcopy(json.loads(gre_path.read_text(encoding="utf-8")))
        hp_g, _ = team_params_from_config(b_gre["home_params"])
        ap_g, _ = team_params_from_config(b_gre["away_params"])
        apply_causal_graph_to_params(
            hp_g,
            ap_g,
            nodes=b_gre.get("nodes", []),
            edges=b_gre.get("causal_edges", []),
            set_piece_info=b_gre.get("set_piece_gate") or b_gre.get("set_piece_audit"),
        )
        self.assertTrue(hp_g.wide_funnel_attack)
        self.assertFalse(ap_g.wide_funnel_attack)
        self.assertEqual(ap_g.expected_corners, b_gre["away_params"]["expected_corners"])
        h_profs_g = {p["player"]: p for p in hp_g.player_profiles}
        a_profs_g = {p["player"]: p for p in ap_g.player_profiles}
        self.assertTrue(h_profs_g["Anastasios Bakasetas"]["pk_unverified"])
        self.assertFalse(h_profs_g["Anastasios Bakasetas"]["penalty_taker"])
        self.assertFalse(h_profs_g["Christos Tzolis"]["fk_taker"])
        self.assertTrue(h_profs_g["Kostas Tsimikas"]["fk_taker"])
        self.assertTrue(a_profs_g["Dušan Tadić"]["pk_unverified"])
        self.assertFalse(a_profs_g["Dušan Tadić"]["penalty_taker"])

        t0 = time.perf_counter()
        sim_g = simulate_fixture_ft90(hp_g, ap_g, n_sims=b_gre.get("n_sims", 5000), seed=b_gre.get("seed", 42))
        eval_g = {o["selection_key"]: evaluate_offer_on_simulations(o, sim_g, hp_g, ap_g) for o in b_gre.get("offers", [])}
        elapsed_g = time.perf_counter() - t0
        self.assertTrue(sim_g["invariants_ok"])
        self.assertLess(elapsed_g, 2.5, f"GRE-SRB sim+eval unexpectedly slow: {elapsed_g:.2f}s")

        # GER-NED verification
        b_ger = copy.deepcopy(json.loads(ger_path.read_text(encoding="utf-8")))
        hp_d, _ = team_params_from_config(b_ger["home_params"])
        ap_d, _ = team_params_from_config(b_ger["away_params"])
        apply_causal_graph_to_params(
            hp_d,
            ap_d,
            nodes=b_ger.get("nodes", []),
            edges=b_ger.get("causal_edges", []),
            set_piece_info=b_ger.get("set_piece_gate") or b_ger.get("set_piece_audit"),
        )
        self.assertAlmostEqual(ap_d.expected_corners, b_ger["away_params"]["expected_corners"], places=3)
        sim_d = simulate_fixture_ft90(hp_d, ap_d, n_sims=b_ger.get("n_sims", 5000), seed=b_ger.get("seed", 42))
        eval_d = {o["selection_key"]: evaluate_offer_on_simulations(o, sim_d, hp_d, ap_d) for o in b_ger.get("offers", [])}
        self.assertTrue(sim_d["invariants_ok"])
        # Wirtz PROJECTED_STARTER expected_shots should not be crushed (<1.7)
        self.assertGreater(eval_d["mkt_17_florian_wirtz_over_1_5"]["expected_stat"], 2.3)
        # GK Cat 25 propagates PROJECTED_STARTER and dnp_rule_verified
        self.assertEqual(eval_d["mkt_25_away_over_2_5"]["player_status"], "PROJECTED_STARTER")
        self.assertTrue(eval_d["mkt_25_away_over_2_5"]["dnp_rule_verified"])

        elig_d, _ = evaluate_universal_eligibility(b_ger["offers"], eval_d, {})
        sel_d = generate_comparisons_and_select_top3(elig_d, min_robustness_threshold=0.52)
        self.assertEqual(sel_d["status"], "COMPLETE_TOP_3")
        self.assertTrue(all("pick_rank" in e for e in elig_d))

    def test_low_block_conversion_cap_and_corner_tempo_cat25_context(self) -> None:
        from pony_engine.simulator_ft90 import compute_shrunk_and_blended_lambda

        # 1. Low-block rival high expected_xga (2.89) must not drag home lambda to 1.78+
        gre = TeamParams(
            name="Greece",
            expected_goals=1.15,
            expected_xg=1.37,
            expected_shots=15.2,
            sot_accuracy_rate=0.33,
            opponent_block_rate=0.283,
            field_tilt=0.55,
            possession_share=0.56,
            expected_corners=5.2,
            sample_n=5,
            shrinkage_k=3.5,
            league_prior_goals=1.35,
        )
        srb = TeamParams(
            name="Serbia",
            expected_goals=0.80,
            expected_xg=1.03,
            expected_xga=2.89,
            expected_shots=8.0,
            sot_accuracy_rate=0.40,
            opponent_block_rate=0.256,
            field_tilt=0.39,
            possession_share=0.44,
            expected_corners=2.4,
            sample_n=5,
            shrinkage_k=3.5,
            league_prior_goals=1.05,
        )
        lam_gre = compute_shrunk_and_blended_lambda(gre, opponent=srb, def_weight=0.50)
        self.assertLess(lam_gre, 1.50)

        sim_gs = simulate_fixture_ft90(gre, srb, n_sims=1200, seed=42, dixon_coles_rho=-0.09)
        self.assertTrue(sim_gs["invariants_ok"])
        ev_o15 = evaluate_offer_on_simulations(
            {"selection_key": "mkt_05_total_over_1_5", "category_id": "05", "target": "total", "direction": "OVER", "line": 1.5},
            sim_gs,
            gre,
            srb,
        )
        self.assertLess(ev_o15["expected_stat"], 2.55)

        # 2. High-press PPDA & 3_CBS_OUT corner attenuation + tempo-coupled stress drop + Cat 25 rival pressure fields
        ger = TeamParams(
            name="Germany",
            expected_goals=1.20,
            expected_xg=2.11,
            expected_shots=20.2,
            sot_accuracy_rate=0.248,
            opponent_block_rate=0.248,
            ppda=9.2,
            field_tilt=0.64,
            possession_share=0.69,
            expected_corners=6.0,
            trailing_volume_boost=1.18,
        )
        ned = TeamParams(
            name="Netherlands",
            expected_goals=1.28,
            expected_xg=1.42,
            expected_xga=1.55,
            expected_shots=13.0,
            sot_accuracy_rate=0.36,
            opponent_block_rate=0.245,
            ppda=11.5,
            field_tilt=0.43,
            possession_share=0.44,
            expected_corners=4.9,
            trailing_volume_boost=1.16,
        )
        apply_causal_graph_to_params(
            ger,
            ned,
            nodes=[{"node_id": "N_CTX_AWAY_DEF_CRISIS_3_CBS_OUT", "node_type": "CONTEXT_RISK", "label": "Netherlands 3_CBS_OUT"}],
            edges=[],
        )
        self.assertAlmostEqual(ger.expected_corners, round(6.0 * 0.88, 3), places=3)
        sim_gn = simulate_fixture_ft90(ger, ned, n_sims=1200, seed=42)
        ev_c85 = evaluate_offer_on_simulations(
            {"selection_key": "mkt_07_total_over_8_5", "category_id": "07", "target": "total", "direction": "OVER", "line": 8.5},
            sim_gn,
            ger,
            ned,
        )
        self.assertLess(ev_c85["expected_stat"], 11.0)
        self.assertLess(ev_c85["computed_stress_survival"], ev_c85["probability"])

        ev_gk_h = evaluate_offer_on_simulations(
            {"selection_key": "mkt_25_home_over_1_5", "category_id": "25", "target": "home", "direction": "OVER", "line": 1.5},
            sim_gn,
            ger,
            ned,
        )
        self.assertEqual(ev_gk_h["gk_side"], "home")
        self.assertIsNotNone(ev_gk_h["rival_effective_shots"])
        self.assertLess(ev_gk_h["rival_effective_shots"], 13.0)
        self.assertAlmostEqual(ev_gk_h["rival_field_tilt"], 0.43, places=3)


if __name__ == "__main__":
    unittest.main()
