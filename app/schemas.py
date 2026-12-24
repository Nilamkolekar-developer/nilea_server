"""Data the app sends to the server."""
from datetime import date
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator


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
    # Pieces that are left. None is not counted.
    stock: int | None = Field(default=None, ge=0, le=10**6)
    # The number the admin saw. Pieces that were sold since then stay sold.
    stockBefore: int | None = None
    collections: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(
        default=[], max_length=20
    )


class StockItemIn(BaseModel):
    id: int
    stock: int | None = Field(ge=0, le=10**6)
    stockBefore: int | None


class StockIn(BaseModel):
    items: list[StockItemIn] = Field(min_length=1, max_length=2000)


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
    coupon: str = Field(default="", max_length=20)
    # The total the customer saw.
    total: int


class CouponCodeIn(BaseModel):
    code: str = Field(min_length=1, max_length=40)


class CouponIn(BaseModel):
    code: str = Field(min_length=3, max_length=20, pattern=r"^[A-Z0-9]+$")
    isPercent: bool
    value: int = Field(ge=1, le=100000)
    minTotal: int = Field(default=0, ge=0, le=10**7)
    maxDiscount: int = Field(default=0, ge=0, le=10**6)
    ends: date | None = None
    # Only one order for each phone number.
    once: bool = False
    # Every customer sees it in the bag. Otherwise they need to know the code.
    shown: bool = True

    @field_validator("code", mode="before")
    @classmethod
    def clean_code(cls, code):
        return code.strip().upper() if isinstance(code, str) else code

    @model_validator(mode="after")
    def never_free(self):
        # An order must cost something, or the payment page does not work.
        if self.isPercent and self.value > 90:
            raise ValueError("The discount can be 90% at most")
        if not self.isPercent and self.minTotal <= self.value:
            raise ValueError("The smallest order must be more than the discount")
        return self


class PayIn(BaseModel):
    key: str = Field(min_length=8, max_length=64)


class MyOrdersIn(BaseModel):
    # Keys of the orders that a guest placed on this device.
    keys: list[Annotated[str, Field(min_length=8, max_length=64)]] = Field(
        default=[], max_length=50
    )


class ReturnIn(PayIn):
    model_config = ConfigDict(str_strip_whitespace=True)

    reason: str = Field(min_length=3, max_length=500)


class OrderRefundedIn(BaseModel):
    refunded: bool


class OrderStatusIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    status: Literal[
        "New", "Confirmed", "Packed", "Shipped", "Delivered", "Cancelled",
        "Return requested", "Pickup planned", "Picked up", "Returned", "Return declined",
    ]
    # Only used when the order is shipped.
    courier: str = Field(default="", max_length=60)
    tracking: str = Field(default="", max_length=60)
    trackingUrl: str = Field(default="", max_length=300, pattern=r"^(https?://\S+)?$")
    # Only used, and needed, when a pickup is planned.
    pickup: AwareDatetime | None = None


class OrderExpectedIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    day: date
    # Why it is later. The customer sees this.
    note: str = Field(default="", max_length=200)


class OrderRiderIn(BaseModel):
    # Account of the delivery person. 0 is nobody.
    rider: int = Field(ge=0)


class DeliveryDoneIn(BaseModel):
    # What the delivery person saw, so tapping twice changes nothing more.
    status: Literal["Shipped", "Pickup planned"]


class TeamIn(BaseModel):
    email: str = Field(max_length=200)
    # "customer" takes the access away.
    role: Literal["customer", "manager", "delivery"]


class TeamNameIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=60)


class TrackIn(BaseModel):
    id: int = Field(ge=1, le=10**9)
    phone: str = Field(pattern=r"^[6-9][0-9]{9}$")


class OrderPaidIn(BaseModel):
    paid: bool