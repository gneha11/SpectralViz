# SpectralViz

Minimal Lakehouse waveform visualization (FastAPI + React). Specs and tasks live under `specs/001-lakehouse-waveform-viz/`.

**Runbook:** see `specs/001-lakehouse-waveform-viz/quickstart.md` and `docs/operations.md`.

Quick options (requires `config.local.json` with Fabric credentials; see `config.example.json`):

- **Docker:** `docker compose up --build` → UI `http://localhost:8080`, API `http://localhost:8000` (mount `config.local.json` as in `docker-compose.yml` comments)
- **Local dev:** API in `backend/` (`uvicorn app.main:app --reload`); UI in `frontend/` with `npm run dev` → `http://localhost:5173`
