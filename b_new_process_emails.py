#!/usr/bin/env python3
"""
Process complete emails and detect sponsors
"""

import pandas as pd
import json
import html
from bs4 import BeautifulSoup
from datetime import datetime
import os
import re
from urllib.parse import urlparse
import requests
import sys
from openai import OpenAI
from collections import Counter

# Fix CSV field size limit for large HTML content
import csv
maxInt = sys.maxsize
while True:
    try:
        csv.field_size_limit(maxInt)
        break
    except OverflowError:
        maxInt = int(maxInt/10)

def extract_urls_from_html(html_content):
    """
    Extract all URLs from HTML content, separating image and non-image URLs.
    
    Args:
        html_content: HTML content to extract URLs from
        
    Returns:
        tuple: (image_urls, non_image_urls) as lists
    """
    if not html_content or pd.isna(html_content):
        return [], []
    
    try:
        # Parse HTML with BeautifulSoup
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Find all anchor tags
        urls = []
        for link in soup.find_all('a', href=True):
            url = link['href'].strip()
            if url and url.startswith('http'):
                urls.append(url)
        
        # Also search for URLs in text content using regex
        text_content = soup.get_text()
        url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        text_urls = re.findall(url_pattern, text_content)
        urls.extend(text_urls)
        
        # Remove duplicates while preserving order
        seen = set()
        unique_urls = []
        for url in urls:
            if url not in seen:
                seen.add(url)
                unique_urls.append(url)
        
        # Separate image and non-image URLs
        image_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp', '.svg')
        image_urls = [url for url in unique_urls if url.lower().endswith(image_extensions)]
        non_image_urls = [url for url in unique_urls if not url.lower().endswith(image_extensions)]
        
        return image_urls, non_image_urls
        
    except Exception as e:
        print(f"Error extracting URLs from HTML: {e}")
        return [], []

def extract_raw_html_from_complete_email(email_data):
    """
    Extract raw HTML content from complete email data using the same logic as new_email_connection.py.
    Combines all HTML parts from the all_content structure.
    """
    raw_html = ""
    
    # Use the same logic as new_email_connection.py - combine all HTML parts
    if 'all_content' in email_data and 'html_parts' in email_data['all_content']:
        for html_part in email_data['all_content']['html_parts']:
            if html_part.get('content'):
                raw_html += html_part['content'] + "\n"
    
    return raw_html

# Initialize OpenAI client for language detection and translation
from api_key_utils import load_openai_api_key

def load_openai_client():
    """Load OpenAI client for language detection and translation."""
    try:
        api_key = load_openai_api_key()
        return OpenAI(api_key=api_key)
    except Exception as e:
        print(f"Error loading OpenAI API key: {e}")
        return None

openai_client = load_openai_client()

def detect_language(text, client):
    """
    Detect the language of text using OpenAI API.
    Uses a simplified version of the language identifier approach.
    
    Args:
        text: Text to detect language for
        client: OpenAI client instance
    
    Returns:
        str: Detected language name (e.g., 'English', 'Spanish', 'French') or None
    """
    if not client or not text or len(text.strip()) < 10:
        return None
    
    try:
        # Use a sample of the text (first 500 chars) for faster detection
        sample_text = text[:500].strip()
        
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {
                    "role": "system",
                    "content": "You are a language detection expert. Respond with only the language name in English (e.g., 'English', 'Spanish', 'French', 'German', 'Italian', etc.). Do not include any additional text or explanations."
                },
                {
                    "role": "user",
                    "content": f"What language is this text? {sample_text}"
                }
            ],
            max_tokens=10,
            temperature=0
        )
        language = response.choices[0].message.content.strip()
        return language
    except Exception as e:
        print(f"Error detecting language: {e}")
        return None

def translate_text(text, source_language, client):
    """
    Translate text from source language to English using OpenAI API.
    
    Args:
        text: Text to translate
        source_language: Source language name
        client: OpenAI client instance
    
    Returns:
        str: Translated text in English
    """
    if not client or not text:
        return text
    
    try:
        # For longer texts, translate in chunks to avoid token limits
        max_chunk_size = 4000  # Characters per chunk
        if len(text) <= max_chunk_size:
            # Short text - translate directly
            response = client.chat.completions.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a professional translator. Translate the given text from the source language to English. Preserve the meaning, tone, and structure. Return only the translated text without any explanations or notes."
                    },
                    {
                        "role": "user",
                        "content": f"Translate this {source_language} text to English:\n\n{text}"
                    }
                ],
                temperature=0.3,
                max_tokens=4000
            )
            return response.choices[0].message.content.strip()
        else:
            # Long text - translate in chunks
            chunks = []
            for i in range(0, len(text), max_chunk_size):
                chunk = text[i:i + max_chunk_size]
                response = client.chat.completions.create(
                    model="gpt-4-turbo-preview",
                    messages=[
                        {
                            "role": "system",
                            "content": "You are a professional translator. Translate the given text from the source language to English. Preserve the meaning, tone, and structure. Return only the translated text without any explanations or notes."
                        },
                        {
                            "role": "user",
                            "content": f"Translate this {source_language} text to English:\n\n{chunk}"
                        }
                    ],
                    temperature=0.3,
                    max_tokens=4000
                )
                chunks.append(response.choices[0].message.content.strip())
            
            return " ".join(chunks)
    except Exception as e:
        print(f"Error translating text: {e}")
        return text  # Return original text if translation fails

def extract_company_from_url(sponsor_string):
    """
    Extract company/organization names from a string using OpenAI API.
    If that fails, try to extract from the page title of the URL.
    """
    try:
        print(f"🔍 Attempting to extract company from string: {sponsor_string}")
        # Load OpenAI API key
        with open('API_secret/openai/phikitch.txt', 'r') as f:
            api_key = f.read().strip()
        if not api_key:
            print("❌ OpenAI API key not found")
            return 'No Sponsor'
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        # Create prompt for OpenAI
        prompt = f"""
        Extract all company or organization names from this string. Return only the names, comma-separated. If none, return 'No Sponsor'.
        
        String: {sponsor_string}
        """
        print(f"🤖 Calling OpenAI API...")
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are a helpful assistant that extracts company names from strings."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=50,
            temperature=0.1
        )
        company_names = response.choices[0].message.content.strip()
        print(f"🤖 OpenAI response: '{company_names}'")
        if company_names.lower() in ['no sponsor', 'none', 'no company found', '']:
            print(f"❌ API returned 'No Sponsor' or empty response")
            
            # Fallback: Try to extract from page title if this looks like a URL
            if 'http' in sponsor_string or 'www.' in sponsor_string:
                print(f"🌐 Attempting to extract company from page title...")
                return extract_company_from_page_title(sponsor_string, client)
            
            return 'No Sponsor'
        print(f"✅ Successfully extracted company: '{company_names}'")
        return company_names
    except Exception as e:
        print(f"❌ Error extracting company from string '{sponsor_string}': {e}")
        
        # Fallback: Try to extract from page title if this looks like a URL
        if 'http' in sponsor_string or 'www.' in sponsor_string:
            print(f"🌐 Attempting to extract company from page title...")
            try:
                with open('API_secret/openai/phikitch.txt', 'r') as f:
                    api_key = f.read().strip()
                from openai import OpenAI
                client = OpenAI(api_key=api_key)
                return extract_company_from_page_title(sponsor_string, client)
            except Exception as e2:
                print(f"❌ Error in fallback extraction: {e2}")
        
        return 'No Sponsor'

def extract_company_from_page_title(url, client):
    """
    Extract company name from the page title of a URL.
    """
    try:
        print(f"🌐 Fetching HTML from URL: {url}")
        # Add headers to mimic a browser request
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        
        # Follow redirects to get the final URL
        response = requests.get(url, allow_redirects=True, timeout=10, headers=headers)
        response.raise_for_status()
        
        final_url = response.url
        print(f"🔄 Final URL after redirects: {final_url}")
        
        print(f"📄 Parsing HTML content...")
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Extract page title
        title = soup.find('title')
        if title:
            title_text = title.get_text(strip=True)
            print(f"📄 Page title: '{title_text}'")
            
            # Ask API to extract company name from the title
            try:
                print(f"🤖 Asking API to extract company from page title...")
                
                prompt = f"""
                Extract the company or organization name from this page title. Return ONLY the company name, no additional text, no labels, no explanations. If no company is found, return 'No Sponsor'.
                
                Examples:
                - "How AI, Cloud and 5G are shaping the next wave of digital transformation Ericsson Limitless Connectivity" → "Ericsson"
                - "Microsoft Azure Cloud Solutions" → "Microsoft"
                - "No company mentioned" → "No Sponsor"
                
                Page title: {title_text}
                """
                
                response = client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "You are a helpful assistant that extracts company names from page titles."},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=50,
                    temperature=0.1
                )
                
                company_name = response.choices[0].message.content.strip()
                print(f"🤖 API response for title: '{company_name}'")
                
                if company_name.lower() in ['no sponsor', 'none', 'no company found', '']:
                    print(f"❌ API found no company in title")
                    return 'No Sponsor'
                
                print(f"✅ Successfully extracted company from title: '{company_name}'")
                return company_name
                
            except Exception as e:
                print(f"❌ Error asking API about title: {e}")
                return 'No Sponsor'
        else:
            print(f"❌ No title found")
            return 'No Sponsor'
            
    except Exception as e:
        print(f"❌ Error extracting company from page title: {e}")
        return 'No Sponsor'

def detect_sponsor_from_asterisks(text):
    """
    Detect sponsor from ** patterns in text (common in POLITICO newsletters).
    Looks for patterns like **Company Name** or **A message from Company Name**.
    
    Args:
        text: Email body text to search
    
    Returns:
        str: Sponsor name if found, None otherwise
    """
    if not text or "**" not in text:
        return None
    
    try:
        # Find all ** patterns
        asterisk_pattern = r'\*\*([^*]+)\*\*'
        matches = re.findall(asterisk_pattern, text)
        
        if not matches:
            return None
        
        # Look for sponsor indicators in context around ** patterns
        # Common patterns: "**A message from Company**", "**Presented by Company**", "**Company**"
        for match in matches:
            match_clean = match.strip()
            
            # Skip if it's too short or looks like formatting
            if len(match_clean) < 3:
                continue
            
            # Check if this looks like a company name (not common words)
            # Look for patterns that suggest it's a sponsor mention
            context_before = text[:text.find(f"**{match}**")].lower()[-100:]
            context_after = text[text.find(f"**{match}**") + len(f"**{match}**"):].lower()[:100]
            combined_context = context_before + " " + context_after
            
            # Check for sponsor-related keywords (in multiple languages)
            sponsor_keywords = [
                'message from', 'presented by', 'sponsored by', 'brought to you by',
                'message de', 'présenté par', 'sponsorisé par',  # French
                'nachricht von', 'präsentiert von', 'gesponsert von'  # German
            ]
            
            # If we find sponsor keywords near the ** pattern, it's likely a sponsor
            if any(keyword in combined_context for keyword in sponsor_keywords):
                # Extract company name (might be after "from" or "by")
                for keyword in sponsor_keywords:
                    if keyword in combined_context:
                        # Try to extract the company name from the match
                        # Remove common prefixes
                        company_name = match_clean
                        for prefix in ['a message from', 'presented by', 'sponsored by', 
                                      'message de', 'présenté par', 'sponsorisé par',
                                      'nachricht von', 'präsentiert von', 'gesponsert von']:
                            if prefix.lower() in company_name.lower():
                                company_name = company_name.split(prefix, 1)[-1].strip(' :')
                        
                        if company_name and len(company_name) > 2:
                            return company_name.strip()
                
                # If no prefix found, the match itself might be the company
                return match_clean
        
        # If no sponsor keywords found, check if any ** match looks like a company name
        # (contains capital letters, reasonable length, not common words)
        for match in matches:
            match_clean = match.strip()
            if (len(match_clean) >= 3 and len(match_clean) <= 50 and 
                any(c.isupper() for c in match_clean) and
                match_clean.lower() not in ['a message from', 'presented by', 'sponsored by']):
                # This might be a company name
                return match_clean
        
        return None
    except Exception as e:
        print(f"Error detecting sponsor from asterisks: {e}")
        return None

def detect_sponsor(row):
    """
    Detect sponsor from email content based on source and newsletter type.
    More restrictive logic to avoid false positives and decode URLs to find actual sponsors.
    """
    source = row['source']
    newsletter = row['newsletter']
    clean_body = row['clean_body']
    complete_email_data = row['complete_email_data']
    
    # POLITICO sponsor detection - look for "A message from" or "Presented by" pattern
    if source == 'Politico':
        try:
            # First try "A message from" pattern
            if "A message from" in clean_body:
                sponsor = clean_body.split("A message from")[1].split(':')[0].strip()
                return sponsor
            # Then try "Presented by" pattern
            elif "Presented by" in clean_body:
                sponsor = clean_body.split("Presented by")[1].split("By")[0].strip()
                return sponsor
            # Check for ** patterns (works even after translation)
            # Check both translated and original text if available
            texts_to_check = [clean_body]
            
            # Add original text if available (before translation)
            if 'original_clean_body' in row and pd.notna(row.get('original_clean_body')):
                original_text = str(row['original_clean_body'])
                if original_text and original_text != clean_body:
                    texts_to_check.append(original_text)
            
            # Also check raw HTML if available (might have ** patterns preserved)
            if isinstance(complete_email_data, dict):
                raw_html = extract_raw_html_from_complete_email(complete_email_data)
                if raw_html and "**" in raw_html:
                    # Extract text from HTML to check for ** patterns
                    try:
                        soup = BeautifulSoup(raw_html, 'html.parser')
                        html_text = soup.get_text(separator=' ', strip=True)
                        if html_text and "**" in html_text:
                            texts_to_check.append(html_text)
                    except:
                        pass
            
            for text_to_check in texts_to_check:
                if "**" in text_to_check:
                    sponsor_from_asterisks = detect_sponsor_from_asterisks(text_to_check)
                    if sponsor_from_asterisks:
                        print(f"   Detected sponsor from ** pattern: {sponsor_from_asterisks}")
                        return sponsor_from_asterisks
            
            # No sponsor found
            return 'No Sponsor'
        except Exception as e:
            print(f"Error in POLITICO sponsor detection: {e}")
            return 'No Sponsor'
    
    # Reuters sponsor detection - decode URLs to find actual sponsors
    elif source == 'Reuters':
        if newsletter == "Reuters Tariff Watch":
            try:
                # Extract HTML from complete email data
                raw_html = extract_raw_html_from_complete_email(complete_email_data)
                soup = BeautifulSoup(raw_html, 'html.parser')
                
                link_tag = soup.select_one('html:nth-of-type(1) > body:nth-of-type(1) > table:nth-of-type(1) > tbody:nth-of-type(1) > tr:nth-of-type(1) > td:nth-of-type(1) > table:nth-of-type(7) > tbody:nth-of-type(1) > tr:nth-of-type(1) > td:nth-of-type(1) > table:nth-of-type(1) > tbody:nth-of-type(1) > tr:nth-of-type(1) > td:nth-of-type(1) > table:nth-of-type(1) > tr:nth-of-type(1) > td:nth-of-type(1) > div:nth-of-type(1) > table:nth-of-type(1) > tr:nth-of-type(2) > td:nth-of-type(1) > a:nth-of-type(1)')
                
                if link_tag and 'href' in link_tag.attrs:
                    href = link_tag['href']
                    
                    # Follow redirect to get final URL
                    def follow_redirect(url):
                        try:
                            response = requests.get(url, allow_redirects=True, timeout=10)
                            return response.url  # Final URL after redirect
                        except Exception as e:
                            return f"Request failed: {e}"
                    
                    url = follow_redirect(href)
                    
                    # For Reuters URLs, try to extract company name from the content
                    if 'reuters' in url.lower():
                        try:
                            # Make API call to extract company name from the full URL
                            company_name = extract_company_from_url(url)
                            if company_name and company_name != 'No Sponsor':
                                return company_name
                            else:
                                # Fallback to URL path if API extraction fails
                                return url.split('.com/')[1]
                        except Exception as e:
                            print(f"Error extracting company from URL {url}: {e}")
                            # Fallback to URL path
                            return url.split('.com/')[1]
                    else:
                        return url.split(".")[1].title()
                else:
                    return 'No Sponsor'
            except Exception as e:
                print(f"Error processing Reuters Tariff Watch sponsor: {e}")
                return 'No Sponsor'
        
        elif newsletter == 'Reuters Morning Bid Europe':
            try:
                # Extract HTML from complete email data
                raw_html = extract_raw_html_from_complete_email(complete_email_data)
                soup = BeautifulSoup(raw_html, 'html.parser')
                
                glue_ad_container = soup.find('div', class_='glueletter-ad-begin')
                if glue_ad_container:
                    # Go up to the parent td or table level and search for the ad link
                    ad_section = glue_ad_container.find_parent('td')
                    if ad_section:
                        ad_link = ad_section.find('a', href=True)
                        if ad_link:
                            try:
                                response = requests.get(ad_link['href'], allow_redirects=True, timeout=10)
                                final_url = response.url
                                
                                # Filter out tracking links like 'Liadm'
                                if 'liadm' in final_url.lower():
                                    return 'No Sponsor'
                                
                                # More restrictive domain extraction
                                domain_parts = final_url.split('.')
                                if len(domain_parts) > 1:
                                    domain = domain_parts[1]
                                    # Only return if it's a reasonable company name and not a tracking domain
                                    if (len(domain) < 20 and 
                                        domain.replace('-', '').isalnum() and 
                                        domain.lower() not in ['liadm', 'tracking', 'click']):
                                        # Additional check to ensure it's not Liadm
                                        if domain.lower() != 'liadm':
                                            return domain.title()
                                
                                return 'No Sponsor'
                            except:
                                return 'No Sponsor'
                        else:
                            return 'No Sponsor'
                    else:
                        return 'No Sponsor'
                else:
                    return 'No Sponsor'
            except Exception as e:
                print(f"Error processing Reuters Morning Bid Europe sponsor: {e}")
                return 'No Sponsor'
        
        # Reuters Technology Roundup
        elif newsletter == 'Reuters Technology Roundup':
            try:
                # Extract HTML from complete email data
                raw_html = extract_raw_html_from_complete_email(complete_email_data)
                soup = BeautifulSoup(raw_html, 'html.parser')
                
                # CSS path for the sponsor link in Reuters Technology Roundup
                css_path = "html:nth-of-type(1) > body:nth-of-type(1) > table:nth-of-type(1) > tbody:nth-of-type(1) > tr:nth-of-type(1) > td:nth-of-type(1) > table:nth-of-type(6) > tbody:nth-of-type(1) > tr:nth-of-type(1) > td:nth-of-type(1) > table:nth-of-type(1) > tbody:nth-of-type(1) > tr:nth-of-type(1) > td:nth-of-type(1) > table:nth-of-type(1) > tr:nth-of-type(1) > td:nth-of-type(1) > div:nth-of-type(1) > tr:nth-of-type(1) > table:nth-of-type(1) > tr:nth-of-type(2) > td:nth-of-type(1) > a:nth-of-type(1)"
                
                # Find the link element
                link_element = soup.select_one(css_path)
                
                if link_element and link_element.get('href'):
                    href = link_element['href']
                    
                    # Follow redirect to get final URL
                    def follow_redirect(url):
                        try:
                            response = requests.get(url, allow_redirects=True, timeout=10)
                            return response.url  # Final URL after redirect
                        except Exception as e:
                            return f"Request failed: {e}"
                    
                    url = follow_redirect(href)
                    
                    # For Reuters URLs, try to extract company name from the content
                    if 'reuters' in url.lower():
                        try:
                            # Make API call to extract company name from the full URL
                            company_name = extract_company_from_url(url)
                            if company_name and company_name != 'No Sponsor':
                                return company_name
                            else:
                                # Fallback to URL path if API extraction fails
                                return url.split('.com/')[1]
                        except Exception as e:
                            print(f"Error extracting company from URL {url}: {e}")
                            # Fallback to URL path
                            return url.split('.com/')[1]
                    else:
                        return url.split(".")[1].title()
                else:
                    return 'No Sponsor'
            except Exception as e:
                print(f"Error processing Reuters Technology Roundup sponsor: {e}")
                return 'No Sponsor'

                
        else:
            return 'No Sponsor'
    
    # Default case
    else:
        return 'No Sponsor'

def process_complete_emails():
    """
    Process complete_emails.json and create a cleaned DataFrame with the same structure as the previous pipeline.
    Now implements incremental processing by first loading existing data and only processing new emails.
    """
    print("Processing complete emails from emails/complete_emails.json...")
    
    # FIRST: Load existing processed data to see what's already been processed
    existing_processed_emails = set()
    existing_df = None
    
    if os.path.exists('emails/complete_email_data.csv'):
        try:
            existing_df = pd.read_csv('emails/complete_email_data.csv')
            # Create a set of already processed message IDs for quick lookup
            if 'message_id' in existing_df.columns:
                existing_processed_emails = set(existing_df['message_id'].dropna())
                print(f"📊 Loaded existing data: {len(existing_df)} emails already processed")
                print(f"📊 Found {len(existing_processed_emails)} unique message IDs")
            else:
                print("⚠️  Existing data doesn't have message_id column - will reprocess all emails")
        except Exception as e:
            print(f"⚠️  Could not read existing data: {e} - will reprocess all emails")
    else:
        print("🆕 No existing data found - will process all emails")
    
    # SECOND: Load complete email data
    try:
        with open('emails/complete_emails.json', 'r', encoding='utf-8') as f:
            complete_emails = json.load(f)
        print(f"✅ Loaded {len(complete_emails)} complete emails from JSON")
    except FileNotFoundError:
        print("❌ File emails/complete_emails.json not found. Please run new_email_connection.py first.")
        return None
    except Exception as e:
        print(f"❌ Error loading complete emails: {e}")
        return None
    
    # THIRD: Filter to only new emails (not in existing data)
    new_emails = []
    for email_data in complete_emails:
        message_id = email_data.get('message_id', '')
        if message_id and message_id not in existing_processed_emails:
            new_emails.append(email_data)
    
    if not new_emails:
        print("✅ No new emails to process - all emails are already in complete_email_data.csv!")
        return None
    
    print(f"🆕 Found {len(new_emails)} new emails to process (out of {len(complete_emails)} total)")
    print(f"📈 Processing efficiency: {len(new_emails)}/{len(complete_emails)} = {len(new_emails)/len(complete_emails)*100:.1f}% new emails")
    
    # Initialize lists to store processed data
    processed_data = []
    
    print("\nProcessing new emails...")
    for idx, email_data in enumerate(new_emails):
        if (idx + 1) % 10 == 0:
            print(f"Processed {idx + 1}/{len(new_emails)} new emails...")
        
        try:
            # Extract basic fields from complete email data
            date = email_data.get('date', '')
            sender = email_data.get('sender', '')
            subject = email_data.get('subject', '')
            message_id = email_data.get('message_id', '')
            
            # Extract raw HTML content using the same logic as new_email_connection.py
            raw_html = extract_raw_html_from_complete_email(email_data)
            
            # Process date
            date_received = None
            try:
                # Split the date string and take first 4 parts (day, date, month, year)
                date_parts = date.split(' ', 4)[:4]
                date_string = ' '.join(date_parts)
                datetime_object = datetime.strptime(date_string, "%a, %d %b %Y")
                date_received = datetime_object.date()
            except Exception as e:
                print(f"Warning: Could not parse date '{date}': {str(e)}")
            
            # Extract source information with better handling for POLITICO
            def extract_source(sender):
                if pd.isna(sender) or not sender:
                    return ''
                # Handle POLITICO emails
                if 'POLITICO' in sender.upper():
                    return 'POLITICO'
                # Handle other sources
                try:
                    source = sender.split(' <', 1)[0].strip()
                    # If it's a newsletter name, take the first word
                    if ' ' in source:
                        source = source.split(' ', 1)[0]
                    return source.title()
                except:
                    return ''
            
            source = extract_source(sender)
            newsletter = sender.split(' <', 1)[0].title() if sender else ''
            reference_text = f"{date_received} - [{newsletter}] - {subject}" if date_received else f"{date} - [{newsletter}] - {subject}"
            
            # Clean HTML content
            clean_body = ""
            if raw_html:
                try:
                    first_pass_decode = html.unescape(raw_html)
                    soup = BeautifulSoup(first_pass_decode, 'html.parser')
                    clean_text = soup.get_text(separator=' ', strip=True)
                    clean_body = clean_text
                except Exception as e:
                    print(f"Warning: Could not clean HTML content: {str(e)}")
            
            # Clean headers and footers
            if clean_body.startswith('--- POLITICO'):
                clean_body = clean_body.split(' --- ', 1)[1]
            if source == 'POLITICO':
                clean_body = clean_body.split(' Read More This email was sent', 1)[0]
            
            # Detect language and translate for POLITICO emails
            detected_language = None
            original_subject = subject
            original_clean_body = clean_body
            
            # Define newsletters with known languages (for faster processing, skip detection)
            newsletters_with_known_languages = {
                'playbookparis@politico.eu': 'French',
                'dimanchissime@politico.eu': 'French',
                'berlinplaybook@politico.eu': 'German',
                'leweekly@politico.eu': 'French'
            }
            
            # Check if this is a POLITICO email
            sender_lower = sender.lower() if sender else ''
            is_politico = source == 'Politico' or 'politico' in sender_lower
            
            if is_politico and openai_client and clean_body and len(clean_body.strip()) > 10:
                # Check if we know the language for this newsletter
                known_language = None
                for newsletter_email, language in newsletters_with_known_languages.items():
                    if newsletter_email in sender_lower:
                        known_language = language
                        detected_language = language
                        break
                
                # If we don't know the language, detect it
                if not known_language:
                    print(f"🌐 Detecting language for POLITICO email: {subject[:50]}...")
                    detected_language = detect_language(clean_body, openai_client)
                    if detected_language:
                        print(f"   Detected language: {detected_language}")
                    else:
                        detected_language = 'English'  # Default if detection fails
                        print(f"   Could not detect language, assuming English")
                else:
                    print(f"🌐 Using known language for newsletter: {known_language}")
                
                # Translate if not English
                if detected_language and detected_language.lower() != 'english':
                    print(f"   Translating from {detected_language} to English...")
                    
                    # Translate subject
                    if subject and len(subject.strip()) > 0:
                        subject = translate_text(subject, detected_language, openai_client)
                        print(f"   Subject translated")
                    
                    # Translate body
                    clean_body = translate_text(clean_body, detected_language, openai_client)
                    print(f"   Body translated ({len(clean_body)} chars)")
                    
                    # Update newsletter name to include translation note (only if not already present)
                    if newsletter and "(translated from" not in newsletter:
                        newsletter = f"{newsletter} (translated from {detected_language})"
                        print(f"   Newsletter name updated: {newsletter}")
                else:
                    print(f"   Text is already in English, no translation needed")
                    if not detected_language:
                        detected_language = 'English'
            else:
                # Not a POLITICO email, assume English
                detected_language = 'English'
            
            # Extract URLs from raw HTML
            image_urls, non_image_urls = extract_urls_from_html(raw_html)
            image_urls_str = '; '.join(image_urls) if image_urls else ''
            non_image_urls_str = '; '.join(non_image_urls) if non_image_urls else ''
            
            # Update reference_text with potentially translated newsletter name
            reference_text = f"{date_received} - [{newsletter}] - {subject}" if date_received else f"{date} - [{newsletter}] - {subject}"
            
            # Create processed email entry with complete email data included
            processed_email = {
                'date': date,
                'date_received': date_received,
                'sender': sender,
                'source': source,
                'newsletter': newsletter,
                'reference_text': reference_text,
                'subject': subject,
                'raw_html': raw_html,
                'clean_body': clean_body,
                'image_urls': image_urls_str,
                'non_image_urls': non_image_urls_str,
                'complete_email_data': email_data,  # Include the complete email data as a column
                'message_id': message_id,  # Add message_id for tracking
                'detected_language': detected_language if detected_language else 'English',  # Store detected language
                'original_subject': original_subject if detected_language and detected_language.lower() != 'english' else None,  # Store original if translated
                'original_clean_body': original_clean_body if detected_language and detected_language.lower() != 'english' else None  # Store original if translated
            }
            
            processed_data.append(processed_email)
            
        except Exception as e:
            print(f"Error processing email {idx + 1}: {e}")
            continue
    
    # Create DataFrame
    df = pd.DataFrame(processed_data)
    
    # Ensure all sources are in title case for consistency
    df['source'] = df['source'].str.title()
    df['newsletter'] = df['newsletter'].str.title()
    
    # Sort by date_received
    try:
        # Convert date_received to datetime for proper sorting
        df['date_received'] = pd.to_datetime(df['date_received'])
        df = df.sort_values('date_received', ascending=False)
        # Convert back to date for consistency
        df['date_received'] = df['date_received'].dt.date
    except Exception as e:
        print(f"Could not sort by date_received: {e}")
        # Sort by date string instead
        df = df.sort_values('date', ascending=False)
    
    # Detect sponsors for new emails only
    print(f"\n🔍 Detecting sponsors for {len(df)} new emails...")
    sponsors = []
    for idx, row in df.iterrows():
        if (idx + 1) % 10 == 0:
            print(f"Processing sponsor detection for new email {idx + 1}/{len(df)}...")
        sponsor = detect_sponsor(row)
        sponsors.append(sponsor)
    
    # Add sponsor column to DataFrame
    df['newsletter_sponsor'] = sponsors
    
    print(f"\n✅ Successfully processed {len(df)} new emails")
    print(f"📊 DataFrame shape: {df.shape}")
    print(f"🎯 Sponsors detected: {sum(1 for sponsor in sponsors if sponsor != 'No Sponsor')} out of {len(df)} new emails")
    
    return df

def save_processed_data(df, output_filename='emails/complete_email_data.csv'):
    """
    Save processed data to master CSV file, appending new data to existing data.
    Now uses message_id for proper deduplication and incremental processing.
    """
    # Create emails directory if it doesn't exist
    os.makedirs('emails', exist_ok=True)
    
    # Check if master file exists and load existing data
    existing_df = None
    if os.path.exists(output_filename):
        try:
            existing_df = pd.read_csv(output_filename)
            print(f"📁 Found existing master file with {len(existing_df)} emails")
        except Exception as e:
            print(f"Could not read existing master file: {e}")
    
    # Combine existing and new data
    if existing_df is not None:
        # Use message_id for proper deduplication (more reliable than date+sender+subject)
        if 'message_id' in existing_df.columns and 'message_id' in df.columns:
            # Remove duplicates based on message_id (keep new data over old)
            combined_df = pd.concat([existing_df, df], ignore_index=True)
            combined_df = combined_df.drop_duplicates(subset=['message_id'], keep='last')
            print(f"🔄 Updated master file: {len(existing_df)} existing + {len(df)} new = {len(combined_df)} total emails")
            final_df = combined_df
        else:
            # Fallback to old method if message_id not available
            print("⚠️  message_id not available, using fallback deduplication method")
            df['unique_id'] = df['date'] + '|' + df['sender'] + '|' + df['subject']
            existing_df['unique_id'] = existing_df['date'] + '|' + existing_df['sender'] + '|' + df['subject']
            
            # Remove duplicates (keep new data over old)
            combined_df = pd.concat([existing_df, df], ignore_index=True)
            combined_df = combined_df.drop_duplicates(subset=['unique_id'], keep='last')
            combined_df = combined_df.drop('unique_id', axis=1)
            
            print(f"Updated master file: {len(existing_df)} existing + {len(df)} new = {len(combined_df)} total emails")
            final_df = combined_df
    else:
        print(f"🆕 Creating new master file with {len(df)} emails")
        final_df = df
    
    # Sort by date_received
    try:
        # Convert date_received to datetime for proper sorting
        final_df['date_received'] = pd.to_datetime(final_df['date_received'])
        final_df = final_df.sort_values('date_received', ascending=False)
        # Convert back to date for consistency
        final_df['date_received'] = final_df['date_received'].dt.date
    except Exception as e:
        print(f"Could not sort by date_received: {e}")
        # Sort by date string instead
        final_df = final_df.sort_values('date', ascending=False)
    
    # Drop raw_html column and Save to master CSV
    final_df = final_df.drop(columns=['raw_html'], errors='ignore')
    final_df.to_csv(output_filename, index=False)
    print(f"Master data saved to: {output_filename}")
    
    return output_filename

def main():
    """
    Main function to process complete emails and create cleaned dataset.
    """
    print("Starting complete email processing...")
    
    # Process complete emails
    df = process_complete_emails()
    
    if df is not None and len(df) > 0:
        # Save processed data
        output_file = save_processed_data(df)
        
        # Print summary statistics for new emails
        print("\n📊 Processing Summary (New Emails Only):")
        print(f"   New emails processed: {len(df)}")
        print(f"   Emails with HTML content: {sum(1 for html in df['raw_html'] if html)}")
        print(f"   Emails with URLs: {sum(1 for urls in df['non_image_urls'] if urls)}")
        print(f"   Unique sources: {df['source'].nunique()}")
        print(f"   Date range: {df['date_received'].min()} to {df['date_received'].max()}")
        
        # Show sample of new processed data
        print("\n📋 Sample of new processed data:")
        print(df.head())
        
        print(f"\n✅ Processing complete! New emails added to the main pipeline.")
        print(f"📁 Main dataset: {output_file}")
        
    else:
        print("✅ No new data to process - incremental processing working correctly!")
        print("💡 This means all emails are already in the final exported data.")
        print("   Run new_email_connection.py first if you want to fetch new emails.")

if __name__ == '__main__':
    main() 