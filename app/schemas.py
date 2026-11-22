from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .matching import ALL_BUYER_TYPES

BuyerType = Literal["trader", "restaurant", "retailer", "institution", "processor", "food_recovery"]
assert set(BuyerType.__args__) == set(ALL_BUYER_TYPES)


def _clean(value: str) -> str:
    return " ".join(value.split())


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=120)
    role: Literal["farmer", "buyer"]
    buyer_type: BuyerType | None = None
    location: str = Field(min_length=1, max_length=120)

    @field_validator("name", "location")
    @classmethod
    def tidy(cls, v: str) -> str:
        return _clean(v)

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: str) -> str:
        return v.lower()


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)
    id: int
    email: str
    name: str
    role: str
    buyer_type: str | None
    location: str
    picture_url: str | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class _CropMixin(BaseModel):
    crop: str = Field(min_length=1, max_length=60)

    @field_validator("crop")
    @classmethod
    def normalise_crop(cls, v: str) -> str:
        return _clean(v).lower()


class HarvestIn(_CropMixin):
    quantity_kg: int = Field(gt=0, le=1_000_000)
    expected_date: date
    asking_price_per_kg: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    location: str = Field(min_length=1, max_length=120)


class HarvestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    crop: str
    quantity_kg: int
    expected_date: date
    asking_price_per_kg: Decimal
    location: str


class DemandIn(_CropMixin):
    quantity_kg: int = Field(gt=0, le=1_000_000)
    price_per_kg: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    needed_by: date
    location: str = Field(min_length=1, max_length=120)


class DemandOut(BaseModel):
    id: int
    crop: str
    quantity_kg: int
    remaining_kg: int
    price_per_kg: Decimal
    needed_by: date
    location: str
    is_open: bool
    buyer_id: int
    buyer_name: str
    buyer_type: str | None


class OfferIn(BaseModel):
    harvest_id: int
    demand_id: int
    quantity_kg: int = Field(gt=0)


class OfferRespondIn(BaseModel):
    accept: bool
    quantity_kg: int | None = Field(default=None, gt=0)


class OfferOut(BaseModel):
    id: int
    harvest_id: int
    demand_id: int
    crop: str
    quantity_offered_kg: int
    quantity_confirmed_kg: int
    status: str
    farmer_id: int
    farmer_name: str
    buyer_id: int
    buyer_name: str
    buyer_type: str | None
    price_per_kg: Decimal
    created_at: datetime
    responded_at: datetime | None


class SuggestionOut(BaseModel):
    demand_id: int
    buyer_id: int
    buyer_name: str
    buyer_type: str
    price_per_kg: Decimal
    quantity_kg: int


class StatusOut(BaseModel):
    expected_kg: int
    confirmed_kg: int
    offered_kg: int
    available_kg: int
    matched_market_kg: int
    surplus_kg: int
    alternative_kg: int
    unplaced_kg: int
    needs_attention_kg: int
    surplus_warning: bool


class HarvestStatusOut(BaseModel):
    harvest: HarvestOut
    status: StatusOut
    market_suggestions: list[SuggestionOut]
    alternative_suggestions: list[SuggestionOut]


class DashboardOut(BaseModel):
    harvests: list[HarvestStatusOut]
    total_expected_kg: int
    total_confirmed_kg: int
    total_offered_kg: int
    total_surplus_warning_kg: int
    confirmed_to_alternatives_kg: int


# --- profiles -----------------------------------------------------------------


class ProfileUpdate(BaseModel):
    """Only these fields can be changed. Email, role and buyer type cannot.
    Location is changed through /locations/me."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def tidy(cls, v: str | None) -> str | None:
        return None if v is None else _clean(v)

    @field_validator("description")
    @classmethod
    def tidy_description(cls, v: str | None) -> str | None:
        return None if v is None else v.strip()


class MyProfileOut(BaseModel):
    """Private view: what the signed-in person sees about themselves."""

    id: int
    email: str
    name: str
    role: str
    buyer_type: str | None
    location: str
    description: str
    picture_url: str | None
    verification_status: str
    member_since: datetime


class PublicListingOut(BaseModel):
    crop: str
    quantity_kg: int
    asking_price_per_kg: Decimal
    expected_date: date
    location: str


class PublicProfileOut(BaseModel):
    """Public view. It must never gain email, phone, password or coordinates."""

    id: int
    name: str
    role: str
    buyer_type: str | None
    location: str
    description: str
    picture_url: str | None
    verification_status: str
    member_since: datetime
    province: str | None = None
    district: str | None = None
    distance_km: int | None = None  # approximate, rounded to 5 km; None if either place is unknown
    listings: list[PublicListingOut]


# --- locations ----------------------------------------------------------------


class LocationIn(BaseModel):
    province: str = Field(min_length=1, max_length=40)
    district: str = Field(min_length=1, max_length=60)
    town: str | None = Field(default=None, max_length=80)
    latitude: float | None = None
    longitude: float | None = None

    @field_validator("province", "district")
    @classmethod
    def tidy_name(cls, v: str) -> str:
        return _clean(v)

    @field_validator("town")
    @classmethod
    def tidy_town(cls, v: str | None) -> str | None:
        v = _clean(v) if v else ""
        return v or None


class LocationOut(BaseModel):
    """Private: returned only to the person it belongs to."""

    model_config = ConfigDict(from_attributes=True)
    province: str
    district: str
    town: str | None
    latitude: float | None
    longitude: float | None
    source: str


class DistrictOut(BaseModel):
    name: str
    lat: float
    lon: float


class ProvinceOut(BaseModel):
    name: str
    districts: list[DistrictOut]


# --- nearby farms -------------------------------------------------------------


class NearbyProductOut(BaseModel):
    crop: str
    available_kg: int
    asking_price_per_kg: Decimal
    expected_date: date


class NearbyFarmerOut(BaseModel):
    """Public information only. No email, phone or coordinates."""

    farmer_id: int
    name: str
    picture_url: str | None
    location: str  # general area, for example "Chongwe"
    province: str | None
    district: str | None
    verification_status: str
    distance_km: int | None  # approximate, rounded to 5 km
    products: list[NearbyProductOut]


class SearchAreaOut(BaseModel):
    province: str | None
    district: str | None
    source: str  # "saved", "chosen" or "device"


class NearbyOut(BaseModel):
    results: list[NearbyFarmerOut]
    total: int  # farmers matching, before paging
    unlocated_count: int  # farmers with the produce who have not shared a location and were left out by the radius
    search_area: SearchAreaOut
    radius_km: int | None
