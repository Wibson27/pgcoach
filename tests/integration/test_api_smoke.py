"""Smoke tests against the FastAPI app.

These don't require a live DB — they use a TestClient and mock the session
dependency for endpoints that touch the DB. Only health and 401-paths are
exercised here. Full integration with real Postgres lives in CI via
docker-compose-test (future work).
"""

import os

# Provide minimal env so Settings can construct.
os.environ.setdefault("TARGET_DB_HOST", "localhost")
os.environ.setdefault("TARGET_DB_NAME", "x")
os.environ.setdefault("TARGET_DB_USER", "x")
os.environ.setdefault("TARGET_DB_PASSWORD", "x")
os.environ.setdefault("COACH_DB_HOST", "localhost")
os.environ.setdefault("COACH_DB_NAME", "x")
os.environ.setdefault("COACH_DB_USER", "x")
os.environ.setdefault("COACH_DB_PASSWORD", "x")
os.environ.setdefault("PGCOACH_API_TOKEN", "test-token")

from fastapi.testclient import TestClient  # noqa: E402

from pgcoach.api.main import create_app  # noqa: E402

client = TestClient(create_app())


def test_queries_requires_auth():
    r = client.get("/api/queries")
    assert r.status_code == 401


def test_recommendations_requires_auth():
    r = client.get("/api/recommendations")
    assert r.status_code == 401


def test_openapi_present():
    r = client.get("/openapi.json")
    assert r.status_code == 200
    body = r.json()
    assert body["info"]["title"] == "pgcoach"
