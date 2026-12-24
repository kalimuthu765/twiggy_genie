"""
The 8 required tools' actual bodies, shared by the MCP server (app.mcp_server)
and Genie's agent loop (app.agent). Both pass in an open db Session and the
authenticated User; everything else (guardrails, confirmation flow, errors)
lives once here on top of app.commerce.
"""
from app import commerce
from app.models import Cart, Diet, User
from app.schemas import CartItemOut, CartOut, DishOut, OrderOut, PreviewOrderOut, RestaurantOut

TOOL_NAMES = [
    "search_restaurants", "get_menu", "add_to_cart", "view_cart",
    "preview_order", "place_order", "track_order", "cancel_order",
]


def _cart_out(cart: Cart) -> CartOut:
    items = [
        CartItemOut(id=i.id, dish=i.dish, quantity=i.quantity, line_total=i.dish.price * i.quantity)
        for i in cart.items
    ]
    return CartOut(id=cart.id, restaurant_id=cart.restaurant_id, items=items, subtotal=commerce.cart_subtotal(cart))


def search_restaurants(
    db, user: User, city: str | None = None, cuisine: str | None = None, veg_only: bool = False,
    max_price_band: int | None = None, min_rating: float | None = None, max_eta_minutes: int | None = None,
    only_open: bool = True, limit: int = 20,
) -> list[RestaurantOut]:
    return commerce.search_restaurants(
        db, user, city=city, cuisine=cuisine, veg_only=veg_only, max_price_band=max_price_band,
        min_rating=min_rating, max_eta_minutes=max_eta_minutes, only_open=only_open, limit=limit,
    )


def get_menu(
    db, user: User, restaurant_id: str, veg_only: bool = False, diet: Diet | str | None = None,
    max_spice: int | None = None, max_price: int | None = None, exclude_allergens: list[str] | None = None,
) -> list[DishOut]:
    dishes = commerce.get_menu(
        db, restaurant_id, veg_only=veg_only, diet=diet, max_spice=max_spice, max_price=max_price,
        exclude_allergens=exclude_allergens,
    )
    return [DishOut.model_validate(d) for d in dishes]


def add_to_cart(db, user: User, dish_id: str, quantity: int = 1) -> CartOut:
    """quantity is a delta: positive adds, negative removes (e.g. -1, or -20 to clear it)."""
    cart = commerce.add_to_cart(db, user, dish_id, quantity)
    return _cart_out(cart)


def view_cart(db, user: User) -> CartOut:
    return _cart_out(commerce.view_cart(db, user))


def preview_order(db, user: User) -> PreviewOrderOut:
    confirmation = commerce.preview_order(db, user)
    cart = db.get(Cart, confirmation.cart_id)
    warnings = []
    if confirmation.total > commerce.BUDGET_CONFIRM_THRESHOLD:
        warnings.append(
            f"This order is above the Rs.{commerce.BUDGET_CONFIRM_THRESHOLD} threshold -- "
            "get the user's explicit yes before calling place_order."
        )
    cart_out = _cart_out(cart)
    return PreviewOrderOut(
        confirmation_id=confirmation.id,
        restaurant_id=confirmation.restaurant_id,
        items=cart_out.items,
        total=confirmation.total,
        eta_minutes=confirmation.eta_minutes,
        expires_at=confirmation.expires_at,
        warnings=warnings,
    )


def place_order(db, user: User, confirmation_id: str) -> OrderOut:
    order = commerce.place_order(db, user, confirmation_id)
    return OrderOut.model_validate(order)


def track_order(db, user: User, order_id: str) -> OrderOut:
    order = commerce.track_order(db, user, order_id)
    return OrderOut.model_validate(order)


def cancel_order(db, user: User, order_id: str) -> OrderOut:
    order = commerce.cancel_order(db, user, order_id)
    return OrderOut.model_validate(order)


IMPL = {
    "search_restaurants": search_restaurants,
    "get_menu": get_menu,
    "add_to_cart": add_to_cart,
    "view_cart": view_cart,
    "preview_order": preview_order,
    "place_order": place_order,
    "track_order": track_order,
    "cancel_order": cancel_order,
}
