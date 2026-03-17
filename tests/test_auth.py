#!/usr/bin/env python3
"""
Test script for Gmail authentication
Run this to verify that the authentication is working properly
"""

from gmail_auth import get_gmail_auth, check_token_status

def main():
    print("🧪 Testing Gmail Authentication")
    print("=" * 50)
    
    try:
        # Get auth instance
        auth = get_gmail_auth()
        
        # Check token status
        print("1. Checking token status...")
        status_ok = check_token_status()
        
        if not status_ok:
            print("\n2. Token needs refresh or re-authentication...")
            print("   Attempting to get valid credentials...")
        
        # Get valid credentials
        print("\n3. Getting valid credentials...")
        creds = auth.get_valid_credentials()
        
        if not creds:
            print("❌ Failed to get valid credentials")
            return False
        
        # Test Gmail service
        print("\n4. Testing Gmail service...")
        service = auth.get_gmail_service()
        
        # Get user email
        print("\n5. Getting user email...")
        email = auth.get_user_email()
        
        if email:
            print(f"✅ Success! Authenticated as: {email}")
            print("\n🎉 Gmail authentication is working properly!")
            print("   You can now run the RSS aggregator pipeline without manual token updates.")
            return True
        else:
            print("❌ Failed to get user email")
            return False
            
    except Exception as e:
        print(f"❌ Authentication test failed: {e}")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)

