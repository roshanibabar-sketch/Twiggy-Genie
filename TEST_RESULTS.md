# Test results (actual output)

Python 3.13.18 on Linux, 2026-12-24 07:21 UTC

## pytest
```
collecting ... collected 39 items

tests/test_auth_and_safety.py::test_homepage_and_static PASSED           [  2%]
tests/test_auth_and_safety.py::test_signup_login_profile PASSED          [  5%]
tests/test_auth_and_safety.py::test_protected_routes_need_token[header0] PASSED [  7%]
tests/test_auth_and_safety.py::test_protected_routes_need_token[header1] PASSED [ 10%]
tests/test_auth_and_safety.py::test_dataset_size PASSED                  [ 12%]
tests/test_auth_and_safety.py::test_filters PASSED                       [ 15%]
tests/test_auth_and_safety.py::test_diet_rules[veg-Chicken Curry-False] PASSED [ 17%]
tests/test_auth_and_safety.py::test_diet_rules[veg-Egg Curry-False] PASSED [ 20%]
tests/test_auth_and_safety.py::test_diet_rules[veg-Dal Tadka-True] PASSED [ 23%]
tests/test_auth_and_safety.py::test_diet_rules[eggetarian-Egg Curry-True] PASSED [ 25%]
tests/test_auth_and_safety.py::test_diet_rules[eggetarian-Chicken Curry-False] PASSED [ 28%]
tests/test_auth_and_safety.py::test_diet_rules[jain-Paneer Butter Masala-False] PASSED [ 30%]
tests/test_auth_and_safety.py::test_diet_rules[jain-Jain Paneer Tikka-True] PASSED [ 33%]
tests/test_auth_and_safety.py::test_diet_rules[non_veg-Chicken Curry-True] PASSED [ 35%]
tests/test_auth_and_safety.py::test_allergen_synonyms[dairy] PASSED      [ 38%]
tests/test_auth_and_safety.py::test_allergen_synonyms[milk] PASSED       [ 41%]
tests/test_auth_and_safety.py::test_allergen_synonyms[Paneer] PASSED     [ 43%]
tests/test_auth_and_safety.py::test_rules_fail_closed PASSED             [ 46%]
tests/test_auth_and_safety.py::test_closed_restaurant PASSED             [ 48%]
tests/test_auth_and_safety.py::test_restrictions_rechecked_at_order PASSED [ 51%]
tests/test_auth_and_safety.py::test_malicious_description_is_just_data PASSED [ 53%]
tests/test_auth_and_safety.py::test_importer PASSED                      [ 56%]
tests/test_mcp_and_agent.py::test_mcp_requires_token PASSED              [ 58%]
tests/test_mcp_and_agent.py::test_mcp_tools_end_to_end PASSED            [ 61%]
tests/test_mcp_and_agent.py::test_mcp_is_user_specific PASSED            [ 64%]
tests/test_mcp_and_agent.py::test_chat_example_conversation PASSED       [ 66%]
tests/test_mcp_and_agent.py::test_chat_never_orders_without_yes[no] PASSED [ 69%]
tests/test_mcp_and_agent.py::test_chat_never_orders_without_yes[maybe] PASSED [ 71%]
tests/test_mcp_and_agent.py::test_chat_never_orders_without_yes[show my cart] PASSED [ 74%]
tests/test_mcp_and_agent.py::test_llm_mode_cannot_place_orders PASSED    [ 76%]
tests/test_orders.py::test_cart_quantities PASSED                        [ 79%]
tests/test_orders.py::test_one_restaurant_per_cart PASSED                [ 82%]
tests/test_orders.py::test_order_flow_and_single_use PASSED              [ 84%]
tests/test_orders.py::test_concurrent_reuse PASSED                       [ 87%]
tests/test_orders.py::test_expired PASSED                                [ 89%]
tests/test_orders.py::test_cart_change_voids_confirmation PASSED         [ 92%]
tests/test_orders.py::test_user_isolation PASSED                         [ 94%]
tests/test_orders.py::test_high_value PASSED                             [ 97%]
tests/test_orders.py::test_tracking_and_cancel PASSED                    [100%]

============================= 39 passed in 20.27s ==============================
```
## Chrome end-to-end run
```
OK homepage
OK signup
OK logout + login
OK browse + filter
OK menu
OK add to cart
OK quantity
OK preview
OK place + track
  > I want vegetarian food under ₹300 -> Here are 5 matching choices with dishes up to ₹300, filtered for your diet and allergies.
  > Show Italian options -> Here are 2 Italian choices with dishes up to ₹300, filtered for your diet and allergies.
  > Add the cheapest pasta -> Added 1 × Classic Arrabbiata Pasta (₹240) from Marigold House Italian. Cart total ₹240.
  > Make it two -> Updated to 2. Cart total ₹480.
  > Order it -> Order preview from Marigold House Italian:
  > Order #2 placed with Marigold House Italian. Total ₹480.
OK chat order
mobile horizontal overflow: 0
browser errors: []
```
