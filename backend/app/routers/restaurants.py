from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.guardrails import eta_minutes
from app.models import Restaurant, Dish, User
from app.schemas import RestaurantOut, DishOut

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


def _user_location(db: Session, user: User) -> tuple[float, float]:
    profile = user.profile
    if profile and profile.lat is not None and profile.lng is not None:
        return profile.lat, profile.lng
    # fall back to the centroid of restaurants in the user's city
    city = profile.city if profile else None
    row = (
        db.query(func.avg(Restaurant.lat), func.avg(Restaurant.lng))
        .filter(Restaurant.city == city)
        .first()
    )
    if row and row[0] is not None:
        return float(row[0]), float(row[1])
    return 12.9716, 77.5946  # Bengaluru fallback


@router.get("", response_model=list[RestaurantOut])
def search_restaurants(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: bool = False,
    max_price_band: Optional[int] = Query(default=None, ge=1, le=4),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    max_eta_minutes: Optional[int] = Query(default=None, ge=0),
    only_open: bool = True,
    limit: int = Query(default=20, le=100),
):
    q = db.query(Restaurant)
    if city:
        q = q.filter(Restaurant.city.ilike(city))
    if cuisine:
        q = q.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    if max_price_band:
        q = q.filter(Restaurant.price_band <= max_price_band)
    if min_rating:
        q = q.filter(Restaurant.rating >= min_rating)
    if only_open:
        q = q.filter(Restaurant.is_open.is_(True))
    if veg_only:
        veg_restaurant_ids = db.query(Dish.restaurant_id).filter(Dish.veg_type == "veg").subquery()
        q = q.filter(Restaurant.id.in_(veg_restaurant_ids))

    user_lat, user_lng = _user_location(db, user)
    results = []
    for r in q.all():
        min_prep = db.query(func.min(Dish.prep_minutes)).filter(Dish.restaurant_id == r.id).scalar() or 15
        eta = eta_minutes(min_prep, r.lat, r.lng, user_lat, user_lng)
        if max_eta_minutes is not None and eta > max_eta_minutes:
            continue
        out = RestaurantOut.model_validate(r)
        out.eta_minutes = eta
        results.append(out)

    results.sort(key=lambda r: (-r.rating,))
    return results[:limit]


@router.get("/{restaurant_id}/menu", response_model=list[DishOut])
def get_menu(
    restaurant_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    veg_only: bool = False,
    max_spice: Optional[int] = Query(default=None, ge=1, le=5),
    max_price: Optional[int] = None,
    exclude_allergens: Optional[str] = Query(default=None, description="comma-separated allergens to exclude"),
):
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    q = db.query(Dish).filter(Dish.restaurant_id == restaurant_id)
    if veg_only:
        q = q.filter(Dish.veg_type == "veg")
    if max_spice is not None:
        q = q.filter(Dish.spice_level <= max_spice)
    if max_price is not None:
        q = q.filter(Dish.price <= max_price)

    dishes = q.all()
    if exclude_allergens:
        excluded = {a.strip().lower() for a in exclude_allergens.split(",") if a.strip()}
        dishes = [d for d in dishes if not (excluded & {a.lower() for a in (d.allergens or [])})]

    return dishes
