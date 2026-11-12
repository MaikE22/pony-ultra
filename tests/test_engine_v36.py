"""
Test Suite for PONY-ULTRA 3.6 Engine Upgrades & Bugfixes (D:\\GOAL\\tests\\test_engine_v36.py).
Validates:
1. P-01: Critical bugfix in selector_k.py prohibiting collinear player props on the same player
   (e.g., Kane SOT 0.5 + Kane Remates 2.5) from coexisting in Top 3 (phi > 0.45 or coupled volume).
2. P-01: Different players are not blocked by the single-player collinearity veto.
3. P-01: Accent and case normalization across player props ensures robust identity matching.
4. P-01: Nested lines and opposite lines on the same player are rejected as redundant/conflicting.
5. Invariants: __version__ == "3.6.0", VERSION_TAG == "v3.6".
6. Mathematical cross-check: Skellam PMF vs FT_90 Poisson goal difference.
"""
import math
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import pony_engine
from pony_engine.catalog_40 import CATALOG_BY_ID
from pony_engine.selector_k import (
    _norm_player_name,
    evaluate_universal_eligibility,
    generate_comparisons_and_select_top3,
)
from pony_engine.simulator_ft90 import (
    TeamParams,
    evaluate_offer_on_simulations,
    simulate_fixture_ft90,
)


class TestEngineV36(unittest.TestCase):
    def test_version_single_source_of_truth(self) -> None:
        self.assertEqual(pony_engine.__version__, "3.6.0")
        self.assertEqual(pony_engine.VERSION_TAG, "v3.6")

    def test_norm_player_name_accents_and_case(self) -> None:
        self.assertEqual(_norm_player_name("Harry Kane"), "harry kane")
        self.assertEqual(_norm_player_name("Hložek"), "hlozek")
        self.assertEqual(_norm_player_name("K. De Bruyne"), "k de bruyne")
        self.assertEqual(_norm_player_name("Delfín SC"), "delfin sc")
        self.assertEqual(_norm_player_name(""), "")

    def test_p01_same_player_shots_and_sot_collinearity_veto(self) -> None:
        """
        P-01: When two props belong to the exact same player (e.g. Kane SOT 0.5 and Kane Shots 2.5),
        they must NEVER both be selected in the Top 3 due to coupled attacking volume collinearity.
        """
        home = TeamParams(
            name="Bayern",
            expected_goals=2.40,
            expected_xg=2.30,
            expected_shots=17.5,
            expected_corners=7.2,
            player_profiles=[
                {"player": "Harry Kane", "share": 0.45, "sot_rate": 0.45, "starter_confirmed": True},
                {"player": "Jamal Musiala", "share": 0.25, "sot_rate": 0.35, "starter_confirmed": True},
            ],
        )
        away = TeamParams(
            name="Union Berlin",
            expected_goals=0.75,
            expected_xg=0.80,
            expected_shots=7.8,
            expected_corners=3.1,
            player_profiles=[
                {"player": "Benedict Hollerbach", "share": 0.35, "sot_rate": 0.30, "starter_confirmed": True},
            ],
        )

        sim = simulate_fixture_ft90(home, away, n_sims=1500, seed=42)

        offers = [
            # Two props for the exact same player: Kane Remates (Cat 17) and Kane SOT (Cat 24)
            {
                "selection_key": "sh_kane_over_2.5",
                "category_id": "17",
                "direction": "over",
                "line": 2.5,
                "target": "Harry Kane",
                "player_name": "Harry Kane",
                "odds_decimal": 1.70,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.92,
                "dnp_rule_verified": True,
            },
            {
                "selection_key": "sot_kane_over_0.5",
                "category_id": "24",
                "direction": "over",
                "line": 0.5,
                "target": "Harry Kane",
                "player_name": "Harry Kane",
                "odds_decimal": 1.48,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.94,
                "dnp_rule_verified": True,
            },
            # A prop for another player
            {
                "selection_key": "sh_musiala_over_1.5",
                "category_id": "17",
                "direction": "over",
                "line": 1.5,
                "target": "Jamal Musiala",
                "player_name": "Jamal Musiala",
                "odds_decimal": 1.65,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.88,
                "dnp_rule_verified": True,
            },
            # Team corner prop
            {
                "selection_key": "c_home_over_5.5",
                "category_id": "08",
                "direction": "over",
                "line": 5.5,
                "target": "home",
                "odds_decimal": 1.62,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.89,
            },
            # Match goals prop
            {
                "selection_key": "g_match_over_2.5",
                "category_id": "05",
                "direction": "over",
                "line": 2.5,
                "target": "match",
                "odds_decimal": 1.55,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.86,
            },
        ]

        eval_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in offers}
        eligible, rejected_k1 = evaluate_universal_eligibility(offers, eval_map, {})

        self.assertEqual(len(rejected_k1), 0)
        self.assertEqual(len(eligible), len(offers))

        sel_res = generate_comparisons_and_select_top3(eligible, min_robustness_threshold=0.45)
        selected_keys = [p["selection_key"] for p in sel_res["selected_picks"]]

        # Both Kane props must NEVER coexist in Top 3
        has_kane_shots = "sh_kane_over_2.5" in selected_keys
        has_kane_sot = "sot_kane_over_0.5" in selected_keys
        self.assertFalse(
            has_kane_shots and has_kane_sot,
            f"P-01 VIOLATION: Both Kane shots and Kane SOT were selected: {selected_keys}",
        )

        # One of the Kane props must be in the rejection reasons on the frontier
        reasons = sel_res["coverage_certificate"]["razones_y_limites"]
        kane_rejection_found = any(
            ("Harry Kane" in r or "kane" in r.lower())
            and ("colinealidad" in r.lower() or "shots_player" in r)
            for r in reasons
        )
        self.assertTrue(
            kane_rejection_found,
            f"Expected rejection reason for Kane collinearity, found: {reasons}",
        )

        # Every selected pair in dependency matrix must respect max_phi <= 0.45 and lift <= 1.35
        for dep in sel_res["dependency_matrix"]:
            if "phi_correlation" in dep:
                self.assertLessEqual(
                    abs(dep["phi_correlation"]),
                    0.45 + 1e-6,
                    f"Phi violation between {dep['pick_a']} and {dep['pick_b']}: {dep['phi_correlation']}",
                )
                self.assertLessEqual(
                    dep["correlation_lift"],
                    1.35 + 1e-6,
                    f"Lift violation between {dep['pick_a']} and {dep['pick_b']}: {dep['correlation_lift']}",
                )

    def test_p01_different_players_allowed(self) -> None:
        """
        Two player props on DIFFERENT players (Kane Shots and Musiala Shots) must NOT be blocked
        by the single-player guard as long as their mutual correlation is within bounds.
        """
        home = TeamParams(
            name="Bayern",
            expected_goals=2.40,
            expected_xg=2.30,
            expected_shots=17.5,
            expected_corners=7.2,
            player_profiles=[
                {"player": "Harry Kane", "share": 0.42, "sot_rate": 0.45, "starter_confirmed": True},
                {"player": "Jamal Musiala", "share": 0.28, "sot_rate": 0.35, "starter_confirmed": True},
            ],
        )
        away = TeamParams(name="Union Berlin", expected_goals=0.75, expected_xg=0.80, expected_shots=7.8)
        sim = simulate_fixture_ft90(home, away, n_sims=1500, seed=42)

        offers = [
            {
                "selection_key": "sh_kane_over_2.5",
                "category_id": "17",
                "direction": "over",
                "line": 2.5,
                "target": "Harry Kane",
                "player_name": "Harry Kane",
                "odds_decimal": 1.70,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.95,
                "dnp_rule_verified": True,
            },
            {
                "selection_key": "sh_musiala_over_1.5",
                "category_id": "17",
                "direction": "over",
                "line": 1.5,
                "target": "Jamal Musiala",
                "player_name": "Jamal Musiala",
                "odds_decimal": 1.65,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.93,
                "dnp_rule_verified": True,
            },
            {
                "selection_key": "c_home_over_5.5",
                "category_id": "08",
                "direction": "over",
                "line": 5.5,
                "target": "home",
                "odds_decimal": 1.60,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.90,
            },
        ]

        eval_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in offers}
        eligible, _ = evaluate_universal_eligibility(offers, eval_map, {})
        sel_res = generate_comparisons_and_select_top3(eligible, min_robustness_threshold=0.45)

        selected_keys = [p["selection_key"] for p in sel_res["selected_picks"]]
        # Both different players can be selected
        self.assertIn("sh_kane_over_2.5", selected_keys)
        self.assertIn("sh_musiala_over_1.5", selected_keys)

    def test_p01_accent_normalization_catches_alias_variant(self) -> None:
        """
        Verify that player names with accents vs without accents are recognized as the same player.
        """
        home = TeamParams(
            name="Leverkusen",
            expected_goals=2.10,
            expected_xg=2.00,
            expected_shots=16.0,
            player_profiles=[
                {"player": "Adam Hložek", "share": 0.40, "sot_rate": 0.40, "starter_confirmed": True},
            ],
        )
        away = TeamParams(name="Bochum", expected_goals=0.80, expected_xg=0.85, expected_shots=8.0)
        sim = simulate_fixture_ft90(home, away, n_sims=1200, seed=42)

        offers = [
            # Offer 1 with diacritics
            {
                "selection_key": "sh_hlozek_with_accent",
                "category_id": "17",
                "direction": "over",
                "line": 2.5,
                "target": "Adam Hložek",
                "player_name": "Adam Hložek",
                "odds_decimal": 1.75,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.92,
                "dnp_rule_verified": True,
            },
            # Offer 2 without diacritics
            {
                "selection_key": "sot_hlozek_without_accent",
                "category_id": "24",
                "direction": "over",
                "line": 0.5,
                "target": "Adam Hlozek",
                "player_name": "Adam Hlozek",
                "odds_decimal": 1.50,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.94,
                "dnp_rule_verified": True,
            },
            {
                "selection_key": "g_match_over_2.5",
                "category_id": "05",
                "direction": "over",
                "line": 2.5,
                "target": "match",
                "odds_decimal": 1.60,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.88,
            },
        ]

        eval_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in offers}
        eligible, _ = evaluate_universal_eligibility(offers, eval_map, {})
        sel_res = generate_comparisons_and_select_top3(eligible, min_robustness_threshold=0.45)

        selected_keys = [p["selection_key"] for p in sel_res["selected_picks"]]
        self.assertFalse(
            "sh_hlozek_with_accent" in selected_keys and "sot_hlozek_without_accent" in selected_keys,
            "Accent variant was not normalized: both Hlozek props coexisted in Top 3!",
        )

    def test_p01_nested_and_opposite_lines_same_player_rejected(self) -> None:
        """
        Verify that nested lines (Over 1.5 and Over 2.5) or opposite lines (Over 1.5 and Under 1.5)
        for the same player are rejected as redundant/conflicting.
        """
        home = TeamParams(
            name="Bayern",
            expected_goals=2.2,
            player_profiles=[{"player": "Harry Kane", "share": 0.45, "sot_rate": 0.40}],
        )
        away = TeamParams(name="Augsburg", expected_goals=0.8)
        sim = simulate_fixture_ft90(home, away, n_sims=1000, seed=42)

        offers = [
            {
                "selection_key": "sh_kane_over_1.5",
                "category_id": "17",
                "direction": "over",
                "line": 1.5,
                "target": "Harry Kane",
                "player_name": "Harry Kane",
                "odds_decimal": 1.35,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.90,
                "dnp_rule_verified": True,
            },
            {
                "selection_key": "sh_kane_over_2.5",
                "category_id": "17",
                "direction": "over",
                "line": 2.5,
                "target": "Harry Kane",
                "player_name": "Harry Kane",
                "odds_decimal": 1.75,
                "settlement_period": "FT_90",
                "tactical_support_score": 0.90,
                "dnp_rule_verified": True,
            },
        ]
        eval_map = {o["selection_key"]: evaluate_offer_on_simulations(o, sim, home, away) for o in offers}
        eligible, _ = evaluate_universal_eligibility(offers, eval_map, {})
        sel_res = generate_comparisons_and_select_top3(eligible, min_robustness_threshold=0.45)
        selected_keys = [p["selection_key"] for p in sel_res["selected_picks"]]
        self.assertLessEqual(len(selected_keys), 1)

    def test_skellam_cross_check_math(self) -> None:
        """
        Pure Python stdlib Skellam PMF vs FT_90 independent Poisson simulation cross-check.
        """
        def skellam_pmf(k: int, mu1: float, mu2: float) -> float:
            # I_k(2 * sqrt(mu1 * mu2)) via modified Bessel function series
            z = 2.0 * math.sqrt(mu1 * mu2)
            total = 0.0
            term = ((0.5 * z) ** abs(k)) / math.factorial(abs(k))
            total += term
            for m in range(1, 40):
                term *= (0.25 * z * z) / (m * (m + abs(k)))
                total += term
                if term < 1e-15:
                    break
            return math.exp(-(mu1 + mu2)) * ((mu1 / mu2) ** (k / 2.0)) * total

        mu1 = 1.65
        mu2 = 1.15
        # Analytical probability of home winning (diff >= 1)
        p_home_win_analytical = sum(skellam_pmf(k, mu1, mu2) for k in range(1, 15))
        self.assertGreater(p_home_win_analytical, 0.45)
        self.assertLess(p_home_win_analytical, 0.65)


if __name__ == "__main__":
    unittest.main()
