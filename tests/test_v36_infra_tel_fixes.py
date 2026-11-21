from __future__ import annotations

import argparse
import hashlib
import importlib
import io
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock

import pytest

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
if str(BASE_DIR / "scripts") not in sys.path:
    sys.path.insert(0, str(BASE_DIR / "scripts"))


def _minimal_valid_bundle(fixture_id: str = "fix_infra_test", run_id: str = "run_infra_test") -> dict:
    return {
        "fixture_id": fixture_id,
        "run_id": run_id,
        "seed": 42,
        "n_sims": 400,
        "dixon_coles_rho": -0.07,
        "as_of_utc": "2026-11-16T18:00:00Z",
        "kickoff_utc": "2026-11-17T20:00:00Z",
        "competition": "La Liga",
        "home_params": {
            "name": "Real Sociedad",
            "expected_goals": 1.55,
            "expected_xg": 1.52,
            "expected_corners": 5.3,
            "expected_shots": 13.8,
            "expected_sot": 4.9,
            "expected_cards": 2.1,
            "expected_fouls": 11.4,
            "expected_goal_kicks": 6.8,
            "expected_throw_ins": 18.2,
            "expected_tackles": 16.5,
            "expected_passes": 485.0,
            "xi_uncertainty": 0.05,
            "sample_n": 10,
            "coach": "Imanol Alguacil",
            "coach_tenure_matches": 80,
            "rest_days": 5,
            "player_profiles": [
                {
                    "player": "Mikel Oyarzabal",
                    "role": "ST",
                    "share": 0.24,
                    "sot_rate": 0.44,
                    "starter_confirmed": True,
                    "penalty_taker": True,
                }
            ],
        },
        "away_params": {
            "name": "Osasuna",
            "expected_goals": 1.05,
            "expected_xg": 1.02,
            "expected_corners": 4.1,
            "expected_shots": 10.6,
            "expected_sot": 3.5,
            "expected_cards": 2.4,
            "expected_fouls": 12.6,
            "expected_goal_kicks": 8.4,
            "expected_throw_ins": 19.0,
            "expected_tackles": 17.2,
            "expected_passes": 395.0,
            "xi_uncertainty": 0.05,
            "sample_n": 10,
            "coach": "Vicente Moreno",
            "coach_tenure_matches": 14,
            "rest_days": 6,
            "player_profiles": [
                {
                    "player": "Ante Budimir",
                    "role": "ST",
                    "share": 0.28,
                    "sot_rate": 0.42,
                    "starter_confirmed": True,
                    "penalty_taker": True,
                }
            ],
        },
        "sources": [
            {"provider": "Betano", "url": "https://betano.example/match"},
            {"provider": "Opta", "url": "https://opta.example/stats"},
        ],
        "nodes": [
            {
                "node_id": "N_HOME_PRESS",
                "node_type": "TACTICAL_PATTERN",
                "label": "High home progression",
                "epistemic_tag": "EXTRACTED",
                "weight": 0.80,
            },
            {
                "node_id": "N_CTX_REF",
                "node_type": "CONTEXT_REFEREE",
                "label": "Arbitro: Jesus Gil Manzano",
                "epistemic_tag": "EXTRACTED",
                "weight": 0.72,
            },
        ],
        "causal_edges": [
            {
                "source": "N_HOME_PRESS",
                "target": "mkt_01_1x2_home",
                "mechanism": "caused",
                "weight": 0.80,
                "epistemic_tag": "EXTRACTED",
            },
            {
                "source": "N_HOME_PRESS",
                "target": "mkt_11_shots_home_over_12_5",
                "mechanism": "enabled",
                "weight": 0.78,
                "epistemic_tag": "EXTRACTED",
            },
            {
                "source": "N_CTX_REF",
                "target": "mkt_09_cards_over_3_5",
                "mechanism": "amplified",
                "weight": 0.72,
                "epistemic_tag": "EXTRACTED",
            },
        ],
        "offers": [
            {
                "category_id": "01",
                "market_title": "1x2",
                "selection_key": "mkt_01_1x2_home",
                "target": "home",
                "direction": "win",
                "odds_decimal": 1.85,
                "provider": "Betano",
                "offer_status": "AVAILABLE",
            },
            {
                "category_id": "11",
                "market_title": "Remates Local Over 12.5",
                "selection_key": "mkt_11_shots_home_over_12_5",
                "target": "home",
                "direction": "over",
                "line": 12.5,
                "odds_decimal": 1.80,
                "provider": "Betano",
                "offer_status": "AVAILABLE",
            },
            {
                "category_id": "09",
                "market_title": "Tarjetas Totales Over 3.5",
                "selection_key": "mkt_09_cards_over_3_5",
                "target": "total",
                "direction": "over",
                "line": 3.5,
                "odds_decimal": 1.75,
                "provider": "Betano",
                "offer_status": "AVAILABLE",
            },
            {
                "category_id": "07",
                "market_title": "Corners Totales Over 8.5",
                "selection_key": "mkt_07_corners_over_8_5",
                "target": "total",
                "direction": "over",
                "line": 8.5,
                "odds_decimal": 1.78,
                "provider": "Betano",
                "offer_status": "AVAILABLE",
            },
        ],
    }


# ---------------------------------------------------------------------------
# 1. Sentry Blackout Across Reload & Single Bounded CLI Exit Flush
# ---------------------------------------------------------------------------


def test_sentry_preserves_active_client_across_reload(monkeypatch):
    from pony_engine import sentry_telemetry

    fake_client = MagicMock()
    fake_client.is_active.return_value = True

    fake_sdk = ModuleType("sentry_sdk")
    fake_sdk.get_client = MagicMock(return_value=fake_client)
    fake_sdk.init = MagicMock()
    fake_sdk.flush = MagicMock()

    monkeypatch.setenv("SENTRY_DSN", "https://abc123@o1.ingest.sentry.io/1")
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setitem(sys.modules, "sentry_sdk", fake_sdk)

    reloaded = importlib.reload(sentry_telemetry)
    assert reloaded._INITIALIZED is False
    assert reloaded._has_active_sdk_client() is True

    ok = reloaded.init_sentry(component="mcp_server", force=True)
    assert ok is True
    assert reloaded._is_initialized() is True
    assert fake_sdk.init.call_count == 0


def test_sentry_single_bounded_flush_on_atexit_and_idle_skip(monkeypatch):
    from pony_engine import sentry_telemetry

    fake_sdk = ModuleType("sentry_sdk")
    fake_client = MagicMock()
    fake_client.is_active.return_value = True
    fake_client.transport = MagicMock()
    fake_client.transport._worker = MagicMock()
    fake_client.transport._worker._queue = MagicMock()
    fake_client.transport._worker._queue.unfinished_tasks = 0
    fake_sdk.get_client = MagicMock(return_value=fake_client)
    fake_sdk.flush = MagicMock()

    monkeypatch.setitem(sys.modules, "sentry_sdk", fake_sdk)
    monkeypatch.setattr(sentry_telemetry, "_INITIALIZED", True)
    monkeypatch.setattr(sentry_telemetry, "_NEEDS_FLUSH", False)

    # Idle flush (no events marked, empty queue) should be a no-op
    assert sentry_telemetry._transport_has_pending(fake_sdk) is False
    sentry_telemetry.flush_sentry(timeout=0.5)
    assert fake_sdk.flush.call_count == 0

    # Pending transport queue item triggers bounded flush even when _NEEDS_FLUSH is False
    fake_client.transport._worker._queue.unfinished_tasks = 1
    assert sentry_telemetry._transport_has_pending(fake_sdk) is True
    sentry_telemetry.flush_sentry(timeout=0.5)
    assert fake_sdk.flush.call_count == 1
    fake_client.transport._worker._queue.unfinished_tasks = 0

    # Pending event triggers one bounded flush, then atexit becomes a no-op
    monkeypatch.setattr(sentry_telemetry, "_NEEDS_FLUSH", True)
    sentry_telemetry.flush_sentry()
    assert fake_sdk.flush.call_count == 2
    assert fake_sdk.flush.call_args.kwargs == {"timeout": 0.5}
    assert sentry_telemetry._NEEDS_FLUSH is False

    sentry_telemetry._atexit_flush_sentry()
    assert fake_sdk.flush.call_count == 2


def test_sentry_spans_no_deprecation_warning_and_disable_atexit(monkeypatch):
    import sentry_sdk as real_sentry_sdk
    from pony_engine import sentry_telemetry

    init_calls = []
    monkeypatch.setattr(real_sentry_sdk, "get_client", MagicMock(return_value=None))
    monkeypatch.setattr(real_sentry_sdk, "is_initialized", MagicMock(return_value=False))
    monkeypatch.setattr(real_sentry_sdk, "set_tag", MagicMock())
    monkeypatch.setattr(real_sentry_sdk, "init", lambda **kwargs: init_calls.append(kwargs))

    monkeypatch.setenv("SENTRY_DSN", "https://abc123@o1.ingest.sentry.io/1")
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.setattr(sentry_telemetry, "_INITIALIZED", False)

    assert sentry_telemetry.init_sentry(component="cli", force=True) is True
    assert len(init_calls) == 1
    disabled = init_calls[0].get("disabled_integrations", [])
    assert any(type(item).__name__ == "AtexitIntegration" for item in disabled)

    # Real sentry_sdk spans must emit zero DeprecationWarning (no deprecated description= kwarg)
    check_code = r"""
import sys, warnings
sys.path.insert(0, __BASE_DIR__)
import sentry_sdk
from pony_engine import sentry_telemetry

warnings.simplefilter('error', DeprecationWarning)
sentry_sdk.init(dsn='', traces_sample_rate=1.0, auto_enabling_integrations=False)
sentry_telemetry._INITIALIZED = True
with sentry_telemetry.start_sentry_transaction(op='test.tx', name='tx'):
    with sentry_telemetry.start_sentry_span(op='test.span', description='legacy desc', name='span_nm'):
        pass
    with sentry_telemetry.start_sentry_agent_span('dir-orchestrator', conversation_id='c1', description='agent desc'):
        pass
    with sentry_telemetry.start_sentry_tool_span('pony_run_pipeline', agent_name='dir-orchestrator', description='tool desc'):
        pass
print('NO_DEPRECATION_OK')
""".replace("__BASE_DIR__", repr(str(BASE_DIR)))
    res = subprocess.run(
        [sys.executable, "-W", "error::DeprecationWarning", "-c", check_code],
        cwd=str(BASE_DIR),
        text=True,
        capture_output=True,
    )
    assert res.returncode == 0, res.stderr
    assert "NO_DEPRECATION_OK" in res.stdout


def test_cli_exit_uses_single_bounded_flush(monkeypatch):
    from pony_engine import cli

    flush_calls = []
    monkeypatch.setattr(cli, "init_sentry", lambda component="cli": True)
    monkeypatch.setattr(cli, "flush_sentry", lambda timeout=0.5, force=False: flush_calls.append((timeout, force)))
    monkeypatch.setattr(cli, "cmd_validate_bundle", lambda args: None)
    monkeypatch.setattr(sys, "argv", ["cli.py", "validate-bundle", "--file", "dummy.json"])

    cli.main()
    assert flush_calls == [(0.5, False)]

    flush_calls.clear()

    def _boom(_args):
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "cmd_validate_bundle", _boom)
    with pytest.raises(RuntimeError):
        cli.main()
    assert flush_calls == [(0.5, False)]


# ---------------------------------------------------------------------------
# 2. MCP Server Sentry Reload Exclusion, Flush After Tools, & RO DB
# ---------------------------------------------------------------------------


def test_mcp_reload_order_excludes_sentry_and_reasserts_init(monkeypatch):
    import pony_mcp_server
    from pony_engine import sentry_telemetry

    assert "pony_engine.sentry_telemetry" not in pony_mcp_server._ENGINE_RELOAD_ORDER

    init_components = []
    monkeypatch.setattr(
        sentry_telemetry,
        "init_sentry",
        lambda component="mcp_server", force=False: init_components.append(component) or True,
    )
    # Use a fast local no-op module reload list so test does not disturb global module identity
    monkeypatch.setattr(pony_mcp_server, "_ENGINE_RELOAD_ORDER", ())
    assert pony_mcp_server._ensure_fresh_engine_modules(force=True) is True
    assert init_components == ["mcp_server"]


def test_mcp_tools_call_flushes_sentry_on_target_tools_and_exceptions(monkeypatch):
    import pony_mcp_server
    from pony_engine import sentry_telemetry

    flush_calls = []
    captured_exceptions = []

    monkeypatch.setattr(sentry_telemetry, "init_sentry", lambda component="mcp_server": True)
    monkeypatch.setattr(sentry_telemetry, "flush_sentry", lambda timeout=0.5, force=False: flush_calls.append(timeout))
    monkeypatch.setattr(
        sentry_telemetry,
        "capture_sentry_exception",
        lambda exc, component="mcp_server", tags=None: captured_exceptions.append((str(exc), component, tags)),
    )

    def _fake_handle_tool_call(name, args):
        if name == "pony_langfuse_sync_run":
            return {"status": "ok"}
        if name == "pony_query_hypergraph":
            return {"active_instincts": []}
        if name == "pony_validate_bundle":
            raise ValueError("synthetic tool failure")
        return {}

    monkeypatch.setattr(pony_mcp_server, "handle_tool_call", _fake_handle_tool_call)

    rpc_lines = [
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"}),
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "pony_langfuse_sync_run", "arguments": {"run_id": "run_test"}},
            }
        ),
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "pony_query_hypergraph", "arguments": {}},
            }
        ),
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "pony_validate_bundle", "arguments": {"bundle_path": "missing.json"}},
            }
        ),
    ]
    fake_stdin = io.StringIO("\n".join(rpc_lines) + "\n")
    fake_stdout = io.StringIO()
    monkeypatch.setattr(sys, "stdin", fake_stdin)
    monkeypatch.setattr(sys, "stdout", fake_stdout)

    pony_mcp_server.main()

    responses = [json.loads(line) for line in fake_stdout.getvalue().strip().splitlines()]
    assert len(responses) == 4
    assert responses[1]["result"]["isError"] is False
    assert responses[2]["result"]["isError"] is False
    assert responses[3]["result"]["isError"] is True
    assert len(captured_exceptions) == 1
    assert "synthetic tool failure" in captured_exceptions[0][0]
    # 0.35 after every tools/call completion (sync_run, query_hypergraph, uncaught error), 0.5 on EOF
    assert flush_calls == [0.35, 0.35, 0.35, 0.5]


def test_mcp_query_hypergraph_opens_read_only_with_fallback(monkeypatch):
    import pony_mcp_server

    monkeypatch.setattr(pony_mcp_server, "_ensure_fresh_engine_modules", lambda force=False: False)
    calls = []

    class FakeDBWithRO:
        def __init__(self, read_only=False):
            calls.append(read_only)

        def get_active_instincts(self):
            return [{"id": "inst_01"}]

        def list_runs(self, limit=5):
            return []

    monkeypatch.setattr(pony_mcp_server, "PonyHypergraphDB", FakeDBWithRO)
    out = pony_mcp_server.handle_tool_call("pony_query_hypergraph", {})
    assert calls == [True]
    assert out["active_instincts"] == [{"id": "inst_01"}]

    calls.clear()

    class FakeDBNoRO:
        def __init__(self):
            calls.append("no_arg")

        def get_active_instincts(self):
            return []

        def list_runs(self, limit=5):
            return []

    monkeypatch.setattr(pony_mcp_server, "PonyHypergraphDB", FakeDBNoRO)
    pony_mcp_server.handle_tool_call("pony_query_hypergraph", {})
    assert calls == ["no_arg"]


# ---------------------------------------------------------------------------
# 3. Hook Fast Path, RO Session-Start, >11 Starters & Bundle Hygiene Warnings
# ---------------------------------------------------------------------------


def test_hook_fast_paths_stdlib_only_no_pony_engine():
    check_code = r"""
import io, json, sys
sys.path.insert(0, __BASE_DIR__)
sys.path.insert(0, __SCRIPTS_DIR__)
import hook_gate

for payload in (
    {'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'pytest tests/'}}},
    {'toolCall': {'name': 'write_file', 'args': {'Path': r'D:\GOAL\runs\r1\notes.md', 'Content': 'ok'}}},
    {'toolCall': {'name': 'write_file', 'args': {'Path': r'D:\GOAL\runs\r1\not_input_bundle.json', 'Content': '{not json'}}},
    {'toolCall': {'name': 'edit_file', 'args': {'Path': r'D:\GOAL\pony_engine\cli.py', 'Target': 'a', 'Replacement': 'pass'}}},
):
    buf_out = io.StringIO()
    old_stdout = sys.stdout
    sys.stdin = io.StringIO(json.dumps(payload))
    sys.stdout = buf_out
    try:
        hook_gate.handle_pre_tool()
    finally:
        sys.stdout = old_stdout
    decision = json.loads(buf_out.getvalue().strip())
    assert decision['decision'] == 'allow', decision
    pe = [m for m in sys.modules if m == 'pony_engine' or m.startswith('pony_engine.')]
    assert pe == [], f'pony_engine imported on fast path: {pe}'
print('FAST_PATH_OK')
""".replace("__BASE_DIR__", repr(str(BASE_DIR))).replace("__SCRIPTS_DIR__", repr(str(BASE_DIR / "scripts")))
    res = subprocess.run(
        [sys.executable, "-S", "-c", check_code],
        cwd=str(BASE_DIR),
        text=True,
        capture_output=True,
    )
    assert res.returncode == 0, res.stderr
    assert "FAST_PATH_OK" in res.stdout


def test_hook_session_start_opens_sqlite_readonly_without_writes(tmp_path, monkeypatch):
    import hook_gate

    db_path = tmp_path / "ro_check.sqlite"
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "CREATE TABLE instincts (id TEXT PRIMARY KEY, pattern_key TEXT, rule_text TEXT, confidence REAL, active INTEGER)"
    )
    conn.execute("CREATE TABLE runs (run_id TEXT PRIMARY KEY)")
    conn.execute("CREATE TABLE nodes (node_id TEXT PRIMARY KEY)")
    conn.execute("CREATE TABLE causal_edges (edge_id TEXT PRIMARY KEY)")
    conn.execute("INSERT INTO instincts VALUES ('i1', 'inst_06', 'split shots/sot', 0.91, 1)")
    conn.execute("INSERT INTO runs VALUES ('run_demo_01')")
    conn.execute("INSERT INTO nodes VALUES ('N1')")
    conn.execute("INSERT INTO causal_edges VALUES ('E1')")
    conn.commit()
    conn.close()

    before_sha = hashlib.sha256(db_path.read_bytes()).hexdigest()
    before_mtime = db_path.stat().st_mtime_ns

    monkeypatch.setenv("PONY_DB_PATH", str(db_path))
    summary = hook_gate.get_instincts_summary()
    assert "Corridas: 1" in summary
    assert "Grafo: 1 nodos, 1 aristas causales" in summary
    assert "[inst_06 (0.91)]: split shots/sot" in summary

    after_sha = hashlib.sha256(db_path.read_bytes()).hexdigest()
    after_mtime = db_path.stat().st_mtime_ns
    assert before_sha == after_sha
    assert before_mtime == after_mtime


def test_validate_rejects_gt11_confirmed_starters_list_and_dict():
    import hook_gate
    import pony_mcp_server

    # Case A: 12 confirmed starters in list (home) -> REJECTED by both hook and MCP validator
    bundle_list = _minimal_valid_bundle()
    bundle_list["home_params"]["player_profiles"] = [
        {
            "player": f"HomePlayer_{i}",
            "role": "CM" if i > 0 else "ST",
            "share": 0.05,
            "starter_confirmed": True,
            "penalty_taker": i == 0,
        }
        for i in range(12)
    ]
    ok_hook, msg_hook = hook_gate._validate_input_bundle_content(json.dumps(bundle_list))
    res_mcp = pony_mcp_server.validate_bundle_dict(bundle_list)
    assert ok_hook is False
    assert "12" in msg_hook
    assert res_mcp["valid"] is False
    assert any("12" in e and "starter_confirmed=True" in e for e in res_mcp["errors"])

    # Case B: 12 confirmed starters in dict (away) -> REJECTED by both
    bundle_dict = _minimal_valid_bundle()
    bundle_dict["away_params"]["player_profiles"] = {
        f"AwayPlayer_{i}": {
            "role": "CM" if i > 0 else "ST",
            "share": 0.05,
            "starter_confirmed": True,
            "penalty_taker": i == 0,
        }
        for i in range(12)
    }
    ok_hook_b, msg_hook_b = hook_gate._validate_input_bundle_content(json.dumps(bundle_dict))
    res_mcp_b = pony_mcp_server.validate_bundle_dict(bundle_dict)
    assert ok_hook_b is False
    assert "12" in msg_hook_b
    assert res_mcp_b["valid"] is False
    assert any("12" in e and "away_params" in e for e in res_mcp_b["errors"])

    # Case C: 11 confirmed starters + 2 bench (starter_confirmed=False) -> ACCEPTED
    bundle_11 = _minimal_valid_bundle()
    bundle_11["home_params"]["player_profiles"] = [
        {
            "player": f"HomeStarter_{i}",
            "role": "CM" if i > 0 else "ST",
            "share": 0.05,
            "starter_confirmed": True,
            "penalty_taker": i == 0,
        }
        for i in range(11)
    ] + [
        {"player": "HomeBench_1", "role": "ST", "share": 0.04, "starter_confirmed": False},
        {"player": "HomeBench_2", "role": "LW", "share": 0.04, "starter_confirmed": False},
    ]
    ok_11, _ = hook_gate._validate_input_bundle_content(json.dumps(bundle_11))
    res_11 = pony_mcp_server.validate_bundle_dict(bundle_11)
    assert ok_11 is True
    assert res_11["valid"] is True


def test_validate_emits_hygiene_warnings_non_blocking():
    import hook_gate
    import pony_mcp_server

    bundle = _minimal_valid_bundle()
    bundle["nodes"].append(
        {
            "node_id": "N_INF_SPECULATIVE",
            "node_type": "TACTICAL_PATTERN",
            "label": "Inferred transition assumption",
            "epistemic_tag": "INFERRED",
            "weight": 0.65,
        }
    )
    bundle["causal_edges"].append(
        {
            "source": "N_INF_SPECULATIVE",
            "target": "mkt_07_corners_over_8_5",
            "mechanism": "enabled",
            "weight": 0.70,
            "epistemic_tag": "EXTRACTED",
        }
    )
    bundle["offers"].append(
        {
            "category_id": "05",
            "market_title": "Goles Over 2.5",
            "selection_key": "mkt_05_goals_over_2_5",
            "target": "total",
            "direction": "over",
            "line": 2.5,
            "odds_decimal": 1.92,
            "provider": "Stake",
            "offer_status": "AVAILABLE",
        }
    )
    # NOT_OFFERED_VERIFIED provider must NOT trigger provider warning
    bundle["offers"].append(
        {
            "category_id": "38",
            "market_title": "Pases Local",
            "selection_key": "mkt_38_passes_home_over_450_5",
            "target": "home",
            "direction": "over",
            "line": 450.5,
            "odds_decimal": 1.85,
            "provider": "Coolbet",
            "offer_status": "NOT_OFFERED_VERIFIED",
        }
    )

    ok_hook, hook_msg = hook_gate._validate_input_bundle_content(json.dumps(bundle))
    assert ok_hook is True
    assert "N_INF_SPECULATIVE->mkt_07_corners_over_8_5" in hook_msg
    assert "Stake" in hook_msg
    assert "Coolbet" not in hook_msg

    res_mcp = pony_mcp_server.validate_bundle_dict(bundle)
    assert res_mcp["valid"] is True
    joined_warns = "\n".join(res_mcp["warnings"])
    assert "N_INF_SPECULATIVE->mkt_07_corners_over_8_5" in joined_warns
    assert "Stake" in joined_warns
    assert "Coolbet" not in joined_warns


# ---------------------------------------------------------------------------
# 4. Langfuse Concurrent Metrics, Cache Context, Measured Timings, Cat 25 & Eval Stage
# ---------------------------------------------------------------------------


def test_langfuse_query_metrics_concurrent_get_and_v2(monkeypatch):
    from pony_engine import langfuse_bridge

    monkeypatch.setenv("PONY_FORCE_LANGFUSE_TEST", "1")
    monkeypatch.setenv("LANGFUSE_HOST", "https://mock-langfuse.example")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-mock-concurrent")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-mock-concurrent")

    seen_paths = []

    def fake_http_request(method, path, payload=None, extra_headers=None):
        assert method == "GET"
        seen_paths.append(path)
        time.sleep(0.08)
        if "/v2/metrics" in path:
            if "observations" in path:
                return 200, {"data": [{"count_count": 42}]}
            return 200, {"data": [{"name": "brier_score_run", "avg_value": 0.14}]}
        if "/v2/datasets/" in path:
            return 200, {"name": "pony-ultra-golden-fixtures", "id": "ds_1"}
        return 200, {"data": [{"id": "x1", "name": "demo"}]}

    monkeypatch.setattr(langfuse_bridge, "_http_request", fake_http_request)

    t0 = time.perf_counter()
    v2_res = langfuse_bridge.query_langfuse_metrics_v2(from_days=7)
    v2_elapsed = time.perf_counter() - t0
    assert v2_res["observations_http_status"] == 200
    assert v2_res["total_observations_window"] == 42
    assert v2_elapsed < 0.35, f"Expected concurrent 3x GETs <0.35s, got {v2_elapsed:.3f}s"

    seen_paths.clear()
    t1 = time.perf_counter()
    all_res = langfuse_bridge.query_langfuse_metrics(limit=10)
    all_elapsed = time.perf_counter() - t1
    assert len(seen_paths) == 10
    assert all_res["observations_v2_http_status"] == 200
    assert all_res["metrics_v2_http_status"] == 200
    # Sequential 10 * 0.08s would be >= 0.80s; concurrent runs cleanly under 0.45s
    assert all_elapsed < 0.45, f"Expected concurrent 10x GETs <0.45s, got {all_elapsed:.3f}s"


def test_langfuse_score_config_cache_isolated_per_host_public_key(monkeypatch):
    from pony_engine import langfuse_bridge

    monkeypatch.setenv("PONY_FORCE_LANGFUSE_TEST", "1")
    monkeypatch.setattr(langfuse_bridge, "_SCORE_CONFIG_CACHE_BY_CONTEXT", {})
    monkeypatch.setattr(langfuse_bridge, "_SCORE_CONFIG_ACTIVE_CONTEXT", None)
    monkeypatch.setattr(langfuse_bridge, "_SCORE_CONFIG_CACHE", {})

    fetch_log = []

    def fake_http(method, path, payload=None, extra_headers=None):
        cfg = langfuse_bridge.get_langfuse_config()
        host = cfg["host"]
        if method == "GET" and path.startswith("/api/public/score-configs"):
            fetch_log.append((host, cfg["public_key"]))
            return 200, {
                "data": [
                    {
                        "name": sc_name,
                        "dataType": sc_spec["dataType"],
                        "id": f"cfg_{host}_{sc_name}",
                    }
                    for sc_name, sc_spec in langfuse_bridge.PONY_SCORE_CONFIGS.items()
                ]
            }
        return 200, {}

    monkeypatch.setattr(langfuse_bridge, "_http_request", fake_http)

    # Context A
    monkeypatch.delenv("LANGFUSE_BASE_URL", raising=False)
    monkeypatch.setenv("LANGFUSE_BASE_URL", "https://host-a.example")
    monkeypatch.setenv("LANGFUSE_HOST", "https://host-a.example")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-mock-a")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-mock-a")
    res_a = langfuse_bridge.ensure_score_configs()
    assert res_a["configs"]["pick_prob_model"] == "cfg_https://host-a.example_pick_prob_model"
    assert langfuse_bridge._SCORE_CONFIG_CACHE["pick_prob_model"] == res_a["configs"]["pick_prob_model"]

    # Switch to Context B -> must NOT reuse Context A IDs
    monkeypatch.setenv("LANGFUSE_BASE_URL", "https://host-b.example")
    monkeypatch.setenv("LANGFUSE_HOST", "https://host-b.example")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-mock-b")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-mock-b")
    res_b = langfuse_bridge.ensure_score_configs()
    assert res_b["configs"]["pick_prob_model"] == "cfg_https://host-b.example_pick_prob_model"
    assert langfuse_bridge._SCORE_CONFIG_CACHE["pick_prob_model"] == res_b["configs"]["pick_prob_model"]

    # Switch back to Context A -> served from per-context cache without extra GET
    n_before = len(fetch_log)
    monkeypatch.setenv("LANGFUSE_BASE_URL", "https://host-a.example")
    monkeypatch.setenv("LANGFUSE_HOST", "https://host-a.example")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-mock-a")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-mock-a")
    res_a2 = langfuse_bridge.ensure_score_configs()
    assert res_a2["status"] == "CACHED"
    assert res_a2["configs"]["pick_prob_model"] == "cfg_https://host-a.example_pick_prob_model"
    assert len(fetch_log) == n_before


def test_langfuse_otlp_uses_measured_timings_with_deterministic_fallback():
    from pony_engine import langfuse_bridge

    master_base = {
        "run_id": "run_otlp_timing_test",
        "fixture_id": "fix_otlp_test",
        "n_sims": 5000,
        "shrunk_lambda_home": 1.5,
        "shrunk_lambda_away": 1.1,
        "dixon_coles_rho": -0.07,
        "invariants_ok": True,
        "temporal_core": {
            "as_of_utc": "2026-11-16T18:00:00Z",
            "temporal_regime": "MATCHDAY_24H",
            "horizon_hours": 12.0,
            "recommended_xi_uncertainty_floor": 0.065,
        },
        "graph_param_modulations": {"applied_count": 1, "modulations": ["m1"]},
        "coverage_certificate": {
            "total_elegibles": 10,
            "evaluadas_universalmente": 40,
            "pareto_optimal_count": 4,
            "bradley_terry_consistency_ratio": 0.01,
            "coverage_verified": True,
        },
        "selected_picks": [
            {
                "pick_rank": 1,
                "category_id": "25",
                "selection_key": "mkt_25_gk_saves_over_2_5",
                "market_title": "Atajadas Over 2.5",
                "probability": 0.72,
                "ci_95_low": 0.68,
                "ci_95_high": 0.76,
                "expected_stat": 3.4,
                "bradley_terry_rating": 0.42,
                "tactical_support_score": 0.79,
                "stress_test_survival": 0.85,
                "frustration_penalty": 0.0,
                "graph_orphan": False,
                "starter_confirmed": False,
                "dnp_rule_verified": True,
                "uncertainty_bands": {"sample_n": 10},
            }
        ],
        "dependency_matrix": [],
        "portfolio_metrics": {"top3_joint_hit_prob": 0.40},
        "receipt_sha256": "abc123",
    }

    # 1. Deterministic fallback when pipeline_timings_ms absent
    b_det = langfuse_bridge.build_run_ingestion_batch(dict(master_base), bundle=_minimal_valid_bundle())
    det_spans = b_det["otlp_payload"]["resourceSpans"][0]["scopeSpans"][0]["spans"]
    root_span_det = next(s for s in det_spans if s["name"].startswith("PONY-ULTRA "))
    det_dur_ns = int(root_span_det["endTimeUnixNano"]) - int(root_span_det["startTimeUnixNano"])
    assert det_dur_ns == 1450 * 1_000_000

    # Check Cat 25 dnp_rule_verified & Phase 6B automated_pre_grill metadata + numeric score
    p6b_span = next(s for s in det_spans if s["name"].startswith("Phase 6B"))
    p6b_attrs = {a["key"]: a["value"].get("stringValue") for a in p6b_span["attributes"]}
    assert p6b_attrs.get("langfuse.observation.metadata.evaluation_stage") == "automated_pre_grill"
    verdict_evt = next(ev["body"] for ev in b_det["batch"] if ev["body"]["name"] == "red_judge_verdict_score")
    assert verdict_evt["value"] == 1.0
    assert isinstance(verdict_evt["value"], float)

    # 2. Perf counter measured timings when pipeline_timings_ms provided
    master_meas = dict(master_base)
    master_meas["pipeline_timings_ms"] = {
        "phase0_temporal_ms": 2.5,
        "phase4b_graphify_ms": 18.0,
        "phase5a_params_ms": 4.0,
        "phase5b_simulate_ms": 310.0,
        "phase5c_inventory_ms": 15.0,
        "phase6a_selector_ms": 42.0,
        "sqlite_persist_ms": 12.0,
        "total_cpu_ms": 425.0,
    }
    b_meas = langfuse_bridge.build_run_ingestion_batch(master_meas, bundle=_minimal_valid_bundle())
    meas_spans = b_meas["otlp_payload"]["resourceSpans"][0]["scopeSpans"][0]["spans"]
    root_meas = next(s for s in meas_spans if s["name"].startswith("PONY-ULTRA "))
    root_attrs = {a["key"]: a["value"].get("stringValue") for a in root_meas["attributes"]}
    assert "perf_counter" in root_attrs.get("langfuse.observation.metadata.timing_source", "")
    p5b_meas = next(s for s in meas_spans if s["name"].startswith("Phase 5B"))
    sim_dur_ms = (int(p5b_meas["endTimeUnixNano"]) - int(p5b_meas["startTimeUnixNano"])) / 1_000_000.0
    assert sim_dur_ms == pytest.approx(310.0, abs=0.05)


# ---------------------------------------------------------------------------
# 5. CLI Read-Only Query, Backfill, Workspace Graph Preservation, Pick Rank, RTK Digest
# ---------------------------------------------------------------------------


def test_cli_query_graph_opens_read_only_with_fallback(monkeypatch, capsys):
    from pony_engine import cli

    calls = []

    class FakeDBRO:
        def __init__(self, read_only=False):
            calls.append(("ro_arg", read_only))

        def get_active_instincts(self):
            return []

        def list_runs(self, limit=5):
            return []

    monkeypatch.setattr(cli, "PonyHypergraphDB", FakeDBRO)
    ns = argparse.Namespace(fixture_id=None, run_id=None, node_id=None, top_k=5)
    cli.cmd_query_graph(ns)
    assert calls == [("ro_arg", True)]
    assert "active_instincts" in capsys.readouterr().out

    calls.clear()

    class FakeDBLegacy:
        def __init__(self):
            calls.append("no_ro_arg")

        def get_active_instincts(self):
            return []

        def list_runs(self, limit=5):
            return []

    monkeypatch.setattr(cli, "PonyHypergraphDB", FakeDBLegacy)
    cli.cmd_query_graph(ns)
    assert calls == ["no_ro_arg"]


def test_cli_run_pipeline_backfill_graph_preserve_timings_and_pick_rank(tmp_path, monkeypatch, capsys):
    from pony_engine import cli, hypergraph_db

    tmp_db = tmp_path / "cli_isolated.sqlite"
    monkeypatch.setenv("PONY_DB_PATH", str(tmp_db))
    monkeypatch.setattr(hypergraph_db, "DEFAULT_DB_PATH", tmp_db)

    # Create isolated BASE_DIR inside tmp_path with sentinel workspace graphify-out/graph.json
    ws_graph_dir = tmp_path / "graphify-out"
    ws_graph_dir.mkdir(parents=True, exist_ok=True)
    sentinel_graph_bytes = b'{"sentinel": "DO_NOT_OVERWRITE_BY_DEFAULT"}\n'
    (ws_graph_dir / "graph.json").write_bytes(sentinel_graph_bytes)

    monkeypatch.setattr(cli, "BASE_DIR", tmp_path)

    db = hypergraph_db.PonyHypergraphDB(tmp_db)
    info = db.init_fixture_and_run(
        home_team="Real Sociedad",
        away_team="Osasuna",
        competition="PENDING_VERIFICATION",
        season="2026/27",
        kickoff_utc=None,
        seed=42,
    )
    run_id = info["run_id"]
    fixture_id = info["fixture_id"]

    run_dir = tmp_path / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    # Put venue in 0_fixture.json, omit venue/referee at top-level of bundle so referee backfills from node!
    info["venue"] = "Reale Arena"
    (run_dir / "0_fixture.json").write_text(json.dumps(info, indent=2), encoding="utf-8")

    bundle = _minimal_valid_bundle(fixture_id=fixture_id, run_id=run_id)
    bundle["n_sims"] = 300
    bundle["not_offered_verified_categories"] = ["38", "39"]
    bundle_path = run_dir / "input_bundle.json"
    bundle_path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")

    seen_missing_cats = []
    orig_gen_bench = cli.generate_canonical_benchmark_offers

    def _spy_gen_bench(records, missing_cat_ids, existing_offers=None):
        seen_missing_cats.append(list(missing_cat_ids))
        return orig_gen_bench(records, missing_cat_ids, existing_offers=existing_offers)

    monkeypatch.setattr(cli, "generate_canonical_benchmark_offers", _spy_gen_bench)

    ns_default = argparse.Namespace(
        run_id=run_id,
        input_bundle=str(bundle_path),
        full_json=False,
        no_langfuse=True,
        update_workspace_graph=False,
    )
    cli.cmd_run_pipeline(ns_default)
    _ = capsys.readouterr()

    # 1. Tracked workspace graphify-out/graph.json NOT overwritten by default
    assert (ws_graph_dir / "graph.json").read_bytes() == sentinel_graph_bytes
    assert (run_dir / "graphify-out" / "graph.json").exists()
    assert (tmp_path / "runs" / "latest_match_graph.json").exists()

    # 2. Venue & referee backfilled in SQLite fixtures table
    with db._connect() as conn:
        row = conn.execute("SELECT venue, referee FROM fixtures WHERE fixture_id = ?", (fixture_id,)).fetchone()
    assert row is not None
    assert row["venue"] == "Reale Arena"
    assert "Jesus Gil Manzano" in (row["referee"] or "")

    # 3. Synthetic benchmarks skipped for not_offered_set categories ('38', '39')
    assert seen_missing_cats and "38" not in seen_missing_cats[0] and "39" not in seen_missing_cats[0]
    inv_data = json.loads((run_dir / "1_market_inventory_40.json").read_text(encoding="utf-8"))
    inv_by_cid = {str(r["category_id"]).zfill(2): r for r in inv_data}
    for cid_skip in ("38", "39"):
        assert inv_by_cid[cid_skip]["offer_status"] == "NOT_OFFERED_VERIFIED"
        assert inv_by_cid[cid_skip]["lines_count"] == 0

    # 4. pick_rank written on eligible rows (1/2/3 for selected, None for unselected)
    cand_data = json.loads((run_dir / "5_candidates_evaluated.json").read_text(encoding="utf-8"))
    eligible_rows = cand_data["eligible"]
    assert eligible_rows
    assert not any(str(r.get("category_id")).zfill(2) in ("38", "39") for r in eligible_rows)
    ranks_found = {r["pick_rank"] for r in eligible_rows if r.get("pick_rank") is not None}
    assert ranks_found.issubset({1, 2, 3}) and len(ranks_found) >= 1
    assert any(r["pick_rank"] is None for r in eligible_rows)

    # 5. pipeline_timings_ms recorded, and replay preserves identical receipt_sha256
    receipt_1 = json.loads((run_dir / "7_master_receipt.json").read_text(encoding="utf-8"))
    assert "pipeline_timings_ms" in receipt_1
    assert receipt_1["pipeline_timings_ms"]["total_cpu_ms"] > 0

    # Run again with update_workspace_graph=True -> updates ws_graph_dir/graph.json AND preserves receipt_sha256
    ns_upd = argparse.Namespace(
        run_id=run_id,
        input_bundle=str(bundle_path),
        full_json=False,
        no_langfuse=True,
        update_workspace_graph=True,
    )
    cli.cmd_run_pipeline(ns_upd)
    _ = capsys.readouterr()
    assert (ws_graph_dir / "graph.json").read_bytes() != sentinel_graph_bytes
    receipt_2 = json.loads((run_dir / "7_master_receipt.json").read_text(encoding="utf-8"))
    assert receipt_2["receipt_sha256"] == receipt_1["receipt_sha256"]


def test_cli_format_rtk_compact_digest_shows_all_modulations():
    from pony_engine import cli

    mods = [f"mod_{i}_param_shift" for i in range(1, 8)]
    master = {
        "run_id": "run_digest_test",
        "fixture_id": "fix_digest_test",
        "n_sims": 5000,
        "invariants_ok": True,
        "shrunk_lambda_home": 1.45,
        "shrunk_lambda_away": 1.12,
        "dixon_coles_rho": -0.07,
        "temporal_core": {"temporal_regime": "MATCHDAY_24H", "recommended_xi_uncertainty_floor": 0.065},
        "graph_param_modulations": {"applied_count": len(mods), "modulations": mods},
        "coverage_certificate": {
            "total_elegibles": 12,
            "evaluadas_universalmente": 40,
            "pareto_optimal_count": 5,
            "potenciales_top3": 6,
            "pairwise_comparisons_count": 15,
            "bradley_terry_consistency_ratio": 0.012,
            "no_resueltas": 0,
            "coverage_verified": True,
        },
        "receipt_sha256": "deadbeef" * 8,
        "god_nodes": [],
        "sheaf_contradictions": [],
        "pareto_frontier_top8": [],
        "selection_status": "COMPLETE_TOP_3",
        "selected_picks": [],
        "dependency_matrix": [],
        "portfolio_metrics": {},
    }
    digest = cli.format_rtk_compact_digest(master)
    for m in mods:
        assert m in digest, f"Expected all modulations without [:4] slice, missing {m}"


# ---------------------------------------------------------------------------
# 6. AUDIT-02..06: Destructive Command Guard, Cat 17/24 Empty Profiles,
#    Hook Credentials/MCP Config, Exact Basename/Fail-Closed, Lazy CLI & SCRIPTS
# ---------------------------------------------------------------------------


def test_hook_destructive_command_blocking_and_readonly_allowlist(monkeypatch, capsys):
    import hook_gate

    def _run_hook(cmd_line: str) -> dict:
        payload = {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd_line}}}
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
        hook_gate.handle_pre_tool()
        return json.loads(capsys.readouterr().out.strip())

    blocked_cmds = [
        r'Remove-Item -Force -Recurse "D:/GOAL/memory/pony_hypergraph.sqlite"',
        r"ri -Path D:\GOAL\memory -Recurse -Force",
        r'Clear-Content "d:/goal/memory/pony_hypergraph.sqlite"',
        r"clc memory\pony_hypergraph.sqlite",
        r"del /q /s /f c:/",
        r'del "D:\GOAL\memory\*" /F /Q',
        r'rd /s /q "D:/GOAL/memory"',
        r"rmdir /q /s C:\\",
        r"format d: /q",
        r"rm -fr /",
        r"rm -r -f /*",
        r'powershell -NoProfile -Command "Remove-Item -Recurse -Force D:\GOAL\memory"',
        r'cmd /c "del /s /q C:/"',
        r"echo ok && Remove-Item C:\ -Recurse",
    ]
    for cmd in blocked_cmds:
        res = _run_hook(cmd)
        assert res["decision"] == "deny", f"Expected deny for: {cmd} -> {res}"

    allowed_cmds = [
        r'rg -n "Remove-Item" scripts/',
        r'git grep "del /f /s /q"',
        r'echo "rm -rf / and format c:"',
        r'rg "a && rm -rf /" D:\GOAL\scripts\hook_gate.py',
        r"Remove-Item D:\GOAL\runs\scratch_tmp.txt -Force",
        r"pytest tests/test_v36_infra_tel_fixes.py",
    ]
    for cmd in allowed_cmds:
        res = _run_hook(cmd)
        assert res["decision"] == "allow", f"Expected allow for: {cmd} -> {res}"


def test_hook_rejects_empty_player_profiles_for_available_cat_17_24_and_skips_not_offered():
    import hook_gate

    for cid in ("17", "24"):
        bundle_empty = _minimal_valid_bundle()
        bundle_empty["home_params"]["player_profiles"] = []
        bundle_empty["away_params"]["player_profiles"] = []
        bundle_empty["offers"].append(
            {
                "category_id": cid,
                "market_title": "Player Shots",
                "selection_key": f"mkt_{cid}_ghost_over_1_5",
                "target": "player",
                "player_name": "Some Striker",
                "direction": "over",
                "line": 1.5,
                "odds_decimal": 1.85,
                "offer_status": "AVAILABLE",
            }
        )
        ok_bad, msg_bad = hook_gate._validate_input_bundle_content(json.dumps(bundle_empty))
        assert ok_bad is False
        assert "player_profiles" in msg_bad

        # NOT_OFFERED_VERIFIED placeholder with empty player_profiles must be skipped
        bundle_not_offered = _minimal_valid_bundle()
        bundle_not_offered["home_params"]["player_profiles"] = []
        bundle_not_offered["away_params"]["player_profiles"] = []
        bundle_not_offered["offers"].append(
            {
                "category_id": cid,
                "market_title": "Player Shots Not Offered",
                "selection_key": f"mkt_{cid}_not_offered",
                "target": "match",
                "offer_status": "NOT_OFFERED_VERIFIED",
            }
        )
        ok_skip, msg_skip = hook_gate._validate_input_bundle_content(json.dumps(bundle_not_offered))
        assert ok_skip is True, msg_skip


def test_hook_edit_file_exact_basename_and_fail_closed_on_read_error(tmp_path, monkeypatch, capsys):
    import hook_gate

    # Non-input_bundle.json ending in input_bundle.json should NOT be validated as input_bundle.json
    not_bundle = tmp_path / "not_input_bundle.json"
    not_bundle.write_text("{not_valid_json", encoding="utf-8")
    payload_other = {
        "toolCall": {
            "name": "edit_file",
            "args": {"Path": str(not_bundle), "Target": "{not", "Replacement": "{still_not"},
        }
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload_other)))
    hook_gate.handle_pre_tool()
    assert json.loads(capsys.readouterr().out.strip())["decision"] == "allow"

    # Existing input_bundle.json whose read_text fails MUST fail closed
    real_bundle = tmp_path / "input_bundle.json"
    real_bundle.write_text("{}", encoding="utf-8")
    orig_read_text = Path.read_text

    def _boom_read(self, *args, **kwargs):
        if self.name == "input_bundle.json":
            raise OSError("disk read failure")
        return orig_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", _boom_read)
    payload_bundle = {
        "toolCall": {
            "name": "edit_file",
            "args": {"Path": str(real_bundle), "Target": "{}", "Replacement": '{"a": 1}'},
        }
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload_bundle)))
    hook_gate.handle_pre_tool()
    res = json.loads(capsys.readouterr().out.strip())
    assert res["decision"] == "deny"
    assert "edit_file" in res["reason"]


def test_hook_session_start_instincts_ordering_credentials_and_mcp_config(tmp_path, monkeypatch):
    import hook_gate

    db_path = tmp_path / "instincts_order.sqlite"
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "CREATE TABLE instincts (id TEXT PRIMARY KEY, pattern_key TEXT, rule_text TEXT, confidence REAL, active INTEGER)"
    )
    conn.execute("CREATE TABLE runs (run_id TEXT PRIMARY KEY)")
    conn.execute("CREATE TABLE nodes (node_id TEXT PRIMARY KEY)")
    conn.execute("CREATE TABLE causal_edges (edge_id TEXT PRIMARY KEY)")
    # Insert 13 active instincts with tied confidences to test ORDER BY confidence DESC, pattern_key ASC LIMIT 12
    for i in range(13):
        pkey = f"inst_{12 - i:02d}"
        conn.execute("INSERT INTO instincts VALUES (?, ?, ?, ?, 1)", (f"id_{i}", pkey, f"rule {pkey}", 0.90))
    conn.commit()
    conn.close()

    monkeypatch.setattr(hook_gate, "BASE_DIR", tmp_path)
    monkeypatch.setenv("PONY_DB_PATH", str(db_path))
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)

    # Empty .env keys -> Langfuse=LOCAL; no mcp_config.json -> MCP=OFF (unless user home fallback exists)
    (tmp_path / ".env").write_text("LANGFUSE_PUBLIC_KEY=\nLANGFUSE_SECRET_KEY=\n", encoding="utf-8")
    (tmp_path / "mcp_config.json").write_text(
        json.dumps({"mcpServers": {"srv-alpha": {}, "srv-beta": {}}}),
        encoding="utf-8",
    )
    summary_local = hook_gate.get_instincts_summary()
    assert "Langfuse=LOCAL" in summary_local
    assert "MCP=srv-alpha+srv-beta" in summary_local
    # inst_00..inst_11 included (12 items), inst_12 excluded
    assert "[inst_00 (0.90)]" in summary_local
    assert "[inst_11 (0.90)]" in summary_local
    assert "[inst_12 (0.90)]" not in summary_local

    # Non-empty .env keys -> Langfuse=PRO-CLOUD
    (tmp_path / ".env").write_text(
        "LANGFUSE_PUBLIC_KEY=pk-lf-real\nLANGFUSE_SECRET_KEY=sk-lf-real\n",
        encoding="utf-8",
    )
    summary_cloud = hook_gate.get_instincts_summary()
    assert "Langfuse=PRO-CLOUD" in summary_cloud


def test_cli_lightweight_commands_avoid_numpy_digest_scripts_and_experiment_defaults(tmp_path, monkeypatch):
    from pony_engine import __version__, cli
    import pony_mcp_server

    # 1. Subprocess check: query-graph, validate-bundle, init-run do NOT import numpy
    tmp_db = tmp_path / "lazy_cli.sqlite"
    bundle_path = tmp_path / "b.json"
    bundle_path.write_text(json.dumps(_minimal_valid_bundle()), encoding="utf-8")

    check_code = f"""
import argparse, os, sys
from pathlib import Path
sys.path.insert(0, {repr(str(BASE_DIR))})
os.environ['PONY_DB_PATH'] = r'{tmp_db}'
from pony_engine import cli, hypergraph_db
cli.BASE_DIR = Path(r'{tmp_path}')
hypergraph_db.DEFAULT_DB_PATH = Path(r'{tmp_db}')
assert 'numpy' not in sys.modules, f'numpy imported at cli module load: {{sys.modules.get("numpy")}}'
assert 'pony_engine.simulator_ft90' not in sys.modules
assert 'pony_engine.selector_k' not in sys.modules
assert 'pony_engine.instinct_dream' not in sys.modules
assert 'pony_engine.langfuse_bridge' not in sys.modules
cli.cmd_init_run(argparse.Namespace(home='TeamA', away='TeamB', competition='L1', season='2026', kickoff=None, as_of=None, seed=1))
cli.cmd_query_graph(argparse.Namespace(fixture_id=None, run_id=None, node_id=None, top_k=5))
assert 'numpy' not in sys.modules, f'numpy unexpectedly imported on init-run/query-graph: {{sys.modules.get("numpy")}}'
cli.cmd_validate_bundle(argparse.Namespace(file=r'{bundle_path}'))
print('LAZY_CLI_NO_NUMPY_OK')
"""
    res = subprocess.run(
        [sys.executable, "-c", check_code],
        cwd=str(BASE_DIR),
        text=True,
        capture_output=True,
    )
    assert res.returncode == 0, res.stderr
    assert "LAZY_CLI_NO_NUMPY_OK" in res.stdout

    # 2. format_rtk_compact_digest emits compact SCRIPTS: line and stays <= 40 lines
    master = {
        "run_id": "run_scripts_digest",
        "fixture_id": "fix_scripts_digest",
        "n_sims": 5000,
        "invariants_ok": True,
        "shrunk_lambda_home": 1.6,
        "shrunk_lambda_away": 1.1,
        "dixon_coles_rho": -0.07,
        "temporal_core": {"temporal_regime": "MATCHDAY_24H", "recommended_xi_uncertainty_floor": 0.065},
        "graph_param_modulations": {"applied_count": 0, "modulations": []},
        "script_distribution": {"HOME_DOMINANCE": 0.45, "BALANCED": 0.35, "UPSET_COUNTER": 0.20},
        "coverage_certificate": {
            "total_elegibles": 10,
            "evaluadas_universalmente": 40,
            "pareto_optimal_count": 4,
            "potenciales_top3": 5,
            "pairwise_comparisons_count": 10,
            "bradley_terry_consistency_ratio": 0.01,
            "no_resueltas": 0,
            "coverage_verified": True,
        },
        "receipt_sha256": "deadbeef" * 8,
        "god_nodes": [],
        "sheaf_contradictions": [],
        "pareto_frontier_top8": [],
        "selection_status": "COMPLETE_TOP_3",
        "selected_picks": [],
        "dependency_matrix": [],
        "portfolio_metrics": {},
    }
    digest = cli.format_rtk_compact_digest(master)
    digest_lines = digest.splitlines()
    assert len(digest_lines) <= 40
    script_lines = [ln for ln in digest_lines if ln.startswith("SCRIPTS: ")]
    assert len(script_lines) == 1
    assert "HOME_DOMINANCE=45.0%" in script_lines[0]

    # 3. Experiment name fallback aligned across cli and MCP server
    seen_exp_names = []
    from pony_engine import langfuse_bridge

    monkeypatch.setattr(
        langfuse_bridge,
        "run_langfuse_dataset_experiment",
        lambda dataset_name, experiment_name: seen_exp_names.append(experiment_name) or {"status": "OK"},
    )
    monkeypatch.setattr(pony_mcp_server, "run_langfuse_dataset_experiment", langfuse_bridge.run_langfuse_dataset_experiment)
    monkeypatch.setattr(pony_mcp_server, "_ensure_fresh_engine_modules", lambda force=False: False)

    cli.cmd_langfuse_experiment(argparse.Namespace(dataset="pony-ultra-golden-fixtures"))
    pony_mcp_server.handle_tool_call("pony_langfuse_run_experiment", {})
    expected_exp = f"v{__version__}-otel-v4-verified"
    assert seen_exp_names == [expected_exp, expected_exp]


def test_v36_selector_traps_gk_asymmetry_3family_diversity_and_langfuse_filter(monkeypatch):
    from pony_engine import cli, langfuse_bridge
    from pony_engine.selector_k import (
        evaluate_universal_eligibility,
        generate_comparisons_and_select_top3,
    )

    # 1. Traps + Cat 25 GK dominant vs besieged asymmetry + 3-family canonical diversity
    import random as _rand

    def _mk_offer(sk: str, cid: str, tgt: str, direc: str, fam: str, prob: float, ci: float, stride_idx: int, r_eff=None, r_tilt=None, r_sot=None):
        offer = {
            "selection_key": sk,
            "category_id": cid,
            "market_title": sk,
            "target": tgt,
            "direction": direc,
            "line": 1.5 if direc in ("OVER", "UNDER") else None,
            "authentic_offer": True,
            "dnp_rule_verified": True,
            "odds_decimal": 1.85,
        }
        # Independent Bernoulli bitvectors so distinct families exhibit near-zero correlation (phi ~ 0)
        n_trials = 1000
        rng_i = _rand.Random(1000 + stride_idx * 1009)
        hv = [1 if rng_i.random() < prob else 0 for _ in range(n_trials)]
        mask = 0
        for idx, b in enumerate(hv):
            if b:
                mask |= 1 << idx
        sim = {
            "selection_key": sk,
            "category_id": cid,
            "direction": direc.lower(),
            "line": offer["line"],
            "target": tgt,
            "status": "OK",
            "probability": prob,
            "ci_95_low": ci,
            "ci_95_high": min(0.99, prob + 0.05),
            "tail_safety": 0.78,
            "computed_stress_survival": round(prob * 0.90, 4),
            "expected_stat": 2.0,
            "std_stat": 1.5,
            "starter_confirmed": True,
            "rival_effective_shots": r_eff,
            "rival_field_tilt": r_tilt,
            "rival_expected_sot": r_sot,
            "hit_vector": hv,
            "hit_mask": mask,
            "half_win_mask": 0,
        }
        return offer, sim

    offers = []
    sim_map = {}
    items = [
        _mk_offer("mkt_07_total_over_9_5", "07", "total", "OVER", "corners", 0.76, 0.68, 0),
        _mk_offer("mkt_08_away_over_3_5", "08", "away", "OVER", "corners", 0.75, 0.67, 1),
        _mk_offer("mkt_25_home_over_1_5", "25", "home", "OVER", "saves", 0.74, 0.66, 2, r_eff=8.9, r_tilt=0.41, r_sot=3.1),
        _mk_offer("mkt_25_away_over_2_5", "25", "away", "OVER", "saves", 0.74, 0.66, 3, r_eff=19.8, r_tilt=0.64, r_sot=5.4),
        _mk_offer("mkt_13_total_over_24_5", "13", "total", "OVER", "shots", 0.75, 0.67, 4),
        _mk_offer("mkt_09_total_under_3_5", "09", "total", "UNDER", "cards", 0.72, 0.64, 5),
    ]
    graph_support = {
        "__meta__": {
            "has_shot_block_duel": False,
            "has_def_crisis": True,
            "tactical_traps": ["HIGH_PRESS_BUILDUP_TRAP"],
            "graphed_player_cats": [],
        }
    }
    for off, sm in items:
        offers.append(off)
        sim_map[off["selection_key"]] = sm
        graph_support[off["selection_key"]] = {"graph_support": 0.84, "n_edges": 2, "two_hop_flow": 0.15}

    elig, _ = evaluate_universal_eligibility(offers, sim_map, {}, graph_support_by_node=graph_support)
    by_sk = {e["selection_key"]: e for e in elig}
    # Dominant GK facing oppressed attack receives lower tactical & universal score than besieged GK
    assert by_sk["mkt_25_home_over_1_5"]["tactical_support_score"] < by_sk["mkt_25_away_over_2_5"]["tactical_support_score"]
    assert by_sk["mkt_25_home_over_1_5"]["universal_robustness_score"] < by_sk["mkt_25_away_over_2_5"]["universal_robustness_score"]
    assert by_sk["mkt_25_home_over_1_5"]["gk_low_rival_pressure_penalty"] > 0.0

    sel = generate_comparisons_and_select_top3(elig, min_robustness_threshold=0.52)
    top3_fams = [p["canonical_family"] for p in sel["selected_picks"]]
    assert len(sel["selected_picks"]) == 3
    # Orthogonal 3-family diversity rule prevents both Cat 07 + Cat 08 corners in Top 3
    assert len(set(top3_fams)) == 3, f"Expected 3 distinct families, got {top3_fams}"

    # 2. Langfuse v2 metrics filters synthetic test scores
    monkeypatch.delenv("PONY_DISABLE_LANGFUSE", raising=False)
    monkeypatch.setattr(langfuse_bridge, "_is_ephemeral_or_disabled_test", lambda *a, **kw: False)
    monkeypatch.setattr(
        langfuse_bridge,
        "get_langfuse_config",
        lambda: {"configured": True, "public_key": "pk-live-1", "secret_key": "sk-live-1", "host": "https://cloud.langfuse.com"},
    )
    def _fake_http(method, path, payload=None):
        if "scores-numeric" in path:
            return 200, {"data": [{"name": "test_score", "avg_value": 0.85}, {"name": "pick_prob_model", "avg_value": 0.72}]}
        if "scores-boolean" in path:
            return 200, {"data": [{"name": "test_bool_score", "avg_value": 1.0}, {"name": "audit_bt_cr_ok", "avg_value": 1.0}]}
        return 200, {"data": [{"count_count": 42}]}

    monkeypatch.setattr(langfuse_bridge, "_http_request", _fake_http)
    mv2 = langfuse_bridge.query_langfuse_metrics_v2(7)
    assert "test_score" not in mv2["numeric_score_averages"]
    assert mv2["numeric_score_averages"]["pick_prob_model"] == 0.72
    assert "test_bool_score" not in mv2["boolean_score_pass_rates"]
    assert mv2["boolean_score_pass_rates"]["audit_bt_cr_ok"] == 1.0

    # 3. Fast diagnostic CLI commands skip real Sentry overhead by default
    init_calls = []
    monkeypatch.setattr(cli, "init_sentry", lambda component="cli": init_calls.append(component) or True)
    # Restore real module attribution check behavior test: simulate non-monkeypatched fast path by checking env flag
    monkeypatch.setattr(cli, "cmd_validate_bundle", lambda args: None)
    monkeypatch.setattr(sys, "argv", ["cli.py", "validate-bundle", "--file", "dummy.json"])
    cli.main()
    assert init_calls == ["cli"]


