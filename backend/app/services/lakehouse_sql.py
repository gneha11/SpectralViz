"""ODBC access to Fabric / SQL analytics endpoint."""

from __future__ import annotations

import json
import logging
import os
import struct
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import pyodbc
from azure.identity import ClientSecretCredential

from app.config import AppJsonConfig, load_json_config

logger = logging.getLogger(__name__)

# msodbcsql.h — access token authentication (same pattern as Fabric / Power BI SQL endpoints)
SQL_COPT_SS_ACCESS_TOKEN = 1256

_MS_SQL_DRIVERS_PREFERRED = (
    "ODBC Driver 18 for SQL Server",
    "ODBC Driver 17 for SQL Server",
    "ODBC Driver 13 for SQL Server",
)


def _installed_odbc_drivers() -> set[str]:
    return set(pyodbc.drivers())


def _resolve_odbc_driver(cfg: AppJsonConfig) -> str:
    """
    IM002 usually means the hard-coded Driver name is not installed.
    Override: env ODBC_DRIVER, or FABRIC_LAKEHOUSE.odbc_driver, else first of 18/17/13 present.
    """
    env = os.environ.get("ODBC_DRIVER", "").strip()
    if env:
        if env not in _installed_odbc_drivers():
            raise ValueError(
                f"ODBC_DRIVER={env!r} is not registered. "
                f"Installed ODBC drivers: {sorted(_installed_odbc_drivers())}"
            )
        logger.info("Using ODBC driver from env ODBC_DRIVER: %s", env)
        return env
    cfg_name = (cfg.FABRIC_LAKEHOUSE.odbc_driver or "").strip()
    if cfg_name:
        if cfg_name not in _installed_odbc_drivers():
            raise ValueError(
                f"FABRIC_LAKEHOUSE.odbc_driver={cfg_name!r} is not registered. "
                f"Installed ODBC drivers: {sorted(_installed_odbc_drivers())}"
            )
        logger.info("Using ODBC driver from config: %s", cfg_name)
        return cfg_name
    installed = _installed_odbc_drivers()
    for name in _MS_SQL_DRIVERS_PREFERRED:
        if name in installed:
            logger.info("Using ODBC driver (auto): %s", name)
            return name
    raise ValueError(
        "No Microsoft SQL Server ODBC driver found. Install "
        '"ODBC Driver 18 for SQL Server" (or 17) for Windows x64 from: '
        "https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server "
        f"— Installed ODBC drivers on this machine: {sorted(installed)}"
    )


def _sql_database_name(cfg: AppJsonConfig) -> str:
    f = cfg.FABRIC_LAKEHOUSE
    db = (f.database or "").strip() or (f.lakehouse_name or "").strip()
    if not db:
        raise ValueError(
            "Set FABRIC_LAKEHOUSE.database (or lakehouse_name) to the SQL database name for the Lakehouse warehouse."
        )
    return db


def _odbc_connection_string_no_auth(cfg: AppJsonConfig) -> str:
    """
    Driver + server + database only. Auth via SQL_COPT_SS_ACCESS_TOKEN (Fabric / Power BI scope),
    matching the pattern used by Azure SQL + service principal in sibling projects.
    """
    f = cfg.FABRIC_LAKEHOUSE
    if not all([f.sql_endpoint, f.client_id, f.client_secret, f.tenant_id]):
        raise ValueError(
            "FABRIC_LAKEHOUSE requires sql_endpoint, tenant_id, client_id, and client_secret for token authentication."
        )
    driver = _resolve_odbc_driver(cfg)
    db = _sql_database_name(cfg)
    ep = f.sql_endpoint.strip()
    parts = [
        f"Driver={{{driver}}}",
        f"Server={ep},1433",
        f"Database={db}",
        "Encrypt=yes",
        "TrustServerCertificate=yes",
        "Connection Timeout=120",
    ]
    return ";".join(parts) + ";"


def _fabric_access_token_bytes(cfg: AppJsonConfig) -> bytes:
    f = cfg.FABRIC_LAKEHOUSE
    scope = (os.environ.get("FABRIC_TOKEN_SCOPE") or "").strip() or (
        f.token_scope or "https://analysis.windows.net/powerbi/api/.default"
    )
    cred = ClientSecretCredential(
        tenant_id=f.tenant_id.strip(),
        client_id=f.client_id.strip(),
        client_secret=f.client_secret.strip(),
    )
    token_str = cred.get_token(scope).token
    token_utf16 = token_str.encode("utf-16-le")
    return struct.pack(f"=I{len(token_utf16)}s", len(token_utf16), token_utf16)


@contextmanager
def get_connection(cfg: AppJsonConfig | None = None) -> Iterator[pyodbc.Connection]:
    cfg = cfg or load_json_config()
    conn_str = _odbc_connection_string_no_auth(cfg)
    token_struct = _fabric_access_token_bytes(cfg)
    logger.debug("Connecting with ODBC access-token auth (scope from config or FABRIC_TOKEN_SCOPE env).")
    conn = pyodbc.connect(conn_str, attrs_before={SQL_COPT_SS_ACCESS_TOKEN: token_struct})
    try:
        yield conn
    finally:
        conn.close()


def run_query(
    sql: str,
    params: Sequence[Any] | None = None,
    *,
    cfg: AppJsonConfig | None = None,
) -> list[tuple[Any, ...]]:
    cfg = cfg or load_json_config()
    with get_connection(cfg) as conn:
        cur = conn.cursor()
        if params:
            cur.execute(sql, params)
        else:
            cur.execute(sql)
        return cur.fetchall()


def run_query_with_columns(
    sql: str,
    params: Sequence[Any] | None = None,
    *,
    cfg: AppJsonConfig | None = None,
) -> tuple[list[str], list[tuple[Any, ...]]]:
    cfg = cfg or load_json_config()
    with get_connection(cfg) as conn:
        cur = conn.cursor()
        if params:
            cur.execute(sql, params)
        else:
            cur.execute(sql)
        cols = [c[0] for c in cur.description] if cur.description else []
        rows = cur.fetchall()
        return cols, rows


def parse_samples(cell: Any) -> list[float]:
    """Parse waveform column (JSON string, bytes, or list)."""
    if cell is None:
        return []
    if isinstance(cell, list):
        return [float(x) for x in cell]
    if isinstance(cell, (bytes, bytearray)):
        cell = cell.decode("utf-8", errors="replace")
    if isinstance(cell, str):
        s = cell.strip()
        if s.startswith("["):
            data = json.loads(s)
            return [float(x) for x in data]
        return [float(x) for x in s.split(",") if x.strip()]
    return [float(cell)]


def range_start_utc(days: int) -> datetime:
    return datetime.now(tz=UTC) - timedelta(days=days)
