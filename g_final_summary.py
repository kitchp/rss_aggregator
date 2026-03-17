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

# Load and process the consolidated data
# Determine file path (local or GCS)
gcs_bucket = os.getenv("GCS_BUCKET", "")
if gcs_bucket:
    csv_path = f"gs://{gcs_bucket}/summaries/level_3_consolidated_summary.csv"
    print(f"📦 Reading from GCS bucket: {gcs_bucket}")
else:
    csv_path = 'summaries/level_3_consolidated_summary.csv'
    print(f"📁 Reading from local filesystem")
final = pd.read_csv(csv_path)

final = final[final['findings'] != ''].reset_index(drop = True)

pivoted = final.groupby(['brand_name','mention_type','section']).agg({
    'date':list, 
    'newsletter_name':list, 
    'brand_overview': 'first',
    'findings': list,   
}).reset_index().sort_values(by=['section','brand_name',], ascending=[True, True]).reset_index(drop=True)

def generate_brand_final_summary(brand_name, brand_overview, all_mentions):
    """Generate a final summary for a brand based on all its mentions."""
    try:
        # all_mentions is already a string, no need to process it further
        
        prompt = f"""
        Analyze all mentions of {brand_name} across multiple newsletters and provide a concise summary.
        
        Brand Overview: {brand_overview}
        
        All Mentions:
        {all_mentions}
        
        Provide exactly 2 sentences that directly summarize the key developments and business implications for {brand_name}. 
        
        Requirements:
        - Start directly with the key information about {brand_name}
        - Focus on business and technology implications
        - Use British English
        - Do not include any introductory phrases like "To provide you with..." or "Given the information..."
        - Be specific and factual
        """
        
        response = client.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[
                {"role": "system", "content": "You are a business analyst specializing in brand analysis and technology news. Provide concise, insightful summaries of brand mentions across multiple sources."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=300
        )
        
        return response.choices[0].message.content.strip()
        
    except Exception as e:
        print(f"Error generating final summary for {brand_name}: {e}")
        return f"Summary of {brand_name} mentions across newsletters."

def process_final_summaries(df):
    """Process all brands and generate final summaries."""
    print(f"Processing final summaries for {df['brand_name'].nunique()} unique brands...")
    
    final_summaries = []
    
    # Group by brand
    for brand_name, group in df.groupby('brand_name'):
        print(f"Generating final summary for {brand_name} ({len(group)} mentions)...")
        
        # Get brand overview (should be the same for all mentions of the same brand)
        brand_overview = group['brand_overview'].iloc[0] if 'brand_overview' in group.columns else f"{brand_name} is a technology company."
        
        # Convert group to list of dictionaries for processing
        mentions_data = group.to_dict('records')
        
        # Generate final summary
        final_summary = generate_brand_final_summary(brand_name, brand_overview, mentions_data)
        
        # Create summary record
        summary_record = {
            'brand_name': brand_name,
            'brand_overview': brand_overview,
            'total_mentions': len(group),
            'mention_types': group['mention_type'].value_counts().to_dict(),
            'newsletters': group['newsletter_name'].unique().tolist(),
            'date_range': {
                'earliest': group['date'].min(),
                'latest': group['date'].max()
            },
            'sections': group['section'].value_counts().to_dict(),
            'final_summary': final_summary,
            'individual_mentions': mentions_data
        }
        
        final_summaries.append(summary_record)
    
    return final_summaries

def process_final_summaries_from_pivoted(pivoted_df):
    """Process the pivoted data to generate final summaries for each brand."""
    print(f"Processing final summaries for {pivoted_df['brand_name'].nunique()} unique brands...")
    
    # Create a copy of the pivoted dataframe to modify
    final_pivoted = pivoted_df.copy()
    
    # Group by brand
    for brand_name, group in pivoted_df.groupby('brand_name'):
        print(f"Generating final summary for {brand_name}...")
        
        # Get brand overview
        brand_overview = group['brand_overview'].iloc[0] if 'brand_overview' in group.columns else f"{brand_name} is a technology company."
        
        # Prepare mentions data for API
        mentions_text = []
        for _, row in group.iterrows():
            try:
                mention_info = f"Type: {row['mention_type']}, Section: {row['section']}, "
                
                # Handle newsletter_name (could be list or string)
                if isinstance(row['newsletter_name'], list):
                    newsletters = ', '.join(row['newsletter_name'])
                else:
                    newsletters = str(row['newsletter_name'])
                mention_info += f"Newsletters: {newsletters}, "
                
                # Handle date (could be list or string)
                if isinstance(row['date'], list):
                    dates = ', '.join(row['date'])
                else:
                    dates = str(row['date'])
                mention_info += f"Dates: {dates}, "
                
                # Handle findings (could be list or string)
                if isinstance(row['findings'], list):
                    findings_text = '; '.join(row['findings'])
                else:
                    findings_text = str(row['findings'])
                mention_info += f"Summaries: {findings_text}"
                
                mentions_text.append(mention_info)
            except Exception as e:
                print(f"Error processing row for {brand_name}: {e}")
                print(f"Row data: {row.to_dict()}")
                continue
        
        all_mentions = "\n\n".join(mentions_text)
        
        # Generate final summary
        final_summary = generate_brand_final_summary(brand_name, brand_overview, all_mentions)
        
        # Replace findings with final summary for this brand
        final_pivoted.loc[final_pivoted['brand_name'] == brand_name, 'findings'] = [final_summary] * len(group)
    
    return final_pivoted

def main():
    print(f"Loaded {len(final)} entries, filtered to {len(pivoted)} brand groups")
    
    # Process final summaries from pivoted data
    final_pivoted = process_final_summaries_from_pivoted(pivoted)

    final_pivoted['final_findings'] = final_pivoted['findings'] #final_pivoted['brand_overview'] + ' ' + final_pivoted['findings']
    
    # Save final summaries with same structure but replaced findings
    # Determine file paths (local or GCS)
    if gcs_bucket:
        output_json = f"gs://{gcs_bucket}/summaries/final_summary.json"
        output_csv = f"gs://{gcs_bucket}/summaries/final_summary.csv"
        print(f"📦 Writing to GCS bucket: {gcs_bucket}")
    else:
        os.makedirs('summaries', exist_ok=True)
        output_json = 'summaries/final_summary.json'
        output_csv = 'summaries/final_summary.csv'
        print(f"📁 Writing to local filesystem")
    
    # Save JSON with same structure
    final_pivoted.to_json(output_json, orient='records', indent=2)
    
    # Save CSV with same structure
    final_pivoted.to_csv(output_csv, index=False)
    
    print(f"\n✅ Final summaries saved to:")
    print(f"   {output_json}")
    print(f"   {output_csv}")
    
    # Print summary statistics
    print(f"\nFinal Summary Statistics:")
    print(f"Total brands analyzed: {final_pivoted['brand_name'].nunique()}")
    print(f"Total rows processed: {len(final_pivoted)}")
    
    # Show top brands by mention count
    brand_counts = final_pivoted['brand_name'].value_counts()
    print(f"\nTop 5 brands by mention count:")
    for i, (brand, count) in enumerate(brand_counts.head().items(), 1):
        print(f"  {i}. {brand}: {count} mention groups")

if __name__ == "__main__":
    main()
