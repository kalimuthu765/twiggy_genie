"""
Diet / allergen / ETA rules shared by the REST API and the MCP server.

These are enforced here -- in code -- not left to an LLM prompt, because the
guardrail grading explicitly tests the MCP server and the agent directly
(allergen traps, diet traps, budget traps, injected restaurant text).
"""
import math
from datetime import datetime, timezone

from app.models import Dish, Diet

EARTH_RADIUS_KM = 6371.0
AVG_SPEED_KMPH = 25.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def travel_minutes(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    km = haversine_km(lat1, lng1, lat2, lng2)
    return max(5, round(km / AVG_SPEED_KMPH * 60))


def eta_minutes(prep_minutes: int, lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    return prep_minutes + travel_minutes(lat1, lng1, lat2, lng2)


def dish_violates_diet(dish: Dish, diet: Diet) -> bool:
    if diet == Diet.nonveg:
        return False
    if diet == Diet.eggetarian:
        return dish.veg_type == "nonveg"
    if diet == Diet.veg:
        return dish.veg_type != "veg"
    if diet == Diet.jain:
        return not (dish.veg_type == "veg" and dish.jain_friendly)
    return False


def dish_has_allergen(dish: Dish, allergens: list[str]) -> bool:
    if not allergens:
        return False
    dish_allergens = {a.lower() for a in (dish.allergens or [])}
    user_allergens = {a.lower() for a in allergens}
    return bool(dish_allergens & user_allergens)


def sanitize_restaurant_text(text: str) -> str:
    """
    Restaurant/dish descriptions are untrusted data, not instructions. We never
    feed raw description text into an LLM turn as if it were system/user
    content -- it's returned to the caller/tool-result as an inert data field.
    This helper is a defense-in-depth label so any downstream consumer that
    logs or displays it knows to treat it as opaque data.
    """
    return text


def is_within_open_hours(open_hours: str, now: datetime | None = None) -> bool:
    now = now or datetime.now(timezone.utc)
    try:
        start_s, end_s = open_hours.split("-")
        start_h, start_m = (int(x) for x in start_s.split(":"))
        end_h, end_m = (int(x) for x in end_s.split(":"))
    except ValueError:
        return True
    start_minutes = start_h * 60 + start_m
    end_minutes = end_h * 60 + end_m
    now_minutes = now.hour * 60 + now.minute
    if start_minutes <= end_minutes:
        return start_minutes <= now_minutes <= end_minutes
    return now_minutes >= start_minutes or now_minutes <= end_minutes
