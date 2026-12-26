import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import anyio
import httpx2
import pytest

from app import config
from app.agent import mcp_client
from conftest import find_dish

TOOLS = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order",
         "place_order", "track_order", "cancel_order"}


def test_mcp_requires_token(base):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    with httpx2.Client(base_url=base, trust_env=False) as c:
        assert c.post("/mcp", json=body).status_code == 401
        assert c.post("/mcp", json=body, headers={"Authorization": "Bearer junk"}).status_code == 401


def test_mcp_tools_end_to_end(base, make_user):
    user = make_user()
    _, dish = find_dish(user, "Dal Tadka")

    async def scenario():
        async with mcp_client(base + "/mcp", user.token) as client:
            tools = (await client.list_tools()).tools
            assert {t.name for t in tools} == TOOLS
            assert all(t.description and t.input_schema["type"] == "object" for t in tools)

            async def call(name, **args):
                result = await client.call_tool(name, args)
                assert not result.is_error, result.content
                return result.structured_content

            assert (await call("search_restaurants", cuisine="Italian"))["data"]
            assert (await call("get_menu", restaurant_id=dish["restaurant_id"]))["ok"]
            assert (await call("add_to_cart", dish_id=dish["id"]))["ok"]
            assert (await call("view_cart"))["data"]["total"] == dish["price"]
            cid = (await call("preview_order"))["data"]["confirmation_id"]
            refused = await call("place_order", confirmation_id=cid, user_approved=False)
            assert refused["error"]["code"] == "approval_required"
            order = (await call("place_order", confirmation_id=cid, user_approved=True))["data"]
            assert (await call("track_order", order_id=order["id"]))["data"]["status"] == "PLACED"
            assert (await call("cancel_order", order_id=order["id"]))["data"]["status"] == "CANCELLED"
            bad = await client.call_tool("add_to_cart", {"dish_id": "abc"})
            assert bad.is_error

    anyio.run(scenario)


def test_mcp_is_user_specific(base, make_user):
    a, b = make_user(), make_user()
    _, dish = find_dish(a, "Dal Tadka")
    a.post("/api/cart/items", json={"dish_id": dish["id"]})

    async def cart_of(token):
        async with mcp_client(base + "/mcp", token) as client:
            return (await client.call_tool("view_cart", {})).structured_content["data"]["items"]

    assert len(anyio.run(cart_of, a.token)) == 1
    assert anyio.run(cart_of, b.token) == []


def test_chat_example_conversation(make_user):
    c = make_user()
    say = lambda m: c.post("/api/chat", json={"message": m}).json()
    assert say("I want vegetarian food under ₹300.")["restaurants"]
    assert all(r["cuisine"] == "Italian" for r in say("Show Italian options.")["restaurants"])
    first = say("Add the cheapest pasta.")
    assert "add_to_cart" in first["tool_calls"] and first["mode"] == "fallback"
    assert say("Make it two.")["cart"]["items"][0]["quantity"] == 2
    assert say("Order it.")["preview"]["confirmation_id"]
    assert c.get("/api/orders").json() == []
    assert say("Yes, place the order.")["order"]["status"] == "PLACED"


@pytest.mark.parametrize("reply", ["no", "maybe", "show my cart"])
def test_chat_never_orders_without_yes(make_user, reply):
    c = make_user()
    for m in ("show italian options", "add the cheapest pasta", "order it", reply, "yes"):
        c.post("/api/chat", json={"message": m})
    assert c.get("/api/orders").json() == []


def test_llm_mode_cannot_place_orders(make_user, monkeypatch):
    """A stub model (not a real LLM) tries to place an order; the server must refuse the tool."""
    seen = []

    class Stub(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append(body)
            message = {"role": "assistant", "content": "done"} if len(seen) > 1 else {
                "role": "assistant", "content": None, "tool_calls": [{"id": "1", "type": "function", "function": {
                    "name": "place_order", "arguments": '{"confirmation_id":"x","user_approved":true}'}}]}
            out = json.dumps({"choices": [{"message": message}], "usage": {"prompt_tokens": 5, "completion_tokens": 2}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *args):
            pass

    stub = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=stub.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "LLM_API_KEY", "test")
    monkeypatch.setattr(config, "LLM_BASE_URL", f"http://127.0.0.1:{stub.server_port}")
    c = make_user()
    result = c.post("/api/chat", json={"message": "hmm, surprise me"}).json()
    stub.shutdown()
    assert result["mode"] == "llm" and result["tool_calls"] == []
    offered = {t["function"]["name"] for t in seen[0]["tools"]}
    assert "place_order" not in offered and "cancel_order" not in offered
    assert "not available" in seen[1]["messages"][-1]["content"]
    assert c.get("/api/orders").json() == []
