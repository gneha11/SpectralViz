"""Compose SQL from config + build API models."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.config import AppJsonConfig, RawColumnMap, calculated_time_column, raw_utc_column
from app.models.schemas import (
    CalculatedFeaturesResponse,
    FeatureSeries,
    HierarchyNode,
    HierarchyResponse,
    RawAvailabilityResponse,
    RawWaveformResponse,
    RawWaveformTrace,
    SeriesPoint,
)
from app.services.lakehouse_sql import parse_samples, range_start_utc, run_query_with_columns
from app.services.sql_ident import bracket, qualify_table


def _row_dict(cols: list[str], row: tuple[Any, ...]) -> dict[str, Any]:
    return {cols[i]: row[i] for i in range(len(cols))}


def _asset_id_sql_pred(am_bracketed: str) -> str:
    """Trimmed NVARCHAR compare for sensor / serial keys (align calculated + raw tables)."""
    return f"LTRIM(RTRIM(CAST({am_bracketed} AS NVARCHAR(256)))) = ?"


def _asset_id_param(asset_metadata_id: str) -> str:
    return (asset_metadata_id or "").strip()


class _MutableNode:
    __slots__ = ("id", "node_type", "label", "asset_metadata_id", "children")

    def __init__(self, nid: str, node_type: str, label: str) -> None:
        self.id = nid
        self.node_type = node_type
        self.label = label
        self.asset_metadata_id: str | None = None
        self.children: dict[str, _MutableNode] = {}


def _add_flat_row(
    roots: dict[str, _MutableNode],
    row: dict[str, Any],
    levels: list,
    am_col: str,
) -> None:
    cur: dict[str, _MutableNode] = roots
    for i, lev in enumerate(levels):
        raw_id = row.get(lev.id_column)
        rid = str(raw_id).strip() if raw_id is not None else ""
        key = f"{lev.node_type}:{rid}"
        if key not in cur:
            lab = row.get(lev.label_column)
            cur[key] = _MutableNode(rid, lev.node_type, str(lab if lab is not None else ""))
        node = cur[key]
        if i == len(levels) - 1:
            am = row.get(am_col)
            node.asset_metadata_id = str(am).strip() if am is not None else None
        else:
            cur = node.children


def _mutable_to_hierarchy(n: _MutableNode) -> HierarchyNode:
    ordered = sorted(n.children.values(), key=lambda x: (x.node_type, x.label))
    ch = [_mutable_to_hierarchy(c) for c in ordered]
    return HierarchyNode(
        id=n.id,
        parent_id=None,
        node_type=n.node_type,
        label=n.label,
        asset_metadata_id=n.asset_metadata_id,
        children=ch,
    )


def build_hierarchy_flat_sql(cfg: AppJsonConfig) -> str:
    """Exact SQL used for flat_wide hierarchy (for /hierarchy/debug and logging)."""
    sqls = cfg.SQL
    h = sqls.hierarchy
    tbl = qualify_table(sqls.hierarchy_table)
    if not h.flat_levels:
        raise ValueError('SQL.hierarchy.mode is "flat_wide" but flat_levels is empty')
    parts: list[str] = []
    for lev in h.flat_levels:
        parts.append(f"CAST({bracket(lev.id_column)} AS NVARCHAR(256))")
        parts.append(f"CAST({bracket(lev.label_column)} AS NVARCHAR(1024))")
    am_b = bracket(h.flat_sensor_asset_metadata_column)
    parts.append(f"CAST({am_b} AS NVARCHAR(256))")
    return f"""
    SELECT DISTINCT {", ".join(parts)}
    FROM {tbl}
    WHERE CAST({am_b} AS NVARCHAR(256)) IS NOT NULL
      AND LTRIM(RTRIM(CAST({am_b} AS NVARCHAR(256)))) <> ''
    """


def build_hierarchy_parent_child_sql(cfg: AppJsonConfig) -> str:
    """Exact SQL used for parent_child hierarchy."""
    sqls = cfg.SQL
    h = sqls.hierarchy
    tbl = qualify_table(sqls.hierarchy_table)
    id_c = bracket(h.id_column)
    p_c = bracket(h.parent_id_column)
    t_c = bracket(h.node_type_column)
    l_c = bracket(h.label_column)
    am_c = bracket(h.asset_metadata_id_column) if h.asset_metadata_id_column.strip() else None
    if am_c:
        sel_am = f"CAST({am_c} AS NVARCHAR(256))"
    else:
        sel_am = "CAST(NULL AS NVARCHAR(256))"
    return f"""
    SELECT
      CAST({id_c} AS NVARCHAR(256)) AS id,
      CAST({p_c} AS NVARCHAR(256)) AS parent_id,
      CAST({t_c} AS NVARCHAR(128)) AS node_type,
      CAST({l_c} AS NVARCHAR(1024)) AS label,
      {sel_am} AS asset_metadata_id
    FROM {tbl}
    """


def fetch_hierarchy_flat(cfg: AppJsonConfig) -> HierarchyResponse:
    sqls = cfg.SQL
    h = sqls.hierarchy
    sql = build_hierarchy_flat_sql(cfg)
    _cols, rows = run_query_with_columns(sql.strip(), cfg=cfg)
    roots_map: dict[str, _MutableNode] = {}
    am_col = h.flat_sensor_asset_metadata_column
    for row in rows:
        r: dict[str, Any] = {}
        col_idx = 0
        for lev in h.flat_levels:
            r[lev.id_column] = row[col_idx]
            r[lev.label_column] = row[col_idx + 1]
            col_idx += 2
        r[am_col] = row[col_idx] if col_idx < len(row) else None
        _add_flat_row(roots_map, r, h.flat_levels, am_col)

    roots = [_mutable_to_hierarchy(n) for n in sorted(roots_map.values(), key=lambda x: (x.node_type, x.label))]
    return HierarchyResponse(roots=roots)


def fetch_hierarchy(cfg: AppJsonConfig) -> HierarchyResponse:
    sqls = cfg.SQL
    h = sqls.hierarchy
    if h.mode.strip().lower() == "flat_wide":
        return fetch_hierarchy_flat(cfg)

    sql = build_hierarchy_parent_child_sql(cfg)
    cols, rows = run_query_with_columns(sql.strip(), cfg=cfg)
    by_id: dict[str, dict[str, Any]] = {}
    stypes = {x.lower() for x in h.sensor_node_types}
    for row in rows:
        r = _row_dict(cols, row)
        nid = str(r["id"]) if r["id"] is not None else ""
        pid = str(r["parent_id"]) if r.get("parent_id") is not None else None
        nt = str(r["node_type"] or "")
        lab = str(r["label"] or "")
        am = r.get("asset_metadata_id")
        if am is not None:
            ams = str(am)
        elif nt.lower() in stypes:
            ams = nid
        else:
            ams = None
        by_id[nid] = {
            "id": nid,
            "parent_id": pid,
            "node_type": nt,
            "label": lab,
            "asset_metadata_id": ams,
            "children": [],
        }

    for _nid, node in by_id.items():
        pid = node["parent_id"]
        if pid and pid in by_id:
            by_id[pid]["children"].append(node)

    roots: list[dict[str, Any]] = []
    for _nid, node in by_id.items():
        pid = node["parent_id"]
        if not pid or pid not in by_id:
            roots.append(node)

    def to_pydantic(d: dict[str, Any]) -> HierarchyNode:
        ch = [to_pydantic(c) for c in d["children"]]
        return HierarchyNode(
            id=d["id"],
            parent_id=d["parent_id"],
            node_type=d["node_type"],
            label=d["label"],
            asset_metadata_id=d["asset_metadata_id"],
            children=ch,
        )

    return HierarchyResponse(roots=[to_pydantic(r) for r in roots])


def _validate_metric_column_name(name: str) -> str:
    t = name.strip()
    if not t or not all(c.isalnum() or c == "_" for c in t):
        raise ValueError(f"Invalid SQL identifier for feature column: {name!r}")
    return t


def fetch_calculated(
    cfg: AppJsonConfig,
    asset_metadata_id: str,
    features: list[str],
    range_days: int,
) -> CalculatedFeaturesResponse:
    if not features:
        return CalculatedFeaturesResponse(
            asset_metadata_id=asset_metadata_id,
            range_days=range_days,
            series=[],
        )
    sqls = cfg.SQL
    c = sqls.calculated
    layout = (c.layout or "long").strip().lower()
    if layout == "wide":
        return fetch_calculated_wide(cfg, asset_metadata_id, features, range_days)

    tbl = qualify_table(sqls.calculated_table)
    tc = bracket(calculated_time_column(c))
    fnc = bracket(c.feature_name_column)
    vc = bracket(c.value_column)
    am = bracket(c.asset_metadata_id_column)
    start = range_start_utc(range_days)
    placeholders = ",".join("?" * len(features))
    sql = f"""
    SELECT CAST({tc} AS DATETIME2) AS ts,
           CAST({fnc} AS NVARCHAR(256)) AS feature_name,
           CAST({vc} AS FLOAT) AS feature_value
    FROM {tbl}
    WHERE {_asset_id_sql_pred(am)}
      AND {tc} >= ?
      AND {fnc} IN ({placeholders})
    ORDER BY {tc} ASC
    """
    params: list[Any] = [_asset_id_param(asset_metadata_id), start]
    params.extend(features)

    cols, rows = run_query_with_columns(sql.strip(), tuple(params), cfg=cfg)

    by_feat: dict[str, list[SeriesPoint]] = {f: [] for f in features}
    for row in rows:
        r = _row_dict(cols, row)
        fn = str(r["feature_name"])
        ts = r["ts"]
        if isinstance(ts, datetime) and ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        pt = SeriesPoint(ts=ts, value=float(r["feature_value"]), has_raw=False)
        if fn in by_feat:
            by_feat[fn].append(pt)

    series = [FeatureSeries(feature=f, points=by_feat[f]) for f in features]
    return CalculatedFeaturesResponse(
        asset_metadata_id=asset_metadata_id,
        range_days=range_days,
        series=series,
    )


def fetch_calculated_wide(
    cfg: AppJsonConfig,
    asset_metadata_id: str,
    features: list[str],
    range_days: int,
) -> CalculatedFeaturesResponse:
    """One row per timestamp; each selected metric is a physical column (e.g. rmsHoriz_g)."""
    sqls = cfg.SQL
    c = sqls.calculated
    allow = {x.strip() for x in c.wide_feature_allowlist if x.strip()}
    cleaned: list[str] = []
    for f in features:
        fn = _validate_metric_column_name(f)
        if allow and fn not in allow:
            raise ValueError(f"Feature {fn!r} is not in SQL.calculated.wide_feature_allowlist")
        cleaned.append(fn)

    tbl = qualify_table(sqls.calculated_table)
    tc = bracket(calculated_time_column(c))
    am = bracket(c.asset_metadata_id_column)
    start = range_start_utc(range_days)
    feat_select = ", ".join(
        f"CAST({bracket(name)} AS FLOAT) AS c{i}" for i, name in enumerate(cleaned)
    )
    sql = f"""
    SELECT CAST({tc} AS DATETIME2) AS ts, {feat_select}
    FROM {tbl}
    WHERE {_asset_id_sql_pred(am)}
      AND {tc} >= ?
    ORDER BY {tc} ASC
    """
    cols, rows = run_query_with_columns(sql.strip(), (_asset_id_param(asset_metadata_id), start), cfg=cfg)

    by_feat: dict[str, list[SeriesPoint]] = {f: [] for f in cleaned}
    for row in rows:
        r = _row_dict(cols, row)
        ts = r["ts"]
        if isinstance(ts, datetime) and ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        for i, fn in enumerate(cleaned):
            key = f"c{i}"
            if key not in r or r[key] is None:
                continue
            pt = SeriesPoint(ts=ts, value=float(r[key]), has_raw=False)
            by_feat[fn].append(pt)

    series = [FeatureSeries(feature=f, points=by_feat[f]) for f in cleaned]
    return CalculatedFeaturesResponse(
        asset_metadata_id=asset_metadata_id,
        range_days=range_days,
        series=series,
    )


def _norm_ts_second(ts: datetime) -> datetime:
    t = ts if ts.tzinfo else ts.replace(tzinfo=UTC)
    return t.replace(microsecond=0)


def fetch_raw_timestamps_in_range(
    cfg: AppJsonConfig,
    asset_metadata_id: str,
    range_days: int,
) -> set[datetime]:
    sqls = cfg.SQL
    r = sqls.raw
    tbl = qualify_table(sqls.raw_table)
    utc_c = bracket(raw_utc_column(r))
    am = bracket(r.asset_metadata_id_column)
    start = range_start_utc(range_days)
    sql = f"""
    SELECT DISTINCT CAST({utc_c} AS DATETIME2) AS ts
    FROM {tbl}
    WHERE {_asset_id_sql_pred(am)}
      AND {utc_c} >= ?
    """
    cols, rows = run_query_with_columns(sql.strip(), (_asset_id_param(asset_metadata_id), start), cfg=cfg)
    out: set[datetime] = set()
    for row in rows:
        rd = _row_dict(cols, row)
        ts = rd["ts"]
        if isinstance(ts, datetime):
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=UTC)
            out.add(ts.replace(microsecond=0))
    return out


def fetch_raw_timestamps_matching(
    cfg: AppJsonConfig,
    asset_metadata_id: str,
    timestamps: set[datetime],
) -> set[datetime]:
    """
    Return which of the given timestamps exist in the raw table for this sensor (second precision).

    Used for has_raw dots on the calculated chart. For very large raw tables, this avoids
    ``SELECT DISTINCT ... WHERE ts >= window`` which scans huge partitions; we only probe
    timestamps that already appear on calculated series (batched IN lists).
    """
    if not timestamps:
        return set()
    sqls = cfg.SQL
    r = sqls.raw
    tbl = qualify_table(sqls.raw_table)
    utc_c = bracket(raw_utc_column(r))
    am = bracket(r.asset_metadata_id_column)
    ts_sorted = sorted(timestamps)
    out: set[datetime] = set()
    chunk_size = 400
    for i in range(0, len(ts_sorted), chunk_size):
        chunk = ts_sorted[i : i + chunk_size]
        placeholders = ",".join("?" * len(chunk))
        sql = f"""
        SELECT DISTINCT CAST({utc_c} AS DATETIME2) AS ts
        FROM {tbl}
        WHERE {_asset_id_sql_pred(am)}
          AND CAST({utc_c} AS DATETIME2) IN ({placeholders})
        """
        params = (_asset_id_param(asset_metadata_id),) + tuple(chunk)
        cols, rows = run_query_with_columns(sql.strip(), params, cfg=cfg)
        for row in rows:
            rd = _row_dict(cols, row)
            ts = rd["ts"]
            if isinstance(ts, datetime):
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=UTC)
                out.add(ts.replace(microsecond=0))
    return out


def unique_timestamps_from_calculated(resp: CalculatedFeaturesResponse) -> set[datetime]:
    """Second-normalized timestamps from all calculated points (for raw existence probes)."""
    out: set[datetime] = set()
    for fs in resp.series:
        for p in fs.points:
            if isinstance(p.ts, datetime):
                out.add(_norm_ts_second(p.ts))
    return out


def merge_raw_flags(
    resp: CalculatedFeaturesResponse,
    raw_ts: set[datetime],
) -> CalculatedFeaturesResponse:
    raw_norm = {_norm_ts_second(t) for t in raw_ts}
    new_series: list[FeatureSeries] = []
    for fs in resp.series:
        pts: list[SeriesPoint] = []
        for p in fs.points:
            hn = isinstance(p.ts, datetime) and _norm_ts_second(p.ts) in raw_norm
            pts.append(SeriesPoint(ts=p.ts, value=p.value, has_raw=hn))
        new_series.append(FeatureSeries(feature=fs.feature, points=pts))
    return CalculatedFeaturesResponse(
        asset_metadata_id=resp.asset_metadata_id,
        range_days=resp.range_days,
        series=new_series,
    )


def _allowed_raw_value_column_set(r: RawColumnMap) -> set[str]:
    s: set[str] = set()
    if (r.sample_value_column or "").strip():
        s.add(r.sample_value_column.strip())
    for opt in r.waveform_value_columns:
        c = (opt.column or "").strip()
        if c:
            s.add(c)
    return s


def _trace_column_label(col: str) -> str:
    return {
        "horiz_g": "Horizontal (g)",
        "vert_g": "Vertical (g)",
        "axial_g": "Axial (g)",
        "horiz_in_per_s": "Horizontal (in/s)",
        "vert_in_per_s": "Vertical (in/s)",
        "axial_in_per_s": "Axial (in/s)",
    }.get(col.strip(), col)


def _columns_for_signal_bundle(r: RawColumnMap, bundle: str) -> list[str]:
    allowed = _allowed_raw_value_column_set(r)
    b = (bundle or "acceleration").strip().lower()
    if b not in ("acceleration", "velocity"):
        raise ValueError('signal_bundle must be "acceleration" or "velocity".')
    seq = r.waveform_velocity_columns if b == "velocity" else r.waveform_acceleration_columns
    return [c.strip() for c in seq if c.strip() in allowed]


def _resolve_raw_value_column(r: RawColumnMap, value_column: str | None) -> str:
    allowed = _allowed_raw_value_column_set(r)
    if not allowed:
        raise ValueError("Set SQL.raw.sample_value_column and/or SQL.raw.waveform_value_columns in config.")
    if value_column is None or not value_column.strip():
        default = (r.sample_value_column or "").strip()
        if default in allowed:
            return _validate_metric_column_name(default)
        return _validate_metric_column_name(sorted(allowed)[0])
    vc = value_column.strip()
    if vc not in allowed:
        raise ValueError(f"value_column {vc!r} is not allowlisted; allowed: {sorted(allowed)}")
    return _validate_metric_column_name(vc)


def fetch_raw_availability_response(
    cfg: AppJsonConfig,
    asset_metadata_id: str,
    range_days: int,
) -> RawAvailabilityResponse:
    ts_set = fetch_raw_timestamps_in_range(cfg, asset_metadata_id, range_days)
    return RawAvailabilityResponse(
        asset_metadata_id=asset_metadata_id,
        available_timestamps=sorted(ts_set),
    )


def fetch_raw_waveform(
    cfg: AppJsonConfig,
    asset_metadata_id: str,
    timestamp: datetime,
    *,
    value_column: str | None = None,
    signal_bundle: str | None = None,
) -> RawWaveformResponse | None:
    sqls = cfg.SQL
    r = sqls.raw
    tbl = qualify_table(sqls.raw_table)
    utc_c = bracket(raw_utc_column(r))
    am = bracket(r.asset_metadata_id_column)
    ts = timestamp
    if ts.tzinfo:
        ts = ts.astimezone(UTC).replace(tzinfo=None)
    # Match merge_raw_flags / fetch_raw_timestamps_in_range (microsecond stripped).
    ts_floor = ts.replace(microsecond=0)

    storage = (r.waveform_storage or "per_event_rows").strip().lower()

    if storage == "single_column_json":
        sc = bracket(r.samples_column)
        sql = f"""
        SELECT TOP 1 CAST({sc} AS NVARCHAR(MAX)) AS samples_json
        FROM {tbl}
        WHERE {_asset_id_sql_pred(am)}
          AND {utc_c} >= ?
          AND {utc_c} < DATEADD(SECOND, 1, ?)
        """
        cols, rows = run_query_with_columns(
            sql.strip(), (_asset_id_param(asset_metadata_id), ts_floor, ts_floor), cfg=cfg
        )
        if not rows:
            return None
        cell = _row_dict(cols, rows[0]).get("samples_json")
        samples = parse_samples(cell)
        col0 = (r.sample_value_column or "samples").strip() or "samples"
        tr0 = RawWaveformTrace(column=col0, label=_trace_column_label(col0) if col0 != "samples" else "Waveform", samples=samples)
        return RawWaveformResponse(
            asset_metadata_id=asset_metadata_id,
            timestamp=timestamp,
            sample_rate_hz=None,
            relative_time_column="",
            relative_sample_times=[],
            signal_bundle=None,
            traces=[tr0],
            samples=samples,
            value_column=col0 if col0 != "samples" else None,
        )

    # per_event_rows: ~16k rows ordered by relative time
    rel_c = bracket(r.relative_time_column)
    use_legacy_single = value_column is not None and bool(value_column.strip())

    if use_legacy_single:
        resolved_col = _resolve_raw_value_column(r, value_column)
        val_c = bracket(resolved_col)
        sql = f"""
        SELECT CAST({rel_c} AS FLOAT) AS rel_t, CAST({val_c} AS FLOAT) AS v
        FROM {tbl}
        WHERE {_asset_id_sql_pred(am)}
          AND {utc_c} >= ?
          AND {utc_c} < DATEADD(SECOND, 1, ?)
          AND {val_c} IS NOT NULL
          AND {rel_c} IS NOT NULL
        ORDER BY CAST({rel_c} AS FLOAT) ASC
        """
        cols, rows = run_query_with_columns(
            sql.strip(), (_asset_id_param(asset_metadata_id), ts_floor, ts_floor), cfg=cfg
        )
        if not rows:
            return None
        rel_times: list[float] = []
        samples: list[float] = []
        for row in rows:
            rd = _row_dict(cols, row)
            v = rd.get("v")
            rt = rd.get("rel_t")
            if v is not None and rt is not None:
                samples.append(float(v))
                rel_times.append(float(rt))
        tr = RawWaveformTrace(column=resolved_col, label=_trace_column_label(resolved_col), samples=samples)
        rel_disp = (r.relative_time_column or "time").strip() or "time"
        return RawWaveformResponse(
            asset_metadata_id=asset_metadata_id,
            timestamp=timestamp,
            sample_rate_hz=None,
            relative_time_column=rel_disp,
            relative_sample_times=rel_times,
            signal_bundle=None,
            traces=[tr],
            samples=samples,
            value_column=resolved_col,
        )

    bundle = (signal_bundle or "acceleration").strip().lower()
    bundle_cols = _columns_for_signal_bundle(r, bundle)
    if len(bundle_cols) != 3:
        raise ValueError(
            f"signal_bundle={bundle!r} requires 3 allowlisted physical columns; "
            f"got {len(bundle_cols)}: {bundle_cols}. "
            "Align SQL.raw.waveform_acceleration_columns / waveform_velocity_columns with "
            "sample_value_column and waveform_value_columns."
        )

    aliases = [f"t{i}" for i in range(3)]
    select_parts = [
        f"CAST({bracket(_validate_metric_column_name(c))} AS FLOAT) AS {aliases[i]}"
        for i, c in enumerate(bundle_cols)
    ]
    null_checks = " AND ".join(
        f"{bracket(_validate_metric_column_name(c))} IS NOT NULL" for c in bundle_cols
    )
    sql = f"""
    SELECT CAST({rel_c} AS FLOAT) AS rel_t, {", ".join(select_parts)}
    FROM {tbl}
    WHERE {_asset_id_sql_pred(am)}
      AND {utc_c} >= ?
      AND {utc_c} < DATEADD(SECOND, 1, ?)
      AND {rel_c} IS NOT NULL
      AND ({null_checks})
    ORDER BY CAST({rel_c} AS FLOAT) ASC
    """
    cols, rows = run_query_with_columns(
        sql.strip(), (_asset_id_param(asset_metadata_id), ts_floor, ts_floor), cfg=cfg
    )
    if not rows:
        return None
    rel_times: list[float] = []
    bins: list[list[float]] = [[], [], []]
    for row in rows:
        rd = _row_dict(cols, row)
        rt = rd.get("rel_t")
        if rt is None:
            continue
        row_vals: list[float] = []
        for al in aliases:
            v = rd.get(al)
            if v is None:
                row_vals = []
                break
            row_vals.append(float(v))
        if len(row_vals) != 3:
            continue
        rel_times.append(float(rt))
        for i in range(3):
            bins[i].append(row_vals[i])
    if not rel_times:
        return None
    traces = [
        RawWaveformTrace(column=bundle_cols[i], label=_trace_column_label(bundle_cols[i]), samples=bins[i])
        for i in range(3)
    ]
    first = traces[0].samples
    rel_disp = (r.relative_time_column or "time").strip() or "time"
    return RawWaveformResponse(
        asset_metadata_id=asset_metadata_id,
        timestamp=timestamp,
        sample_rate_hz=None,
        relative_time_column=rel_disp,
        relative_sample_times=rel_times,
        signal_bundle=bundle,
        traces=traces,
        samples=first,
        value_column=bundle_cols[0],
    )
