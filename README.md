# Twiggy Genie — AI-first food ordering using MCP

A browser web app with a REST API and a real MCP server. All data is **synthetic demo data**, not organizer data.

> **Stack note:** this build uses **Starlette** (the framework FastAPI is built on) and Python's **sqlite3**.
> It does **not** use FastAPI or SQLAlchemy. See `docs/KNOWN_LIMITATIONS.md` before submitting.

## Run (Windows 11)
Double-click `run.bat`. The first run needs internet to install packages. The browser opens at http://127.0.0.1:8000

Manual (PowerShell, in this folder):

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m app.main

## MCP
Endpoint `http://127.0.0.1:8000/mcp` (Streamable HTTP, same process as the website, no second server needed).
Send `Authorization: Bearer <token>`. Get a token from `POST /api/eval/token`.
With the server running, in a second terminal: `.\.venv\Scripts\python.exe scripts\mcp_demo.py`

## Test and evaluate
    .\.venv\Scripts\python.exe -m pytest
    .\.venv\Scripts\python.exe scripts\run_eval.py

## Import the competition dataset (stop the server first)
    .\.venv\Scripts\python.exe scripts\import_dataset.py data.json --replace
    .\.venv\Scripts\python.exe scripts\import_dataset.py restaurants.csv dishes.csv --replace

Restaurant columns: `id,name,city,cuisine,rating,eta_minutes,is_open,pure_veg,description`
Dish columns: `restaurant_id,name,price,diet,ingredients,allergens,description` (lists separated by `;`, write `none` for no allergens).
If the organizer uses other column names, add them to the `pick(...)` calls in the importer.

## Optional AI model
Copy `.env.example` to `.env` and set `LLM_API_KEY`. Without it the assistant runs in labelled fallback mode.

## If port 8000 is busy
    $env:PORT=8010; .\.venv\Scripts\python.exe -m app.main
