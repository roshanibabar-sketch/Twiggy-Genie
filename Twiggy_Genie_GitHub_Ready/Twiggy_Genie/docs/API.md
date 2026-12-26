# API

Errors: `{"error": {"code": "...", "message": "..."}}`. All routes marked * need `Authorization: Bearer <token>`.

| Method and path | Body / query |
|---|---|
| POST /api/auth/signup | name, email, password, address, city, diet, allergies[], budget |
| POST /api/auth/login | email, password |
| POST /api/eval/token | diet, allergens[], city, budget → access_token |
| GET/PUT /api/profile * | name, address, city, diet, allergies[], budget |
| GET /api/meta, /api/health | |
| GET /api/restaurants | city, cuisine, query, max_price, min_rating, max_eta, vegetarian_only, open_only |
| GET /api/restaurants/{id}/menu | |
| GET /api/dishes/popular | city |
| GET/DELETE /api/cart * | |
| POST /api/cart/items * | dish_id, quantity, mode: add or set |
| POST /api/orders/preview * | |
| POST /api/orders/place * | confirmation_id, user_approved, high_value_approved |
| GET /api/orders, /api/orders/{id} * | |
| POST /api/orders/{id}/cancel, /advance * | advance is the demo simulator |
| POST /api/chat * | message |

`diet`: veg, non_veg, jain, eggetarian.

## MCP tools at /mcp
search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order.
Each returns `{"ok": true, "data": ...}` or `{"ok": false, "error": {...}}`. Input schemas come from `tools/list`.
