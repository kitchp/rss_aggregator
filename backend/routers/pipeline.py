"""
Pipeline router — start jobs, poll status, stream logs over WebSocket.
"""

import asyncio

from fastapi import APIRouter, BackgroundTasks, HTTPException, WebSocket, WebSocketDisconnect

from backend.models import (
    JobStatusResponse,
    PipelineRunRequest,
    PipelineRunResponse,
    StepResponse,
)
from backend.pipeline.orchestrator import JobStatus, create_job, get_job, run_pipeline

router = APIRouter()


@router.post("/run", response_model=PipelineRunResponse, summary="Start a pipeline job")
async def start_pipeline(
    request: PipelineRunRequest,
    background_tasks: BackgroundTasks,
) -> PipelineRunResponse:
    """
    Validate the request, create a job record, and kick off the pipeline
    in the background.  Returns immediately with a ``job_id`` that can be
    used to poll status or subscribe to the log stream.
    """
    config = request.model_dump()
    job = create_job(config)
    background_tasks.add_task(run_pipeline, job)
    return PipelineRunResponse(
        job_id=job.job_id,
        message="Pipeline job created and queued.",
    )


@router.get(
    "/status/{job_id}",
    response_model=JobStatusResponse,
    summary="Get job status",
)
async def get_pipeline_status(job_id: str) -> JobStatusResponse:
    """Return the current status, step list, and any error message for a job."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    return JobStatusResponse(
        job_id=job.job_id,
        status=job.status,
        current_step=job.current_step,
        total_steps=job.total_steps,
        steps=[
            StepResponse(
                number=s.number,
                name=s.name,
                description=s.description,
                status=s.status,
            )
            for s in job.steps
        ],
        created_at=job.created_at,
        completed_at=job.completed_at,
        error=job.error,
    )


@router.websocket("/logs/{job_id}")
async def pipeline_logs(websocket: WebSocket, job_id: str) -> None:
    """
    WebSocket endpoint that streams pipeline log lines in real time.

    - If the job has already produced output, those lines are replayed first.
    - If the job is still running, the client receives new lines as they arrive.
    - When the job finishes (or the client disconnects), the socket closes cleanly.
    """
    await websocket.accept()

    job = get_job(job_id)
    if not job:
        await websocket.send_text(f"[error] Job '{job_id}' not found.")
        await websocket.close(code=1008)
        return

    # --- replay existing logs for late-connecting clients ---
    for line in list(job.logs):
        try:
            await websocket.send_text(line)
        except WebSocketDisconnect:
            return

    # If already finished, nothing more to stream
    if job.status in (JobStatus.COMPLETED, JobStatus.FAILED):
        await websocket.close()
        return

    # --- subscribe to live updates ---
    queue: asyncio.Queue = asyncio.Queue()
    job.log_queues.append(queue)

    try:
        while True:
            try:
                message = await asyncio.wait_for(queue.get(), timeout=30.0)
            except asyncio.TimeoutError:
                # Send an empty keepalive so the browser doesn't close the socket
                try:
                    await websocket.send_text("")
                except WebSocketDisconnect:
                    break
                continue

            if message is None:
                # Sentinel — pipeline has finished
                break

            try:
                await websocket.send_text(message)
            except WebSocketDisconnect:
                break

    except WebSocketDisconnect:
        pass
    finally:
        try:
            job.log_queues.remove(queue)
        except ValueError:
            pass
        try:
            await websocket.close()
        except Exception:
            pass
