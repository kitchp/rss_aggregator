from datetime import datetime, timedelta
import pandas as pd
import os

def get_date_from_range(range_type='week'):
    # Check for custom date range first
    custom_start = os.environ.get('CUSTOM_START_DATE')
    if custom_start:
        try:
            start_date = datetime.strptime(custom_start, '%Y-%m-%d')
            return start_date.date()
        except ValueError:
            print(f"Warning: Invalid CUSTOM_START_DATE format: {custom_start}. Expected YYYY-MM-DD")
    
    today = datetime.today()

    if range_type == 'week':
        start_date = today - timedelta(days=today.weekday())  # Monday
    elif range_type == 'last-week':
        # Get Monday of last week (7 days before current Monday)
        current_monday = today - timedelta(days=today.weekday())
        start_date = current_monday - timedelta(days=7)
    elif range_type == 'month':
        start_date = today.replace(day=1)
    elif range_type == 'quarter':
        current_month = today.month
        quarter_start_month = 3 * ((current_month - 1) // 3) + 1
        start_date = today.replace(month=quarter_start_month, day=1)
    elif range_type == 'year':
        start_date = today.replace(month=1, day=1)
    else:
        raise ValueError("Invalid range_type. Use 'week', 'last-week', 'month', 'quarter', or 'year'.")

    return start_date.date()

def filter_emails_since(range_type=None, csv_path='emails/complete_email_data.csv'):
    # Check for environment variable override
    if range_type is None:
        range_type = os.environ.get('DATE_RANGE', 'week')
    
    # Handle 'all' case - return all emails without filtering
    if range_type == 'all':
        print("No date filtering applied - processing all emails")
        df = pd.read_csv(csv_path, parse_dates=['date_received'], dayfirst=True)
        df['date_received'] = pd.to_datetime(df['date_received']).dt.date
        filtered_df = df.copy()
    else:
        # Load dataset
        df = pd.read_csv(csv_path, parse_dates=['date_received'], dayfirst=True)
        df['date_received'] = pd.to_datetime(df['date_received']).dt.date

        # Check for custom date range
        custom_start = os.environ.get('CUSTOM_START_DATE')
        custom_end = os.environ.get('CUSTOM_END_DATE')
        
        if custom_start and custom_end:
            try:
                start_date = datetime.strptime(custom_start, '%Y-%m-%d').date()
                end_date = datetime.strptime(custom_end, '%Y-%m-%d').date()
                filtered_df = df[(df['date_received'] >= start_date) & (df['date_received'] <= end_date)].copy()
                print(f"✅ {len(filtered_df)} emails in custom date range: {custom_start} to {custom_end}")
            except ValueError as e:
                print(f"❌ Error parsing custom dates: {e}")
                # Fall back to regular date range
                start_date = get_date_from_range(range_type)
                filtered_df = df[df['date_received'] >= start_date].copy()
                print(f"✅ {len(filtered_df)} emails since {range_type} start: {start_date}")
        else:
            # Calculate start date
            start_date = get_date_from_range(range_type)
            filtered_df = df[df['date_received'] >= start_date].copy()
            
            print(f"✅ {len(filtered_df)} emails since {range_type} start: {start_date}")

    # Clean up columns
    filtered_df['date_received'] = filtered_df['date_received'].astype(str)
    filtered_df = filtered_df.drop(columns=[
        'date', 'sender', 'image_urls',
        'non_image_urls', 'complete_email_data'
    ], errors='ignore')

    # Ensure folder exists
    os.makedirs('filtered_emails', exist_ok=True)

    # Save to JSON and CSV
    filtered_df.to_json('filtered_emails/filtered_emails.json', orient='records', indent=2, force_ascii=False)
    filtered_df.to_csv('filtered_emails/filtered_emails.csv', index=False)
    print("Filtered Dataset: filtered_emails/filtered_emails.csv")
    print("Filtered json: filtered_emails/filtered_emails.json")
    return filtered_df

# Example usage
if __name__ == '__main__':
    # Use environment variable or default to 'week'
    range_type = os.environ.get('DATE_RANGE', 'week')
    df_recent = filter_emails_since(range_type=range_type)
