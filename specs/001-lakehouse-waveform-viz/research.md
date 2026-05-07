# Research: Lakehouse Waveform Visualization

**Feature**: `001-lakehouse-waveform-viz`  
**Date**: 2026-04-16

## 1. Lakehouse / SQL connectivity from Python (FastAPI)

**Decision**: Use **ODBC** to the platform’s **SQL analytics endpoint** via **`pyodbc`** (synchronous calls inside thread pool or async wrapper) with connection settings sourced from the single config file (SQL endpoint URL/host, database/workspace, **tenant id**, **client id**, **client secret** for service principal, ODBC driver name).

**Rationale**: Microsoft Fabric / Synapse-style lakehouses expose **TDS-compatible SQL endpoints**; `pyodbc` + **Microsoft ODBC Driver 18 for SQL Server** is the most common production path. Credentials match the user’s stated **tenant id, client id, secret** pattern (Azure AD service principal).

**Alternatives considered**:

- **JDBC-only / Spark driver**: Heavier JVM dependency; unnecessary if SQL endpoint is available.
- **REST-only SQL APIs**: Possible but less standardized; ODBC/SQL is simpler for ad-hoc queries from FastAPI.
- **Databricks SQL connector**: Appropriate only if the lakehouse is Databricks; keep adapter boundary in `services/` if the platform differs.

**Unknowns to validate in implementation**: Exact ODBC connection string shape for your specific workspace (Fabric vs Synapse vs other). Encapsulate in one module so swapping DSN parameters is trivial.

---

## 2. Timestamp alignment between calculated and raw

**Decision**: Primary join key **`asset_metadata_id` + event timestamp** using a single canonical timestamp column name per table (e.g., `event_time` / `timestamp` — **confirm column names in schema** during implementation). If both tables expose a **correlation / batch id**, use it as a secondary filter when present.

**Rationale**: Spec FR-005/FR-007 require deterministic matching; equality on normalized UTC timestamps avoids fuzzy joins for v1.

**Alternatives considered**:

- **Tolerance window** (±N ms): Use only if schema audit shows clock skew; add as v1.1 if needed.

---

## 3. Large waveform payload strategy (FR-011)

**Decision**: Return raw waveform as **JSON array of numbers** or **base64-encoded float32 binary**, with **`gzip` compression** at HTTP layer (FastAPI/Starlette `GZipMiddleware` or explicit `Content-Encoding`). Optional **`Range`-like** pagination only if profiling shows need; prefer single response &lt; ~1–2 MB compressed for ~16k doubles.

**Rationale**: ~16k float64 values ≈ 128 KB raw JSON numbers—acceptable; gzip reduces further. Keeps browser parsing simple.

**Alternatives considered**:

- **Arrow / Parquet**: Better for bulk analytics; overkill for single-event drill-down.
- **WebSocket streaming**: Unnecessary for one-shot drill-down.

---

## 4. Frontend stack and charts

**Decision**: **React 18 + Vite + TypeScript**. **Recharts** (or **Lightweight Charts**) for line series and marker styling for “raw available” points.

**Rationale**: Matches common patterns; `reference_standards/rrxui` provides component/tailwind patterns to align with (minimal chrome per spec).

**Alternatives considered**:

- **Plain Canvas/WebGL**: More performant for huge series; not required for single-sensor views at 90-day daily/hourly granularity.

---

## 5. CORS and deployment

**Decision**: Backend enables **CORS** for the frontend origin in dev (`localhost`) and configured production origin (VM hostname) via config.

**Rationale**: SPA + separate FastAPI port requires CORS in dev; production may use reverse proxy same-origin—still configure explicitly.

---

## 6. Observability (minimal)

**Decision**: **Structured logging** (`structlog` or stdlib logging JSON) on API requests, query duration, and errors; no mandatory APM for v1.

**Rationale**: FR-014 defers SSO; ops still need failure diagnosis on VM.
