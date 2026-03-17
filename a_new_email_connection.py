import os.path
from gmail_auth import get_gmail_service, get_user_email
import base64
import re
from datetime import datetime, timedelta
import email
from email.header import decode_header
import pytz
import json
import argparse

def get_monday_of_current_week():
    # Get current time in local timezone instead of UTC
    local_now = datetime.now()
    # Get Monday by subtracting the current weekday (0 is Monday, 6 is Sunday)
    monday = local_now - timedelta(days=local_now.weekday())
    # Set time to start of day (00:00:00)
    monday = monday.replace(hour=0, minute=0, second=0, microsecond=0)
    # Format for Gmail API query
    return monday.strftime('%Y/%m/%d')

def decode_email_body(part):
    """Decode email body part with proper encoding handling."""
    if 'data' in part['body']:
        try:
            return base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')
        except UnicodeDecodeError:
            try:
                return base64.urlsafe_b64decode(part['body']['data']).decode('latin-1')
            except:
                return "Error decoding body content"
    return ""

def extract_all_content_from_parts(parts):
    """Extract ALL content from email parts recursively - everything, not just HTML."""
    all_content = {
        'html_parts': [],
        'text_parts': [],
        'other_parts': [],
        'attachments': []
    }
    
    def process_part_recursively(part, depth=0):
        nonlocal all_content
        indent = "  " * depth
        
        print(f"{indent}Part at depth {depth}:")
        print(f"{indent}MimeType: {part.get('mimeType', 'N/A')}")
        print(f"{indent}Has body: {'body' in part}")
        
        part_info = {
            'mimeType': part.get('mimeType', 'N/A'),
            'content': '',
            'headers': part.get('headers', []),
            'filename': part.get('filename', ''),
            'contentId': part.get('body', {}).get('attachmentId', ''),
            'size': part.get('body', {}).get('size', 0)
        }
        
        # Extract content from this part
        if 'body' in part and 'data' in part['body']:
            content = decode_email_body(part)
            part_info['content'] = content
            print(f"{indent}Content length: {len(content)}")
            
            # Categorize based on MIME type
            mime_type = part.get('mimeType', '').lower()
            if 'html' in mime_type:
                all_content['html_parts'].append(part_info)
            elif 'text' in mime_type:
                all_content['text_parts'].append(part_info)
            elif 'image' in mime_type or 'application' in mime_type:
                all_content['attachments'].append(part_info)
            else:
                all_content['other_parts'].append(part_info)
        
        # Recursively process nested parts
        if 'parts' in part:
            for sub_part in part['parts']:
                process_part_recursively(sub_part, depth + 1)
    
    # Process all parts recursively
    for i, part in enumerate(parts):
        print(f"\nProcessing top-level part {i}:")
        process_part_recursively(part)
    
    return all_content

def get_complete_raw_email(service, message_id):
    """Get the complete raw email content including all headers and structure."""
    try:
        # Get the raw message
        raw_message = service.users().messages().get(userId='me', id=message_id, format='raw').execute()
        
        # Decode the raw data
        raw_data = base64.urlsafe_b64decode(raw_message['raw'])
        
        # Parse the email
        email_message = email.message_from_bytes(raw_data)
        
        # Get the full email as string
        full_email = email_message.as_string()
        
        return full_email
    except Exception as e:
        print(f"Error getting raw email content: {e}")
        return ""

def get_message_metadata(service, message_id):
    """Get complete message metadata including all headers and properties."""
    try:
        msg = service.users().messages().get(userId='me', id=message_id).execute()
        return msg
    except Exception as e:
        print(f"Error getting message metadata: {e}")
        return None

def get_date_for_filter(date_filter):
    """Get the appropriate date for filtering based on the date_filter option."""
    now = datetime.now()
    
    if date_filter == 'monday':
        # Get Monday of current week
        monday = now - timedelta(days=now.weekday())
        return monday.replace(hour=0, minute=0, second=0, microsecond=0)
    elif date_filter == 'last-week':
        # Get Monday of last week (7 days before current Monday)
        current_monday = now - timedelta(days=now.weekday())
        last_monday = current_monday - timedelta(days=7)
        return last_monday.replace(hour=0, minute=0, second=0, microsecond=0)
    elif date_filter == 'month':
        # Get first day of current month
        return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    elif date_filter == 'quarter':
        # Get first day of current quarter
        quarter_start_month = ((now.month - 1) // 3) * 3 + 1
        return now.replace(month=quarter_start_month, day=1, hour=0, minute=0, second=0, microsecond=0)
    elif date_filter == 'year':
        # Get first day of current year
        return now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    else:
        return None

def new_email_connection(date_filter=None):
    # Check for environment variable override
    if date_filter is None:
        # Check for custom date range first (CUSTOM_START_DATE and CUSTOM_END_DATE)
        custom_start = os.environ.get('CUSTOM_START_DATE')
        custom_end = os.environ.get('CUSTOM_END_DATE')
        
        if custom_start and custom_end:
            # Use custom date range
            date_filter = 'custom'
        else:
            # Check for DATE_RANGE first, then fall back to EMAIL_FILTER
            date_range = os.environ.get('DATE_RANGE', 'week')
            if date_range == 'last-week':
                date_filter = 'last-week'
            elif date_range == 'week':
                date_filter = 'monday'
            elif date_range == 'month':
                date_filter = 'month'
            elif date_range == 'quarter':
                date_filter = 'quarter'
            elif date_range == 'year':
                date_filter = 'year'
            elif date_range == 'all':
                date_filter = 'all'
            else:
                # Fall back to EMAIL_FILTER for backward compatibility
                date_filter = os.environ.get('EMAIL_FILTER', 'monday')
    
    # Use centralized Gmail authentication
    print("🔐 Authenticating with Gmail...")
    service = get_gmail_service()
    user_email = get_user_email()
    print(f"✅ Authenticated as: {user_email}")

    if date_filter == 'all':
        print("\nFetching ALL emails in the 'rss' label...")
        query = 'label:rss'
    elif date_filter == 'custom':
        # Handle custom date range from environment variables
        custom_start = os.environ.get('CUSTOM_START_DATE')
        custom_end = os.environ.get('CUSTOM_END_DATE')
        
        if custom_start and custom_end:
            try:
                # Parse dates (expecting format: YYYY-MM-DD)
                start_dt = datetime.strptime(custom_start, '%Y-%m-%d')
                end_dt = datetime.strptime(custom_end, '%Y-%m-%d')
                
                # Validate date range
                if start_dt > end_dt:
                    print(f"\n❌ Error: Start date ({custom_start}) is after end date ({custom_end})")
                    return []
                
                # Gmail API uses dates in YYYY/MM/DD format
                # 'after:' is inclusive (includes the start date at 00:00:00)
                # 'before:' is exclusive (excludes the date, so we add 1 day to include the full end date)
                start_str = start_dt.strftime('%Y/%m/%d')
                # Add one day to end date to make 'before:' inclusive of the end date
                # This means before:2025/01/20 will include everything up to 2025/01/19 23:59:59
                end_dt_inclusive = end_dt + timedelta(days=1)
                end_str = end_dt_inclusive.strftime('%Y/%m/%d')
                
                # Calculate number of days in range
                days_in_range = (end_dt - start_dt).days + 1
                
                print(f"\n📅 Custom date range configuration:")
                print(f"   Start date: {start_dt.strftime('%B %d, %Y')} ({custom_start})")
                print(f"   End date: {end_dt.strftime('%B %d, %Y')} ({custom_end})")
                print(f"   Days in range: {days_in_range}")
                print(f"📧 Gmail query: label:rss after:{start_str} before:{end_str}")
                print(f"   (Query will fetch emails from {start_dt.strftime('%B %d, %Y')} through {end_dt.strftime('%B %d, %Y')})")
                query = f'label:rss after:{start_str} before:{end_str}'
            except ValueError as e:
                print(f"\n❌ Error parsing custom dates: {e}")
                print("Expected format: YYYY-MM-DD (e.g., 2025-01-13)")
                return []
        else:
            print("\n❌ Custom date range requires both CUSTOM_START_DATE and CUSTOM_END_DATE")
            return []
    else:
        start_date = get_date_for_filter(date_filter)
        if start_date:
            date_str = start_date.strftime('%Y/%m/%d')
            print(f"\nFetching emails since: {date_str}")
            print(f"Current local time: {datetime.now()}")
            query = f'label:rss after:{date_str}'
        else:
            print(f"\nInvalid date filter: {date_filter}")
            return []

    print(f"🔍 Executing Gmail query: {query}")
    
    # Handle pagination to get all messages
    all_messages = []
    page_token = None
    page_count = 0
    
    while True:
        try:
            page_count += 1
            if page_token:
                results = service.users().messages().list(userId='me', q=query, pageToken=page_token).execute()
            else:
                results = service.users().messages().list(userId='me', q=query).execute()
            
            messages = results.get('messages', [])
            all_messages.extend(messages)
            
            print(f"📄 Page {page_count}: Found {len(messages)} messages (Total so far: {len(all_messages)})")
            
            # Get next page token
            page_token = results.get('nextPageToken')
            if not page_token:
                break
                
        except Exception as e:
            print(f"❌ Error fetching messages: {e}")
            break

    if not all_messages:
        print("⚠️ No emails found matching the query.")
        print(f"   Query used: {query}")
        if date_filter == 'custom':
            print(f"   Date range: {custom_start} to {custom_end}")
        return []

    print(f"✅ Found {len(all_messages)} total emails matching the query.")
    email_data = []
    seen_identifiers = set()

    for i, message in enumerate(all_messages):
        if (i + 1) % 10 == 0:
            print(f"Processing email {i + 1}/{len(all_messages)}...")
            
        msg = get_message_metadata(service, message['id'])
        if not msg:
            continue

        headers = msg['payload']['headers']
        subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
        sender = next((h['value'] for h in headers if h['name'] == 'From'), 'No Sender')
        date = next((h['value'] for h in headers if h['name'] == 'Date'), 'No Date')

        identifier = (date, sender, subject)
        if identifier in seen_identifiers:
            print(f"Skipping duplicate email: {subject}")
            continue
        seen_identifiers.add(identifier)

        print(f"\nProcessing email:")
        print(f"From: {sender}")
        print(f"Subject: {subject}")
        print(f"Date: {date}")

        if 'parts' in msg['payload']:
            all_content = extract_all_content_from_parts(msg['payload']['parts'])
        else:
            all_content = {'html_parts': [], 'text_parts': [], 'other_parts': [], 'attachments': []}
            if 'body' in msg['payload'] and 'data' in msg['payload']['body']:
                content = decode_email_body(msg['payload'])
                mime_type = msg['payload'].get('mimeType', '').lower()
                part_info = {
                    'mimeType': mime_type,
                    'content': content,
                    'headers': msg['payload'].get('headers', []),
                    'filename': msg['payload'].get('filename', ''),
                    'contentId': msg['payload'].get('body', {}).get('attachmentId', ''),
                    'size': msg['payload'].get('body', {}).get('size', 0)
                }
                if 'html' in mime_type:
                    all_content['html_parts'].append(part_info)
                elif 'text' in mime_type:
                    all_content['text_parts'].append(part_info)
                elif 'image' in mime_type or 'application' in mime_type:
                    all_content['attachments'].append(part_info)
                else:
                    all_content['other_parts'].append(part_info)

        raw_email_content = get_complete_raw_email(service, message['id'])
        urls = re.findall(r'https?://[^\s"\'>]+', raw_email_content)
        image_urls = [url for url in urls if url.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp'))]
        non_image_urls = [url for url in urls if not url.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp'))]

        email_entry = {
            'message_id': message['id'],
            'thread_id': message.get('threadId', ''),
            'date': date,
            'sender': sender,
            'subject': subject,
            'all_headers': headers,
            'complete_message_structure': msg,
            'all_content': all_content,
            'raw_email_content': raw_email_content,
            'image_urls': image_urls,
            'non_image_urls': non_image_urls,
            'processing_timestamp': datetime.now().isoformat()
        }

        email_data.append(email_entry)

    # Load existing data and combine
    filename = 'emails/complete_emails.json'
    os.makedirs('emails', exist_ok=True)
    if os.path.exists(filename):
        with open(filename, 'r', encoding='utf-8') as f:
            existing_data = json.load(f)
    else:
        existing_data = []

    # If using custom date range, filter existing data to exclude emails in that range
    # This allows re-processing of emails in the selected date range
    custom_start = os.environ.get('CUSTOM_START_DATE')
    custom_end = os.environ.get('CUSTOM_END_DATE')
    
    if custom_start and custom_end and date_filter == 'custom':
        try:
            start_dt = datetime.strptime(custom_start, '%Y-%m-%d').date()
            end_dt = datetime.strptime(custom_end, '%Y-%m-%d').date()
            
            def is_in_date_range(email_date_str, start, end):
                """Check if email date is within the custom range."""
                try:
                    # Parse email date (format: "Mon, 12 Jan 2026 06:15:55 +0000")
                    if ',' in email_date_str:
                        date_part = email_date_str.split(',')[1].strip().split()[0:3]
                        if len(date_part) == 3:
                            day, month, year = date_part
                            month_map = {
                                'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4,
                                'May': 5, 'Jun': 6, 'Jul': 7, 'Aug': 8,
                                'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12
                            }
                            email_dt = datetime(int(year), month_map.get(month, 1), int(day)).date()
                            return start <= email_dt <= end
                except Exception:
                    pass
                return False
            
            # Keep only existing emails that are OUTSIDE the custom date range
            existing_data_filtered = [
                e for e in existing_data 
                if not is_in_date_range(e.get('date', ''), start_dt, end_dt)
            ]
            
            removed_count = len(existing_data) - len(existing_data_filtered)
            print(f"\n📅 Custom date range detected: {custom_start} to {custom_end}")
            print(f"   Filtered existing emails: removed {removed_count} emails in date range")
            print(f"   Keeping {len(existing_data_filtered)} emails outside the date range")
            print(f"   Will process {len(email_data)} emails from Gmail for this date range")
            
            existing_data = existing_data_filtered
        except Exception as e:
            print(f"⚠️  Warning: Could not filter existing data by date range: {e}")
            print("   Using all existing data for duplicate checking")

    # Create identifier set to avoid duplicates across runs
    existing_ids = {(e['date'], e['sender'], e['subject']) for e in existing_data}
    new_unique_data = [e for e in email_data if (e['date'], e['sender'], e['subject']) not in existing_ids]
    print(f"\nAppending {len(new_unique_data)} new emails to file (after duplicate removal)")

    all_combined = existing_data + new_unique_data
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(all_combined, f, indent=2, ensure_ascii=False)
    print(f"✅ Saved to: {filename}")

    return new_unique_data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Fetch emails from Gmail RSS label')
    parser.add_argument('--all', action='store_true', help='Fetch all emails in RSS label')
    parser.add_argument('--date-range', choices=['monday', 'month', 'quarter', 'year', 'all'], 
                       default='monday', help='Date range for email filtering')
    
    args = parser.parse_args()
    
    # Check if we're running as part of the pipeline (environment variable takes precedence)
    if os.environ.get('DATE_RANGE'):
        print(f"Running as part of pipeline with DATE_RANGE={os.environ.get('DATE_RANGE')}")
        # Let the environment variable logic handle the date filtering
        date_filter = None
    else:
        # Running standalone, use command-line arguments
        print(f"Running standalone with command-line arguments")
        if args.all:
            date_filter = 'all'
        else:
            date_filter = args.date_range
    
    email_data = new_email_connection(date_filter)
    if email_data:
        print(f"\nTotal new emails processed: {len(email_data)}")
    else:
        print("\nNo new emails found.") 