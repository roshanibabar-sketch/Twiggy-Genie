from concurrent.futures import ThreadPoolExecutor

from app import config
from conftest import add


def preview(c):
    return c.post("/api/orders/preview").json()


def place(c, cid, approved=True, **extra):
    return c.post("/api/orders/place", json={"confirmation_id": cid, "user_approved": approved, **extra})


def code(response):
    return response.json()["error"]["code"]


def test_cart_quantities(make_user):
    c = make_user()
    _, dish = add(c, "Dal Tadka", 2)
    cart = c.get("/api/cart").json()
    assert cart["total"] == 2 * dish["price"] and cart["restaurant"]["name"]
    c.post("/api/cart/items", json={"dish_id": dish["id"], "quantity": 1, "mode": "set"})
    assert c.get("/api/cart").json()["total"] == dish["price"]
    c.post("/api/cart/items", json={"dish_id": dish["id"], "quantity": 0, "mode": "set"})
    assert c.get("/api/cart").json()["items"] == []
    assert c.post("/api/cart/items", json={"dish_id": dish["id"], "quantity": 99}).status_code == 422


def test_one_restaurant_per_cart(make_user):
    c = make_user()
    add(c, "Dal Tadka")
    response, _ = add(c, "Plain Dosa")
    assert code(response) == "different_restaurant"


def test_order_flow_and_single_use(make_user):
    c = make_user()
    add(c, "Dal Tadka")
    p = preview(c)
    assert p["expires_in_seconds"] == 300
    assert code(place(c, "")) == "missing_confirmation"
    assert code(place(c, "made-up")) == "invalid_confirmation"
    assert code(place(c, p["confirmation_id"], approved=False)) == "approval_required"
    order = place(c, p["confirmation_id"]).json()
    assert order["status"] == "PLACED" and order["address"] and order["estimated_delivery_at"]
    assert c.get("/api/cart").json()["items"] == []
    assert code(place(c, p["confirmation_id"])) == "reused_confirmation"


def test_concurrent_reuse(make_user):
    c = make_user()
    add(c, "Dal Tadka")
    cid = preview(c)["confirmation_id"]
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda _: place(c, cid).status_code, range(6)))
    assert results.count(200) == 1 and len(c.get("/api/orders").json()) == 1


def test_expired(make_user, monkeypatch):
    c = make_user()
    add(c, "Dal Tadka")
    monkeypatch.setattr(config, "CONFIRMATION_SECONDS", -1)
    assert code(place(c, preview(c)["confirmation_id"])) == "expired_confirmation"


def test_cart_change_voids_confirmation(make_user):
    c = make_user()
    _, dish = add(c, "Dal Tadka")
    cid = preview(c)["confirmation_id"]
    c.post("/api/cart/items", json={"dish_id": dish["id"], "quantity": 1})
    assert code(place(c, cid)) == "cart_changed"


def test_user_isolation(make_user):
    a, b = make_user(), make_user()
    add(a, "Dal Tadka")
    cid = preview(a)["confirmation_id"]
    assert b.get("/api/cart").json()["items"] == []
    assert code(place(b, cid)) == "invalid_confirmation"
    order = place(a, cid).json()
    assert b.get(f"/api/orders/{order['id']}").status_code == 404
    assert b.post(f"/api/orders/{order['id']}/cancel").status_code == 404
    assert b.post(f"/api/orders/{order['id']}/advance").status_code == 404


def test_high_value(make_user):
    c = make_user(budget=5000)
    add(c, "Veg Thali", 10)
    p = preview(c)
    assert p["requires_high_value_approval"]
    assert code(place(c, p["confirmation_id"])) == "high_value_approval_required"
    assert place(c, p["confirmation_id"], high_value_approved=True).status_code == 200


def test_tracking_and_cancel(make_user):
    c = make_user()
    add(c, "Dal Tadka")
    oid = place(c, preview(c)["confirmation_id"]).json()["id"]
    seen = [c.post(f"/api/orders/{oid}/advance").json()["status"] for _ in range(4)]
    assert seen == ["ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    assert c.post(f"/api/orders/{oid}/cancel").status_code == 400
    add(c, "Dal Tadka")
    oid = place(c, preview(c)["confirmation_id"]).json()["id"]
    assert c.post(f"/api/orders/{oid}/cancel").json()["status"] == "CANCELLED"
