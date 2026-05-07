"""Calculated feature time series."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Query

from app.config import load_json_config
from app.models.schemas import CalculatedFeaturesResponse
from app.services.data_access import (
    fetch_calculated,
    fetch_raw_timestamps_matching,
    merge_raw_flags,
    unique_timestamps_from_calculated,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["calculated"])


@router.get("/calculated-features", response_model=CalculatedFeaturesResponse)
def get_calculated_features(
    asset_metadata_id: str = Query(..., description="Sensor asset_metadata_id"),
    features: str = Query(..., description="Comma-separated feature names"),
    range_days: int = Query(..., description="7, 30, 60, or 90"),
) -> CalculatedFeaturesResponse:
    feat_list = [f.strip() for f in features.split(",") if f.strip()]
    if range_days not in (7, 30, 60, 90):
        raise HTTPException(status_code=400, detail="range_days must be 7, 30, 60, or 90")

    try:
        cfg = load_json_config()
        resp = fetch_calculated(cfg, asset_metadata_id, feat_list, range_days)
        want = unique_timestamps_from_calculated(resp)
        raw_ts = fetch_raw_timestamps_matching(cfg, asset_metadata_id, want)
        return merge_raw_flags(resp, raw_ts)
    except Exception as e:
        logger.exception("calculated-features query failed")
        raise HTTPException(status_code=500, detail=str(e)) from e
