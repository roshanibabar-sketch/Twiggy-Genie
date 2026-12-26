"""Connect to the running server with a real MCP client: python scripts/mcp_demo.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import anyio  # noqa: E402
import httpx2  # noqa: E402

from app.agent import mcp_client  # noqa: E402

BASE = "http://127.0.0.1:8000"


async def main():
    token = httpx2.post(f"{BASE}/api/eval/token", json={"diet": "veg", "allergens": ["peanuts"],
                        "city": "Pune", "budget": 500}, trust_env=False).json()["access_token"]
    async with mcp_client(f"{BASE}/mcp", token) as client:
        print("Tools:", ", ".join(t.name for t in (await client.list_tools()).tools))
        found = (await client.call_tool("search_restaurants", {"cuisine": "Italian", "limit": 3})).structured_content
        for r in found["data"]:
            print(f"  {r['name']}  rating {r['rating']}")


anyio.run(main)
