"""UI-facing settings derived from env + JSON config (no secrets)."""

from __future__ import annotations

from fastapi import APIRouter

from app.config import AppJsonConfig, load_json_config
from app.config import RawColumnMap
from app.models.schemas import RawWaveformBundleOut, RawWaveformColumnOptionOut, UiSettingsResponse

router = APIRouter(tags=["settings"])


def _axis_accel_short_label(col: str) -> str | None:
    return {
        "horiz_g": "Horizontal (g)",
        "vert_g": "Vertical (g)",
        "axial_g": "Axial (g)",
    }.get(col.strip())


def _primary_row_label(col: str) -> str:
    return _axis_accel_short_label(col) or f"Primary ({col})"


def _infer_group(col: str, explicit: str) -> str:
    t = (explicit or "").strip().lower()
    if t in ("acceleration", "velocity", "other"):
        return t
    c = col.lower()
    if c.endswith("_g") or "_g" in c:
        return "acceleration"
    if "per_s" in c or "_in_" in c:
        return "velocity"
    return "other"


def _raw_allowlist(r: RawColumnMap) -> set[str]:
    s: set[str] = set()
    if (r.sample_value_column or "").strip():
        s.add(r.sample_value_column.strip())
    for opt in r.waveform_value_columns:
        c = (opt.column or "").strip()
        if c:
            s.add(c)
    return s


def _raw_waveform_signal_bundles(cfg: AppJsonConfig) -> list[RawWaveformBundleOut]:
    r = cfg.SQL.raw
    allow = _raw_allowlist(r)
    out: list[RawWaveformBundleOut] = []
    acc = [c.strip() for c in r.waveform_acceleration_columns if c.strip() in allow]
    if len(acc) == 3:
        out.append(RawWaveformBundleOut(id="acceleration", label="Acceleration (g)"))
    vel = [c.strip() for c in r.waveform_velocity_columns if c.strip() in allow]
    if len(vel) == 3:
        out.append(RawWaveformBundleOut(id="velocity", label="Velocity (in/s)"))
    return out


def _raw_waveform_column_options(cfg: AppJsonConfig) -> list[RawWaveformColumnOptionOut]:
    r = cfg.SQL.raw
    seen: set[str] = set()
    out: list[RawWaveformColumnOptionOut] = []
    sc = (r.sample_value_column or "").strip()
    if sc:
        seen.add(sc)
        lab = (r.sample_value_label or "").strip() or _primary_row_label(sc)
        grp = _infer_group(sc, r.sample_value_group or "")
        out.append(RawWaveformColumnOptionOut(column=sc, label=lab, group=grp))
    for opt in r.waveform_value_columns:
        col = (opt.column or "").strip()
        if not col or col in seen:
            continue
        seen.add(col)
        lab = (opt.label or "").strip() or _axis_accel_short_label(col) or col
        grp = _infer_group(col, opt.group or "")
        out.append(RawWaveformColumnOptionOut(column=col, label=lab, group=grp))
    return out


@router.get("/ui-settings", response_model=UiSettingsResponse)
def get_ui_settings() -> UiSettingsResponse:
    cfg = load_json_config()
    c = cfg.SQL.calculated
    layout = (c.layout or "long").strip().lower()
    opts = [x.strip() for x in c.wide_feature_allowlist if x.strip()] if layout == "wide" else []
    return UiSettingsResponse(
        calculated_layout=layout,
        calculated_feature_options=opts,
        raw_waveform_column_options=_raw_waveform_column_options(cfg),
        raw_waveform_signal_bundles=_raw_waveform_signal_bundles(cfg),
    )
