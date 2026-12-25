from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import Diet, OrderStatus


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    city: str
    diet: Diet = Diet.nonveg
    allergens: list[str] = []
    budget: int = 500
    address: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    token: str


class EvalTokenRequest(BaseModel):
    diet: Diet
    allergens: list[str] = []
    city: str
    budget: int = 500


class ProfileOut(BaseModel):
    city: str
    diet: Diet
    allergens: list[str]
    budget: int
    address: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class RestaurantOut(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    eta_minutes: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float

    model_config = ConfigDict(from_attributes=True)


class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=-20, le=20)


class CartItemOut(BaseModel):
    id: str
    dish: DishOut
    quantity: int
    line_total: int


class CartOut(BaseModel):
    id: str
    restaurant_id: Optional[str]
    items: list[CartItemOut]
    subtotal: int


class PreviewOrderOut(BaseModel):
    confirmation_id: str
    restaurant_id: str
    items: list[CartItemOut]
    total: int
    eta_minutes: int
    expires_at: datetime
    warnings: list[str] = []


class PlaceOrderRequest(BaseModel):
    confirmation_id: str


class OrderOut(BaseModel):
    id: str
    restaurant_id: str
    status: OrderStatus
    total: int
    eta_minutes: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
