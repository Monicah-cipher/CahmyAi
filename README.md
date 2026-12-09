# CahmyAi

**Create beyond imagination.**

CahmyAi is a full-stack creative workspace for projects and media, with optional local AI providers, local demo illustration and speech, FFmpeg video rendering, and a persistent timeline editor.

## What works now

- Email/password registration and login, hashed passwords, short-lived JWT access tokens, rotating refresh tokens, logout, profile update, and password change.
- User-isolated projects, uploads, downloads, jobs, workflows, and timelines.
- PostgreSQL with Alembic migrations; SQLite is the local default if `backend/.env` is absent.
- Local provider adapters for Ollama text, ComfyUI image generation, and faster-whisper transcription; these connect to locally hosted tools and never fall back silently to paid APIs.
- Local image illustration demo; clearly marked as not AI-generated.
- Local eSpeak NG speech synthesis; it is not an AI voice and does not clone voices.
- FFmpeg image-to-video rendering with optional audio; this animates a still image and is not generative video.
- Workflow save/run for local image, speech, and Ollama text providers.
- Saved media timeline state per project.
- Responsive dashboard with light/dark theme, real user identity, projects, media, and job status.
- Docker Compose configuration for PostgreSQL, Redis, FastAPI, Celery, and Vite.

## Known limitations

- Gemini, Groq, Cloudflare Workers AI, and ElevenLabs adapters are optional and require their own provider credentials; no requests are made automatically.
- Ollama and ComfyUI are not bundled; install and run them separately. ComfyUI also requires a compatible local model and API-format workflow. faster-whisper downloads its selected model on first use.
- Subtitle generation, script-to-scenes, true AI video, advanced editing/transitions, and editor-to-FFmpeg timeline export are not implemented yet.
- Generation and workflow endpoints currently run synchronously. Celery/Redis services are configured, but these endpoints are not queued as Celery tasks.
- The frontend stores access and refresh tokens in browser local storage. This is suitable only for this development build; a production deployment should move refresh tokens to secure, HttpOnly cookies and add email verification, password recovery, and stronger account lifecycle controls.
- Usage limits, collaboration, cloud storage, and production monitoring are not included.

Do not treat this portfolio build as production SaaS without completing those items and a deployment-specific security review.

## Kali Linux prerequisites

```bash
sudo apt update
sudo apt install -y python3 python3-venv nodejs npm ffmpeg espeak-ng docker.io docker-compose-plugin
```

Docker must be running for Compose mode. Alternatively, run locally with SQLite and no Redis.

## Local development (SQLite)

Run commands from the project root:

```bash
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
cd backend
./.venv/bin/alembic upgrade head
./.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In another terminal, from the project root:

```bash
npm install --prefix frontend
npm run dev --prefix frontend
```

Open http://localhost:5173. Register a user; there is no hardcoded development account. API docs are available at http://localhost:8000/docs.

With no `backend/.env`, the API uses `backend/aurixa.db` and stores media under the workspace `storage/` directory. Do not copy the PostgreSQL example environment file for this SQLite setup.

## PostgreSQL and Redis locally

Copy the backend environment template and start the database services:

```bash
cp backend/.env.example backend/.env
docker compose up -d postgres redis
cd backend
./.venv/bin/alembic upgrade head
./.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The template's PostgreSQL password is development-only. Set a new password in `backend/.env` and use the same local-only value for Compose's `POSTGRES_PASSWORD` if needed.

Start the optional worker in another terminal:

```bash
cd backend
./.venv/bin/celery -A app.workers.celery_app:celery_app worker --loglevel=info
```

## Docker Compose

From the project root:

```bash
docker compose up --build
```

The stack uses local-only defaults. Override `POSTGRES_PASSWORD` and `SECRET_KEY` for any shared environment. Compose serves the frontend on port 5173 and API on port 8000.

## Tests and checks

```bash
cd backend
./.venv/bin/pytest -q
./.venv/bin/alembic check
cd ../frontend
npm test
npm run build
npm run lint
```

The backend tests use isolated SQLite databases and local providers; tests require no paid API credentials. FFmpeg and eSpeak integration tests skip if those tools are unavailable.

## Configuration

See [backend/.env.example](./backend/.env.example) and [frontend/.env.example](./frontend/.env.example). Never commit `.env` files or real API credentials.

## AI providers

CahmyAi has a backend-only provider registry and supports mock development mode plus real API mode.

| Provider | Features | Environment |
| --- | --- | --- |
| Gemini | Text generation, script writing, prompt enhancement | `GEMINI_API_KEY`, `GEMINI_MODEL` |
| Groq | Audio transcription and speech-to-text | `GROQ_API_KEY`, `GROQ_TRANSCRIPTION_MODEL` |
| Cloudflare Workers AI | FLUX text-to-image generation | `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_IMAGE_MODEL` |
| ElevenLabs | Text-to-speech and voice selection | `ELEVENLABS_API_KEY`, `ELEVENLABS_MODEL` |
| Ollama | Local text generation and prompt enhancement | `OLLAMA_BASE_URL`, `OLLAMA_MODEL` |
| ComfyUI | Local image generation via its API workflow | `COMFYUI_BASE_URL`, `COMFYUI_WORKFLOW_PATH` |
| faster-whisper | Local audio transcription | `FASTER_WHISPER_MODEL`, `FASTER_WHISPER_DEVICE`, `FASTER_WHISPER_COMPUTE_TYPE` |

Default mock mode:

```bash
AI_MODE=mock
```

Mock mode returns clearly labelled sample text, sample speech, and a local decorative image. It does not represent real provider output or make external API calls.

To enable real providers, copy `backend/.env.example` to `backend/.env`, set `AI_MODE=real`, and add only the keys you have.

- Gemini: create an API key in Google AI Studio, then configure `GEMINI_API_KEY`. Official SDK: `google-genai`.
- Groq: create an API key in the Groq Console. Groq transcription currently uses `whisper-large-v3-turbo` and supports direct uploads up to 25 MB on the free tier.
- Cloudflare: copy an Account ID and create a Workers AI API token with Workers AI read/edit permissions. The default model is `@cf/black-forest-labs/flux-1-schnell`.
- ElevenLabs: create an API key and optionally set a model ID. The default is `eleven_turbo_v2_5`. Character and subscription limits apply.

API provider routes:

```text
GET  /api/v1/ai/providers
GET  /api/v1/ai/health
POST /api/v1/ai/text/generate
POST /api/v1/ai/images/generate
POST /api/v1/ai/speech/generate
GET  /api/v1/ai/elevenlabs/voices
POST /api/v1/ai/transcription/create
```

Provider keys remain on the FastAPI backend. Never add `GEMINI_API_KEY`, `GROQ_API_KEY`, `CLOUDFLARE_API_TOKEN`, or `ELEVENLABS_API_KEY` to `VITE_*` variables or frontend source.

The Gemini speech-to-speech path is not assumed. ElevenLabs is the real TTS provider; Gemini is used for text, scripts, and prompt enhancement. AI video generation is not implemented: Video Studio remains honest FFmpeg still-image rendering and imports only existing authenticated media.

### Local AI setup (no provider API billing)

The local providers are optional and do not send prompts or media to third-party APIs:

1. Install Ollama from [ollama.com](https://ollama.com/), start its local server, then pull a model:

   ```bash
   ollama pull llama3.2:3b
   ```

   Configure `OLLAMA_BASE_URL=http://127.0.0.1:11434` and `OLLAMA_MODEL=llama3.2:3b`.

2. Install ComfyUI and a compatible image-generation checkpoint locally. In ComfyUI, build a text-to-image graph, save it in **API format**, replace the positive-prompt text value with `{{prompt}}`, and set `COMFYUI_WORKFLOW_PATH` to that JSON file. The adapter updates `EmptyLatentImage` width/height inputs when present. Configure `COMFYUI_BASE_URL=http://127.0.0.1:8188`.

3. Install local transcription support from the project root:

   ```bash
   backend/.venv/bin/pip install -r backend/requirements-local-ai.txt
   ```

   Set `FASTER_WHISPER_MODEL=small` (or `base`, `medium`, `large-v3`), and optionally choose `FASTER_WHISPER_DEVICE` / `FASTER_WHISPER_COMPUTE_TYPE`. The selected model is downloaded and cached the first time transcription runs; this needs disk space, memory, and CPU/GPU. No transcription request is sent to Groq when the local provider is selected.

The Settings page reports whether each local service and model is reachable. These tools are not bundled in the app, and installing Python dependencies alone does not install Ollama, ComfyUI, model weights, or ComfyUI checkpoints. For Docker Compose, backend service URLs default to `host.docker.internal`; the local services must be reachable from the container. Avoid exposing Ollama or ComfyUI to untrusted networks.

Further details:

- [Architecture](./docs/architecture.md)
- [Database](./docs/database.md)
- [API](./docs/api.md)
- [Development](./docs/development.md)
