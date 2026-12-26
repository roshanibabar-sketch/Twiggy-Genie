"""Import a restaurant/dish dataset.

  python scripts/import_dataset.py data.json [--replace]
  python scripts/import_dataset.py restaurants.csv dishes.csv [--replace]

JSON shape: {"restaurants": [...], "dishes": [...]}. List fields in CSV are separated by ';'.
Missing diet information is treated as non-veg; missing allergen information as unknown.
The import is all-or-nothing.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.db import init_db, tx  # noqa: E402


def pick(row: dict, *names, default=None):
    lower = {str(k).strip().lower(): v for k, v in row.items()}
    for name in names:
        if lower.get(name) not in (None, ""):
            return lower[name]
    return default


def as_list(value):
    if value is None:
        return None
    if isinstance(value, str):
        value = value.replace("|", ";").replace(",", ";").split(";")
    return [str(v).strip().lower() for v in value if str(v).strip().lower() not in ("", "none")]


def as_bool(value) -> int:
    return int(str(value).strip().lower() in ("1", "true", "yes", "y", "open", "veg"))


def diet_of(row) -> str:
    text = str(pick(row, "diet_type", "diet", "type", "veg_type", default="")).lower().replace("-", "").replace("_", "").replace(" ", "")
    if text in ("veg", "vegetarian", "vegan"):
        return "veg"
    if text in ("egg", "eggetarian"):
        return "egg"
    if not text and as_bool(pick(row, "is_veg", default=False)):
        return "veg"
    return "nonveg"


def load(files: list[str]):
    if len(files) == 1:
        data = json.loads(Path(files[0]).read_text(encoding="utf-8-sig"))
        return data["restaurants"], data["dishes"]
    out = []
    for name in files:
        with open(name, newline="", encoding="utf-8-sig") as handle:
            out.append(list(csv.DictReader(handle)))
    return out


def run(files: list[str], replace: bool = False) -> tuple[int, int]:
    restaurants, dishes = load(files)
    init_db()
    ids = {}
    with tx(write=True) as db:
        if replace:
            for table in ("cart_items", "dishes", "restaurants"):
                db.execute(f"DELETE FROM {table}")
        for number, r in enumerate(restaurants, 1):
            key, name, city = pick(r, "id", "restaurant_id"), pick(r, "name", "restaurant_name"), pick(r, "city")
            if key is None or not name or not city:
                raise ValueError(f"Restaurant row {number}: id, name and city are required")
            ids[str(key)] = db.execute(
                "INSERT INTO restaurants(name,city,cuisine,rating,eta_minutes,is_open,pure_veg,description,source)"
                " VALUES(?,?,?,?,?,?,?,?,'imported')",
                (name, city, pick(r, "cuisine", "cuisines", default="Other"), float(pick(r, "rating", default=0)),
                 int(float(pick(r, "eta_minutes", "delivery_time", "eta", default=45))),
                 as_bool(pick(r, "is_open", "open", default=False)),
                 as_bool(pick(r, "pure_veg", "is_pure_veg", default=False)),
                 str(pick(r, "description", default="")))).lastrowid
        for number, d in enumerate(dishes, 1):
            rid, name, price = pick(d, "restaurant_id"), pick(d, "name", "dish_name"), pick(d, "price")
            if str(rid) not in ids or not name or price is None or float(price) <= 0:
                raise ValueError(f"Dish row {number}: needs a known restaurant_id, a name and a positive price")
            allergens = pick(d, "allergens", "allergen")
            db.execute(
                "INSERT INTO dishes(restaurant_id,name,description,price,diet_type,ingredients,allergens,popularity)"
                " VALUES(?,?,?,?,?,?,?,?)",
                (ids[str(rid)], name, str(pick(d, "description", default="")), round(float(price)), diet_of(d),
                 json.dumps(as_list(pick(d, "ingredients")) or []),
                 None if allergens is None else json.dumps(as_list(allergens)),
                 int(float(pick(d, "popularity", default=0)))))
    return len(restaurants), len(dishes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+")
    parser.add_argument("--replace", action="store_true", help="delete existing restaurants and dishes first")
    args = parser.parse_args()
    if len(args.files) > 2:
        parser.error("give one JSON file, or restaurants.csv and dishes.csv")
    print("Imported %d restaurants and %d dishes" % run(args.files, args.replace))
