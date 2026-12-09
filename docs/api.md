# API

FastAPI OpenAPI documentation is available at `/docs`.

All application endpoints are under `/api/v1`.

## Authentication

- `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`
- `GET /auth/me`, `PATCH /auth/me`, `POST /auth/password`

Registration and login return an access token, refresh token, and user profile. Protected routes use `Authorization: Bearer <access_token>`.

## Projects and assets

- `GET|POST /projects`, `GET|PATCH|DELETE /projects/{project_id}`
- `POST /assets/upload`, `GET /assets`, `GET /assets/{asset_id}`, `GET /assets/{asset_id}/preview`, `GET /assets/{asset_id}/download`, `PATCH /assets/{asset_id}`, `DELETE /assets/{asset_id}`
- Asset preview serves supported media inline to authenticated owners; update can change the display filename and project assignment.
- List routes accept `limit` and `offset`; project/asset lists support owner-scoped search and type filters.

## Creative features

- `POST /images/generate`: labeled local illustration demo.
- `GET /voice/options`, `POST /voice/generate`: local eSpeak NG speech synthesis.
- `GET /ai/providers`, `GET /ai/health`: report configured and reachable providers.
- `POST /ai/text/generate`: Ollama local text by default; supports Gemini when selected.
- `POST /ai/images/generate`: ComfyUI local generation, Cloudflare Workers AI, or labeled local demo. Generated images are saved as user-owned assets.
- `POST /ai/speech/generate`, `GET /ai/elevenlabs/voices`: local speech or optional ElevenLabs voices and speech.
- `POST /ai/transcription/create`: select `provider=faster-whisper` (local) or `provider=groq` (external); supports optional transcript asset saving and project association.
- `POST /video/image-to-video`: FFmpeg still-image animation, with optional audio.
- `GET|PUT /editor/projects/{project_id}`: restore/save timeline state.
- `GET|POST /workflows`, `POST /workflows/{workflow_id}/execute`, `GET /workflows/{workflow_id}/runs`, `DELETE /workflows/{workflow_id}`.
- `GET /jobs`, `GET /jobs/{job_id}`, `POST /jobs/{job_id}/cancel`.

## Health

- `GET /health`: process health.
- `GET /health/ready`: database readiness.

All project, asset, job, timeline, and workflow operations require a valid access token and enforce user ownership.

Local AI endpoints require locally running Ollama or ComfyUI services, or the optional faster-whisper package/model. They return clear unavailable errors instead of silently substituting paid providers or mock outputs.

