"""
PONY-ULTRA 3.6 — Lightweight Full Sentry Error, Trace, Span, Log & Metric Telemetry Helper.
Zero-bloat: defers `sentry_sdk` import until runtime initialization, skips automatically
under pytest/unittest or ephemeral temp DB runs, and flushes cleanly before short-lived CLI exit.
"""
import atexit
import importlib
import os
import sys
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

try:
    from pony_engine import __version__ as ENGINE_VERSION
except Exception:
    ENGINE_VERSION = "3.6.0"

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

_INITIALIZED = False
_ATEXIT_REGISTERED = False
_NEEDS_FLUSH = False


def _has_active_sdk_client() -> bool:
    """Returns True only if sentry_sdk is already imported and has an active recording client."""
    sdk = sys.modules.get("sentry_sdk")
    if sdk is None:
        return False
    try:
        get_client = getattr(sdk, "get_client", None)
        if callable(get_client):
            client = get_client()
            is_active_fn = getattr(client, "is_active", None)
            if callable(is_active_fn) and is_active_fn() is True:
                return True
        is_init_fn = getattr(sdk, "is_initialized", None)
        if callable(is_init_fn) and is_init_fn() is True:
            return True
    except Exception:
        return False
    return False


def _transport_has_pending(sdk: Any) -> bool:
    """Checks whether the active Sentry transport worker has unfinished queued events."""
    if sdk is None:
        return False
    try:
        get_client = getattr(sdk, "get_client", None)
        if not callable(get_client):
            return False
        client = get_client()
        if client is None:
            return False
        transport = getattr(client, "transport", None)
        worker = getattr(transport, "_worker", None)
        q = getattr(worker, "_queue", None)
        if q is not None:
            unfinished = getattr(q, "unfinished_tasks", None)
            if isinstance(unfinished, int):
                return unfinished > 0
    except Exception:
        return False
    return False


def _is_initialized() -> bool:
    """Returns True if initialized, recovering _INITIALIZED across importlib.reload() when SDK is active."""
    global _INITIALIZED, _ATEXIT_REGISTERED
    if _INITIALIZED:
        return True
    if not _is_sentry_disabled() and _has_active_sdk_client():
        _INITIALIZED = True
        sdk = sys.modules.get("sentry_sdk")
        if sdk is not None and getattr(sdk, "_pony_atexit_registered", False):
            _ATEXIT_REGISTERED = True
        return True
    return False


def _atexit_flush_sentry() -> None:
    if _NEEDS_FLUSH:
        flush_sentry(timeout=0.5)


def _load_dotenv_if_needed() -> None:
    if not ENV_PATH.exists():
        return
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


def _ensure_site_packages_for_sentry() -> None:
    if not getattr(sys.flags, "no_site", 0):
        return
    candidates = [
        Path(sys.prefix) / "Lib" / "site-packages",
        Path(sys.base_prefix) / "Lib" / "site-packages",
    ]
    appdata = os.environ.get("APPDATA")
    if appdata:
        py_ver = f"Python{sys.version_info.major}{sys.version_info.minor}"
        candidates.append(Path(appdata) / "Python" / py_ver / "site-packages")
    existing = set(sys.path)
    for cand in candidates:
        cand_str = str(cand)
        if cand_str not in existing and cand.is_dir():
            sys.path.append(cand_str)
            existing.add(cand_str)


def _is_sentry_disabled(force: bool = False) -> bool:
    if force:
        return False
    if str(os.environ.get("SENTRY_DISABLE", "")).strip().lower() in ("1", "true", "yes"):
        return True
    if str(os.environ.get("PONY_DISABLE_SENTRY", "")).strip().lower() in ("1", "true", "yes"):
        return True
    if "PYTEST_CURRENT_TEST" in os.environ or "pytest" in sys.modules or "unittest" in sys.modules:
        return True
    env_db = str(os.environ.get("PONY_DB_PATH", "")).lower()
    if env_db and ("temp" in env_db or "tmp" in env_db):
        return True
    return False


def _parse_sample_rate(environment: str) -> float:
    raw = str(os.environ.get("SENTRY_TRACES_SAMPLE_RATE", "")).strip()
    if raw:
        try:
            val = float(raw)
            return max(0.0, min(1.0, val))
        except (TypeError, ValueError):
            pass
    return 0.2 if environment.lower() == "production" else 1.0


def init_sentry(component: str = "engine", force: bool = False) -> bool:
    """Initializes Sentry SDK once when SENTRY_DSN is configured and not in test mode."""
    global _INITIALIZED, _ATEXIT_REGISTERED
    if _INITIALIZED:
        return True
    if _is_sentry_disabled(force=force):
        return False
    if _has_active_sdk_client():
        sdk = sys.modules["sentry_sdk"]
        try:
            sdk.set_tag("pony.component", component)
        except Exception:
            pass
        _INITIALIZED = True
        if getattr(sdk, "_pony_atexit_registered", False):
            _ATEXIT_REGISTERED = True
        elif not _ATEXIT_REGISTERED:
            atexit.register(_atexit_flush_sentry)
            _ATEXIT_REGISTERED = True
            try:
                setattr(sdk, "_pony_atexit_registered", True)
            except Exception:
                pass
        return True

    _load_dotenv_if_needed()
    dsn = os.environ.get("SENTRY_DSN", "").strip()
    if not dsn:
        return False

    _ensure_site_packages_for_sentry()
    try:
        import sentry_sdk
    except Exception:
        return False

    environment = os.environ.get("SENTRY_ENVIRONMENT", "").strip() or "local"
    release = os.environ.get("SENTRY_RELEASE", "").strip() or f"pony-ultra@{ENGINE_VERSION}"
    traces_sample_rate = _parse_sample_rate(environment)

    try:
        init_kwargs: Dict[str, Any] = {
            "dsn": dsn,
            "traces_sample_rate": traces_sample_rate,
            "environment": environment,
            "release": release,
            "auto_enabling_integrations": False,
            "enable_logs": True,
            "enable_metrics": True,
            "shutdown_timeout": 0.5,
        }
        disabled_list = []
        try:
            from sentry_sdk.integrations.atexit import AtexitIntegration

            disabled_list.append(AtexitIntegration())
        except Exception:
            pass
        try:
            from sentry_sdk.integrations.modules import ModulesIntegration

            disabled_list.append(ModulesIntegration())
        except Exception:
            pass
        if disabled_list:
            init_kwargs["disabled_integrations"] = disabled_list
        sentry_sdk.init(**init_kwargs)
        sentry_sdk.set_tag("pony.component", component)
        _INITIALIZED = True
        if not _ATEXIT_REGISTERED and not getattr(sentry_sdk, "_pony_atexit_registered", False):
            atexit.register(_atexit_flush_sentry)
            _ATEXIT_REGISTERED = True
            try:
                setattr(sentry_sdk, "_pony_atexit_registered", True)
            except Exception:
                pass
        return True
    except Exception:
        return False


def start_sentry_transaction(op: str, name: str) -> Any:
    """Starts a Sentry transaction if initialized; otherwise returns a zero-cost nullcontext."""
    global _NEEDS_FLUSH
    if not _is_initialized():
        return nullcontext()
    try:
        import sentry_sdk

        _NEEDS_FLUSH = True
        return sentry_sdk.start_transaction(op=op, name=name)
    except Exception:
        return nullcontext()


def start_sentry_span(op: str, description: str = "", name: Optional[str] = None) -> Any:
    """Starts a child Sentry span if initialized; otherwise returns a zero-cost nullcontext."""
    global _NEEDS_FLUSH
    if not _is_initialized():
        return nullcontext()
    try:
        import sentry_sdk

        _NEEDS_FLUSH = True
        span_name = name or description or op
        return sentry_sdk.start_span(op=op, name=span_name)
    except Exception:
        return nullcontext()


@contextmanager
def start_sentry_agent_span(
    agent_name: str,
    conversation_id: str = "",
    pipeline_name: str = "pony-ultra-3.6",
    model_id: str = "deterministic-ft90",
    description: str = "",
) -> Iterator[Any]:
    """Starts a Sentry AI Agent (`gen_ai.invoke_agent`) span with conversation grouping."""
    global _NEEDS_FLUSH
    if not _is_initialized():
        yield None
        return
    span_cm: Any = nullcontext()
    try:
        import sentry_sdk

        _NEEDS_FLUSH = True
        span_cm = sentry_sdk.start_span(
            op="gen_ai.invoke_agent",
            name=f"invoke_agent {agent_name}",
        )
    except Exception:
        span_cm = nullcontext()

    with span_cm as span:
        if span is not None and hasattr(span, "set_data"):
            try:
                span.set_data("gen_ai.operation.name", "invoke_agent")
                span.set_data("gen_ai.operation.type", "agent")
                span.set_data("gen_ai.agent.name", str(agent_name))
                span.set_data("gen_ai.pipeline.name", str(pipeline_name))
                span.set_data("gen_ai.provider.name", "pony-engine")
                span.set_data("gen_ai.system", "pony-ultra")
                span.set_data("gen_ai.request.model", str(model_id))
                if conversation_id:
                    span.set_data("gen_ai.conversation.id", str(conversation_id))
            except Exception:
                pass
        yield span


@contextmanager
def start_sentry_tool_span(
    tool_name: str,
    agent_name: str = "pony-ultra",
    conversation_id: str = "",
    pipeline_name: str = "pony-ultra-3.6",
    description: str = "",
) -> Iterator[Any]:
    """Starts a Sentry AI Tool (`gen_ai.execute_tool`) span for AI Agents dashboard visibility."""
    global _NEEDS_FLUSH
    if not _is_initialized():
        yield None
        return
    span_cm: Any = nullcontext()
    try:
        import sentry_sdk

        _NEEDS_FLUSH = True
        span_cm = sentry_sdk.start_span(
            op="gen_ai.execute_tool",
            name=f"execute_tool {tool_name}",
        )
    except Exception:
        span_cm = nullcontext()

    with span_cm as span:
        if span is not None and hasattr(span, "set_data"):
            try:
                span.set_data("gen_ai.operation.name", "execute_tool")
                span.set_data("gen_ai.operation.type", "tool")
                span.set_data("gen_ai.tool.name", str(tool_name))
                span.set_data("gen_ai.agent.name", str(agent_name))
                span.set_data("gen_ai.pipeline.name", str(pipeline_name))
                if description:
                    span.set_data("gen_ai.tool.description", str(description))
                if conversation_id:
                    span.set_data("gen_ai.conversation.id", str(conversation_id))
            except Exception:
                pass
        yield span


def add_sentry_breadcrumb(
    category: str,
    message: str,
    level: str = "info",
    data: Optional[Dict[str, Any]] = None,
) -> None:
    """Attaches a structured breadcrumb to the active Sentry scope when initialized."""
    global _NEEDS_FLUSH
    if not _is_initialized():
        return
    try:
        import sentry_sdk

        _NEEDS_FLUSH = True
        sentry_sdk.add_breadcrumb(
            category=str(category),
            message=str(message),
            level=str(level),
            data=dict(data) if data else None,
        )
    except Exception:
        pass


def log_sentry(level: str, message: str, **attrs: Any) -> None:
    """Emits a structured Sentry log (v2.75+) when initialized; never throws."""
    global _NEEDS_FLUSH
    if not _is_initialized():
        return
    try:
        import sentry_sdk

        sentry_logger = getattr(sentry_sdk, "logger", None)
        if sentry_logger is None:
            sentry_logger = importlib.import_module("sentry_sdk.logger")
        lvl = str(level).strip().lower()
        if lvl not in ("trace", "debug", "info", "warning", "error", "fatal"):
            lvl = "info"
        log_fn = getattr(sentry_logger, lvl, None) or getattr(sentry_logger, "info", None)
        if log_fn is None:
            return
        safe_msg = str(message).replace("{", "{{").replace("}", "}}")
        _NEEDS_FLUSH = True
        log_fn(safe_msg, **attrs)
    except Exception:
        pass


def record_sentry_metric(
    kind: str,
    name: str,
    value: float,
    unit: Optional[str] = None,
    attributes: Optional[Dict[str, Any]] = None,
) -> None:
    """Records a Sentry metric (`count`, `distribution`, `gauge`) when initialized."""
    global _NEEDS_FLUSH
    if not _is_initialized():
        return
    try:
        import sentry_sdk

        sentry_metrics = getattr(sentry_sdk, "metrics", None)
        if sentry_metrics is None:
            sentry_metrics = importlib.import_module("sentry_sdk.metrics")
        m_kind = str(kind).strip().lower()
        if m_kind not in ("count", "distribution", "gauge"):
            m_kind = "gauge"
        metric_fn = getattr(sentry_metrics, m_kind, None)
        if metric_fn is None:
            return
        _NEEDS_FLUSH = True
        metric_fn(
            str(name),
            float(value),
            unit=unit,
            attributes=dict(attributes) if attributes else None,
        )
    except Exception:
        pass


def capture_sentry_message(
    message: str,
    level: str = "warning",
    component: str = "engine",
    tags: Optional[Dict[str, str]] = None,
    extra: Optional[Dict[str, Any]] = None,
    lazy_init: bool = False,
    force: bool = False,
) -> Optional[str]:
    """Captures a non-exception diagnostic message in Sentry with isolated tags/context."""
    global _NEEDS_FLUSH
    if lazy_init and not _is_initialized():
        init_sentry(component=component, force=force)
    if not _is_initialized():
        return None
    try:
        import sentry_sdk

        _NEEDS_FLUSH = True
        with sentry_sdk.new_scope() as scope:
            scope.set_tag("pony.component", component)
            for tk, tv in (tags or {}).items():
                scope.set_tag(str(tk), str(tv))
            if extra:
                scope.set_context("pony_context", dict(extra))
            return sentry_sdk.capture_message(str(message), level=str(level))
    except Exception:
        return None


def capture_sentry_exception(
    exc: BaseException,
    component: str = "engine",
    extra: Optional[Dict[str, Any]] = None,
    tags: Optional[Dict[str, str]] = None,
    lazy_init: bool = False,
    force: bool = False,
) -> Optional[str]:
    """Captures an exception in Sentry with isolated component tags/extras."""
    global _NEEDS_FLUSH
    if lazy_init and not _is_initialized():
        init_sentry(component=component, force=force)
    if not _is_initialized():
        return None
    try:
        import sentry_sdk

        _NEEDS_FLUSH = True
        with sentry_sdk.new_scope() as scope:
            scope.set_tag("pony.component", component)
            for tk, tv in (tags or {}).items():
                scope.set_tag(str(tk), str(tv))
            if extra:
                scope.set_context("pony_context", dict(extra))
            return sentry_sdk.capture_exception(exc)
    except Exception:
        return None


def prewarm_sentry_transport_async() -> None:
    """Pre-connects the Sentry HttpTransport TLS socket in background while CPU simulation runs."""
    if not _is_initialized() or _is_sentry_disabled():
        return
    try:
        import threading
        import urllib.parse

        sdk = sys.modules.get("sentry_sdk")
        if sdk is None or not getattr(sdk, "__file__", ""):
            return
        get_client = getattr(sdk, "get_client", None)
        client = get_client() if callable(get_client) else None
        transport = getattr(client, "transport", None) if client is not None else None
        if transport is None or not getattr(type(transport), "__module__", "").startswith("sentry_sdk"):
            return
        pool = getattr(transport, "_pool", None)
        dsn = str(getattr(client, "dsn", "") or os.environ.get("SENTRY_DSN", "")).strip()
        if pool is None or not dsn:
            return
        parsed = urllib.parse.urlsplit(dsn)
        if not parsed.scheme or not parsed.hostname:
            return
        origin = f"{parsed.scheme}://{parsed.hostname}" + (f":{parsed.port}" if parsed.port else "")

        def _warm() -> None:
            try:
                conn_pool = pool.connection_from_url(origin)
                conn = conn_pool._get_conn()
                conn.connect()
                conn_pool._put_conn(conn)
            except Exception:
                pass

        threading.Thread(target=_warm, name="pony-sentry-tls-warm", daemon=True).start()
    except Exception:
        pass


def flush_sentry(timeout: float = 0.5, force: bool = False) -> None:
    """Flushes buffered Sentry events cleanly once before CLI/hook exit without redundant sleeps."""
    global _NEEDS_FLUSH
    if not _is_initialized():
        return
    try:
        import sentry_sdk

        if not force and not _NEEDS_FLUSH and not _transport_has_pending(sentry_sdk):
            return
        sentry_sdk.flush(timeout=timeout)
    except Exception:
        pass
    finally:
        _NEEDS_FLUSH = False


_is_initialized()
