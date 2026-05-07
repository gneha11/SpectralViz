"""Pytest fixtures."""

from __future__ import annotations

import os

import pytest

from app.config import clear_config_cache, get_config_json_path, load_json_config


@pytest.fixture
def require_lakehouse_integration() -> None:
    """
    Opt-in real Fabric ODBC/SQL: set RUN_LAKEHOUSE_INTEGRATION=1 and a valid config.local.json
    (or APP_CONFIG_PATH) with FABRIC_LAKEHOUSE credentials. Requires network/VPN as appropriate.
    """
    if os.environ.get("RUN_LAKEHOUSE_INTEGRATION") != "1":
        pytest.skip("Set RUN_LAKEHOUSE_INTEGRATION=1 to run live lakehouse tests")
    clear_config_cache()
    path = get_config_json_path()
    if not path.is_file():
        pytest.skip(f"Missing config file: {path}")
    cfg = load_json_config()
    if not (cfg.FABRIC_LAKEHOUSE.sql_endpoint or "").strip():
        pytest.skip("FABRIC_LAKEHOUSE.sql_endpoint is empty; configure config for Fabric SQL endpoint")
