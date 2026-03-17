import ast
import pandas as pd
import json
import os

# Determine file path (local or GCS)
gcs_bucket = os.getenv("GCS_BUCKET", "")
if gcs_bucket:
    csv_path = f"gs://{gcs_bucket}/summaries/final_summary.csv"
    print(f"📦 Reading from GCS bucket: {gcs_bucket}")
else:
    csv_path = 'summaries/final_summary.csv'
    print(f"📁 Reading from local filesystem")
final_data = pd.read_csv(csv_path)

pdf_final_data = final_data[['section','brand_name','mention_type','newsletter_name','final_findings']]

sources = []
for i in pdf_final_data['newsletter_name']:
    unique = set(ast.literal_eval(i))
    # Convert set to a sorted, comma-separated string
    sources.append(', '.join(sorted(unique)))

pdf_final_data['newsletter_name'] = sources


#table ready for pdf - seciton 1
priority_brand_overview = pdf_final_data[pdf_final_data['section' ]== 1]

# If no priority brands found, create empty DataFrame with headers
if priority_brand_overview.empty:
    priority_brand_overview = pd.DataFrame(columns=['section', 'brand_name', 'mention_type', 'newsletter_name', 'final_findings'])
    print("No priority brands found - creating empty table with headers")

#table ready for pdf - section 2
brand_overviews = pd.concat([pdf_final_data[pdf_final_data['section' ]== 2],
                            pdf_final_data[pdf_final_data['section' ]== 3]],axis = 0).drop(columns = 'section')

#source list for pdf
# Determine file path (local or GCS)
if gcs_bucket:
    filtered_json_path = f"gs://{gcs_bucket}/filtered_emails/filtered_emails.json"
else:
    filtered_json_path = 'filtered_emails/filtered_emails.json'
source_list = list(set(pd.read_json(filtered_json_path)['reference_text']))

# Save data as JSON files for easy import
# Determine file paths (local or GCS)
if gcs_bucket:
    pdf_data_path1 = f"gs://{gcs_bucket}/pdf_gen_data/priority_brand_overview.json"
    pdf_data_path2 = f"gs://{gcs_bucket}/pdf_gen_data/brand_overviews.json"
    pdf_data_path3 = f"gs://{gcs_bucket}/pdf_gen_data/source_list.json"
    print(f"📦 Writing to GCS bucket: {gcs_bucket}")
    priority_brand_overview.to_json(pdf_data_path1, orient='records', lines=True)
    brand_overviews.to_json(pdf_data_path2, orient='records', lines=True)
    # For JSON file, use gcsfs
    import gcsfs
    fs = gcsfs.GCSFileSystem()
    with fs.open(pdf_data_path3, 'w') as f:
        json.dump(source_list, f, indent=2)
else:
    os.makedirs('pdf_gen_data', exist_ok=True)
    pdf_data_path1 = 'pdf_gen_data/priority_brand_overview.json'
    pdf_data_path2 = 'pdf_gen_data/brand_overviews.json'
    pdf_data_path3 = 'pdf_gen_data/source_list.json'
    print(f"📁 Writing to local filesystem")
    priority_brand_overview.to_json(pdf_data_path1, orient='records', lines=True)
    brand_overviews.to_json(pdf_data_path2, orient='records', lines=True)
    with open(pdf_data_path3, 'w') as f:
        json.dump(source_list, f, indent=2)

print("✅ Data prepared and saved:")
print("   - pdf_gen_data/priority_brand_overview.json")
print("   - pdf_gen_data/brand_overviews.json") 
print("   - pdf_gen_data/source_list.json")