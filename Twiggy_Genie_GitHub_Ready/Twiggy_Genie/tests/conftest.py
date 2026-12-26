import sys
import uuid
from pathlib import Path

import httpx2
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.run_eval import start_server  # noqa: E402


@pytest.fixture(scope="session")
def base(tmp_path_factory):
    import os
    os.environ["TG_DB_PATH"] = str(tmp_path_factory.mktemp("db") / "test.db")
    from app import config
    config.LLM_API_KEY = ""
    server, url = start_server()
    yield url
    server.should_exit = True


@pytest.fixture
def make_user(base):
    clients = []

    def make(diet="veg", allergens=(), city="Pune", budget=500):
        client = httpx2.Client(base_url=base, timeout=60, trust_env=False)
        token = client.post("/api/eval/token", json={"diet": diet, "allergens": list(allergens),
                                                     "city": city, "budget": budget}).json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        client.token = token
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.close()


def find_dish(client, name, open_=True, restaurant_id=None):
    """Return (restaurant, dish) for the first dish with this name in Pune."""
    for r in client.get("/api/restaurants", params={"limit": 200}).json():
        if bool(r["is_open"]) != open_ or restaurant_id not in (None, r["id"]):
            continue
        for d in client.get(f"/api/restaurants/{r['id']}/menu").json()["dishes"]:
            if d["name"] == name:
                return r, d
    raise AssertionError(f"no dish {name}")


def add(client, name, quantity=1, **kwargs):
    _, dish = find_dish(client, name, **kwargs)
    return client.post("/api/cart/items", json={"dish_id": dish["id"], "quantity": quantity}), dish


def new_email():
    return f"u{uuid.uuid4().hex[:10]}@example.com"
