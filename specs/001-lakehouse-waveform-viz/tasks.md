# Tasks: Lakehouse Waveform Visualization

**Input**: Design documents from `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\specs\001-lakehouse-waveform-viz\`  
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Omitted (not requested in feature spec). Add pytest/Vitest tasks later if you adopt TDD.

**Security note**: Use **placeholders only** in tracked files. Put real `tenant_id`, `client_id`, and `client_secret` in a **gitignored** `config.local.json` (or secret store)—never commit live secrets.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Parallelizable (different files, no blocking deps)
- **[Story]**: [US1]–[US4] for user-story phases only

---

## Phase 1: Setup (shared infrastructure)

**Purpose**: Repository layout matching `plan.md`.

- [x] T001 Create `backend/`, `frontend/`, and `docker/` directories at `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\` per `specs/001-lakehouse-waveform-viz/plan.md`
- [x] T002 [P] Add `backend/pyproject.toml` with Python 3.11+, FastAPI, pydantic-settings, uvicorn, pyodbc, httpx (dev) at `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\backend\pyproject.toml`
- [x] T003 [P] Scaffold Vite + React + TypeScript app with `package.json` and `vite.config.ts` at `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\frontend\`
- [x] T004 [P] Add root `.gitignore` including `config.local.json`, `.env`, `**/__pycache__/`, `frontend/node_modules/`, `dist/` at `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\.gitignore`

---

## Phase 2: Foundational (blocking prerequisites)

**Purpose**: Confirmed schema, config contract, and backend shell—**must finish before user stories**.

**⚠️ CRITICAL**: No user story implementation until Phase 2 is done.

- [x] T005 In Microsoft Fabric (notebook or Spark job) attach to lakehouse `perceptiv_LH` (or your target), read Delta tables `asset_master.assets_hierarchy`, `telemetry_gold.gold_calculated_waveform_data`, `telemetry_gold.gold_raw_waveform_data`, and run **`printSchema()`** (or `display(df.schema)` in PySpark) for each DataFrame; paste full schema output into `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\specs\001-lakehouse-waveform-viz\schema-notes.md` and update `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\specs\001-lakehouse-waveform-viz\data-model.md` with **confirmed physical column names** for timestamp, `asset_metadata_id`, feature columns, and raw sample array columns
- [x] T006 Verify or extend **tracked example** JSON at `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\config.example.json` (scaffold uses top-level `"FABRIC_LAKEHOUSE"` with `"sql_endpoint"`, `"lakehouse_name"`, `"tenant_id"`, `"client_id"`, `"client_secret"` placeholders only—**never commit real secrets**); add a short note in `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\specs\001-lakehouse-waveform-viz\quickstart.md` that operators copy to **gitignored** `config.local.json` at repo root for real values
- [x] T007 Implement settings loader in `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\backend\app\config.py` using Pydantic to parse `FABRIC_LAKEHOUSE` from JSON; read path from env `APP_CONFIG_PATH` defaulting to `config.local.json` at repo root
- [x] T008 Implement FastAPI app entrypoint in `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\backend\app\main.py` with `GET /api/v1/health`, CORS for frontend origin, and `GZipMiddleware` for large JSON
- [x] T009 Implement ODBC SQL helper in `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\backend\app\services\lakehouse_sql.py` building connection strings from `FABRIC_LAKEHOUSE` and using **only column names documented in** `schema-notes.md`

**Checkpoint**: Schema confirmed, config shape agreed, backend runs locally with health check.

---

## Phase 3: User Story 1 — Navigate assets and choose a sensor (Priority: P1) 🎯 MVP

**Goal**: Expandable hierarchy from `asset_master.assets_hierarchy`; selecting a sensor drives context.

**Independent Test**: API returns tree; UI expands/collapses and stores selected `asset_metadata_id`.

- [x] T010 [US1] Implement hierarchy SQL + response models and `GET /api/v1/hierarchy` router in `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\backend\app\api\hierarchy.py` and register in `backend/app/main.py`
- [x] T011 [US1] Implement left-panel tree and selection state in `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\frontend\src\components\AssetHierarchyTree.tsx` and wire `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\frontend\src\App.tsx` to call `/api/v1/hierarchy`

**Checkpoint**: User Story 1 works end-to-end against real or stubbed backend.

---

## Phase 4: User Story 2 — Explore calculated features over time (Priority: P1)

**Goal**: Multi-select features, 7/30/60/90 day windows, line chart for selected sensor.

**Independent Test**: With fixed sensor, API returns filtered series; chart shows empty state when no rows.

- [x] T012 [US2] Implement calculated-series query + `GET /api/v1/calculated-features` in `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\backend\app\api\calculated.py` using columns from `schema-notes.md`
- [x] T013 [US2] Implement feature multi-select, range selector, and Recharts line chart in `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\frontend\src\components\CalculatedFeaturesChart.tsx` consuming backend API with selected `asset_metadata_id`

**Checkpoint**: User Stories 1 + 2 demonstrable together.

---

## Phase 5: User Story 3 — Raw availability + drill-down (Priority: P2)

**Goal**: Mark calculated points with raw; modal shows ~16k-sample waveform.

**Independent Test**: Availability matches backend; drill-down loads only when raw exists.

- [x] T014 [US3] Implement semi-join / EXISTS logic for raw availability + `GET /api/v1/raw-availability` (or merge flags into calculated response) in `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\backend\app\api\raw.py`
- [x] T015 [US3] Implement `GET /api/v1/raw-waveform` in `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\backend\app\api\raw.py` and chart point styling + modal waveform plot in `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\frontend\src\components\RawWaveformModal.tsx` and updates to `CalculatedFeaturesChart.tsx`

**Checkpoint**: User Story 3 complete; matches `contracts/openapi.yaml`.

---

## Phase 6: User Story 4 — Docker + ops alignment (Priority: P2)

**Goal**: Same images locally and on VM; ops doc reflects trusted-network-only v1.

**Independent Test**: `docker compose up` runs UI + API; docs mention no per-user auth.

- [x] T016 [US4] Add `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\docker\backend.Dockerfile` (install ODBC Driver 18), `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\docker\frontend.Dockerfile`, and `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\docker-compose.yml` mounting `config.local.json` via secret or bind mount
- [x] T017 [US4] Add `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\docs\operations.md` covering FR-014/SC-006 (trusted network, no app login v1), `FABRIC_LAKEHOUSE` config, and Fabric SQL endpoint connectivity

**Checkpoint**: Containerized run matches `quickstart.md`.

---

## Phase 7: Polish & cross-cutting

- [x] T018 [P] Align UI styling minimally with `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\reference_standards\rrxui\` patterns (spacing, typography) without full design-system scope
- [x] T019 [P] Update `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\specs\001-lakehouse-waveform-viz\contracts\openapi.yaml` if implementation diverges; keep frontend API client in `frontend/src/api/client.ts` in sync
- [x] T020 Run manual validation checklist from `c:\Users\610171212\OneDrive - Regal Rexnord\Desktop\nehagupta_AIML\Multi_Tenant\git_repo\SDD_insight_box\SpectralViz\specs\001-lakehouse-waveform-viz\quickstart.md` and fix gaps

---

## Dependencies & execution order

### Phase dependencies

- **Phase 1** → no deps.
- **Phase 2** → depends on Phase 1; **blocks** Phases 3–7.
- **Phases 3–6** → depend on Phase 2; proceed **P1 stories before P2** (US1, US2, then US3, US4) for fastest MVP.
- **Phase 7** → after desired user stories are done.

### User story dependencies

| Story | Depends on | Notes |
|-------|------------|--------|
| US1 | Phase 2 | None |
| US2 | Phase 2, US1 for `asset_metadata_id` from UI | Can mock sensor id for API-only dev |
| US3 | Phase 2, US2 | Needs calculated points to attach markers |
| US4 | Phases 1–2 | Can start after Phase 2 in parallel with US3 if split by person |

### Parallel opportunities

- **T002, T003, T004** in Phase 1 (different files).
- **T018, T019** in Phase 7.
- After Phase 2: **US3 backend** (T014) vs **US4 Docker** (T016) can overlap if staffing allows (watch shared files).

---

## Parallel example: Phase 1

```text
T002 backend/pyproject.toml
T003 frontend/ Vite scaffold
T004 .gitignore
```

---

## Implementation strategy

### MVP first (User Story 1 only)

1. Complete Phase 1 + Phase 2 (including **T005 printSchema** and **T006 config.example.json**).
2. Complete Phase 3 (US1).
3. Stop and demo hierarchy-only MVP.

### Incremental delivery

1. Add Phase 4 (US2) → calculated chart.
2. Add Phase 5 (US3) → raw markers + modal.
3. Add Phase 6 (US4) + Phase 7 polish.

---

## Task summary

| Phase | Task IDs | Count |
|-------|----------|-------|
| Setup | T001–T004 | 4 |
| Foundational | T005–T009 | 5 |
| US1 | T010–T011 | 2 |
| US2 | T012–T013 | 2 |
| US3 | T014–T015 | 2 |
| US4 | T016–T017 | 2 |
| Polish | T018–T020 | 3 |
| **Total** | **T001–T020** | **20** |

| User story | Tasks | Count |
|------------|-------|-------|
| US1 | T010–T011 | 2 |
| US2 | T012–T013 | 2 |
| US3 | T014–T015 | 2 |
| US4 | T016–T017 | 2 |

---

## Extension Hooks

**Optional Pre-Hook** (before tasks): git — `/speckit.git.commit` — “Commit outstanding changes before task generation?”

**Optional Hook** (after tasks): git — `/speckit.git.commit` — “Commit task changes?”
