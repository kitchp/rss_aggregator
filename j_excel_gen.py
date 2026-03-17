## import libraries

import pandas as pd
import os
from datetime import datetime, timedelta

## Import data
# Determine file paths (local or GCS)
gcs_bucket = os.getenv("GCS_BUCKET", "")
if gcs_bucket:
    csv_path1 = f"gs://{gcs_bucket}/summaries/level_1_priority_summary.csv"
    csv_path2 = f"gs://{gcs_bucket}/summaries/final_summary.csv"
    print(f"📦 Reading from GCS bucket: {gcs_bucket}")
else:
    csv_path1 = 'summaries/level_1_priority_summary.csv'
    csv_path2 = 'summaries/final_summary.csv'
    print(f"📁 Reading from local filesystem")
df = pd.read_csv(csv_path1)
df1 = pd.read_csv(csv_path2)


## Prepare Overall Summary Data 
df1 = df1[['section','brand_name', 'mention_type','newsletter_name','final_findings']]

mapping_cols_summary = {
    'section' : 'section',
    'brand_name' : 'Brand',
    'mention_type' : 'Mention',
    'newsletter_name' : 'Newsletter Name',
    'final_findings' : 'Findings'
    }

df1.columns = df1.columns.map(mapping_cols_summary)

# Clean newsletter names and extract unique values only
def clean_newsletter_names(newsletter_col):
    """Extract unique newsletter names from list format and clean them."""
    if pd.isna(newsletter_col):
        return ''
    
    # If it's already a string, try to parse it as a list
    if isinstance(newsletter_col, str):
        # Remove brackets and quotes, then split by comma
        cleaned = newsletter_col.strip('[]').replace("'", "").replace('"', '')
        if ',' in cleaned:
            # Split by comma and clean each item
            newsletters = [item.strip() for item in cleaned.split(',') if item.strip()]
        else:
            newsletters = [cleaned.strip()]
    elif isinstance(newsletter_col, list):
        newsletters = [str(item).strip() for item in newsletter_col if pd.notna(item)]
    else:
        newsletters = [str(newsletter_col).strip()]
    
    # Remove duplicates and join with semicolon
    unique_newsletters = list(dict.fromkeys(newsletters))  # Preserve order while removing duplicates
    return '; '.join(unique_newsletters)

df1['Newsletter Name'] = df1['Newsletter Name'].apply(clean_newsletter_names)

## Prepare Newsletter-level data
excluded_domains = {
    # Government domains
    'gc', 'state', 'g7', 'gov', 'whitehouse',
    'europa', 'ec', 'eu', 'parliament', 'senate', 'house', 'brics',
    # Tracker/advertising domains
    'liadm', 'liveintent', 'trdigital','iad1', 'qualtrics',
    'doubleclick', 'googleadservices', 'googlesyndication',
    'linkedin',
    'tiktok', 'pinterest', 'reddit',
    'amazon-adsystem', 'amzn', 'bit', 'tinyurl',
    'goo', 't', 'ow', 'is', 'v', 'analytics',
    'google-analytics', 'mixpanel', 'hotjar', 'crazyegg',
    'optimizely', 'vwo', 'abtasty', 'convert',
    # Generic/non-genuine domains
    'schumanshow', 'vrt', 'gypi', 'epd', 'dw', 'bruzz',
    'rtl', 'belganewsagency', 'prisoners', 'spring96', 'superman',
    # Additional non-brands from current data
    'kommersant', 'st. vincent de paul society', 'fomo', 'fang', 'fud',
    'tsx', 'arm', 'prysmian', 'bpm', 'etraveli', 'linqto', 'reuters app',
    'epp', 's&d', 'renew', 'greens', 'ecr', 'unicredit bulbank',
    'cirsa', 'goldman sachs', 's&p 500', 'rio tinto', 'car inc', 'coreweave', 'core scientific', 'siemens healthineers',
    'pertamina', 'us sec', 'newsmax', 'samsung elec',
    'capgemini', 'wns', 'thomson reuters', 'dow', 'carrier', 'stellantis',
    'opec+', 'berlingske', 'playbook',
    'european people\'s party (epp)', 'national rally', 'les républicains',
    'morning financial services', 'truth social', 'common agricultural policy',
    'european stability mechanism', 'cameristica festival', 'deloitte', 'opec',
    # Additional brands that should be excluded
    'reliance jio platforms','merck', 'daimler truck', 'honeywell', 'unicredit',
    'ibm', 'booking', 'weightwatchers', 'baidu',
    'politico', 'cnn', 'reuters', 'nbc news', 'lci', 'salzgitter',
    'liadm', 'trump media', 'm&s', 'pwc',
    'bbc', 'cnn', 'nytimes', 'washingtonpost', 'wsj',
    'ft', 'bloomberg', 'ap', 'afp', 'dpa', 'ansa',
    'efenews', 'europapress', 'nationalpost', 'timesofisrael',
    'blogs.timesofisrael', 'axios', 'reuters', 'politico',
    'theguardian', 'independent', 'telegraph', 'mirror',
    'dailymail', 'sun', 'express', 'metro',
    'huffpost', 'vox', 'theatlantic', 'newyorker',
    'wired', 'techcrunch', 'venturebeat', 'arstechnica',
    'theverge', 'engadget', 'gizmodo', 'mashable',
    'businessinsider', 'forbes', 'fortune', 'cnbc',
    'marketwatch', 'yahoo', 'msn', 'aol', 'reuters', 'reuters app', 'reuters tariff watch', 'thomson reuters', 'reuters news', 'nb'
}


# Remove any non-brand names
df = df[~df['brand_name'].str.lower().isin(excluded_domains)].reset_index(drop = True)

# Filter Dataframe ready for export
df_filt = df[['section','brand_name','mention_type','newsletter_name','date','findings','brand_email_summary','direct_quote']]


# Separate the brand mentions
one = df_filt[df_filt['section'] == 1]
two = df_filt[df_filt['section'] == 2]
three = df_filt[df_filt['section'] == 3]


#function to clean data and deal with any issues.
 
def prepare_df_excel(df):
   
    mapping_cols = {
    'brand_name' : 'Brand',
    'mention_type' : 'Mention',
    'newsletter_name' : 'Newsletter Name',
    'date' : 'Date',
    'findings' : 'Source',
    'brand_email_summary': "Brand Email Summary",
    'direct_quote' : 'Direct Quote'
    }

    df = df.drop(columns = ['section','brand_email_summary'])
    df.columns = df.columns.map(mapping_cols)
    df['Direct Quote'] = df['Direct Quote'].fillna('No direct quote detected')
    df['Brand'] = df['Brand'].dropna()
    df = df[df['Direct Quote'] != 'No direct quote detected']
    df = df.reset_index(drop = True)
    return df


one = prepare_df_excel(one)
two = prepare_df_excel(two)
three =  prepare_df_excel(three)

# Sort Priority Brands: Explicit mentions first, then Editorial mentions
# Create a sort order mapping
mention_sort_order = {'Explicit mention': 0, 'Editorial mention': 1}
one['_sort_order'] = one['Mention'].map(mention_sort_order).fillna(2)
# Sort by mention type (explicit first), then by brand name, then by date
one = one.sort_values(by=['_sort_order', 'Brand', 'Date'], ascending=[True, True, False]).reset_index(drop=True)
one = one.drop(columns=['_sort_order'])

# Create non priority dataframe with Explicit brands always appearing first
twothree = pd.concat([two,three]).reset_index(drop = True)
# Also sort non-priority brands: Explicit mentions first
twothree['_sort_order'] = twothree['Mention'].map(mention_sort_order).fillna(2)
twothree = twothree.sort_values(by=['_sort_order', 'Brand', 'Date'], ascending=[True, True, False]).reset_index(drop=True)
twothree = twothree.drop(columns=['_sort_order'])


# extract sources for final tab and prepare
sources = pd.read_json('filtered_emails/filtered_emails.json')
sources['Sources'] = sources['reference_text']
sources = sources['Sources']


#extract timeframe 
import os

# Check if we're running as part of the pipeline with a specific date range
date_range = os.environ.get('DATE_RANGE', 'week')

if date_range == 'last-week':
    # Use actual data date range instead of calculated last week
    actual_min_date = pd.to_datetime(df['date']).min()
    actual_max_date = pd.to_datetime(df['date']).max()
    
    a = actual_min_date.strftime('%d-%m-%Y')
    b = actual_max_date.strftime('%d-%m-%Y')
    filename = f"brand_mentions_report_{a}_-_{b}"
    
elif date_range == 'week':
    # Use actual data date range instead of calculated current week
    actual_min_date = pd.to_datetime(df['date']).min()
    actual_max_date = pd.to_datetime(df['date']).max()
    
    a = actual_min_date.strftime('%d-%m-%Y')
    b = actual_max_date.strftime('%d-%m-%Y')
    filename = f"brand_mentions_report_{a}_-_{b}"
    
elif date_range == 'month':
    # Use actual data date range instead of calculated current month
    actual_min_date = pd.to_datetime(df['date']).min()
    actual_max_date = pd.to_datetime(df['date']).max()
    
    a = actual_min_date.strftime('%d-%m-%Y')
    b = actual_max_date.strftime('%d-%m-%Y')
    filename = f"brand_mentions_report_month_{a}_-_{b}"
    
else:
    # Default to using actual data date range
    actual_min_date = pd.to_datetime(df['date']).min()
    actual_max_date = pd.to_datetime(df['date']).max()
    
    a = actual_min_date.strftime('%d-%m-%Y')
    b = actual_max_date.strftime('%d-%m-%Y')
    filename = f"brand_mentions_report_{a}_-_{b}"


#create excel report
# Excel files need to be written locally first, then uploaded to GCS if needed
local_excel_path = f'excel_reports/{filename}.xlsx'
os.makedirs('excel_reports', exist_ok=True)

with pd.ExcelWriter(local_excel_path, engine='xlsxwriter') as writer:
    df1[df1['section'] == 1].drop(columns = 'section').to_excel(writer, sheet_name='Overall Summary', index=False, startrow=0)
    df1[df1['section'] != 1].drop(columns = 'section').to_excel(writer, sheet_name='Overall Summary', index=False, startrow=len(df1[df1['section'] == 1]) + 3)
    one.to_excel(writer, sheet_name='Priority Brands', index=False)
    twothree.to_excel(writer, sheet_name='Non Priority Brands', index=False)
    sources.to_excel(writer, sheet_name = 'Sources', index = False)


    # Access the workbook and worksheet objects
    workbook  = writer.book

    # Change column widths
    format_wrap = workbook.add_format({'text_wrap': True, 'valign': 'vcenter'})

    # === Format: Summary All Newsletters ===
    summary_ws = writer.sheets["Overall Summary"]
    summary_ws.set_column("A:A", 30, format_wrap)
    summary_ws.set_column("B:B", 20, format_wrap)
    summary_ws.set_column("C:C", 90, format_wrap)
    summary_ws.set_column("D:D", 90, format_wrap)
 

    # === Format: Priority Brands ===
    priority_ws = writer.sheets["Priority Brands"]
    priority_ws.set_column("A:A", 30, format_wrap)
    priority_ws.set_column("B:B", 25, format_wrap)
    priority_ws.set_column("C:C", 25, format_wrap)
    priority_ws.set_column("D:D", 25, format_wrap)
    priority_ws.set_column("E:E", 15, format_wrap)
    priority_ws.set_column("F:F", 70, format_wrap)
    #priority_ws.set_column("G:G", 50, format_wrap)
 

    # === Format: Non Priority Brands ===
    non_priority_ws = writer.sheets["Non Priority Brands"]
    non_priority_ws.set_column("A:A", 30, format_wrap)
    non_priority_ws.set_column("B:B", 25, format_wrap)
    non_priority_ws.set_column("C:C", 25, format_wrap)
    non_priority_ws.set_column("D:D", 25, format_wrap)
    non_priority_ws.set_column("E:E", 15, format_wrap)
    non_priority_ws.set_column("F:F", 70, format_wrap)
    #non_priority_ws.set_column("G:G", 50, format_wrap)

    # === Format: Sources ===
    sources_ws = writer.sheets["Sources"]
    sources_ws.set_column("A:A", 100)

# Upload to GCS if bucket is set
if gcs_bucket:
    from google.cloud import storage
    print(f"📦 Uploading Excel file to GCS bucket: {gcs_bucket}")
    client = storage.Client()
    bucket = client.bucket(gcs_bucket)
    blob = bucket.blob(f'excel_reports/{filename}.xlsx')
    blob.upload_from_filename(local_excel_path)
    print(f"✅ Excel file uploaded to gs://{gcs_bucket}/excel_reports/{filename}.xlsx")
else:
    print(f"✅ Excel file saved to {local_excel_path}")