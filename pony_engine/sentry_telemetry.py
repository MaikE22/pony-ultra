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


def _is_sentry_disabled(force: bool = False) -> bool:
    if force:
        return False
    if str(os.environ.get("SENTRY_DISABLE", "")).strip().lower() in ("1", "true", "yes"):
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

    _load_dotenv_if_needed()
    dsn = os.environ.get("SENTRY_DSN", "").strip()
    if not dsn:
        return False

    try:
        import sentry_sdk
    except Exception:
        return False

    environment = os.environ.get("SENTRY_ENVIRONMENT", "").strip() or "local"
    release = os.environ.get("SENTRY_RELEASE", "").strip() or f"pony-ultra@{ENGINE_VERSION}"
    traces_sample_rate = _parse_sample_rate(environment)

    try:
        sentry_sdk.init(
            dsn=dsn,
            send_default_pii=False,
            traces_sample_rate=traces_sample_rate,
            environment=environment,
            release=release,
            auto_enabling_integrations=False,
            enable_logs=True,
            enable_metrics=True,
            shutdown_timeout=0.5,
        )
        sentry_sdk.set_tag("pony.component", component)
        _INITIALIZED = True
        if not _ATEXIT_REGISTERED:
            atexit.register(flush_sentry)
            _ATEXIT_REGISTERED = True
        return True
    except Exception:
        return False


def start_sentry_transaction(op: str, name: str) -> Any:
    """Starts a Sentry transaction if initialized; otherwise returns a zero-cost nullcontext."""
    if not _INITIALIZED:
        return nullcontext()
    try:
        import sentry_sdk

        return sentry_sdk.start_transaction(op=op, name=name)
    except Exception:
        return nullcontext()


def start_sentry_span(op: str, description: str = "", name: Optional[str] = None) -> Any:
    """Starts a child Sentry span if initialized; otherwise returns a zero-cost nullcontext."""
    if not _INITIALIZED:
        return nullcontext()
    try:
        import sentry_sdk

        desc = description or name or op
        return sentry_sdk.start_span(op=op, description=desc, name=name or desc)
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
    if not _INITIALIZED:
        yield None
        return
    span_cm: Any = nullcontext()
    try:
        import sentry_sdk

        desc = description or f"invoke_agent {agent_name}"
        span_cm = sentry_sdk.start_span(
            op="gen_ai.invoke_agent",
            name=f"invoke_agent {agent_name}",
            description=desc,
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
    if not _INITIALIZED:
        yield None
        return
    span_cm: Any = nullcontext()
    try:
        import sentry_sdk

        desc = description or f"execute_tool {tool_name}"
        span_cm = sentry_sdk.start_span(
            op="gen_ai.execute_tool",
            name=f"execute_tool {tool_name}",
            description=desc,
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
    if not _INITIALIZED:
        return
    try:
        import sentry_sdk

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
    if not _INITIALIZED:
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
    if not _INITIALIZED:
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
    if lazy_init and not _INITIALIZED:
        init_sentry(component=component, force=force)
    if not _INITIALIZED:
        return None
    try:
        import sentry_sdk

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
    if lazy_init and not _INITIALIZED:
        init_sentry(component=component, force=force)
    if not _INITIALIZED:
        return None
    try:
        import sentry_sdk

        with sentry_sdk.new_scope() as scope:
            scope.set_tag("pony.component", component)
            for tk, tv in (tags or {}).items():
                scope.set_tag(str(tk), str(tv))
            if extra:
                scope.set_context("pony_context", dict(extra))
            return sentry_sdk.capture_exception(exc)
    except Exception:
        return None


def flush_sentry(timeout: float = 2.0) -> None:
    """Flushes buffered Sentry events cleanly before CLI/hook exit."""
    if not _INITIALIZED:
        return
    try:
        import sentry_sdk

        sentry_sdk.flush(timeout=timeout)
    except Exception:
        pass
