import json
import base64
import pandas as pd
from bs4 import BeautifulSoup
import argparse
import sys

def get_html_by_subject(subject_query):
    with open('../emails/complete_emails.json', 'r', encoding='utf-8') as f:
        emails = json.load(f)
    df = pd.DataFrame(emails)
    def extract_html(complete_message_structure):
        try:
            def get_part(parts, mime_type='text/html'):
                for part in parts:
                    if part.get('mimeType') == mime_type:
                        body = part.get('body', {}).get('data', '')
                        if body:
                            decoded = base64.urlsafe_b64decode(body.encode('utf-8')).decode('utf-8', errors='ignore')
                            return decoded
                if mime_type == 'text/html':
                    return get_part(parts, mime_type='text/plain')
                return None
            payload = complete_message_structure.get('payload', {})
            if 'body' in payload and payload['body'].get('data'):
                return base64.urlsafe_b64decode(payload['body']['data'].encode('utf-8')).decode('utf-8', errors='ignore')
            if 'parts' in payload:
                return get_part(payload['parts']) or ''
            return ''
        except Exception as e:
            return f'[Error extracting body: {e}]'
    filtered_df = df[df['subject'] == subject_query]
    html_list = []
    for _, row in filtered_df.iterrows():
        html_body = extract_html(row['complete_message_structure'])
        html_list.append(html_body)
    return html_list

def find_link_position(html, target_href=None, href_contains=None):
    soup = BeautifulSoup(html, "html.parser")
    results = []
    for a in soup.find_all('a'):
        href = a.get('href')
        if href is None:
            continue
        if target_href and href != target_href:
            continue
        if href_contains and href_contains not in href:
            continue
        path = []
        node = a
        while node is not None and node.name != '[document]':
            if node.parent:
                siblings = [sib for sib in node.parent.find_all(node.name, recursive=False)]
                idx = siblings.index(node) + 1
                tag = f"{node.name}:nth-of-type({idx})"
            else:
                tag = node.name
            path.insert(0, tag)
            node = node.parent
        css_path = ' > '.join(path)
        results.append({'path': css_path, 'element': a})
    return results

def get_link_from_path(soup, css_path):
    a_tag = soup.select_one(css_path)
    if a_tag and a_tag.name == 'a':
        return a_tag.get('href')
    return None

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Find link position in HTML email by subject and href."
    )
    parser.add_argument("--subject", type=str, required=True, help="Exact subject of the email")
    parser.add_argument("--target_href", type=str, required=False, help="Full link to search for")
    parser.add_argument("--href_contains", type=str, required=False, help="Substring to search in href")
    args = parser.parse_args()

    html_list = get_html_by_subject(args.subject)
    if not html_list:
        print("No emails found with the subject:", args.subject)
        sys.exit(1)
    html = html_list[0]  # Use first match

    results = find_link_position(html, target_href=args.target_href, href_contains=args.href_contains)
    if not results:
        print("No link found matching criteria.")
        sys.exit(2)

    # Print and QA each result:
    soup = BeautifulSoup(html, "html.parser")
    for idx, result in enumerate(results):
        css_path = result['path']
        print(f"Result {idx+1}:")
        print("PATH:", css_path)
        print("ELEMENT ATTRIBUTES:", dict(result['element'].attrs))
        print("LINK TEXT:", result['element'].text.strip())
        # --- QA step: Verify you can extract the link again using the CSS path ---
        link = get_link_from_path(soup, css_path)
        print("EXTRACTED LINK AT PATH:", link)
        print('-' * 40)
