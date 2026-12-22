from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.commerce import add_to_cart, view_cart, set_cart_item_quantity, cart_subtotal, CommerceError
from app.database import get_db
from app.models import User
from app.schemas import AddToCartRequest, CartOut, CartItemOut

router = APIRouter(prefix="/api/cart", tags=["cart"])


def _to_cart_out(cart) -> CartOut:
    items = [
        CartItemOut(id=i.id, dish=i.dish, quantity=i.quantity, line_total=i.dish.price * i.quantity)
        for i in cart.items
    ]
    return CartOut(id=cart.id, restaurant_id=cart.restaurant_id, items=items, subtotal=cart_subtotal(cart))


@router.get("", response_model=CartOut)
def get_cart(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _to_cart_out(view_cart(db, user))


@router.post("/items", response_model=CartOut)
def add_item(body: AddToCartRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        cart = add_to_cart(db, user, body.dish_id, body.quantity)
    except CommerceError as e:
        raise HTTPException(status_code=400, detail={"code": e.code, "message": e.message})
    return _to_cart_out(cart)


@router.patch("/items/{dish_id}", response_model=CartOut)
def update_item(dish_id: str, quantity: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        cart = set_cart_item_quantity(db, user, dish_id, quantity)
    except CommerceError as e:
        raise HTTPException(status_code=400, detail={"code": e.code, "message": e.message})
    return _to_cart_out(cart)
