"""Data the app sends to the server."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class LoginIn(BaseModel):
    email: str
    password: str


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=60, pattern=r"\S")
    email: str = Field(max_length=200, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")
    password: str = Field(min_length=8, max_length=200)


class PhotoIn(BaseModel):
    image: str


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    metal: str = Field(min_length=1, max_length=200)
    price: int = Field(gt=0, le=10**12)
    category: str = Field(min_length=1, max_length=100)
    image: str | None = None
    tag: Literal["", "New", "Bestseller"] = ""
    collections: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(
        default=[], max_length=20
    )


class ReviewIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=60)
    city: str = Field(default="", max_length=60)
    rating: int = Field(ge=1, le=5)
    text: str = Field(min_length=1, max_length=500)


class OrderItemIn(BaseModel):
    id: int
    quantity: int = Field(ge=1, le=10)
    size: str = Field(default="", max_length=20)


class OrderIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # Made once by the app, so sending again never creates a second order.
    key: str = Field(min_length=8, max_length=64)
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field(pattern=r"^[6-9][0-9]{9}$")
    address: str = Field(min_length=5, max_length=500)
    note: str = Field(default="", max_length=500)
    payment: Literal["cod", "online"] = "cod"
    # "latitude,longitude" if the customer used their current location.
    location: str = Field(default="", pattern=r"^(-?\d{1,2}\.\d{1,8},-?\d{1,3}\.\d{1,8})?$")
    items: list[OrderItemIn] = Field(min_length=1, max_length=50)
    # The total the customer saw.
    total: int


class OrderStatusIn(BaseModel):
    status: Literal["New", "Confirmed", "Delivered", "Cancelled"]


class OrderPaidIn(BaseModel):
    paid: bool