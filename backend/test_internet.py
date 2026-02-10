import asyncio
import logging
from services.grok_service import GrokService

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_internet_access():
    print("Initializing GrokService...")
    grok = GrokService()
    
    print(f"Testing model: {grok.model}")
    print("Sending query about recent news...")
    
    # Prompt specifically challenging the knowledge cutoff
    prompt = "What are the top 3 global news headlines from the last 24 hours? Please include specific details and dates."
    
    try:
        # We'll use a direct call similar to get_stock_recommendations to test raw prompt capability
        # But since we want to test the configuration, we can use the private client method or just instantiate a similar request
        # For simplicity, let's just use the existing method `get_stock_recommendations` but we can't easily change the prompt there without modifying code.
        # So we'll verify by implementing a small ad-hoc request here using the service's credentials.
        
        import httpx
        
        headers = grok.headers
        payload = {
            "model": grok.model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "plugins": [{"id": "web"}],
            "max_tokens": 1000,
            "temperature": 0.7
        }
        
        print("Sending request to OpenRouter...")
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload
            )
            
            if response.status_code != 200:
                print(f"Error: {response.status_code}")
                print(response.text)
                return

            data = response.json()
            if "choices" in data and len(data["choices"]) > 0:
                content = data["choices"][0]["message"]["content"]
                print("\n=== GROK RESPONSE ===\n")
                print(content)
                print("\n=====================\n")
                
                # Simple heuristc: check if it mentions dates from 2025/2026 or "today"
                if "2025" in content or "2026" in content or "today" in content.lower():
                     print("✅ SUCCESS: Response seems recent.")
                else:
                     print("⚠️ WARNING: Response might be outdated.")
            else:
                print("No content in response")
                
    except Exception as e:
        print(f"Exception: {e}")

if __name__ == "__main__":
    asyncio.run(test_internet_access())
