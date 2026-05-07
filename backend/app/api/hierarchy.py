"""Asset hierarchy tree."""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, HTTPException

from app.config import get_config_json_path, load_json_config
from app.models.schemas import HierarchyResponse
from app.services.data_access import (
    build_hierarchy_flat_sql,
    build_hierarchy_parent_child_sql,
    fetch_hierarchy,
)
from app.services.lakehouse_sql import run_query_with_columns

logger = logging.getLogger(__name__)

router = APIRouter(tags=["hierarchy"])


def _jsonable_cell(v: Any) -> Any:
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, date):
        return v.isoformat()
    return v


@router.get("/hierarchy/debug")
def hierarchy_debug() -> dict[str, Any]:
    """
    Returns the exact T-SQL used for the hierarchy, row counts, sample rows, and the same JSON as /hierarchy.
    Use this to verify the UI is calling the same API process that serves this endpoint.
    """
    cfg = load_json_config()
    path = get_config_json_path()
    h = cfg.SQL.hierarchy
    mode = (h.mode or "").strip().lower()
    if mode == "flat_wide":
        sql = build_hierarchy_flat_sql(cfg)
    else:
        sql = build_hierarchy_parent_child_sql(cfg)
    cols, rows = run_query_with_columns(sql.strip(), cfg=cfg)
    sample = [[_jsonable_cell(c) for c in row] for row in rows[:15]]
    tree = fetch_hierarchy(cfg)
    return {
        "note": "Compare roots_json here to the left panel. If they differ, the UI is not using this API host/port.",
        "config_path": str(path),
        "config_file_exists": path.is_file(),
        "hierarchy_mode": mode,
        "hierarchy_table": cfg.SQL.hierarchy_table,
        "sql": sql.strip(),
        "row_count": len(rows),
        "columns": cols,
        "sample_rows": sample,
        "roots_json": tree.model_dump(),
    }


@router.get("/hierarchy", response_model=HierarchyResponse)
def get_hierarchy() -> HierarchyResponse:
    try:
        cfg = load_json_config()
        return fetch_hierarchy(cfg)
    except Exception as e:
        logger.exception("hierarchy query failed")
        raise HTTPException(status_code=500, detail=str(e)) from e
