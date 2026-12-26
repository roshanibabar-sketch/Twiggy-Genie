"""Business logic shared by the REST API, the MCP tools and the assistant."""
import hashlib
import json
import secrets
import time

from . import config, safety
from .db import tx
from .security import hash_password

FLOW = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


class CommerceError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


# ---------- users ----------
def create_user(data: dict) -> int:
    with tx(write=True) as db:
        if db.execute("SELECT 1 FROM users WHERE email=?", (data["email"],)).fetchone():
            raise CommerceError("email_taken", "An account with this email already exists", 409)
        cur = db.execute(
            "INSERT INTO users(name,email,password_hash,address,city,diet,allergies,budget)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (data["name"], data["email"], hash_password(data["password"]), data["address"],
             data["city"], data["diet"], json.dumps(data["allergies"]), data["budget"]))
        return cur.lastrowid


def _user(db, user_id: int) -> dict:
    row = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not row:
        raise CommerceError("unauthorized", "Please log in", 401)
    user = dict(row)
    user.pop("password_hash")
    user["allergies"] = json.loads(user["allergies"])
    return user


def get_user(user_id: int) -> dict:
    with tx() as db:
        return _user(db, user_id)


def update_profile(user_id: int, data: dict) -> dict:
    with tx(write=True) as db:
        db.execute("UPDATE users SET name=?,address=?,city=?,diet=?,allergies=?,budget=? WHERE id=?",
                   (data["name"], data["address"], data["city"], data["diet"],
                    json.dumps(data["allergies"]), data["budget"], user_id))
        return _user(db, user_id)


# ---------- discovery ----------
def _dish(row, user: dict | None) -> dict:
    dish = dict(row)
    dish["ingredients"] = json.loads(dish["ingredients"])
    dish["allergens"] = None if dish["allergens"] is None else json.loads(dish["allergens"])
    dish["blocked_reasons"] = [] if not user else safety.violations(
        user["diet"], user["allergies"], dish["diet_type"], dish["ingredients"], dish["allergens"])
    return dish


def meta() -> dict:
    with tx() as db:
        return {
            "cities": [r[0] for r in db.execute("SELECT DISTINCT city FROM restaurants ORDER BY 1")],
            "cuisines": [r[0] for r in db.execute("SELECT DISTINCT cuisine FROM restaurants ORDER BY 1")],
        }


def search_restaurants(user_id: int | None = None, city: str = "", cuisine: str = "",
                       query: str = "", max_price: int = 0, min_rating: float = 0,
                       max_eta: int = 0, vegetarian_only: bool = False,
                       open_only: bool = False, limit: int = 24, veg_dishes: bool = False) -> list[dict]:
    with tx() as db:
        user = _user(db, user_id) if user_id else None
        city = city or (user["city"] if user else "")
        sql, args = "SELECT * FROM restaurants WHERE 1=1", []
        for clause, value in (("lower(city)=lower(?)", city), ("lower(cuisine)=lower(?)", cuisine),
                              ("rating>=?", min_rating), ("eta_minutes<=?", max_eta)):
            if value:
                sql, args = f"{sql} AND {clause}", args + [value]
        if vegetarian_only:
            sql += " AND pure_veg=1"
        if open_only:
            sql += " AND is_open=1"
        sql += " ORDER BY is_open DESC, rating DESC, eta_minutes"
        results = []
        words = query.lower().strip()
        for row in db.execute(sql, args).fetchall():
            item = dict(row)
            dishes = [_dish(d, user) for d in db.execute(
                "SELECT * FROM dishes WHERE restaurant_id=? ORDER BY price", (row["id"],))]
            matches = [d for d in dishes if not d["blocked_reasons"]
                       and (not max_price or d["price"] <= max_price)
                       and (not words or words in d["name"].lower())
                       and (not veg_dishes or d["diet_type"] == "veg")]
            name_match = words and words in row["name"].lower()
            if (max_price or words or veg_dishes) and not matches and not name_match:
                continue
            item["price_from"] = dishes[0]["price"] if dishes else 0
            item["matching_dishes"] = [
                {"id": d["id"], "name": d["name"], "price": d["price"]} for d in matches[:3]]
            results.append(item)
            if len(results) >= max(1, min(limit, 200)):
                break
        return results


def get_menu(restaurant_id: int, user_id: int | None = None) -> dict:
    with tx() as db:
        user = _user(db, user_id) if user_id else None
        row = db.execute("SELECT * FROM restaurants WHERE id=?", (restaurant_id,)).fetchone()
        if not row:
            raise CommerceError("not_found", "Restaurant not found", 404)
        dishes = [_dish(d, user) for d in db.execute(
            "SELECT * FROM dishes WHERE restaurant_id=? ORDER BY popularity DESC, id", (restaurant_id,))]
        return {"restaurant": dict(row), "dishes": dishes}


def popular_dishes(user_id: int | None, city: str, limit: int = 8) -> list[dict]:
    with tx() as db:
        user = _user(db, user_id) if user_id else None
        city = city or (user["city"] if user else "Pune")
        rows = db.execute(
            "SELECT d.*, r.name AS restaurant_name, r.cuisine FROM dishes d JOIN restaurants r"
            " ON r.id=d.restaurant_id WHERE lower(r.city)=lower(?) AND r.is_open=1"
            " ORDER BY d.popularity DESC", (city,))
        out, seen = [], set()
        for row in rows:
            dish = _dish(row, user)
            if not dish["blocked_reasons"] and dish["name"] not in seen:
                seen.add(dish["name"])
                out.append(dish)
                if len(out) == limit:
                    break
        return out


# ---------- cart ----------
def _cart(db, user_id: int) -> dict:
    user = _user(db, user_id)
    rows = db.execute(
        "SELECT d.*, c.quantity, r.id AS rid, r.name AS rname, r.is_open, r.eta_minutes, r.cuisine"
        " FROM cart_items c JOIN dishes d ON d.id=c.dish_id JOIN restaurants r ON r.id=d.restaurant_id"
        " WHERE c.user_id=? ORDER BY d.id", (user_id,)).fetchall()
    items, restaurant, problems = [], None, []
    for row in rows:
        dish = _dish(row, user)
        restaurant = {"id": row["rid"], "name": row["rname"], "cuisine": row["cuisine"],
                      "is_open": bool(row["is_open"]), "eta_minutes": row["eta_minutes"]}
        items.append({"dish_id": dish["id"], "name": dish["name"], "price": dish["price"],
                      "quantity": row["quantity"], "subtotal": dish["price"] * row["quantity"],
                      "diet_type": dish["diet_type"], "blocked_reasons": dish["blocked_reasons"]})
        problems += [f"{dish['name']}: {r}" for r in dish["blocked_reasons"]]
    if restaurant and not restaurant["is_open"]:
        problems.append(f"{restaurant['name']} is closed")
    total = sum(i["subtotal"] for i in items)
    return {"restaurant": restaurant, "items": items, "total": total, "address": user["address"],
            "budget": user["budget"], "over_budget": total > user["budget"], "problems": problems}


def view_cart(user_id: int) -> dict:
    with tx() as db:
        return _cart(db, user_id)


def add_to_cart(user_id: int, dish_id: int, quantity: int = 1, mode: str = "add") -> dict:
    if mode not in ("add", "set") or not 0 <= quantity <= 20 or (mode == "add" and quantity == 0):
        raise CommerceError("bad_quantity", "Quantity must be between 1 and 20")
    with tx(write=True) as db:
        user = _user(db, user_id)
        row = db.execute("SELECT * FROM dishes WHERE id=?", (dish_id,)).fetchone()
        if not row:
            raise CommerceError("not_found", "Dish not found", 404)
        current = db.execute("SELECT quantity FROM cart_items WHERE user_id=? AND dish_id=?",
                             (user_id, dish_id)).fetchone()
        new_qty = quantity if mode == "set" else quantity + (current[0] if current else 0)
        if new_qty == 0:
            db.execute("DELETE FROM cart_items WHERE user_id=? AND dish_id=?", (user_id, dish_id))
            return _cart(db, user_id)
        if new_qty > 20:
            raise CommerceError("bad_quantity", "Maximum 20 of one dish")
        dish = _dish(row, user)
        if dish["blocked_reasons"]:
            raise CommerceError("unsafe_dish", f"{dish['name']} cannot be added: "
                                + ", ".join(dish["blocked_reasons"]))
        rest = db.execute("SELECT * FROM restaurants WHERE id=?", (row["restaurant_id"],)).fetchone()
        if not rest["is_open"]:
            raise CommerceError("restaurant_closed", f"{rest['name']} is closed right now")
        other = db.execute(
            "SELECT 1 FROM cart_items c JOIN dishes d ON d.id=c.dish_id"
            " WHERE c.user_id=? AND d.restaurant_id<>?", (user_id, rest["id"])).fetchone()
        if other:
            raise CommerceError("different_restaurant",
                                "Your cart has items from another restaurant. Clear the cart first.", 409)
        db.execute("INSERT INTO cart_items VALUES(?,?,?) ON CONFLICT(user_id,dish_id)"
                   " DO UPDATE SET quantity=excluded.quantity", (user_id, dish_id, new_qty))
        return _cart(db, user_id)


def clear_cart(user_id: int) -> dict:
    with tx(write=True) as db:
        db.execute("DELETE FROM cart_items WHERE user_id=?", (user_id,))
        return _cart(db, user_id)


# ---------- preview and order ----------
def _check_orderable(cart: dict) -> None:
    if not cart["items"]:
        raise CommerceError("empty_cart", "Your cart is empty")
    if cart["problems"]:
        raise CommerceError("unsafe_cart", "Cannot order: " + "; ".join(cart["problems"]))
    if len(cart["address"].strip()) < 5:
        raise CommerceError("no_address", "Add a delivery address in your profile first")


def _cart_hash(cart: dict) -> str:
    bound = [cart["restaurant"]["id"], cart["address"], cart["total"],
             [(i["dish_id"], i["quantity"], i["price"]) for i in cart["items"]]]
    return hashlib.sha256(json.dumps(bound).encode()).hexdigest()


def preview_order(user_id: int) -> dict:
    with tx(write=True) as db:
        cart = _cart(db, user_id)
        _check_orderable(cart)
        cid = secrets.token_urlsafe(18)
        expires = time.time() + config.CONFIRMATION_SECONDS
        db.execute("INSERT INTO confirmations(id,user_id,cart_hash,expires_at) VALUES(?,?,?,?)",
                   (cid, user_id, _cart_hash(cart), expires))
        return {**cart, "confirmation_id": cid, "expires_at": expires,
                "expires_in_seconds": config.CONFIRMATION_SECONDS,
                "requires_high_value_approval": cart["total"] > config.HIGH_VALUE_LIMIT}


def place_order(user_id: int, confirmation_id: str, user_approved: bool = False,
                high_value_approved: bool = False) -> dict:
    if not confirmation_id:
        raise CommerceError("missing_confirmation", "A confirmation ID from preview_order is required")
    if not user_approved:
        raise CommerceError("approval_required", "The user must explicitly approve this order")
    with tx(write=True) as db:  # exclusive: a confirmation can only be consumed once
        row = db.execute("SELECT * FROM confirmations WHERE id=? AND user_id=?",
                         (confirmation_id, user_id)).fetchone()
        if not row:
            raise CommerceError("invalid_confirmation", "Invalid confirmation ID")
        if row["used"]:
            raise CommerceError("reused_confirmation", "This confirmation ID was already used")
        if time.time() > row["expires_at"]:
            raise CommerceError("expired_confirmation", "Confirmation expired. Preview the order again")
        cart = _cart(db, user_id)
        _check_orderable(cart)
        if _cart_hash(cart) != row["cart_hash"]:
            raise CommerceError("cart_changed", "Cart or address changed. Preview the order again")
        if cart["total"] > config.HIGH_VALUE_LIMIT and not high_value_approved:
            raise CommerceError("high_value_approval_required",
                                f"Orders above ₹{config.HIGH_VALUE_LIMIT} need an extra approval")
        now = time.time()
        cur = db.execute(
            "INSERT INTO orders(user_id,restaurant_name,items,total,address,status,history,"
            "eta_minutes,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (user_id, cart["restaurant"]["name"], json.dumps(cart["items"]), cart["total"],
             cart["address"], "PLACED", json.dumps([["PLACED", now]]),
             cart["restaurant"]["eta_minutes"], now))
        db.execute("UPDATE confirmations SET used=1 WHERE id=?", (confirmation_id,))
        db.execute("DELETE FROM cart_items WHERE user_id=?", (user_id,))
        return _order(db, user_id, cur.lastrowid)


def _order(db, user_id: int, order_id: int) -> dict:
    row = db.execute("SELECT * FROM orders WHERE id=? AND user_id=?", (order_id, user_id)).fetchone()
    if not row:
        raise CommerceError("not_found", "Order not found", 404)
    order = dict(row)
    order.pop("user_id")
    order["items"] = json.loads(order["items"])
    order["history"] = [{"status": s, "at": t} for s, t in json.loads(order["history"])]
    order["estimated_delivery_at"] = order["created_at"] + order["eta_minutes"] * 60
    order["can_cancel"] = order["status"] in FLOW[:2]
    return order


def track_order(user_id: int, order_id: int = 0) -> dict:
    with tx() as db:
        if not order_id:
            row = db.execute("SELECT max(id) FROM orders WHERE user_id=?", (user_id,)).fetchone()
            order_id = row[0] or 0
        return _order(db, user_id, order_id)


def list_orders(user_id: int) -> list[dict]:
    with tx() as db:
        ids = db.execute("SELECT id FROM orders WHERE user_id=? ORDER BY id DESC", (user_id,)).fetchall()
        return [_order(db, user_id, r[0]) for r in ids]


def _set_status(db, user_id: int, order: dict, status: str) -> dict:
    history = [[h["status"], h["at"]] for h in order["history"]] + [[status, time.time()]]
    db.execute("UPDATE orders SET status=?, history=? WHERE id=?",
               (status, json.dumps(history), order["id"]))
    return _order(db, user_id, order["id"])


def cancel_order(user_id: int, order_id: int) -> dict:
    with tx(write=True) as db:
        order = _order(db, user_id, order_id)
        if not order["can_cancel"]:
            raise CommerceError("cannot_cancel", f"An order that is {order['status']} cannot be cancelled")
        return _set_status(db, user_id, order, "CANCELLED")


def advance_order(user_id: int, order_id: int) -> dict:
    """Demo status simulator."""
    with tx(write=True) as db:
        order = _order(db, user_id, order_id)
        if order["status"] not in FLOW[:-1]:
            raise CommerceError("final_status", f"Order is already {order['status']}")
        return _set_status(db, user_id, order, FLOW[FLOW.index(order["status"]) + 1])
