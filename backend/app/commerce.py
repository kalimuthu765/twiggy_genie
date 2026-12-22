"""
Core commerce operations, shared by the REST API (app/routers/*) and the MCP
server (mcp_server/*) so both surfaces enforce identical guardrails. Raises
CommerceError for all business-rule failures; callers translate it to an
HTTP or MCP-tool error as appropriate.
"""
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.guardrails import dish_violates_diet, dish_has_allergen, eta_minutes, is_within_open_hours
from app.models import (
    Cart, CartItem, Dish, Restaurant, User, Confirmation, Order, OrderItem,
    OrderStatus, OrderStatusLog,
)
from app.routers.restaurants import _user_location

BUDGET_CONFIRM_THRESHOLD = 2000


class CommerceError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def _get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.query(Cart).filter(Cart.user_id == user.id).order_by(Cart.created_at.desc()).first()
    if not cart:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.flush()
    return cart


def add_to_cart(db: Session, user: User, dish_id: str, quantity: int = 1) -> Cart:
    dish = db.get(Dish, dish_id)
    if not dish:
        raise CommerceError("dish_not_found", f"No dish with id {dish_id}")

    restaurant = db.get(Restaurant, dish.restaurant_id)
    if not restaurant or not restaurant.is_open:
        raise CommerceError("restaurant_closed", "This restaurant is currently closed and cannot take orders")

    profile = user.profile
    if profile:
        if dish_violates_diet(dish, profile.diet):
            raise CommerceError("diet_violation", f"'{dish.name}' does not match your {profile.diet.value} diet")
        if dish_has_allergen(dish, profile.allergens):
            raise CommerceError("allergen_violation", f"'{dish.name}' contains an allergen you must avoid")

    cart = _get_or_create_cart(db, user)
    if cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        # Twiggy carts hold items from a single restaurant at a time.
        for item in list(cart.items):
            db.delete(item)
        cart.restaurant_id = dish.restaurant_id
    elif not cart.restaurant_id:
        cart.restaurant_id = dish.restaurant_id

    existing = db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id).first()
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

    user_lat, user_lng = _user_location(db, user)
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
