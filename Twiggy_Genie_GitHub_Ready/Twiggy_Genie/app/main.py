"""Web application: REST API, static website and the /mcp endpoint in one server."""
import contextlib
import json

from pydantic import ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import agent, commerce, config, schemas, security, seed
from .db import init_db, tx
from .mcp_server import create_mcp

STATIC = config.ROOT / "static"


def error(code: str, message: str, status: int) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def token_of(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    return token if scheme.lower() == "bearer" else ""


def api(handler, auth: bool = True, body=None):
    """Wrap a handler with authentication, validation and uniform errors."""
    async def endpoint(request: Request):
        user_id = security.user_id_from_token(token_of(request)) if token_of(request) else None
        if auth and user_id is None:
            return error("unauthorized", "Please log in", 401)
        try:
            data = None
            if body:
                if "application/json" not in request.headers.get("content-type", ""):
                    return error("bad_request", "Send JSON", 415)
                data = body.model_validate(await request.json())
            result = handler(request, user_id, data)
            if hasattr(result, "__await__"):
                result = await result
            return JSONResponse(result)
        except commerce.CommerceError as exc:
            return error(exc.code, exc.message, exc.status)
        except ValidationError as exc:
            first = exc.errors()[0]
            return error("invalid_input", f"{'.'.join(map(str, first['loc']))}: {first['msg']}", 422)
        except (json.JSONDecodeError, ValueError):
            return error("bad_request", "Invalid request", 400)
    return endpoint


# ---------- handlers ----------
def signup(request, _, data):
    user_id = commerce.create_user(data.model_dump())
    return {"token": security.make_token(user_id), "user": commerce.get_user(user_id)}


def login(request, _, data):
    with tx() as db:
        row = db.execute("SELECT id,password_hash FROM users WHERE email=?", (data.email.lower(),)).fetchone()
    if not row or not security.check_password(data.password, row["password_hash"]):
        raise commerce.CommerceError("bad_login", "Wrong email or password", 401)
    return {"token": security.make_token(row["id"]), "user": commerce.get_user(row["id"])}


def eval_token(request, _, data):
    if not config.EVAL_API_ENABLED:
        raise commerce.CommerceError("disabled", "Evaluation API is disabled", 403)
    import secrets
    user_id = commerce.create_user({
        "name": "Evaluator", "email": f"eval-{secrets.token_hex(8)}@eval.local",
        "password": secrets.token_urlsafe(18), "address": f"Evaluation Desk, {data.city}",
        "city": data.city, "diet": data.diet, "allergies": data.allergens, "budget": data.budget})
    return {"access_token": security.make_token(user_id), "token_type": "bearer", "user_id": user_id}


def restaurants(request, user_id, _):
    q = request.query_params
    flag = lambda k: q.get(k, "") in ("1", "true")
    return commerce.search_restaurants(
        user_id, q.get("city", ""), q.get("cuisine", ""), q.get("query", ""), int(q.get("max_price") or 0),
        float(q.get("min_rating") or 0), int(q.get("max_eta") or 0), flag("vegetarian_only"),
        flag("open_only"), int(q.get("limit") or 48))


async def chat(request, user_id, data):
    port = request.scope["server"][1]
    return await agent.chat(user_id, token_of(request), data.message, f"http://127.0.0.1:{port}/mcp")


def path_int(request, name="id") -> int:
    return int(request.path_params[name])


def create_app() -> Starlette:
    init_db()
    seed.seed()
    mcp = create_mcp()
    mcp_app = mcp.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True)

    @contextlib.asynccontextmanager
    async def lifespan(app):
        async with mcp.session_manager.run():
            yield

    routes = [
        Route("/", lambda r: FileResponse(STATIC / "index.html")),
        Route("/api/health", api(lambda r, u, d: {"status": "ok", "assistant": "llm" if config.LLM_API_KEY else "fallback"}, auth=False)),
        Route("/api/meta", api(lambda r, u, d: commerce.meta(), auth=False)),
        Route("/api/auth/signup", api(signup, False, schemas.Signup), methods=["POST"]),
        Route("/api/auth/login", api(login, False, schemas.Login), methods=["POST"]),
        Route("/api/eval/token", api(eval_token, False, schemas.EvalToken), methods=["POST"]),
        Route("/api/profile", api(lambda r, u, d: commerce.get_user(u))),
        Route("/api/profile", api(lambda r, u, d: commerce.update_profile(u, d.model_dump()), body=schemas.Profile), methods=["PUT"]),
        Route("/api/restaurants", api(restaurants, auth=False)),
        Route("/api/restaurants/{id:int}/menu", api(lambda r, u, d: commerce.get_menu(path_int(r), u), auth=False)),
        Route("/api/dishes/popular", api(lambda r, u, d: commerce.popular_dishes(u, r.query_params.get("city", "")), auth=False)),
        Route("/api/cart", api(lambda r, u, d: commerce.view_cart(u))),
        Route("/api/cart", api(lambda r, u, d: commerce.clear_cart(u)), methods=["DELETE"]),
        Route("/api/cart/items", api(lambda r, u, d: commerce.add_to_cart(u, d.dish_id, d.quantity, d.mode), body=schemas.CartChange), methods=["POST"]),
        Route("/api/orders/preview", api(lambda r, u, d: commerce.preview_order(u)), methods=["POST"]),
        Route("/api/orders/place", api(lambda r, u, d: commerce.place_order(u, d.confirmation_id, d.user_approved, d.high_value_approved), body=schemas.PlaceOrder), methods=["POST"]),
        Route("/api/orders", api(lambda r, u, d: commerce.list_orders(u))),
        Route("/api/orders/{id:int}", api(lambda r, u, d: commerce.track_order(u, path_int(r)))),
        Route("/api/orders/{id:int}/cancel", api(lambda r, u, d: commerce.cancel_order(u, path_int(r))), methods=["POST"]),
        Route("/api/orders/{id:int}/advance", api(lambda r, u, d: commerce.advance_order(u, path_int(r))), methods=["POST"]),
        Route("/api/chat", api(chat, body=schemas.Chat), methods=["POST"]),
        Mount("/static", StaticFiles(directory=STATIC)),
        Mount("/", mcp_app),
    ]
    return Starlette(routes=routes, lifespan=lifespan)


def main() -> None:
    import os
    import uvicorn
    port = int(os.environ.get("PORT", "8000"))
    print(f"\n  Twiggy Genie is running at  http://127.0.0.1:{port}\n  MCP endpoint: http://127.0.0.1:{port}/mcp\n")
    app = create_app()
    if os.environ.get("OPEN_BROWSER") == "1":
        import threading
        import webbrowser
        threading.Timer(2.0, webbrowser.open, [f"http://127.0.0.1:{port}"]).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    main()
