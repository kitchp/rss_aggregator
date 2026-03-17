"""
Reports router — list and download generated Excel reports.
Checks GCS first (if GCS_BUCKET is set) then falls back to the local filesystem.
"""

import os
import tempfile
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from backend.models import ReportFile

router = APIRouter()

# The project root is three levels above this file:
#   backend/routers/reports.py → backend/routers → backend → project root
PROJECT_ROOT = Path(__file__).parent.parent.parent


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _list_local_reports() -> List[ReportFile]:
    """Return metadata for every Excel report in the local excel_reports/ directory."""
    excel_dir = PROJECT_ROOT / "excel_reports"
    if not excel_dir.exists():
        return []

    reports: List[ReportFile] = []
    for path in excel_dir.glob("brand_mentions_report_*.xlsx"):
        if path.name.startswith("~$"):
            continue  # skip Office lock files
        stat = path.stat()
        reports.append(
            ReportFile(
                filename=path.name,
                size_bytes=stat.st_size,
                created_at=str(stat.st_mtime),
                source="local",
            )
        )
    return reports


def _list_gcs_reports(gcs_bucket: str) -> List[ReportFile]:
    """Return metadata for Excel reports stored in Google Cloud Storage."""
    try:
        from google.cloud import storage as gcs  # type: ignore

        client = gcs.Client()
        bucket = client.bucket(gcs_bucket)
        blobs = list(bucket.list_blobs(prefix="excel_reports/brand_mentions_report_"))
        reports: List[ReportFile] = []
        for blob in blobs:
            if not blob.name.endswith(".xlsx"):
                continue
            reports.append(
                ReportFile(
                    filename=os.path.basename(blob.name),
                    size_bytes=blob.size or 0,
                    created_at=blob.time_created.isoformat() if blob.time_created else "",
                    source="gcs",
                )
            )
        return reports
    except Exception as exc:
        print(f"[reports] Could not list GCS reports: {exc}")
        return []


def _all_reports() -> List[ReportFile]:
    gcs_bucket = os.getenv("GCS_BUCKET", "")
    if gcs_bucket:
        reports = _list_gcs_reports(gcs_bucket)
        if reports:
            return reports
    return _list_local_reports()


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("/latest", response_model=Optional[ReportFile], summary="Get latest report metadata")
async def get_latest_report() -> Optional[ReportFile]:
    """
    Return metadata for the most recently generated Excel report,
    or ``null`` if none exist yet.
    """
    reports = _all_reports()
    if not reports:
        return None
    reports.sort(key=lambda r: r.created_at, reverse=True)
    return reports[0]


@router.get("/list", response_model=List[ReportFile], summary="List all reports")
async def list_reports() -> List[ReportFile]:
    """Return all available Excel reports, newest first."""
    reports = _all_reports()
    reports.sort(key=lambda r: r.created_at, reverse=True)
    return reports


@router.get("/download/{filename}", summary="Download a report")
async def download_report(filename: str) -> FileResponse:
    """
    Download an Excel report by filename.

    Path-traversal characters are rejected.  GCS is checked first when
    ``GCS_BUCKET`` is set; otherwise the local ``excel_reports/`` directory
    is used.
    """
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    gcs_bucket = os.getenv("GCS_BUCKET", "")
    if gcs_bucket:
        try:
            from google.cloud import storage as gcs  # type: ignore

            client = gcs.Client()
            bucket = client.bucket(gcs_bucket)
            blob = bucket.blob(f"excel_reports/{filename}")

            tmp = tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False)
            blob.download_to_filename(tmp.name)
            tmp.close()

            return FileResponse(
                path=tmp.name,
                filename=filename,
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        except Exception as exc:
            print(f"[reports] GCS download failed, trying local: {exc}")

    local_path = PROJECT_ROOT / "excel_reports" / filename
    if not local_path.exists():
        raise HTTPException(status_code=404, detail=f"Report '{filename}' not found.")

    return FileResponse(
        path=str(local_path),
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
