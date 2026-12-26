"""Synthetic demo data (NOT official organizer data). Deterministic: same output every run."""
import json
import random

from .db import tx

CITIES = ["Pune", "Mumbai", "Bengaluru", "Delhi", "Hyderabad"]
# name, price, type(v/e/n), ingredients, allergens
MENUS = {
    "North Indian": "Paneer Butter Masala,260,v,paneer;tomato;cream;onion,dairy|Jain Paneer Tikka,240,v,paneer;capsicum;curd,dairy|Dal Tadka,180,v,lentils;cumin;tomato,|Veg Thali,290,v,rice;lentils;wheat;cabbage,gluten|Chicken Curry,320,n,chicken;onion;garlic,|Egg Curry,220,e,egg;onion;tomato,eggs|Butter Naan,60,v,wheat;butter,gluten;dairy|Jeera Rice,140,v,rice;cumin,",
    "South Indian": "Plain Dosa,90,v,rice;urad dal,|Masala Dosa,130,v,rice;urad dal;potato;onion,|Idli Sambar,80,v,rice;urad dal;lentils,|Medu Vada,95,v,urad dal;pepper,|Curd Rice,120,v,rice;curd,dairy|Peanut Chutney Uttapam,150,v,rice;urad dal;peanuts,peanuts|Egg Dosa,140,e,rice;urad dal;egg,eggs|Chicken Chettinad,310,n,chicken;onion;garlic,",
    "Italian": "Arrabbiata Pasta,220,v,pasta;tomato;chilli,gluten|Alfredo Pasta,280,v,pasta;cream;cheese,gluten;dairy|Pesto Pasta,300,v,pasta;basil;cashew,gluten;tree nuts|Margherita Pizza,250,v,wheat;tomato;cheese,gluten;dairy|Garlic Bread,130,v,wheat;garlic;butter,gluten;dairy|Chicken Lasagna,360,n,wheat;chicken;cheese,gluten;dairy|Mushroom Risotto,320,v,rice;mushroom;cheese,dairy|Tiramisu,220,e,egg;cream;coffee,eggs;dairy",
    "Chinese": "Veg Hakka Noodles,190,v,wheat noodles;cabbage;capsicum;soy sauce,gluten;soy|Veg Fried Rice,180,v,rice;beans;soy sauce,soy|Veg Manchurian,210,v,cabbage;garlic;soy sauce,soy|Steamed Veg Momos,120,v,wheat;cabbage;onion,gluten|Egg Fried Rice,200,e,rice;egg;soy sauce,eggs;soy|Chicken Noodles,250,n,wheat noodles;chicken,gluten|Kung Pao Chicken,330,n,chicken;peanuts;soy sauce,peanuts;soy|Tomato Soup,110,v,tomato;pepper,",
    "Mexican": "Bean Burrito,210,v,wheat;beans;rice;onion,gluten|Veg Taco,160,v,corn;beans;lettuce,|Paneer Quesadilla,240,v,wheat;paneer;cheese,gluten;dairy|Nachos with Salsa,190,v,corn;tomato;chilli,|Chicken Taco,230,n,corn;chicken,|Burrito Bowl,260,v,rice;beans;corn;tomato,|Prawn Taco,320,n,corn;prawn,shellfish|Churros,150,e,wheat;egg;sugar,gluten;eggs",
    "Healthy": "Green Salad Bowl,180,v,lettuce;cucumber;tomato,|Peanut Protein Salad,230,v,sprouts;peanuts;cucumber,peanuts|Quinoa Bowl,280,v,quinoa;capsicum;corn,|Fruit Bowl,170,v,apple;banana;orange,|Grilled Chicken Salad,310,n,chicken;lettuce,|Egg White Wrap,220,e,wheat;egg;spinach,gluten;eggs|Tofu Wrap,230,v,wheat;tofu;cabbage,gluten;soy|Clear Veg Soup,120,v,cabbage;beans,",
    "Desserts": "Chocolate Brownie,140,e,wheat;egg;cocoa;butter,gluten;eggs;dairy|Eggless Brownie,150,v,wheat;cocoa;butter,gluten;dairy|Mango Ice Cream,110,v,milk;mango;sugar,dairy|Kesar Kulfi,100,v,milk;saffron;sugar,dairy|Gulab Jamun,90,v,milk;wheat;sugar,dairy;gluten|Kaju Katli,190,v,cashew;sugar,tree nuts|Fruit Custard,130,v,milk;apple;banana,dairy|Mango Sorbet,120,v,mango;sugar,",
    "Maharashtrian": "Misal Pav,120,v,sprouts;onion;wheat,gluten|Kanda Poha,70,v,poha;onion;peanuts,peanuts|Sabudana Khichdi,110,v,sabudana;potato;peanuts,peanuts|Puran Poli,100,v,wheat;jaggery;lentils,gluten|Vada Pav,40,v,potato;wheat;garlic,gluten|Varan Bhaat,160,v,rice;lentils,|Chicken Kolhapuri,330,n,chicken;onion;garlic,|Modak,130,v,rice;coconut;jaggery,",
}
FIRST = ["Saffron", "Tamarind", "Marigold", "Copper", "Basil", "Monsoon", "Cardamom", "Lantern",
         "Peacock", "Banyan", "Olive", "Chilli", "Mango", "Clay", "Indigo"]
SECOND = ["Table", "Kitchen", "House", "Courtyard", "Pot", "Spoon", "Junction", "Garden"]
STYLES = ["Classic", "House", "Special", "Signature"]


def seed(restaurants_per_city: int = 24, dishes_per_restaurant: int = 25) -> None:
    rng = random.Random(42)
    with tx(write=True) as db:
        if db.execute("SELECT 1 FROM restaurants LIMIT 1").fetchone():
            return
        for city in CITIES:
            for n in range(restaurants_per_city):
                cuisine = list(MENUS)[n % len(MENUS)]
                pure = int(n % 3 == 0 or cuisine == "Desserts" and n % 2 == 0)
                name = f"{FIRST[n % len(FIRST)]} {SECOND[(n + n // len(FIRST)) % len(SECOND)]} {cuisine.split()[0]}"
                rid = db.execute(
                    "INSERT INTO restaurants(name,city,cuisine,rating,eta_minutes,is_open,pure_veg,description)"
                    " VALUES(?,?,?,?,?,?,?,?)",
                    (name, city, cuisine, round(rng.uniform(3.4, 4.9), 1), rng.randrange(20, 56, 5),
                     int(n % 11 != 10), pure, f"Synthetic demo {cuisine} restaurant in {city}.")).lastrowid
                base = [m.split(",") for m in MENUS[cuisine].split("|")]
                if pure:
                    base = [b for b in base if b[2] == "v"]
                for i in range(dishes_per_restaurant):
                    title, price, kind, ingredients, allergens = base[i % len(base)]
                    round_no = i // len(base)
                    if round_no:
                        title = f"{STYLES[(round_no - 1) % len(STYLES)]} {title}"
                    db.execute(
                        "INSERT INTO dishes(restaurant_id,name,description,price,diet_type,ingredients,allergens,popularity)"
                        " VALUES(?,?,?,?,?,?,?,?)",
                        (rid, title, "Freshly prepared with " + ingredients.replace(";", ", ") + ".",
                         int(price) + round_no * 20 + rng.randrange(0, 3) * 10,
                         {"v": "veg", "e": "egg", "n": "nonveg"}[kind],
                         json.dumps(ingredients.split(";")),
                         json.dumps([a for a in allergens.split(";") if a]), rng.randrange(1, 1000)))
