"""Load application settings from JSON (FABRIC_LAKEHOUSE + SQL column maps)."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class FabricLakehouseSettings(BaseSettings):
    sql_endpoint: str = ""
    lakehouse_name: str = ""
    tenant_id: str = ""
    client_id: str = ""
    client_secret: str = ""
    database: str = Field(
        default="",
        description="Warehouse/database name for ODBC Database= (often lakehouse or SQL DB name).",
    )
    odbc_driver: str = Field(
        default="",
        description='Exact driver name from pyodbc.drivers(); if empty, auto-pick ODBC Driver 18/17/13.',
    )
    token_scope: str = Field(
        default="https://analysis.windows.net/powerbi/api/.default",
        description="Azure AD scope used with access-token ODBC auth (Fabric SQL analytics endpoint).",
    )


class HierarchyLevel(BaseSettings):
    """One level in a flat-wide hierarchy row (id + display name columns)."""

    node_type: str = Field(
        ...,
        description='UI label for the level, e.g. "enterprise", "site", "sensor".',
    )
    id_column: str = Field(..., description="Column holding the GUID or id for this level.")
    label_column: str = Field(..., description="Column holding the human-readable name for this level.")


class HierarchyColumnMap(BaseSettings):
    """
    Two layouts:
    - **parent_child**: rows linked by parent_id (original behavior).
    - **flat_wide**: one row per sensor with all ancestor ids/names on the same row; set `flat_levels` in order from root → leaf.
    """

    mode: str = Field(
        default="parent_child",
        description='Use "parent_child" or "flat_wide".',
    )
    # --- parent_child ---
    id_column: str = "asset_metadata_id"
    parent_id_column: str = "parent_asset_metadata_id"
    node_type_column: str = "node_type"
    label_column: str = "display_name"
    asset_metadata_id_column: str = ""
    sensor_node_types: tuple[str, ...] = ("sensor", "Sensor")
    # --- flat_wide ---
    flat_levels: list[HierarchyLevel] = Field(
        default_factory=list,
        description="Ordered from top of org to sensor; last level is usually the sensor row.",
    )
    flat_sensor_asset_metadata_column: str = Field(
        default="asset_metadata_id",
        description="Column joining to telemetry (sensor scope).",
    )


class CalculatedColumnMap(BaseSettings):
    """Use layout **wide** when each feature is its own column (pivot/wide table)."""

    layout: str = Field(
        default="long",
        description='"long" = feature_name + feature_value columns; "wide" = one column per metric.',
    )
    asset_metadata_id_column: str = "asset_metadata_id"
    time_column: str = "event_time"
    utc_datetime_column: str = Field(
        default="",
        description="If set (e.g. utcDatetime), used instead of time_column for filters and series.",
    )
    feature_name_column: str = "feature_name"
    value_column: str = "feature_value"
    wide_feature_allowlist: list[str] = Field(
        default_factory=list,
        description="If non-empty, API feature names must be in this list (safety). Optional for wide layout.",
    )


class RawWaveformColumnOption(BaseSettings):
    """Allowlisted physical column in the raw table for per-row waveform Y values."""

    column: str = Field(..., description="Column name, e.g. horiz_g, vert_in_per_s.")
    label: str = Field(default="", description="Dropdown label in the raw drill-down modal.")
    group: str = Field(
        default="",
        description='UI optgroup key, e.g. "acceleration" or "velocity" (shown as Acceleration (g) / Velocity (in/s)).',
    )


class RawColumnMap(BaseSettings):
    asset_metadata_id_column: str = "asset_metadata_id"
    time_column: str = "event_time"
    utc_datetime_column: str = Field(
        default="",
        description="Primary event timestamp for a waveform (e.g. utcDatetime); aligns with calculated.",
    )
    micro_datetime_column: str = Field(
        default="",
        description="Optional high-resolution time column (e.g. microDateTime); not required for API queries.",
    )
    relative_time_column: str = Field(
        default="time",
        description="Per-sample time within a waveform (0 … ~2 min); used to ORDER samples when storage is row-per-sample.",
    )
    samples_column: str = "samples"
    sample_value_column: str = Field(
        default="",
        description="Default Y-axis sample column when each of ~16k points is a row (e.g. horiz_g).",
    )
    sample_value_label: str = Field(
        default="",
        description="Dropdown label for sample_value_column (e.g. Horizontal (g)).",
    )
    sample_value_group: str = Field(
        default="acceleration",
        description='UI optgroup for the default column; use "velocity" for in/s primary.',
    )
    waveform_value_columns: list[RawWaveformColumnOption] = Field(
        default_factory=list,
        description="Extra allowlisted Y columns for raw drill-down (other accel/velocity axes). "
        "API value_column must be sample_value_column or one of these.",
    )
    waveform_acceleration_columns: list[str] = Field(
        default_factory=lambda: ["horiz_g", "vert_g", "axial_g"],
        description="Ordered tri-axis acceleration columns for GET /raw-waveform (signal_bundle=acceleration). "
        "All listed names must appear in the allowlist (sample_value_column + waveform_value_columns).",
    )
    waveform_velocity_columns: list[str] = Field(
        default_factory=lambda: ["horiz_in_per_s", "vert_in_per_s", "axial_in_per_s"],
        description="Ordered tri-axis velocity columns for signal_bundle=velocity.",
    )
    waveform_storage: str = Field(
        default="per_event_rows",
        description='"per_event_rows" (~16k rows per utcDatetime) or "single_column_json" (one blob/JSON column).',
    )


class SqlSettings(BaseSettings):
    hierarchy_table: str = "asset_master.assets_hierarchy"
    calculated_table: str = "telemetry_gold.gold_calculated_waveform_data"
    raw_table: str = "telemetry_gold.gold_raw_waveform_data"
    hierarchy: HierarchyColumnMap = Field(default_factory=HierarchyColumnMap)
    calculated: CalculatedColumnMap = Field(default_factory=CalculatedColumnMap)
    raw: RawColumnMap = Field(default_factory=RawColumnMap)


class AppJsonConfig(BaseSettings):
    FABRIC_LAKEHOUSE: FabricLakehouseSettings = Field(default_factory=FabricLakehouseSettings)
    SQL: SqlSettings = Field(default_factory=SqlSettings)

    model_config = SettingsConfigDict(extra="ignore")


def _config_dir() -> Path:
    """Directory that should contain config.local.json (repo root in dev, /app in Docker)."""
    env = os.environ.get("APP_CONFIG_PATH")
    if env:
        return Path(env).expanduser().resolve().parent
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "config.local.json").is_file():
            return parent
        if (parent / "config.example.json").is_file():
            return parent
    # Docker image: /app/pyproject.toml with packages under /app/app/
    if (here.parents[1] / "pyproject.toml").is_file():
        return here.parents[1]
    # Dev fallback: repo root (…/backend/app/config.py → parents[2])
    return here.parents[2]


def _config_path() -> Path:
    env = os.environ.get("APP_CONFIG_PATH")
    if env:
        p = Path(env).expanduser().resolve()
        # Avoid loading placeholder credentials when operators mistakenly point at the tracked example.
        if p.name.lower() == "config.example.json":
            local = p.parent / "config.local.json"
            if local.is_file():
                return local
        return p
    return _config_dir() / "config.local.json"


def get_config_json_path() -> Path:
    """Resolved path to the JSON file used by load_json_config (config.local.json, or APP_CONFIG_PATH)."""
    return _config_path()


@lru_cache
def load_json_config() -> AppJsonConfig:
    path = _config_path()
    if not path.is_file():
        return AppJsonConfig()
    raw = json.loads(path.read_text(encoding="utf-8"))
    return AppJsonConfig.model_validate(raw)


class RuntimeSettings(BaseSettings):
    """Env-only toggles (not in JSON)."""

    model_config = SettingsConfigDict(env_prefix="", extra="ignore")

    cors_origin: str = Field(default="http://localhost:5173", validation_alias="CORS_ORIGIN")


def get_runtime_settings() -> RuntimeSettings:
    return RuntimeSettings()


def clear_config_cache() -> None:
    load_json_config.cache_clear()


def calculated_time_column(c: CalculatedColumnMap) -> str:
    return (c.utc_datetime_column or c.time_column).strip() or c.time_column


def raw_utc_column(r: RawColumnMap) -> str:
    return (r.utc_datetime_column or r.time_column).strip() or r.time_column
