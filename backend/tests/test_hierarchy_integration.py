"""
Live Fabric lakehouse tests — no mocked rows or patched run_query_with_columns.

Run (from repo root with config.local.json present):

  set RUN_LAKEHOUSE_INTEGRATION=1
  cd backend && pytest tests/test_hierarchy_integration.py -v

Default CI/local runs skip these unless RUN_LAKEHOUSE_INTEGRATION=1.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.config import clear_config_cache, load_json_config
from app.main import app
from app.services.data_access import fetch_hierarchy

pytestmark = pytest.mark.integration

LEGACY_DEMO_MARKERS = ("Tenant A", "Sensor-001", "sensor-meta-001")


def _assert_not_legacy_demo_blob(blob: str) -> None:
    for s in LEGACY_DEMO_MARKERS:
        assert s not in blob, f"Unexpected legacy demo substring {s!r} in response"


def test_fetch_hierarchy_hits_lakehouse(require_lakehouse_integration: None) -> None:
    clear_config_cache()
    cfg = load_json_config()
    out = fetch_hierarchy(cfg)
    blob = json.dumps(out.model_dump())
    _assert_not_legacy_demo_blob(blob)


def test_api_hierarchy_hits_lakehouse(require_lakehouse_integration: None) -> None:
    clear_config_cache()
    client = TestClient(app)
    r = client.get("/api/v1/hierarchy")
    assert r.status_code == 200, r.text
    _assert_not_legacy_demo_blob(r.text)


def test_api_hierarchy_debug_hits_lakehouse(require_lakehouse_integration: None) -> None:
    clear_config_cache()
    client = TestClient(app)
    r = client.get("/api/v1/hierarchy/debug")
    assert r.status_code == 200, r.text
    data = r.json()
    assert "sql" in data and data["sql"]
    assert "row_count" in data
    assert "roots_json" in data
    assert "sample_rows" in data
    _assert_not_legacy_demo_blob(json.dumps(data))
