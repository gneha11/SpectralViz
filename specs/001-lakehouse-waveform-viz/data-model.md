# Data Model: Lakehouse Waveform Visualization

**Feature**: `001-lakehouse-waveform-viz`  
**Date**: 2026-04-16

## Overview

The application **does not own** persistent storage. It **reads** from three Lakehouse tables. All identifiers below must be **confirmed against the physical schema** (column names may vary slightly; use views if provided by data engineering).

## Logical entities

### Asset hierarchy node

| Concept | Description |
|---------|-------------|
| **Source** | `asset_master.assets_hierarchy` |
| **Purpose** | Tree from tenant → enterprise → site → area → unit → equipment → **sensor** |
| **Key** | Stable node id per row; **sensor** rows carry **`asset_metadata_id`** used by telemetry |
| **Relationships** | Parent/child edges implied by hierarchy columns (e.g., parent id, level type) — **exact columns TBD** |

**API shape (logical)**: Nested tree or flat list with `parent_id`, `node_type`, `label`, `asset_metadata_id` (nullable except for sensor).

---

### Calculated feature point

| Concept | Description |
|---------|-------------|
| **Source** | `telemetry_gold.gold_calculated_waveform_data` |
| **Grain** | One row per **sensor** (`asset_metadata_id`) per **timestamp** per **feature** (or wide table with multiple feature columns — **TBD from schema**) |
| **Fields (logical)** | `asset_metadata_id`, timestamp, feature name / column, numeric value |
| **Filters** | Time in `[now − window, now]` for window ∈ {7,30,60,90} days |

---

### Raw waveform record

| Concept | Description |
|---------|-------------|
| **Source** | `telemetry_gold.gold_raw_waveform_data` |
| **Grain** | One row per **sensor** + **event time** with **~16k samples** (array or blob) |
| **Fields (logical)** | `asset_metadata_id`, timestamp (or correlation id), waveform samples |
| **Use** | Availability check vs calculated points; full payload for drill-down |

---

### Raw availability flag

| Concept | Description |
|---------|-------------|
| **Definition** | Exists row in raw table with **matching** `asset_metadata_id` and **aligned** timestamp (and optional correlation id) to calculated point |
| **Delivery** | Boolean per calculated point, or separate lightweight endpoint returning timestamps with raw |

## Validation rules (from spec)

- **FR-002**: All queries scoped by selected sensor’s **`asset_metadata_id`**.
- **FR-003**: Time window relative to “now”; max **90 days** aligned with Lakehouse retention.
- **FR-005 / FR-006**: Availability derived from join/semi-join logic documented in `research.md`.

## State transitions

None for persisted entities (read-only). **UI state**: selected sensor, feature multi-select, time window, active chart point for modal.
