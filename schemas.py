"""Pydantic request models."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Diet = Literal["veg", "non_veg", "jain", "eggetarian"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Profile(Strict):
    name: str = Field(min_length=1, max_length=80)
    address: str = Field(default="", max_length=300)
    city: str = Field(min_length=2, max_length=60)
    diet: Diet = "veg"
    allergies: list[str] = Field(default_factory=list, max_length=20)
    budget: int = Field(default=500, ge=50, le=100000)


class Signup(Profile):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def lower(cls, value: str) -> str:
        return value.lower()


class Login(Strict):
    email: str
    password: str


class EvalToken(Strict):
    diet: Diet = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Pune"
    budget: int = Field(default=500, ge=50, le=100000)


class CartChange(Strict):
    dish_id: int
    quantity: int = Field(default=1, ge=0, le=20)
    mode: Literal["add", "set"] = "add"


class PlaceOrder(Strict):
    confirmation_id: str = ""
    user_approved: bool = False
    high_value_approved: bool = False


class Chat(Strict):
    message: str = Field(min_length=1, max_length=500)
