import os
import json
from api_call import hierarchical_summarization  # Assuming this is where it's defined

def generate_summary():
    """Generate summary using the hierarchical summarization process"""
    print("\nGenerating summary using hierarchical summarization...")
    try:
        # Updated path
        processed_emails_path = 'filtered_emails/filtered_emails.json'
        if not os.path.exists(processed_emails_path):
            print(f"❌ Processed emails file not found: {processed_emails_path}")
            print("Please run the export step first.")
            return False
        
        with open(processed_emails_path, 'r') as f:
            emails_data = json.load(f)
        
        print(f"✅ Loaded {len(emails_data)} emails from filtered_emails.json")
        
        # Build structure expected by summarization function
        emails = {}
        for i, email_data in enumerate(emails_data):
            email_id = f"email_{i+1}"
            emails[email_id] = {
                'date': email_data.get('date_received', ''),
                'date_received': email_data.get('date_received', ''),
                'source': email_data.get('source', ''),
                'sender': "",  # Not present in new structure
                'subject': email_data.get('subject', ''),
                'body_html': email_data.get('clean_body', ''),
                'raw_html': email_data.get('clean_body', ''),
                'sponsorship': email_data.get('newsletter_sponsor', 'No Sponsor'),
                'image_urls': [],
                'non_image_urls': []
            }
        
        print(f"📊 Emails with sponsors: {sum(1 for email in emails.values() if email.get('sponsorship') and email.get('sponsorship') != 'No Sponsor')}")
        
        # Summary prompt
        brief = """You are an AI assistant generating a weekly competitive intelligence summary from newsletter content.

Please produce the following structured output based on the "subject" and "clean_body" keys in the input data:

Executive Summary / Key Findings
Provide a concise topline summary focused only on the presence of priority brands.
For each brand mentioned, include:
- Brand name (MUST use the exact full name from the data)
- Type of mention: explicit, implicit, or editorial
- Source (e.g. POLITICO, Reuters, etc.)
Format this as a bullet list or short table.
Do not include thematic or editorial commentary.

—

Brand Mentions
Present a structured table with the following columns:
- Brand Name
- Type of Mention (explicit, implicit, editorial)
- Findings (brief, factual summary of the mention)

Sort the table in the following order:
- Priority brands first (see list below)
- Within each group, sort by type of mention: explicit → implicit → editorial
Remove any references to themes.

—

Sources
List only the factual newsletter names and dates used to generate the above insights.
Do not include analysis or summary — just reference material.

Priority brands are: Google (Gemini AI), Apple (Apple Intelligence + Siri), OpenAI (Chat GPT), Microsoft (CoPilot), Anthropic (Claude), Mistral AI (Chat), Helsing, Perplexity AI, DeepMind, Adobe, Amazon, Samsung, xAI (Grok-3), TikTok, Snap, Reddit, X (Twitter), Meta, Instagram, WhatsApp, Messenger, Facebook

Content to analyze:
Subject: {subject}
Body: {clean_body}"""

        # Generate summary
        final_summary = hierarchical_summarization(emails, brief)
        
        # Save result
        os.makedirs('filtered_emails', exist_ok=True)
        with open('filtered_emails/final_summary.json', 'w') as f:
            json.dump(final_summary, f, indent=2)
        
        print("✅ Final summary saved to filtered_emails/final_summary.json")
        return True
        
    except Exception as e:
        print(f"❌ Error during summary generation: {str(e)}")
        import traceback
        print("\nFull error traceback:")
        print(traceback.format_exc())
        return False

if __name__ == "__main__":
    generate_summary()
