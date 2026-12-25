"""Seed restaurants + dishes from /dataset into Postgres. Idempotent (upserts by id)."""
import json
import os

from app.auth import hash_password
from app.database import Base, engine, SessionLocal
from app.models import Diet, Profile, Restaurant, Dish, User

DATASET_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "dataset")

DEMO_USER = {
    "email": "demo@twiggygenie.com",
    "password": "demopass123",
    "city": "Bengaluru",
    "diet": Diet.veg,
    "allergens": ["peanut"],
    "budget": 500,
}


def load_json(name: str):
    with open(os.path.join(DATASET_DIR, name)) as f:
        return json.load(f)


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        restaurants = load_json("restaurants.json")
        dishes = load_json("dishes.json")

        for r in restaurants:
            existing = db.get(Restaurant, r["id"])
            if existing:
                continue
            db.add(Restaurant(
                id=r["id"],
                name=r["name"],
                city=r["city"],
                cuisine=r["cuisine"],
                description=r["description"],
                lat=r["lat"],
                lng=r["lng"],
                rating=r["rating"],
                open_hours=r["open_hours"],
                is_open=r["is_open"],
                price_band=r["price_band"],
            ))
        db.commit()

        for d in dishes:
            existing = db.get(Dish, d["id"])
            if existing:
                continue
            db.add(Dish(
                id=d["id"],
                restaurant_id=d["restaurant_id"],
                name=d["name"],
                veg_type=d["veg_type"],
                jain_friendly=d["jain_friendly"],
                spice_level=d["spice_level"],
                allergens=d["allergens"],
                price=d["price"],
                prep_minutes=d["prep_minutes"],
                rating=d["rating"],
            ))
        db.commit()

        if not db.query(User).filter(User.email == DEMO_USER["email"]).first():
            user = User(email=DEMO_USER["email"], password_hash=hash_password(DEMO_USER["password"]))
            db.add(user)
            db.flush()
            db.add(Profile(
                user_id=user.id, city=DEMO_USER["city"], diet=DEMO_USER["diet"],
                allergens=DEMO_USER["allergens"], budget=DEMO_USER["budget"],
            ))
            db.commit()
            print(f"Created demo login: {DEMO_USER['email']} / {DEMO_USER['password']}")

        print(f"Seeded {len(restaurants)} restaurants and {len(dishes)} dishes.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
