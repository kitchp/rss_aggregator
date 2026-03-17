import requests
from bs4 import BeautifulSoup
import re
from openai import OpenAI
from api_key_utils import load_openai_api_key

def load_api_key():
    """Load API key using centralized utility (supports Cloud Secrets Manager, env vars, and local files)."""
    return load_openai_api_key()

def extract_company_from_url_api(sponsor_string):
    """Original API extraction function"""
    try:
        print(f"🔍 Attempting to extract company from string: {sponsor_string}")
        client = OpenAI(api_key=load_api_key())
        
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
            return 'No Sponsor'
        print(f"✅ Successfully extracted company: '{company_names}'")
        return company_names
    except Exception as e:
        print(f"❌ Error extracting company from string '{sponsor_string}': {e}")
        return 'No Sponsor'

def extract_company_from_html_xpath(url):
    """New fallback logic: extract company name from specific XPath position"""
    try:
        print(f"🌐 Fetching HTML from URL: {url}")
        response = requests.get(url, allow_redirects=True, timeout=10)
        response.raise_for_status()
        
        print(f"📄 Parsing HTML content...")
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Try to find the element at the specified XPath position
        # /html/body/div[1]/div[1]/div/div[2]/div/div[2]/div[1]/a
        # This translates to: body > div:nth-child(1) > div:nth-child(1) > div > div:nth-child(2) > div > div:nth-child(2) > div:nth-child(1) > a
        
        print(f"🔍 Looking for element at XPath position...")
        
        # Method 1: Try CSS selector equivalent
        css_selector = "body > div:nth-child(1) > div:nth-child(1) > div > div:nth-child(2) > div > div:nth-child(2) > div:nth-child(1) > a"
        element = soup.select_one(css_selector)
        
        if element:
            print(f"✅ Found element with CSS selector: {element}")
            text_content = element.get_text(strip=True)
            href = element.get('href', '')
            print(f"📝 Text content: '{text_content}'")
            print(f"🔗 Href: '{href}'")
            return text_content if text_content else href
        
        # Method 2: Try to find any link with company-like text
        print(f"🔍 CSS selector failed, trying alternative approach...")
        links = soup.find_all('a', href=True)
        
        for link in links:
            text = link.get_text(strip=True)
            href = link.get('href', '')
            
            # Look for links that might contain company names
            if (len(text) > 2 and len(text) < 50 and 
                not text.lower() in ['click here', 'read more', 'learn more', 'subscribe', 'sign up'] and
                any(char.isupper() for char in text)):
                
                print(f"🔍 Potential company link found: '{text}' -> '{href}'")
                
                # If it's an external link, try to extract domain
                if href.startswith('http') and not url.split('.')[1] in href:
                    domain = href.split('.')[1] if len(href.split('.')) > 1 else href
                    print(f"🌐 Extracted domain: '{domain}'")
                    return domain.title()
                else:
                    return text
        
        print(f"❌ No suitable company link found")
        return 'No Sponsor'
        
    except Exception as e:
        print(f"❌ Error extracting company from HTML: {e}")
        return 'No Sponsor'

def test_fallback_logic(url, sponsor_string):
    """Test the complete fallback logic"""
    print(f"\n{'='*60}")
    print(f"TESTING FALLBACK LOGIC")
    print(f"{'='*60}")
    print(f"URL: {url}")
    print(f"Sponsor string: {sponsor_string}")
    
    # Step 1: Try API extraction
    print(f"\n📋 STEP 1: API Extraction")
    api_result = extract_company_from_url_api(sponsor_string)
    
    # Step 2: If API fails, try HTML XPath extraction
    if api_result == 'No Sponsor':
        print(f"\n🌐 STEP 2: HTML XPath Extraction (Fallback)")
        html_result = extract_company_from_html_xpath(url)
        final_result = html_result
    else:
        print(f"\n✅ API extraction successful, no fallback needed")
        final_result = api_result
    
    print(f"\n📊 FINAL RESULT: '{final_result}'")
    return final_result

# Test cases
if __name__ == "__main__":
    # Test case 1: Reuters URL
    test_url_1 = "https://www.reuters.com/technology/apple-iphone-launch-2024"
    sponsor_string_1 = "technology/apple-iphone-launch-2024"
    
    # Test case 2: Another URL (you can replace with actual test URLs)
    test_url_2 = "https://example.com/sponsor-page"
    sponsor_string_2 = "sponsor-page"
    
    print("🧪 Testing Fallback Logic")
    print("=" * 60)
    
    result_1 = test_fallback_logic(test_url_1, sponsor_string_1)
    result_2 = test_fallback_logic(test_url_2, sponsor_string_2)
    
    print(f"\n📋 SUMMARY:")
    print(f"Test 1: {result_1}")
    print(f"Test 2: {result_2}") 