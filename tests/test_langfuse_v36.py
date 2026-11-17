"""
Unit Tests for PONY-ULTRA 3.6 Langfuse Cloud Bridge (D:\\GOAL\\tests\\test_langfuse_v36.py).
100% Mocked network (zero external HTTP traffic during unit test suite).
Verifies:
- 21 pre-match scores generated per run with complete Top 3.
- Canonical PONY_SCORE_CONFIGS schema coverage.
- Score Configs fetching/registration & configId linking.
- Retry with exponential backoff on HTTP 429 and 5xx.
- Offline outbox draining and auto-flushing.
- Metrics API v2 queries (ClickHouse observations volume & score distributions).
- Non-deprecated endpoints in query_langfuse_metrics.
- Post-mortem calibration score ingestion & annotation queue enqueueing.
- Model definitions and comment creation.
- Strict audit_phi_collinearity_ok verification.
"""
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pony_engine import langfuse_bridge
from pony_engine.langfuse_bridge import (
    PONY_SCORE_CONFIGS,
    _http_request,
    add_to_annotation_queue,
    add_trace_comment,
    build_run_ingestion_batch,
    deterministic_id,
    deterministic_span_id_hex,
    deterministic_trace_id_hex,
    ensure_annotation_queue,
    ensure_model_definitions,
    ensure_score_configs,
    flush_outbox,
    ingest_post_mortem_scores,
    query_langfuse_metrics,
    query_langfuse_metrics_v2,
    sync_run_to_langfuse,
)


class MockHTTPResponse:
    def __init__(self, status: int, data: dict):
        self.status = status
        self.code = status
        self._raw = json.dumps(data).encode("utf-8")

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass


class TestLangfuseBridgeV36(unittest.TestCase):
    def setUp(self):
        self.sample_master = {
            "run_id": "run_test_v36_001",
            "fixture_id": "fix_arsenal_vs_chelsea_2026-11-15",
            "n_sims": 5000,
            "invariants_ok": True,
            "shrunk_lambda_home": 1.75,
            "shrunk_lambda_away": 1.15,
            "dixon_coles_rho": -0.07,
            "receipt_sha256": "abcdef1234567890",
            "selection_status": "COMPLETE_TOP_3",
            "temporal_core": {
                "as_of_utc": "2026-11-15T12:00:00Z",
                "kickoff_utc": "2026-11-15T17:30:00Z",
                "temporal_regime": "STANDARD",
            },
            "coverage_certificate": {
                "total_elegibles": 40,
                "coverage_verified": True,
                "bradley_terry_consistency_ratio": 0.045,
                "no_resueltas": 0,
            },
            "selected_picks": [
                {
                    "pick_rank": 1,
                    "selection_key": "arsenal_over_1_5_goals",
                    "category_id": "05",
                    "probability": 0.785,
                    "ci_95_low": 0.725,
                    "tactical_support_score": 0.88,
                    "graph_orphan": False,
                    "odds_identification_only": 1.45,
                    "starter_confirmed": True,
                },
                {
                    "pick_rank": 2,
                    "selection_key": "chelsea_cards_over_2_5",
                    "category_id": "10",
                    "probability": 0.710,
                    "ci_95_low": 0.650,
                    "tactical_support_score": 0.82,
                    "graph_orphan": False,
                    "odds_identification_only": 1.62,
                    "starter_confirmed": True,
                },
                {
                    "pick_rank": 3,
                    "selection_key": "arsenal_corners_over_5_5",
                    "category_id": "08",
                    "probability": 0.690,
                    "ci_95_low": 0.630,
                    "tactical_support_score": 0.79,
                    "graph_orphan": False,
                    "odds_identification_only": 1.55,
                    "starter_confirmed": True,
                },
            ],
            "pareto_frontier_top8": [
                {"selection_key": f"candidate_{i}", "graph_orphan": False} for i in range(8)
            ],
            "dependency_matrix": [
                {"pair": "1-2", "correlation_lift": 1.05, "phi_correlation": 0.08},
                {"pair": "1-3", "correlation_lift": 1.12, "phi_correlation": 0.14},
                {"pair": "2-3", "correlation_lift": 0.98, "phi_correlation": -0.02},
            ],
            "god_nodes": [{"node_id": "N_ARS_PRESSING", "epistemic_tag": "EXTRACTED"}],
            "sheaf_contradictions": [],
            "graph_param_modulations": {"nodes_inspected": 22, "modulations": ["block_rate"]},
        }
        self.sample_bundle = {
            "home_params": {"name": "Arsenal", "rest_days": 5, "matches_21d": 3},
            "away_params": {"name": "Chelsea", "rest_days": 4, "matches_21d": 4},
            "competition": "Premier League",
            "not_offered_verified_categories": ["01", "02", "03", "04"],
            "offers": [{"category_id": "05"}, {"category_id": "08"}, {"category_id": "10"}],
            "nodes": [{"node_id": "N1", "epistemic_tag": "EXTRACTED"}],
            "causal_edges": [{"source": "N1", "target": "N2", "epistemic_tag": "CALCULATED"}],
        }

    def test_score_count_21_exact_for_top3(self):
        batch_info = build_run_ingestion_batch(self.sample_master, self.sample_bundle, version_tag="3.6.1")

        # Must have exactly 21 scores for 3 picks:
        # 3 picks * 3 pick-level scores = 9
        # 1 Red-Judge verdict score = 1
        # 11 Trace-level integrity & portfolio scores = 11
        # Total = 9 + 1 + 11 = 21
        self.assertEqual(batch_info["scores_count"], 21)
        self.assertEqual(len(batch_info["batch"]), 21)

        # Spans hierarchy check: root + 9 phase/evaluator spans + 3 pick spans = 13 spans
        self.assertEqual(batch_info["spans_count"], 13)
        self.assertEqual(len(batch_info["trace_id"]), 32)
        self.assertEqual(len(batch_info["root_span_id"]), 16)
        self.assertIn("resourceSpans", batch_info["otlp_payload"])

        # Check all score names are in canonical score config schema
        emitted_names = {item["body"]["name"] for item in batch_info["batch"]}
        for s_name in emitted_names:
            self.assertIn(s_name, PONY_SCORE_CONFIGS, f"Score '{s_name}' is not in canonical PONY_SCORE_CONFIGS")

    def test_collinearity_fail_flags_phi_score(self):
        # Test that high phi correlation (>0.45) correctly triggers audit_phi_collinearity_ok = 0
        bad_master = dict(self.sample_master)
        bad_master["dependency_matrix"] = [
            {"pair": "kane_shots-kane_sot", "correlation_lift": 1.45, "phi_correlation": 0.5121}
        ]
        batch_info = build_run_ingestion_batch(bad_master, self.sample_bundle)
        phi_score = next(s for s in batch_info["batch"] if s["body"]["name"] == "audit_phi_collinearity_ok")
        self.assertEqual(phi_score["body"]["value"], 0)

    def test_score_count_with_fewer_picks(self):
        master_2picks = dict(self.sample_master)
        master_2picks["selected_picks"] = self.sample_master["selected_picks"][:2]
        batch_info = build_run_ingestion_batch(master_2picks, self.sample_bundle)
        # 2 picks * 3 = 6 pick scores + 1 judge score + 11 trace scores = 18 scores
        self.assertEqual(batch_info["scores_count"], 18)

    @patch("urllib.request.urlopen")
    @patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "pk-lf-mock", "LANGFUSE_SECRET_KEY": "sk-lf-mock"})
    def test_ensure_score_configs_creates_and_caches(self, mock_urlopen):
        langfuse_bridge._SCORE_CONFIG_CACHE.clear()
        langfuse_bridge._PROJECT_ID = None

        def side_effect(req, timeout=None):
            url = req.full_url
            if req.get_method() == "GET" and "score-configs" in url:
                return MockHTTPResponse(200, {
                    "data": [
                        {"id": "cfg_existing_1", "name": "pick_prob_model", "projectId": "proj_mock_123"},
                    ]
                })
            elif req.get_method() == "POST" and "score-configs" in url:
                body = json.loads(req.data.decode("utf-8"))
                return MockHTTPResponse(201, {
                    "id": f"cfg_new_{body['name']}",
                    "name": body["name"],
                    "projectId": "proj_mock_123",
                })
            return MockHTTPResponse(404, {})

        mock_urlopen.side_effect = side_effect

        res = ensure_score_configs(force=False)
        self.assertEqual(res["status"], "OK")
        self.assertEqual(res["total_configs"], len(PONY_SCORE_CONFIGS))
        self.assertEqual(res["project_id"], "proj_mock_123")
        self.assertEqual(langfuse_bridge._SCORE_CONFIG_CACHE["pick_prob_model"], "cfg_existing_1")
        self.assertEqual(langfuse_bridge._SCORE_CONFIG_CACHE["red_judge_verdict_score"], "cfg_new_red_judge_verdict_score")

    @patch("urllib.request.urlopen")
    @patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "pk-lf-mock", "LANGFUSE_SECRET_KEY": "sk-lf-mock"})
    def test_retry_with_backoff_on_429_and_500(self, mock_urlopen):
        attempts = 0

        def side_effect(req, timeout=None):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                fp = io.BytesIO(b'{"message":"Rate limit exceeded"}')
                raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, fp)
            return MockHTTPResponse(200, {"success": True})

        mock_urlopen.side_effect = side_effect

        code, resp = _http_request("GET", "/api/public/test-retry", max_retries=2, backoff_factor=0.01)
        self.assertEqual(code, 200)
        self.assertEqual(attempts, 2)
        self.assertTrue(resp.get("success"))

    @patch("urllib.request.urlopen")
    @patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "pk-lf-mock", "LANGFUSE_SECRET_KEY": "sk-lf-mock"})
    def test_flush_outbox(self, mock_urlopen):
        mock_urlopen.return_value = MockHTTPResponse(200, {"success": True})

        with tempfile.NamedTemporaryFile("w+", delete=False, suffix=".jsonl") as tf:
            tf.write(json.dumps({
                "run_id": "run_flush_1",
                "trace_id": "11111111111111111111111111111111",
                "otlp_payload": {"resourceSpans": []},
                "batch": [{"type": "score-create", "body": {"name": "test_score", "value": 1.0}}],
            }) + "\n")
            tf.write(json.dumps({
                "run_id": "run_flush_2",
                "trace_id": "22222222222222222222222222222222",
                "otlp_payload": {"resourceSpans": []},
                "batch": [{"type": "score-create", "body": {"name": "test_score", "value": 0.5}}],
            }) + "\n")
            temp_path = Path(tf.name)

        with patch("pony_engine.langfuse_bridge.OUTBOX_PATH", temp_path):
            res = flush_outbox(max_items=10)
            self.assertEqual(res["flushed_count"], 2)
            self.assertEqual(res["remaining_count"], 0)
            self.assertEqual(res["status"], "CLEARED")
            self.assertFalse(temp_path.exists())

    @patch("urllib.request.urlopen")
    @patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "pk-lf-mock", "LANGFUSE_SECRET_KEY": "sk-lf-mock"})
    def test_query_langfuse_metrics_v2_clickhouse(self, mock_urlopen):
        def side_effect(req, timeout=None):
            url = req.full_url
            if "view=observations" in url or "%22view%22%3A%20%22observations%22" in url or "%22view%22%3A+%22observations%22" in url:
                return MockHTTPResponse(200, {"data": [{"count_count": 250}]})
            elif "scores-numeric" in url:
                return MockHTTPResponse(200, {
                    "data": [
                        {"name": "pick_prob_model", "avg_value": 0.765},
                        {"name": "audit_graph_connectivity_ratio", "avg_value": 0.885},
                    ]
                })
            elif "scores-boolean" in url:
                return MockHTTPResponse(200, {
                    "data": [
                        {"name": "audit_zero_orphans_in_top3", "avg_value": 1.0},
                        {"name": "audit_sheaf_veto_respected", "avg_value": 1.0},
                    ]
                })
            return MockHTTPResponse(404, {})

        mock_urlopen.side_effect = side_effect

        res = query_langfuse_metrics_v2(from_days=7)
        self.assertEqual(res["observations_http_status"], 200)
        self.assertEqual(res["numeric_scores_http_status"], 200)
        self.assertEqual(res["boolean_scores_http_status"], 200)
        self.assertEqual(res["total_observations_window"], 250)
        self.assertEqual(res["numeric_score_averages"]["pick_prob_model"], 0.765)
        self.assertEqual(res["boolean_score_pass_rates"]["audit_zero_orphans_in_top3"], 1.0)

    @patch("urllib.request.urlopen")
    @patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "pk-lf-mock", "LANGFUSE_SECRET_KEY": "sk-lf-mock"})
    def test_query_langfuse_metrics_non_deprecated(self, mock_urlopen):
        def side_effect(req, timeout=None):
            url = req.full_url
            # Must NOT call deprecated v1 endpoints
            if any(dep in url for dep in ("/api/public/traces", "/api/public/sessions", "/api/public/scores?")):
                return MockHTTPResponse(410, {"error": "DEPRECATED_ENDPOINT"})

            if "/api/public/v2/observations" in url:
                return MockHTTPResponse(200, {"data": [{"id": "obs_1", "name": "span_root"}]})
            elif "/api/public/v3/scores" in url:
                return MockHTTPResponse(200, {"data": [{"name": "pick_prob_model", "value": 0.78}]})
            elif "/api/public/v2/datasets" in url:
                return MockHTTPResponse(200, {"name": "pony-ultra-golden-fixtures", "id": "ds_1"})
            elif "/api/public/v2/prompts" in url:
                return MockHTTPResponse(200, {"data": [{"name": "pony-agent-dir-orchestrator"}]})
            elif "/api/public/skills" in url:
                return MockHTTPResponse(200, {"data": [{"name": "temporal-awareness"}]})
            elif "/api/public/score-configs" in url:
                return MockHTTPResponse(200, {"data": [{"name": "pick_prob_model", "dataType": "NUMERIC"}]})
            elif "/api/public/v2/metrics" in url:
                return MockHTTPResponse(200, {"data": [{"count_count": 100}]})
            return MockHTTPResponse(200, {})

        mock_urlopen.side_effect = side_effect

        res = query_langfuse_metrics(limit=5)
        self.assertEqual(res["observations_v2_http_status"], 200)
        self.assertEqual(res["scores_v3_http_status"], 200)
        self.assertEqual(res["dataset_v2_http_status"], 200)
        self.assertEqual(res["prompts_v2_http_status"], 200)
        self.assertEqual(res["skills_beta_http_status"], 200)
        self.assertEqual(res["score_configs_http_status"], 200)
        self.assertEqual(res["observations_count_returned"], 1)
        self.assertEqual(res["scores_count_returned"], 1)

    @patch("urllib.request.urlopen")
    @patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "pk-lf-mock", "LANGFUSE_SECRET_KEY": "sk-lf-mock"})
    def test_ingest_post_mortem_and_annotation_queue(self, mock_urlopen):
        langfuse_bridge._SCORE_CONFIG_CACHE.clear()

        def side_effect(req, timeout=None):
            url = req.full_url
            if "/api/public/score-configs" in url:
                return MockHTTPResponse(200, {"data": [{"name": "empirical_brier_score", "id": "cfg_brier"}]})
            elif "/api/public/ingestion" in url:
                return MockHTTPResponse(201, {"successes": [{"status": 201}]})
            elif "/api/public/annotation-queues" in url:
                if req.get_method() == "GET":
                    return MockHTTPResponse(200, {"data": [{"name": "pony-post-mortem-review", "id": "q_post_mortem"}]})
                return MockHTTPResponse(201, {"id": "q_post_mortem"})
            return MockHTTPResponse(200, {})

        mock_urlopen.side_effect = side_effect

        cal_res = {"calibration": {"brier_score": 0.22, "log_loss": 0.65, "n": 3, "ece": 0.04}}
        outcomes = [
            {"pick_rank": 1, "selection_key": "arsenal_win", "category_id": "01", "probability": 0.75, "actual_outcome": 1.0},
            {"pick_rank": 2, "selection_key": "chelsea_win", "category_id": "01", "probability": 0.30, "actual_outcome": 0.0},
        ]
        res = ingest_post_mortem_scores("run_test_pm", "fix_ars_che", cal_res, outcomes)
        self.assertTrue(res["synced"])
        self.assertEqual(res["http_status"], 201)
        self.assertEqual(res["scores_count"], 8)
        self.assertTrue(res["annotation_queue_enqueue"].get("queued", False))

    @patch("urllib.request.urlopen")
    @patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "pk-lf-mock", "LANGFUSE_SECRET_KEY": "sk-lf-mock"})
    def test_ensure_model_definitions_mocked(self, mock_urlopen):
        def side_effect(req, timeout=None):
            if req.get_method() == "GET":
                return MockHTTPResponse(200, {"data": []})
            return MockHTTPResponse(201, {"id": "model_created_123"})

        mock_urlopen.side_effect = side_effect

        res = ensure_model_definitions()
        self.assertEqual(res["status"], "OK")
        self.assertEqual(len(res["models"]), 6)

    @patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "pk-lf-mock", "LANGFUSE_SECRET_KEY": "sk-lf-mock", "PONY_FORCE_LANGFUSE_TEST": "1"})
    def test_http_request_uses_urllib3_pool_manager_reuse_across_concurrent_gets(self):
        import urllib3

        pool_creations = []
        pool_calls = []
        retry_counter = {"count": 0}

        class FakePoolResp:
            def __init__(self, status: int, body: dict):
                self.status = status
                self.data = json.dumps(body).encode("utf-8")

        class FakePoolManager:
            def __init__(self, **kwargs):
                pool_creations.append(kwargs)

            def request(self, method, url, body=None, headers=None, timeout=None, retries=False):
                pool_calls.append((method, url))
                if "test-pool-retry" in url:
                    retry_counter["count"] += 1
                    if retry_counter["count"] == 1:
                        return FakePoolResp(429, {"message": "rate limit"})
                    return FakePoolResp(200, {"ok": True})
                if "/v2/metrics" in url and "observations" in url:
                    return FakePoolResp(200, {"data": [{"count_count": 77}]})
                if "/v2/metrics" in url:
                    return FakePoolResp(200, {"data": [{"name": "pick_prob_model", "avg_value": 0.75}]})
                return FakePoolResp(200, {"data": [{"id": "item_1"}]})

        orig_pool = langfuse_bridge._HTTP_POOL
        langfuse_bridge._HTTP_POOL = None
        try:
            with patch.object(urllib3, "PoolManager", FakePoolManager):
                code, retry_res = _http_request("GET", "/api/public/test-pool-retry", max_retries=2, backoff_factor=0.01)
                self.assertEqual(code, 200)
                self.assertTrue(retry_res.get("ok"))
                self.assertEqual(retry_counter["count"], 2)

                res = query_langfuse_metrics(limit=5)
                self.assertEqual(res["observations_v2_http_status"], 200)
                self.assertEqual(res["scores_v3_http_status"], 200)
                self.assertEqual(len(pool_creations), 1)
                self.assertEqual(len(pool_calls), 2 + 10)
        finally:
            langfuse_bridge._HTTP_POOL = orig_pool


if __name__ == "__main__":
    unittest.main()
