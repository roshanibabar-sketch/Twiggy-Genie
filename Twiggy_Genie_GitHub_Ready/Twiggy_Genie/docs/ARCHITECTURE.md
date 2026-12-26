# Architecture

    Browser (static/) --fetch--> REST API (app/main.py) ----> commerce.py --> SQLite
                                   |  /api/chat                  ^
                                   v                             |
                                agent.py --MCP client, HTTP--> /mcp (mcp_server.py)
    External MCP clients ------------------------------------> /mcp

- `commerce.py` is the only place that changes carts and orders, so REST, MCP and chat share the same rules.
- `safety.py` holds diet and allergen rules. They fail closed when data is missing.
- The assistant calls every food tool through MCP with the signed-in user's token.
- Confirmations: random ID, stored with user, hash of (restaurant, address, items, prices, total) and expiry;
  consumed inside an exclusive SQLite transaction, so it works only once.
- Deterministic parser first. With an LLM key, only unrecognised messages go to the model, which gets
  search, menu and cart tools. It never gets place_order or cancel_order, and descriptions are stripped.
- The LLM keeps no conversation history between messages.
