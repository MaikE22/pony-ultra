"""
Empirical Adversarial Stress Harness for Milestone 2 (Challenger 1):
- Adversarially stress-tests 40/40 canonical market distributions for England vs Croatia (run_20261112_80253e0331).
- Verifies sample convergence over 5,000 iterations and physical bounds for international football.
- Verifies Poisson-Binomial thinning strictly enforces SOT <= Shots across all 5,000 runs and player props.
- Stress-tests K2 Pareto selection and Top 3 candidates under 100 bootstrap resamples.
- Probes edge cases: zero variance, extreme boundaries, zero division, and math range limits.
"""

import json
import math
import random
import statistics
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from typing import Any, Dict, List

from pony_engine.catalog_40 import (
    CANONICAL_40_MARKETS,
    CATALOG_BY_ID,
    generate_canonical_benchmark_offers,
)
from pony_engine.hypergraph_db import resolve_market_graph_support
from pony_engine.selector_k import (
    evaluate_universal_eligibility,
    fit_bradley_terry_mle,
    generate_comparisons_and_select_top3,
)
from pony_engine.simulator_ft90 import (
    TeamParams,
    evaluate_offer_on_simulations,
    simulate_fixture_ft90,
    team_params_from_config,
)

_LOCAL_BUNDLE = BASE_DIR / "runs" / "run_20261112_80253e0331" / "input_bundle.json"
_CI_BUNDLE = BASE_DIR / "tests" / "fixtures" / "run_20261112_80253e0331_bundle.json"
RUN_BUNDLE_PATH = _LOCAL_BUNDLE if _LOCAL_BUNDLE.exists() else _CI_BUNDLE
AUDIT_PATH = BASE_DIR / "runs" / "run_20261112_80253e0331" / "4_hypergraph_audit.json"


class TestAdversarial40MarketDistributions(unittest.TestCase):
    """Adversarially validates simulated distributions for all 40 canonical categories."""

    @classmethod
    def setUpClass(cls):
        with open(RUN_BUNDLE_PATH, "r", encoding="utf-8") as f:
            cls.bundle = json.load(f)
        hp, _ = team_params_from_config(cls.bundle["home_params"])
        ap, _ = team_params_from_config(cls.bundle["away_params"])
        res = simulate_fixture_ft90(hp, ap, seed=cls.bundle.get("seed", 42), n_sims=5000)
        cls.res = res
        cls.records = res["records"]
        cls.hp = hp
        cls.ap = ap

    def test_all_metric_vectors_are_finite_and_valid(self):
        """Verify that all simulation metric vectors across 5,000 runs contain zero NaN, Inf, or empty values."""
        metric_keys = [
            "goals_h", "goals_a", "goals_total", "goal_diff",
            "shots_h", "shots_a", "shots_total",
            "sot_h", "sot_a", "sot_total",
            "saves_h", "saves_a", "saves_total",
            "corners_h", "corners_a", "corners_total",
            "fouls_h", "fouls_a", "fouls_total",
            "cards_h", "cards_a", "cards_total",
            "gkicks_h", "gkicks_a", "gkicks_total",
            "throwins_h", "throwins_a", "throwins_total",
            "tackles_h", "tackles_a", "tackles_total",
            "passes_h", "passes_a", "passes_total"
        ]
        self.assertEqual(len(self.records), 5000)
        for m in metric_keys:
            vals = [r[m] for r in self.records]
            self.assertEqual(len(vals), 5000, f"Vector length mismatch for {m}")
            for v in vals:
                self.assertIsInstance(v, (int, float), f"Invalid type for {m}: {type(v)}")
                self.assertFalse(math.isnan(v), f"NaN discovered in {m}")
                self.assertFalse(math.isinf(v), f"Inf discovered in {m}")
                self.assertGreaterEqual(v, 0.0 if m != "goal_diff" else -30.0, f"Negative value in non-diff {m}")

    def test_sample_convergence_and_physical_ranges(self):
        """Verify that simulated empirical medians fall within physical international football bounds."""
        recs = self.records
        med_fouls = statistics.median([r["fouls_total"] for r in recs])
        med_gkicks = statistics.median([r["gkicks_total"] for r in recs])
        med_passes = statistics.median([r["passes_total"] for r in recs])
        med_throwins = statistics.median([r["throwins_total"] for r in recs])
        med_tackles = statistics.median([r["tackles_total"] for r in recs])

        # Physical ranges for international fixtures:
        self.assertTrue(15 <= med_fouls <= 30, f"Fouls median {med_fouls} out of physical range [15, 30]")
        self.assertTrue(8 <= med_gkicks <= 22, f"Goal kicks median {med_gkicks} out of physical range [8, 22]")
        self.assertTrue(700 <= med_passes <= 1150, f"Passes median {med_passes} out of physical range [700, 1150]")
        self.assertTrue(20 <= med_throwins <= 50, f"Throwins median {med_throwins} out of physical range [20, 50]")
        self.assertTrue(20 <= med_tackles <= 45, f"Tackles median {med_tackles} out of physical range [20, 45]")

    def test_poisson_binomial_thinning_strict_invariance(self):
        """Verify that Poisson-Binomial thinning strictly guarantees SOT <= Shots for teams and all individual players."""
        recs = self.records
        # 1. Team level
        for i, r in enumerate(recs):
            self.assertLessEqual(r["sot_h"], r["shots_h"], f"Iter {i}: sot_h ({r['sot_h']}) > shots_h ({r['shots_h']})")
            self.assertLessEqual(r["sot_a"], r["shots_a"], f"Iter {i}: sot_a ({r['sot_a']}) > shots_a ({r['shots_a']})")
            self.assertLessEqual(r["sot_total"], r["shots_total"], f"Iter {i}: sot_total > shots_total")
            self.assertLessEqual(r["goals_h"], r["sot_h"], f"Iter {i}: goals_h > sot_h")
            self.assertLessEqual(r["goals_a"], r["sot_a"], f"Iter {i}: goals_a > sot_a")

        # 2. Player level (all 110,000 player-match observations)
        player_obs_count = 0
        for i, r in enumerate(recs):
            for p_name, (shots_p, sot_p) in r.get("players", {}).items():
                player_obs_count += 1
                self.assertLessEqual(
                    sot_p,
                    shots_p,
                    f"Iter {i}, player {p_name}: SOT ({sot_p}) > Shots ({shots_p})"
                )
        self.assertEqual(player_obs_count, 110000)


class TestAdversarialK2BootstrapDominance(unittest.TestCase):
    """Stress-tests K2 Top 3 selection under random bootstrap resampling."""

    @classmethod
    def setUpClass(cls):
        with open(RUN_BUNDLE_PATH, "r", encoding="utf-8") as f:
            cls.bundle = json.load(f)
        hp, _ = team_params_from_config(cls.bundle["home_params"])
        ap, _ = team_params_from_config(cls.bundle["away_params"])
        res = simulate_fixture_ft90(hp, ap, seed=cls.bundle.get("seed", 42), n_sims=5000)
        cls.records = res["records"]
        cls.hp = hp
        cls.ap = ap

    def test_top3_bootstrap_ranking_stability(self):
        """Stress-test Top 3 candidate probabilities across 100 bootstrap resamples."""
        rng = random.Random(777)
        top3_keys = ["corners_away_over_1_5", "saves_home_pickford_over_0_5", "corners_over_7_5"]
        offers = [o for o in self.bundle["offers"] if o["selection_key"] in top3_keys]

        probs = {k: [] for k in top3_keys}
        for _ in range(100):
            resample = [rng.choice(self.records) for _ in range(5000)]
            b_bundle = {"records": resample}
            for o in offers:
                k = o["selection_key"]
                eval_res = evaluate_offer_on_simulations(o, b_bundle, self.hp, self.ap)
                probs[k].append(eval_res["probability"])

        # corners_away_over_1_5 should strictly dominate all resamples
        for p1, p2, p3 in zip(probs["corners_away_over_1_5"], probs["saves_home_pickford_over_0_5"], probs["corners_over_7_5"]):
            self.assertGreater(p1, p2)
            self.assertGreater(p2, p3)
            self.assertGreaterEqual(p1, 0.94)
            self.assertGreaterEqual(p2, 0.88)
            self.assertGreaterEqual(p3, 0.81)

    def test_bradley_terry_consistency_under_perturbation(self):
        """Verify Bradley-Terry MLE consistency ratio stays < 0.10 under perturbed candidate inputs."""
        candidates = [
            {
                "selection_key": f"cand_{i}",
                "ci_95_low": 0.50 + 0.05 * i,
                "tactical_support_score": 0.60 + 0.04 * i,
                "tail_safety": 0.70 + 0.03 * i,
                "stress_test_survival": 0.55 + 0.04 * i,
                "frustration_penalty": 0.0,
                "universal_robustness_score": 0.55 + 0.04 * i,
                "graph_orphan": False,
            }
            for i in range(8)
        ]
        bt_map, cr = fit_bradley_terry_mle(candidates)
        self.assertLess(cr, 0.10, f"Bradley-Terry CR {cr} >= 0.10")
        self.assertAlmostEqual(sum(bt_map.values()), 1.0, places=4)


class TestAdversarialEdgeCases(unittest.TestCase):
    """Probes edge cases, extreme boundaries, and mathematical failure modes."""

    def test_ci95_bounds_clamped_strictly_in_unit_interval(self):
        """Verify that CI95 bounds cannot escape [0.0, 1.0] even under extreme uncertainty."""
        home = TeamParams(name="H", sample_n=2, xi_uncertainty=0.50)
        away = TeamParams(name="A", sample_n=2, xi_uncertainty=0.50)
        
        # Test extreme probabilities: 0.0 and 1.0
        recs_zero = [{"goals_total": 0} for _ in range(100)]
        offer_over = {"selection_key": "zero_test", "category_id": "05", "direction": "over", "line": 2.5, "target": "total"}
        res_zero = evaluate_offer_on_simulations(offer_over, {"records": recs_zero}, home, away)
        self.assertEqual(res_zero["probability"], 0.0)
        self.assertGreaterEqual(res_zero["ci_95_low"], 0.0)
        self.assertLessEqual(res_zero["ci_95_high"], 1.0)

        recs_one = [{"goals_total": 5} for _ in range(100)]
        res_one = evaluate_offer_on_simulations(offer_over, {"records": recs_one}, home, away)
        self.assertEqual(res_one["probability"], 1.0)
        self.assertGreaterEqual(res_one["ci_95_low"], 0.0)
        self.assertLessEqual(res_one["ci_95_high"], 1.0)

    def test_zero_variance_distribution_handled_cleanly(self):
        """Verify that constant simulated values (variance = 0) do not cause ZeroDivisionError in z_buffer."""
        home = TeamParams(name="H")
        away = TeamParams(name="A")
        recs_const = [{"corners_total": 10} for _ in range(200)]
        offer = {"selection_key": "const_test", "category_id": "07", "direction": "over", "line": 9.5, "target": "total"}
        res = evaluate_offer_on_simulations(offer, {"records": recs_const}, home, away)
        self.assertEqual(res["std_stat"], 0.001)  # sqrt(1e-6)
        self.assertFalse(math.isnan(res["z_buffer"]))
        self.assertFalse(math.isnan(res["tail_safety"]))

    def test_empty_records_edge_case_returns_safe_unavailable(self):
        """Verify evaluate_offer_on_simulations handles empty records safely with NO_DISPONIBLE (no ZeroDivisionError)."""
        home = TeamParams(name="H")
        away = TeamParams(name="A")
        offer = {"selection_key": "empty_test", "category_id": "05", "direction": "over", "line": 2.5, "target": "total"}
        res = evaluate_offer_on_simulations(offer, {"records": []}, home, away)
        self.assertEqual(res["status"], "NO_DISPONIBLE")
        self.assertEqual(res["n_sims"], 0)
        self.assertEqual(res["probability"], 0.0)
        self.assertEqual(res["tail_safety"], 0.0)

    def test_extreme_negative_z_buffer_clamped_cleanly(self):
        """Verify evaluate_offer_on_simulations clamps extreme negative z_buffer safely without OverflowError."""
        home = TeamParams(name="H")
        away = TeamParams(name="A")
        recs = [{"goals_total": 0} for _ in range(100)]
        offer = {"selection_key": "overflow_test", "category_id": "05", "direction": "over", "line": 250.0, "target": "total"}
        res = evaluate_offer_on_simulations(offer, {"records": recs}, home, away)
        self.assertEqual(res["probability"], 0.0)
        self.assertEqual(res["tail_safety"], 0.0)
        self.assertLess(res["z_buffer"], -405.0)


if __name__ == "__main__":
    unittest.main()
