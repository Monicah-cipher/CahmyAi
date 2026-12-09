# Architecture

## Overview

- `frontend/`: React, TypeScript, Vite, React Query, and Lucide UI.
- `backend/app/api/v1/`: versioned FastAPI endpoints.
- `backend/app/models/`: SQLAlchemy 2 persistent models.
- `backend/app/schemas/`: Pydantic request/response validation.
- `backend/app/integrations/`: local image and speech provider adapters.
- `backend/app/storage/`: confined local media path resolution.
- `backend/app/workers/`: Celery application configuration.
- `backend/migrations/`: Alembic schema history.
- `storage/`: local media files, ignored by Git.

The frontend talks to `/api/v1` through `frontend/src/api/client.ts`. Access tokens are attached to API requests; refresh requests rotate stored refresh tokens. User-specific resources are queried by both resource ID and owner ID.

## Local providers

- `DemoImageProvider` creates an SVG illustration with an explicit “not AI-generated” label.
- `LocalEspeakProvider` invokes eSpeak NG using an argument array (no shell) to produce WAV speech. Voice IDs and speed are allow-listed.
- The video endpoint uses FFmpeg to pan/zoom a user-owned raster image and optionally mux user-owned audio. It is not generative AI video.

## Processing status

Generation jobs and workflow runs persist their status in the database. The current local demo routes execute synchronously; Celery and Redis are configured for future queue-backed processing, not currently used by these routes.

## Security boundaries

- Passwords use salted scrypt hashes.
- Access JWTs expire after 15 minutes by default. Refresh tokens are random, hashed in the database, and rotated on refresh.
- Upload extensions and file signatures are checked; storage names are generated server-side; size is bounded.
- Files are downloaded only through authenticated owner-checked endpoints.
- FFmpeg receives fixed argument arrays and server-resolved paths; user input is not a shell command.
- CORS origins are explicit configuration.

