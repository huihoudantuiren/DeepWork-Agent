FROM node:22-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY app app
COPY skills skills
COPY data data
COPY --from=ui /ui/dist frontend/dist
RUN useradd -m worker && mkdir runtime && chown worker runtime
USER worker
CMD [".venv/bin/uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
