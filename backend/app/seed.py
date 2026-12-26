import json, os
from .db import SessionLocal, Restaurant, Dish

DATA = os.path.join(os.path.dirname(__file__), "..", "data")

def seed():
    db = SessionLocal()
    if db.query(Restaurant).count() > 0:
        print("Already seeded"); return
    with open(os.path.join(DATA, "restaurants.json")) as f:
        rests = json.load(f)
    with open(os.path.join(DATA, "dishes.json")) as f:
        dishes = json.load(f)

    for r in rests:
        db.add(Restaurant(
            id=r.get("id"),
            name=r.get("name"),
            cuisine=r.get("cuisine"),
            city=r.get("city"),
            rating=r.get("rating", 4.0),
            latitude=r.get("latitude", r.get("lat", 0)),
            longitude=r.get("longitude", r.get("lng", 0)),
            description=r.get("description", ""),
            is_closed=r.get("is_closed", r.get("closed", False)),
        ))
    db.flush()
    for d in dishes:
        veg_type = (d.get("veg_type") or "veg").lower()
        is_veg = veg_type != "nonveg" and veg_type != "non-veg"
        db.add(Dish(
            id=d.get("id"),
            restaurant_id=d.get("restaurant_id"),
            name=d.get("name"),
            price=d.get("price", 100),
            veg=is_veg,
            jain=bool(d.get("jain_friendly", False)),
            spice_level=d.get("spice_level", 1),
            allergens=d.get("allergens", []),
            prep_time=d.get("prep_minutes", 15),
            description=d.get("description", ""),
        ))
    db.commit()
    print(f"Seeded {len(rests)} restaurants, {len(dishes)} dishes")

if __name__ == "__main__":
    seed()