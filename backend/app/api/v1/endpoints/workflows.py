import logging
import subprocess
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.api.dependencies import CurrentUser, Database
from app.integrations.images import DemoImageProvider
from app.integrations.speech import LocalEspeakProvider
from app.integrations.registry import registry
from app.integrations.ai_base import ProviderUnavailableError
from app.models import Asset, GenerationJob, Workflow, WorkflowRun
from app.schemas.workflows import WorkflowCreate, WorkflowResponse, WorkflowRunResponse
from app.storage import resolve_storage_path

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workflows", tags=["workflows"])
image_provider = DemoImageProvider()
speech_provider = LocalEspeakProvider()


def owned_workflow(workflow_id: UUID, db: Database, user_id: UUID) -> Workflow:
    workflow = db.scalar(select(Workflow).where(Workflow.id == workflow_id, Workflow.user_id == user_id))
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow


@router.get("", response_model=list[WorkflowResponse])
def list_workflows(db: Database, user: CurrentUser):
    return db.scalars(select(Workflow).where(Workflow.user_id == user.id).order_by(Workflow.updated_at.desc())).all()


@router.post("", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
def create_workflow(payload: WorkflowCreate, db: Database, user: CurrentUser):
    workflow = Workflow(
        user_id=user.id,
        name=payload.name.strip(),
        description=payload.description,
        workflow_definition=payload.workflow_definition.model_dump(),
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return workflow


@router.get("/{workflow_id}/runs", response_model=list[WorkflowRunResponse])
def list_workflow_runs(workflow_id: UUID, db: Database, user: CurrentUser):
    workflow = owned_workflow(workflow_id, db, user.id)
    return db.scalars(
        select(WorkflowRun).where(WorkflowRun.workflow_id == workflow.id).order_by(WorkflowRun.created_at.desc())
    ).all()


@router.post("/{workflow_id}/execute", response_model=WorkflowRunResponse, status_code=status.HTTP_201_CREATED)
def execute_workflow(workflow_id: UUID, db: Database, user: CurrentUser):
    workflow = owned_workflow(workflow_id, db, user.id)
    run = WorkflowRun(workflow_id=workflow.id, user_id=user.id, status="processing", result={})
    job = GenerationJob(
        user_id=user.id,
        job_type="workflow_execution",
        provider="local-orchestrator",
        input_data={"workflow_id": str(workflow.id)},
        status="processing",
        progress=5,
    )
    db.add_all([run, job])
    db.commit()
    db.refresh(run)
    db.refresh(job)

    generated_assets: list[Asset] = []
    output_paths = []
    try:
        steps = workflow.workflow_definition["steps"]
        for index, step in enumerate(steps, start=1):
            step_type = step["type"]
            values = step["input"]
            extension = ".svg" if step_type == "image_demo" else ".wav"
            relative_path = f"{user.id}/{uuid4().hex}{extension}"
            output_path = resolve_storage_path(relative_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            if step_type == "image_demo":
                content = image_provider.generate_svg(values["prompt"], values.get("aspect_ratio", "1:1"))
                mime_type = "image/svg+xml"
                file_type = "image"
                metadata = {"provider": image_provider.name, "demo": True}
                original_name = f"workflow-demo-{run.id}-{step['id']}.svg"
            elif step_type == "cloudflare_image":
                generated = registry.cloudflare.generate_image(
                    values["prompt"],
                    int(values.get("width", 1024)),
                    int(values.get("height", 1024)),
                )
                content = generated["bytes"]
                relative_path = f"{user.id}/{uuid4().hex}{'.png' if generated['mime_type'] == 'image/png' else '.jpg'}"
                output_path = resolve_storage_path(relative_path)
                mime_type = generated["mime_type"]
                file_type = "image"
                metadata = {
                    "provider": registry.cloudflare.name,
                    "model": generated["model"],
                    "mock": generated["mock"],
                    "prompt": values["prompt"],
                }
                original_name = f"workflow-image-{run.id}-{step['id']}.png"
            elif step_type == "speech_synthesis":
                content = speech_provider.generate_speech(
                    values["text"], values.get("voice", "en-us"), values.get("speed", 160)
                )
                mime_type = "audio/wav"
                file_type = "audio"
                metadata = {"provider": speech_provider.name, "engine": "eSpeak NG"}
                original_name = f"workflow-speech-{run.id}-{step['id']}.wav"
            elif step_type == "elevenlabs_speech":
                generated = registry.elevenlabs.generate_speech(
                    values["text"],
                    values.get("voice_id") or registry.elevenlabs.list_voices()[0]["voice_id"],
                )
                content = generated["bytes"]
                relative_path = f"{user.id}/{uuid4().hex}{'.mp3' if generated['mime_type'] == 'audio/mpeg' else '.wav'}"
                output_path = resolve_storage_path(relative_path)
                mime_type = generated["mime_type"]
                file_type = "audio"
                metadata = {
                    "provider": registry.elevenlabs.name,
                    "model": generated["model"],
                    "mock": generated["mock"],
                }
                original_name = f"workflow-elevenlabs-{run.id}-{step['id']}.mp3"
            elif step_type in {"gemini_text", "ollama_text"}:
                text_provider = registry.ollama if step_type == "ollama_text" else registry.gemini
                generated = text_provider.generate_text(
                    values["prompt"],
                    system_prompt=values.get("system_prompt"),
                    temperature=float(values.get("temperature", 0.7)),
                )
                content = generated["text"].encode("utf-8")
                relative_path = f"{user.id}/{uuid4().hex}.txt"
                output_path = resolve_storage_path(relative_path)
                mime_type = "text/plain"
                file_type = "text"
                metadata = {
                    "provider": text_provider.name,
                    "model": generated["model"],
                    "mock": generated["mock"],
                    "prompt": values["prompt"],
                }
                original_name = f"workflow-gemini-{run.id}-{step['id']}.txt"
            else:
                raise ValueError("Unsupported workflow step")
            output_path.write_bytes(content)
            output_paths.append(output_path)
            asset = Asset(
                user_id=user.id,
                filename=output_path.name,
                original_filename=original_name,
                file_type=file_type,
                mime_type=mime_type,
                file_size=len(content),
                storage_path=relative_path,
                asset_metadata={**metadata, "workflow_run_id": str(run.id), "step_id": step["id"]},
            )
            generated_assets.append(asset)
            job.progress = min(95, 5 + int(90 * index / len(steps)))
            db.add(asset)
            db.flush()

        run.status = "completed"
        run.result = {
            "asset_ids": [str(asset.id) for asset in generated_assets],
            "steps_completed": len(steps),
        }
        run.completed_at = datetime.now(UTC)
        job.status = "completed"
        job.progress = 100
        job.output_data = run.result
        job.completed_at = run.completed_at
        db.commit()
        db.refresh(run)
        return run
    except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        db.rollback()
        for output_path in output_paths:
            output_path.unlink(missing_ok=True)
        run.status = "failed"
        run.error_message = "A local provider could not complete the workflow."
        job.status = "failed"
        job.error_message = run.error_message
        job.completed_at = datetime.now(UTC)
        db.commit()
        logger.warning("Workflow %s failed: %s", run.id, type(error).__name__)
        raise HTTPException(status_code=503, detail=run.error_message) from None
    except ProviderUnavailableError as error:
        db.rollback()
        for output_path in output_paths:
            output_path.unlink(missing_ok=True)
        run.status = "failed"
        run.error_message = str(error)
        job.status = "failed"
        job.error_message = run.error_message
        job.completed_at = datetime.now(UTC)
        db.commit()
        raise HTTPException(status_code=error.status_code, detail=str(error)) from None
    except (KeyError, ValueError, RuntimeError) as error:
        db.rollback()
        for output_path in output_paths:
            output_path.unlink(missing_ok=True)
        run.status = "failed"
        run.error_message = "Workflow execution failed."
        job.status = "failed"
        job.error_message = run.error_message
        job.completed_at = datetime.now(UTC)
        db.commit()
        logger.warning("Workflow %s failed: %s", run.id, type(error).__name__)
        raise HTTPException(status_code=422, detail=run.error_message) from None


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workflow(workflow_id: UUID, db: Database, user: CurrentUser):
    workflow = owned_workflow(workflow_id, db, user.id)
    db.delete(workflow)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
