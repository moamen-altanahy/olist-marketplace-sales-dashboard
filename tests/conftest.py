"""Fixtures: the real FastAPI app, with the in-memory limiter reset for each test."""
import os
import sys

import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import hardening  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def clean_limiter():
    hardening.limiter._hits.clear()
    yield
    hardening.limiter._hits.clear()


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client
