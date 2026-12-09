# Development

## Run with SQLite

No `.env` file is needed for the local SQLite setup. From the project root:

```bash
backend/.venv/bin/pip install -r backend/requirements.txt
cd backend
./.venv/bin/alembic upgrade head
./.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
npm install --prefix frontend
npm run dev --prefix frontend
```

For speech, install `espeak-ng`; for video assembly, install both `ffmpeg` and `ffprobe`.

## Use PostgreSQL/Redis

Copy `backend/.env.example` to `backend/.env`, ensure the database URL matches your PostgreSQL service, and run migrations before the API. Start PostgreSQL and Redis with `docker compose up -d postgres redis`.

## Docker

`docker compose up --build` starts the full development stack. The backend applies Alembic migrations before serving. Persistent PostgreSQL data uses the `postgres_data` volume and media uses `storage/`.

## Validation

```bash
cd backend && .venv/bin/pytest -q && .venv/bin/alembic check
cd ../frontend && npm test && npm run build && npm run lint
```

Use local test providers. Never put paid provider keys in source code or commit `.env`.

