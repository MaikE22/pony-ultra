#!/usr/bin/env python3
"""
PONY-ULTRA 3.6 Native Stdio MCP Server (D:\\GOAL\\scripts\\pony_mcp_server.py).
Implements the Model Context Protocol (JSON-RPC 2.0 over stdio) using Python stdlib only.
Exposes 12 deterministic tools connected directly to D:\\GOAL\\pony_engine:
1. pony_init_run
2. pony_run_pipeline
3. pony_query_hypergraph
4. pony_validate_bundle
5. pony_temporal_check
6. pony_post_mortem
7. pony_langfuse_sync_run
8. pony_langfuse_run_experiment
9. pony_langfuse_query_metrics
10. pony_langfuse_ensure_score_configs
11. pony_langfuse_flush_outbox
12. pony_langfuse_query_metrics_v2
"""
import importlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

try:
    from pony_engine import __version__
except Exception:
    __version__ = "3.6.0"

_LAZY_CATALOG_ATTRS = frozenset({"CATALOG_BY_ID", "FORBIDDEN_MARKET_KEYWORDS", "is_period_allowed"})
_LAZY_HYPERGRAPH_ATTRS = frozenset({"PonyHypergraphDB", "compute_temporal_context"})


def __getattr__(name: str) -> Any:
    if name in _LAZY_CATALOG_ATTRS:
        from pony_engine import catalog_40 as _cat_mod

        for attr_k in _LAZY_CATALOG_ATTRS:
            globals().setdefault(attr_k, getattr(_cat_mod, attr_k))
        return globals()[name]
    if name in _LAZY_HYPERGRAPH_ATTRS:
        from pony_engine import hypergraph_db as _hg_mod

        for attr_k in _LAZY_HYPERGRAPH_ATTRS:
            globals().setdefault(attr_k, getattr(_hg_mod, attr_k))
        return globals()[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _get_symbol(name: str) -> Any:
    g = globals()
    if name in g:
        return g[name]
    return __getattr__(name)


def record_post_mortem_and_dream(*args: Any, **kwargs: Any) -> Any:
    from pony_engine.instinct_dream import record_post_mortem_and_dream as _fn

    return _fn(*args, **kwargs)


def ingest_post_mortem_scores(*args: Any, **kwargs: Any) -> Any:
    from pony_engine.langfuse_bridge import ingest_post_mortem_scores as _fn

    return _fn(*args, **kwargs)


def query_langfuse_metrics(*args: Any, **kwargs: Any) -> Any:
    from pony_engine.langfuse_bridge import query_langfuse_metrics as _fn

    return _fn(*args, **kwargs)


def run_langfuse_dataset_experiment(*args: Any, **kwargs: Any) -> Any:
    from pony_engine.langfuse_bridge import run_langfuse_dataset_experiment as _fn

    return _fn(*args, **kwargs)


def sync_prompts_to_langfuse(*args: Any, **kwargs: Any) -> Any:
    from pony_engine.langfuse_bridge import sync_prompts_to_langfuse as _fn

    return _fn(*args, **kwargs)


def sync_run_to_langfuse(*args: Any, **kwargs: Any) -> Any:
    from pony_engine.langfuse_bridge import sync_run_to_langfuse as _fn

    return _fn(*args, **kwargs)


def sync_skills_to_langfuse(*args: Any, **kwargs: Any) -> Any:
    from pony_engine.langfuse_bridge import sync_skills_to_langfuse as _fn

    return _fn(*args, **kwargs)


_ENGINE_RELOAD_ORDER = (
    "pony_engine",
    "pony_engine.catalog_40",
    "pony_engine.team_aliases",
    "pony_engine.hypergraph_db",
    "pony_engine.langfuse_bridge",
    "pony_engine.simulator_ft90",
    "pony_engine.selector_k",
    "pony_engine.instinct_dream",
    "pony_engine.cli",
    "scripts.hook_gate",
)


def _engine_max_mtime_ns() -> int:
    max_mtime = 0
    engine_dir = BASE_DIR / "pony_engine"
    if engine_dir.is_dir():
        for py_file in engine_dir.glob("*.py"):
            try:
                mt = py_file.stat().st_mtime_ns
                if mt > max_mtime:
                    max_mtime = mt
            except OSError:
                continue
    hook_file = BASE_DIR / "scripts" / "hook_gate.py"
    if hook_file.is_file():
        try:
            mt = hook_file.stat().st_mtime_ns
            if mt > max_mtime:
                max_mtime = mt
        except OSError:
            pass
    return max_mtime


_LAST_ENGINE_MTIME_NS: Optional[int] = None


def _ensure_fresh_engine_modules(force: bool = False) -> bool:
    """Reload pony_engine submodules in topological order when disk mtimes advance."""
    global _LAST_ENGINE_MTIME_NS
    global __version__
    global CATALOG_BY_ID, FORBIDDEN_MARKET_KEYWORDS, is_period_allowed
    global PonyHypergraphDB, compute_temporal_context, record_post_mortem_and_dream
    global ingest_post_mortem_scores, query_langfuse_metrics, run_langfuse_dataset_experiment
    global sync_prompts_to_langfuse, sync_run_to_langfuse, sync_skills_to_langfuse

    current_mtime = _engine_max_mtime_ns()
    if not force:
        if _LAST_ENGINE_MTIME_NS is None:
            _LAST_ENGINE_MTIME_NS = current_mtime
            return False
        if current_mtime <= _LAST_ENGINE_MTIME_NS:
            return False

    for mod_name in _ENGINE_RELOAD_ORDER:
        mod = sys.modules.get(mod_name)
        if mod is not None:
            importlib.reload(mod)

    pe_pkg = sys.modules.get("pony_engine")
    if pe_pkg is not None:
        __version__ = getattr(pe_pkg, "__version__", __version__)

    cat_mod = sys.modules.get("pony_engine.catalog_40")
    if cat_mod is not None:
        CATALOG_BY_ID = cat_mod.CATALOG_BY_ID
        FORBIDDEN_MARKET_KEYWORDS = cat_mod.FORBIDDEN_MARKET_KEYWORDS
        is_period_allowed = cat_mod.is_period_allowed

    hg_mod = sys.modules.get("pony_engine.hypergraph_db")
    if hg_mod is not None:
        PonyHypergraphDB = hg_mod.PonyHypergraphDB
        compute_temporal_context = hg_mod.compute_temporal_context

    id_mod = sys.modules.get("pony_engine.instinct_dream")
    if id_mod is not None:
        record_post_mortem_and_dream = id_mod.record_post_mortem_and_dream

    lf_mod = sys.modules.get("pony_engine.langfuse_bridge")
    if lf_mod is not None:
        ingest_post_mortem_scores = lf_mod.ingest_post_mortem_scores
        query_langfuse_metrics = lf_mod.query_langfuse_metrics
        run_langfuse_dataset_experiment = lf_mod.run_langfuse_dataset_experiment
        sync_prompts_to_langfuse = lf_mod.sync_prompts_to_langfuse
        sync_run_to_langfuse = lf_mod.sync_run_to_langfuse
        sync_skills_to_langfuse = lf_mod.sync_skills_to_langfuse

    _LAST_ENGINE_MTIME_NS = current_mtime
    try:
        from pony_engine.sentry_telemetry import init_sentry as _reassert_init_sentry

        _reassert_init_sentry(component="mcp_server")
    except Exception:
        pass
    return True


TOOLS_SCHEMA: List[Dict[str, Any]] = [
    {
        "name": "pony_init_run",
        "description": "Initialize a PONY-ULTRA 3.6 match run in SQLite Hypergraph with Temporal-Core regime and active Instincts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "home": {"type": "string", "description": "Home team official name"},
                "away": {"type": "string", "description": "Away team official name"},
                "competition": {"type": "string", "description": "Competition name"},
                "season": {"type": "string", "default": "2026/27"},
                "kickoff_utc": {"type": "string", "description": "ISO-8601 UTC kickoff time"},
                "as_of_utc": {"type": "string", "description": "Optional ISO-8601 UTC cut-off timestamp"},
                "seed": {"type": "integer", "default": 42},
            },
            "required": ["home", "away"],
        },
    },
    {
        "name": "pony_run_pipeline",
        "description": "Run the complete deterministic PONY-ULTRA 3.6 FT_90 pipeline (Graphify + Causal Param Modulation + 2-Phase 45'+45' Sims + Pareto 4D + Bradley-Terry MLE + Phi/POPCNT + K2 Certificate + Langfuse OTLP v4) and return the RTK Compact Digest.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "Run ID to execute"},
                "input_bundle_path": {"type": "string", "description": "Optional path to input_bundle.json"},
                "no_langfuse": {"type": "boolean", "default": False, "description": "Skip Langfuse OTLP v4 ingestion if True"},
                "update_workspace_graph": {"type": "boolean", "description": "Optional override to update workspace graphify-out/graph.json"},
            },
            "required": ["run_id"],
        },
    },
    {
        "name": "pony_query_hypergraph",
        "description": "Query the SQLite Causal Hypergraph for God Nodes, Sheaf contradictions, market graph support, node explanation (`explain_node`), recent runs, or active Instincts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "fixture_id": {"type": "string", "description": "Fixture ID to inspect"},
                "run_id": {"type": "string", "description": "Run ID to inspect"},
                "node_id": {"type": "string", "description": "Optional specific node_id to explain incoming/outgoing causal edges"},
                "top_k": {"type": "integer", "default": 5},
            },
        },
    },
    {
        "name": "pony_validate_bundle",
        "description": "Validate an input_bundle.json against all PONY-ULTRA 3.6 invariants (40 canonical markets, FT_90 only, Nutmeg settlement rules, player_profiles integrity, and graph orphan detection).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": "string", "description": "Path to input_bundle.json"},
            },
            "required": ["bundle_path"],
        },
    },
    {
        "name": "pony_temporal_check",
        "description": "Compute Temporal-Core regime and recommended XI uncertainty floor between as_of_utc and kickoff_utc.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "as_of_utc": {"type": "string", "description": "Current or cut-off UTC timestamp"},
                "kickoff_utc": {"type": "string", "description": "Match kickoff UTC timestamp"},
            },
            "required": ["kickoff_utc"],
        },
    },
    {
        "name": "pony_post_mortem",
        "description": "Execute Knowledge-Dream post-match evaluation (Brier Score, Log-Loss, Instinct confidence updates and pruning) and sync empirical scores to Langfuse Pro Cloud.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "post_mortem_file": {"type": "string", "description": "Path to post_mortem_input.json"},
            },
            "required": ["post_mortem_file"],
        },
    },
    {
        "name": "pony_langfuse_sync_run",
        "description": "Sync a specific run_id, all historical runs, or agent prompts & skills (BETA) to Langfuse Pro Cloud (OTLP v4 + ClickHouse v4.78).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "Optional specific run_id to sync; omit to sync all runs"},
                "sync_prompts": {"type": "boolean", "default": False, "description": "Sync the 6 subagents + 11 skills to Langfuse Prompt Management v2 & Skills BETA"},
            },
        },
    },
    {
        "name": "pony_langfuse_run_experiment",
        "description": "Run a <1.5s deterministic benchmark experiment across the `pony-ultra-golden-fixtures` dataset and publish OTLP v4 Traces + Scores to Langfuse Pro Cloud.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dataset_name": {"type": "string", "default": "pony-ultra-golden-fixtures"},
                "experiment_name": {"type": "string", "default": f"v{__version__}-otel-v4-verified"},
            },
        },
    },
    {
        "name": "pony_langfuse_query_metrics",
        "description": "Query live OTLP v4 Observations, Pre/Post-Match Scores, Prompts, Skills BETA, and Dataset status from Langfuse Pro Cloud ClickHouse.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 15},
            },
        },
    },
    {
        "name": "pony_langfuse_ensure_score_configs",
        "description": "Ensure numeric, categorical, and boolean score configs exist in Langfuse Pro Cloud for all PONY-ULTRA 3.6 scores.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "force": {"type": "boolean", "default": False, "description": "Force re-creation/verification of score configs"},
            },
        },
    },
    {
        "name": "pony_langfuse_flush_outbox",
        "description": "Flush pending offline Langfuse ingestion events from outbox to Langfuse Pro Cloud.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "max_items": {"type": "integer", "default": 50, "description": "Maximum outbox records to flush"},
            },
        },
    },
    {
        "name": "pony_langfuse_query_metrics_v2",
        "description": "Query v2 daily and hourly ingestion metrics from Langfuse Pro Cloud API.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_days": {"type": "integer", "default": 7, "description": "Number of past days to query metrics for"},
            },
        },
    },
]


def validate_bundle_dict(bundle: Dict[str, Any]) -> Dict[str, Any]:
    from pony_engine.hypergraph_db import VALID_EPISTEMIC_STATUS, resolve_market_graph_support
    from scripts.hook_gate import (
        _PROJECTED_STARTER_STATUSES,
        _UNAVAILABLE_PLAYER_STATUSES,
        _build_bundle_graph_support_map,
        _collect_bundle_hygiene_warnings,
        _evaluate_monotonic_groups,
        _extract_bundle_nodes_edges,
        _extract_coach_name,
        _find_forbidden_period_keyword,
        _is_referee_confirmed_state,
        _is_valid_player_role,
        _normalize_monotonic_subject,
        _resolve_player_target,
        _validate_not_offered_categories,
        _validate_offer_structure,
        _validate_player_profiles_list,
        compute_reasoning_completeness_audit,
    )

    catalog_by_id = _get_symbol("CATALOG_BY_ID")
    forbidden_mkt_kws = _get_symbol("FORBIDDEN_MARKET_KEYWORDS")
    period_allowed_fn = _get_symbol("is_period_allowed")
    temporal_ctx_fn = _get_symbol("compute_temporal_context")

    errors: List[str] = []
    warnings: List[str] = []

    for req_key in ("fixture_id", "home_params", "away_params", "offers"):
        if req_key not in bundle:
            errors.append(f"Missing required top-level key: '{req_key}'")

    nodes, edges = _extract_bundle_nodes_edges(bundle)
    node_ids = {n.get("node_id") for n in nodes if isinstance(n, dict)}

    for idx, n in enumerate(nodes):
        if not isinstance(n, dict):
            continue
        etag = str(n.get("epistemic_tag") or n.get("epistemic_status") or "EXTRACTED").upper()
        if etag not in VALID_EPISTEMIC_STATUS:
            errors.append(f"Node '{n.get('node_id', idx)}' has invalid epistemic_tag '{etag}'")

    for idx, edge in enumerate(edges):
        if not isinstance(edge, dict):
            continue
        src = edge.get("source") or edge.get("source_node_id")
        tgt = edge.get("target") or edge.get("target_node_id")
        etag = str(edge.get("epistemic_tag") or edge.get("epistemic_status") or "EXTRACTED").upper()
        if etag not in VALID_EPISTEMIC_STATUS:
            errors.append(f"Edge #{idx} has invalid epistemic_tag '{etag}'")
        if src and node_ids and src not in node_ids and not str(src).startswith("mkt_"):
            warnings.append(f"Edge #{idx} source '{src}' not declared in nodes[]")
        if not tgt:
            errors.append(f"Edge #{idx} missing target")

    edge_support_map = _build_bundle_graph_support_map(nodes, edges)

    h_params = bundle.get("home_params") or {}
    a_params = bundle.get("away_params") or {}
    h_raw = h_params.get("player_profiles")
    a_raw = a_params.get("player_profiles")
    if h_raw is None:
        h_raw = []
    if a_raw is None:
        a_raw = []
    if not isinstance(h_raw, (list, dict)) or not isinstance(a_raw, (list, dict)):
        errors.append("home_params/away_params 'player_profiles' must be a list or dict")
        h_raw = h_raw if isinstance(h_raw, (list, dict)) else []
        a_raw = a_raw if isinstance(a_raw, (list, dict)) else []
    explicit_roles_present = True
    for prof_container in (h_raw, a_raw):
        items = prof_container if isinstance(prof_container, list) else (list(prof_container.values()) if isinstance(prof_container, dict) else [])
        for p_item in items:
            if isinstance(p_item, dict) and not _is_valid_player_role(p_item.get("role")):
                explicit_roles_present = False
                break
        if not explicit_roles_present:
            break
    if not explicit_roles_present:
        warnings.append("One or more player_profiles omitted explicit 'role'; reconciled from graph/lineup where possible")

    prof_errors, prof_warnings = _validate_player_profiles_list(
        h_raw,
        a_raw,
        nodes=nodes,
        edges=edges,
        set_piece_info=bundle.get("set_piece_gate") or bundle.get("set_piece_audit"),
        home_name=str(h_params.get("name") or "Home"),
        away_name=str(a_params.get("name") or "Away"),
    )
    errors.extend(prof_errors)
    warnings.extend(prof_warnings)

    no_errors, no_warnings, cat_cov_meta = _validate_not_offered_categories(bundle)
    errors.extend(no_errors)
    warnings.extend(no_warnings)
    warnings.extend(_collect_bundle_hygiene_warnings(bundle))

    t_clock = bundle.get("temporal_clock") if isinstance(bundle.get("temporal_clock"), dict) else {}
    raw_ko = bundle.get("kickoff_utc") if bundle.get("kickoff_utc") is not None else t_clock.get("kickoff_utc")
    ko_clean = (
        str(raw_ko).strip()
        if raw_ko is not None and str(raw_ko).strip().upper() not in ("", "NONE", "NULL", "UNSPECIFIED")
        else None
    )
    hours_to_ko: Optional[float] = None
    temporal_regime = "STANDARD_PRE_MATCH"
    if ko_clean:
        as_of_arg = (
            bundle.get("as_of_utc")
            or t_clock.get("as_of_utc")
            or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        )
        t_ctx = temporal_ctx_fn(str(as_of_arg), ko_clean)
        temporal_regime = str(t_ctx.get("temporal_regime") or "STANDARD_PRE_MATCH")
        raw_h_ko = t_ctx.get("hours_to_kickoff")
        if isinstance(raw_h_ko, (int, float)):
            hours_to_ko = float(raw_h_ko)
    outside_xi_window = bool(hours_to_ko is not None and hours_to_ko > 1.25)

    h_profiles = (
        {str(p.get("player") or p.get("player_name") or p.get("name") or "").strip() for p in h_raw if isinstance(p, dict)}
        if isinstance(h_raw, list)
        else {str(v.get("player") or k).strip() if isinstance(v, dict) else str(k).strip() for k, v in (h_raw or {}).items()}
    )
    a_profiles = (
        {str(p.get("player") or p.get("player_name") or p.get("name") or "").strip() for p in a_raw if isinstance(p, dict)}
        if isinstance(a_raw, list)
        else {str(v.get("player") or k).strip() if isinstance(v, dict) else str(k).strip() for k, v in (a_raw or {}).items()}
    )
    all_profiles = {p for p in (h_profiles | a_profiles) if p}
    unconfirmed_starters = set()
    unavailable_players: Dict[str, str] = {}
    targeted_unconfirmed_starters = set()
    premature_confirmed_starters: List[str] = []
    has_team_without_confirmed_starters = False

    def _classify_profile_starter(p_disp: str, p_dict: Dict[str, Any]) -> bool:
        status_u = str(p_dict.get("status") or "").strip().upper()
        if status_u in _UNAVAILABLE_PLAYER_STATUSES:
            if p_disp:
                unavailable_players[p_disp] = status_u
                unconfirmed_starters.add(p_disp)
            return False
        sc_val = p_dict.get("starter_confirmed")
        sp_val = p_dict.get("starter_projected")
        if sc_val is True:
            if outside_xi_window:
                premature_confirmed_starters.append(p_disp or "?")
            return True
        if sc_val is False or sp_val is False:
            try:
                exp_min = float(p_dict.get("expected_minutes") or 0.0)
            except (TypeError, ValueError):
                exp_min = 0.0
            if outside_xi_window and sp_val is not False and status_u in _PROJECTED_STARTER_STATUSES and exp_min >= 55.0:
                return True
            if p_disp:
                unconfirmed_starters.add(p_disp)
            return False
        return True

    for prof_container in (h_raw, a_raw):
        if isinstance(prof_container, list) and prof_container:
            has_confirmed_starter = False
            for p in prof_container:
                if isinstance(p, dict):
                    p_disp = str(p.get("player") or p.get("player_name") or p.get("name") or "").strip()
                    if _classify_profile_starter(p_disp, p):
                        has_confirmed_starter = True
            if not has_confirmed_starter:
                has_team_without_confirmed_starters = True
        elif isinstance(prof_container, dict) and prof_container:
            has_confirmed_starter = False
            for p_name, p_data in prof_container.items():
                if isinstance(p_data, dict):
                    p_disp = str(p_data.get("player") or p_data.get("player_name") or p_data.get("name") or p_name).strip()
                    if _classify_profile_starter(p_disp, p_data):
                        has_confirmed_starter = True
            if not has_confirmed_starter:
                has_team_without_confirmed_starters = True

    if premature_confirmed_starters:
        warnings.append(
            f"starter_confirmed=True declared outside OFFICIAL_XI_WINDOW (hours_to_kickoff={hours_to_ko}h > 1.25h, regime={temporal_regime}): {premature_confirmed_starters[:6]}"
        )

    orphan_offers: List[str] = []
    seen_sel_keys = set()
    monotonic_groups: Dict[Any, List[Any]] = {}
    has_discipline_offers = False
    has_player_offers = False

    for idx, offer in enumerate(bundle.get("offers", [])):
        if not isinstance(offer, dict):
            errors.append(f"Offer #{idx} is not a valid JSON object")
            continue
        sel_key = str(offer.get("selection_key", f"offer_{idx}"))
        if sel_key in seen_sel_keys:
            errors.append(f"Duplicate selection_key '{sel_key}' in offers[]")
        seen_sel_keys.add(sel_key)

        offer_status = str(offer.get("offer_status", "AVAILABLE")).strip().upper()
        if offer_status in ("NOT_OFFERED_VERIFIED", "NOT_OFFERED", "UNAVAILABLE"):
            continue

        cat_id = str(offer.get("category_id", "")).zfill(2)
        spec = catalog_by_id.get(cat_id)
        raw_settle = offer.get("settlement_period")
        raw_period = offer.get("period")
        if raw_settle and raw_period:
            period = str(raw_period) if not period_allowed_fn(str(raw_period)) else str(raw_settle)
        else:
            period = str(raw_settle or raw_period or "FT_90")
        target = str(offer.get("target", ""))
        direction = str(offer.get("direction", "")).strip().lower()

        if cat_id in ("09", "10", "26", "27", "28"):
            has_discipline_offers = True
        if cat_id in ("17", "24"):
            has_player_offers = True

        if cat_id not in catalog_by_id:
            errors.append(f"Offer '{sel_key}' has invalid category_id '{cat_id}' (must be 01..40)")
        if (
            not period_allowed_fn(period)
            or (raw_period and not period_allowed_fn(str(raw_period)))
            or _find_forbidden_period_keyword(sel_key, extra_keywords=forbidden_mkt_kws) is not None
        ):
            errors.append(f"Offer '{sel_key}' violates FT_90 invariant (period='{raw_period or period}')")

        if cat_id in catalog_by_id:
            struct_err = _validate_offer_structure(
                offer,
                sel_key,
                cat_id,
                home_name=str(h_params.get("name") or ""),
                away_name=str(a_params.get("name") or ""),
            )
            if struct_err:
                errors.append(struct_err)

        # P-03: Evaluate offer.get("player_name") or offer.get("target")
        candidate_player = offer.get("player_name") or offer.get("target") or ""
        if str(candidate_player).strip().lower() in ("home", "away", "local", "visitante", "match"):
            candidate_player = offer.get("player_name") or ""

        canon_p = ""
        if cat_id in ("17", "24"):
            if not all_profiles:
                errors.append(
                    f"Player offer '{sel_key}' (Cat {cat_id}) requires non-empty 'player_profiles' in home_params/away_params"
                )
            elif not candidate_player:
                errors.append(f"Player offer '{sel_key}' (Cat {cat_id}) does not specify a valid player in 'player_name' or 'target'")
            else:
                ok_p, msg_p, canon_p = _resolve_player_target(candidate_player, all_profiles, aliases=bundle.get("player_aliases"))
                if not ok_p:
                    errors.append(f"Player offer '{sel_key}' references player '{candidate_player}': {msg_p}")
                elif canon_p:
                    if canon_p in unavailable_players:
                        targeted_unconfirmed_starters.add(canon_p)
                        warnings.append(
                            f"Player offer '{sel_key}' targets unavailable player '{canon_p}' (status={unavailable_players[canon_p]})"
                        )
                    elif canon_p in unconfirmed_starters:
                        targeted_unconfirmed_starters.add(canon_p)
                        warnings.append(f"Player offer '{sel_key}' targets unconfirmed starter '{canon_p}' (starter_confirmed=False)")
        elif cat_id == "25" and all_profiles:
            cand_gk = candidate_player or offer.get("goalkeeper_name") or ""
            if cand_gk:
                ok_gk, _, c_gk = _resolve_player_target(cand_gk, all_profiles, aliases=bundle.get("player_aliases"))
                if ok_gk and c_gk:
                    canon_p = c_gk
                    if canon_p in unavailable_players:
                        targeted_unconfirmed_starters.add(canon_p)
                        warnings.append(
                            f"GK offer '{sel_key}' (Cat 25) targets unavailable goalkeeper '{canon_p}' (status={unavailable_players[canon_p]})"
                        )
                    elif canon_p in unconfirmed_starters:
                        warnings.append(f"GK offer '{sel_key}' (Cat 25) targets unconfirmed starter '{canon_p}' (starter_confirmed=False)")
        if cat_id in ("17", "24", "25"):
            if offer.get("dnp_rule_verified") is False:
                errors.append(f"Player/GK offer '{sel_key}' has explicit dnp_rule_verified=False")
            elif offer.get("dnp_rule_verified") is None and (
                cat_id in ("17", "24")
                or (cat_id == "25" and bool(canon_p or offer.get("player_name") or offer.get("goalkeeper_name")))
            ):
                warnings.append(f"Player/GK offer '{sel_key}' (Cat {cat_id}) omitted explicit dnp_rule_verified=True")
            if cat_id == "25" and not offer.get("player_name") and target.lower() in ("home", "away", "local", "visitante", "match"):
                warnings.append(f"GK saves offer '{sel_key}' (Cat 25) should specify 'player_name' for the goalkeeper")

        line_val = offer.get("line")
        odds_val = offer.get("odds_decimal")
        if odds_val is not None and not offer.get("is_synthetic_benchmark"):
            import math as _math

            if isinstance(odds_val, bool):
                errors.append(f"Offer '{sel_key}' has invalid boolean odds_decimal={odds_val!r} (must be finite float > 1.0)")
            else:
                try:
                    f_odds_chk = float(odds_val)
                    if not _math.isfinite(f_odds_chk) or f_odds_chk <= 1.0:
                        errors.append(f"Offer '{sel_key}' has invalid odds_decimal={odds_val!r} (must be finite float > 1.0)")
                except (TypeError, ValueError):
                    errors.append(f"Offer '{sel_key}' has non-numeric odds_decimal={odds_val!r} (must be finite float > 1.0)")
        if (
            spec
            and line_val is not None
            and odds_val is not None
            and direction in ("over", "under")
            and not offer.get("is_synthetic_benchmark")
        ):
            try:
                f_line = float(line_val)
                f_odds = float(odds_val)
                parent_cat = spec.parent_category_id if spec.parent_category_id else cat_id
                subj_key = _normalize_monotonic_subject(cat_id, parent_cat, target, canon_p=canon_p, offer=offer)
                prov_key = str(offer.get("provider") or offer.get("bookmaker") or "").strip().lower()
                grp_key = (parent_cat, subj_key, direction)
                monotonic_groups.setdefault(grp_key, []).append((f_line, f_odds, sel_key, prov_key))
            except (TypeError, ValueError):
                pass

        if not offer.get("is_synthetic_benchmark"):
            resolved_pname = str(canon_p or offer.get("player_name") or offer.get("goalkeeper_name") or "")
            if not edge_support_map or resolve_market_graph_support(
                sel_key=sel_key,
                cat_id=cat_id,
                target=target,
                direction=direction,
                family=spec.family if spec else "",
                graph_map=edge_support_map,
                line=line_val,
                player_name=resolved_pname or None,
            ) is None:
                orphan_offers.append(sel_key)

    mono_errs, mono_warns = _evaluate_monotonic_groups(monotonic_groups, spanish_errors=False)
    errors.extend(mono_errs)
    warnings.extend(mono_warns)

    if orphan_offers:
        warnings.append(
            f"{len(orphan_offers)} offer(s) have 0 incoming causal_edges (will receive Graph Orphan penalty in K1): {orphan_offers[:6]}"
        )

    all_epistemic = [n for n in nodes if isinstance(n, dict)] + [e for e in edges if isinstance(e, dict)]
    if all_epistemic:
        ext_cnt = sum(
            1
            for x in all_epistemic
            if str(x.get("epistemic_tag") or x.get("epistemic_status") or "EXTRACTED").upper() in ("EXTRACTED", "CALCULATED")
        )
        epistemic_extracted_ratio = round(ext_cnt / len(all_epistemic), 4)
    else:
        epistemic_extracted_ratio = 1.0

    has_conf_ref, explicit_unconf_ref = _is_referee_confirmed_state(bundle)
    referee_ok = bool(
        not explicit_unconf_ref
        and (
            has_conf_ref
            or (
                not has_discipline_offers
                and h_params.get("referee_discipline_multiplier") is not None
                and a_params.get("referee_discipline_multiplier") is not None
            )
        )
    )
    has_rest_signal = (
        h_params.get("rest_days") is not None
        or a_params.get("rest_days") is not None
        or h_params.get("matches_21d") is not None
        or a_params.get("matches_21d") is not None
        or any(
            any(k in (str(n.get("node_id", "")) + " " + str(n.get("label", ""))).upper() for k in ("REST", "DESCANSO", "FATIG", "CALENDAR", "21D", "ROTAC"))
            for n in nodes
            if isinstance(n, dict)
        )
    )
    h_sample_raw = h_params.get("sample_n")
    a_sample_raw = a_params.get("sample_n")
    h_coach = _extract_coach_name(h_params, bundle, "home")
    a_coach = _extract_coach_name(a_params, bundle, "away")
    h_tenure = h_params.get("coach_tenure_matches")
    a_tenure = a_params.get("coach_tenure_matches")
    coach_names_ok = (
        (h_coach is None or (bool(h_coach) and h_coach.upper() != "DT_UNCONFIRMED"))
        and (a_coach is None or (bool(a_coach) and a_coach.upper() != "DT_UNCONFIRMED"))
    )
    coach_tenure_ok = (
        (h_tenure is None or int(h_tenure) >= 4)
        and (a_tenure is None or int(a_tenure) >= 4)
    )
    if not coach_names_ok:
        warnings.append("Missing or unconfirmed 'coach' in home_params/away_params")
    if not coach_tenure_ok:
        warnings.append("coach_tenure_matches < 4: sample robustness degraded")
    coach_sample_ok = (
        h_sample_raw is not None
        and a_sample_raw is not None
        and int(h_sample_raw) >= 4
        and int(a_sample_raw) >= 4
        and coach_names_ok
        and coach_tenure_ok
    )
    h_xg = h_params.get("expected_xg")
    a_xg = a_params.get("expected_xg")
    h_gl = h_params.get("expected_goals")
    a_gl = a_params.get("expected_goals")
    xg_divergence_warn = False
    if h_xg is not None and h_gl is not None and abs(float(h_xg) - float(h_gl)) >= 0.65:
        xg_divergence_warn = True
        warnings.append(
            f"Home xG divergence ({float(h_xg):.2f} xG vs {float(h_gl):.2f} G): inst_07 adaptive 75/25 blend active"
        )
    if a_xg is not None and a_gl is not None and abs(float(a_xg) - float(a_gl)) >= 0.65:
        xg_divergence_warn = True
        warnings.append(
            f"Away xG divergence ({float(a_xg):.2f} xG vs {float(a_gl):.2f} G): inst_07 adaptive 75/25 blend active"
        )
    player_role_audit_ok = True
    for prof_container in (h_raw, a_raw):
        items = prof_container if isinstance(prof_container, list) else (list(prof_container.values()) if isinstance(prof_container, dict) else [])
        for p_item in items:
            if isinstance(p_item, dict) and not _is_valid_player_role(p_item.get("role")):
                player_role_audit_ok = False
                break
        if not player_role_audit_ok:
            break
    deep_dive_5_pillars = {
        "coach_sample_ok": coach_sample_ok,
        "starters_ok": (
            len(targeted_unconfirmed_starters) == 0
            and not has_team_without_confirmed_starters
            and not premature_confirmed_starters
            and not (has_player_offers and not all_profiles)
        ),
        "rest_21d_ok": bool(has_rest_signal),
        "referee_ok": referee_ok,
        "xg_block_ok": (h_xg is not None and a_xg is not None),
        "xg_divergence_warn": xg_divergence_warn,
        "player_role_audit_ok": player_role_audit_ok,
    }

    reasoning_audit = compute_reasoning_completeness_audit(
        bundle,
        orphan_offers_count=len(orphan_offers),
        unknown_categories_count=len(cat_cov_meta["unknown_categories"]),
        offered_categories_count=len(cat_cov_meta["offered_categories"]),
        not_offered_verified_count=len(cat_cov_meta["not_offered_verified_categories"]),
        epistemic_extracted_ratio=epistemic_extracted_ratio,
    )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "offers_count": len(bundle.get("offers", [])),
        "player_profiles_count": {"home": len(h_profiles), "away": len(a_profiles), "total": len(all_profiles)},
        "nodes_count": len(nodes),
        "edges_count": len(edges),
        "orphan_offers_count": len(orphan_offers),
        "offered_categories_count": len(cat_cov_meta["offered_categories"]),
        "not_offered_verified_categories_count": len(cat_cov_meta["not_offered_verified_categories"]),
        "unknown_categories_count": len(cat_cov_meta["unknown_categories"]),
        "epistemic_extracted_ratio": epistemic_extracted_ratio,
        "deep_dive_5_pillars": deep_dive_5_pillars,
        "reasoning_coefficient": reasoning_audit["reasoning_coefficient"],
        "reasoning_grade": reasoning_audit["reasoning_grade"],
        "lazy_agent_flags": reasoning_audit["lazy_agent_flags"],
        "reasoning_dimensions": reasoning_audit["dimensions"],
    }


def _close_db_quietly(inst: Any) -> None:
    if inst is None:
        return
    close_fn = getattr(inst, "close", None)
    if callable(close_fn):
        try:
            close_fn()
        except Exception:
            pass


def handle_tool_call(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    _ensure_fresh_engine_modules()
    _db_instance: Optional[Any] = None
    _opened_dbs: List[Any] = []

    def get_db() -> Any:
        nonlocal _db_instance
        if _db_instance is None:
            db_cls = _get_symbol("PonyHypergraphDB")
            _db_instance = db_cls()
            _opened_dbs.append(_db_instance)
        return _db_instance

    def _open_db_ro() -> Any:
        import inspect
        import sqlite3

        db_cls = _get_symbol("PonyHypergraphDB")
        inst: Any = None
        try:
            sig = inspect.signature(db_cls.__init__)
            if "read_only" in sig.parameters:
                inst = db_cls(read_only=True)
                _opened_dbs.append(inst)
                return inst
        except (TypeError, ValueError, FileNotFoundError, sqlite3.OperationalError):
            pass
        try:
            inst = db_cls(read_only=True)
        except (TypeError, FileNotFoundError, sqlite3.OperationalError):
            inst = db_cls()
        _opened_dbs.append(inst)
        return inst

    try:
        if name == "pony_init_run":
            init_kwargs: Dict[str, Any] = {
                "home_team": args["home"],
                "away_team": args["away"],
                "competition": args.get("competition", "PENDING_VERIFICATION"),
                "season": args.get("season", "2026/27"),
                "kickoff_utc": args.get("kickoff_utc"),
                "seed": int(args.get("seed", 42)),
            }
            if args.get("as_of_utc"):
                init_kwargs["as_of_utc"] = args["as_of_utc"]
            info = get_db().init_fixture_and_run(**init_kwargs)
            run_dir = BASE_DIR / "runs" / info["run_id"]
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "0_fixture.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
            return info

        if name == "pony_temporal_check":
            temporal_ctx_fn = _get_symbol("compute_temporal_context")
            as_of = args.get("as_of_utc") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            return temporal_ctx_fn(as_of, args.get("kickoff_utc"))

        if name == "pony_validate_bundle":
            p = Path(args["bundle_path"])
            if not p.exists():
                return {"valid": False, "errors": [f"File not found: {p}"]}
            bundle = json.loads(p.read_text(encoding="utf-8"))
            return validate_bundle_dict(bundle)

        if name == "pony_query_hypergraph":
            fid = args.get("fixture_id")
            rid = args.get("run_id")
            nid = args.get("node_id")
            top_k = int(args.get("top_k", 5))
            db = _open_db_ro()
            out: Dict[str, Any] = {
                "active_instincts": db.get_active_instincts(),
                "recent_runs": db.list_runs(limit=5),
            }
            if fid:
                out["god_nodes"] = db.compute_god_nodes(fid, top_k=top_k, run_id=rid)
            if fid and rid:
                out["sheaf_contradictions"] = db.detect_sheaf_contradictions(fid, rid)
                out["market_graph_support"] = db.compute_market_graph_support(fid, rid)
            if fid and nid:
                out["node_explanation"] = db.explain_node(fid, nid, run_id=rid)
            return out

        if name == "pony_run_pipeline":
            run_id = args["run_id"]
            run_dir = BASE_DIR / "runs" / run_id
            bundle_path = Path(args["input_bundle_path"]) if args.get("input_bundle_path") else (run_dir / "input_bundle.json")
            import argparse as _ap
            import io
            from contextlib import redirect_stdout
            from pony_engine.cli import cmd_run_pipeline

            env_db = os.environ.get("PONY_DB_PATH", "").strip()
            rid_low = str(run_id).strip().lower()
            is_test_or_bench = (
                rid_low.startswith(("test_", "bench_"))
                or "_test" in rid_low
                or "_bench" in rid_low
            )
            try:
                in_workspace = bundle_path.resolve().is_relative_to(BASE_DIR.resolve())
            except Exception:
                in_workspace = False
            if "update_workspace_graph" in args and args["update_workspace_graph"] is not None:
                upd_ws_graph = bool(args["update_workspace_graph"])
            else:
                upd_ws_graph = (not env_db) and (not is_test_or_bench) and in_workspace

            buf = io.StringIO()
            ns = _ap.Namespace(
                run_id=run_id,
                input_bundle=str(bundle_path),
                full_json=False,
                no_langfuse=bool(args.get("no_langfuse", False)),
                update_workspace_graph=upd_ws_graph,
            )
            with redirect_stdout(buf):
                cmd_run_pipeline(ns)
            return {"run_id": run_id, "rtk_compact_digest": buf.getvalue()}

        if name == "pony_post_mortem":
            payload = json.loads(Path(args["post_mortem_file"]).read_text(encoding="utf-8"))
            res = record_post_mortem_and_dream(
                db=get_db(),
                fixture_id=payload["fixture_id"],
                run_id=payload["run_id"],
                actual_metrics=payload.get("actual_metrics", {}),
                evaluated_outcomes=payload.get("evaluated_outcomes", []),
                new_lessons=payload.get("new_lessons", []),
            )
            res["langfuse_post_mortem"] = ingest_post_mortem_scores(
                run_id=payload["run_id"],
                fixture_id=payload["fixture_id"],
                calibration_res=res,
                evaluated_outcomes=payload.get("evaluated_outcomes", []),
            )
            return res

        if name == "pony_langfuse_sync_run":
            if args.get("sync_prompts"):
                return {
                    "prompts": sync_prompts_to_langfuse(force=True),
                    "skills": sync_skills_to_langfuse(force=True),
                }
            rid = args.get("run_id")
            if rid:
                r_dir = BASE_DIR / "runs" / rid
                master = json.loads((r_dir / "7_master_receipt.json").read_text(encoding="utf-8"))
                bundle = json.loads((r_dir / "input_bundle.json").read_text(encoding="utf-8")) if (r_dir / "input_bundle.json").exists() else None
                return sync_run_to_langfuse(master, bundle=bundle)
            synced_list = []
            for r_dir in sorted((BASE_DIR / "runs").iterdir()):
                if r_dir.is_dir() and not r_dir.name.startswith("test_") and (r_dir / "7_master_receipt.json").exists():
                    master = json.loads((r_dir / "7_master_receipt.json").read_text(encoding="utf-8"))
                    bundle = json.loads((r_dir / "input_bundle.json").read_text(encoding="utf-8")) if (r_dir / "input_bundle.json").exists() else None
                    s_res = sync_run_to_langfuse(master, bundle=bundle)
                    synced_list.append({"run_id": master["run_id"], "synced": s_res.get("synced"), "trace_id": s_res.get("trace_id")})
            return {"synced_count": len(synced_list), "runs": synced_list}

        if name == "pony_langfuse_run_experiment":
            return run_langfuse_dataset_experiment(
                dataset_name=args.get("dataset_name", "pony-ultra-golden-fixtures"),
                experiment_name=args.get("experiment_name", f"v{__version__}-otel-v4-verified"),
            )

        if name == "pony_langfuse_query_metrics":
            return query_langfuse_metrics(limit=int(args.get("limit", 15)))

        if name == "pony_langfuse_ensure_score_configs":
            import pony_engine.langfuse_bridge as lf
            fn = getattr(lf, "ensure_score_configs", None)
            if callable(fn):
                return fn(force=bool(args.get("force", False)))
            return {"status": "NOT_IMPLEMENTED_YET", "message": "ensure_score_configs pending in langfuse_bridge"}

        if name == "pony_langfuse_flush_outbox":
            import pony_engine.langfuse_bridge as lf
            fn = getattr(lf, "flush_outbox", None)
            if callable(fn):
                return fn(max_items=int(args.get("max_items", 50)))
            return {"status": "NOT_IMPLEMENTED_YET", "message": "flush_outbox pending in langfuse_bridge"}

        if name == "pony_langfuse_query_metrics_v2":
            import pony_engine.langfuse_bridge as lf
            fn = getattr(lf, "query_langfuse_metrics_v2", None)
            if callable(fn):
                return fn(from_days=int(args.get("from_days", 7)))
            return {"status": "NOT_IMPLEMENTED_YET", "message": "query_langfuse_metrics_v2 pending in langfuse_bridge"}

        raise ValueError(f"Unknown tool: {name}")
    finally:
        for db_obj in _opened_dbs:
            _close_db_quietly(db_obj)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure") and not hasattr(sys.stdout, "getvalue"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdin, "reconfigure") and not hasattr(sys.stdin, "getvalue"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")

    sentry_inited = False

    def _ensure_mcp_sentry() -> Any:
        nonlocal sentry_inited
        from pony_engine import sentry_telemetry as _st

        if not sentry_inited:
            _st.init_sentry(component="mcp_server")
            sentry_inited = True
        return _st

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue

        method = req.get("method", "")
        req_id = req.get("id")

        if req_id is None:
            continue

        try:
            if method == "initialize":
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "pony-ultra-mcp", "version": __version__},
                    },
                }
            elif method == "tools/list":
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"tools": TOOLS_SCHEMA},
                }
            elif method == "tools/call":
                params = req.get("params", {})
                t_name = params.get("name", "")
                t_args = params.get("arguments", {}) or {}
                st = _ensure_mcp_sentry()
                try:
                    conv_id = str(
                        t_args.get("run_id")
                        or t_args.get("fixture_id")
                        or t_args.get("dataset_name")
                        or "mcp-session"
                    )
                    with st.start_sentry_transaction(op="mcp.tool", name=f"mcp.{t_name}"):
                        with st.start_sentry_agent_span(
                            agent_name="pony-ultra-mcp",
                            conversation_id=conv_id,
                            description=f"MCP invocation {t_name}",
                        ):
                            with st.start_sentry_tool_span(
                                tool_name=t_name,
                                agent_name="pony-ultra-mcp",
                                conversation_id=conv_id,
                                description=f"MCP tool {t_name}",
                            ):
                                res_obj = handle_tool_call(t_name, t_args)
                    st.flush_sentry(timeout=0.35)
                    text_out = (
                        res_obj["rtk_compact_digest"]
                        if isinstance(res_obj, dict) and "rtk_compact_digest" in res_obj
                        else json.dumps(res_obj, indent=2, ensure_ascii=False)
                    )
                    resp = {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": text_out}],
                            "isError": False,
                        },
                    }
                except Exception as exc:
                    st.capture_sentry_exception(exc, component="mcp_server", tags={"mcp.tool": str(t_name)})
                    st.flush_sentry(timeout=0.35)
                    resp = {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": f"Error in {t_name}: {exc}"}],
                            "isError": True,
                        },
                    }
            elif method == "ping":
                resp = {"jsonrpc": "2.0", "id": req_id, "result": {}}
            else:
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                }
        except Exception as exc:
            st = _ensure_mcp_sentry()
            st.capture_sentry_exception(exc, component="mcp_server", tags={"mcp.method": str(method)})
            st.flush_sentry(timeout=0.35)
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": f"Internal RPC error in {method}: {exc}"},
            }

        sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
        sys.stdout.flush()

    if sentry_inited:
        from pony_engine import sentry_telemetry as _st_eof

        _st_eof.flush_sentry(timeout=0.5)


if __name__ == "__main__":
    main()
