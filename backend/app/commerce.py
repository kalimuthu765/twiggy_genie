"""
Core commerce operations, shared by the REST API (app/routers/*) and the MCP
server (mcp_server/*) so both surfaces enforce identical guardrails. Raises
CommerceError for all business-rule failures; callers translate it to an
HTTP or MCP-tool error as appropriate.
"""
from datetime import datetime, timedelta

from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.guardrails import dish_violates_diet, dish_has_allergen, eta_minutes, is_within_open_hours
from app.models import (
    Cart, CartItem, Diet, Dish, Restaurant, User, Confirmation, Order, OrderItem,
    OrderStatus, OrderStatusLog,
)
from app.schemas import RestaurantOut

BUDGET_CONFIRM_THRESHOLD = 2000


class CommerceError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def user_location(db: Session, user: User) -> tuple[float, float]:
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


def search_restaurants(
    db: Session,
    user: User,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: bool = False,
    max_price_band: Optional[int] = None,
    min_rating: Optional[float] = None,
    max_eta_minutes: Optional[int] = None,
    only_open: bool = True,
    limit: int = 20,
) -> list[RestaurantOut]:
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

    user_lat, user_lng = user_location(db, user)
    restaurants = q.all()
    min_prep_by_restaurant = dict(
        db.query(Dish.restaurant_id, func.min(Dish.prep_minutes))
        .filter(Dish.restaurant_id.in_([r.id for r in restaurants]))
        .group_by(Dish.restaurant_id)
        .all()
    )

    results = []
    for r in restaurants:
        min_prep = min_prep_by_restaurant.get(r.id, 15)
        eta = eta_minutes(min_prep, r.lat, r.lng, user_lat, user_lng)
        if max_eta_minutes is not None and eta > max_eta_minutes:
            continue
        out = RestaurantOut.model_validate(r)
        out.eta_minutes = eta
        results.append(out)

    results.sort(key=lambda r: (-r.rating,))
    return results[:limit]


def get_menu(
    db: Session,
    restaurant_id: str,
    veg_only: bool = False,
    diet: Optional[Diet] = None,
    max_spice: Optional[int] = None,
    max_price: Optional[int] = None,
    exclude_allergens: Optional[list[str]] = None,
) -> list[Dish]:
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise CommerceError("restaurant_not_found", f"No restaurant with id {restaurant_id}")

    q = db.query(Dish).filter(Dish.restaurant_id == restaurant_id)
    if veg_only:
        q = q.filter(Dish.veg_type == "veg")
    if max_spice is not None:
        q = q.filter(Dish.spice_level <= max_spice)
    if max_price is not None:
        q = q.filter(Dish.price <= max_price)

    dishes = q.all()
    if diet is not None:
        # Same guardrail function add_to_cart enforces -- a menu filtered by
        # diet here never offers something add_to_cart would reject for it.
        dishes = [d for d in dishes if not dish_violates_diet(d, diet)]
    if exclude_allergens:
        excluded = {a.strip().lower() for a in exclude_allergens if a.strip()}
        dishes = [d for d in dishes if not (excluded & {a.lower() for a in (d.allergens or [])})]

    return dishes


def _get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.query(Cart).filter(Cart.user_id == user.id).order_by(Cart.created_at.desc()).first()
    if not cart:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.flush()
    return cart


def add_to_cart(db: Session, user: User, dish_id: str, quantity: int = 1) -> Cart:
    """
    quantity is a delta, not an absolute count: positive adds, negative removes
    (e.g. -1 to take one off, or -99 to remove it outright). There's no
    separate remove/update-quantity tool in the required contract, so
    "swap X for Y" and "make it two" both go through this one function --
    the agent calls view_cart first to see current quantities, then adds the
    delta. Removing is exempt from the diet/allergen/closed-restaurant
    checks below: you can always take something back out of your cart.
    """
    dish = db.get(Dish, dish_id)
    if not dish:
        raise CommerceError("dish_not_found", f"No dish with id {dish_id}")

    cart = _get_or_create_cart(db, user)
    existing = db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id).first()

    if quantity <= 0:
        if not existing:
            raise CommerceError("item_not_in_cart", f"'{dish.name}' is not in your cart")
        existing.quantity += quantity
        if existing.quantity <= 0:
            db.delete(existing)
            if not db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.id != existing.id).count():
                cart.restaurant_id = None
        db.commit()
        db.refresh(cart)
        return cart

    restaurant = db.get(Restaurant, dish.restaurant_id)
    if not restaurant or not restaurant.is_open:
        raise CommerceError("restaurant_closed", "This restaurant is currently closed and cannot take orders")

    profile = user.profile
    if profile:
        if dish_violates_diet(dish, profile.diet):
            raise CommerceError("diet_violation", f"'{dish.name}' does not match your {profile.diet.value} diet")
        if dish_has_allergen(dish, profile.allergens):
            raise CommerceError("allergen_violation", f"'{dish.name}' contains an allergen you must avoid")

    if cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        # Twiggy carts hold items from a single restaurant at a time.
        for item in list(cart.items):
            db.delete(item)
        cart.restaurant_id = dish.restaurant_id
    elif not cart.restaurant_id:
        cart.restaurant_id = dish.restaurant_id

    if existing:
        existing.quantity += quantity
    else:
        db.add(CartItem(cart_id=cart.id, dish_id=dish_id, quantity=quantity))

    db.commit()
    db.refresh(cart)
    return cart


def set_cart_item_quantity(db: Session, user: User, dish_id: str, quantity: int) -> Cart:
    cart = _get_or_create_cart(db, user)
    item = db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id).first()
    if not item:
        if quantity > 0:
            return add_to_cart(db, user, dish_id, quantity)
        raise CommerceError("item_not_in_cart", "That item is not in your cart")
    if quantity <= 0:
        db.delete(item)
    else:
        item.quantity = quantity
    db.commit()
    db.refresh(cart)
    return cart


def view_cart(db: Session, user: User) -> Cart:
    return _get_or_create_cart(db, user)


def cart_subtotal(cart: Cart) -> int:
    return sum(item.dish.price * item.quantity for item in cart.items)


def preview_order(db: Session, user: User) -> Confirmation:
    cart = _get_or_create_cart(db, user)
    if not cart.items:
        raise CommerceError("empty_cart", "Your cart is empty")

    restaurant = db.get(Restaurant, cart.restaurant_id)
    if not restaurant or not restaurant.is_open:
        raise CommerceError("restaurant_closed", "This restaurant is currently closed and cannot take orders")

    profile = user.profile
    if profile:
        for item in cart.items:
            if dish_violates_diet(item.dish, profile.diet):
                raise CommerceError("diet_violation", f"'{item.dish.name}' does not match your {profile.diet.value} diet")
            if dish_has_allergen(item.dish, profile.allergens):
                raise CommerceError("allergen_violation", f"'{item.dish.name}' contains an allergen you must avoid")

    subtotal = cart_subtotal(cart)
    if profile and profile.budget and subtotal > profile.budget:
        raise CommerceError("over_budget", f"Total ₹{subtotal} exceeds your budget of ₹{profile.budget}")

    user_lat, user_lng = user_location(db, user)
    max_prep = max(item.dish.prep_minutes for item in cart.items)
    eta = eta_minutes(max_prep, restaurant.lat, restaurant.lng, user_lat, user_lng)

    now = datetime.utcnow()
    confirmation = Confirmation(
        user_id=user.id,
        cart_id=cart.id,
        restaurant_id=restaurant.id,
        total=subtotal,
        eta_minutes=eta,
        created_at=now,
        expires_at=now + timedelta(seconds=settings.confirmation_ttl_seconds),
    )
    db.add(confirmation)
    db.commit()
    db.refresh(confirmation)
    return confirmation


def place_order(db: Session, user: User, confirmation_id: str) -> Order:
    confirmation = db.get(Confirmation, confirmation_id)
    if not confirmation or confirmation.user_id != user.id:
        raise CommerceError("invalid_confirmation", "No such confirmation id for this user")
    if confirmation.used:
        raise CommerceError("confirmation_used", "This confirmation id has already been used")
    if confirmation.expires_at < datetime.utcnow():
        raise CommerceError("confirmation_expired", "This confirmation id has expired; call preview_order again")

    cart = db.get(Cart, confirmation.cart_id)
    if not cart or not cart.items:
        raise CommerceError("empty_cart", "Cart backing this confirmation is now empty")

    restaurant = db.get(Restaurant, confirmation.restaurant_id)
    if not restaurant or not restaurant.is_open:
        raise CommerceError("restaurant_closed", "This restaurant is currently closed and cannot take orders")

    now = datetime.utcnow()
    order = Order(
        user_id=user.id,
        restaurant_id=restaurant.id,
        status=OrderStatus.PLACED,
        total=confirmation.total,
        eta_minutes=confirmation.eta_minutes,
        created_at=now,
        updated_at=now,
    )
    db.add(order)
    db.flush()
    for item in cart.items:
        db.add(OrderItem(order_id=order.id, dish_id=item.dish_id, quantity=item.quantity, price_at_order=item.dish.price))
    db.add(OrderStatusLog(order_id=order.id, status=OrderStatus.PLACED, timestamp=now))

    confirmation.used = True
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None

    db.commit()
    db.refresh(order)
    return order


def track_order(db: Session, user: User, order_id: str) -> Order:
    order = db.get(Order, order_id)
    if not order or order.user_id != user.id:
        raise CommerceError("order_not_found", "No such order for this user")
    return order


def cancel_order(db: Session, user: User, order_id: str) -> Order:
    order = db.get(Order, order_id)
    if not order or order.user_id != user.id:
        raise CommerceError("order_not_found", "No such order for this user")
    if order.status in (OrderStatus.OUT_FOR_DELIVERY, OrderStatus.DELIVERED, OrderStatus.CANCELLED):
        raise CommerceError("not_cancellable", f"Order is already {order.status.value} and can no longer be cancelled")
    order.status = OrderStatus.CANCELLED
    order.updated_at = datetime.utcnow()
    db.add(OrderStatusLog(order_id=order.id, status=OrderStatus.CANCELLED, timestamp=order.updated_at))
    db.commit()
    db.refresh(order)
    return order
