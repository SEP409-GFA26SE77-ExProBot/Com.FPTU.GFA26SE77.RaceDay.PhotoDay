from __future__ import annotations

import pytest

from app.api import jobs as jobs_api
from app.core.config import get_settings
from app.services.dedupe import clear_dedupe


@pytest.fixture(autouse=True)
def _reset_service_state(monkeypatch: pytest.MonkeyPatch):
    """Reset cached settings and in-memory stores between tests."""
    monkeypatch.setenv("OCR_WARMUP_ON_START", "false")
    monkeypatch.setenv("OCR_AUTH_DISABLED", "false")
    monkeypatch.setenv("OCR_SERVICE_KEY", "test-secret-key")
    monkeypatch.setenv("OCR_MOCK", "0")
    get_settings.cache_clear()
    clear_dedupe(None)
    jobs_api._JOBS.clear()
    jobs_api._EVENT_CONFIG.clear()
    yield
    get_settings.cache_clear()
    clear_dedupe(None)
    jobs_api._JOBS.clear()
    jobs_api._EVENT_CONFIG.clear()
