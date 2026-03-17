"""
Pydantic request/response models for the RSS Aggregator API.
"""

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel

from backend.pipeline.orchestrator import JobStatus, StepStatus


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------


class PipelineRunRequest(BaseModel):
    """Parameters for starting a pipeline run."""

    date_range: str = "last-week"
    """One of: last-week | week | month | quarter | year | custom"""

    start_date: Optional[str] = None
    """YYYY-MM-DD — required when date_range == 'custom'."""

    end_date: Optional[str] = None
    """YYYY-MM-DD — required when date_range == 'custom'."""

    send_email: bool = False
    """Whether to email the finished report."""

    custom_email: Optional[str] = None
    """Override the default recipient list when send_email is True."""


class PipelineRunResponse(BaseModel):
    job_id: str
    message: str


class StepResponse(BaseModel):
    number: int
    name: str
    description: str
    status: StepStatus


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    current_step: int
    total_steps: int
    steps: List[StepResponse]
    created_at: datetime
    completed_at: Optional[datetime]
    error: Optional[str]


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------


class ReportFile(BaseModel):
    filename: str
    size_bytes: int
    created_at: str
    source: str
    """'local' or 'gcs'"""
