"""
Test Suite for PONY-ULTRA 3.6 Gates and Entry Points (D:\\GOAL\\tests\\test_gates_v36.py).
Validates:
1. Version strings consistency across hook_gate and pony_mcp_server.
2. Real stdio round-trip with pony_mcp_server.py (initialize, 12 tools list, tool call, error handling, ping).
3. P-03: Hook gate player entity resolution (accents, initials, target='away' with player_name, aliases; ambiguous/unknown rejected).
4. P-08: simulator_ft90 player lookup with accents/slugs (never yields silent (0, 0) shots).
5. Hook gate SessionStart produces valid auto-inject JSON in <4 seconds.
"""
import json
import subprocess
import sys
import time
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from scripts.hook_gate import _validate_input_bundle_content, _resolve_player_target
from scripts.pony_mcp_server import TOOLS_SCHEMA, validate_bundle_dict
from pony_engine.simulator_ft90 import (
    simulate_fixture_ft90,
    team_params_from_config,
    evaluate_offer_on_simulations,
)


class TestGatesV36(unittest.TestCase):
    def test_version_strings_consistency(self) -> None:
        import scripts.hook_gate as hg
        self.assertEqual(getattr(hg, "__version__", None), "3.6.0")

        import scripts.pony_mcp_server as mcp
        self.assertEqual(getattr(mcp, "__version__", None), "3.6.0")

    def test_mcp_server_stdio_roundtrip_all_tools(self) -> None:
        cmd = [sys.executable, str(BASE_DIR / "scripts" / "pony_mcp_server.py")]
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=str(BASE_DIR),
        )

        try:
            # 1. initialize
            init_req = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
            proc.stdin.write(json.dumps(init_req) + "\n")
            proc.stdin.flush()
            init_line = proc.stdout.readline()
            init_resp = json.loads(init_line)
            self.assertEqual(init_resp.get("id"), 1)
            self.assertEqual(init_resp["result"]["serverInfo"]["name"], "pony-ultra-mcp")
            self.assertEqual(init_resp["result"]["serverInfo"]["version"], "3.6.0")

            # 2. tools/list
            list_req = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
            proc.stdin.write(json.dumps(list_req) + "\n")
            proc.stdin.flush()
            list_line = proc.stdout.readline()
            list_resp = json.loads(list_line)
            self.assertEqual(list_resp.get("id"), 2)
            tools = list_resp["result"]["tools"]
            self.assertEqual(len(tools), 12)
            tool_names = [t["name"] for t in tools]
            expected_tools = [
                "pony_init_run",
                "pony_run_pipeline",
                "pony_query_hypergraph",
                "pony_validate_bundle",
                "pony_temporal_check",
                "pony_post_mortem",
                "pony_langfuse_sync_run",
                "pony_langfuse_run_experiment",
                "pony_langfuse_query_metrics",
                "pony_langfuse_ensure_score_configs",
                "pony_langfuse_flush_outbox",
                "pony_langfuse_query_metrics_v2",
            ]
            for exp in expected_tools:
                self.assertIn(exp, tool_names)

            # 3. tools/call valid tool (pony_temporal_check)
            call_req = {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "pony_temporal_check",
                    "arguments": {
                        "kickoff_utc": "2026-11-12T20:00:00Z",
                        "as_of_utc": "2026-11-11T12:00:00Z",
                    },
                },
            }
            proc.stdin.write(json.dumps(call_req) + "\n")
            proc.stdin.flush()
            call_line = proc.stdout.readline()
            call_resp = json.loads(call_line)
            self.assertEqual(call_resp.get("id"), 3)
            self.assertFalse(call_resp["result"].get("isError", True))
            content_text = call_resp["result"]["content"][0]["text"]
            t_obj = json.loads(content_text)
            self.assertIn("temporal_regime", t_obj)

            # 4. tools/call unknown tool (returns structured error, does not crash stdio loop)
            err_req = {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "invalid_tool_name", "arguments": {}},
            }
            proc.stdin.write(json.dumps(err_req) + "\n")
            proc.stdin.flush()
            err_line = proc.stdout.readline()
            err_resp = json.loads(err_line)
            self.assertEqual(err_resp.get("id"), 4)
            self.assertTrue(err_resp["result"]["isError"])
            self.assertIn("Error in invalid_tool_name", err_resp["result"]["content"][0]["text"])

            # 5. ping
            ping_req = {"jsonrpc": "2.0", "id": 5, "method": "ping", "params": {}}
            proc.stdin.write(json.dumps(ping_req) + "\n")
            proc.stdin.flush()
            ping_line = proc.stdout.readline()
            ping_resp = json.loads(ping_line)
            self.assertEqual(ping_resp.get("id"), 5)
            self.assertEqual(ping_resp.get("result"), {})

        finally:
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
            if proc.stdout and not proc.stdout.closed:
                proc.stdout.close()
            if proc.stderr and not proc.stderr.closed:
                proc.stderr.close()
            proc.wait(timeout=3.0)

    def test_hook_gate_p03_player_entity_resolution(self) -> None:
        base_bundle = {
            "fixture_id": "fix_test_entity_res",
            "home_params": {
                "player_profiles": [
                    {"player": "Adam Hložek", "starter_confirmed": True},
                    {"player": "Erling Haaland", "starter_confirmed": True},
                    {"player": "Darwin Núñez", "starter_confirmed": True},
                    {"player": "Khadija Shaw", "starter_confirmed": True},
                ]
            },
            "away_params": {
                "player_profiles": [
                    {"player": "Harry Kane", "starter_confirmed": True},
                    {"player": "Jackson Martinez", "starter_confirmed": True},
                    {"player": "Josef Martinez", "starter_confirmed": True},
                ]
            },
            "player_aliases": {
                "Bunny Shaw": "Khadija Shaw",
            },
            "offers": [],
        }

        # 1. Accent variant ("Hlozek" vs "Adam Hložek") in player_name with target='away'
        b1 = dict(base_bundle)
        b1["offers"] = [
            {
                "selection_key": "mkt_17_accent_hlozek",
                "category_id": "17",
                "target": "home",
                "player_name": "Hlozek",
                "direction": "over",
                "line": 1.5,
                "odds_decimal": 1.85,
                "settlement_period": "FT_90",
                "dnp_rule_verified": True,
            }
        ]
        ok, msg = _validate_input_bundle_content(json.dumps(b1))
        self.assertTrue(ok, f"Expected 'Hlozek' to resolve to 'Adam Hložek', got: {msg}")

        # 2. Target='away' and player_name='Harry Kane'
        b2 = dict(base_bundle)
        b2["offers"] = [
            {
                "selection_key": "mkt_24_kane_away",
                "category_id": "24",
                "target": "away",
                "player_name": "Harry Kane",
                "direction": "over",
                "line": 0.5,
                "odds_decimal": 1.65,
                "settlement_period": "FT_90",
                "dnp_rule_verified": True,
            }
        ]
        ok, msg = _validate_input_bundle_content(json.dumps(b2))
        self.assertTrue(ok, f"Expected target='away' with player_name='Harry Kane' to pass, got: {msg}")

        # 3. Accent variant ("Darwin Nunez" vs "Darwin Núñez")
        b3 = dict(base_bundle)
        b3["offers"] = [
            {
                "selection_key": "mkt_17_nunez",
                "category_id": "17",
                "target": "Darwin Nunez",
                "direction": "over",
                "line": 2.5,
                "odds_decimal": 1.85,
                "settlement_period": "FT_90",
                "dnp_rule_verified": True,
            }
        ]
        ok, msg = _validate_input_bundle_content(json.dumps(b3))
        self.assertTrue(ok, f"Expected 'Darwin Nunez' to pass, got: {msg}")

        # 4. Initials match ("E. Haaland" -> "Erling Haaland")
        b4 = dict(base_bundle)
        b4["offers"] = [
            {
                "selection_key": "mkt_17_initials",
                "category_id": "17",
                "target": "E. Haaland",
                "direction": "over",
                "line": 2.5,
                "odds_decimal": 1.85,
                "settlement_period": "FT_90",
                "dnp_rule_verified": True,
            }
        ]
        ok, msg = _validate_input_bundle_content(json.dumps(b4))
        self.assertTrue(ok, f"Expected initials variant 'E. Haaland' to pass, got: {msg}")

        # 5. Explicit alias (Bunny Shaw -> Khadija Shaw)
        b5 = dict(base_bundle)
        b5["offers"] = [
            {
                "selection_key": "mkt_17_alias",
                "category_id": "17",
                "target": "Bunny Shaw",
                "direction": "over",
                "line": 1.5,
                "odds_decimal": 1.90,
                "settlement_period": "FT_90",
                "dnp_rule_verified": True,
            }
        ]
        ok, msg = _validate_input_bundle_content(json.dumps(b5))
        self.assertTrue(ok, f"Expected alias 'Bunny Shaw' to pass, got: {msg}")

        # 6. Ambiguous match ("Martinez" matching Jackson and Josef -> must reject)
        b6 = dict(base_bundle)
        b6["offers"] = [
            {
                "selection_key": "mkt_17_ambiguous",
                "category_id": "17",
                "target": "Martinez",
                "direction": "over",
                "line": 1.5,
                "odds_decimal": 1.90,
                "settlement_period": "FT_90",
                "dnp_rule_verified": True,
            }
        ]
        ok, msg = _validate_input_bundle_content(json.dumps(b6))
        self.assertFalse(ok, "Expected ambiguous match 'Martinez' to be rejected")
        self.assertIn("ambiguo", msg.lower())

        # 7. pony_mcp_server validate_bundle_dict parity
        v_res_ok = validate_bundle_dict(b1)
        self.assertTrue(v_res_ok["valid"])
        v_res_amb = validate_bundle_dict(b6)
        self.assertFalse(v_res_amb["valid"])
        self.assertTrue(any("ambiguo" in err.lower() for err in v_res_amb["errors"]))

    def test_simulator_ft90_p08_safe_player_lookup(self) -> None:
        home, _ = team_params_from_config({
            "name": "HomeTeam",
            "expected_goals": 1.6,
            "player_profiles": [
                {"player": "Adam Hložek", "share": 0.35, "sot_rate": 0.50, "starter_confirmed": True, "expected_minutes": 90}
            ],
        })
        away, _ = team_params_from_config({
            "name": "AwayTeam",
            "expected_goals": 1.4,
            "player_profiles": [
                {"player": "Harry Kane", "share": 0.40, "sot_rate": 0.60, "starter_confirmed": True, "expected_minutes": 90}
            ],
        })

        sim_bundle = simulate_fixture_ft90(home, away, n_sims=500, seed=42)

        # 1. Offer with "Hlozek" (accent missing) in player_name with target='away'
        offer_hlozek = {
            "selection_key": "mkt_17_hlozek",
            "category_id": "17",
            "direction": "over",
            "line": 0.5,
            "target": "home",
            "player_name": "Hlozek",
        }
        res_hlozek = evaluate_offer_on_simulations(offer_hlozek, sim_bundle, home, away)
        self.assertGreater(res_hlozek["probability"], 0.50, "Probability must not be 0.0 for Hlozek")
        self.assertGreater(res_hlozek["expected_stat"], 1.0, "Expected shots must not be 0.0 for Hlozek")

        # 2. Offer with "Kane" in player_name with target='away'
        offer_kane = {
            "selection_key": "mkt_24_kane",
            "category_id": "24",
            "direction": "over",
            "line": 0.5,
            "target": "away",
            "player_name": "Kane",
        }
        res_kane = evaluate_offer_on_simulations(offer_kane, sim_bundle, home, away)
        self.assertGreater(res_kane["probability"], 0.50, "Probability must not be 0.0 for Kane SOT")
        self.assertGreater(res_kane["expected_stat"], 0.8, "Expected SOT must not be 0.0 for Kane")

    def test_hook_gate_session_start_fast_json(self) -> None:
        t0 = time.perf_counter()
        res = subprocess.run(
            [sys.executable, str(BASE_DIR / "scripts" / "hook_gate.py"), "session-start"],
            capture_output=True,
            text=True,
            timeout=5.0,
            cwd=str(BASE_DIR),
        )
        elapsed = time.perf_counter() - t0
        self.assertEqual(res.returncode, 0, f"session-start failed with stderr: {res.stderr}")
        self.assertLess(elapsed, 4.0, f"SessionStart took {elapsed:.2f}s, expected < 4.0s")

        parsed = json.loads(res.stdout)
        self.assertIn("injectSteps", parsed)
        steps = parsed["injectSteps"]
        self.assertGreater(len(steps), 0)
        msg_text = steps[0]["systemMessage"]["systemMessage"]
        self.assertIn("[AUTO-INJECT PONY-ULTRA 3.6]", msg_text)
        self.assertIn("Fases 0-7", msg_text)


if __name__ == "__main__":
    unittest.main()
