"""Raw waveform availability and samples."""

from __future__ import annotations

import logging
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query

from app.config import load_json_config
from app.models.schemas import RawAvailabilityResponse, RawWaveformResponse
from app.services.data_access import fetch_raw_availability_response, fetch_raw_waveform

logger = logging.getLogger(__name__)

router = APIRouter(tags=["raw"])


@router.get("/raw-availability", response_model=RawAvailabilityResponse)
def get_raw_availability(
    asset_metadata_id: str = Query(...),
    range_days: int = Query(..., description="7, 30, 60, or 90"),
) -> RawAvailabilityResponse:
    if range_days not in (7, 30, 60, 90):
        raise HTTPException(status_code=400, detail="range_days must be 7, 30, 60, or 90")
    try:
        cfg = load_json_config()
        return fetch_raw_availability_response(cfg, asset_metadata_id, range_days)
    except Exception as e:
        logger.exception("raw-availability query failed")
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.get("/raw-waveform", response_model=RawWaveformResponse)
def get_raw_waveform_ep(
    asset_metadata_id: str = Query(...),
    timestamp: datetime = Query(..., description="ISO8601 timestamp"),
    signal_bundle: str = Query(
        default="acceleration",
        description='Tri-axis mode for per_event_rows storage: "acceleration" or "velocity" (3 traces). Ignored if value_column is set.',
    ),
    value_column: str | None = Query(
        default=None,
        description="If set, return a single trace for this allowlisted column (legacy). Overrides signal_bundle.",
    ),
) -> RawWaveformResponse:
    try:
        cfg = load_json_config()
        out = fetch_raw_waveform(
            cfg,
            asset_metadata_id,
            timestamp,
            value_column=value_column,
            signal_bundle=signal_bundle,
        )
        if out is None:
            raise HTTPException(status_code=404, detail="No raw waveform for key")
        return out
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("raw-waveform query failed")
        raise HTTPException(status_code=500, detail=str(e)) from e
