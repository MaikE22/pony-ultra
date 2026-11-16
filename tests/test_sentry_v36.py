"""
Isolated tests for PONY-ULTRA 3.6 Sentry telemetry helper.
Verifies test-mode isolation (zero external Sentry events during pytest/unittest),
.env fallback loading, and mocked SDK initialization options.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pony_engine import sentry_telemetry as st


class TestSentryTelemetryV36(unittest.TestCase):
    def test_disabled_inside_test_runners_by_default(self) -> None:
        self.assertTrue(st._is_sentry_disabled(force=False))
        self.assertFalse(st._is_sentry_disabled(force=True))

    def test_dotenv_loader_populates_missing_vars_without_clobber(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            env_file = Path(td) / ".env"
            env_file.write_text(
                "SENTRY_DSN=https://abc@o1.ingest.sentry.io/2\n"
                "SENTRY_ENVIRONMENT=staging\n",
                encoding="utf-8",
            )
            orig_env_path = st.ENV_PATH
            orig_dsn = os.environ.pop("SENTRY_DSN", None)
            orig_env = os.environ.get("SENTRY_ENVIRONMENT")
            os.environ["SENTRY_ENVIRONMENT"] = "already_set"
            st.ENV_PATH = env_file
            try:
                st._load_dotenv_if_needed()
                self.assertEqual(os.environ.get("SENTRY_DSN"), "https://abc@o1.ingest.sentry.io/2")
                self.assertEqual(os.environ.get("SENTRY_ENVIRONMENT"), "already_set")
            finally:
                st.ENV_PATH = orig_env_path
                if orig_dsn is None:
                    os.environ.pop("SENTRY_DSN", None)
                else:
                    os.environ["SENTRY_DSN"] = orig_dsn
                if orig_env is None:
                    os.environ.pop("SENTRY_ENVIRONMENT", None)
                else:
                    os.environ["SENTRY_ENVIRONMENT"] = orig_env

    def test_init_and_capture_with_mocked_sdk(self) -> None:
        fake_scope = mock.MagicMock()
        fake_sdk = mock.MagicMock()
        fake_sdk.new_scope.return_value.__enter__.return_value = fake_scope
        fake_sdk.capture_exception.return_value = "evt_123"

        orig_init = st._INITIALIZED
        orig_atexit = st._ATEXIT_REGISTERED
        orig_env_path = st.ENV_PATH
        st._INITIALIZED = False
        st._ATEXIT_REGISTERED = True
        st.ENV_PATH = Path(tempfile.gettempdir()) / "__nonexistent_pony_dotenv__"

        with mock.patch.dict(
            os.environ,
            {
                "SENTRY_DSN": "https://mock@o1.ingest.sentry.io/42",
                "SENTRY_ENVIRONMENT": "production",
            },
            clear=False,
        ):
            os.environ.pop("SENTRY_TRACES_SAMPLE_RATE", None)
            with mock.patch.dict(sys.modules, {"sentry_sdk": fake_sdk}):
                try:
                    ok = st.init_sentry(component="cli", force=True)
                    self.assertTrue(ok)
                    fake_sdk.init.assert_called_once_with(
                        dsn="https://mock@o1.ingest.sentry.io/42",
                        send_default_pii=False,
                        traces_sample_rate=0.2,
                        environment="production",
                        release=f"pony-ultra@{st.ENGINE_VERSION}",
                        auto_enabling_integrations=False,
                    )
                    eid = st.capture_sentry_exception(
                        RuntimeError("boom"),
                        component="cli",
                        tags={"cli.cmd": "run-pipeline"},
                    )
                    self.assertEqual(eid, "evt_123")
                    fake_sdk.capture_exception.assert_called_once()
                finally:
                    st._INITIALIZED = orig_init
                    st._ATEXIT_REGISTERED = orig_atexit
                    st.ENV_PATH = orig_env_path


if __name__ == "__main__":
    unittest.main()
