"""
PONY-ULTRA 3.6 — Lightweight Sentry Error & Trace Telemetry Helper.
Zero-bloat: defers `sentry_sdk` import until runtime initialization, skips automatically
under pytest/unittest or ephemeral temp DB runs, and flushes cleanly before short-lived CLI exit.
"""
import atexit
import os
import sys
from contextlib import nullcontext
from pathlib import Path
from typing import Any, Dict, Optional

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
