"""Food-safety rules. Pure functions, enforced by the backend on every cart change and order.

Rules fail closed: if the data needed to prove a dish is safe is missing, it is blocked.
Dish descriptions are never read here or treated as instructions.
"""
import re

ALIASES = {
    "peanut": "peanuts", "groundnut": "peanuts", "groundnuts": "peanuts",
    "milk": "dairy", "lactose": "dairy", "paneer": "dairy",
    "wheat": "gluten", "egg": "eggs", "soya": "soy",
    "nuts": "tree nuts", "tree nut": "tree nuts", "cashew": "tree nuts", "almond": "tree nuts",
    "shell fish": "shellfish", "prawn": "shellfish", "prawns": "shellfish",
}

JAIN_BLOCKED = ("onion", "garlic", "potato", "carrot", "beetroot", "radish", "ginger", "turnip",
                "yam", "mushroom", "honey", "egg", "chicken", "mutton", "fish", "prawn", "meat",
                "lamb", "pork", "beef", "gelatin")
MEAT_WORDS = ("chicken", "mutton", "fish", "prawn", "meat", "lamb", "pork", "beef", "bacon",
              "gelatin", "crab", "pepperoni", "ham")


def normalise(allergen: str) -> str:
    value = allergen.strip().lower()
    return ALIASES.get(value, value)


def _has_word(ingredients: list[str], words) -> str | None:
    for item in ingredients:
        for word in words:
            if re.search(rf"\b{word}(e?s)?\b", item.lower()):
                return word
    return None


def violations(diet: str, allergies: list[str], diet_type: str,
               ingredients: list[str], allergens: list[str] | None) -> list[str]:
    reasons: list[str] = []
    meat = _has_word(ingredients, MEAT_WORDS)
    egg = _has_word(ingredients, ("egg",))
    if diet in ("veg", "jain") and (diet_type != "veg" or meat or egg):
        reasons.append("Not vegetarian")
    if diet == "eggetarian" and (diet_type == "nonveg" or meat):
        reasons.append("Contains meat")
    if diet == "jain":
        blocked = _has_word(ingredients, JAIN_BLOCKED)
        if not ingredients:
            reasons.append("Ingredients unknown, cannot verify as Jain")
        elif blocked:
            reasons.append(f"Not Jain: contains {blocked}")
    wanted = {normalise(a) for a in allergies if a.strip()}
    if wanted:
        if allergens is None:
            reasons.append("Allergen information unknown")
        else:
            present = {normalise(a) for a in allergens} | {normalise(i) for i in ingredients}
            text = " ".join(ingredients).lower()
            for allergen in sorted(wanted):
                if allergen in present or re.search(rf"\b{re.escape(allergen)}\b", text):
                    reasons.append(f"Allergen: {allergen}")
    return reasons
