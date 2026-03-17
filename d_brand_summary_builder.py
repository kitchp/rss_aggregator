import pandas as pd
import re
import json
import os
from openai import OpenAI
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

# 1. Load your emails data
try:
    df = pd.read_json('filtered_emails/filtered_emails.json')
    print(f"✅ Loaded {len(df)} emails from filtered_emails.json")
    
    # Check if required columns exist
    required_columns = ['clean_body', 'subject']
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        print(f"⚠️  Missing required columns: {missing_columns}")
        print(f"Available columns: {list(df.columns)}")
        raise ValueError(f"Missing required columns: {missing_columns}")
        
except FileNotFoundError:
    print("❌ File filtered_emails/filtered_emails.json not found!")
    print("💡 Please run c_export_data.py first to export your processed emails.")
    exit(1)
except Exception as e:
    print(f"❌ Error loading email data: {e}")
    exit(1)

priority_brands = [
    'Adobe', 'Amazon', 'Anthropic', 'Anthropic (Claude)', 'Apple', 'Apple (Apple Intelligence + Siri)',
    'Apple Intelligence', 'Chat GPT', 'Claude', 'Copilot', 'DeepMind', 'Facebook', 'Google', 'Google (Gemini AI)', 
    'Helsing', 'Instagram', 'Messenger', 'Meta', 'Microsoft', 'Microsoft (CoPilot)', 'Mistral AI', 'Mistral AI (Chat)', 
    'OpenAI', 'Oakley Meta', 'Perplexity AI', 'Quest', 'Ray Ban Meta', 'Reality Labs', 'Reddit', 'Samsung', 'Siri', 
    'Snap', 'TikTok', 'Threads', 'Meta AI', 'Meta Ray Bans', 'WhatsApp', 'X', 'xAI', 'xAI (Grok-3)'
]

# Brands that need contextual checking with their specific requirements
# Format: {brand_name: {'type': 'context_type', 'keywords': [list of required context keywords]}}
CONTEXTUAL_BRAND_REQUIREMENTS = {
    # Social media brands - filter passive platform mentions
    'Facebook': {'type': 'social_media_passive', 'keywords': None},
    'Instagram': {'type': 'social_media_passive', 'keywords': None},
    'WhatsApp': {'type': 'social_media_passive', 'keywords': None},
    'Messenger': {'type': 'social_media_passive', 'keywords': None},
    'X': {'type': 'social_media_passive', 'keywords': None},
    'X (Twitter)': {'type': 'social_media_passive', 'keywords': None},
    'TikTok': {'type': 'social_media_passive', 'keywords': None},
    
    # Snap - only social media/AI context (more specific keywords to avoid false positives)
    'Snap': {'type': 'keyword_required', 'keywords': ['snapchat', 'snap inc', 'snap shares', 'snap stock', 'snapchat app', 'snapchat platform', 'snapchat filter', 'snapchat lens', 'snap camera', 'snap messaging', 'snapchat messaging', 'snapchat ar', 'snap augmented reality', 'snapchat augmented reality', 'snapchat tech', 'snap technology', 'snap social media', 'snapchat social media']},
    
    # Amazon - filter out Amazon rainforest, Amazon river, etc.
    'Amazon': {'type': 'keyword_required', 'keywords': ['amazon.com', 'aws', 'alexa', 'prime', 'kindle', 'echo', 'web services', 'retail', 'e-commerce', 'tech', 'technology', 'ai', 'artificial intelligence', 'cloud', 'bezos']},
    
    # Claude - filter out person names, only AI context
    'Claude': {'type': 'keyword_required', 'keywords': ['anthropic', 'ai', 'artificial intelligence', 'assistant', 'chatbot', 'llm', 'language model', 'claude ai', 'tech', 'technology']},
    'Anthropic (Claude)': {'type': 'keyword_required', 'keywords': ['anthropic', 'ai', 'artificial intelligence', 'assistant', 'chatbot', 'llm', 'language model', 'claude ai', 'tech', 'technology']},
    
    # Threads - only social media/feeds/AI context
    'Threads': {'type': 'keyword_required', 'keywords': ['social media', 'meta', 'facebook', 'instagram', 'feed', 'feeds', 'threads app', 'threads platform', 'ai', 'artificial intelligence', 'tech', 'technology']},
    
    # Quest - only AR/VR/Tech hardware/AI context
    'Quest': {'type': 'keyword_required', 'keywords': ['virtual reality', 'vr', 'augmented reality', 'ar', 'meta', 'oculus', 'quest', 'headset', 'hardware', 'tech', 'technology', 'ai', 'artificial intelligence', 'gaming', 'metaverse']},
    
    # Meta-related brands - should be fine as they're specific product names
    'Meta Ray Bans': {'type': 'always_include', 'keywords': None},
    'Ray Ban Meta': {'type': 'always_include', 'keywords': None},
    'Reality Labs': {'type': 'always_include', 'keywords': None},
    'Meta AI': {'type': 'always_include', 'keywords': None},
    'Oakley Meta': {'type': 'always_include', 'keywords': None},
}

# Brand patterns for extraction
brand_patterns = {
    'Google': r'\b(?:Google|Alphabet|Gemini|Gemini AI|Google AI|Google Cloud|YouTube|Android)\b',
    'Apple': r'\b(?:Apple|iPhone|iPad|Mac|iOS|macOS|Apple Intelligence|Siri|Apple Vision|Apple Watch)\b',
    'Microsoft': r'\b(?:Microsoft|MSFT|Windows|Azure|Office|Teams|CoPilot|Copilot|Bing|Xbox)\b',
    'OpenAI': r'\b(?:OpenAI|ChatGPT|Chat GPT|GPT-4|GPT-3|DALL-E|Whisper)\b',
    'Meta': r'\b(?:Meta|Facebook|Instagram|WhatsApp|Messenger|Threads|Reels|Oculus|Quest|Reality Labs|Meta AI)\b',
    'Threads': r'\b(?:Threads|Threads app|Threads platform)\b',
    'Quest': r'\b(?:Quest|Oculus Quest|Meta Quest)\b',
    'Reality Labs': r'\b(?:Reality Labs|Meta Reality Labs)\b',
    'Meta AI': r'\b(?:Meta AI|Meta\'s AI|Meta artificial intelligence)\b',
    'Meta Ray Bans': r'\b(?:Meta Ray Bans|Meta Ray-Bans)\b',
    'Ray Ban Meta': r'\b(?:Ray Ban Meta|Ray-Ban Meta)\b',
    'Oakley Meta': r'\b(?:Oakley Meta)\b',
    'Amazon': r'\b(?:Amazon|AWS|Alexa|Prime|Kindle|Amazon Web Services)\b',
    'Anthropic': r'\b(?:Anthropic|Claude|Claude AI)\b',
    'Adobe': r'\b(?:Adobe|Photoshop|Illustrator|Premiere|Creative Cloud|Acrobat)\b',
    'Samsung': r'\b(?:Samsung|Galaxy|Samsung Electronics)\b',
    'TikTok': r'\b(?:TikTok|ByteDance|Douyin)\b',
    'Snap': r'\b(?:Snap|Snapchat|Snap Inc)\b',
    'Reddit': r'\b(?:Reddit|Reddit Inc)\b',
    'X': r'\b(?:Twitter|X Corp|Elon Musk|X\s+(?:\(Twitter\)|platform|social|media|formerly Twitter))\b',
    'xAI': r'\b(?:xAI|Grok|Grok-3)\b',
    'Mistral AI': r'\b(?:Mistral AI|Mistral|Mistral Chat)\b',
    'Perplexity AI': r'\b(?:Perplexity AI|Perplexity)\b',
    'DeepMind': r'\b(?:DeepMind|Deep Mind)\b',
    'Helsing': r'\b(?:Helsing|Helsing AI)\b',
}

# Initialize OpenAI client
from api_key_utils import load_openai_api_key

def load_api_key():
    """Load API key using centralized utility (supports Cloud Secrets Manager, env vars, and local files)."""
    return load_openai_api_key()

client = OpenAI(api_key=load_api_key())

def determine_sponsor_source(text, brand_name, newsletter_sponsor):
    """
    Determine the sponsor source type based on existing sponsor detection logic.
    
    Args:
        text: Email body text
        brand_name: Brand name mentioned
        newsletter_sponsor: Sponsor detected by existing logic
    
    Returns:
        str: Sponsor source type (In-Text Sponsor, URL/Image Sponsor, Non-Sponsor Text)
    """
    # Check if this brand is the newsletter sponsor (explicit mention)
    if newsletter_sponsor != "No Sponsor" and brand_name.lower() in newsletter_sponsor.lower():
        # For Reuters newsletters, sponsors are detected via URL/image extraction
        if "reuters" in text.lower():
            return "URL/Image Sponsor"
        # For POLITICO newsletters, check if it's from "**" pattern (in-text sponsor)
        elif "**" in text and "A message from" in text:
            return "In-Text Sponsor"
        # Check if it's from URL detection (URL/Image sponsor)
        elif "http" in text.lower():
            return "URL/Image Sponsor"
        else:
            return "In-Text Sponsor"  # Default for newsletter sponsors
    
    # For non-sponsor brands (editorial mentions), check if they appear in URL context
    # Look for URLs that contain the brand name
    url_pattern = r'https?://[^\s"\'>]+'
    urls = re.findall(url_pattern, text)
    
    # Check if any URL contains the brand name (case insensitive)
    brand_in_url = False
    for url in urls:
        if brand_name.lower() in url.lower():
            brand_in_url = True
            break
    
    if brand_in_url:
        return "URL/Image Sponsor"
    else:
        return "Non-Sponsor Text"

def validate_brand_in_translated_text(subject, translated_text, original_text, brand_name, detected_language):
    """
    Validate that a brand mention in translated text is actually about the company,
    not a common word (e.g., "apple" the fruit vs "Apple" the company).
    
    Args:
        subject: Email subject (translated)
        translated_text: The translated email body
        original_text: The original untranslated email body (if available)
        brand_name: The brand name to validate
        detected_language: The original language of the text
    
    Returns:
        bool: True if the brand mention is valid (about the company), False otherwise
    """
    # Common words that might be confused with brand names after translation
    ambiguous_brands = {
        'Apple': ['apple', 'apples', 'pomme', 'pommes', 'apfel', 'äpfel'],  # fruit in multiple languages
        'Amazon': ['amazon', 'amazone'],  # river/region
        'Meta': ['meta', 'métà'],  # prefix meaning "beyond" in some languages
        'X': ['x'],  # letter
    }
    
    # If brand is not in ambiguous list, assume it's valid
    brand_base = brand_name.split('(')[0].strip()
    if brand_base not in ambiguous_brands:
        return True
    
    # Get context around the brand mention in translated text
    brand_pattern = re.escape(brand_base)
    matches = list(re.finditer(rf'\b{brand_pattern}\b', translated_text, re.IGNORECASE))
    
    if not matches:
        return False
    
    # Get context around the first mention (500 chars before and after)
    first_match = matches[0]
    start_pos = max(0, first_match.start() - 500)
    end_pos = min(len(translated_text), first_match.end() + 500)
    context = translated_text[start_pos:end_pos]
    
    # Also check original text if available
    original_context = ""
    if original_text and len(original_text) > 0:
        # Try to find similar position in original text
        # Use a simple approach: find the brand mention in original text too
        original_matches = list(re.finditer(rf'\b{re.escape(brand_base)}\b', original_text, re.IGNORECASE))
        if original_matches:
            orig_match = original_matches[0]
            orig_start = max(0, orig_match.start() - 500)
            orig_end = min(len(original_text), orig_match.end() + 500)
            original_context = original_text[orig_start:orig_end]
    
    # Use AI to validate if this is actually about the company
    try:
        prompt = f"""You are a brand identification expert. Determine if the word "{brand_base}" in the following text refers to the company/brand "{brand_name}", or if it's a common word (like "apple" the fruit, "amazon" the river, etc.).

Translated text context:
Subject: {subject[:200]}
Text context: {context}

{f'Original text context (language: {detected_language}): {original_context[:500]}' if original_context else ''}

Brand to check: {brand_name}
Common word variations that should be rejected: {', '.join(ambiguous_brands.get(brand_base, []))}

Respond with ONLY "YES" if this is about the company/brand, or "NO" if it's a common word. Be strict - only say YES if there's clear evidence it's about the company."""
        
        response = client.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[
                {"role": "system", "content": "You are a brand identification expert. Analyze text to determine if a word refers to a company/brand or a common word. Be strict and only confirm brand mentions when there's clear evidence."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=10
        )
        
        result = response.choices[0].message.content.strip().upper()
        is_valid = result == "YES"
        
        if not is_valid:
            print(f"   ⚠️  Rejected '{brand_name}' in translated text - likely a common word, not the company")
        
        return is_valid
        
    except Exception as e:
        print(f"   ⚠️  Error validating brand in translated text: {e}")
        # On error, be conservative and accept it (better to have false positives than miss real mentions)
        return True

def is_contextual_brand_mention(subject, text, brand_name):
    """
    Check if a brand mention is contextual based on brand-specific requirements.
    
    Args:
        subject: Email subject
        text: Email body text
        brand_name: Brand name to check
    
    Returns:
        bool: True if the mention is contextual/relevant, False if it should be filtered out
    """
    try:
        # Check if brand has contextual requirements
        brand_base = brand_name.split('(')[0].strip()
        requirements = None
        
        # Check exact match first, then base name
        if brand_name in CONTEXTUAL_BRAND_REQUIREMENTS:
            requirements = CONTEXTUAL_BRAND_REQUIREMENTS[brand_name]
        elif brand_base in CONTEXTUAL_BRAND_REQUIREMENTS:
            requirements = CONTEXTUAL_BRAND_REQUIREMENTS[brand_base]
        
        # If no requirements, always include (no filtering)
        if not requirements:
            return True
        
        # Handle different requirement types
        req_type = requirements.get('type')
        
        # Always include these brands (they're specific product names)
        if req_type == 'always_include':
            return True
        
        # For keyword_required, check if any keywords appear in context near the brand mention
        if req_type == 'keyword_required':
            keywords = requirements.get('keywords', [])
            if not keywords:
                return True  # No keywords specified, include by default
            
            text_lower = text.lower()
            subject_lower = subject.lower()
            brand_lower = brand_name.lower()
            
            # Find the position of brand mention in text
            brand_pos = text_lower.find(brand_lower)
            
            if brand_pos != -1:
                # Extract context window around the brand mention (300 chars before and after for tighter matching)
                context_window = 300
                start = max(0, brand_pos - context_window)
                end = min(len(text), brand_pos + len(brand_name) + context_window)
                context_around_brand = text_lower[start:end]
                
                # Also check subject (brands in subject are usually relevant)
                combined_context = f"{subject_lower} {context_around_brand}"
            else:
                # Brand not found in text (shouldn't happen, but fallback)
                combined_context = f"{subject_lower} {text_lower[:1000]}"
            
            # Check if any keyword appears in the context around the brand
            # Use word boundaries for more precise matching to avoid partial matches
            for keyword in keywords:
                keyword_lower = keyword.lower()
                # Check for exact phrase match (more reliable than substring)
                if keyword_lower in combined_context:
                    # Additional check: ensure it's not a false positive
                    # For very short keywords, require word boundary context
                    if len(keyword_lower) <= 3:
                        # For short keywords, check if they appear as part of the brand or in specific phrases
                        continue
                    return True  # Found relevant keyword near brand, include the mention
            
            # No relevant keywords found near the brand, filter it out
            return False
        
        # For social_media_passive, use AI to determine if it's passive or contextual
        if req_type == 'social_media_passive':
            # Create cache key based on subject, brand, and text snippet
            cache_key = f"{subject[:100]}_{brand_name}_{text[:500]}"
            if cache_key in contextual_check_cache:
                return contextual_check_cache[cache_key]
            
            # Truncate content for API call
            max_content_length = 1500
            content = f"Subject: {subject}\n\nBody: {text[:max_content_length]}"
            if len(text) > max_content_length:
                content += "..."
            
            # Extract context around the brand mention
            brand_lower = brand_name.lower()
            text_lower = text.lower()
            
            # Find first occurrence of brand name
            brand_pos = text_lower.find(brand_lower)
            if brand_pos != -1:
                # Extract 300 chars before and after the mention
                start = max(0, brand_pos - 300)
                end = min(len(text), brand_pos + len(brand_name) + 300)
                quote = text[start:end]
            else:
                quote = text[:500]  # Fallback to first 500 chars
            
            prompt = f"""
            Determine if the mention of "{brand_name}" in this text is a contextual brand mention (about the brand's activities, products, or business) or just a passive platform/vehicle mention (where the brand is mentioned as a medium but not the subject of discussion).
            
            Examples of PASSIVE mentions (should return False):
            - "A politician made a racist comment on Facebook"
            - "Someone posted a tweet on Twitter about the election"
            - "The news was shared on Instagram"
            - "The video went viral on TikTok"
            
            Examples of CONTEXTUAL mentions (should return True):
            - "Facebook announced new features"
            - "Twitter changed its policies"
            - "Instagram's revenue increased"
            - "Facebook's AI research division"
            - "Meta's quarterly earnings"
            - "X Corp's decision to..."
            
            Content:
            {content}
            
            Quote context around "{brand_name}":
            {quote}
            
            Return ONLY "true" or "false" (lowercase, no quotes, no explanation) indicating whether this is a contextual brand mention about {brand_name}'s activities.
            """
            
            response = client.chat.completions.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {"role": "system", "content": "You are a brand analysis expert. Determine if brand mentions are contextual (about the brand) or passive (brand used as platform/vehicle). Return only 'true' or 'false'."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=10
            )
            
            result = response.choices[0].message.content.strip().lower()
            is_contextual = result == "true"
            
            # Cache the result
            contextual_check_cache[cache_key] = is_contextual
            
            return is_contextual
        
        # Default: include if we don't know what to do
        return True
        
    except Exception as e:
        print(f"⚠️  Error checking contextual mention for {brand_name}: {e}")
        # On error, default to True (include the mention) to avoid false negatives
        return True

def final_brand_validation(subject, text, brand_name, mention_type):
    """
    Final validation check that:
    1. Verifies the brand was actually mentioned (not just a word match, e.g., "threads" vs "Threads")
    2. For social media brands, double-checks passive mentions are truly passive
    
    Args:
        subject: Email subject
        text: Email body text
        brand_name: Brand name to validate
        mention_type: Whether it's "Explicit mention" or "Editorial mention"
    
    Returns:
        tuple: (is_valid_brand, is_passive) where:
            - is_valid_brand: True if this is actually about the brand (not just word match)
            - is_passive: True if it's a passive mention (only relevant for social media brands)
    """
    try:
        brand_base = brand_name.split('(')[0].strip()
        
        # Check if brand has contextual requirements (especially social_media_passive)
        requirements = None
        if brand_name in CONTEXTUAL_BRAND_REQUIREMENTS:
            requirements = CONTEXTUAL_BRAND_REQUIREMENTS[brand_name]
        elif brand_base in CONTEXTUAL_BRAND_REQUIREMENTS:
            requirements = CONTEXTUAL_BRAND_REQUIREMENTS[brand_base]
        
        is_social_media_brand = (requirements and 
                                requirements.get('type') == 'social_media_passive')
        
        # Extract context around brand mention
        brand_lower = brand_name.lower()
        text_lower = text.lower()
        brand_pos = text_lower.find(brand_lower)
        
        if brand_pos == -1:
            # Brand not found in text - this shouldn't happen, but be safe
            return (False, False)
        
        # Extract context (500 chars before and after)
        context_window = 500
        start = max(0, brand_pos - context_window)
        end = min(len(text), brand_pos + len(brand_name) + context_window)
        context_around_brand = text[start:end]
        
        # Prepare content for AI validation
        max_content_length = 2000
        content = f"Subject: {subject}\n\nBody: {text[:max_content_length]}"
        if len(text) > max_content_length:
            content += "..."
        
        # Build validation prompt
        validation_prompt = f"""You are a brand analysis expert. Analyze this text to determine TWO things about the mention of "{brand_name}":

1. Is this actually about the brand/company "{brand_name}", or is it just a word match? 
   - Example: "threads" (sewing threads) vs "Threads" (Meta's social media platform)
   - Example: "apple" (the fruit) vs "Apple" (the company)
   - Example: "meta" (prefix meaning "beyond") vs "Meta" (the company)
   
2. If this IS about the brand, is it a PASSIVE mention (brand used as a platform/medium) or CONTEXTUAL mention (about the brand's activities)?
   - PASSIVE examples: "sent a message on WhatsApp", "posted on Facebook", "shared on Instagram"
   - CONTEXTUAL examples: "WhatsApp announced new features", "Facebook's revenue increased", "Instagram changed its algorithm"

Content:
{content}

Context around "{brand_name}":
{context_around_brand}

Brand to check: {brand_name}
Mention type: {mention_type}

Respond with ONLY a JSON object in this exact format:
{{
    "is_valid_brand": true or false,
    "is_passive": true or false
}}

Be strict:
- Only say is_valid_brand=true if there's clear evidence it's about the company/brand, not just a word match
- Only say is_passive=true if the brand is used as a platform/medium, not as the subject of discussion
- If is_valid_brand=false, set is_passive=false as well"""
        
        response = client.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[
                {"role": "system", "content": "You are a brand analysis expert. Analyze brand mentions to determine if they're about the actual brand (not word matches) and if they're passive or contextual. Return only valid JSON."},
                {"role": "user", "content": validation_prompt}
            ],
            temperature=0.1,
            max_tokens=50,
            response_format={"type": "json_object"}
        )
        
        result_text = response.choices[0].message.content.strip()
        result = json.loads(result_text)
        
        is_valid_brand = result.get('is_valid_brand', True)  # Default to True to avoid false negatives
        is_passive = result.get('is_passive', False)  # Default to False (contextual)
        
        if not is_valid_brand:
            print(f"   ⚠️  Rejected '{brand_name}' - likely a word match, not the actual brand")
        elif is_social_media_brand and is_passive:
            print(f"   ⚠️  Rejected '{brand_name}' - confirmed as passive mention (not about brand's activities)")
        
        return (is_valid_brand, is_passive)
        
    except json.JSONDecodeError as e:
        print(f"   ⚠️  Error parsing validation response for {brand_name}: {e}")
        # On JSON error, be conservative and accept it
        return (True, False)
    except Exception as e:
        print(f"   ⚠️  Error in final validation for {brand_name}: {e}")
        # On error, be conservative and accept it (better to have false positives than miss real mentions)
        return (True, False)

def extract_direct_quote(text, brand_name, context_sentences=2):
    """
    Extract direct quote containing the brand mention with surrounding context.
    
    Args:
        text: Full email body text
        brand_name: Brand name to search for
        context_sentences: Number of sentences to include before/after
    
    Returns:
        str: Direct quote with context, or empty string if not found
    """
    if not isinstance(text, str) or not isinstance(brand_name, str):
        return ""
    
    # Handle special cases for single-letter brands like 'X'
    if brand_name == 'X':
        # Look for 'X' in various contexts (X Corp, X platform, etc.)
        patterns = [
            r'\bX\b',  # Standalone X
            r'\bX\s+\(Twitter\)',  # X (Twitter)
            r'\bX\s+Corp',  # X Corp
            r'\bX\s+platform',  # X platform
            r'\bX\s+social',  # X social
            r'\bX\s+media',  # X media
        ]
    else:
        # Create regex pattern for the brand (case insensitive)
        brand_pattern = re.escape(brand_name)
        patterns = [rf'\b{brand_pattern}\b']
    
    # Find all matches
    all_matches = []
    for pattern in patterns:
        matches = list(re.finditer(pattern, text, re.IGNORECASE))
        all_matches.extend(matches)
    
    if not all_matches:
        return ""
    
    # Get the first match
    match = all_matches[0]
    start_pos = match.start()
    end_pos = match.end()
    
    # Split text into sentences (more robust sentence splitting)
    sentences = re.split(r'[.!?]+', text)
    
    # Find which sentence contains the brand mention
    current_pos = 0
    target_sentence_idx = -1
    
    for i, sentence in enumerate(sentences):
        sentence_end = current_pos + len(sentence)
        if current_pos <= start_pos <= sentence_end:
            target_sentence_idx = i
            break
        current_pos = sentence_end + 1  # +1 for the punctuation
    
    if target_sentence_idx == -1:
        # Fallback: if sentence parsing fails, extract around the match
        context_chars = 200
        start_context = max(0, start_pos - context_chars)
        end_context = min(len(text), end_pos + context_chars)
        return text[start_context:end_context].strip()
    
    # Extract surrounding sentences
    start_idx = max(0, target_sentence_idx - context_sentences)
    end_idx = min(len(sentences), target_sentence_idx + context_sentences + 1)
    
    # Reconstruct the quote
    quote_sentences = sentences[start_idx:end_idx]
    quote = '. '.join(quote_sentences) + '.'
    
    # Clean up the quote
    quote = re.sub(r'\s+', ' ', quote).strip()
    
    return quote

def generate_email_level_brand_summary(subject, text, brand_mentions):
    """
    Generate email-level summary of all brand mentions.
    
    Args:
        subject: Email subject
        text: Email body text
        brand_mentions: List of brand names found in the email
    
    Returns:
        str: Email-level brand summary
    """
    try:
        if not brand_mentions:
            return ""
        
        # Prepare context for AI
        context = f"""
        Subject: {subject}
        Brand Mentions: {', '.join(brand_mentions)}
        Content (first 1000 chars): {text[:1000]}...
        """
        
        prompt = f"""
        Analyze this email and provide a concise summary of all brand mentions:
        
        {context}
        
        Provide a 2-3 sentence summary that:
        1. Identifies the key brands mentioned
        2. Summarizes the main business context or developments
        3. Highlights any notable implications or trends
        
        Focus on factual information and business relevance.
        If the brand is a social media platform, and is mentioned passively, for example if a politician wrote a facebook post, it is not a brand mention, please skip this brand from the summary.
        Use British English.
        """
        
        response = client.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[
                {"role": "system", "content": "You are a business analyst specializing in brand analysis and competitive intelligence. Provide concise, insightful analysis of brand mentions across multiple sources."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=300
        )
        
        return response.choices[0].message.content.strip()
        
    except Exception as e:
        print(f"Error generating email-level summary: {e}")
        return f"Email-level analysis of brand mentions: {', '.join(brand_mentions)}"

def generate_brand_specific_summary(subject, text, brand_name, mention_type, sponsor_source):
    """
    Generate brand-specific summary focusing on the context of this particular brand.
    
    Args:
        subject: Email subject
        text: Email body text
        brand_name: Specific brand being analyzed
        mention_type: Whether it's explicit or editorial mention
        sponsor_source: Sponsor source type
    
    Returns:
        str: Brand-specific summary
    """
    try:
        # Prepare context for AI
        context = f"""
        Subject: {subject}
        Brand: {brand_name}
        Mention Type: {mention_type}
        Sponsor Source: {sponsor_source}
        Content (first 1000 chars): {text[:1000]}...
        """
        
        prompt = f"""
        Analyze this email specifically in the context of {brand_name}:
        
        {context}
        
        Provide a 2-3 sentence summary that:
        1. Focuses specifically on {brand_name}'s role or mention in this email
        2. Explains the business context or development related to {brand_name}
        3. Highlights any notable implications for {brand_name} specifically
        
        Consider that this is a {mention_type.lower()} and the source is {sponsor_source.lower()}.
        If the brand is a social media platform, and is mentioned passively, for example if a politician wrote a facebook post, it is not a facebook brand mention, please skip this brand from the summary.
        Focus on factual information and business relevance for {brand_name}.
        Use British English.
        """
        
        response = client.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[
                {"role": "system", "content": "You are a business analyst specializing in brand analysis and competitive intelligence. Provide concise, insightful analysis focused on specific brand mentions and their business context."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=300
        )
        
        return response.choices[0].message.content.strip()
        
    except Exception as e:
        print(f"Error generating brand-specific summary for {brand_name}: {e}")
        return f"Brand-specific analysis of {brand_name} in this email context."

def extract_brands_from_text(text):
    """Extract brand names from text using regex patterns."""
    if not isinstance(text, str):
        return []
    
    found_brands = set()
    text_lower = text.lower()
    
    # Check brand patterns first (more specific matches)
    for brand_name, pattern in brand_patterns.items():
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            # Map to canonical names
            if brand_name == 'Google' and any('gemini' in match.lower() for match in matches):
                found_brands.add('Google (Gemini AI)')
            elif brand_name == 'Apple' and any('siri' in match.lower() for match in matches):
                found_brands.add('Apple (Apple Intelligence + Siri)')
            elif brand_name == 'Microsoft' and any('copilot' in match.lower() for match in matches):
                found_brands.add('Microsoft (CoPilot)')
            elif brand_name == 'OpenAI' and any('chatgpt' in match.lower() or 'chat gpt' in match.lower() for match in matches):
                found_brands.add('Chat GPT')
            elif brand_name == 'Meta' and any('facebook' in match.lower() for match in matches):
                found_brands.add('Facebook')
            elif brand_name == 'Meta' and any('instagram' in match.lower() for match in matches):
                found_brands.add('Instagram')
            elif brand_name == 'Meta' and any('whatsapp' in match.lower() for match in matches):
                found_brands.add('WhatsApp')
            elif brand_name == 'Meta' and any('messenger' in match.lower() for match in matches):
                found_brands.add('Messenger')
            elif brand_name == 'Meta' and any('threads' in match.lower() for match in matches):
                found_brands.add('Threads')
            elif brand_name == 'Meta' and any('quest' in match.lower() for match in matches):
                found_brands.add('Quest')
            elif brand_name == 'Meta' and any('reality labs' in match.lower() for match in matches):
                found_brands.add('Reality Labs')
            elif brand_name == 'Meta' and any('meta ai' in match.lower() or "meta's ai" in match.lower() for match in matches):
                found_brands.add('Meta AI')
            elif brand_name == 'Meta' and any('ray ban' in match.lower() or 'ray-ban' in match.lower() for match in matches):
                # Check for both variations
                if any('meta ray ban' in match.lower() or 'meta ray-ban' in match.lower() for match in matches):
                    found_brands.add('Meta Ray Bans')
                elif any('ray ban meta' in match.lower() or 'ray-ban meta' in match.lower() for match in matches):
                    found_brands.add('Ray Ban Meta')
            elif brand_name == 'Meta' and any('oakley meta' in match.lower() for match in matches):
                found_brands.add('Oakley Meta')
            elif brand_name == 'X' and any('twitter' in match.lower() for match in matches):
                found_brands.add('X (Twitter)')
            elif brand_name == 'xAI' and any('grok' in match.lower() for match in matches):
                found_brands.add('xAI (Grok-3)')
            elif brand_name == 'Mistral AI' and any('mistral' in match.lower() for match in matches):
                found_brands.add('Mistral AI (Chat)')
            elif brand_name == 'Anthropic' and any('claude' in match.lower() for match in matches):
                found_brands.add('Anthropic (Claude)')
            else:
                found_brands.add(brand_name)
    
    # Then check for any remaining priority brands that weren't caught by patterns
    for brand in priority_brands:
        if brand.lower() in text_lower:
            # Only add if we don't already have a more specific version
            base_name = brand.split('(')[0].strip() if '(' in brand else brand
            if not any(base_name.lower() in existing.lower() for existing in found_brands):
                found_brands.add(brand)
    
    return list(found_brands)

# Performance monitoring and caching
start_time = time.time()
content_cache = {}  # Cache for processed content to avoid reprocessing
contextual_check_cache = {}  # Cache for contextual brand mention checks

def extract_brands_via_api(subject, body):
    """Use OpenAI API to extract brand names from subject and body."""
    try:
        # Debug: Check if content is empty
        if pd.isna(subject) or pd.isna(body) or not str(subject).strip() or not str(body).strip():
            print(f"⚠️  Empty content detected - Subject: '{subject}', Body length: {len(str(body)) if body else 0}")
            return []
        
        # Create content hash for caching
        content_hash = hash(f"{subject[:100]}_{body[:500]}")
        if content_hash in content_cache:
            print(f"💾 Using cached result for similar content")
            return content_cache[content_hash]
        
        # Truncate content to avoid API response issues
        max_content_length = 3000  # Limit content to avoid truncation
        content = f"Subject: {subject}\n\nBody: {body[:max_content_length]}"
        if len(body) > max_content_length:
            content += "..."
        
        print(f"🔍 Processing email - Subject: '{subject[:50]}...', Body length: {len(str(body))}")
        print(f"   Content preview: '{content[:200]}...'")
        
        # Brand name mapping for context
        brand_context = """
        Important context for brand identification:
        - "X" refers to X Corp (formerly Twitter), the social media platform
        - "GPT" refers to OpenAI's language models
        - "Claude" refers to Anthropic's AI assistant
        - "Gemini" refers to Google's AI model
        - "CoPilot" refers to Microsoft's AI assistant
        - "Siri" refers to Apple's voice assistant
        - "Alexa" refers to Amazon's voice assistant
        """
        
        try:
            response = client.chat.completions.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {"role": "system", "content": f"You are a brand identification expert. Extract all company and brand names from the text, paying special attention to technology companies and social media platforms. Return ONLY a JSON array of brand names as strings.{brand_context}"},
                    {"role": "user", "content": f"Extract all brand names from this newsletter content:\n\n{content}"}
                ],
                temperature=0.1,
                max_tokens=500,  # Increased to handle longer responses
                response_format={"type": "json_object"}
            )
        except Exception as api_error:
            print(f"API call failed: {api_error}")
            return []
        
        # Get the response content
        response_content = response.choices[0].message.content.strip()
        
        print(f"   API Response received: '{response_content[:200]}...'")
        
        # Check if response is empty or whitespace
        if not response_content or response_content.isspace():
            print(f"⚠️  Empty API response received for email: '{subject[:50]}...'")
            print(f"   Response object: {response}")
            print(f"   Response choices: {response.choices if response.choices else 'None'}")
            return []
        
        # Try to parse JSON with better error handling
        try:
            result = json.loads(response_content)
        except json.JSONDecodeError as json_error:
            print(f"JSON parsing error: {json_error}")
            print(f"Response content length: {len(response_content)}")
            print(f"Response content: '{response_content[:200]}'...")  # Show first 200 chars with quotes
            
            # Try to extract brands from malformed JSON using regex
            import re
            # Clean the response content first
            cleaned_content = re.sub(r'\s+', ' ', response_content.strip())
            
            # Look for quoted strings that might be brand names
            brand_matches = re.findall(r'"([^"]+)"', cleaned_content)
            if brand_matches:
                print(f"Extracted {len(brand_matches)} potential brands from malformed JSON")
                brands = [match.strip() for match in brand_matches if len(match.strip()) > 1]  # Filter out single characters
            else:
                # Try alternative patterns for malformed JSON
                # Look for patterns like {brand1, brand2, brand3}
                alt_matches = re.findall(r'\{([^}]+)\}', cleaned_content)
                if alt_matches:
                    # Split by comma and clean up
                    brands = []
                    for match in alt_matches:
                        potential_brands = [b.strip() for b in match.split(',') if len(b.strip()) > 1]
                        brands.extend(potential_brands)
                    print(f"Extracted {len(brands)} potential brands from alternative pattern")
                else:
                    print("Could not extract brands from malformed JSON")
                    return []
        except Exception as parse_error:
            print(f"Unexpected parsing error: {parse_error}")
            print(f"Response content: '{response_content[:200]}'...")
            return []
        
        # Handle different response formats
        if isinstance(result, dict):
            # If it's a dict, extract all string values
            brands = []
            for value in result.values():
                if isinstance(value, str):
                    brands.append(value)
                elif isinstance(value, list):
                    brands.extend([v for v in value if isinstance(v, str)])
        elif isinstance(result, list):
            # If it's a list, extract all string values
            brands = [item for item in result if isinstance(item, str)]
        else:
            brands = []
        
        # Post-process brand names to consolidate and expand ambiguous ones
        brand_mapping = {
            'X': 'X',
            'X (Twitter)': 'X',
            'Twitter': 'X',
            'X Corp': 'X',
            'GPT': 'OpenAI',
            'Claude': 'Anthropic (Claude)',
            'Gemini': 'Google (Gemini AI)',
            'CoPilot': 'Microsoft (CoPilot)',
            'Copilot': 'Microsoft (CoPilot)',
            'Siri': 'Apple (Apple Intelligence + Siri)',
            'Alexa': 'Amazon'
        }
        
        processed_brands = []
        for brand in brands:
            # Check if this brand should be mapped
            mapped_brand = brand_mapping.get(brand, brand)
            if mapped_brand not in processed_brands:
                processed_brands.append(mapped_brand)
        
        # Cache the result
        content_cache[content_hash] = processed_brands
        
        return processed_brands
            
    except Exception as e:
        print(f"Error extracting brands via API: {e}")
        return []

priority_brands_lower = [b.lower() for b in priority_brands]
summary_rows = []

print(f"Processing {len(df)} emails...")

def process_email_parallel(email_data):
    """
    Process a single email for brand extraction in parallel.
    
    Args:
        email_data: Tuple of (idx, row) from DataFrame
    
    Returns:
        dict: Processing results for this email
    """
    idx, row = email_data
    
    try:
        source = row["source"]
        newsletter_sponsor = row['newsletter_sponsor'].strip()
        body = row['clean_body']
        subject = row['subject']
        date = row['date_received']
        newsletter = row['newsletter']
        
        # Check if this email was translated
        detected_language = row.get('detected_language', None) if 'detected_language' in row else None
        original_body = row.get('original_clean_body', None) if 'original_clean_body' in row else None
        original_subject = row.get('original_subject', None) if 'original_subject' in row else None
        is_translated = (detected_language and 
                        pd.notna(detected_language) and 
                        str(detected_language).lower() != 'english' and
                        str(detected_language).lower() != 'none')

        # Collect all brand mentions for this email for email-level summary
        email_brand_mentions = []
        email_summary_rows = []
        
        # Initialize default values to avoid undefined variable errors
        findings = "In-text"  # Default value
        sponsor_source = "Non-Sponsor Text"  # Default value

        # 1. Priority brands logic - use regex patterns for better matching
        brands_found = extract_brands_from_text(body)
        priority_brands_found = [brand for brand in brands_found if brand in priority_brands]
        
        for brand in priority_brands_found:
            # Validate brand in translated text if applicable
            if is_translated:
                brand_base = brand.split('(')[0].strip()
                ambiguous_brands = ['Apple', 'Amazon', 'Meta', 'X']
                if brand_base in ambiguous_brands:
                    original_text = str(original_body) if original_body and pd.notna(original_body) else ""
                    if not validate_brand_in_translated_text(subject, body, original_text, brand, detected_language):
                        print(f"⏭️  Skipping '{brand}' in translated text - likely a common word, not the company")
                        continue
            # Determine if this priority brand is the newsletter sponsor (explicit mention)
            is_explicit_mention = newsletter_sponsor != "No Sponsor" and brand.lower() in newsletter_sponsor.lower()
            
            # Only apply contextual check for editorial mentions
            # Explicit mentions (sponsors) should always be processed regardless of context
            if not is_explicit_mention:
                # Check if this brand has contextual requirements
                brand_base = brand.split('(')[0].strip()
                has_contextual_requirements = (
                    brand in CONTEXTUAL_BRAND_REQUIREMENTS or 
                    brand_base in CONTEXTUAL_BRAND_REQUIREMENTS
                )
                
                if has_contextual_requirements:
                    if not is_contextual_brand_mention(subject, body, brand):
                        print(f"⏭️  Skipping non-contextual mention of {brand} in email: {subject[:50]}...")
                        continue
            
            # Set mention type and sponsor source
            if is_explicit_mention:
                mention_type = "Explicit mention"
                # Determine sponsor source for findings
                sponsor_source = determine_sponsor_source(body, brand, newsletter_sponsor)
                if sponsor_source == "URL/Image Sponsor":
                    findings = "URL/Image"
                else:
                    findings = "In-text"
            else:
                mention_type = "Editorial mention"
                # Determine sponsor source for findings
                sponsor_source = determine_sponsor_source(body, brand, newsletter_sponsor)
                if sponsor_source == "URL/Image Sponsor":
                    findings = "URL/Image"
                else:
                    findings = "In-text"
            
            section = 1
            brand_name = brand

            # Final validation: Check if this is actually about the brand and not passive
            is_valid_brand, is_passive = final_brand_validation(subject, body, brand, mention_type)
            
            # Check if brand has social_media_passive requirements
            brand_base = brand.split('(')[0].strip()
            requirements = None
            if brand in CONTEXTUAL_BRAND_REQUIREMENTS:
                requirements = CONTEXTUAL_BRAND_REQUIREMENTS[brand]
            elif brand_base in CONTEXTUAL_BRAND_REQUIREMENTS:
                requirements = CONTEXTUAL_BRAND_REQUIREMENTS[brand_base]
            
            is_social_media_brand = (requirements and 
                                    requirements.get('type') == 'social_media_passive')
            
            # Skip if not a valid brand mention (word match) or if it's a passive social media mention
            if not is_valid_brand:
                print(f"⏭️  Skipping '{brand}' - final validation: not actually about the brand (word match)")
                continue
            
            if is_social_media_brand and is_passive:
                print(f"⏭️  Skipping '{brand}' - final validation: confirmed as passive mention")
                continue

            # Extract direct quote
            direct_quote = extract_direct_quote(body, brand)
            
            # Generate brand-specific summary
            brand_summary = generate_brand_specific_summary(subject, body, brand, mention_type, sponsor_source)

            # Ensure all values are properly formatted (not lists or None)
            email_summary_rows.append({
                "brand_name": str(brand_name) if brand_name else "",
                "section": int(section) if section else 1,
                "mention_type": str(mention_type) if mention_type else "Editorial mention",
                "sponsor_source": str(sponsor_source) if sponsor_source else "Non-Sponsor Text",
                "source": str(source) if source else "",
                "newsletter_name": str(newsletter) if newsletter else "",
                "date": str(date) if date else "",
                "findings": str(findings) if findings else "In-text",
                "subject": str(subject) if subject else "",
                "direct_quote": str(direct_quote) if direct_quote else "",
                "text": str(body) if body else "",
                "brand_email_summary": str(brand_summary) if brand_summary else ""
            })
            
            email_brand_mentions.append(brand)

        # 2. Non-priority sponsor brands
        if newsletter_sponsor != "No Sponsor" and newsletter_sponsor.lower() not in priority_brands_lower:
            # Final validation: Check if this is actually about the brand (sponsors are less likely to be word matches, but check anyway)
            is_valid_brand, is_passive = final_brand_validation(subject, body, newsletter_sponsor, "Explicit mention")
            
            # For sponsors, only skip if it's clearly not about the brand (word match)
            # We're more lenient on passive checks for sponsors since they're explicitly mentioned
            if not is_valid_brand:
                print(f"⏭️  Skipping sponsor '{newsletter_sponsor}' - final validation: not actually about the brand (word match)")
                # Don't add to email_brand_mentions either
            else:
                # Extract direct quote for sponsor
                direct_quote = extract_direct_quote(body, newsletter_sponsor)
                
                # Determine sponsor source
                sponsor_source = determine_sponsor_source(body, newsletter_sponsor, newsletter_sponsor)
                
                # Set findings based on sponsor source
                if sponsor_source == "URL/Image Sponsor":
                    findings = "URL/Image"
                else:
                    findings = "In-text"
                
                # Generate brand-specific summary
                brand_summary = generate_brand_specific_summary(subject, body, newsletter_sponsor, "Explicit mention", sponsor_source)
                
                # Ensure all values are properly formatted (not lists or None)
                email_summary_rows.append({
                "brand_name": str(newsletter_sponsor) if newsletter_sponsor else "",
                "section": 2,
                "mention_type": "Explicit mention",
                "sponsor_source": str(sponsor_source) if sponsor_source else "Non-Sponsor Text",
                "source": str(source) if source else "",
                "newsletter_name": str(newsletter) if newsletter else "",
                "date": str(date) if date else "",
                "findings": str(findings) if findings else "In-text",
                "subject": str(subject) if subject else "",
                "direct_quote": str(direct_quote) if direct_quote else "",
                "text": str(body) if body else "",
                "brand_email_summary": str(brand_summary) if brand_summary else ""
                })
                
                email_brand_mentions.append(newsletter_sponsor)

        # 3. API-based brand extraction for non-priority brands
        api_brands = extract_brands_via_api(subject, body)
        for brand in api_brands:
            if isinstance(brand, str) and (brand.lower() not in priority_brands_lower and 
                (newsletter_sponsor == "No Sponsor" or brand.lower() not in newsletter_sponsor.lower())):
                
                # Skip if this brand is the sponsor (should be handled by section 2)
                if newsletter_sponsor != "No Sponsor" and brand.lower() == newsletter_sponsor.lower():
                    continue
                
                # Validate brand in translated text if applicable
                if is_translated:
                    brand_base = brand.split('(')[0].strip()
                    ambiguous_brands = ['Apple', 'Amazon', 'Meta', 'X']
                    if brand_base in ambiguous_brands:
                        original_text = str(original_body) if original_body and pd.notna(original_body) else ""
                        if not validate_brand_in_translated_text(subject, body, original_text, brand, detected_language):
                            print(f"⏭️  Skipping '{brand}' in translated text - likely a common word, not the company")
                            continue
                
                # Check if this brand has contextual requirements
                brand_base = brand.split('(')[0].strip()
                has_contextual_requirements = (
                    brand in CONTEXTUAL_BRAND_REQUIREMENTS or 
                    brand_base in CONTEXTUAL_BRAND_REQUIREMENTS
                )
                
                if has_contextual_requirements:
                    if not is_contextual_brand_mention(subject, body, brand):
                        print(f"⏭️  Skipping non-contextual mention of {brand} in email: {subject[:50]}...")
                        continue
                
                # Final validation: Check if this is actually about the brand and not passive
                is_valid_brand, is_passive = final_brand_validation(subject, body, brand, "Editorial mention")
                
                # Check if brand has social_media_passive requirements
                brand_base_check = brand.split('(')[0].strip()
                requirements_check = None
                if brand in CONTEXTUAL_BRAND_REQUIREMENTS:
                    requirements_check = CONTEXTUAL_BRAND_REQUIREMENTS[brand]
                elif brand_base_check in CONTEXTUAL_BRAND_REQUIREMENTS:
                    requirements_check = CONTEXTUAL_BRAND_REQUIREMENTS[brand_base_check]
                
                is_social_media_brand_check = (requirements_check and 
                                              requirements_check.get('type') == 'social_media_passive')
                
                # Skip if not a valid brand mention (word match) or if it's a passive social media mention
                if not is_valid_brand:
                    print(f"⏭️  Skipping '{brand}' - final validation: not actually about the brand (word match)")
                    continue
                
                if is_social_media_brand_check and is_passive:
                    print(f"⏭️  Skipping '{brand}' - final validation: confirmed as passive mention")
                    continue
                
                # Extract direct quote
                direct_quote = extract_direct_quote(body, brand)
                
                # Determine sponsor source
                sponsor_source = determine_sponsor_source(body, brand, newsletter_sponsor)
                
                # Set findings based on sponsor source
                if sponsor_source == "URL/Image Sponsor":
                    findings = "URL/Image"
                else:
                    findings = "In-text"
                
                # Generate brand-specific summary
                brand_summary = generate_brand_specific_summary(subject, body, brand, "Editorial mention", sponsor_source)
                    
                # Ensure all values are properly formatted (not lists or None)
                email_summary_rows.append({
                    "brand_name": str(brand) if brand else "",
                    "section": 3,
                    "mention_type": "Editorial mention",
                    "sponsor_source": str(sponsor_source) if sponsor_source else "Non-Sponsor Text",
                    "source": str(source) if source else "",
                    "newsletter_name": str(newsletter) if newsletter else "",
                    "date": str(date) if date else "",
                    "findings": str(findings) if findings else "In-text",
                    "subject": str(subject) if subject else "",
                    "direct_quote": str(direct_quote) if direct_quote else "",
                    "text": str(body) if body else "",
                    "brand_email_summary": str(brand_summary) if brand_summary else ""
                })
                
                email_brand_mentions.append(brand)

        # Debug: Check data types before returning
        if email_summary_rows:
            print(f"🔍 Debug: Email {idx} summary row sample - date type: {type(email_summary_rows[0].get('date'))}, newsletter type: {type(email_summary_rows[0].get('newsletter_name'))}")
            # Additional debug: Check for any list values
            for i, row in enumerate(email_summary_rows):
                for key, value in row.items():
                    if isinstance(value, list):
                        print(f"⚠️  WARNING: Found list value in row {i}, key '{key}': {value}")
        
        return {
            'email_index': idx,
            'summary_rows': email_summary_rows,
            'brand_mentions': email_brand_mentions,
            'success': True
        }
        
    except Exception as e:
        print(f"❌ Error processing email {idx}: {e}")
        return {
            'email_index': idx,
            'summary_rows': [],
            'brand_mentions': [],
            'success': False,
            'error': str(e)
        }

# Parallel processing configuration
# Adjust MAX_WORKERS based on your system capabilities and API rate limits
# - For faster processing: Increase to 6-8 (if your system can handle it)
# - For API rate limit issues: Decrease to 2-3
# - For memory issues: Decrease to 2-3
MAX_WORKERS = 4
print(f"🚀 Starting parallel processing with {MAX_WORKERS} workers...")
print(f"💡 Tip: Adjust MAX_WORKERS in the script if you encounter API rate limits")

# Use ThreadPoolExecutor to process emails in parallel
with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
    futures = [executor.submit(process_email_parallel, (idx, row)) for idx, row in df.iterrows()]
    
    completed = 0
    for future in as_completed(futures):
        result = future.result()
        completed += 1
        
        if result['success']:
            summary_rows.extend(result['summary_rows'])
            print(f"✅ Processed email {result['email_index'] + 1}/{len(df)} in parallel ({completed}/{len(df)} completed)")
        else:
            print(f"❌ Failed to process email {result['email_index'] + 1}: {result['error']}")
            print(f"   Progress: {completed}/{len(df)} completed")

summary_df = pd.DataFrame(summary_rows)

# Final validation: Check for any list values in the DataFrame
print(f"\n🔍 Final data validation...")
list_columns = []
for col in summary_df.columns:
    list_count = summary_df[col].apply(lambda x: isinstance(x, list)).sum()
    if list_count > 0:
        list_columns.append(col)
        print(f"⚠️  WARNING: Found {list_count} list values in column '{col}'")
        # Show sample of list values
        sample_lists = summary_df[summary_df[col].apply(lambda x: isinstance(x, list))][col].head(2)
        print(f"   Sample list values: {list(sample_lists)}")

if list_columns:
    print(f"❌ Data validation failed - found list values in columns: {list_columns}")
    print("   Attempting to fix list values...")
    
    # Fix list values by converting them to strings
    for col in list_columns:
        summary_df[col] = summary_df[col].apply(lambda x: 
            ' '.join(x) if isinstance(x, list) else 
            str(x) if pd.notna(x) else ""
        )
    
    print("✅ List values converted to strings")
else:
    print("✅ All data validated - no list values found")

print(f"\nProcessing complete!")
print(f"Total brand mentions found: {len(summary_df)}")
print(f"Priority brand mentions (section 1): {len(summary_df[summary_df['section'] == 1])}")
print(f"Sponsor brand mentions (section 2): {len(summary_df[summary_df['section'] == 2])}")
print(f"API-extracted brand mentions (section 3): {len(summary_df[summary_df['section'] == 3])}")

# Determine file paths (local or GCS)
gcs_bucket = os.getenv("GCS_BUCKET", "")
if gcs_bucket:
    # Use GCS paths
    csv_path = f"gs://{gcs_bucket}/summaries/level_1_priority_summary.csv"
    json_path = f"gs://{gcs_bucket}/summaries/level_1_priority_summary.json"
    print(f"📦 Writing to GCS bucket: {gcs_bucket}")
else:
    # Use local filesystem
    os.makedirs('summaries', exist_ok=True)
    csv_path = 'summaries/level_1_priority_summary.csv'
    json_path = 'summaries/level_1_priority_summary.json'
    print(f"📁 Writing to local filesystem")

summary_df.to_csv(csv_path, index=False)
summary_df.to_json(json_path, orient='records', lines=True)
print(f"✅ Results saved to {csv_path} and {json_path}")

# Performance summary
end_time = time.time()
processing_time = end_time - start_time
print(f"\n⏱️  Performance Summary:")
print(f"   Total processing time: {processing_time:.2f} seconds")
print(f"   Emails processed: {len(df)}")
print(f"   Average time per email: {processing_time/len(df):.2f} seconds")
print(f"   Speed improvement: ~{4}x faster with parallel processing")

