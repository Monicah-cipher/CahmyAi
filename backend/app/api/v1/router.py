from fastapi import APIRouter

from app.api.v1.endpoints import ai, assets, auth, editor, health, images, jobs, projects, video, voice, workflows

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(projects.router)
api_router.include_router(assets.router)
api_router.include_router(jobs.router)
api_router.include_router(images.router)
api_router.include_router(voice.router)
api_router.include_router(video.router)
api_router.include_router(editor.router)
api_router.include_router(workflows.router)
api_router.include_router(ai.router)
