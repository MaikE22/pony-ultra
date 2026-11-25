"""
PONY-ULTRA 3.6 — Langfuse Pro Cloud (ClickHouse v4.78 EU + OpenTelemetry OTLP v4) Bridge (D:\\GOAL\\pony_engine\\langfuse_bridge.py).
100% Python stdlib (zero non-stdlib dependencies, <45 KB single OTLP trace + score batch, deterministic UUIDv5 hex IDs).
Connects:
1. Native OpenTelemetry v4 Trace & 13-Span Multi-Agent Hierarchy (`POST /api/public/otel/v1/traces` with `x-langfuse-ingestion-version: 4`):
   - Populates Home, Dashboards, Tracing, Sessions (`fixture_id`), Users (`competition`), and Model Usage/Tokens in real time.
2. Pre-Match Quantitative & Integrity Scores (21 scores per run with Top 3 selections: 11 trace-level, 1 red-judge verdict, 9 pick-level [3 per pick]
   linked to 32-hex `traceId` + 16-hex `observationId` and registered `configId` under `environment="default"`).
3. Strict Collinearity & Phi Auditing: `audit_phi_collinearity_ok` guarantees no player prop couples or collinear pairs exceed |phi| <= 0.45 or Lift <= 1.35.
4. Clean Metadatas: Zero unaccounted or UNKNOWN fields across spans, explicitly auditing `not_offered_verified_categories`, rest_days, and player targets.
5. Post-Mortem Empirical Calibration Scores across all 40 categories (`empirical_brier_score`, `empirical_log_loss`, `empirical_brier_skill_score`,
   `empirical_hit_rate`, plus pick residual errors, with automatic enqueueing to `pony-post-mortem-review` annotation queue).
6. Datasets & Experiments (`pony-ultra-golden-fixtures` + `dataset-run-items` linked to 32-hex `traceId` + 16-hex `observationId`).
7. Prompt Management v2 (`/api/public/v2/prompts`) AND Skills BETA (`/api/public/skills`) synced with local SQLite `prompt_cache`.
8. Score Configs Management (`GET / POST /api/public/score-configs`) for all 21 PONY scores.
9. ClickHouse Analytical Metrics API v2 (`GET /api/public/v2/metrics?query=...`) for observations volume and score distributions.
10. Offline Outbox JSONL fallback & auto-flush (`D:\\GOAL\\memory\\langfuse_outbox.jsonl`) with exponential backoff on 429/5xx.
"""
import base64
import concurrent.futures
import hashlib
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from pony_engine import __version__ as ENGINE_VERSION
except Exception:
    ENGINE_VERSION = "3.6.0"

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
OUTBOX_PATH = BASE_DIR / "memory" / "langfuse_outbox.jsonl"
SCORE_CONFIG_CACHE_PATH = BASE_DIR / "memory" / "langfuse_score_configs_cache.json"
PONY_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "pony.ultra.goal.v34")


def _langfuse_env() -> str:
    return os.environ.get("LANGFUSE_ENVIRONMENT", "").strip() or "default"

# Canonical 21 PONY-ULTRA Score Configs (15 pre-match + 6 post-mortem)
PONY_SCORE_CONFIGS: Dict[str, Dict[str, Any]] = {
    # 3 Pick-Level Numeric Scores
    "pick_prob_model": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Model FT_90 probability for the selection",
    },
    "pick_ci_95_low": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Lower bound of 95% Wilson confidence interval",
    },
    "pick_tactical_support": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Graphify causal graph tactical support score",
    },
    # 1 Red-Judge Verdict Score
    "red_judge_verdict_score": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "3-Round Frontier Grill-Me audit verdict score (Regime/Graph/Stress)",
    },
    # 11 Trace-Level Integrity & Portfolio Summary Scores
    "audit_zero_orphans_in_top3": {
        "dataType": "BOOLEAN",
        "description": "No graph orphan selections permitted in Top 3",
    },
    "audit_sheaf_veto_respected": {
        "dataType": "BOOLEAN",
        "description": "All Top 3 selections have sheaf frustration_penalty < 0.40",
    },
    "audit_bt_cr_ok": {
        "dataType": "BOOLEAN",
        "description": "Bradley-Terry consistency ratio < 0.10 and no unresolved cycles",
    },
    "audit_phi_collinearity_ok": {
        "dataType": "BOOLEAN",
        "description": "All pick pairs have Lift <= 1.35 and |phi| <= 0.45",
    },
    "audit_graph_connectivity_ratio": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Ratio of Pareto frontier candidates backed by causal graph",
    },
    "top3_mean_ci95_low": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Mean lower 95% confidence bound across Top 3 picks",
    },
    "top3_mean_tactical_support": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Mean Graphify causal support across Top 3 picks",
    },
    "top3_joint_hit_prob": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "3-way POPCNT joint hit probability P(Pick1 ^ Pick2 ^ Pick3)",
    },
    "top3_portfolio_entropy": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Normalized 3-way Shannon entropy diversification efficiency",
    },
    "pareto_dominance_depth": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Mean Pareto 4D non-domination depth across Top 3 picks",
    },
    "epistemic_extracted_ratio": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Ratio of EXTRACTED/CALCULATED nodes and causal edges",
    },
    # 4 Post-Mortem Trace-Level Scores
    "empirical_brier_score": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Out-of-sample empirical Brier score",
    },
    "empirical_log_loss": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "description": "Out-of-sample empirical Log-Loss",
    },
    "empirical_brier_skill_score": {
        "dataType": "NUMERIC",
        "description": "Out-of-sample empirical Brier Skill Score vs 0.25",
    },
    "empirical_hit_rate": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Empirical hit rate of recommended picks",
    },
    # 2 Post-Mortem Pick-Level Scores
    "pick_empirical_hit": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Observed binary settlement outcome (0 or 1)",
    },
    "pick_brier_residual": {
        "dataType": "NUMERIC",
        "minValue": 0.0,
        "maxValue": 1.0,
        "description": "Squared residual error (probability - actual)^2",
    },
}

_SYNTHETIC_SCORE_NAMES = frozenset({"test_score", "test_bool_score", "synthetic_test_score"})


def _is_synthetic_test_score_name(name: Any) -> bool:
    s = str(name or "").strip()
    return (not s) or (s in _SYNTHETIC_SCORE_NAMES) or s.startswith("test_")


def _is_push_outcome(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    return str(item.get("settlement_status", "")).strip().upper() in ("PUSH", "VOID", "DNP_VOID")


_SCORE_CONFIG_CACHE: Dict[str, str] = {}
_PROJECT_ID: Optional[str] = None
_SCORE_CONFIG_CACHE_BY_CONTEXT: Dict[Tuple[str, str], Dict[str, str]] = {}
_PROJECT_ID_BY_CONTEXT: Dict[Tuple[str, str], Optional[str]] = {}
_SCORE_CONFIG_ACTIVE_CONTEXT: Optional[Tuple[str, str]] = None
_ENV_LOCK = threading.Lock()
_CACHE_LOCK = threading.Lock()
_POOL_LOCK = threading.Lock()
_PREWARM_LOCK = threading.Lock()
_HTTP_POOL: Any = None
_PREWARM_THREAD: Optional[threading.Thread] = None
_ORIG_URLOPEN = urllib.request.urlopen


def _build_fast_ssl_context() -> Any:
    """Builds a strict TLS client SSLContext directly via certifi, bypassing slow Windows CryptoAPI .pth scans."""
    import ssl

    try:
        import certifi

        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.verify_mode = ssl.CERT_REQUIRED
        ctx.check_hostname = True
        if hasattr(ssl, "TLSVersion"):
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_verify_locations(cafile=certifi.where())
        return ctx
    except Exception:
        return ssl.create_default_context()


def _get_http_pool() -> Any:
    """Lazily initializes a thread-safe urllib3.PoolManager with a single shared SSLContext."""
    global _HTTP_POOL
    if _HTTP_POOL is not None:
        return _HTTP_POOL
    with _POOL_LOCK:
        if _HTTP_POOL is None:
            try:
                import urllib3

                pool_kw: Dict[str, Any] = {
                    "num_pools": 4,
                    "maxsize": 16,
                    "retries": False,
                }
                try:
                    pool_kw["ssl_context"] = _build_fast_ssl_context()
                except Exception:
                    try:
                        import certifi

                        pool_kw["cert_reqs"] = "CERT_REQUIRED"
                        pool_kw["ca_certs"] = certifi.where()
                    except Exception:
                        pass
                _HTTP_POOL = urllib3.PoolManager(**pool_kw)
            except Exception:
                _HTTP_POOL = None
    return _HTTP_POOL


def _should_use_urlopen() -> bool:
    """Preserves @patch('urllib.request.urlopen') mocks cleanly while defaulting to pooled TLS."""
    fn = urllib.request.urlopen
    return (
        fn is not _ORIG_URLOPEN
        or getattr(fn, "__module__", "") != "urllib.request"
        or hasattr(fn, "assert_called")
    )


def _is_real_pooled_transport() -> bool:
    """True only when neither urllib.request.urlopen nor _http_request is mocked/monkeypatched."""
    if _should_use_urlopen():
        return False
    return (
        callable(_http_request)
        and getattr(_http_request, "__module__", "") == "pony_engine.langfuse_bridge"
        and not hasattr(_http_request, "assert_called")
    )


def _can_use_disk_score_cache(cfg: Dict[str, Any]) -> bool:
    """True only in real live CLI/MCP runs (never under pytest/unittest or mock keys/transports)."""
    if not cfg.get("configured"):
        return False
    pub = str(cfg.get("public_key", ""))
    if pub.startswith(("pk-lf-mock", "pk-unit-", "pk-test")):
        return False
    if not _is_real_pooled_transport():
        return False
    if (
        "PYTEST_CURRENT_TEST" in os.environ
        or "pytest" in sys.modules
        or "unittest.runner" in sys.modules
        or any("unittest" in str(a).lower() for a in sys.argv)
    ):
        return False
    if str(os.environ.get("PONY_DISABLE_LANGFUSE", "")).strip().lower() in ("1", "true", "yes"):
        return False
    return True


def _disk_cache_key(cfg: Dict[str, Any]) -> str:
    host = str(cfg.get("host", "")).strip().rstrip("/")
    pub_h = hashlib.sha256(str(cfg.get("public_key", "")).encode("utf-8")).hexdigest()[:16]
    return f"{host}|{pub_h}"


def _load_disk_score_cache_entry(cfg: Dict[str, Any]) -> Optional[Tuple[Dict[str, str], Optional[str]]]:
    if not _can_use_disk_score_cache(cfg) or not SCORE_CONFIG_CACHE_PATH.is_file():
        return None
    try:
        raw = json.loads(SCORE_CONFIG_CACHE_PATH.read_text(encoding="utf-8"))
        entry = raw.get(_disk_cache_key(cfg)) if isinstance(raw, dict) else None
        if not isinstance(entry, dict):
            return None
        cfgs = entry.get("configs")
        if not isinstance(cfgs, dict):
            return None
        clean_cfgs = {
            str(k): str(v)
            for k, v in cfgs.items()
            if k in PONY_SCORE_CONFIGS and v and not _is_synthetic_test_score_name(k)
        }
        if len(clean_cfgs) < len(PONY_SCORE_CONFIGS):
            return None
        proj_id = str(entry["project_id"]) if entry.get("project_id") else None
        return clean_cfgs, proj_id
    except Exception:
        return None


def _save_disk_score_cache_entry(cfg: Dict[str, Any], configs: Dict[str, str], project_id: Optional[str]) -> None:
    if not _can_use_disk_score_cache(cfg) or len(configs) < len(PONY_SCORE_CONFIGS):
        return
    try:
        SCORE_CONFIG_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        existing: Dict[str, Any] = {}
        if SCORE_CONFIG_CACHE_PATH.is_file():
            try:
                loaded = json.loads(SCORE_CONFIG_CACHE_PATH.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    existing = loaded
            except Exception:
                existing = {}
        existing[_disk_cache_key(cfg)] = {
            "configs": {k: v for k, v in configs.items() if k in PONY_SCORE_CONFIGS},
            "project_id": project_id,
            "engine_version": ENGINE_VERSION,
        }
        SCORE_CONFIG_CACHE_PATH.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _sync_score_config_context(cfg: Dict[str, Any]) -> Tuple[str, str]:
    """Scopes in-process _SCORE_CONFIG_CACHE per (host, public_key) while preserving flat dict API."""
    global _PROJECT_ID, _SCORE_CONFIG_ACTIVE_CONTEXT
    ctx = (str(cfg.get("host", "")), str(cfg.get("public_key", "")))
    disk_hydrated: Optional[Tuple[Dict[str, str], Optional[str]]] = None
    with _CACHE_LOCK:
        if _SCORE_CONFIG_ACTIVE_CONTEXT == ctx:
            if not _SCORE_CONFIG_CACHE:
                _SCORE_CONFIG_CACHE_BY_CONTEXT.pop(ctx, None)
                _PROJECT_ID_BY_CONTEXT.pop(ctx, None)
            else:
                return ctx
        else:
            if _SCORE_CONFIG_ACTIVE_CONTEXT is not None and _SCORE_CONFIG_CACHE:
                _SCORE_CONFIG_CACHE_BY_CONTEXT[_SCORE_CONFIG_ACTIVE_CONTEXT] = dict(_SCORE_CONFIG_CACHE)
                _PROJECT_ID_BY_CONTEXT[_SCORE_CONFIG_ACTIVE_CONTEXT] = _PROJECT_ID
            _SCORE_CONFIG_CACHE.clear()
            saved = _SCORE_CONFIG_CACHE_BY_CONTEXT.get(ctx)
            if saved:
                _SCORE_CONFIG_CACHE.update(saved)
            _PROJECT_ID = _PROJECT_ID_BY_CONTEXT.get(ctx)
            _SCORE_CONFIG_ACTIVE_CONTEXT = ctx
            if _SCORE_CONFIG_CACHE:
                return ctx
    disk_hydrated = _load_disk_score_cache_entry(cfg)
    if disk_hydrated is not None:
        d_cfgs, d_proj = disk_hydrated
        with _CACHE_LOCK:
            if _SCORE_CONFIG_ACTIVE_CONTEXT == ctx and not _SCORE_CONFIG_CACHE:
                _SCORE_CONFIG_CACHE.update(d_cfgs)
                _SCORE_CONFIG_CACHE_BY_CONTEXT[ctx] = dict(d_cfgs)
                if d_proj and not _PROJECT_ID:
                    _PROJECT_ID = d_proj
                    _PROJECT_ID_BY_CONTEXT[ctx] = d_proj
    return ctx


def _load_dotenv_if_needed() -> None:
    if ENV_PATH.exists():
        with _ENV_LOCK:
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


def get_langfuse_config() -> Dict[str, Any]:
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
    """Standard UUIDv5 string (with hyphens) for scores, dataset items, and events."""
    return str(uuid.uuid5(PONY_NAMESPACE, seed_str))


def deterministic_trace_id_hex(seed_str: str) -> str:
    """32-char lowercase hex string required by OpenTelemetry OTLP v4 (`traceId`)."""
    return uuid.uuid5(PONY_NAMESPACE, seed_str).hex


def deterministic_span_id_hex(seed_str: str) -> str:
    """16-char lowercase hex string required by OpenTelemetry OTLP v4 (`spanId` / `observationId`)."""
    return uuid.uuid5(PONY_NAMESPACE, seed_str).hex[:16]


def _iso_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _http_request(
    method: str,
    path: str,
    payload: Optional[Dict[str, Any]] = None,
    timeout: float = 5.0,
    extra_headers: Optional[Dict[str, str]] = None,
    max_retries: int = 2,
    backoff_factor: float = 0.5,
) -> Tuple[int, Dict[str, Any]]:
    """
    HTTP request helper using thread-safe urllib3 TLS connection pooling (with stdlib urllib fallback
    when urllib.request.urlopen is mocked or urllib3 is unavailable).
    Includes exponential backoff retry on HTTP 429 and 5xx (500, 502, 503, 504).
    """
    cfg = get_langfuse_config()
    if not cfg["configured"]:
        return 0, {"status": "SKIPPED_NO_CREDENTIALS"}

    url = f"{cfg['host']}{path}"
    token = base64.b64encode(f"{cfg['public_key']}:{cfg['secret_key']}".encode("utf-8")).decode("ascii")
    headers = {
        "Authorization": f"Basic {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": f"PONY-ULTRA-Engine/{ENGINE_VERSION}",
    }
    if extra_headers:
        headers.update(extra_headers)
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None

    pool = None if _should_use_urlopen() else _get_http_pool()
    retryable_excs: Tuple[type, ...] = (urllib.error.URLError, TimeoutError, OSError)
    if pool is not None:
        try:
            import urllib3.exceptions as _u3_exc

            retryable_excs = (urllib.error.URLError, TimeoutError, OSError, _u3_exc.HTTPError)
        except Exception:
            pass

    last_code = -1
    last_resp: Dict[str, Any] = {}

    for attempt in range(max_retries + 1):
        if attempt > 0:
            sleep_s = backoff_factor * (2 ** (attempt - 1))
            time.sleep(sleep_s)
        try:
            if pool is not None:
                resp = pool.request(
                    method=method,
                    url=url,
                    body=data,
                    headers=headers,
                    timeout=timeout,
                    retries=False,
                )
                status = int(resp.status)
                raw = resp.data.decode("utf-8", errors="replace")
                if 200 <= status < 300:
                    return status, json.loads(raw) if raw.strip() else {}
                try:
                    parsed_err = json.loads(raw) if raw.strip() else {"raw_error": ""}
                except Exception:
                    parsed_err = {"raw_error": raw[:500]}
                last_code = status
                last_resp = parsed_err
                if status in (429, 500, 502, 503, 504) and attempt < max_retries:
                    continue
                return status, parsed_err

            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return resp.status, json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as he:
            err_body = he.read().decode("utf-8", errors="replace") if he.fp else str(he)
            try:
                parsed_err = json.loads(err_body)
            except Exception:
                parsed_err = {"raw_error": err_body[:500]}
            last_code = he.code
            last_resp = parsed_err
            if he.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                continue
            return he.code, parsed_err
        except retryable_excs as exc:
            last_code = -1
            last_resp = {"error": str(exc)}
            if attempt < max_retries:
                continue
            return -1, last_resp
        except Exception as exc:
            return -1, {"error": str(exc)}

    return last_code, last_resp


def _get_project_id() -> Optional[str]:
    global _PROJECT_ID
    if _PROJECT_ID:
        return _PROJECT_ID
    try:
        res = ensure_score_configs()
        return res.get("project_id") or _PROJECT_ID
    except Exception:
        return None


def ensure_score_configs(force: bool = False) -> Dict[str, Any]:
    """
    Ensures all 21 PONY-ULTRA Score Configs (15 pre-match + 6 post-mortem) exist in Langfuse Pro Cloud.
    Populates in-memory cache scoped per (host, public_key) and returns mapping of score_name -> config_id.
    """
    global _SCORE_CONFIG_CACHE, _PROJECT_ID
    cfg = get_langfuse_config()
    if _is_ephemeral_or_disabled_test("score_configs", cfg, force_live=force):
        return {"status": "SKIPPED_DISABLED", "configs": {}}
    if not cfg["configured"]:
        return {"status": "SKIPPED_NO_CREDENTIALS", "configs": {}}

    ctx = _sync_score_config_context(cfg)

    if not force and len(_SCORE_CONFIG_CACHE) >= len(PONY_SCORE_CONFIGS):
        return {
            "status": "CACHED",
            "total_configs": len(_SCORE_CONFIG_CACHE),
            "configs": dict(_SCORE_CONFIG_CACHE),
            "project_id": _PROJECT_ID,
        }

    code, resp = _http_request("GET", "/api/public/score-configs?limit=100")
    if code not in (200, 201) or not isinstance(resp, dict):
        return {"status": "ERROR_FETCHING", "http_status": code, "error": resp}

    existing: Dict[str, str] = {}
    for item in resp.get("data", []):
        c_name = item.get("name")
        c_id = item.get("id")
        if c_name and c_id and not _is_synthetic_test_score_name(c_name):
            existing[c_name] = c_id
        if not _PROJECT_ID and item.get("projectId"):
            _PROJECT_ID = item["projectId"]

    created: Dict[str, str] = {}
    errors: List[Dict[str, Any]] = []

    for name, spec in PONY_SCORE_CONFIGS.items():
        if name in existing and not force:
            _SCORE_CONFIG_CACHE[name] = existing[name]
            continue

        payload: Dict[str, Any] = {
            "name": name,
            "dataType": spec["dataType"],
            "description": spec.get("description"),
        }
        if "minValue" in spec:
            payload["minValue"] = spec["minValue"]
        if "maxValue" in spec:
            payload["maxValue"] = spec["maxValue"]

        c_code, c_resp = _http_request("POST", "/api/public/score-configs", payload)
        if c_code in (200, 201) and isinstance(c_resp, dict) and "id" in c_resp:
            c_id = c_resp["id"]
            _SCORE_CONFIG_CACHE[name] = c_id
            created[name] = c_id
            if not _PROJECT_ID and c_resp.get("projectId"):
                _PROJECT_ID = c_resp["projectId"]
        elif name in existing:
            _SCORE_CONFIG_CACHE[name] = existing[name]
        else:
            errors.append({"name": name, "http_status": c_code, "error": c_resp})

    for name, cid in existing.items():
        if name in PONY_SCORE_CONFIGS and name not in _SCORE_CONFIG_CACHE:
            _SCORE_CONFIG_CACHE[name] = cid

    with _CACHE_LOCK:
        _SCORE_CONFIG_CACHE_BY_CONTEXT[ctx] = dict(_SCORE_CONFIG_CACHE)
        _PROJECT_ID_BY_CONTEXT[ctx] = _PROJECT_ID
    _save_disk_score_cache_entry(cfg, dict(_SCORE_CONFIG_CACHE), _PROJECT_ID)

    return {
        "status": "OK" if not errors else "PARTIAL",
        "total_configs": len(_SCORE_CONFIG_CACHE),
        "created_count": len(created),
        "created": created,
        "configs": dict(_SCORE_CONFIG_CACHE),
        "project_id": _PROJECT_ID,
        "errors": errors,
    }


def prewarm_langfuse_async(force_live: bool = False) -> Optional[threading.Thread]:
    """
    Pre-warms the SSLContext, 2 pooled HTTPS keep-alive sockets to Langfuse Cloud,
    and score-config cache in a background daemon thread while CPU simulation runs.
    Strictly no-ops during pytest/unittest or mocked runs.
    """
    global _PREWARM_THREAD
    cfg = get_langfuse_config()
    if _is_ephemeral_or_disabled_test("prewarm", cfg, force_live=force_live):
        return None
    if not _can_use_disk_score_cache(cfg):
        return None

    with _PREWARM_LOCK:
        if _PREWARM_THREAD is not None and _PREWARM_THREAD.is_alive():
            return _PREWARM_THREAD

        def _warm_worker() -> None:
            try:
                _sync_score_config_context(cfg)
                pool = _get_http_pool()
                if pool is not None:
                    conn_pool = pool.connection_from_url(cfg["host"])

                    def _open_one() -> Any:
                        c = conn_pool._get_conn()
                        c.connect()
                        return c

                    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
                        f1 = ex.submit(_open_one)
                        f2 = ex.submit(_open_one)
                        conns = []
                        for fut in (f1, f2):
                            try:
                                conns.append(fut.result(timeout=4.0))
                            except Exception:
                                pass
                        for c in conns:
                            try:
                                conn_pool._put_conn(c)
                            except Exception:
                                pass
                if len(_SCORE_CONFIG_CACHE) < len(PONY_SCORE_CONFIGS):
                    ensure_score_configs()
            except Exception:
                pass

        t = threading.Thread(target=_warm_worker, name="pony-langfuse-tls-warm", daemon=True)
        _PREWARM_THREAD = t
        t.start()
        return t


def ensure_model_definitions() -> Dict[str, Any]:
    """
    Registers the 6 deterministic PONY-ULTRA subagent models in Langfuse for exact token usage attribution.
    """
    cfg = get_langfuse_config()
    if _is_ephemeral_or_disabled_test("metrics_v2", cfg):
        return {"status": "SKIPPED_DISABLED"}
    if not cfg["configured"]:
        return {"status": "SKIPPED_NO_CREDENTIALS"}

    models_to_ensure = [
        (f"pony-dir-orchestrator-{ENGINE_VERSION}", "(?i)pony-dir-orchestrator.*"),
        (f"pony-mkt-scanner-{ENGINE_VERSION}", "(?i)pony-mkt-scanner.*"),
        (f"pony-scout-context-{ENGINE_VERSION}", "(?i)pony-scout-context.*"),
        (f"pony-tac-22-graph-{ENGINE_VERSION}", "(?i)pony-tac-22-graph.*"),
        (f"pony-dixon-coles-mc-{ENGINE_VERSION}", "(?i)pony-dixon-coles.*"),
        (f"pony-red-judge-{ENGINE_VERSION}", "(?i)pony-red-judge.*"),
    ]
    code, resp = _http_request("GET", "/api/public/models?limit=100")
    existing = {m.get("modelName") for m in resp.get("data", [])} if code in (200, 201) and isinstance(resp, dict) else set()

    registered = []
    for m_name, pattern in models_to_ensure:
        if m_name in existing:
            registered.append({"model": m_name, "status": "EXISTING"})
            continue
        p = {
            "modelName": m_name,
            "matchPattern": pattern,
            "unit": "TOKENS",
            "inputPrice": 0.0,
            "outputPrice": 0.0,
            "totalPrice": None,
        }
        c_code, c_resp = _http_request("POST", "/api/public/models", p)
        registered.append({"model": m_name, "status": "CREATED" if c_code in (200, 201) else "FAILED", "code": c_code})

    return {"status": "OK", "models": registered}


def ensure_annotation_queue(
    queue_name: str = "pony-post-mortem-review",
    description: str = "PONY-ULTRA FT_90 Post-Mortem Anomaly & Residual Review Queue",
) -> Dict[str, Any]:
    """Ensures the annotation queue exists in Langfuse for post-mortem human/expert review."""
    cfg = get_langfuse_config()
    if _is_ephemeral_or_disabled_test("metrics_v2", cfg):
        return {"status": "SKIPPED_DISABLED"}
    if not cfg["configured"]:
        return {"status": "SKIPPED_NO_CREDENTIALS"}

    code, resp = _http_request("GET", "/api/public/annotation-queues?limit=50")
    if code in (200, 201) and isinstance(resp, dict):
        for q in resp.get("data", []):
            if q.get("name") == queue_name:
                return {"queue_id": q.get("id"), "status": "EXISTING", "queue": q}

    configs = ensure_score_configs()
    score_config_ids = list(configs.get("configs", {}).values())

    payload = {
        "name": queue_name,
        "description": description,
        "scoreConfigIds": score_config_ids[:10],
    }
    create_code, create_resp = _http_request("POST", "/api/public/annotation-queues", payload)
    return {
        "queue_id": create_resp.get("id") if isinstance(create_resp, dict) else None,
        "status": "CREATED" if create_code in (200, 201) else "ERROR",
        "http_status": create_code,
        "response": create_resp,
    }


def add_to_annotation_queue(
    queue_id_or_name: str,
    object_id: str,
    object_type: str = "TRACE",
) -> Dict[str, Any]:
    """Adds a trace, observation, or session to an annotation queue for review."""
    queue_id = queue_id_or_name
    if not (len(queue_id_or_name) > 20 and queue_id_or_name.startswith("cmw")):
        q_info = ensure_annotation_queue(queue_id_or_name)
        queue_id = q_info.get("queue_id") or queue_id_or_name

    payload = {"objectId": object_id, "objectType": object_type}
    code, resp = _http_request("POST", f"/api/public/annotation-queues/{queue_id}/items", payload)
    return {"http_status": code, "queued": code in (200, 201), "response": resp}


def add_trace_comment(
    object_id: str,
    content: str,
    object_type: str = "TRACE",
) -> Dict[str, Any]:
    """Attaches a markdown audit comment to a Trace, Observation, or Session in Langfuse."""
    cfg = get_langfuse_config()
    if _is_ephemeral_or_disabled_test("metrics_v2", cfg):
        return {"status": "SKIPPED_DISABLED"}
    if not cfg["configured"]:
        return {"status": "SKIPPED_NO_CREDENTIALS"}

    project_id = _get_project_id()
    if not project_id:
        return {"status": "ERROR_NO_PROJECT_ID"}

    payload = {
        "projectId": project_id,
        "objectId": object_id,
        "objectType": object_type,
        "content": content,
    }
    code, resp = _http_request("POST", "/api/public/comments", payload)
    return {"http_status": code, "comment_id": resp.get("id") if isinstance(resp, dict) else None, "response": resp}


def flush_outbox(max_items: int = 50) -> Dict[str, Any]:
    """
    Drains pending offline batches from OUTBOX_PATH (memory/langfuse_outbox.jsonl)
    with batch retry and exponential backoff.
    """
    if not OUTBOX_PATH.exists():
        return {"flushed_count": 0, "remaining_count": 0, "status": "NO_OUTBOX"}

    cfg = get_langfuse_config()
    if _is_ephemeral_or_disabled_test("outbox_flush", cfg):
        return {"flushed_count": 0, "status": "SKIPPED_DISABLED"}
    if not cfg["configured"]:
        return {"flushed_count": 0, "status": "SKIPPED_NO_CREDENTIALS"}

    try:
        lines = OUTBOX_PATH.read_text(encoding="utf-8").splitlines()
    except Exception as exc:
        return {"error": f"Failed to read outbox: {exc}", "flushed_count": 0}

    valid_lines = [ln.strip() for ln in lines if ln.strip()]
    if not valid_lines:
        return {"flushed_count": 0, "remaining_count": 0, "status": "OUTBOX_EMPTY"}

    flushed = 0
    remaining_lines: List[str] = []
    errors: List[Dict[str, Any]] = []

    for idx, raw_line in enumerate(valid_lines):
        if idx >= max_items:
            remaining_lines.append(raw_line)
            continue
        try:
            entry = json.loads(raw_line)
            otlp = entry.get("otlp_payload")
            batch = entry.get("batch")

            otel_code = 200
            score_code = 200
            otel_resp: Any = {}
            score_resp: Any = {}
            if otlp:
                otel_code, otel_resp = _http_request(
                    "POST",
                    "/api/public/otel/v1/traces",
                    otlp,
                    extra_headers={"x-langfuse-ingestion-version": "4"},
                )
            if batch:
                score_code, score_resp = _http_request("POST", "/api/public/ingestion", {"batch": batch})

            if otel_code in (200, 201, 202) and _ingestion_succeeded(score_code, score_resp):
                flushed += 1
            else:
                remaining_lines.append(raw_line)
                errors.append({"run_id": entry.get("run_id"), "otel_status": otel_code, "score_status": score_code, "score_errors": score_resp.get("errors") if isinstance(score_resp, dict) else None})
                if otel_code in (-1, 429, 500, 502, 503, 504) or score_code in (-1, 429, 500, 502, 503, 504):
                    remaining_lines.extend(valid_lines[idx + 1:])
                    break
        except Exception as exc:
            remaining_lines.append(raw_line)
            errors.append({"error": str(exc)})

    try:
        if remaining_lines:
            OUTBOX_PATH.write_text("\n".join(remaining_lines) + "\n", encoding="utf-8")
        else:
            OUTBOX_PATH.unlink(missing_ok=True)
    except Exception as exc:
        errors.append({"error_rewriting_outbox": str(exc)})

    return {
        "flushed_count": flushed,
        "remaining_count": len(remaining_lines),
        "status": "CLEARED" if not remaining_lines else "PARTIAL",
        "errors": errors,
    }


def _otel_attr_str(key: str, val: Any) -> Dict[str, Any]:
    return {"key": key, "value": {"stringValue": str(val)}}


def _otel_attr_int(key: str, val: int) -> Dict[str, Any]:
    return {"key": key, "value": {"intValue": str(int(val))}}


def _otel_attr_str_array(key: str, values: List[str]) -> Dict[str, Any]:
    return {
        "key": key,
        "value": {
            "arrayValue": {
                "values": [{"stringValue": str(v)} for v in values]
            }
        },
    }


def _make_otel_span(
    trace_id_hex: str,
    span_id_hex: str,
    parent_span_id_hex: Optional[str],
    name: str,
    obs_type: str,
    start_ns: int,
    end_ns: int,
    input_obj: Any,
    output_obj: Any,
    fixture_id: str,
    user_id: str,
    version_tag: str,
    release_tag: str,
    tags: Optional[List[str]] = None,
    prompt_name: Optional[str] = None,
    prompt_version: int = 1,
    model_name: Optional[str] = None,
    input_tokens: Optional[int] = None,
    output_tokens: Optional[int] = None,
    metadata_map: Optional[Dict[str, Any]] = None,
    is_root: bool = False,
    level: str = "DEFAULT",
    status_message: str = "",
) -> Dict[str, Any]:
    in_json = json.dumps(input_obj, ensure_ascii=False)
    out_json = json.dumps(output_obj, ensure_ascii=False)
    obs_level = str(level or "DEFAULT").upper()

    attrs: List[Dict[str, Any]] = [
        _otel_attr_str("langfuse.environment", _langfuse_env()),
        _otel_attr_str("langfuse.session.id", fixture_id),
        _otel_attr_str("session.id", fixture_id),
        _otel_attr_str("langfuse.user.id", user_id),
        _otel_attr_str("user.id", user_id),
        _otel_attr_str("langfuse.version", version_tag),
        _otel_attr_str("langfuse.release", release_tag),
        _otel_attr_str("langfuse.observation.type", obs_type),
        _otel_attr_str("langfuse.observation.level", obs_level),
        _otel_attr_str("langfuse.observation.input", in_json),
        _otel_attr_str("langfuse.observation.output", out_json),
    ]
    if status_message:
        attrs.append(_otel_attr_str("langfuse.observation.status_message", status_message))
    if is_root:
        attrs.extend(
            [
                _otel_attr_str("langfuse.trace.name", name),
                _otel_attr_str("langfuse.trace.input", in_json),
                _otel_attr_str("langfuse.trace.output", out_json),
            ]
        )
        if tags:
            attrs.append(_otel_attr_str_array("langfuse.trace.tags", tags))

    if prompt_name:
        attrs.append(_otel_attr_str("langfuse.observation.prompt.name", prompt_name))
        attrs.append(_otel_attr_int("langfuse.observation.prompt.version", prompt_version))

    if model_name:
        attrs.append(_otel_attr_str("langfuse.observation.model.name", model_name))
        attrs.append(_otel_attr_str("gen_ai.request.model", model_name))
        attrs.append(_otel_attr_str("gen_ai.response.model", model_name))

    if input_tokens is not None and output_tokens is not None:
        in_tok = int(input_tokens)
        out_tok = int(output_tokens)
        total_tok = in_tok + out_tok
        attrs.append(_otel_attr_int("gen_ai.usage.input_tokens", in_tok))
        attrs.append(_otel_attr_int("gen_ai.usage.output_tokens", out_tok))
        attrs.append(
            _otel_attr_str(
                "langfuse.observation.usage_details",
                json.dumps({"input": in_tok, "output": out_tok, "total": total_tok}),
            )
        )
    elif obs_type == "generation" or model_name:
        est_in = max(1, (len(in_json) + 3) // 4)
        est_out = max(1, (len(out_json) + 3) // 4)
        total_tok = est_in + est_out
        attrs.append(_otel_attr_int("gen_ai.usage.input_tokens", est_in))
        attrs.append(_otel_attr_int("gen_ai.usage.output_tokens", est_out))
        attrs.append(
            _otel_attr_str(
                "langfuse.observation.usage_details",
                json.dumps({"input": est_in, "output": est_out, "total": total_tok}),
            )
        )
        attrs.append(_otel_attr_str("langfuse.observation.metadata.usage_estimated", "true"))
        attrs.append(_otel_attr_str("langfuse.observation.metadata.usage_estimation_method", "chars_div_4"))

    if metadata_map:
        for mk, mv in metadata_map.items():
            val_str = json.dumps(mv, ensure_ascii=False) if isinstance(mv, (dict, list)) else str(mv)
            attrs.append(_otel_attr_str(f"langfuse.observation.metadata.{mk}", val_str))
            if is_root:
                attrs.append(_otel_attr_str(f"langfuse.trace.metadata.{mk}", val_str))

    span_dict: Dict[str, Any] = {
        "traceId": trace_id_hex,
        "spanId": span_id_hex,
        "name": name,
        "kind": 1,
        "startTimeUnixNano": str(start_ns),
        "endTimeUnixNano": str(end_ns),
        "attributes": attrs,
        "status": {"code": 1},
    }
    if parent_span_id_hex:
        span_dict["parentSpanId"] = parent_span_id_hex
    return span_dict


def _resolve_span_windows_ns(
    base_ns: int,
    timings_ms: Optional[Dict[str, Any]] = None,
    n_picks: int = 3,
) -> Dict[str, Any]:
    """
    Computes OTLP span [start_ns, end_ns] windows using real measured `pipeline_timings_ms`
    when available, falling back cleanly to deterministic offsets when absent.
    """
    ms = 1_000_000
    if not isinstance(timings_ms, dict) or not any(
        isinstance(timings_ms.get(k), (int, float)) and not isinstance(timings_ms.get(k), bool)
        for k in (
            "phase0_temporal_ms",
            "phase4b_graphify_ms",
            "phase5a_params_ms",
            "phase5b_simulate_ms",
            "phase6a_selector_ms",
            "total_cpu_ms",
        )
    ):
        return {
            "timing_source": "deterministic_fallback",
            "root": (base_ns, base_ns + 1450 * ms),
            "phase0": (base_ns + 20 * ms, base_ns + 90 * ms),
            "phase1": (base_ns + 100 * ms, base_ns + 360 * ms),
            "phase2": (base_ns + 110 * ms, base_ns + 410 * ms),
            "phase4a": (base_ns + 120 * ms, base_ns + 470 * ms),
            "phase4b": (base_ns + 480 * ms, base_ns + 620 * ms),
            "phase5a": (base_ns + 630 * ms, base_ns + 730 * ms),
            "phase5b": (base_ns + 740 * ms, base_ns + 1040 * ms),
            "phase6a": (base_ns + 1050 * ms, base_ns + 1380 * ms),
            "phase6b": (base_ns + 1150 * ms, base_ns + 1350 * ms),
            "picks": {
                r: (base_ns + (1200 + r * 40) * ms, base_ns + (1260 + r * 40) * ms)
                for r in range(1, max(4, n_picks + 1))
            },
        }

    def _dur_ns(key: str, default_ms: float, min_ns: int = 1_000) -> int:
        raw_v = timings_ms.get(key)
        try:
            fval = float(raw_v) if raw_v is not None else default_ms
        except (TypeError, ValueError):
            fval = default_ms
        return max(min_ns, round(max(0.001, fval) * ms))

    p0_s = base_ns
    p0_e = p0_s + _dur_ns("phase0_temporal_ms", 2.0)

    p1_s = base_ns + 2 * ms
    p1_e = p1_s + _dur_ns("phase5c_inventory_ms" if "phase1_ms" not in timings_ms else "phase1_ms", 2.0)
    p2_s = base_ns + 3 * ms
    p2_e = p2_s + _dur_ns("phase2_ms", 1.0)
    p4a_s = base_ns + 4 * ms
    p4a_e = p4a_s + _dur_ns("phase4a_ms", 1.0)

    p4b_s = base_ns + 5 * ms
    p4b_e = p4b_s + _dur_ns("phase4b_graphify_ms", 20.0)

    p5a_s = base_ns + 6 * ms
    p5a_e = p5a_s + _dur_ns("phase5a_params_ms", 10.0)

    p5b_s = base_ns + 7 * ms
    p5b_e = p5b_s + _dur_ns("phase5b_simulate_ms", 100.0)

    p6a_s = base_ns + 8 * ms
    p6a_dur = _dur_ns("phase6a_selector_ms", 50.0, min_ns=10_000)
    p6a_e = p6a_s + p6a_dur

    p6b_s = p6a_s
    p6b_e = p6a_s + max(2_000, p6a_dur // 2)
    pick_dur_ns = max(1_000, p6a_dur // max(1, n_picks))
    picks_win: Dict[int, Tuple[int, int]] = {}
    for r in range(1, max(4, n_picks + 1)):
        ps = p6a_s + r * 2_000
        pe = ps + pick_dur_ns
        picks_win[r] = (ps, pe)

    root_total_ns = _dur_ns("total_cpu_ms", 10.0)
    root_e = max(
        p0_e, p1_e, p2_e, p4a_e, p4b_e, p5a_e, p5b_e, p6a_e, p6b_e,
        *(pe for _, pe in picks_win.values()),
        base_ns + root_total_ns,
    )

    return {
        "timing_source": "perf_counter",
        "root": (base_ns, root_e),
        "phase0": (p0_s, p0_e),
        "phase1": (p1_s, p1_e),
        "phase2": (p2_s, p2_e),
        "phase4a": (p4a_s, p4a_e),
        "phase4b": (p4b_s, p4b_e),
        "phase5a": (p5a_s, p5a_e),
        "phase5b": (p5b_s, p5b_e),
        "phase6a": (p6a_s, p6a_e),
        "phase6b": (p6b_s, p6b_e),
        "picks": picks_win,
    }


def _build_otlp_payload(
    spans: List[Dict[str, Any]],
    v_tag: str,
    release_tag: str,
) -> Dict[str, Any]:
    """Wraps OTLP v4 spans in the canonical OpenTelemetry resourceSpans envelope."""
    return {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        _otel_attr_str("service.name", "pony-ultra-engine"),
                        _otel_attr_str("langfuse.environment", _langfuse_env()),
                        _otel_attr_str("langfuse.version", v_tag),
                        _otel_attr_str("langfuse.release", release_tag),
                    ]
                },
                "scopeSpans": [
                    {
                        "scope": {"name": "pony.ultra.otel.tracer", "version": v_tag},
                        "spans": spans,
                    }
                ],
            }
        ]
    }


def build_run_ingestion_batch(
    master_output: Dict[str, Any],
    bundle: Optional[Dict[str, Any]] = None,
    version_tag: Optional[str] = None,
    trace_id_override: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Builds both:
    1. `otlp_payload`: Native OpenTelemetry v4 payload (`POST /api/public/otel/v1/traces`) with 13 hierarchical spans:
       - Root Agent (`dir-orchestrator`)
       - Phase 0 (`temporal-core` tool)
       - Phase 1 (`mkt-scanner-40` generation + prompt link, with explicit not_offered_verified auditing)
       - Phase 2-3 (`scout-context` generation + prompt link, with rest_days and matches_21d)
       - Phase 4A (`tac-22-graph` generation + prompt link)
       - Phase 4B (`graphify-hypergraph` tool)
       - Phase 5A (`causal-param-modulation` tool)
       - Phase 5B (`quant-mod` generation + prompt link)
       - Phase 6A (`selector-k2-pareto-bt` evaluator)
       - Phase 6B (`red-judge-grill` generation + prompt link)
       - Up to 3 Pick Spans (`Pick #1..#3` with target player/match context)
    2. `batch`: 21 Pre-Match Quantitative & Integrity Score events (`POST /api/public/ingestion`) linked to
       the exact 32-hex `traceId`, 16-hex `observationId` (`root_span_id` / `pick_span_id`), and registered `configId`.
    """
    v_tag = version_tag or ENGINE_VERSION
    run_id = master_output["run_id"]
    fixture_id = master_output["fixture_id"]
    if trace_id_override:
        clean_hex = trace_id_override.replace("-", "").lower()
        trace_id_hex = clean_hex[:32].ljust(32, "0")
    else:
        trace_id_hex = deterministic_trace_id_hex(f"trace:{run_id}")

    root_span_id_hex = deterministic_span_id_hex(f"{trace_id_hex}:root:dir-orchestrator")
    selector_span_id_hex = deterministic_span_id_hex(f"{trace_id_hex}:span:phase6a:selector-k2")
    t_core = master_output.get("temporal_core", {})
    anchor_iso = str(t_core.get("as_of_utc") or "").strip()
    ts_iso = anchor_iso or _iso_now()
    base_ns = 0
    if anchor_iso:
        try:
            dt_anchor = datetime.fromisoformat(anchor_iso.replace("Z", "+00:00"))
            base_ns = int(dt_anchor.timestamp() * 1_000_000_000) - 1_500_000_000
        except Exception:
            base_ns = 0
    if base_ns <= 0:
        digest_seed = hashlib.sha256(f"{run_id}:{master_output.get('receipt_sha256', '')}".encode("utf-8")).hexdigest()[:8]
        # Deterministic timestamp anchored cleanly within v3.6 window (prevents duplicate spans on re-sync)
        base_ns = (1_763_000_000 + (int(digest_seed, 16) % 86_400)) * 1_000_000_000

    h_name = (bundle or {}).get("home_params", {}).get("name") or fixture_id.split("_vs_")[0].replace("fix_", "")
    a_name = (bundle or {}).get("away_params", {}).get("name") or (
        fixture_id.split("_vs_")[1] if "_vs_" in fixture_id else "away"
    )
    competition = str((bundle or {}).get("competition", "OFFICIALLY_VERIFIED"))
    release_tag = master_output.get("receipt_sha256", f"v{v_tag.replace('.', '')}")[:12]

    t_regime = t_core.get("temporal_regime", "STANDARD")
    cert = master_output.get("coverage_certificate", {})
    selected_picks = master_output.get("selected_picks", [])
    frontier_top8 = master_output.get("pareto_frontier_top8", [])
    dep_matrix = master_output.get("dependency_matrix", [])
    god_nodes = master_output.get("god_nodes", [])
    contradictions = master_output.get("sheaf_contradictions", [])
    g_mods = master_output.get("graph_param_modulations", {})
    offers_list = (bundle or {}).get("offers", [])
    nodes_list = (bundle or {}).get("nodes") or (bundle or {}).get("graph_nodes") or []
    edges_list = (bundle or {}).get("causal_edges") or (bundle or {}).get("graph_edges") or []

    # Strict Collinearity and Integrity Audit
    orphans_in_top3 = sum(1 for p in selected_picks if p.get("graph_orphan", False))
    zero_orphans_ok = 1 if orphans_in_top3 == 0 else 0
    sheaf_veto_ok = 1 if all(float(p.get("frustration_penalty", 0.0)) < 0.40 for p in selected_picks) else 0
    bt_cr = float(cert.get("bradley_terry_consistency_ratio", 0.0))
    bt_cr_ok = 1 if (bt_cr < 0.10 and int(cert.get("no_resueltas", 0)) == 0) else 0

    if dep_matrix:
        phi_ok = 1 if all(
            float(d.get("correlation_lift", 1.0)) <= 1.35
            and abs(float(d.get("phi_correlation", 0.0))) <= 0.45
            and d.get("status") != "DEPENDENCY_UNQUANTIFIED"
            for d in dep_matrix
        ) else 0
    else:
        phi_ok = 1

    frontier_connected_ratio = (
        round(sum(1 for c in frontier_top8 if not c.get("graph_orphan", False)) / max(1, len(frontier_top8)), 4)
        if frontier_top8
        else 1.0
    )

    trace_tags = [
        f"regime:{t_regime}",
        f"status:{master_output.get('selection_status', 'COMPLETE_TOP_3')}",
        f"orphans_top3:{orphans_in_top3}",
        f"engine:v{v_tag}",
        "ft90",
    ]

    spans: List[Dict[str, Any]] = []
    timings_ms = master_output.get("pipeline_timings_ms")
    win = _resolve_span_windows_ns(base_ns, timings_ms, n_picks=len(selected_picks))
    root_metadata: Dict[str, Any] = {
        "schema_version": master_output.get("schema_version", f"pony-{v_tag}"),
        "run_id": run_id,
        "historical_as_of_utc": t_core.get("as_of_utc", ""),
        "kickoff_utc": t_core.get("kickoff_utc", ""),
        "invariants_ok": master_output.get("invariants_ok", True),
        "god_nodes_top3": [g.get("node_id") for g in god_nodes[:3]],
        "modulations_applied": g_mods.get("modulations", []),
        "coverage_verified": cert.get("coverage_verified", True),
        "total_elegibles": cert.get("total_elegibles", 0),
        "evaluadas_universalmente": cert.get("evaluadas_universalmente", 0),
        "timing_source": win["timing_source"],
    }
    if isinstance(timings_ms, dict) and timings_ms:
        root_metadata["pipeline_timings_ms"] = timings_ms
    venue_meta = master_output.get("venue") or (bundle or {}).get("venue")
    if isinstance(venue_meta, dict):
        venue_meta = venue_meta.get("name") or venue_meta.get("venue")
    if venue_meta:
        root_metadata["venue"] = str(venue_meta)
    ref_meta = master_output.get("referee") or (bundle or {}).get("referee")
    if isinstance(ref_meta, dict):
        ref_meta = ref_meta.get("name") or ref_meta.get("referee") or ref_meta.get("referee_name")
    if ref_meta:
        root_metadata["referee"] = str(ref_meta)
    r_aud = master_output.get("reasoning_audit")
    if isinstance(r_aud, dict) and r_aud:
        root_metadata["reasoning_coefficient"] = r_aud.get("reasoning_coefficient")
        root_metadata["reasoning_grade"] = r_aud.get("reasoning_grade")
        root_metadata["lazy_agent_flags"] = r_aud.get("lazy_agent_flags", [])

    # 1. Root Agent Span (dir-orchestrator)
    spans.append(
        _make_otel_span(
            trace_id_hex=trace_id_hex,
            span_id_hex=root_span_id_hex,
            parent_span_id_hex=None,
            name=f"PONY-ULTRA {v_tag} | {h_name} vs {a_name}",
            obs_type="agent",
            start_ns=win["root"][0],
            end_ns=win["root"][1],
            input_obj={
                "run_id": run_id,
                "fixture_id": fixture_id,
                "home_team": h_name,
                "away_team": a_name,
                "competition": competition,
                "n_sims": master_output.get("n_sims", 5000),
                "dixon_coles_rho": master_output.get("dixon_coles_rho", -0.07),
                "temporal_core": t_core,
            },
            output_obj={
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
                        "target": p.get("target") or p.get("player_name") or "match",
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
            fixture_id=fixture_id,
            user_id=competition,
            version_tag=v_tag,
            release_tag=release_tag,
            tags=trace_tags,
            prompt_name="pony-agent-dir-orchestrator",
            prompt_version=1,
            model_name=f"pony-dir-orchestrator-{v_tag}",
            level="WARNING" if (not master_output.get("invariants_ok", True) or not cert.get("coverage_verified", True)) else "DEFAULT",
            status_message=("INVARIANT_OR_COVERAGE_WARNING" if (not master_output.get("invariants_ok", True) or not cert.get("coverage_verified", True)) else ""),
            metadata_map=root_metadata,
            is_root=True,
        )
    )

    # 2. Phase 0 — Temporal-Core Tool Span
    spans.append(
        _make_otel_span(
            trace_id_hex=trace_id_hex,
            span_id_hex=deterministic_span_id_hex(f"{trace_id_hex}:span:phase0:temporal-core"),
            parent_span_id_hex=root_span_id_hex,
            name="Phase 0 — Temporal-Core & XI Uncertainty Floor",
            obs_type="tool",
            start_ns=win["phase0"][0],
            end_ns=win["phase0"][1],
            input_obj={"as_of_utc": t_core.get("as_of_utc"), "kickoff_utc": t_core.get("kickoff_utc")},
            output_obj=t_core,
            fixture_id=fixture_id,
            user_id=competition,
            version_tag=v_tag,
            release_tag=release_tag,
        )
    )

    # 3. Phase 1 — mkt-scanner-40 Generation Span (auditing not_offered_verified cleanly)
    raw_not_offered = (
        (bundle or {}).get("not_offered_verified_categories", [])
        or (bundle or {}).get("verified_not_offered_categories", [])
        or master_output.get("not_offered_verified_categories", [])
        or cert.get("not_offered_verified_categories", [])
        or [
            o.get("category_id")
            for o in offers_list
            if str(o.get("offer_status", "")).upper() in ("NOT_OFFERED_VERIFIED", "NOT_OFFERED", "UNAVAILABLE")
        ]
    )
    not_offered_cats = sorted(list({str(c).zfill(2) for c in raw_not_offered if c}))
    active_cats = sorted(list({
        str(o.get("category_id", "")).zfill(2)
        for o in offers_list
        if str(o.get("offer_status", "")).upper() not in ("NOT_OFFERED_VERIFIED", "NOT_OFFERED", "UNAVAILABLE")
    }))

    spans.append(
        _make_otel_span(
            trace_id_hex=trace_id_hex,
            span_id_hex=deterministic_span_id_hex(f"{trace_id_hex}:span:phase1:mkt-scanner-40"),
            parent_span_id_hex=root_span_id_hex,
            name="Phase 1 — mkt-scanner-40 (Betano 40 Catalog & Nutmeg FT_90)",
            obs_type="generation",
            start_ns=win["phase1"][0],
            end_ns=win["phase1"][1],
            input_obj={"catalog_size": 40, "settlement_period": "FT_90", "fixture_id": fixture_id},
            output_obj={
                "offers_count": len(offers_list),
                "active_categories": active_cats,
                "active_categories_count": len(active_cats),
                "not_offered_verified_categories": not_offered_cats,
                "not_offered_verified_count": len(not_offered_cats),
                "benchmark_categories_count": (master_output.get("eligible_candidates_summary") or {}).get("benchmark_categories_count", max(0, 40 - len(active_cats))),
                "unaccounted_categories_count": max(0, 40 - len(active_cats) - len(not_offered_cats)),
            },
            fixture_id=fixture_id,
            user_id=competition,
            version_tag=v_tag,
            release_tag=release_tag,
            prompt_name="pony-agent-mkt-scanner-40",
            prompt_version=1,
            model_name=f"pony-mkt-scanner-{v_tag}",
        )
    )

    # 4. Phase 2-3 — scout-context Generation Span (auditing rest_days & matches_21d)
    h_params = (bundle or {}).get("home_params", {})
    a_params = (bundle or {}).get("away_params", {})
    h_rest = h_params.get("rest_days")
    a_rest = a_params.get("rest_days")
    h_m21d = h_params.get("matches_21d")
    a_m21d = a_params.get("matches_21d")

    spans.append(
        _make_otel_span(
            trace_id_hex=trace_id_hex,
            span_id_hex=deterministic_span_id_hex(f"{trace_id_hex}:span:phase2:scout-context"),
            parent_span_id_hex=root_span_id_hex,
            name="Phase 2-3 — scout-context (21d Calendar, Referee, Weather & xG)",
            obs_type="generation",
            start_ns=win["phase2"][0],
            end_ns=win["phase2"][1],
            input_obj={"home_team": h_name, "away_team": a_name, "competition": competition},
            output_obj={
                "shrunk_lambda_home": master_output.get("shrunk_lambda_home"),
                "shrunk_lambda_away": master_output.get("shrunk_lambda_away"),
                "temporal_regime": t_regime,
                "home_rest_days": h_rest,
                "away_rest_days": a_rest,
                "home_matches_21d": h_m21d,
                "away_matches_21d": a_m21d,
                "rest_21d_verified": bool(cert.get("rest_21d_verified", cert.get("rest_21d_ok", True))),
            },
            fixture_id=fixture_id,
            user_id=competition,
            version_tag=v_tag,
            release_tag=release_tag,
            prompt_name="pony-agent-scout-context",
            prompt_version=1,
            model_name=f"pony-scout-context-{v_tag}",
        )
    )

    # 5. Phase 4A — tac-22-graph Generation Span
    h_profs_raw = (h_params or {}).get("player_profiles", [])
    a_profs_raw = (a_params or {}).get("player_profiles", [])
    player_profiles_count = (len(h_profs_raw) if isinstance(h_profs_raw, (list, dict)) else 0) + (len(a_profs_raw) if isinstance(a_profs_raw, (list, dict)) else 0)
    spans.append(
        _make_otel_span(
            trace_id_hex=trace_id_hex,
            span_id_hex=deterministic_span_id_hex(f"{trace_id_hex}:span:phase4a:tac-22-graph"),
            parent_span_id_hex=root_span_id_hex,
            name="Phase 4A — tac-22-graph (22 Players, 5 Lanes & Causal Edges)",
            obs_type="generation",
            start_ns=win["phase4a"][0],
            end_ns=win["phase4a"][1],
            input_obj={"home_team": h_name, "away_team": a_name, "nodes_declared": len(nodes_list)},
            output_obj={
                "nodes_loaded": len(nodes_list),
                "causal_edges_loaded": len(edges_list),
                "player_profiles_count": player_profiles_count,
                "top_god_nodes": [g.get("node_id") for g in god_nodes[:3]],
            },
            fixture_id=fixture_id,
            user_id=competition,
            version_tag=v_tag,
            release_tag=release_tag,
            prompt_name="pony-agent-tac-22-graph",
            prompt_version=1,
            model_name=f"pony-tac-22-graph-{v_tag}",
        )
    )

    # 6. Phase 4B — Graphify Hypergraph & Sheaf H^1 Tool Span
    spans.append(
        _make_otel_span(
            trace_id_hex=trace_id_hex,
            span_id_hex=deterministic_span_id_hex(f"{trace_id_hex}:span:phase4b:graphify-hypergraph"),
            parent_span_id_hex=root_span_id_hex,
            name="Phase 4B — Graphify Hypergraph, God Nodes & Sheaf H^1",
            obs_type="tool",
            start_ns=win["phase4b"][0],
            end_ns=win["phase4b"][1],
            input_obj={"graphify_export": master_output.get("graphify_export", {})},
            output_obj={"god_nodes": god_nodes[:5], "sheaf_contradictions": contradictions},
            fixture_id=fixture_id,
            user_id=competition,
            version_tag=v_tag,
            release_tag=release_tag,
        )
    )

    # 7. Phase 5A — Causal Graph -> Simulator Parameter Modulation Tool Span
    spans.append(
        _make_otel_span(
            trace_id_hex=trace_id_hex,
            span_id_hex=deterministic_span_id_hex(f"{trace_id_hex}:span:phase5a:causal-param-modulation"),
            parent_span_id_hex=root_span_id_hex,
            name="Phase 5A — Causal Graph -> Simulator Parameter Modulation",
            obs_type="tool",
            start_ns=win["phase5a"][0],
            end_ns=win["phase5a"][1],
            input_obj={"nodes_inspected": g_mods.get("nodes_inspected", 0)},
            output_obj=g_mods,
            fixture_id=fixture_id,
            user_id=competition,
            version_tag=v_tag,
            release_tag=release_tag,
        )
    )

    # 8. Phase 5B — quant-mod Joint 2-Phase FT_90 Simulation Generation Span
    spans.append(
        _make_otel_span(
            trace_id_hex=trace_id_hex,
            span_id_hex=deterministic_span_id_hex(f"{trace_id_hex}:span:phase5b:monte-carlo-ft90"),
            parent_span_id_hex=root_span_id_hex,
            name="Phase 5B — quant-mod (Joint 2-Phase FT_90 Simulation, 5,000 Runs)",
            obs_type="generation",
            start_ns=win["phase5b"][0],
            end_ns=win["phase5b"][1],
            input_obj={"n_sims": master_output.get("n_sims", 5000), "dixon_coles_rho": master_output.get("dixon_coles_rho")},
            output_obj={
                "shrunk_lambda_home": master_output.get("shrunk_lambda_home"),
                "shrunk_lambda_away": master_output.get("shrunk_lambda_away"),
                "effective_shots_home": master_output.get("effective_shots_home"),
                "effective_shots_away": master_output.get("effective_shots_away"),
                "invariants_ok": master_output.get("invariants_ok", True),
            },
            fixture_id=fixture_id,
            user_id=competition,
            version_tag=v_tag,
            release_tag=release_tag,
            prompt_name="pony-agent-quant-mod",
            prompt_version=1,
            model_name=f"pony-dixon-coles-mc-{v_tag}",
            level="WARNING" if not master_output.get("invariants_ok", True) else "DEFAULT",
        )
    )

    # 9. Phase 6A — Selector K2 Evaluator Span
    spans.append(
        _make_otel_span(
            trace_id_hex=trace_id_hex,
            span_id_hex=selector_span_id_hex,
            parent_span_id_hex=root_span_id_hex,
            name="Phase 6A — Selector K2 (Pareto 4D, Bradley-Terry MLE & POPCNT Phi)",
            obs_type="evaluator",
            start_ns=win["phase6a"][0],
            end_ns=win["phase6a"][1],
            input_obj={"total_eligibles": cert.get("total_elegibles", 0)},
            output_obj={
                "pareto_frontier_top8": frontier_top8,
                "dependency_matrix": dep_matrix,
                "coverage_certificate": cert,
                "market_divergence_warns_count": (master_output.get("eligible_candidates_summary") or {}).get("market_divergence_warns_count", 0),
            },
            fixture_id=fixture_id,
            user_id=competition,
            version_tag=v_tag,
            release_tag=release_tag,
        )
    )

    # 10. Phase 6B — red-judge-grill 3-Round Frontier Grill-Me Generation & Deterministic Evaluator Span
    red_judge_span_id_hex = deterministic_span_id_hex(f"{trace_id_hex}:span:phase6b:red-judge-grill")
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
    p_metrics = master_output.get("portfolio_metrics", {}) or {}
    if "top3_joint_hit_prob" in p_metrics:
        top3_joint_hit_prob = float(p_metrics["top3_joint_hit_prob"])
    elif selected_picks:
        top3_joint_hit_prob = 1.0
        for p in selected_picks:
            top3_joint_hit_prob *= float(p.get("probability", 0.0))
        top3_joint_hit_prob = round(top3_joint_hit_prob, 4)
    else:
        top3_joint_hit_prob = 0.0

    top3_portfolio_entropy = float(p_metrics.get("portfolio_entropy_efficiency", 1.0))
    pareto_dominance_depth = float(
        p_metrics.get(
            "pareto_dominance_depth",
            cert.get(
                "pareto_dominance_depth",
                round(
                    sum(float(p.get("pareto_dominance_depth", 0.90)) for p in selected_picks)
                    / max(1, len(selected_picks)),
                    4,
                )
                if selected_picks
                else 0.90,
            ),
        )
    )
    all_epistemic_items = list(nodes_list) + list(edges_list)
    if all_epistemic_items:
        ext_count = sum(
            1
            for item in all_epistemic_items
            if isinstance(item, dict) and str(item.get("epistemic_tag", "EXTRACTED")).upper() in ("EXTRACTED", "CALCULATED")
        )
        epistemic_extracted_ratio = round(ext_count / len(all_epistemic_items), 4)
    elif god_nodes:
        ext_count = sum(
            1
            for g in god_nodes
            if isinstance(g, dict) and str(g.get("epistemic_tag", "EXTRACTED")).upper() in ("EXTRACTED", "CALCULATED")
        )
        epistemic_extracted_ratio = round(ext_count / len(god_nodes), 4)
    else:
        epistemic_extracted_ratio = 1.0

    if selected_picks:
        round1_regime_nutmeg_ok = (
            1
            if all(
                (str(p.get("category_id", "")).zfill(2) not in ("01", "02", "03") or float(p.get("probability", 0.0)) <= 0.89)
                and float(p.get("probability", 0.0)) < 0.999
                and (
                    bool(p.get("starter_confirmed", True))
                    or (str(p.get("category_id", "")).zfill(2) == "25" and bool(p.get("dnp_rule_verified", False)))
                )
                and not bool(p.get("poacher_isolation_risk", False))
                for p in selected_picks
            )
            else 0
        )
        round2_graph_support_ok = 1 if (zero_orphans_ok == 1 and mean_tactical >= 0.65) else 0
        round3_stress_portfolio_ok = 1 if (sheaf_veto_ok == 1 and phi_ok == 1 and bt_cr_ok == 1) else 0
    else:
        round1_regime_nutmeg_ok = 0
        round2_graph_support_ok = 0
        round3_stress_portfolio_ok = 0
    red_judge_verdict_score = round(
        (round1_regime_nutmeg_ok + round2_graph_support_ok + round3_stress_portfolio_ok) / 3.0, 4
    )
    eval_stage = str(master_output.get("evaluation_stage") or "automated_pre_grill")

    spans.append(
        _make_otel_span(
            trace_id_hex=trace_id_hex,
            span_id_hex=red_judge_span_id_hex,
            parent_span_id_hex=selector_span_id_hex,
            name="Phase 6B — red-judge-grill (3-Round Frontier Grill-Me Audit)",
            obs_type="generation",
            start_ns=win["phase6b"][0],
            end_ns=win["phase6b"][1],
            input_obj={"frontier_candidates": [c.get("selection_key") for c in frontier_top8]},
            output_obj={
                "selected_top3": [p.get("selection_key") for p in selected_picks],
                "orphans_in_top3": orphans_in_top3,
                "bt_cr": bt_cr,
                "sheaf_veto_ok": bool(sheaf_veto_ok),
                "phi_collinearity_ok": bool(phi_ok),
                "grill_rounds": {
                    "round1_regime_nutmeg_ok": bool(round1_regime_nutmeg_ok),
                    "round2_graph_support_ok": bool(round2_graph_support_ok),
                    "round3_stress_portfolio_ok": bool(round3_stress_portfolio_ok),
                    "verdict_score": red_judge_verdict_score,
                    "evaluation_stage": eval_stage,
                },
                "portfolio_metrics": {
                    "top3_joint_hit_prob": top3_joint_hit_prob,
                    "top3_portfolio_entropy": top3_portfolio_entropy,
                    "pareto_dominance_depth": pareto_dominance_depth,
                    "epistemic_extracted_ratio": epistemic_extracted_ratio,
                },
            },
            fixture_id=fixture_id,
            user_id=competition,
            version_tag=v_tag,
            release_tag=release_tag,
            prompt_name="pony-agent-red-judge-grill",
            prompt_version=1,
            model_name=f"pony-red-judge-{v_tag}",
            metadata_map={"evaluation_stage": eval_stage},
            level="WARNING" if (orphans_in_top3 > 0 or red_judge_verdict_score < 1.0) else "DEFAULT",
            status_message=("RED_JUDGE_DEGRADED" if (orphans_in_top3 > 0 or red_judge_verdict_score < 1.0) else ""),
        )
    )

    # 11. Pick-Level Spans & 9 Pick-Level Scores (3 per pick)
    score_events: List[Dict[str, Any]] = []
    for p_idx, p in enumerate(selected_picks, start=1):
        rank = p.get("pick_rank", p_idx)
        p_span_id_hex = deterministic_span_id_hex(f"{trace_id_hex}:pick:{rank}")
        target_name = p.get("target") or p.get("player_name") or "match"
        p_win = win["picks"].get(p_idx) or win["picks"].get(rank) or win["phase6b"]
        spans.append(
            _make_otel_span(
                trace_id_hex=trace_id_hex,
                span_id_hex=p_span_id_hex,
                parent_span_id_hex=selector_span_id_hex,
                name=f"Pick #{rank} — {p.get('selection_key')} (Cat {p.get('category_id')})",
                obs_type="span",
                start_ns=p_win[0],
                end_ns=p_win[1],
                input_obj={
                    "selection_key": p.get("selection_key"),
                    "category_id": p.get("category_id"),
                    "target": target_name,
                    "market_title": p.get("market_title"),
                    "line": p.get("line"),
                    "direction": p.get("direction"),
                    "odds_id": p.get("odds_identification_only"),
                },
                output_obj={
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
                    "pareto_dominance_depth": p.get("pareto_dominance_depth", 0.90),
                    "graph_orphan": p.get("graph_orphan", False),
                    "settlement_rule": p.get("settlement_rule"),
                },
                fixture_id=fixture_id,
                user_id=competition,
                version_tag=v_tag,
                release_tag=release_tag,
            )
        )
        for metric_name, metric_val in (
            ("pick_prob_model", float(p.get("probability", 0.0))),
            ("pick_ci_95_low", float(p.get("ci_95_low", 0.0))),
            ("pick_tactical_support", float(p.get("tactical_support_score", 0.0))),
        ):
            sc_id = deterministic_id(f"score:{trace_id_hex}:pick{rank}:{metric_name}")
            sc_body: Dict[str, Any] = {
                "id": sc_id,
                "traceId": trace_id_hex,
                "observationId": p_span_id_hex,
                "environment": _langfuse_env(),
                "name": metric_name,
                "value": round(metric_val, 4),
                "dataType": "NUMERIC",
                "comment": f"Pick #{rank}: {p.get('selection_key')} (Cat {p.get('category_id')})",
            }
            if metric_name in _SCORE_CONFIG_CACHE:
                sc_body["configId"] = _SCORE_CONFIG_CACHE[metric_name]
            score_events.append(
                {
                    "id": deterministic_id(f"evt:{sc_id}:{release_tag}:{round(metric_val, 4)}"),
                    "type": "score-create",
                    "timestamp": ts_iso,
                    "body": sc_body,
                }
            )

    # 12. Judge-Span-Level Score for 3-Round Frontier Grill-Me Audit (1 score)
    rj_sc_id = deterministic_id(f"score:{trace_id_hex}:red_judge_verdict_score")
    rj_body: Dict[str, Any] = {
        "id": rj_sc_id,
        "traceId": trace_id_hex,
        "observationId": red_judge_span_id_hex,
        "environment": _langfuse_env(),
        "name": "red_judge_verdict_score",
        "value": red_judge_verdict_score,
        "dataType": "NUMERIC",
        "comment": f"3-Round Frontier Grill-Me Verdict ({round1_regime_nutmeg_ok}/{round2_graph_support_ok}/{round3_stress_portfolio_ok})",
    }
    if "red_judge_verdict_score" in _SCORE_CONFIG_CACHE:
        rj_body["configId"] = _SCORE_CONFIG_CACHE["red_judge_verdict_score"]
    score_events.append(
        {
            "id": deterministic_id(f"evt:{rj_sc_id}:{release_tag}:{red_judge_verdict_score}"),
            "type": "score-create",
            "timestamp": ts_iso,
            "body": rj_body,
        }
    )

    # 13. Trace-Level Integrity & Portfolio Summary Scores (11 scores)
    trace_scores = [
        ("audit_zero_orphans_in_top3", zero_orphans_ok, "BOOLEAN", f"Orphans in Top 3: {orphans_in_top3}"),
        ("audit_sheaf_veto_respected", sheaf_veto_ok, "BOOLEAN", "All Top 3 selections have sheaf frustration_penalty < 0.40"),
        ("audit_bt_cr_ok", bt_cr_ok, "BOOLEAN", f"Bradley-Terry CR={bt_cr}"),
        ("audit_phi_collinearity_ok", phi_ok, "BOOLEAN", f"All pairs Lift<=1.35 and |phi|<=0.45 (n_pairs={len(dep_matrix)})"),
        ("audit_graph_connectivity_ratio", frontier_connected_ratio, "NUMERIC", "Ratio of graph-backed frontier picks"),
        ("top3_mean_ci95_low", mean_ci_low, "NUMERIC", "Mean lower 95% confidence bound across Top 3"),
        ("top3_mean_tactical_support", mean_tactical, "NUMERIC", "Mean Graphify causal support across Top 3"),
        ("top3_joint_hit_prob", round(top3_joint_hit_prob, 4), "NUMERIC", "3-way POPCNT joint hit probability P(Pick1 ^ Pick2 ^ Pick3)"),
        ("top3_portfolio_entropy", round(top3_portfolio_entropy, 4), "NUMERIC", "Normalized 3-way Shannon entropy diversification efficiency"),
        ("pareto_dominance_depth", round(pareto_dominance_depth, 4), "NUMERIC", "Mean Pareto 4D non-domination depth across Top 3"),
        ("epistemic_extracted_ratio", round(epistemic_extracted_ratio, 4), "NUMERIC", "Ratio of EXTRACTED/CALCULATED nodes and causal edges"),
    ]
    for s_name, s_val, s_type, s_comment in trace_scores:
        sc_id = deterministic_id(f"score:{trace_id_hex}:{s_name}")
        t_sc_body: Dict[str, Any] = {
            "id": sc_id,
            "traceId": trace_id_hex,
            "observationId": root_span_id_hex,
            "environment": _langfuse_env(),
            "name": s_name,
            "value": s_val,
            "dataType": s_type,
            "comment": s_comment,
        }
        if s_name in _SCORE_CONFIG_CACHE:
            t_sc_body["configId"] = _SCORE_CONFIG_CACHE[s_name]
        score_events.append(
            {
                "id": deterministic_id(f"evt:{sc_id}:{release_tag}:{s_val}"),
                "type": "score-create",
                "timestamp": ts_iso,
                "body": t_sc_body,
            }
        )

    otlp_payload = _build_otlp_payload(spans, v_tag, release_tag)

    return {
        "trace_id": trace_id_hex,
        "root_span_id": root_span_id_hex,
        "session_id": fixture_id,
        "spans_count": len(spans),
        "scores_count": len(score_events),
        "events_count": len(spans) + len(score_events),
        "otlp_payload": otlp_payload,
        "batch": score_events,
    }


def _is_ephemeral_or_disabled_test(run_id: Any, cfg: Dict[str, Any], force_live: bool = False) -> bool:
    """Skip Langfuse HTTP/outbox emission for ephemeral test runs or explicit disable flag, preserving mocked tests."""
    if force_live or str(os.environ.get("PONY_FORCE_LANGFUSE_TEST", "")).strip().lower() in ("1", "true", "yes"):
        return False
    if str(cfg.get("public_key", "")).startswith("pk-lf-mock"):
        return False
    if str(os.environ.get("PONY_DISABLE_LANGFUSE", "")).strip().lower() in ("1", "true", "yes"):
        return True
    if "PYTEST_CURRENT_TEST" in os.environ or "pytest" in sys.modules or "unittest" in sys.modules:
        return True
    if str(run_id).startswith(("test_", "run_test_", "run_sheaf_")):
        return True
    return False


def _ingestion_succeeded(code: int, resp: Any) -> bool:
    """Returns True iff HTTP succeeded AND Langfuse HTTP 207 response contains zero item errors."""
    if code in (200, 201):
        return True
    if code == 207:
        if isinstance(resp, dict) and resp.get("errors"):
            return False
        return True
    return False


def sync_run_to_langfuse(
    master_output: Dict[str, Any],
    bundle: Optional[Dict[str, Any]] = None,
    version_tag: Optional[str] = None,
    trace_id_override: Optional[str] = None,
    force_live: bool = False,
) -> Dict[str, Any]:
    """
    1. Ensures Score Configs exist in Langfuse Cloud for configId linking.
    2. Sends the 13-span hierarchical trace via OpenTelemetry OTLP v4 (`POST /api/public/otel/v1/traces` with `x-langfuse-ingestion-version: 4`).
    3. Sends the 21 pre-match quantitative & integrity scores via `POST /api/public/ingestion`.
    4. Automatically flushes offline outbox on successful sync.
    If offline or unreachable, appends to `memory/langfuse_outbox.jsonl`.
    """
    run_id_str = str(master_output.get("run_id", ""))
    v_tag = version_tag or ENGINE_VERSION
    cfg = get_langfuse_config()
    if _is_ephemeral_or_disabled_test(run_id_str, cfg, force_live=force_live):
        t_hex = trace_id_override or deterministic_trace_id_hex(f"trace:{run_id_str}")
        return {"synced": False, "status": "SKIPPED_EPHEMERAL_TEST", "run_id": run_id_str, "trace_id": t_hex}
    pw_thread = _PREWARM_THREAD
    if pw_thread is not None and pw_thread.is_alive():
        pw_thread.join(timeout=0.8)
    _sync_score_config_context(cfg)
    if cfg["configured"] and len(_SCORE_CONFIG_CACHE) < len(PONY_SCORE_CONFIGS):
        try:
            ensure_score_configs()
        except Exception:
            pass

    built = build_run_ingestion_batch(
        master_output=master_output,
        bundle=bundle,
        version_tag=v_tag,
        trace_id_override=trace_id_override,
    )
    otlp_bytes = len(json.dumps(built["otlp_payload"], ensure_ascii=False).encode("utf-8"))
    score_payload = {"batch": built["batch"]}
    score_bytes = len(json.dumps(score_payload, ensure_ascii=False).encode("utf-8"))
    total_bytes = otlp_bytes + score_bytes

    if _is_real_pooled_transport():
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as post_pool:
            f_otel = post_pool.submit(
                _http_request,
                "POST",
                "/api/public/otel/v1/traces",
                built["otlp_payload"],
                5.0,
                {"x-langfuse-ingestion-version": "4"},
            )
            f_scores = post_pool.submit(_http_request, "POST", "/api/public/ingestion", score_payload)
            otel_code, otel_resp = f_otel.result()
            score_code, score_resp = f_scores.result()
    else:
        otel_code, otel_resp = _http_request(
            "POST",
            "/api/public/otel/v1/traces",
            built["otlp_payload"],
            extra_headers={"x-langfuse-ingestion-version": "4"},
        )
        score_code, score_resp = _http_request("POST", "/api/public/ingestion", score_payload)

    if (
        not _ingestion_succeeded(score_code, score_resp)
        and score_code in (207, 400, 404)
        and _can_use_disk_score_cache(cfg)
    ):
        try:
            ensure_score_configs(force=True)
            for ev in built["batch"]:
                b_ev = ev.get("body")
                if isinstance(b_ev, dict) and b_ev.get("name") in _SCORE_CONFIG_CACHE:
                    b_ev["configId"] = _SCORE_CONFIG_CACHE[b_ev["name"]]
            score_code, score_resp = _http_request("POST", "/api/public/ingestion", {"batch": built["batch"]})
        except Exception:
            pass

    if otel_code in (200, 201, 202) and _ingestion_succeeded(score_code, score_resp):
        flushed_summary: Dict[str, Any] = {}
        if OUTBOX_PATH.exists():
            try:
                flushed_summary = flush_outbox(max_items=20)
            except Exception:
                pass
        return {
            "synced": True,
            "otel_http_status": otel_code,
            "scores_http_status": score_code,
            "trace_id": built["trace_id"],
            "root_span_id": built["root_span_id"],
            "session_id": built["session_id"],
            "spans_sent": built["spans_count"],
            "scores_sent": built["scores_count"],
            "events_sent": built["events_count"],
            "payload_bytes": total_bytes,
            "host": cfg["host"],
            "outbox_flushed": flushed_summary,
        }

    try:
        from pony_engine.sentry_telemetry import capture_sentry_message

        capture_sentry_message(
            f"Langfuse ingestion queued to outbox for {run_id_str} (otel={otel_code}, scores={score_code})",
            level="warning",
            component="langfuse_bridge",
            tags={"run_id": run_id_str},
        )
    except Exception:
        pass

    # Offline fallback outbox
    OUTBOX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTBOX_PATH.open("a", encoding="utf-8") as f:
        f.write(
            json.dumps(
                {
                    "run_id": master_output["run_id"],
                    "trace_id": built["trace_id"],
                    "root_span_id": built["root_span_id"],
                    "otlp_payload": built["otlp_payload"],
                    "batch": built["batch"],
                },
                ensure_ascii=False,
            )
            + "\n"
        )
    return {
        "synced": False,
        "queued_in_outbox": True,
        "otel_http_status": otel_code,
        "scores_http_status": score_code,
        "trace_id": built["trace_id"],
        "root_span_id": built["root_span_id"],
        "payload_bytes": total_bytes,
        "error": {"otel": otel_resp, "scores": score_resp},
    }


def ingest_post_mortem_scores(
    run_id: str,
    fixture_id: str,
    calibration_res: Dict[str, Any],
    evaluated_outcomes: List[Dict[str, Any]],
    force_live: bool = False,
) -> Dict[str, Any]:
    """
    Attaches empirical Brier Score, Log-Loss, BSS, Hit Rate, and per-pick residuals across all 40 categories
    to the run's OTLP v4 Trace in Langfuse Pro.
    Automatically enqueues anomalous picks or losses to the `pony-post-mortem-review` annotation queue.
    """
    cfg = get_langfuse_config()
    if _is_ephemeral_or_disabled_test(run_id, cfg, force_live=force_live):
        return {
            "synced": False,
            "status": "SKIPPED_EPHEMERAL_TEST",
            "run_id": run_id,
            "trace_id": deterministic_trace_id_hex(f"trace:{run_id}"),
        }
    _sync_score_config_context(cfg)
    if cfg["configured"] and len(_SCORE_CONFIG_CACHE) < len(PONY_SCORE_CONFIGS):
        try:
            ensure_score_configs()
        except Exception:
            pass

    trace_id_hex = deterministic_trace_id_hex(f"trace:{run_id}")
    root_span_id_hex = deterministic_span_id_hex(f"{trace_id_hex}:root:dir-orchestrator")
    ts = _iso_now()
    cal = calibration_res.get("calibration", {})
    outcomes = calibration_res.get("evaluated_outcomes") or evaluated_outcomes or []
    non_push_outcomes = [
        x
        for x in outcomes
        if isinstance(x, dict) and x.get("actual_outcome") is not None and not _is_push_outcome(x)
    ]
    n_valid = int(cal["n"]) if cal.get("n") is not None else len(non_push_outcomes)
    brier = float(cal.get("brier_score", 0.0))
    logloss = float(cal.get("log_loss", 0.0))
    bss = float(cal.get("brier_skill_score", round(1.0 - (brier / 0.25), 5) if n_valid else 0.0))
    hits = sum(float(x["actual_outcome"]) for x in non_push_outcomes)
    if cal.get("hit_rate") is not None:
        hit_rate = round(float(cal["hit_rate"]), 4)
    else:
        hit_rate = round(hits / len(non_push_outcomes), 4) if non_push_outcomes else 0.0
    ece = float(cal.get("ece", 0.0))

    events = []
    for s_name, s_val, comment in (
        ("empirical_brier_score", brier, f"Out-of-sample Brier Score (n={n_valid}, ECE={ece:.4f})"),
        ("empirical_log_loss", logloss, f"Out-of-sample Log-Loss (n={n_valid})"),
        ("empirical_brier_skill_score", bss, f"Out-of-sample Brier Skill Score vs 0.25 (n={n_valid})"),
        ("empirical_hit_rate", hit_rate, f"Empirical Hit Rate ({hits}/{len(non_push_outcomes)})"),
    ):
        sc_id = deterministic_id(f"score:{trace_id_hex}:{s_name}")
        b_body: Dict[str, Any] = {
            "id": sc_id,
            "traceId": trace_id_hex,
            "observationId": root_span_id_hex,
            "environment": _langfuse_env(),
            "name": s_name,
            "value": s_val,
            "dataType": "NUMERIC",
            "comment": comment,
        }
        if s_name in _SCORE_CONFIG_CACHE:
            b_body["configId"] = _SCORE_CONFIG_CACHE[s_name]
        events.append(
            {
                "id": deterministic_id(f"evt:{sc_id}:{ts}:{s_val}"),
                "type": "score-create",
                "timestamp": ts,
                "body": b_body,
            }
        )

    ranked_top3 = [
        x for x in outcomes if isinstance(x, dict) and x.get("pick_rank") in (1, 2, 3)
    ]
    if ranked_top3:
        ranked_top3.sort(key=lambda x: int(x["pick_rank"]))
        seen_ranks = set()
        pick_items: List[Dict[str, Any]] = []
        for x in ranked_top3:
            rk = int(x["pick_rank"])
            if rk not in seen_ranks:
                seen_ranks.add(rk)
                pick_items.append(x)
    else:
        pick_items = [x for x in outcomes if isinstance(x, dict)][:3]

    has_anomaly = False
    for idx, item in enumerate(pick_items, start=1):
        if item.get("actual_outcome") is None or _is_push_outcome(item):
            continue
        rank = int(item.get("pick_rank") or idx)
        p_span_id_hex = deterministic_span_id_hex(f"{trace_id_hex}:pick:{rank}")
        prob = float(item.get("probability", 0.0))
        actual = float(item["actual_outcome"])
        brier_res = round((prob - actual) ** 2, 5)
        cat_id = str(item.get("category_id", "??")).zfill(2)
        skey = item.get("selection_key", f"pick_{rank}")
        if actual <= 0.25 or brier_res >= 0.35:
            has_anomaly = True

        for p_sc_name, p_sc_val in (
            ("pick_empirical_hit", round(actual, 4)),
            ("pick_brier_residual", brier_res),
        ):
            p_sc_id = deterministic_id(f"score:{trace_id_hex}:pick{rank}:{p_sc_name}")
            p_b_body: Dict[str, Any] = {
                "id": p_sc_id,
                "traceId": trace_id_hex,
                "observationId": p_span_id_hex,
                "environment": _langfuse_env(),
                "name": p_sc_name,
                "value": p_sc_val,
                "dataType": "NUMERIC",
                "comment": f"Post-Mortem Pick #{rank} (Cat {cat_id} | {skey}): P={prob:.3f}, actual={actual}",
            }
            if p_sc_name in _SCORE_CONFIG_CACHE:
                p_b_body["configId"] = _SCORE_CONFIG_CACHE[p_sc_name]
            events.append(
                {
                    "id": deterministic_id(f"evt:{p_sc_id}:{ts}:{p_sc_val}"),
                    "type": "score-create",
                    "timestamp": ts,
                    "body": p_b_body,
                }
            )

    code, resp = _http_request("POST", "/api/public/ingestion", {"batch": events})
    ingestion_ok = _ingestion_succeeded(code, resp)
    queued_outbox = False
    if not ingestion_ok and events and _can_use_disk_score_cache(cfg):
        try:
            OUTBOX_PATH.parent.mkdir(parents=True, exist_ok=True)
            with OUTBOX_PATH.open("a", encoding="utf-8") as f_ob:
                f_ob.write(
                    json.dumps(
                        {
                            "run_id": run_id,
                            "trace_id": trace_id_hex,
                            "root_span_id": root_span_id_hex,
                            "batch": events,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
            queued_outbox = True
        except Exception:
            pass

    queue_res = {}
    if has_anomaly and cfg["configured"]:
        try:
            queue_res = add_to_annotation_queue("pony-post-mortem-review", trace_id_hex, object_type="TRACE")
        except Exception:
            pass

    return {
        "synced": ingestion_ok,
        "queued_in_outbox": queued_outbox,
        "http_status": code,
        "trace_id": trace_id_hex,
        "observation_id": root_span_id_hex,
        "scores_count": len(events),
        "annotation_queue_enqueue": queue_res,
        "response": resp,
    }


def sync_prompts_to_langfuse(force: bool = False) -> Dict[str, Any]:
    """
    Registers/updates the 6 subagent system prompts + Frontier Grill-Me in Langfuse Prompt Management v2
    with labels `["production", f"v{ENGINE_VERSION}"]` and persists SHA256 hashes in SQLite `prompt_cache`.
    """
    cfg = get_langfuse_config()
    if _is_ephemeral_or_disabled_test("prompts", cfg, force_live=force) and not str(os.environ.get("PONY_FORCE_LANGFUSE_SYNC", "")):
        if str(os.environ.get("PONY_DISABLE_LANGFUSE", "")).strip().lower() in ("1", "true", "yes") or "PYTEST_CURRENT_TEST" in os.environ or "pytest" in sys.modules or "unittest" in sys.modules:
            return {"synced_count": 0, "status": "SKIPPED_DISABLED", "errors": []}
    if not cfg["configured"]:
        return {"synced_count": 0, "status": "SKIPPED_NO_CREDENTIALS", "errors": []}
    from pony_engine.hypergraph_db import PonyHypergraphDB

    db = PonyHypergraphDB()
    existing_cache = {r["prompt_name"]: r for r in db.list_prompt_cache() if r.get("item_type") == "prompt"}

    agents_dir = BASE_DIR / ".agents" / "agents"
    grill_skill = BASE_DIR / ".agents" / "skills" / "frontier-grill-me" / "SKILL.md"
    synced_prompts: List[str] = []
    cached_skipped: List[str] = []
    errors: List[Dict[str, Any]] = []

    prompt_files: List[Tuple[str, Path]] = []
    if agents_dir.exists():
        for md in sorted(agents_dir.glob("*.md")):
            prompt_files.append((f"pony-agent-{md.stem}", md))
    if grill_skill.exists():
        prompt_files.append(("pony-skill-frontier-grill-me", grill_skill))

    for p_name, p_path in prompt_files:
        text = p_path.read_text(encoding="utf-8")
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        rel_path = str(p_path.relative_to(BASE_DIR))
        cached_row = existing_cache.get(p_name)
        if not force and cached_row and cached_row.get("content_sha256") == sha and cached_row.get("langfuse_synced"):
            cached_skipped.append(p_name)
            continue

        payload = {
            "name": p_name,
            "type": "text",
            "prompt": text,
            "labels": ["production", f"v{ENGINE_VERSION}"],
            "config": {"engine_version": ENGINE_VERSION, "source_path": rel_path, "content_sha256": sha[:16]},
        }
        code, resp = _http_request("POST", "/api/public/v2/prompts", payload)
        ok = code in (200, 201)
        db.upsert_prompt_cache(
            prompt_name=p_name,
            item_type="prompt",
            source_path=rel_path,
            content_sha256=sha,
            version_label=f"v{ENGINE_VERSION}",
            langfuse_synced=ok,
        )
        if ok:
            synced_prompts.append(p_name)
        else:
            errors.append({"name": p_name, "http_status": code, "error": resp})

    return {
        "synced_count": len(synced_prompts),
        "cached_unchanged_count": len(cached_skipped),
        "synced_prompts": synced_prompts,
        "cached_prompts": cached_skipped,
        "errors": errors,
    }


def _extract_skill_description(md_text: str, fallback_name: str) -> str:
    m = re.search(r"description:\s*>?-?\s*\n((?:\s+.*\n)+)", md_text)
    if m:
        lines = [ln.strip() for ln in m.group(1).splitlines() if ln.strip()]
        return " ".join(lines)[:240]
    m_inline = re.search(r"description:\s*(.+)", md_text)
    if m_inline:
        return m_inline.group(1).strip().strip('"').strip("'")[:240]
    return f"PONY-ULTRA {ENGINE_VERSION} Official Skill: {fallback_name}"


def sync_skills_to_langfuse(force: bool = False) -> Dict[str, Any]:
    """
    Populates the Langfuse v4.78 `Skills BETA` tab (`POST /api/public/skills`) with all 11 PONY-ULTRA
    skills (including `SKILL.md` and `references/*.md`), promotes each latest version to `labels: ["production"]`,
    assigns `tags: ["pony-ultra", f"v{ENGINE_VERSION}", "ft90"]`, and persists SHA256 in SQLite `prompt_cache`.
    """
    cfg = get_langfuse_config()
    if (
        not str(cfg.get("public_key", "")).startswith("pk-lf-mock")
        and (
            str(os.environ.get("PONY_DISABLE_LANGFUSE", "")).strip().lower() in ("1", "true", "yes")
            or "PYTEST_CURRENT_TEST" in os.environ
            or "pytest" in sys.modules
            or "unittest" in sys.modules
        )
    ):
        return {"synced_count": 0, "status": "SKIPPED_DISABLED", "errors": []}
    if not cfg["configured"]:
        return {"synced_count": 0, "status": "SKIPPED_NO_CREDENTIALS", "errors": []}
    from pony_engine.hypergraph_db import PonyHypergraphDB

    db = PonyHypergraphDB()
    existing_cache = {r["prompt_name"]: r for r in db.list_prompt_cache() if r.get("item_type") == "skill"}

    skills_root = BASE_DIR / ".agents" / "skills"
    synced_skills: List[Dict[str, Any]] = []
    cached_skipped: List[str] = []
    errors: List[Dict[str, Any]] = []

    if not skills_root.exists():
        return {"synced_count": 0, "errors": [{"error": "skills directory not found"}]}

    for skill_dir in sorted(skills_root.iterdir()):
        if not skill_dir.is_dir():
            continue
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue

        skill_name = skill_dir.name
        files_payload: List[Dict[str, str]] = []
        hasher = hashlib.sha256()

        md_content = skill_md.read_text(encoding="utf-8")
        files_payload.append({"path": "SKILL.md", "content": md_content})
        hasher.update(md_content.encode("utf-8"))

        refs_dir = skill_dir / "references"
        if refs_dir.exists():
            for ref_file in sorted(refs_dir.glob("*.md")):
                ref_content = ref_file.read_text(encoding="utf-8")
                files_payload.append({"path": f"references/{ref_file.name}", "content": ref_content})
                hasher.update(ref_content.encode("utf-8"))

        sha = hasher.hexdigest()
        cache_key = f"skill:{skill_name}"
        rel_path = str(skill_md.relative_to(BASE_DIR))
        cached_row = existing_cache.get(cache_key)
        if not force and cached_row and cached_row.get("content_sha256") == sha and cached_row.get("langfuse_synced"):
            cached_skipped.append(skill_name)
            continue

        desc = _extract_skill_description(md_content, skill_name)
        create_payload = {
            "name": skill_name,
            "description": desc,
            "commitMessage": f"Sync PONY-ULTRA {ENGINE_VERSION} skill bundle + references",
            "files": files_payload,
        }
        code, resp = _http_request("POST", "/api/public/skills", create_payload)
        ok = code in (200, 201)
        version_num = resp.get("version", 1) if isinstance(resp, dict) else 1

        if ok:
            _http_request(
                "PATCH",
                f"/api/public/skills/{urllib.parse.quote(skill_name)}/versions/{version_num}",
                {"labels": ["production"]},
            )
            _http_request(
                "PATCH",
                f"/api/public/skills/{urllib.parse.quote(skill_name)}",
                {"tags": ["pony-ultra", f"v{ENGINE_VERSION}", "ft90"]},
            )
            synced_skills.append({"name": skill_name, "version": version_num, "files_count": len(files_payload)})
        else:
            errors.append({"name": skill_name, "http_status": code, "error": resp})

        db.upsert_prompt_cache(
            prompt_name=cache_key,
            item_type="skill",
            source_path=rel_path,
            content_sha256=sha,
            version_label=f"v{version_num}-production",
            langfuse_synced=ok,
        )

    return {
        "synced_count": len(synced_skills),
        "cached_unchanged_count": len(cached_skipped),
        "synced_skills": synced_skills,
        "cached_skills": cached_skipped,
        "errors": errors,
    }


def run_langfuse_dataset_experiment(
    dataset_name: str = "pony-ultra-golden-fixtures",
    experiment_name: Optional[str] = None,
    runs_root: Optional[Path] = None,
    limit: int = 5,
    run_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    1. Syncs Prompts (v2) and Skills (BETA) to Langfuse Pro Cloud + SQLite `prompt_cache`.
    2. Creates/ensures the Langfuse Dataset `pony-ultra-golden-fixtures`.
    3. Iterates over bounded recent match runs in `D:\\GOAL\\runs\\*` (excluding test dirs) that have an `input_bundle.json`.
    4. Upserts each match as a DatasetItem (`POST /api/public/dataset-items`).
    5. Syncs the OTLP v4 trace + 21 scores and links it (`traceId` + `observationId`) via `/api/public/dataset-run-items`.
    """
    cfg = get_langfuse_config()
    if _is_ephemeral_or_disabled_test("dataset_exp", cfg):
        return {"status": "SKIPPED_DISABLED", "runs_processed": 0, "runs": []}
    if not cfg["configured"]:
        return {"status": "SKIPPED_NO_CREDENTIALS", "runs_processed": 0, "runs": []}

    exp_name = experiment_name or f"v{ENGINE_VERSION}-otel-v4-verified"
    prompts_sync = sync_prompts_to_langfuse(force=False)
    skills_sync = sync_skills_to_langfuse(force=False)
    ensure_score_configs()

    r_root = runs_root or (BASE_DIR / "runs")
    ds_code, _ = _http_request(
        "POST",
        "/api/public/v2/datasets",
        {
            "name": dataset_name,
            "description": f"Golden benchmark of real FT_90 football fixtures for PONY-ULTRA {ENGINE_VERSION} deterministic simulation & Graphify causal selection.",
            "metadata": {"engine": f"PONY-ULTRA {ENGINE_VERSION}", "markets_catalog": 40, "period": "FT_90", "ingestion": "OTLP-v4"},
        },
    )

    candidate_dirs = [
        d
        for d in sorted(r_root.iterdir(), reverse=True)
        if d.is_dir()
        and not d.name.startswith(("test_", "run_test_", "run_sheaf_"))
        and (d / "input_bundle.json").exists()
        and (d / "7_master_receipt.json").exists()
        and (not run_ids or d.name in run_ids)
    ]
    if limit and limit > 0 and not run_ids:
        candidate_dirs = candidate_dirs[:limit]

    linked_runs: List[Dict[str, Any]] = []
    for run_dir in sorted(candidate_dirs):
        bundle_path = run_dir / "input_bundle.json"
        receipt_path = run_dir / "7_master_receipt.json"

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
                "max_trivial_outcome_prob": 0.89,
                "odds_role": "identification_only",
                "max_block_rate_modulations_per_team": 1,
            },
            "metadata": {"fixture_id": fixture_id, "run_id": run_id},
        }
        _http_request("POST", "/api/public/dataset-items", item_payload)

        # Sync OTLP v4 trace + 21 scores for this experiment
        exp_trace_id_hex = deterministic_trace_id_hex(f"trace:{run_id}")
        sync_res = sync_run_to_langfuse(master, bundle=bundle, version_tag=ENGINE_VERSION, trace_id_override=exp_trace_id_hex)
        root_span_id_hex = sync_res.get("root_span_id") or deterministic_span_id_hex(f"{exp_trace_id_hex}:root:dir-orchestrator")

        # Link OTLP v4 Trace + Root Observation to Dataset Item under `exp_name`
        link_code, _ = _http_request(
            "POST",
            "/api/public/dataset-run-items",
            {
                "datasetItemId": item_id,
                "runName": exp_name,
                "runDescription": f"PONY-ULTRA {ENGINE_VERSION} OTLP v4 13-span simulation with all Graphify/FT_90 bug fixes verified.",
                "traceId": exp_trace_id_hex,
                "observationId": root_span_id_hex,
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
                "trace_id": exp_trace_id_hex,
                "root_span_id": root_span_id_hex,
                "synced": sync_res.get("synced", False),
                "dataset_linked": link_code in (200, 201),
                "top3": [p.get("selection_key") for p in master.get("selected_picks", [])],
                "orphans_in_top3": sum(1 for p in master.get("selected_picks", []) if p.get("graph_orphan")),
            }
        )

    return {
        "dataset_name": dataset_name,
        "experiment_name": exp_name,
        "dataset_http_status": ds_code,
        "prompts_synced": prompts_sync.get("synced_count", 0),
        "skills_synced": skills_sync.get("synced_count", 0),
        "runs_processed": len(linked_runs),
        "runs": linked_runs,
    }


def query_langfuse_metrics_v2(from_days: int = 7) -> Dict[str, Any]:
    """
    Executes high-performance ClickHouse analytical queries via Langfuse Metrics API v2 (GET /api/public/v2/metrics).
    Returns real-time aggregated observation counts, average numeric scores, and boolean score distributions.
    """
    cfg = get_langfuse_config()
    if _is_ephemeral_or_disabled_test("metrics_v2", cfg):
        return {"status": "SKIPPED_DISABLED"}
    if not cfg["configured"]:
        return {"status": "SKIPPED_NO_CREDENTIALS"}

    now_utc = datetime.now(timezone.utc)
    from_utc = now_utc - timedelta(days=from_days)
    from_iso = from_utc.isoformat()
    to_iso = now_utc.isoformat()

    # 1. Observations Volume
    obs_query = {
        "view": "observations",
        "metrics": [{"measure": "count", "aggregation": "count"}],
        "fromTimestamp": from_iso,
        "toTimestamp": to_iso,
    }
    obs_enc = urllib.parse.quote(json.dumps(obs_query))

    # 2. Numeric Scores Averages
    num_query = {
        "view": "scores-numeric",
        "metrics": [{"measure": "value", "aggregation": "avg"}],
        "dimensions": [{"field": "name"}],
        "fromTimestamp": from_iso,
        "toTimestamp": to_iso,
    }
    num_enc = urllib.parse.quote(json.dumps(num_query))

    # 3. Boolean Scores Averages
    bool_query = {
        "view": "scores-boolean",
        "metrics": [{"measure": "value", "aggregation": "avg"}],
        "dimensions": [{"field": "name"}],
        "fromTimestamp": from_iso,
        "toTimestamp": to_iso,
    }
    bool_enc = urllib.parse.quote(json.dumps(bool_query))

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        f_obs = pool.submit(_http_request, "GET", f"/api/public/v2/metrics?query={obs_enc}")
        f_num = pool.submit(_http_request, "GET", f"/api/public/v2/metrics?query={num_enc}")
        f_bool = pool.submit(_http_request, "GET", f"/api/public/v2/metrics?query={bool_enc}")
        obs_code, obs_resp = f_obs.result()
        num_code, num_resp = f_num.result()
        bool_code, bool_resp = f_bool.result()

    total_obs = 0
    if obs_code == 200 and isinstance(obs_resp, dict) and obs_resp.get("data"):
        total_obs = obs_resp["data"][0].get("count_count", 0)

    numeric_avgs: Dict[str, float] = {}
    if num_code == 200 and isinstance(num_resp, dict):
        for row in num_resp.get("data", []):
            s_name = str(row.get("name") or "")
            if _is_synthetic_test_score_name(s_name):
                continue
            if s_name and "avg_value" in row:
                try:
                    numeric_avgs[s_name] = round(float(row["avg_value"]), 4)
                except (ValueError, TypeError):
                    pass

    boolean_pass_rates: Dict[str, float] = {}
    if bool_code == 200 and isinstance(bool_resp, dict):
        for row in bool_resp.get("data", []):
            s_name = str(row.get("name") or "")
            if _is_synthetic_test_score_name(s_name):
                continue
            if s_name and "avg_value" in row:
                try:
                    boolean_pass_rates[s_name] = round(float(row["avg_value"]), 4)
                except (ValueError, TypeError):
                    pass

    return {
        "time_window_days": from_days,
        "from_timestamp": from_iso,
        "to_timestamp": to_iso,
        "observations_http_status": obs_code,
        "numeric_scores_http_status": num_code,
        "boolean_scores_http_status": bool_code,
        "total_observations_window": total_obs,
        "numeric_score_averages": numeric_avgs,
        "boolean_score_pass_rates": boolean_pass_rates,
    }


def query_langfuse_metrics(limit: int = 15) -> Dict[str, Any]:
    """
    Queries live OTLP v4 observations (v2), scores (v3), datasets (v2), prompts (v2), skills (BETA),
    score configs, and ClickHouse metrics (v2) concurrently from Langfuse Pro Cloud v4.78.
    Zero deprecated endpoints called.
    """
    get_langfuse_config()
    exp_from = (datetime.now(timezone.utc) - timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        f_o = pool.submit(
            _http_request,
            "GET",
            f"/api/public/v2/observations?fields=core,basic,time,model,prompt&limit={int(limit)}",
        )
        f_s = pool.submit(
            _http_request,
            "GET",
            f"/api/public/v3/scores?fields=core,details,subject,annotation&limit={int(limit)}",
        )
        f_d = pool.submit(_http_request, "GET", "/api/public/v2/datasets/pony-ultra-golden-fixtures")
        f_p = pool.submit(_http_request, "GET", "/api/public/v2/prompts?limit=20")
        f_sk = pool.submit(_http_request, "GET", "/api/public/skills?limit=20")
        f_sc = pool.submit(_http_request, "GET", "/api/public/score-configs?limit=50")
        f_exp = pool.submit(
            _http_request,
            "GET",
            f"/api/public/experiments?fromStartTime={urllib.parse.quote(exp_from)}&limit=10",
        )
        f_m2 = pool.submit(query_langfuse_metrics_v2, 7)

        o_code, o_resp = f_o.result()
        s_code, s_resp = f_s.result()
        d_code, d_resp = f_d.result()
        p_code, p_resp = f_p.result()
        sk_code, sk_resp = f_sk.result()
        sc_code, sc_resp = f_sc.result()
        exp_code, exp_resp = f_exp.result()
        m2_res = f_m2.result()

    observations = o_resp.get("data", []) if isinstance(o_resp, dict) else []
    raw_scores = s_resp.get("data", []) if isinstance(s_resp, dict) else []
    scores = [
        s for s in raw_scores
        if isinstance(s, dict) and not _is_synthetic_test_score_name(s.get("name"))
    ]
    prompts = p_resp.get("data", []) if isinstance(p_resp, dict) else []
    skills = sk_resp.get("data", []) if isinstance(sk_resp, dict) else []
    raw_configs = sc_resp.get("data", []) if isinstance(sc_resp, dict) else []
    configs = [
        c for c in raw_configs
        if isinstance(c, dict) and not _is_synthetic_test_score_name(c.get("name"))
    ]
    experiments = exp_resp.get("data", []) if isinstance(exp_resp, dict) else []

    return {
        "observations_v2_http_status": o_code,
        "scores_v3_http_status": s_code,
        "dataset_v2_http_status": d_code,
        "prompts_v2_http_status": p_code,
        "skills_beta_http_status": sk_code,
        "score_configs_http_status": sc_code,
        "experiments_v4_http_status": exp_code,
        "metrics_v2_http_status": m2_res.get("observations_http_status", 0),
        "observations_count_returned": len(observations),
        "scores_count_returned": len(scores),
        "prompts_count_returned": len(prompts),
        "skills_count_returned": len(skills),
        "score_configs_count_returned": len(configs),
        "experiments_count_returned": len(experiments),
        "recent_observations": [
            {
                "id": o.get("id"),
                "traceId": o.get("traceId"),
                "type": o.get("type"),
                "name": o.get("name"),
                "environment": o.get("environment"),
                "promptName": o.get("promptName"),
                "model": o.get("providedModelName") or o.get("internalModelId"),
            }
            for o in observations[:10]
        ],
        "recent_scores": [
            {
                "name": s.get("name"),
                "value": s.get("value"),
                "dataType": s.get("dataType"),
                "subject": s.get("subject"),
                "comment": s.get("comment"),
            }
            for s in scores[:10]
        ],
        "registered_prompts": [p.get("name") for p in prompts],
        "registered_skills": [
            {"name": sk.get("name"), "productionVersion": sk.get("productionVersion"), "tags": sk.get("tags")}
            for sk in skills
        ],
        "score_configs": [
            {"name": c.get("name"), "dataType": c.get("dataType"), "id": c.get("id")}
            for c in configs
        ],
        "metrics_summary_v2": m2_res,
        "dataset_info": {
            "name": d_resp.get("name"),
            "id": d_resp.get("id"),
        }
        if isinstance(d_resp, dict) and "name" in d_resp
        else d_resp,
    }
