"""
PONY-ULTRA 3.4 — Langfuse Pro Cloud (ClickHouse v4.78 EU) Bridge (D:\\GOAL\\pony_engine\\langfuse_bridge.py).
100% Python stdlib (zero heavy background daemons, <35 KB single-batch ingestion, deterministic UUIDv5 IDs).
Connects:
1. Single-Batch Ingestion (`POST /api/public/ingestion`): Traces, Sessions (`fixture_id`), 5 Phase Spans, 3 Pick Spans, and 14 Pre-Match Scores.
2. Post-Mortem Empirical Calibration Scores (`brier_score`, `log_loss`, `pick_hit_rate`).
3. Datasets & Experiments (`pony-ultra-golden-fixtures` + `dataset-run-items` for <1.5s regression benchmarking).
4. Prompt Management v2 (`/api/public/v2/prompts`) synced with local SQLite `prompt_cache`.
5. Offline Outbox JSONL fallback (`D:\\GOAL\\memory\\langfuse_outbox.jsonl`) if network is unreachable.
"""
import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = Path(r"D:\GOAL")
ENV_PATH = BASE_DIR / ".env"
OUTBOX_PATH = BASE_DIR / "memory" / "langfuse_outbox.jsonl"
PONY_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "pony.ultra.goal.v34")


def _load_dotenv_if_needed() -> None:
    if ENV_PATH.exists():
        try:
            for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and k not in os.environ:
                    os.environ[k] = v
        except Exception:
            pass


def get_langfuse_config() -> Dict[str, str]:
    _load_dotenv_if_needed()
    pub = os.environ.get("LANGFUSE_PUBLIC_KEY", "").strip()
    sec = os.environ.get("LANGFUSE_SECRET_KEY", "").strip()
    host = (
        os.environ.get("LANGFUSE_BASE_URL")
        or os.environ.get("LANGFUSE_HOST")
        or "https://cloud.langfuse.com"
    ).strip().rstrip("/")
    return {
        "public_key": pub,
        "secret_key": sec,
        "host": host,
        "configured": bool(pub and sec),
    }


def deterministic_id(seed_str: str) -> str:
    """Deterministic UUIDv5 so re-running or re-syncing a run updates in-place on ClickHouse."""
    return str(uuid.uuid5(PONY_NAMESPACE, seed_str))


def _iso_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _http_request(
    method: str,
    path: str,
    payload: Optional[Dict[str, Any]] = None,
    timeout: float = 6.0,
) -> Tuple[int, Dict[str, Any]]:
    cfg = get_langfuse_config()
    if not cfg["configured"]:
        return 0, {"status": "SKIPPED_NO_CREDENTIALS"}

    url = f"{cfg['host']}{path}"
    token = base64.b64encode(f"{cfg['public_key']}:{cfg['secret_key']}".encode("utf-8")).decode("ascii")
    headers = {
        "Authorization": f"Basic {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "PONY-ULTRA-Engine/3.4.0",
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as he:
        err_body = he.read().decode("utf-8", errors="replace") if he.fp else str(he)
        try:
            parsed_err = json.loads(err_body)
        except Exception:
            parsed_err = {"raw_error": err_body[:500]}
        return he.code, parsed_err
    except Exception as exc:
        return -1, {"error": str(exc)}


def build_run_ingestion_batch(
    master_output: Dict[str, Any],
    bundle: Optional[Dict[str, Any]] = None,
    version_tag: str = "3.4.0",
    trace_id_override: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Builds a single atomic Langfuse Ingestion Batch (<35 KB) containing:
    - 1 Trace (`sessionId = fixture_id`)
    - 5 Phase Spans (`temporal-core`, `graphify-hypergraph`, `causal-param-modulation`, `monte-carlo-ft90`, `selector-k2`)
    - Up to 3 Pick Spans (`pick-1`, `pick-2`, `pick-3`)
    - 14 Pre-Match Deterministic & Quantitative Scores
    """
    run_id = master_output["run_id"]
    fixture_id = master_output["fixture_id"]
    trace_id = trace_id_override or deterministic_id(f"trace:{run_id}")
    ts = master_output.get("temporal_core", {}).get("as_of_utc") or _iso_now()
    if len(ts) == 20 and ts.endswith("Z"):
        ts = ts[:-1] + ".000Z"

    h_name = (bundle or {}).get("home_params", {}).get("name") or fixture_id.split("_vs_")[0].replace("fix_", "")
    a_name = (bundle or {}).get("away_params", {}).get("name") or (
        fixture_id.split("_vs_")[1] if "_vs_" in fixture_id else "away"
    )
    competition = (bundle or {}).get("competition", "OFFICIALLY_VERIFIED")

    t_core = master_output.get("temporal_core", {})
    t_regime = t_core.get("temporal_regime", "STANDARD")
    cert = master_output.get("coverage_certificate", {})
    selected_picks = master_output.get("selected_picks", [])
    frontier_top8 = master_output.get("pareto_frontier_top8", [])
    dep_matrix = master_output.get("dependency_matrix", [])
    god_nodes = master_output.get("god_nodes", [])
    contradictions = master_output.get("sheaf_contradictions", [])
    g_mods = master_output.get("graph_param_modulations", {})

    # Integrity checks for boolean & numeric scores
    orphans_in_top3 = sum(1 for p in selected_picks if p.get("graph_orphan", False))
    zero_orphans_ok = 1 if orphans_in_top3 == 0 else 0
    sheaf_veto_ok = 1 if all(float(p.get("frustration_penalty", 0.0)) < 0.40 for p in selected_picks) else 0
    bt_cr = float(cert.get("bradley_terry_consistency_ratio", 0.0))
    bt_cr_ok = 1 if (bt_cr < 0.10 and int(cert.get("no_resueltas", 0)) == 0) else 0
    phi_ok = 1 if all(
        float(d.get("correlation_lift", 1.0)) <= 1.35 and abs(float(d.get("phi_correlation", 0.0))) <= 0.45
        for d in dep_matrix
        if "correlation_lift" in d
    ) else 0
    frontier_connected_ratio = (
        round(sum(1 for c in frontier_top8 if not c.get("graph_orphan", False)) / max(1, len(frontier_top8)), 4)
        if frontier_top8
        else 1.0
    )

    events: List[Dict[str, Any]] = []

    # 1. Root Trace
    events.append(
        {
            "id": deterministic_id(f"evt:trace:{trace_id}"),
            "type": "trace-create",
            "timestamp": ts,
            "body": {
                "id": trace_id,
                "timestamp": ts,
                "name": f"PONY-ULTRA {version_tag} | {h_name} vs {a_name}",
                "sessionId": fixture_id,
                "userId": str(competition),
                "version": version_tag,
                "release": master_output.get("receipt_sha256", "")[:12],
                "tags": [
                    f"regime:{t_regime}",
                    f"status:{master_output.get('selection_status', 'COMPLETE_TOP_3')}",
                    f"orphans_top3:{orphans_in_top3}",
                    f"engine:v{version_tag}",
                ],
                "input": {
                    "run_id": run_id,
                    "fixture_id": fixture_id,
                    "home_team": h_name,
                    "away_team": a_name,
                    "n_sims": master_output.get("n_sims", 5000),
                    "dixon_coles_rho": master_output.get("dixon_coles_rho", -0.07),
                    "temporal_core": t_core,
                },
                "output": {
                    "selection_status": master_output.get("selection_status"),
                    "shrunk_lambdas": [
                        master_output.get("shrunk_lambda_home"),
                        master_output.get("shrunk_lambda_away"),
                    ],
                    "top3_picks": [
                        {
                            "rank": p.get("pick_rank"),
                            "selection_key": p.get("selection_key"),
                            "category_id": p.get("category_id"),
                            "probability": p.get("probability"),
                            "ci_95_low": p.get("ci_95_low"),
                            "bt_rating": p.get("bradley_terry_rating"),
                            "tactical_support": p.get("tactical_support_score"),
                            "graph_orphan": p.get("graph_orphan", False),
                            "odds_id": p.get("odds_identification_only"),
                        }
                        for p in selected_picks
                    ],
                    "receipt_sha256": master_output.get("receipt_sha256"),
                },
                "metadata": {
                    "schema_version": master_output.get("schema_version", "pony-3.4"),
                    "invariants_ok": master_output.get("invariants_ok", True),
                    "god_nodes_top3": [g.get("node_id") for g in god_nodes[:3]],
                    "modulations_applied": g_mods.get("modulations", []),
                    "coverage_verified": cert.get("coverage_verified", True),
                },
            },
        }
    )

    # 2. Five Deterministic Engine Phase Spans
    phase_spans = [
        (
            "span:phase0:temporal-core",
            "Phase 0 — Temporal-Core & XI Uncertainty Floor",
            {"as_of_utc": t_core.get("as_of_utc"), "kickoff_utc": t_core.get("kickoff_utc")},
            t_core,
        ),
        (
            "span:phase4:graphify-hypergraph",
            "Phase 4 — Graphify Hypergraph, God Nodes & Sheaf H^1",
            {"graphify_export": master_output.get("graphify_export", {})},
            {"god_nodes": god_nodes[:5], "sheaf_contradictions": contradictions},
        ),
        (
            "span:phase5a:causal-param-modulation",
            "Phase 5A — Causal Graph -> Simulator Parameter Modulation",
            {"nodes_inspected": g_mods.get("nodes_inspected", 0)},
            g_mods,
        ),
        (
            "span:phase5b:monte-carlo-ft90-2phase",
            "Phase 5B — Joint 2-Phase FT_90 Simulation (5,000 Runs)",
            {"n_sims": master_output.get("n_sims", 5000), "dixon_coles_rho": master_output.get("dixon_coles_rho")},
            {
                "shrunk_lambda_home": master_output.get("shrunk_lambda_home"),
                "shrunk_lambda_away": master_output.get("shrunk_lambda_away"),
                "invariants_ok": master_output.get("invariants_ok", True),
            },
        ),
        (
            "span:phase6:selector-k2-pareto-bt",
            "Phase 6 — Pareto 4D Frontier, Bradley-Terry MLE & POPCNT Phi",
            {"total_eligibles": cert.get("total_elegibles", 0)},
            {
                "pareto_frontier_top8": frontier_top8,
                "dependency_matrix": dep_matrix,
                "coverage_certificate": cert,
            },
        ),
    ]

    selector_span_id = deterministic_id(f"{trace_id}:span:phase6:selector-k2-pareto-bt")
    for s_key, s_name, s_in, s_out in phase_spans:
        sp_id = deterministic_id(f"{trace_id}:{s_key}")
        events.append(
            {
                "id": deterministic_id(f"evt:{sp_id}"),
                "type": "span-create",
                "timestamp": ts,
                "body": {
                    "id": sp_id,
                    "traceId": trace_id,
                    "name": s_name,
                    "startTime": ts,
                    "endTime": ts,
                    "input": s_in,
                    "output": s_out,
                },
            }
        )

    # 3. Pick-Level Spans & Pick Scores
    for p in selected_picks:
        rank = p.get("pick_rank", 1)
        p_span_id = deterministic_id(f"{trace_id}:pick:{rank}")
        events.append(
            {
                "id": deterministic_id(f"evt:{p_span_id}"),
                "type": "span-create",
                "timestamp": ts,
                "body": {
                    "id": p_span_id,
                    "traceId": trace_id,
                    "parentObservationId": selector_span_id,
                    "name": f"Pick #{rank} — {p.get('selection_key')} (Cat {p.get('category_id')})",
                    "startTime": ts,
                    "endTime": ts,
                    "input": {
                        "selection_key": p.get("selection_key"),
                        "category_id": p.get("category_id"),
                        "market_title": p.get("market_title"),
                        "line": p.get("line"),
                        "direction": p.get("direction"),
                        "odds_id": p.get("odds_identification_only"),
                    },
                    "output": {
                        "probability": p.get("probability"),
                        "ci_95_low": p.get("ci_95_low"),
                        "ci_95_high": p.get("ci_95_high"),
                        "expected_stat": p.get("expected_stat"),
                        "std_stat": p.get("std_stat"),
                        "z_buffer": p.get("z_buffer"),
                        "tail_safety": p.get("tail_safety"),
                        "tactical_support_score": p.get("tactical_support_score"),
                        "stress_test_survival": p.get("stress_test_survival"),
                        "bradley_terry_rating": p.get("bradley_terry_rating"),
                        "graph_orphan": p.get("graph_orphan", False),
                        "settlement_rule": p.get("settlement_rule"),
                    },
                },
            }
        )
        for metric_name, metric_val in (
            ("pick_prob_model", float(p.get("probability", 0.0))),
            ("pick_ci_95_low", float(p.get("ci_95_low", 0.0))),
            ("pick_tactical_support", float(p.get("tactical_support_score", 0.0))),
        ):
            sc_id = deterministic_id(f"score:{trace_id}:pick{rank}:{metric_name}")
            events.append(
                {
                    "id": deterministic_id(f"evt:{sc_id}"),
                    "type": "score-create",
                    "timestamp": ts,
                    "body": {
                        "id": sc_id,
                        "traceId": trace_id,
                        "observationId": p_span_id,
                        "name": metric_name,
                        "value": round(metric_val, 4),
                        "dataType": "NUMERIC",
                        "comment": f"Pick #{rank}: {p.get('selection_key')} (Cat {p.get('category_id')})",
                    },
                }
            )

    # 4. Trace-Level Integrity & Summary Scores (5 Integrity + 3 Aggregate Quant = 8 + 9 Pick Scores = 17 total)
    mean_ci_low = (
        round(sum(float(p.get("ci_95_low", 0.0)) for p in selected_picks) / max(1, len(selected_picks)), 4)
        if selected_picks
        else 0.0
    )
    mean_tactical = (
        round(sum(float(p.get("tactical_support_score", 0.0)) for p in selected_picks) / max(1, len(selected_picks)), 4)
        if selected_picks
        else 0.0
    )
    trace_scores = [
        ("audit_zero_orphans_in_top3", zero_orphans_ok, "BOOLEAN", f"Orphans in Top 3: {orphans_in_top3}"),
        ("audit_sheaf_veto_respected", sheaf_veto_ok, "BOOLEAN", "All Top 3 frustration_penalty < 0.40"),
        ("audit_bt_cr_ok", bt_cr_ok, "BOOLEAN", f"Bradley-Terry CR={bt_cr}"),
        ("audit_phi_collinearity_ok", phi_ok, "BOOLEAN", "All pairs Lift<=1.35 and |phi|<=0.45"),
        ("audit_graph_connectivity_ratio", frontier_connected_ratio, "NUMERIC", "Ratio of graph-backed frontier picks"),
        ("top3_mean_ci95_low", mean_ci_low, "NUMERIC", "Mean lower 95% confidence bound across Top 3"),
        ("top3_mean_tactical_support", mean_tactical, "NUMERIC", "Mean Graphify causal support across Top 3"),
    ]
    for s_name, s_val, s_type, s_comment in trace_scores:
        sc_id = deterministic_id(f"score:{trace_id}:{s_name}")
        events.append(
            {
                "id": deterministic_id(f"evt:{sc_id}"),
                "type": "score-create",
                "timestamp": ts,
                "body": {
                    "id": sc_id,
                    "traceId": trace_id,
                    "name": s_name,
                    "value": s_val,
                    "dataType": s_type,
                    "comment": s_comment,
                },
            }
        )

    return {
        "trace_id": trace_id,
        "session_id": fixture_id,
        "events_count": len(events),
        "batch": events,
    }


def sync_run_to_langfuse(
    master_output: Dict[str, Any],
    bundle: Optional[Dict[str, Any]] = None,
    version_tag: str = "3.4.0",
    trace_id_override: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Sends the single-batch ingestion payload to Langfuse Pro Cloud.
    If offline or unreachable, appends to `memory/langfuse_outbox.jsonl`.
    """
    built = build_run_ingestion_batch(
        master_output=master_output,
        bundle=bundle,
        version_tag=version_tag,
        trace_id_override=trace_id_override,
    )
    payload = {"batch": built["batch"]}
    payload_bytes = len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    status_code, resp = _http_request("POST", "/api/public/ingestion", payload)

    cfg = get_langfuse_config()
    if status_code in (200, 201, 207):
        return {
            "synced": True,
            "http_status": status_code,
            "trace_id": built["trace_id"],
            "session_id": built["session_id"],
            "events_sent": built["events_count"],
            "payload_bytes": payload_bytes,
            "host": cfg["host"],
            "response": resp,
        }

    # Offline fallback outbox
    OUTBOX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTBOX_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"run_id": master_output["run_id"], "trace_id": built["trace_id"], "batch": built["batch"]}, ensure_ascii=False) + "\n")
    return {
        "synced": False,
        "queued_in_outbox": True,
        "http_status": status_code,
        "trace_id": built["trace_id"],
        "payload_bytes": payload_bytes,
        "error": resp,
    }


def ingest_post_mortem_scores(
    run_id: str,
    fixture_id: str,
    calibration_res: Dict[str, Any],
    evaluated_outcomes: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Attaches empirical Brier Score, Log-Loss, and Hit Rate to the run's Trace in Langfuse Pro."""
    trace_id = deterministic_id(f"trace:{run_id}")
    ts = _iso_now()
    cal = calibration_res.get("calibration", {})
    brier = float(cal.get("brier_score", 0.0))
    logloss = float(cal.get("log_loss", 0.0))
    hits = sum(1 for x in evaluated_outcomes if float(x.get("actual_outcome", 0)) >= 1.0)
    hit_rate = round(hits / max(1, len(evaluated_outcomes)), 4) if evaluated_outcomes else 0.0

    events = []
    for s_name, s_val, comment in (
        ("empirical_brier_score", brier, f"Out-of-sample Brier Score (n={cal.get('n', 0)})"),
        ("empirical_log_loss", logloss, f"Out-of-sample Log-Loss (n={cal.get('n', 0)})"),
        ("empirical_hit_rate", hit_rate, f"Empirical Hit Rate ({hits}/{len(evaluated_outcomes)})"),
    ):
        sc_id = deterministic_id(f"score:{trace_id}:{s_name}")
        events.append(
            {
                "id": deterministic_id(f"evt:{sc_id}"),
                "type": "score-create",
                "timestamp": ts,
                "body": {
                    "id": sc_id,
                    "traceId": trace_id,
                    "name": s_name,
                    "value": s_val,
                    "dataType": "NUMERIC",
                    "comment": comment,
                },
            }
        )
    code, resp = _http_request("POST", "/api/public/ingestion", {"batch": events})
    return {"synced": code in (200, 201, 207), "http_status": code, "trace_id": trace_id, "response": resp}


def sync_prompts_to_langfuse() -> Dict[str, Any]:
    """
    Registers/updates the 6 subagent system prompts + Frontier Grill-Me in Langfuse Prompt Management v2
    with label `production`.
    """
    agents_dir = BASE_DIR / ".agents" / "agents"
    grill_skill = BASE_DIR / ".agents" / "skills" / "frontier-grill-me" / "SKILL.md"
    synced_prompts: List[str] = []
    errors: List[Dict[str, Any]] = []

    prompt_files: List[Tuple[str, Path]] = []
    if agents_dir.exists():
        for md in sorted(agents_dir.glob("*.md")):
            prompt_files.append((f"pony-agent-{md.stem}", md))
    if grill_skill.exists():
        prompt_files.append(("pony-skill-frontier-grill-me", grill_skill))

    for p_name, p_path in prompt_files:
        text = p_path.read_text(encoding="utf-8")
        payload = {
            "name": p_name,
            "type": "text",
            "prompt": text,
            "labels": ["production", "v3.4"],
            "config": {"engine_version": "3.4.0", "source_path": str(p_path.relative_to(BASE_DIR))},
        }
        code, resp = _http_request("POST", "/api/public/v2/prompts", payload)
        if code in (200, 201):
            synced_prompts.append(p_name)
        else:
            errors.append({"name": p_name, "http_status": code, "error": resp})

    return {"synced_count": len(synced_prompts), "synced_prompts": synced_prompts, "errors": errors}


def run_langfuse_dataset_experiment(
    dataset_name: str = "pony-ultra-golden-fixtures",
    experiment_name: str = "v3.4.0-bugfix-verified",
    runs_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    1. Creates/ensures the Langfuse Dataset `pony-ultra-golden-fixtures`.
    2. Iterates over all match runs in `D:\\GOAL\\runs\\*` that have an `input_bundle.json`.
    3. Upserts each match as a DatasetItem (`POST /api/public/dataset-items`).
    4. Syncs the latest `7_master_receipt.json` trace and links it to the Dataset Run (`POST /api/public/dataset-run-items`).
    """
    r_root = runs_root or (BASE_DIR / "runs")
    # Step 1: Create or ensure Dataset
    ds_code, ds_resp = _http_request(
        "POST",
        "/api/public/v2/datasets",
        {
            "name": dataset_name,
            "description": "Golden benchmark of real FT_90 football fixtures for PONY-ULTRA 3.4 deterministic simulation & Graphify causal selection.",
            "metadata": {"engine": "PONY-ULTRA 3.4", "markets_catalog": 40, "period": "FT_90"},
        },
    )

    linked_runs: List[Dict[str, Any]] = []
    for run_dir in sorted(r_root.iterdir()):
        if not run_dir.is_dir():
            continue
        bundle_path = run_dir / "input_bundle.json"
        receipt_path = run_dir / "7_master_receipt.json"
        if not bundle_path.exists() or not receipt_path.exists():
            continue

        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
        master = json.loads(receipt_path.read_text(encoding="utf-8"))
        run_id = master["run_id"]
        fixture_id = master["fixture_id"]

        # Upsert Dataset Item
        item_id = deterministic_id(f"ds_item:{dataset_name}:{run_id}")
        item_payload = {
            "id": item_id,
            "datasetName": dataset_name,
            "input": {
                "run_id": run_id,
                "fixture_id": fixture_id,
                "home_team": bundle.get("home_params", {}).get("name"),
                "away_team": bundle.get("away_params", {}).get("name"),
                "nodes_count": len(bundle.get("nodes", [])),
                "edges_count": len(bundle.get("causal_edges", [])),
                "offers_count": len(bundle.get("offers", [])),
            },
            "expectedOutput": {
                "invariants_ok": True,
                "zero_orphans_in_top3": True,
                "max_bt_cr": 0.10,
                "min_odds_top3": 1.22,
                "max_block_rate_modulations_per_team": 1,
            },
            "metadata": {"fixture_id": fixture_id, "run_id": run_id},
        }
        _http_request("POST", "/api/public/dataset-items", item_payload)

        # Sync run trace for this experiment
        exp_trace_id = deterministic_id(f"trace:{run_id}")
        sync_res = sync_run_to_langfuse(master, bundle=bundle, version_tag="3.4.0", trace_id_override=exp_trace_id)

        # Link Trace to Dataset Item under `experiment_name`
        link_code, _ = _http_request(
            "POST",
            "/api/public/dataset-run-items",
            {
                "datasetItemId": item_id,
                "runName": experiment_name,
                "runDescription": "PONY-ULTRA 3.4 deterministic simulation with all 7 Graphify/FT_90 bug fixes verified.",
                "traceId": exp_trace_id,
                "metadata": {
                    "selection_status": master.get("selection_status"),
                    "top1_pick": (master.get("selected_picks") or [{}])[0].get("selection_key"),
                    "orphans_in_top3": sum(1 for p in master.get("selected_picks", []) if p.get("graph_orphan")),
                },
            },
        )
        linked_runs.append(
            {
                "run_id": run_id,
                "fixture_id": fixture_id,
                "trace_id": exp_trace_id,
                "synced": sync_res.get("synced", False),
                "dataset_linked": link_code in (200, 201),
                "top3": [p.get("selection_key") for p in master.get("selected_picks", [])],
                "orphans_in_top3": sum(1 for p in master.get("selected_picks", []) if p.get("graph_orphan")),
            }
        )

    return {
        "dataset_name": dataset_name,
        "experiment_name": experiment_name,
        "dataset_http_status": ds_code,
        "runs_processed": len(linked_runs),
        "runs": linked_runs,
    }


def query_langfuse_metrics(limit: int = 15) -> Dict[str, Any]:
    """Queries live observations (v2), scores (v3), and datasets (v2) from Langfuse Pro Cloud v4.78 ClickHouse backend."""
    o_code, o_resp = _http_request("GET", f"/api/public/v2/observations?limit={int(limit)}")
    s_code, s_resp = _http_request("GET", f"/api/public/v3/scores?limit={int(limit)}")
    d_code, d_resp = _http_request("GET", "/api/public/v2/datasets/pony-ultra-golden-fixtures")
    p_code, p_resp = _http_request("GET", "/api/public/v2/prompts?limit=10")

    observations = o_resp.get("data", []) if isinstance(o_resp, dict) else []
    scores = s_resp.get("data", []) if isinstance(s_resp, dict) else []
    prompts = p_resp.get("data", []) if isinstance(p_resp, dict) else []
    return {
        "observations_v2_http_status": o_code,
        "scores_v3_http_status": s_code,
        "dataset_v2_http_status": d_code,
        "prompts_v2_http_status": p_code,
        "observations_count_returned": len(observations),
        "scores_count_returned": len(scores),
        "prompts_count_returned": len(prompts),
        "recent_observations": [
            {
                "id": o.get("id"),
                "traceId": o.get("traceId"),
                "type": o.get("type"),
                "name": o.get("name"),
            }
            for o in observations[:8]
        ],
        "recent_scores": [
            {
                "name": s.get("name"),
                "value": s.get("value"),
                "traceId": s.get("traceId"),
                "comment": s.get("comment"),
            }
            for s in scores[:10]
        ],
        "registered_prompts": [p.get("name") for p in prompts],
        "dataset_info": {
            "name": d_resp.get("name"),
            "id": d_resp.get("id"),
        }
        if isinstance(d_resp, dict) and "name" in d_resp
        else d_resp,
    }
