import openai
from pathlib import Path

def load_api_key():
    key_file = Path("openai/phikitch.txt")
    if key_file.exists():
        with open(key_file, 'r') as f:
            return f.read().strip()
    else:
        raise FileNotFoundError("API key file not found")

def list_available_models():
    # Initialize OpenAI client
    api_key = load_api_key()
    openai.api_key = api_key
    
    try:
        # Get list of available models
        models = openai.models.list()
        
        print("Available OpenAI Models:")
        print("=" * 50)
        
        # Filter and display models
        for model in models.data:
            # Only show models that are available for use
            if hasattr(model, 'id'):
                print(f"Model ID: {model.id}")
                if hasattr(model, 'created'):
                    print(f"Created: {model.created}")
                if hasattr(model, 'owned_by'):
                    print(f"Owned by: {model.owned_by}")
                print("-" * 30)
        
        # Also show a summary of common models
        print("\nCommon Model Categories:")
        print("=" * 30)
        
        gpt_models = [m.id for m in models.data if 'gpt' in m.id.lower()]
        if gpt_models:
            print("GPT Models:")
            for model in sorted(gpt_models):
                print(f"  - {model}")
        
        embedding_models = [m.id for m in models.data if 'embedding' in m.id.lower() or 'text-embedding' in m.id.lower()]
        if embedding_models:
            print("\nEmbedding Models:")
            for model in sorted(embedding_models):
                print(f"  - {model}")
        
        whisper_models = [m.id for m in models.data if 'whisper' in m.id.lower()]
        if whisper_models:
            print("\nWhisper Models:")
            for model in sorted(whisper_models):
                print(f"  - {model}")
        
        dalle_models = [m.id for m in models.data if 'dall' in m.id.lower()]
        if dalle_models:
            print("\nDALL-E Models:")
            for model in sorted(dalle_models):
                print(f"  - {model}")
                
    except Exception as e:
        print(f"Error fetching models: {e}")

if __name__ == "__main__":
    list_available_models() 