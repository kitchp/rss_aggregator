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

def generate_brand_summary(brand_name, subject, text_content):
    """Generate a brief overview of the brand mention using OpenAI API."""
    try:
        # Clean and prepare the text content
        if isinstance(text_content, list):
            text_content = ' '.join(text_content)
        
        # Limit text length to avoid token limits
        max_text_length = 2000
        if len(text_content) > max_text_length:
            text_content = text_content[:max_text_length] + "..."
        
        prompt = f"""
        Analyze this newsletter content about {brand_name} and provide a brief summary:
        
        Subject: {subject}
        Content: {text_content}
        
        IMPORTANT: Only provide a summary if {brand_name} is EXPLICITLY mentioned in the content.
        
        If {brand_name} is explicitly mentioned, provide exactly 2 sentences that:
        1. Explain the specific context in which it was mentioned
        2. Summarize the key point or development discussed
        
        If {brand_name} is NOT mentioned at all, return "".
        If {brand_name} is only mentioned in passing or it's unclear if it's a genuine mention, return "".
        If {brand_name} is a social media platform (X, Twitter, Facebook, Instagram, LinkedIn, TikTok, YouTube) and is mentioned only in the footer, return "".
        
        SPECIAL RULE: If {brand_name} appears as a sponsor (e.g., "Presented by {brand_name}", "Sponsored by {brand_name}", "Brought to you by {brand_name}"), this is a legitimate mention and should be summarized as a sponsorship.
        
        Requirements:
        - Start directly with the key information about {brand_name}
        - Keep each sentence concise and factual
        - Use British English
        - Focus on the business/technology context
        - Do not include any introductory phrases like "To provide you with..." or "Given the information..."
        - Be specific and direct
        """
        
        response = client.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[
                {"role": "system", "content": "You are a business analyst specializing in brand mentions and technology news. Provide concise, factual summaries."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=200
        )
        
        return response.choices[0].message.content.strip()
        
    except Exception as e:
        print(f"Error generating summary for {brand_name}: {e}")
        return f"Editorial mention of {brand_name} in newsletter content."

def process_editorial_mentions(df):
    """Process editorial mentions and generate AI summaries."""
    print(f"Processing {len(df)} total entries...")
    
    editorial_count = 0
    processed_count = 0
    
    for idx, row in df.iterrows():
        if (idx + 1) % 10 == 0:
            print(f"Processed {idx + 1}/{len(df)} entries...")
        
        # Check if this is an editorial mention
        if row['mention_type'] == 'Editorial mention':
            editorial_count += 1
            print(f"Generating summary for {row['brand_name']} (entry {idx + 1})...")
            
            # Generate AI summary
            new_findings = generate_brand_summary(
                row['brand_name'], 
                row['subject'], 
                row['text']
            )
            
            # Update the findings field
            df.at[idx, 'findings'] = new_findings
            processed_count += 1
    
    print(f"\n✅ Processing complete!")
    print(f"Total entries: {len(df)}")
    print(f"Editorial mentions found: {editorial_count}")
    print(f"Summaries generated: {processed_count}")
    
    return df

def main():
    # Load the refined data
    print("Loading level 2 pivoted summary data...")
    # Determine file path (local or GCS)
    gcs_bucket = os.getenv("GCS_BUCKET", "")
    if gcs_bucket:
        json_path = f"gs://{gcs_bucket}/summaries/level_2_pivoted_summary.json"
        print(f"📦 Reading from GCS bucket: {gcs_bucket}")
    else:
        json_path = 'summaries/level_2_pivoted_summary.json'
        print(f"📁 Reading from local filesystem")
    df = pd.read_json(json_path, lines=True)
    
    print(f"Loaded {len(df)} entries")
    print(f"Columns: {list(df.columns)}")
    
    # Process editorial mentions
    df_processed = process_editorial_mentions(df)
    
    # Save consolidated results
    # Determine file paths (local or GCS)
    if gcs_bucket:
        output_csv = f"gs://{gcs_bucket}/summaries/level_3_consolidated_summary.csv"
        output_json = f"gs://{gcs_bucket}/summaries/level_3_consolidated_summary.json"
        print(f"📦 Writing to GCS bucket: {gcs_bucket}")
    else:
        os.makedirs('summaries', exist_ok=True)
        output_csv = 'summaries/level_3_consolidated_summary.csv'
        output_json = 'summaries/level_3_consolidated_summary.json'
        print(f"📁 Writing to local filesystem")
    
    df_processed.to_csv(output_csv, index=False)
    df_processed.to_json(output_json, orient='records', lines=True)
    
    print(f"\n✅ Consolidated summary saved to:")
    print(f"   {output_csv}")
    print(f"   {output_json}")
    
    # Print summary statistics
    mention_types = df_processed['mention_type'].value_counts()
    print(f"\nFinal breakdown by mention type:")
    for mention_type, count in mention_types.items():
        print(f"   {mention_type}: {count}")

if __name__ == "__main__":
    main()
