import requests

from agent.llm import load_cloudflare_auth_token

ACCOUNT_ID = "xyz"  # Replace with your Cloudflare account ID
AUTH_TOKEN = load_cloudflare_auth_token()

if not AUTH_TOKEN:
    raise SystemExit("Set CLOUDFLARE_AUTH_TOKEN in the environment or project .env file.")

prompt = "Tell me all about PEP-8"
response = requests.post(
    f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run/@cf/qwen/qwen3.8-27b",
    headers={"Authorization": f"Bearer {AUTH_TOKEN}"},
    json={
        "messages": [
            {"role": "system", "content": "You are a friendly assistant"},
            {"role": "user", "content": "how earth rotates?"},
        ]
    },
    timeout=60,
)
response.raise_for_status()
print(response.json())
