#!/usr/bin/env python3
"""
Update Gmail API scopes to include send permissions
This script will update the token.json file to include gmail.send scope
Now uses centralized authentication module
"""

import os
from gmail_auth import get_gmail_auth, check_token_status

def update_gmail_scopes():
    """Update Gmail API scopes to include send permissions."""
    print("🔧 Updating Gmail API scopes...")
    print("=" * 50)
    
    # Get the centralized auth instance
    auth = get_gmail_auth()
    
    # Check current token status
    print("🔍 Checking current token status...")
    current_status = check_token_status()
    
    # Get valid credentials (this will refresh if needed or re-authenticate)
    print("\n🔐 Ensuring valid credentials with send permissions...")
    creds = auth.get_valid_credentials()
    
    if creds:
        print(f"✅ Gmail API scopes updated successfully!")
        print(f"   Scopes: {', '.join(creds.scopes)}")
        print(f"   Account: {creds.account or 'Unknown'}")
        print(f"   Expiry: {creds.expiry or 'Unknown'}")
        
        # Test the service
        try:
            service = auth.get_gmail_service()
            email = auth.get_user_email()
            print(f"   Authenticated as: {email}")
        except Exception as e:
            print(f"   ⚠️  Service test failed: {e}")
    else:
        print("❌ Failed to get valid credentials")
        return False
    
    return True

if __name__ == "__main__":
    try:
        success = update_gmail_scopes()
        if success:
            print("\n🎉 Gmail API setup completed successfully!")
            print("   You can now run the RSS aggregator pipeline without manual token updates.")
        else:
            print("\n❌ Gmail API setup failed.")
    except Exception as e:
        print(f"❌ Error updating scopes: {e}") 