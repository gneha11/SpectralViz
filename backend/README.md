# SpectralViz API

Run locally:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -e .
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Ensure **`config.local.json`** exists at the repo root (or set **`APP_CONFIG_PATH`** to its full path). The API connects to Fabric with the credentials in that file.
