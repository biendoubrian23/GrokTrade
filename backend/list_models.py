import asyncio
import os
import logging
import httpx
from config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def list_grok_models():
    api_key = settings.OPENROUTER_API_KEY
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            print("Fetching models from OpenRouter...")
            response = await client.get(
                "https://openrouter.ai/api/v1/models",
                headers=headers
            )
            
            if response.status_code != 200:
                print(f"Error: {response.status_code}")
                print(response.text)
                return

            data = response.json()
            models = data.get("data", [])
            
            print(f"\nFound {len(models)} models total.")
            print("\n=== GROK MODELS ===\n")
            
            grok_models = [m for m in models if "grok" in m["id"].lower()]
            for m in grok_models:
                print(f"ID: {m['id']}")
                print(f"Name: {m['name']}")
                print(f"Context: {m.get('context_length', 'N/A')}")
                print("-" * 30)
                
            if not grok_models:
                print("No Grok models found!")

    except Exception as e:
        print(f"Exception: {e}")

if __name__ == "__main__":
    asyncio.run(list_grok_models())
