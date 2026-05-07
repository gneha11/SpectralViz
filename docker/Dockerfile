# Single image: Vite-built SPA + FastAPI + ODBC, served on port 80 (nginx → uvicorn on 127.0.0.1:8000).
# Build:  docker compose build
# Run:    docker compose up -d
# Stop:   docker compose down

FROM node:20-bookworm-slim AS frontend
WORKDIR /fe
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.11-slim-bookworm

WORKDIR /app

RUN apt-get update \
  && apt-get install -y --no-install-recommends \
       curl gnupg apt-transport-https ca-certificates nginx supervisor \
  && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
  && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list \
  && apt-get update \
  && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
  && rm -rf /var/lib/apt/lists/* \
  && rm -f /etc/nginx/sites-enabled/default

COPY backend/pyproject.toml ./pyproject.toml
COPY backend/README.md ./README.md
COPY backend/app ./app
COPY config.example.json ./config.example.json
RUN pip install --no-cache-dir -q -e .

COPY --from=frontend /fe/dist /usr/share/nginx/html
COPY docker/nginx.single.conf /etc/nginx/conf.d/default.conf
COPY docker/supervisord-main.conf /etc/supervisor/supervisord.conf
COPY docker/supervisord-programs.conf /etc/supervisor/conf.d/spectralviz.conf

ENV PYTHONUNBUFFERED=1
EXPOSE 80

CMD ["/usr/bin/supervisord", "-n", "-c", "/etc/supervisor/supervisord.conf"]
