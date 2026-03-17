#!/usr/bin/env python3
"""
Email sender for RSS Aggregator reports
Sends Excel reports via email with customizable messages
"""

import os
import smtplib
import argparse
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
import glob

def get_sender_email_from_gmail_api():
    """Get the sender email from the Gmail API using centralized authentication."""
    try:
        from gmail_auth import get_user_email
        return get_user_email()
    except Exception as e:
        print(f"Could not get email from Gmail API: {e}")
    return None

def load_email_config():
    """Load email configuration from environment variables or config file."""
    config = {
        'smtp_server': os.environ.get('SMTP_SERVER', 'smtp.gmail.com'),
        'smtp_port': int(os.environ.get('SMTP_PORT', '587')),
        'sender_password': os.environ.get('SENDER_PASSWORD'),
        'use_tls': os.environ.get('USE_TLS', 'True').lower() == 'true'
    }
    
    # Try to get sender email from Gmail API first
    sender_email = get_sender_email_from_gmail_api()
    if sender_email:
        config['sender_email'] = sender_email
        print(f"📧 Using sender email from Gmail API: {sender_email}")
    else:
        # Fall back to environment variable
        config['sender_email'] = os.environ.get('SENDER_EMAIL')
        if not config['sender_email']:
            raise ValueError("SENDER_EMAIL environment variable is required (Gmail API email detection failed)")
    
    # Handle recipients - default to Mariel, Andrew and Mara or use environment variable
    recipient_email = os.environ.get('RECIPIENT_EMAIL')
    if recipient_email:
        # Use environment variable if provided
        recipients = [email.strip() for email in recipient_email.split(',')]
        print(f"📧 Using custom recipients: {', '.join(recipients)}")
    else:
        # Default recipients
        recipients = ['mariel.richards@sparkfoundryww.com', 'mara.faggion@sparkfoundryww.com','andrew.cummins@publicismedia.com']
        print(f"📧 Using default recipients: {', '.join(recipients)}")
    
    config['recipient_emails'] = recipients
    
    # Always CC Philip
    config['cc_email'] = 'philip.kitchener@sparkfoundryww.com'
    print(f"📧 CC: {config['cc_email']}")
    
    # SENDER_PASSWORD is optional (Gmail API will be used if not provided)
    if not config['sender_password']:
        print("ℹ️  No SENDER_PASSWORD provided - will try Gmail API first")
        print("   Set SENDER_PASSWORD for SMTP fallback if needed")
    
    # For Gmail, we need an App Password for SMTP
    if config['smtp_server'] == 'smtp.gmail.com' and not config['sender_password']:
        print("⚠️  For Gmail, you need to use an App Password instead of your regular password")
        print("   Go to Google Account → Security → 2-Step Verification → App passwords")
        print("   Generate a password for 'Mail' and use it as SENDER_PASSWORD")
    
    return config

def find_latest_excel_report():
    """Find the most recent Excel report in the excel_reports directory."""
    excel_dir = 'excel_reports'
    if not os.path.exists(excel_dir):
        raise FileNotFoundError(f"Excel reports directory '{excel_dir}' not found")
    
    # Look for Excel files (excluding temporary files)
    pattern = os.path.join(excel_dir, 'brand_mentions_report_*.xlsx')
    excel_files = glob.glob(pattern)
    
    if not excel_files:
        raise FileNotFoundError("No Excel reports found in excel_reports directory")
    
    # Get the most recent file based on modification time
    latest_file = max(excel_files, key=os.path.getmtime)
    return latest_file

def create_email_message(config, attachment_path=None, attachment_bytes=None, attachment_filename=None, custom_message=None):
    """
    Create the email message with attachment.
    
    Args:
        config: Email configuration dictionary
        attachment_path: Path to attachment file (if using file)
        attachment_bytes: Bytes of attachment file (if using in-memory)
        attachment_filename: Filename for attachment (required if using attachment_bytes)
        custom_message: Custom message to include in email
    """
    msg = MIMEMultipart()
    msg['From'] = config['sender_email']
    msg['To'] = ', '.join(config['recipient_emails'])
    msg['Cc'] = config['cc_email']  # Add CC
    
    # Get report filename for subject
    if attachment_filename:
        report_name = attachment_filename
    elif attachment_path:
        report_name = os.path.basename(attachment_path)
    else:
        report_name = "RSS Aggregator Report"
    
    report_date = datetime.now().strftime('%Y-%m-%d')
    
    msg['Subject'] = f"RSS Aggregator Report - {report_date}"
    
    # Create email body
    if custom_message:
        body = f"""
{custom_message}

---
Report: {report_name}
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Sent by RSS Aggregator Pipeline
"""
    else:
        body = f"""
Hello,

Please find attached the latest RSS Aggregator brand mentions report.

Report: {report_name}
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

This report contains detailed analysis of brand mentions across newsletters and RSS feeds.

Best regards,

Your friendly RSS Aggregator
"""
    
    msg.attach(MIMEText(body, 'plain'))
    
    # Attach the Excel file (from bytes or file path)
    if attachment_bytes:
        # Use in-memory bytes
        part = MIMEBase('application', 'octet-stream')
        part.set_payload(attachment_bytes)
        filename = attachment_filename or 'report.xlsx'
    elif attachment_path:
        # Use file path
        with open(attachment_path, 'rb') as attachment:
            part = MIMEBase('application', 'octet-stream')
            part.set_payload(attachment.read())
        filename = os.path.basename(attachment_path)
    else:
        raise ValueError("Either attachment_path or attachment_bytes must be provided")
    
    encoders.encode_base64(part)
    part.add_header(
        'Content-Disposition',
        f'attachment; filename= {filename}'
    )
    msg.attach(part)
    
    return msg

def send_email_via_gmail_api(config, msg):
    """Send the email using Gmail API with centralized authentication."""
    try:
        from gmail_auth import get_gmail_service
        import base64
        
        # Get Gmail service with automatic token refresh
        service = get_gmail_service()
        
        # Encode the entire MIME message for Gmail API
        raw_message = base64.urlsafe_b64encode(msg.as_bytes()).decode('utf-8')
        
        # Send email via Gmail API
        sent_message = service.users().messages().send(userId='me', body={'raw': raw_message}).execute()
        
        print(f"✅ Email sent successfully via Gmail API!")
        print(f"   From: {config['sender_email']}")
        print(f"   To: {', '.join(config['recipient_emails'])}")
        print(f"   CC: {config['cc_email']}")
        print(f"   Subject: {msg['Subject']}")
        print(f"   Message ID: {sent_message['id']}")
        
    except Exception as e:
        print(f"❌ Error sending email via Gmail API: {e}")
        print("   This might be due to insufficient Gmail API permissions.")
        print("   Try using SMTP instead by setting SENDER_PASSWORD environment variable.")

def send_email_via_smtp(config, msg):
    """Send the email using SMTP (fallback method)."""
    try:
        # Create SMTP session
        if config['use_tls']:
            server = smtplib.SMTP(config['smtp_server'], config['smtp_port'])
            server.starttls()
        else:
            server = smtplib.SMTP(config['smtp_server'], config['smtp_port'])
        
        # Login
        server.login(config['sender_email'], config['sender_password'])
        
        # Send email
        text = msg.as_string()
        # Include both recipients and CC recipients
        all_recipients = config['recipient_emails'] + [config['cc_email']]
        server.sendmail(config['sender_email'], all_recipients, text)
        server.quit()
        
        print(f"✅ Email sent successfully via SMTP!")
        print(f"   From: {config['sender_email']}")
        print(f"   To: {', '.join(config['recipient_emails'])}")
        print(f"   CC: {config['cc_email']}")
        print(f"   Subject: {msg['Subject']}")
        
    except smtplib.SMTPAuthenticationError:
        print("❌ Authentication failed. Please check your email credentials.")
        print("   For Gmail, you may need to use an App Password instead of your regular password.")
    except smtplib.SMTPException as e:
        print(f"❌ SMTP error: {e}")
    except Exception as e:
        print(f"❌ Error sending email: {e}")

def send_email(config, msg):
    """Send email using Gmail API first, fallback to SMTP."""
    # Try Gmail API first (no password needed)
    try:
        send_email_via_gmail_api(config, msg)
    except Exception as e:
        print(f"Gmail API failed: {e}")
        # Fallback to SMTP if password is provided
        if config.get('sender_password'):
            print("Trying SMTP fallback...")
            send_email_via_smtp(config, msg)
        else:
            print("❌ Gmail API failed and no SMTP password provided.")
            print("   Set SENDER_PASSWORD environment variable to use SMTP fallback.")

def parse_arguments():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description='Send RSS Aggregator Excel report via email')
    parser.add_argument('--message', '-m',
                       help='Custom message to include in the email')
    parser.add_argument('--recipient', '-r',
                       help='Override recipient email address')
    parser.add_argument('--report', '-f',
                       help='Specific Excel report file to send (default: latest)')
    parser.add_argument('--dry-run', '-d',
                       action='store_true',
                       help='Show what would be sent without actually sending')
    
    return parser.parse_args()

def get_email_message():
    """Get email message from command line arguments or environment variable."""
    args = parse_arguments()
    
    # Check command line argument first
    if args.message:
        return args.message
    
    # Fall back to environment variable
    return os.environ.get('EMAIL_MESSAGE')

def main():
    """Main function to send email with Excel report."""
    args = parse_arguments()
    
    print("📧 RSS Aggregator Email Sender")
    print("=" * 50)
    
    try:
        # Load email configuration
        print("🔧 Loading email configuration...")
        config = load_email_config()
        
        # Get arguments
        args = parse_arguments()
        
        # Override recipient if specified
        if args.recipient:
            recipients = [email.strip() for email in args.recipient.split(',')]
            config['recipient_emails'] = recipients
            print(f"📧 Using custom recipients: {', '.join(recipients)}")
        
        # Find Excel report
        if args.report:
            attachment_path = args.report
            if not os.path.exists(attachment_path):
                raise FileNotFoundError(f"Specified report file not found: {attachment_path}")
            print(f"📊 Using specified report: {attachment_path}")
        else:
            print("🔍 Finding latest Excel report...")
            attachment_path = find_latest_excel_report()
            print(f"📊 Found latest report: {attachment_path}")
        
        # Get email message
        custom_message = get_email_message()
        
        # Create email message
        print("✉️  Creating email message...")
        msg = create_email_message(config, attachment_path, custom_message)
        
        if args.dry_run:
            print("\n🔍 DRY RUN - Email would be sent with:")
            print(f"   From: {config['sender_email']}")
            print(f"   To: {', '.join(config['recipient_emails'])}")
            print(f"   Subject: {msg['Subject']}")
            print(f"   Attachment: {os.path.basename(attachment_path)}")
            print(f"   Message length: {len(msg.as_string())} characters")
            return
        
        # Send email
        print("📤 Sending email...")
        send_email(config, msg)
        
    except ValueError as e:
        print(f"❌ Configuration error: {e}")
        print("\n📋 Required environment variables:")
        print("   RECIPIENT_EMAIL - Recipient email address")
        print("\n📋 Optional environment variables:")
        print("   SENDER_PASSWORD - Gmail app password (for SMTP fallback)")
        print("\n📋 Optional environment variables:")
        print("   SENDER_EMAIL - Override sender email (default: auto-detected from Gmail API)")
        print("   SMTP_SERVER - SMTP server (default: smtp.gmail.com)")
        print("   SMTP_PORT - SMTP port (default: 587)")
        print("   USE_TLS - Use TLS (default: True)")
        print("\n💡 The sender email is automatically detected from your RSS aggregator Gmail account")
    except FileNotFoundError as e:
        print(f"❌ File error: {e}")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")

if __name__ == "__main__":
    main() 