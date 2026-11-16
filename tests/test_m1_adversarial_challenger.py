"""
Adversarial Stress Test Battery for Milestone 1 Iteration 2
Executed by Challenger 1 to empirically stress-test edge cases, boundary conditions,
and failure modes in hypergraph_db, selector_k, and catalog_40.
"""

import math
import os
import statistics
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import pytest
from pony_engine.catalog_40 import generate_canonical_benchmark_offers, _safe_finite_float
from pony_engine.hypergraph_db import resolve_market_graph_support
from pony_engine.selector_k import evaluate_universal_eligibility


class TestAdversarialCatalog40:
    def test_mixed_valid_invalid_records(self):
        recs = [
            {"goals_total": float("nan")},
            {"goals_total": 2.0},
            {"goals_total": None},
            {"goals_total": 3.0},
            {"goals_total": float("inf")},
        ]
        offers = generate_canonical_benchmark_offers(recs, ["05"])
        assert len(offers) == 2
        assert offers[0]["line"] == 2.5
        assert offers[1]["line"] == 2.5

    def test_asian_handicap_corrupt_records(self):
        recs_corrupt = [
            {"goal_diff": float("nan")},
            {"goal_diff": None},
            {"goal_diff": float("-inf")},
        ]
        offers_06 = generate_canonical_benchmark_offers(recs_corrupt, ["06"])
        assert len(offers_06) == 2
        assert offers_06[0]["line"] == -0.5
        assert offers_06[1]["line"] == 0.5

    def test_player_props_corrupt_records(self):
        recs_player = [
            {"players": {"PlayerA": [float("nan"), None]}},
            {"players": {"PlayerA": [float("inf"), float("-inf")]}},
            {"players": {"PlayerA": ["invalid_str", [1]]}},
        ]
        offers = generate_canonical_benchmark_offers(recs_player, ["17", "24"])
        assert len(offers) == 4
        # Assert each generated line is a finite positive half-integer
        for o in offers:
            line = o["line"]
            assert isinstance(line, float) and math.isfinite(line)
            assert line >= 0.5
            assert (line * 2) % 1 == 0

    def test_dual_target_corrupt_records_degrades_safely(self):
        recs_corrupt = [
            {"corners_h": float("nan"), "corners_a": None},
            {"corners_h": float("inf"), "corners_a": float("-inf")},
        ]
        offers_08 = generate_canonical_benchmark_offers(recs_corrupt, ["08", "10", "25"])
        assert offers_08 == []

    def test_empty_none_and_bogus_categories(self):
        assert generate_canonical_benchmark_offers([], ["05"]) == []
        assert generate_canonical_benchmark_offers(None, ["05"]) == []
        assert generate_canonical_benchmark_offers({"records": []}, ["05"]) == []
        assert generate_canonical_benchmark_offers([{"goals_total": 2}], ["99", "", None]) == []


class TestAdversarialHypergraphSupport:
    def test_zero_or_negative_edges(self):
        m_zero = {"cat_08": {"n_edges": 0, "graph_support": 0.99}}
        assert resolve_market_graph_support("mkt_08_away_under_4_5", "08", "away", "under", "corners", m_zero) is None
        m_neg = {"cat_08": {"n_edges": -1, "graph_support": 0.99}}
        assert resolve_market_graph_support("mkt_08_away_under_4_5", "08", "away", "under", "corners", m_neg) is None

    def test_whitespace_and_mixed_case(self):
        m_weird = {"  CAT_08_AWAY_UNDER  ": {"n_edges": 3, "graph_support": 0.77}}
        res = resolve_market_graph_support("mkt_08_away_under_4_5", "08", "away", "under", "corners", m_weird)
        assert res is not None
        assert res["graph_support"] == 0.77
        assert res["causal_support"] == 0.77

    def test_line_parameter_resolution(self):
        m_line = {"cat_05_total_over_2_5": {"n_edges": 1, "causal_support": 0.92}}
        res = resolve_market_graph_support("mkt_05_total_over_2_5", "05", "total", "over", "goals", m_line, line=2.5)
        assert res is not None
        assert res["graph_support"] == 0.92
        assert res["causal_support"] == 0.92

    def test_none_graph_map_or_invalid_type(self):
        assert resolve_market_graph_support("mkt_05_total_over_2_5", "05", "total", "over", "goals", None) is None
        assert resolve_market_graph_support("mkt_05_total_over_2_5", "05", "total", "over", "goals", "not_a_dict") is None


class TestAdversarialSelectorK:
    def test_orphan_when_zero_edges(self):
        offer = {
            "selection_key": "mkt_11_home_over_12_5",
            "category_id": "11",
            "direction": "over",
            "line": 12.5,
            "target": "home",
            "odds_decimal": 1.85,
            "settlement_period": "FT_90",
            "authentic_offer": True,
        }
        eval_map = {
            offer["selection_key"]: {
                "probability": 0.5,
                "ci_95_low": 0.45,
                "ci_95_high": 0.55,
                "tail_safety": 0.7,
                "stress_test_survival": 0.7,
            }
        }
        g_zero = {"cat_11": {"n_edges": 0, "causal_support": 0.85}}
        el, rej = evaluate_universal_eligibility([offer], eval_map, {}, g_zero)
        assert len(el) == 1
        assert el[0]["graph_orphan"] is True
        assert el[0]["graph_causal_support"] == 0.45

    def test_contradiction_dict_handling(self):
        offer = {
            "selection_key": "mkt_11_home_over_12_5",
            "category_id": "11",
            "direction": "over",
            "line": 12.5,
            "target": "home",
            "odds_decimal": 1.85,
            "settlement_period": "FT_90",
            "authentic_offer": True,
        }
        eval_map = {
            offer["selection_key"]: {
                "probability": 0.5,
                "ci_95_low": 0.45,
                "ci_95_high": 0.55,
                "tail_safety": 0.7,
                "stress_test_survival": 0.7,
            }
        }
        g_sup = {"cat_11": {"n_edges": 2, "causal_support": 0.85}}
        contra = {"cat_11": {"frustration_score": 0.35}}
        el, rej = evaluate_universal_eligibility([offer], eval_map, contra, g_sup)
        assert len(el) == 1
        assert el[0]["frustration_penalty"] == 0.35
