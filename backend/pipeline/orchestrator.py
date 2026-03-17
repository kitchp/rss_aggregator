"""
Pipeline orchestrator — manages job lifecycle and streams logs to WebSocket subscribers.
Each step is executed as a subprocess from the project root so that all relative file
paths used by the existing pipeline scripts continue to resolve correctly.
"""

import asyncio
import logging
import os
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# Project root is two levels above this file:
#   backend/pipeline/orchestrator.py  →  backend/  →  project root
PROJECT_ROOT = str(Path(__file__).parent.parent.parent)


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class StepInfo:
    number: int
    name: str
    script: str
    description: str = ""
    env_vars: Dict[str, str] = field(default_factory=dict)
    status: StepStatus = StepStatus.PENDING


@dataclass
class PipelineJob:
    job_id: str
    config: dict
    status: JobStatus = JobStatus.PENDING
    current_step: int = 0
    total_steps: int = 0
    steps: List[StepInfo] = field(default_factory=list)
    logs: List[str] = field(default_factory=list)
    # Each subscriber gets its own asyncio.Queue so it can drain at its own pace
    log_queues: List[asyncio.Queue] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# In-process job store (replace with Redis / database for multi-worker setups)
# ---------------------------------------------------------------------------

_jobs: Dict[str, PipelineJob] = {}


def get_job(job_id: str) -> Optional[PipelineJob]:
    return _jobs.get(job_id)


def list_jobs() -> List[PipelineJob]:
    return list(_jobs.values())


def create_job(config: dict) -> PipelineJob:
    job_id = str(uuid.uuid4())
    job = PipelineJob(job_id=job_id, config=config)
    _jobs[job_id] = job
    return job


# ---------------------------------------------------------------------------
# Log broadcasting
# ---------------------------------------------------------------------------


async def _broadcast(job: PipelineJob, message: str) -> None:
    """Append *message* to the job log buffer and push it to all live subscribers."""
    job.logs.append(message)
    dead: List[asyncio.Queue] = []
    for q in job.log_queues:
        try:
            await q.put(message)
        except Exception:
            dead.append(q)
    for q in dead:
        try:
            job.log_queues.remove(q)
        except ValueError:
            pass


# ---------------------------------------------------------------------------
# Step configuration
# ---------------------------------------------------------------------------


def _build_steps(config: dict) -> List[StepInfo]:
    """Return the ordered list of pipeline steps based on job configuration."""
    date_range: str = config.get("date_range", "last-week")
    start_date: Optional[str] = config.get("start_date")
    end_date: Optional[str] = config.get("end_date")
    send_email: bool = config.get("send_email", False)
    custom_email: str = config.get("custom_email", "") or ""

    if start_date and end_date:
        date_env = {
            "DATE_RANGE": "custom",
            "CUSTOM_START_DATE": start_date,
            "CUSTOM_END_DATE": end_date,
        }
    else:
        date_env = {"DATE_RANGE": date_range}

    steps: List[StepInfo] = [
        StepInfo(
            number=1,
            name="Retrieving emails",
            script="a_new_email_connection.py",
            description="Fetch emails from Gmail for the selected date range",
            env_vars=dict(date_env),
        ),
        StepInfo(
            number=2,
            name="Processing raw emails",
            script="b_new_process_emails.py",
            description="Clean HTML, detect language, translate non-English content, identify sponsors",
        ),
        StepInfo(
            number=3,
            name="Exporting data",
            script="c_export_data.py",
            description="Filter emails by date range and export to JSON for downstream steps",
            env_vars=dict(date_env),
        ),
        StepInfo(
            number=4,
            name="Building brand summaries",
            script="d_brand_summary_builder.py",
            description="Identify priority and non-priority brand mentions across all emails (parallel)",
        ),
        StepInfo(
            number=5,
            name="Refining brand summaries",
            script="e_summary_refinement.py",
            description="Filter and enrich brand summaries with contextual overviews",
        ),
        StepInfo(
            number=6,
            name="Consolidating summaries",
            script="f_summary_consolidation.py",
            description="Generate AI editorial summaries for each brand-email pair",
        ),
        StepInfo(
            number=7,
            name="Creating final summary",
            script="g_final_summary.py",
            description="Produce a cross-newsletter final summary for every brand",
        ),
        StepInfo(
            number=8,
            name="Preparing output data",
            script="h_pdf_data_prep.py",
            description="Structure data into report-ready format",
        ),
        StepInfo(
            number=9,
            name="Generating Excel report",
            script="j_excel_gen.py",
            description="Build the formatted multi-sheet Excel workbook",
        ),
    ]

    if send_email:
        email_env: Dict[str, str] = {}
        if custom_email:
            email_env["RECIPIENT_EMAIL"] = custom_email
        steps.append(
            StepInfo(
                number=10,
                name="Sending email",
                script="k_send_email.py",
                description="Attach the Excel report and send via Gmail API",
                env_vars=email_env,
            )
        )

    return steps


# ---------------------------------------------------------------------------
# Pipeline runner
# ---------------------------------------------------------------------------


async def run_pipeline(job: PipelineJob) -> None:
    """
    Execute the full pipeline for *job*, streaming stdout/stderr to all
    WebSocket subscribers in real time.

    Each script is launched as a child process with ``cwd=PROJECT_ROOT`` so
    that relative paths (emails/, summaries/, etc.) resolve correctly.
    """
    job.status = JobStatus.RUNNING
    job.steps = _build_steps(job.config)
    job.total_steps = len(job.steps)

    python = sys.executable

    await _broadcast(job, f"Pipeline started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    await _broadcast(job, f"Running {job.total_steps} steps\n")

    for i, step in enumerate(job.steps):
        job.current_step = i + 1
        step.status = StepStatus.RUNNING

        await _broadcast(job, f"\n{'=' * 60}")
        await _broadcast(job, f"Step {i + 1}/{job.total_steps}: {step.name}")
        await _broadcast(job, f"Description: {step.description}")
        await _broadcast(job, f"{'=' * 60}")

        env = os.environ.copy()
        env.update(step.env_vars)

        try:
            process = await asyncio.create_subprocess_exec(
                python,
                step.script,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=PROJECT_ROOT,
                env=env,
            )

            assert process.stdout is not None
            async for raw_line in process.stdout:
                line = raw_line.decode("utf-8", errors="replace").rstrip()
                await _broadcast(job, line)

            await process.wait()

            if process.returncode == 0:
                step.status = StepStatus.COMPLETED
                await _broadcast(job, f"\n✅ Step {i + 1} completed: {step.name}")
            else:
                step.status = StepStatus.FAILED
                msg = (
                    f"\n❌ Step {i + 1} failed (exit code {process.returncode}): {step.name}"
                )
                await _broadcast(job, msg)
                job.status = JobStatus.FAILED
                job.error = msg
                break

        except Exception as exc:
            step.status = StepStatus.FAILED
            msg = f"\n❌ Error running step {i + 1} ({step.name}): {exc}"
            await _broadcast(job, msg)
            logger.exception("Unhandled exception in pipeline step %d", i + 1)
            job.status = JobStatus.FAILED
            job.error = msg
            break

    if job.status != JobStatus.FAILED:
        job.status = JobStatus.COMPLETED
        await _broadcast(job, "\n🎉 Pipeline completed successfully!")

    job.completed_at = datetime.now()
    await _broadcast(
        job,
        f"Finished at {job.completed_at.strftime('%Y-%m-%d %H:%M:%S')}",
    )

    # Signal every subscriber that the stream is over
    for q in list(job.log_queues):
        try:
            await q.put(None)  # sentinel value
        except Exception:
            pass
