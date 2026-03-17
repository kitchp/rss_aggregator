#!/usr/bin/env python3
"""
Centralized Gmail Authentication Module
Handles token refresh automatically and provides a consistent interface for all scripts
Supports both local development and cloud deployment
"""

import os
import json
import tempfile
from datetime import datetime, timezone
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.auth.transport.requests import Request

# Gmail API scopes - includes both read and send permissions
SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send'
]

# Use environment variable for client secret file path, fallback to relative path
CLIENT_SECRET_FILE = os.environ.get(
    'GMAIL_CLIENT_SECRET_FILE', 
    'API_secret/gmailrss/client_secret_491533829194-q76hgjiu9vf1jfbs9v5j0qt7614stf9f.apps.googleusercontent.com.json'
)
TOKEN_FILE = 'token.json'

class GmailAuth:
    """Centralized Gmail authentication handler with automatic token refresh."""
    
    def __init__(self):
        self.creds = None
        self.service = None
        self._temp_token_file = None
        self._temp_client_secret_file = None
        self._load_credentials()
    
    def _load_client_secrets(self):
        """Load client secrets from Cloud Secrets Manager, environment variable, or file.
        
        Returns:
            str: Path to client secrets file (may be temporary file)
        """
        # Try Cloud Secrets Manager first
        secret_name = os.getenv("GMAIL_CLIENT_SECRET_SECRET_NAME")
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
                    client_secrets_json = response.payload.data.decode("UTF-8")
                    
                    # Write to temporary file
                    temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
                    temp_file.write(client_secrets_json)
                    temp_file.close()
                    self._temp_client_secret_file = temp_file.name
                    print(f"✅ Loaded client secrets from Cloud Secrets Manager: {secret_name}")
                    return temp_file.name
            except ImportError:
                print("⚠️  google-cloud-secret-manager not available. Skipping Secrets Manager.")
            except Exception as e:
                print(f"⚠️  Could not load client secrets from Secrets Manager: {e}")
        
        # Try environment variable (JSON string)
        client_secrets_json = os.getenv("GMAIL_CLIENT_SECRET_JSON")
        if client_secrets_json:
            try:
                # Validate JSON
                json.loads(client_secrets_json)
                # Write to temporary file
                temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
                temp_file.write(client_secrets_json)
                temp_file.close()
                self._temp_client_secret_file = temp_file.name
                print("✅ Loaded client secrets from environment variable")
                return temp_file.name
            except json.JSONDecodeError as e:
                print(f"⚠️  Invalid JSON in GMAIL_CLIENT_SECRET_JSON: {e}")
            except Exception as e:
                print(f"⚠️  Error processing client secrets from environment: {e}")
        
        # Fallback to file path
        if os.path.exists(CLIENT_SECRET_FILE):
            print(f"✅ Using client secrets file: {CLIENT_SECRET_FILE}")
            return CLIENT_SECRET_FILE
        
        return None
    
    def _load_credentials(self):
        """Load credentials from Cloud Secrets Manager, environment variable, or token file."""
        # Try Cloud Secrets Manager first
        secret_name = os.getenv("GMAIL_TOKEN_SECRET_NAME")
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
                    token_json = response.payload.data.decode("UTF-8")
                    
                    # Load credentials from JSON string
                    token_data = json.loads(token_json)
                    self.creds = Credentials.from_authorized_user_info(token_data, SCOPES)
                    print(f"✅ Loaded credentials from Cloud Secrets Manager: {secret_name}")
                    return
            except ImportError:
                print("⚠️  google-cloud-secret-manager not available. Skipping Secrets Manager.")
            except Exception as e:
                print(f"⚠️  Could not load token from Secrets Manager: {e}")
        
        # Try environment variable (JSON string)
        token_json = os.getenv("GMAIL_TOKEN_JSON")
        if token_json:
            try:
                token_data = json.loads(token_json)
                self.creds = Credentials.from_authorized_user_info(token_data, SCOPES)
                print("✅ Loaded credentials from environment variable")
                return
            except json.JSONDecodeError as e:
                print(f"⚠️  Invalid JSON in GMAIL_TOKEN_JSON: {e}")
            except Exception as e:
                print(f"⚠️  Error loading credentials from environment: {e}")
        
        # Fallback to token file
        if os.path.exists(TOKEN_FILE):
            try:
                self.creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
                print(f"📁 Loaded existing credentials from {TOKEN_FILE}")
            except Exception as e:
                print(f"⚠️  Error loading credentials: {e}")
                self.creds = None
        else:
            print(f"📁 No token file found at {TOKEN_FILE}")
    
    def _is_token_valid(self):
        """Check if the current token is valid and not expired."""
        if not self.creds:
            return False
        
        # Check if token is expired
        if self.creds.expired:
            print("🕐 Token is expired")
            return False
        
        # Check if we have a refresh token
        if not self.creds.refresh_token:
            print("⚠️  No refresh token available")
            return False
        
        # Check if token expires within the next 5 minutes (buffer)
        if self.creds.expiry:
            now = datetime.now(timezone.utc)
            # Ensure expiry is timezone-aware
            expiry = self.creds.expiry
            if expiry.tzinfo is None:
                # If expiry is naive, assume it's UTC
                expiry = expiry.replace(tzinfo=timezone.utc)
            time_until_expiry = expiry - now
            if time_until_expiry.total_seconds() < 300:  # 5 minutes
                print("🕐 Token expires soon, refreshing...")
                return False
        
        return True
    
    def _refresh_token(self):
        """Refresh the access token using the refresh token."""
        if not self.creds or not self.creds.refresh_token:
            print("❌ No refresh token available, need to re-authenticate")
            return False
        
        try:
            print("🔄 Refreshing access token...")
            self.creds.refresh(Request())
            self._save_credentials()
            print("✅ Token refreshed successfully")
            return True
        except Exception as e:
            print(f"❌ Error refreshing token: {e}")
            return False
    
    def _authenticate_new(self):
        """Perform new OAuth2 authentication flow."""
        # Check if we're in a cloud environment (no interactive terminal)
        if not os.isatty(0) or os.getenv("CLOUD_RUN_SERVICE") or os.getenv("GAE_ENV"):
            print("❌ Cannot perform interactive OAuth flow in cloud environment")
            print("💡 Please provide credentials via one of:")
            print("   1. GMAIL_TOKEN_SECRET_NAME (Cloud Secrets Manager)")
            print("   2. GMAIL_TOKEN_JSON (environment variable)")
            print("   3. token.json file (for local development)")
            return False
        
        try:
            print("🔐 Starting new authentication flow...")
            client_secret_file = self._load_client_secrets()
            if not client_secret_file:
                print("❌ No client secrets found. Please set:")
                print("   1. GMAIL_CLIENT_SECRET_SECRET_NAME (Cloud Secrets Manager)")
                print("   2. GMAIL_CLIENT_SECRET_JSON (environment variable)")
                print(f"   3. {CLIENT_SECRET_FILE} (local file)")
                return False
            
            flow = InstalledAppFlow.from_client_secrets_file(client_secret_file, SCOPES)
            self.creds = flow.run_local_server(port=0)
            self._save_credentials()
            print("✅ New authentication completed successfully")
            return True
        except FileNotFoundError as e:
            print(f"❌ Error during authentication: {e}")
            print("💡 Client secrets file not found. Please check GMAIL_CLIENT_SECRET_FILE or set GMAIL_CLIENT_SECRET_SECRET_NAME")
            return False
        except Exception as e:
            print(f"❌ Error during authentication: {e}")
            return False
    
    def _save_credentials(self):
        """Save credentials to token file (only in local development)."""
        # Only save to file in local development, not in cloud
        if os.getenv("CLOUD_RUN_SERVICE") or os.getenv("GAE_ENV"):
            print("⚠️  Running in cloud environment - credentials not saved to file")
            print("💡 Update GMAIL_TOKEN_SECRET_NAME or GMAIL_TOKEN_JSON with new token")
            return
        
        try:
            with open(TOKEN_FILE, 'w') as token:
                token.write(self.creds.to_json())
            print(f"💾 Credentials saved to {TOKEN_FILE}")
        except Exception as e:
            print(f"❌ Error saving credentials: {e}")
    
    def __del__(self):
        """Clean up temporary files."""
        if self._temp_token_file and os.path.exists(self._temp_token_file):
            try:
                os.unlink(self._temp_token_file)
            except:
                pass
        if self._temp_client_secret_file and os.path.exists(self._temp_client_secret_file):
            try:
                os.unlink(self._temp_client_secret_file)
            except:
                pass
    
    def get_valid_credentials(self):
        """Get valid credentials, refreshing if necessary."""
        # If we don't have credentials, authenticate
        if not self.creds:
            print("🔐 No credentials found, starting authentication...")
            if not self._authenticate_new():
                return None
        
        # If token is not valid, try to refresh
        if not self._is_token_valid():
            if not self._refresh_token():
                print("🔄 Token refresh failed, starting new authentication...")
                if not self._authenticate_new():
                    return None
        
        return self.creds
    
    def get_gmail_service(self):
        """Get a Gmail service instance with valid credentials."""
        if not self.service:
            creds = self.get_valid_credentials()
            if not creds:
                raise Exception("Failed to get valid Gmail credentials")
            
            try:
                self.service = build('gmail', 'v1', credentials=creds)
                print("✅ Gmail service initialized successfully")
            except Exception as e:
                print(f"❌ Error building Gmail service: {e}")
                raise
        
        return self.service
    
    def get_user_email(self):
        """Get the authenticated user's email address."""
        try:
            service = self.get_gmail_service()
            profile = service.users().getProfile(userId='me').execute()
            return profile['emailAddress']
        except Exception as e:
            print(f"❌ Error getting user email: {e}")
            return None
    
    def check_token_status(self):
        """Check and display current token status."""
        print("🔍 Checking Gmail token status...")
        print("=" * 50)
        
        if not self.creds:
            print("❌ No credentials loaded")
            return False
        
        print(f"📧 Account: {self.creds.account or 'Unknown'}")
        print(f"🔑 Scopes: {', '.join(self.creds.scopes)}")
        print(f"⏰ Expiry: {self.creds.expiry or 'Unknown'}")
        print(f"🔄 Has refresh token: {'Yes' if self.creds.refresh_token else 'No'}")
        
        if self._is_token_valid():
            print("✅ Token is valid and ready to use")
            return True
        else:
            print("⚠️  Token needs refresh or re-authentication")
            return False

# Global instance for easy access
_gmail_auth = None

def get_gmail_auth():
    """Get the global Gmail authentication instance."""
    global _gmail_auth
    if _gmail_auth is None:
        _gmail_auth = GmailAuth()
    return _gmail_auth

def get_gmail_service():
    """Convenience function to get Gmail service."""
    return get_gmail_auth().get_gmail_service()

def get_user_email():
    """Convenience function to get user email."""
    return get_gmail_auth().get_user_email()

def check_token_status():
    """Convenience function to check token status."""
    return get_gmail_auth().check_token_status()

if __name__ == "__main__":
    """Test the authentication module."""
    print("🧪 Testing Gmail Authentication Module")
    print("=" * 50)
    
    auth = get_gmail_auth()
    
    # Check current status
    auth.check_token_status()
    
    # Try to get service
    try:
        service = auth.get_gmail_service()
        email = auth.get_user_email()
        print(f"\n✅ Success! Authenticated as: {email}")
    except Exception as e:
        print(f"\n❌ Authentication failed: {e}")
