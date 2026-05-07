# Quickstart: Lakehouse Waveform Visualization

**Feature**: `001-lakehouse-waveform-viz`  
**Date**: 2026-04-16

## Prerequisites

- **Docker** and **Docker Compose** v2+ (for containerized run)
- **ODBC Driver 17 or 18 for SQL Server** on the machine running the API (included in `docker/backend.Dockerfile`)
- A **Lakehouse SQL endpoint** reachable from the runtime (VPN/firewall per assumptions)
- **Single JSON config**: copy **`config.example.json`** → **`config.local.json`** at repo root (gitignored); see **`docs/operations.md`** for FR-014 / SC-006 (trusted network, no app login v1)

## Configuration

- Path defaults to **`<repo>/config.local.json`**; override with **`APP_CONFIG_PATH`**.
- Top-level keys: **`FABRIC_LAKEHOUSE`** (endpoint, lakehouse name, database, tenant, client id/secret) and optional **`SQL`** table/column maps (defaults match `schema-notes.md`; change after Fabric `printSchema()`).

## Run with Docker Compose

Mount **`config.local.json`** (see comments in `docker-compose.yml`), then:

```bash
docker compose up --build
```

- **UI**: `http://localhost:8080` — nginx proxies **`/api`** to the backend
- **API**: `http://localhost:8000` — `GET /api/v1/health`, docs at `http://localhost:8000/docs`

## Run locally — two terminals

**API**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -e .
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**UI**

```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** (Vite dev server proxies `/api` to port 8000).

## Smoke checks

1. `GET /api/v1/health` → `200`
2. `GET /api/v1/hierarchy` → tree from **`asset_master.assets_hierarchy`** (per your **`SQL`** config)
3. Select sensor → calculated chart loads
4. Click orange **has-raw** point → raw waveform modal

## VM deployment

- Run the **same images** with production **`config.local.json`** (mount or secret store).
- Restrict with **VPN / private subnet** (see spec Edge Cases).

## Troubleshooting

- **ODBC / login errors**: Verify service principal, SQL endpoint, and `database` name in JSON.
- **Empty hierarchy**: Confirm table/column names under **`SQL`** and Lakehouse permissions.
- **CORS**: For custom origins, set **`CORS_ORIGIN`** on the API (default includes `http://localhost:5173`).
