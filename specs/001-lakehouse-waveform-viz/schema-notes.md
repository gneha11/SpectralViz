# Lakehouse schema notes (printSchema)

## Hierarchy: flat wide row (single row per sensor)

If your **asset** table has **one row per sensor** with the **full path** on that row (ids + names from enterprise down to sensor id / serial), configure:

| Config path | Purpose |
|-------------|---------|
| `SQL.hierarchy.mode` | `"flat_wide"` |
| `SQL.hierarchy.flat_levels` | Ordered list from **root → leaf**. Each item: `node_type` (UI label), `id_column`, `label_column` (exact Lakehouse column names). |
| `SQL.hierarchy.flat_sensor_asset_metadata_column` | Column that matches **`asset_metadata_id`** on telemetry (join key). |

Replace `flat_levels` example ids/names in `config.example.json` with your **real** column names (e.g. tenant, enterprise GUID, site, … sensor id, sensor serial).

The API builds a **nested tree in memory** from `SELECT DISTINCT` of those columns.

---

## Calculated + raw: `utcDatetime`

| Config path | Purpose |
|-------------|---------|
| `SQL.calculated.utc_datetime_column` | e.g. `utcDatetime` — used for time filters and series (overrides `time_column` when set). |
| `SQL.raw.utc_datetime_column` | e.g. `utcDatetime` — **same grain** as calculated for matching “has raw” and drill-down. |

Optional:

| Config path | Purpose |
|-------------|---------|
| `SQL.raw.micro_datetime_column` | e.g. `microDateTime` — documented for analysts; **not required** for current API queries. |

---

## Raw: ~16k rows per waveform (`per_event_rows`)

When each waveform is stored as **many rows** (~16384) sharing one **`utcDatetime`**, with a **relative** time column that resets every event:

| Config path | Purpose |
|-------------|---------|
| `SQL.raw.waveform_storage` | `"per_event_rows"` |
| `SQL.raw.relative_time_column` | e.g. `time` — ordered **0 → ~2 minutes** within one event; used in `ORDER BY` when loading samples. |
| `SQL.raw.sample_value_column` | **Required** — the numeric column for each sample (amplitude / voltage / etc.). **Replace the placeholder** in `config.example.json` with your real column name. |

Drill-down query: all rows with same `asset_metadata_id` + `utcDatetime`, ordered by `relative_time_column`.

For a **single JSON/array column** of samples instead, set `waveform_storage` to `single_column_json` and fill `samples_column`.

---

## After printSchema

1. Paste `printSchema()` output below this section for each table.  
2. Align every name in `config.local.json` with the **exact** column names from the lakehouse.
