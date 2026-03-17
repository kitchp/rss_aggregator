#!/usr/bin/env python3
"""
Quick test script to verify date range detection in email extraction
"""

import os
from datetime import datetime, timedelta
from a_new_email_connection import new_email_connection

def test_date_range(start_date_str, end_date_str):
    """Test email extraction with a specific date range."""
    print("=" * 60)
    print("TEST: Date Range Email Extraction")
    print("=" * 60)
    print(f"\n📅 Test Date Range:")
    print(f"   Start: {start_date_str}")
    print(f"   End: {end_date_str}")
    
    # Set environment variables
    os.environ['CUSTOM_START_DATE'] = start_date_str
    os.environ['CUSTOM_END_DATE'] = end_date_str
    os.environ['DATE_RANGE'] = 'custom'
    
    # Parse dates to show what we expect
    start_dt = datetime.strptime(start_date_str, '%Y-%m-%d')
    end_dt = datetime.strptime(end_date_str, '%Y-%m-%d')
    days_in_range = (end_dt - start_dt).days + 1
    
    print(f"\n📊 Expected:")
    print(f"   Start date: {start_dt.strftime('%B %d, %Y')} ({start_dt.strftime('%A')})")
    print(f"   End date: {end_dt.strftime('%B %d, %Y')} ({end_dt.strftime('%A')})")
    print(f"   Days in range: {days_in_range}")
    
    # Calculate expected Gmail query
    start_str = start_dt.strftime('%Y/%m/%d')
    end_str = (end_dt + timedelta(days=1)).strftime('%Y/%m/%d')
    expected_query = f'label:rss after:{start_str} before:{end_str}'
    
    print(f"\n🔍 Expected Gmail Query:")
    print(f"   {expected_query}")
    print(f"\n   This should include emails from:")
    print(f"   - {start_dt.strftime('%B %d, %Y')} 00:00:00 UTC")
    print(f"   - through {end_dt.strftime('%B %d, %Y')} 23:59:59 UTC")
    
    print("\n" + "=" * 60)
    print("Running email extraction...")
    print("=" * 60 + "\n")
    
    # Run the email connection
    try:
        email_data = new_email_connection(date_filter='custom')
        
        if email_data:
            print(f"\n✅ Successfully fetched {len(email_data)} emails")
            
            # Analyze dates of fetched emails
            print("\n📧 Email Date Analysis:")
            date_counts = {}
            for email in email_data:
                email_date = email.get('date', 'Unknown')
                # Try to parse the date
                try:
                    # Parse various date formats
                    if 'Jan' in email_date or 'Feb' in email_date or 'Mar' in email_date:
                        # Format like "Mon, 12 Jan 2026 06:15:55 +0000"
                        date_part = email_date.split(',')[1].strip().split()[0:3]  # Get day, month, year
                        if len(date_part) == 3:
                            day, month, year = date_part
                            month_map = {
                                'Jan': '01', 'Feb': '02', 'Mar': '03', 'Apr': '04',
                                'May': '05', 'Jun': '06', 'Jul': '07', 'Aug': '08',
                                'Sep': '09', 'Oct': '10', 'Nov': '11', 'Dec': '12'
                            }
                            date_key = f"{year}-{month_map.get(month, month)}-{day.zfill(2)}"
                            date_counts[date_key] = date_counts.get(date_key, 0) + 1
                except:
                    pass
            
            if date_counts:
                print("\n   Emails by date:")
                sorted_dates = sorted(date_counts.keys())
                for date_key in sorted_dates:
                    count = date_counts[date_key]
                    date_obj = datetime.strptime(date_key, '%Y-%m-%d')
                    print(f"   - {date_obj.strftime('%B %d, %Y')} ({date_obj.strftime('%A')}): {count} emails")
                
                # Check if all expected dates are covered
                print(f"\n📊 Coverage Analysis:")
                all_dates_in_range = []
                current_date = start_dt
                while current_date <= end_dt:
                    date_key = current_date.strftime('%Y-%m-%d')
                    all_dates_in_range.append(date_key)
                    current_date += timedelta(days=1)
                
                missing_dates = [d for d in all_dates_in_range if d not in date_counts]
                if missing_dates:
                    print(f"   ⚠️  Dates with no emails: {len(missing_dates)}")
                    for missing in missing_dates:
                        date_obj = datetime.strptime(missing, '%Y-%m-%d')
                        print(f"      - {date_obj.strftime('%B %d, %Y')} ({date_obj.strftime('%A')})")
                else:
                    print(f"   ✅ All dates in range have emails (or no emails exist for those dates)")
                
                print(f"\n   Total unique dates with emails: {len(date_counts)}")
                print(f"   Total days in range: {days_in_range}")
            else:
                print("   ⚠️  Could not parse email dates for analysis")
            
            return email_data
        else:
            print("\n⚠️  No emails found for this date range")
            return []
            
    except Exception as e:
        print(f"\n❌ Error during extraction: {e}")
        import traceback
        traceback.print_exc()
        return []

if __name__ == "__main__":
    # Test with the date range that was problematic (Jan 12-19)
    print("\n" + "=" * 60)
    print("TEST 1: January 12-19, 2025")
    print("=" * 60)
    test_date_range("2025-01-12", "2025-01-19")
    
    print("\n\n" + "=" * 60)
    print("TEST 2: January 13-19, 2025 (as originally requested)")
    print("=" * 60)
    test_date_range("2025-01-13", "2025-01-19")
    
    print("\n\n" + "=" * 60)
    print("Tests Complete!")
    print("=" * 60)
