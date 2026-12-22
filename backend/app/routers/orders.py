from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.commerce import preview_order, place_order, track_order, cancel_order, CommerceError, cart_subtotal
from app.database import get_db
from app.models import User
from app.routers.cart import _to_cart_out
from app.schemas import PreviewOrderOut, PlaceOrderRequest, OrderOut

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("/preview", response_model=PreviewOrderOut)
def preview(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        confirmation = preview_order(db, user)
    except CommerceError as e:
        raise HTTPException(status_code=400, detail={"code": e.code, "message": e.message})

    from app.models import Cart
    cart = db.get(Cart, confirmation.cart_id)
    cart_out = _to_cart_out(cart)
    warnings = []
    if confirmation.total > 2000:
        warnings.append("This order is above ₹2000 -- please confirm explicitly before placing it.")

    return PreviewOrderOut(
        confirmation_id=confirmation.id,
        restaurant_id=confirmation.restaurant_id,
        items=cart_out.items,
        total=confirmation.total,
        eta_minutes=confirmation.eta_minutes,
        expires_at=confirmation.expires_at,
        warnings=warnings,
    )


@router.post("/place", response_model=OrderOut)
def place(body: PlaceOrderRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        order = place_order(db, user, body.confirmation_id)
    except CommerceError as e:
        raise HTTPException(status_code=400, detail={"code": e.code, "message": e.message})
    return order


@router.get("/{order_id}", response_model=OrderOut)
def track(order_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        order = track_order(db, user, order_id)
    except CommerceError as e:
        raise HTTPException(status_code=404, detail={"code": e.code, "message": e.message})
    return order


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel(order_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        order = cancel_order(db, user, order_id)
    except CommerceError as e:
        raise HTTPException(status_code=400, detail={"code": e.code, "message": e.message})
    return order
