"""
API Key utilities for RSS Aggregator
Supports both Cloud Secrets Manager (for cloud deployment) and local files (for development)
"""

import os
from pathlib import Path


def load_openai_api_key():
    """Load OpenAI API key from Cloud Secrets Manager, environment variable, or local file.
    
    Priority:
    1. Cloud Secrets Manager (if OPENAI_API_KEY_SECRET_NAME is set)
    2. Environment variable (OPENAI_API_KEY)
    3. Local file (API_secret/openai/phikitch.txt)
    
    Returns:
        str: API key
    
    Raises:
        RuntimeError: If API key cannot be found
    """
    # Try Cloud Secrets Manager first (for cloud deployment)
    secret_name = os.getenv("OPENAI_API_KEY_SECRET_NAME")
    if secret_name:
        try:
            from google.cloud import secretmanager
            project_id = os.getenv("GOOGLE_CLOUD_PROJECT") or os.getenv("GCP_PROJECT")
            if not project_id:
                # Try to get from gcloud config
                import subprocess
                try:
                    project_id = subprocess.check_output(
                        ["gcloud", "config", "get-value", "project"],
                        stderr=subprocess.DEVNULL
                    ).decode().strip()
                except:
                    pass
            
            if project_id:
                client = secretmanager.SecretManagerServiceClient()
                name = f"projects/{project_id}/secrets/{secret_name}/versions/latest"
                response = client.access_secret_version(request={"name": name})
                api_key = response.payload.data.decode("UTF-8").strip()
                if api_key:
                    print(f"✅ Loaded OpenAI API key from Cloud Secrets Manager: {secret_name}")
                    return api_key
        except ImportError:
            print("⚠️  google-cloud-secret-manager not available. Skipping Secrets Manager.")
        except Exception as e:
            print(f"⚠️  Could not load from Secrets Manager: {e}. Trying fallback methods...")
    
    # Fallback to environment variable
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        print("✅ Loaded OpenAI API key from environment variable")
        return api_key.strip()
    
    # Fallback to local file (for local development)
    try:
        key_file = Path("API_secret/openai/phikitch.txt")
        if key_file.exists():
            with open(key_file, 'r') as f:
                api_key = f.read().strip()
                if api_key:
                    print("✅ Loaded OpenAI API key from local file")
                    return api_key
    except Exception as e:
        print(f"⚠️  Could not load from local file: {e}")
    
    # If we get here, no API key was found
    raise RuntimeError(
        "OpenAI API key not found. Please set one of:\n"
        "  1. OPENAI_API_KEY_SECRET_NAME (for Cloud Secrets Manager)\n"
        "  2. OPENAI_API_KEY (environment variable)\n"
        "  3. API_secret/openai/phikitch.txt (local file)"
    )


def load_gmail_credentials():
    """Load Gmail credentials from Cloud Secrets Manager or local file.
    
    Returns:
        str: Path to credentials file or credentials JSON string
    
    Raises:
        RuntimeError: If credentials cannot be found
    """
    # Try Cloud Secrets Manager first
    secret_name = os.getenv("GMAIL_CREDENTIALS_SECRET_NAME")
    if secret_name:
        try:
            from google.cloud import secretmanager
            project_id = os.getenv("GOOGLE_CLOUD_PROJECT") or os.getenv("GCP_PROJECT")
            if not project_id:
                import subprocess
                try:
                    project_id = subprocess.check_output(
                        ["gcloud", "config", "get-value", "project"],
                        stderr=subprocess.DEVNULL
                    ).decode().strip()
                except:
                    pass
            
            if project_id:
                client = secretmanager.SecretManagerServiceClient()
                name = f"projects/{project_id}/secrets/{secret_name}/versions/latest"
                response = client.access_secret_version(request={"name": name})
                credentials = response.payload.data.decode("UTF-8")
                # For cloud deployment, we might need to write to a temp file
                # or use the JSON string directly depending on the library
                return credentials
        except Exception as e:
            print(f"⚠️  Could not load Gmail credentials from Secrets Manager: {e}")
    
    # Fallback to local file
    credentials_file = Path("credentials.json")  # Adjust path as needed
    if credentials_file.exists():
        return str(credentials_file)
    
    raise RuntimeError(
        "Gmail credentials not found. Please set:\n"
        "  1. GMAIL_CREDENTIALS_SECRET_NAME (for Cloud Secrets Manager)\n"
        "  2. credentials.json (local file)"
    )





