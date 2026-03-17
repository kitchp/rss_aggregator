import os
import openai
from pathlib import Path

# Load API key from file
def load_api_key():
    key_file = Path("openai/phikitch.txt")
    if key_file.exists():
        with open(key_file, 'r') as f:
            return f.read().strip()
    else:
        raise FileNotFoundError("API key file not found")

# Initialize OpenAI client
def init_openai_client():
    api_key = load_api_key()
    openai.api_key = api_key
    return openai

# Basic text completion
def generate_text(prompt, model="gpt-3.5-turbo", max_tokens=150):
    client = init_openai_client()
    
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "user", "content": prompt}
            ],
            max_tokens=max_tokens
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"Error: {e}")
        return None

# Example usage
if __name__ == "__main__":
    # Test the API
    prompt = "Hello! Can you tell me a short joke?"
    response = generate_text(prompt)
    
    if response:
        print("OpenAI Response:")
        print(response)
    else:
        print("Failed to get response from OpenAI API") 