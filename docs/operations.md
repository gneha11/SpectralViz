# SpectralViz operations (v1)

## Security model (FR-014 / SC-006)

- The **first release does not implement per-user login** in the application.
- **Access control is network-based**: deploy behind VPN, private subnet, or equivalent perimeter; do not expose the stack to the public internet without additional controls.

## Configuration

- Copy `config.example.json` to **`config.local.json`** at the repository root (this file is gitignored).
- Fill **`FABRIC_LAKEHOUSE`**: `sql_endpoint`, `lakehouse_name`, `database` (warehouse/database name for ODBC), `tenant_id`, `client_id`, `client_secret`.
- Adjust **`SQL`** table and column names if they differ from your Lakehouse `printSchema()` output (see `specs/001-lakehouse-waveform-viz/schema-notes.md`).
- Point the API at the file with **`APP_CONFIG_PATH`** if needed (defaults to `config.local.json` next to the backend working directory).

## Fabric SQL connectivity

- The API uses **ODBC Driver 17 or 18 for SQL Server** (auto-detected) with an **Azure AD access token** for scope `https://analysis.windows.net/powerbi/api/.default` (service principal: `tenant_id`, `client_id`, `client_secret` in `config.local.json`).
- The backend container image installs **msodbcsql18**; verify the SQL analytics endpoint is reachable from the host or VM where containers run.

## Docker Compose

- See repository root `docker-compose.yml`: UI on **http://localhost:8080**, API on **http://localhost:8000** (frontend proxies `/api` to the backend when using the bundled nginx config).
