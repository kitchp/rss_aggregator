"""
Google Cloud Storage utilities for RSS Aggregator
Supports both local filesystem and GCS for cloud deployment
"""

import os
import json
from pathlib import Path

# Try to import Google Cloud Storage (optional - only needed for Cloud Run)
try:
    from google.cloud import storage
    GCS_AVAILABLE = True
except ImportError:
    GCS_AVAILABLE = False


def _is_gcs_path(path: str) -> bool:
    """Check if path is a GCS path (gs://bucket/path)."""
    return path.startswith("gs://")


def _parse_gcs_path(gcs_path: str) -> tuple:
    """Parse GCS path into bucket and blob name."""
    # Remove gs:// prefix
    path = gcs_path[5:]  # Remove "gs://"
    parts = path.split("/", 1)
    bucket_name = parts[0]
    blob_name = parts[1] if len(parts) > 1 else ""
    return bucket_name, blob_name


def _load_json_from_gcs(bucket_name: str, blob_name: str) -> dict:
    """Load JSON from Google Cloud Storage."""
    if not GCS_AVAILABLE:
        print(f"Warning: google-cloud-storage not available. Cannot load from GCS.")
        return {}
    
    try:
        # In Cloud Run, storage.Client() automatically uses the service account credentials
        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        
        try:
            print(f"Attempting to download from GCS: gs://{bucket_name}/{blob_name}")
            content = blob.download_as_text(encoding='utf-8')
            data = json.loads(content)
            print(f"Successfully loaded JSON from GCS")
            return data
        except Exception as download_error:
            error_msg = str(download_error)
            error_type = type(download_error).__name__
            
            print(f"GCS download error: {error_type}: {error_msg}")
            
            # If blob doesn't exist, return empty dict (this is normal for first run)
            if "404" in error_msg or "No such object" in error_msg or "does not exist" in error_msg.lower() or "NotFound" in error_type:
                print(f"Info: GCS blob '{blob_name}' does not exist yet. Returning empty data.")
                return {}
            
            # For permission errors, provide helpful message
            if "403" in error_msg or "permission" in error_msg.lower() or "Forbidden" in error_type or "AccessDenied" in error_type:
                raise RuntimeError(
                    f"Permission denied accessing GCS bucket '{bucket_name}'. "
                    f"Service account needs 'roles/storage.objectAdmin' role on the bucket. "
                    f"Error type: {error_type}, Message: {download_error}"
                )
            
            # For bucket not found errors
            if "404" in error_msg and "bucket" in error_msg.lower() or "NotFound" in error_type and "bucket" in error_msg.lower():
                raise RuntimeError(
                    f"GCS bucket '{bucket_name}' not found. Please create it first. "
                    f"Error: {download_error}"
                )
            
            # For other errors, re-raise with context
            raise RuntimeError(f"Error downloading from GCS {bucket_name}/{blob_name}: {error_type}: {download_error}")
    except RuntimeError:
        # Re-raise RuntimeErrors (these are our custom error messages)
        raise
    except Exception as e:
        error_msg = str(e)
        print(f"Unexpected GCS error: {type(e).__name__}: {error_msg}")
        if "403" in error_msg or "permission" in error_msg.lower():
            raise RuntimeError(
                f"Permission denied accessing GCS bucket '{bucket_name}'. "
                f"Please ensure the Cloud Run service account has 'roles/storage.objectAdmin' and 'roles/storage.legacyBucketReader' roles. "
                f"Error: {e}"
            )
        elif "404" in error_msg or "not found" in error_msg.lower():
            print(f"Info: GCS blob '{blob_name}' does not exist yet. Returning empty data.")
            return {}
        else:
            raise RuntimeError(f"Could not load from GCS {bucket_name}/{blob_name}: {e}")


def _save_json_to_gcs(bucket_name: str, blob_name: str, data: dict):
    """Save JSON to Google Cloud Storage."""
    if not GCS_AVAILABLE:
        raise RuntimeError("google-cloud-storage not installed. Install with: pip install google-cloud-storage")
    
    try:
        client = storage.Client()
        bucket = client.bucket(bucket_name)
        
        # Try to check if bucket exists, but don't fail if we can't check (permission issue)
        try:
            if not bucket.exists():
                raise RuntimeError(f"GCS bucket '{bucket_name}' does not exist. Please create it first or check the bucket name.")
        except Exception as check_error:
            # If we can't check bucket existence due to permissions, try to proceed anyway
            error_msg = str(check_error)
            if "403" in error_msg or "permission" in error_msg.lower() or "storage.buckets.get" in error_msg:
                # Permission issue checking bucket, but we might still be able to write
                pass
            else:
                raise
        
        blob = bucket.blob(blob_name)
        content = json.dumps(data, indent=2, ensure_ascii=False)
        blob.upload_from_string(content, content_type='application/json')
        print(f"Successfully saved JSON to GCS: gs://{bucket_name}/{blob_name}")
    except RuntimeError:
        # Re-raise RuntimeErrors (like bucket doesn't exist)
        raise
    except Exception as e:
        error_msg = str(e)
        if "403" in error_msg or "permission" in error_msg.lower():
            raise RuntimeError(
                f"Permission denied accessing GCS bucket '{bucket_name}'. "
                f"Please ensure the Cloud Run service account has 'roles/storage.objectAdmin' and 'roles/storage.legacyBucketReader' roles on the bucket. "
                f"Error: {e}"
            )
        elif "404" in error_msg or "not found" in error_msg.lower():
            raise RuntimeError(
                f"GCS bucket '{bucket_name}' not found. Please create it first. "
                f"Error: {e}"
            )
        else:
            raise RuntimeError(f"Could not save to GCS {bucket_name}/{blob_name}: {e}")


def load_json(file_path: str) -> dict:
    """Load JSON file from local filesystem or GCS.
    
    Args:
        file_path: Local file path or GCS path (gs://bucket/path)
    
    Returns:
        dict: Parsed JSON data, or empty dict if file doesn't exist
    """
    if _is_gcs_path(file_path):
        bucket_name, blob_name = _parse_gcs_path(file_path)
        return _load_json_from_gcs(bucket_name, blob_name)
    
    # Local filesystem
    path = Path(file_path)
    if not path.exists():
        print(f"File does not exist: {file_path}. Returning empty dict.")
        return {}
    
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(data: dict, file_path: str):
    """Save JSON data to local filesystem or GCS.
    
    Args:
        data: Dictionary to save as JSON
        file_path: Local file path or GCS path (gs://bucket/path)
    """
    if _is_gcs_path(file_path):
        bucket_name, blob_name = _parse_gcs_path(file_path)
        _save_json_to_gcs(bucket_name, blob_name, data)
        return
    
    # Local filesystem
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def get_base_path(directory: str) -> str:
    """Get the base path for a directory (local or GCS).
    
    Args:
        directory: Directory name (e.g., 'summaries', 'emails', 'filtered_emails')
    
    Returns:
        str: Base path (local 'directory/' or GCS 'gs://bucket/directory/')
    """
    gcs_bucket = os.getenv("GCS_BUCKET", "")
    if gcs_bucket:
        return f"gs://{gcs_bucket}/{directory}"
    return directory


def get_file_path(directory: str, filename: str) -> str:
    """Get full path for a file in a directory.
    
    Args:
        directory: Directory name (e.g., 'summaries', 'emails', 'filtered_emails')
        filename: Name of the file (e.g., 'final_summary.json')
    
    Returns:
        str: Full path (local or GCS)
    """
    base_path = get_base_path(directory)
    if base_path.startswith("gs://"):
        return f"{base_path}/{filename}"
    return f"{base_path}/{filename}"


def get_summaries_base_path() -> str:
    """Get the base path for summaries directory (local or GCS).
    
    Returns:
        str: Base path (local 'summaries/' or GCS 'gs://bucket/summaries/')
    """
    return get_base_path("summaries")


def get_summaries_file_path(filename: str) -> str:
    """Get full path for a file in summaries directory.
    
    Args:
        filename: Name of the file (e.g., 'final_summary.json')
    
    Returns:
        str: Full path (local or GCS)
    """
    return get_file_path("summaries", filename)


def get_emails_base_path() -> str:
    """Get the base path for emails directory (local or GCS).
    
    Returns:
        str: Base path (local 'emails/' or GCS 'gs://bucket/emails/')
    """
    return get_base_path("emails")


def get_emails_file_path(filename: str) -> str:
    """Get full path for a file in emails directory.
    
    Args:
        filename: Name of the file (e.g., 'complete_emails.json')
    
    Returns:
        str: Full path (local or GCS)
    """
    return get_file_path("emails", filename)


def get_filtered_emails_base_path() -> str:
    """Get the base path for filtered_emails directory (local or GCS).
    
    Returns:
        str: Base path (local 'filtered_emails/' or GCS 'gs://bucket/filtered_emails/')
    """
    return get_base_path("filtered_emails")


def get_filtered_emails_file_path(filename: str) -> str:
    """Get full path for a file in filtered_emails directory.
    
    Args:
        filename: Name of the file (e.g., 'filtered_emails.json')
    
    Returns:
        str: Full path (local or GCS)
    """
    return get_file_path("filtered_emails", filename)

