import pandas as pd
import json
import os
from openai import OpenAI
from api_key_utils import load_openai_api_key

# Initialize OpenAI client
def load_api_key():
    """Load API key using centralized utility (supports Cloud Secrets Manager, env vars, and local files)."""
    return load_openai_api_key()

client = OpenAI(api_key=load_api_key())

def generate_brand_overview(brand_name):
    """Generate a one-sentence overview of the brand using OpenAI API."""
    try:
        # Brand context mapping for ambiguous names
        brand_context = {
            'X': 'X (formerly Twitter)',
            'X (Twitter)': 'X (formerly Twitter)',
            'Twitter': 'X (formerly Twitter)',
            'X Corp': 'X (formerly Twitter)',
            'GPT': 'OpenAI',
            'Claude': 'Anthropic',
            'Gemini': 'Google',
            'CoPilot': 'Microsoft',
            'Copilot': 'Microsoft',
            'Siri': 'Apple',
            'Alexa': 'Amazon'
        }
        
        # Use context if available, otherwise use original name
        context_name = brand_context.get(brand_name, brand_name)
        
        prompt = f"Give a brief overview of {context_name} as a company/brand in one sentence."
        
        response = client.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[
                {"role": "system", "content": "You are a business analyst. Provide concise, factual one-sentence company overviews in british english."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=100
        )
        
        return response.choices[0].message.content.strip()
        
    except Exception as e:
        print(f"Error generating overview for {brand_name}: {e}")
        return f"{brand_name} is a company/brand mentioned in the newsletters."


### Import data ###

# Determine file path (local or GCS)
gcs_bucket = os.getenv("GCS_BUCKET", "")
if gcs_bucket:
    csv_path = f"gs://{gcs_bucket}/summaries/level_1_priority_summary.csv"
    print(f"📦 Reading from GCS bucket: {gcs_bucket}")
else:
    csv_path = 'summaries/level_1_priority_summary.csv'
    print(f"📁 Reading from local filesystem")

df = pd.read_csv(csv_path)

# --- 1. Define your exclusion sets ---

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
    'cirsa', 'goldman sachs', 's&p 500', 'rio tinto', 'porsche',
    'pfizer', 'car inc', 'coreweave', 'core scientific', 'siemens healthineers',
    'pertamina', 'exxon', 'us sec', 'newsmax', 'samsung elec',
    'capgemini', 'wns', 'thomson reuters', 'dow', 'carrier', 'stellantis',
    'opec+', 'ozzy osbourne', 'black sabbath', 'berlingske', 'playbook',
    'european people\'s party (epp)', 'national rally', 'les républicains',
    'morning financial services', 'truth social', 'common agricultural policy',
    'european stability mechanism', 'cameristica festival', 'deloitte', 'opec',
    # Additional brands that should be excluded
    'reliance jio platforms','merck', 'daimler truck', 'honeywell', 'unicredit',
    'ibm', 'booking', 'weightwatchers', 'baidu',
    'politico', 'cnn', 'reuters', 'nbc news', 'lci', 'salzgitter',
    'liadm', 'trump media', 'm&s', 'pwc'
}

news_domains = {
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


# --- 2. Filtering logic ---

# Mask 1: brand_name == source
mask_brand_eq_source = df['brand_name'] == df['source']

# Mask 2: source in excluded domains
mask_excluded = df['brand_name'].str.lower().isin(excluded_domains)

# Mask 3: source in news domains
mask_news = df['brand_name'].isin(news_domains)

# Mask 4: brand name contains 'news' or 'media'
mask_news_media = df['brand_name'].str.lower().str.contains('news|media', na=False)

# Combine all masks
final_mask = ~(mask_brand_eq_source | mask_excluded | mask_news | mask_news_media)

df_final = df[final_mask].reset_index(drop=True)

print(f"Remaining after all filters: {len(df_final)} rows")

# Load existing brand overview mapping
brand_overview_map = {}
# Determine mapping file path (local or GCS)
if gcs_bucket:
    mapping_file = f"gs://{gcs_bucket}/summaries/brand_overview_mapping.json"
    # For GCS, use gcsfs to read JSON
    try:
        import gcsfs
        fs = gcsfs.GCSFileSystem()
        with fs.open(mapping_file, 'r') as f:
            brand_overview_map = json.load(f)
        print(f"Loaded existing brand overview mapping with {len(brand_overview_map)} brands")
    except Exception as e:
        print(f"Could not load mapping from GCS: {e}")
        print("No existing brand overview mapping found, starting fresh")
        brand_overview_map = {}
else:
    mapping_file = 'summaries/brand_overview_mapping.json'
    try:
        with open(mapping_file, 'r') as f:
            brand_overview_map = json.load(f)
        print(f"Loaded existing brand overview mapping with {len(brand_overview_map)} brands")
    except FileNotFoundError:
        print("No existing brand overview mapping found, starting fresh")
        brand_overview_map = {}

# Generate brand overviews for unique brands that aren't already mapped
print("\nGenerating brand overviews for new brands...")
unique_brands = df_final['brand_name'].unique()
new_brands = [brand for brand in unique_brands if brand not in brand_overview_map]

if new_brands:
    print(f"Found {len(new_brands)} new brands to process")
    for i, brand in enumerate(new_brands):
        print(f"Processing new brand {i+1}/{len(new_brands)}: {brand}")
        overview = generate_brand_overview(brand)
        brand_overview_map[brand] = overview
    
    # Save updated brand overview mapping
    if gcs_bucket:
        # Write to GCS using gcsfs
        import gcsfs
        fs = gcsfs.GCSFileSystem()
        with fs.open(mapping_file, 'w') as f:
            json.dump(brand_overview_map, f, indent=2)
    else:
        # Write to local filesystem
        with open(mapping_file, 'w') as f:
            json.dump(brand_overview_map, f, indent=2)
    print(f"Updated brand overview mapping saved to {mapping_file}")
else:
    print("No new brands found - all brands already have overviews")

# Add brand_overview column to the dataframe
df_final['brand_overview'] = df_final['brand_name'].map(brand_overview_map)

# Data validation: Ensure all text fields are strings, not lists
text_columns = ['findings', 'subject', 'text']
for col in text_columns:
    if col in df_final.columns:
        # Debug: Check for list values before conversion
        list_count = df_final[col].apply(lambda x: isinstance(x, list)).sum()
        if list_count > 0:
            print(f"⚠️  Found {list_count} list values in '{col}' before conversion")
            # Show a sample of list values
            sample_lists = df_final[df_final[col].apply(lambda x: isinstance(x, list))][col].head(2)
            print(f"   Sample list values: {list(sample_lists)}")
        
        # Convert any list values to strings
        df_final[col] = df_final[col].apply(lambda x: 
            ' '.join(x) if isinstance(x, list) else 
            str(x) if pd.notna(x) else ""
        )

# Save the refined results with brand overviews
# Determine file paths (local or GCS)
if gcs_bucket:
    csv_path = f"gs://{gcs_bucket}/summaries/level_2_refined_priority_summary.csv"
    json_path = f"gs://{gcs_bucket}/summaries/level_2_refined_priority_summary.json"
    print(f"📦 Writing to GCS bucket: {gcs_bucket}")
else:
    os.makedirs('summaries', exist_ok=True)
    csv_path = 'summaries/level_2_refined_priority_summary.csv'
    json_path = 'summaries/level_2_refined_priority_summary.json'
    print(f"📁 Writing to local filesystem")

df_final.to_csv(csv_path, index=False)
df_final.to_json(json_path, orient='records', lines=True)

print(f"✅ Refined summary with brand overviews saved to {csv_path} and {json_path}")

# Create pivoted view for API consumption
pivoted = df_final.groupby(['date', 'newsletter_name', 'section', 'brand_name','mention_type']).agg({
    'findings': 'first',
    'subject': 'first',
    'text': 'first',
    'brand_overview': 'first'
}).reset_index().sort_values(by=['section','date', 'newsletter_name','brand_name'], ascending=[True, True, True, True])

# Ensure all aggregated values are properly formatted (not lists)
for col in ['findings', 'subject', 'text', 'brand_overview']:
    if col in pivoted.columns:
        # Debug: Check for list values
        list_count = pivoted[col].apply(lambda x: isinstance(x, list)).sum()
        if list_count > 0:
            print(f"⚠️  Found {list_count} list values in column '{col}' - converting to strings")
        
        # Convert any list values to strings and handle NaN values
        pivoted[col] = pivoted[col].apply(lambda x: 
            ' '.join(x) if isinstance(x, list) else 
            str(x) if pd.notna(x) else ""
        )

# Save pivoted data
# Determine file paths (local or GCS)
if gcs_bucket:
    pivoted_csv_path = f"gs://{gcs_bucket}/summaries/level_2_pivoted_summary.csv"
    pivoted_json_path = f"gs://{gcs_bucket}/summaries/level_2_pivoted_summary.json"
else:
    os.makedirs('summaries', exist_ok=True)
    pivoted_csv_path = 'summaries/level_2_pivoted_summary.csv'
    pivoted_json_path = 'summaries/level_2_pivoted_summary.json'

pivoted.to_csv(pivoted_csv_path, index=False)
pivoted.to_json(pivoted_json_path, orient='records', lines=True)

print(f"✅ Pivoted summary saved to {pivoted_csv_path} and {pivoted_json_path}")
print(f"Pivoted data shape: {pivoted.shape}")

# Brand overview mapping already saved earlier in the process
print(f"Brand overview mapping contains {len(brand_overview_map)} total brands")