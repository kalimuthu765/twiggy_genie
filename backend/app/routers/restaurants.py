from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.commerce import search_restaurants as commerce_search_restaurants, get_menu as commerce_get_menu, CommerceError
from app.database import get_db
from app.models import Diet, User
from app.schemas import RestaurantOut, DishOut

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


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
    return commerce_search_restaurants(
        db, user,
        city=city, cuisine=cuisine, veg_only=veg_only, max_price_band=max_price_band,
        min_rating=min_rating, max_eta_minutes=max_eta_minutes, only_open=only_open, limit=limit,
    )


@router.get("/{restaurant_id}/menu", response_model=list[DishOut])
def get_menu(
    restaurant_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    veg_only: bool = False,
    diet: Optional[Diet] = None,
    max_spice: Optional[int] = Query(default=None, ge=1, le=5),
    max_price: Optional[int] = None,
    exclude_allergens: Optional[str] = Query(default=None, description="comma-separated allergens to exclude"),
):
    try:
        allergens = [a for a in exclude_allergens.split(",")] if exclude_allergens else None
        return commerce_get_menu(
            db, restaurant_id, veg_only=veg_only, diet=diet, max_spice=max_spice, max_price=max_price,
            exclude_allergens=allergens,
        )
    except CommerceError as e:
        raise HTTPException(status_code=404, detail={"code": e.code, "message": e.message})
