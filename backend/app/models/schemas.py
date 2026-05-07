from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class HierarchyNode(BaseModel):
    id: str
    parent_id: str | None = None
    node_type: str
    label: str
    asset_metadata_id: str | None = None
    children: list[HierarchyNode] = Field(default_factory=list)


class HierarchyResponse(BaseModel):
    roots: list[HierarchyNode]


class SeriesPoint(BaseModel):
    ts: datetime
    value: float
    has_raw: bool = False


class FeatureSeries(BaseModel):
    feature: str
    points: list[SeriesPoint]


class CalculatedFeaturesResponse(BaseModel):
    asset_metadata_id: str
    range_days: int
    series: list[FeatureSeries]


class RawAvailabilityResponse(BaseModel):
    asset_metadata_id: str
    available_timestamps: list[datetime]


class RawWaveformTrace(BaseModel):
    column: str
    label: str
    samples: list[float]


class RawWaveformResponse(BaseModel):
    asset_metadata_id: str
    timestamp: datetime
    sample_rate_hz: float | None = None
    relative_time_column: str = Field(
        default="",
        description="Raw table column used for X (e.g. time); empty when not returned (JSON blob storage).",
    )
    relative_sample_times: list[float] = Field(
        default_factory=list,
        description="Per-row values of relative_time_column, same order/length as traces[0].samples when present.",
    )
    signal_bundle: str | None = Field(
        default=None,
        description='"acceleration" | "velocity" when returning tri-axis traces; null for legacy single-column.',
    )
    traces: list[RawWaveformTrace] = Field(
        default_factory=list,
        description="One series per axis (typically 3); first trace mirrored in samples for compatibility.",
    )
    samples: list[float] = Field(
        default_factory=list,
        description="First trace samples (backward compatibility with single-series clients).",
    )
    value_column: str | None = Field(
        default=None,
        description="First trace column (backward compatibility).",
    )


class RawWaveformColumnOptionOut(BaseModel):
    column: str
    label: str
    group: str = Field(
        default="",
        description='Optgroup key from config, e.g. "acceleration" / "velocity".',
    )


class RawWaveformBundleOut(BaseModel):
    id: str = Field(description='"acceleration" or "velocity"')
    label: str = Field(description="Short label for the raw modal bundle dropdown.")


class ErrorBody(BaseModel):
    detail: str


class UiSettingsResponse(BaseModel):
    """Client hints: feature allowlist and calculated layout."""

    calculated_layout: str = Field(description='"wide" or "long"')
    calculated_feature_options: list[str] = Field(
        default_factory=list,
        description="Metric column names from SQL.calculated.wide_feature_allowlist when layout is wide.",
    )
    raw_waveform_column_options: list[RawWaveformColumnOptionOut] = Field(
        default_factory=list,
        description="Allowlisted raw table columns for drill-down (sample + waveform_value_columns).",
    )
    raw_waveform_signal_bundles: list[RawWaveformBundleOut] = Field(
        default_factory=list,
        description="Tri-axis raw modes (each requires three allowlisted columns per SQL.raw.waveform_*_columns).",
    )
