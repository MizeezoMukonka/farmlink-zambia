from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from . import catalog
from .matching import ALL_BUYER_TYPES

BuyerType = Literal["trader", "restaurant", "retailer", "institution", "processor", "food_recovery"]
assert set(BuyerType.__args__) == set(ALL_BUYER_TYPES)


def _clean(value: str) -> str:
    return " ".join(value.split())


# The passwords people try first. Not a full list, just the ones that fall in seconds.
_COMMON_PASSWORDS = {
    "password", "password1", "password123", "12345678", "123456789", "1234567890", "qwertyuiop", "qwerty123",
    "11111111", "00000000", "abcd1234", "iloveyou", "letmein1", "welcome1", "zambia123", "farmlink", "farmlink123",
}


def check_password_strength(password: str, email: str = "") -> None:
    """Raise ValueError for passwords that fall in seconds. Used when signing up and when changing."""
    pw, mail = password.lower(), email.lower()
    if pw in _COMMON_PASSWORDS or len(set(pw)) < 3 or (mail and (pw == mail or pw == mail.split("@")[0])):
        raise ValueError("That password is too easy to guess. Please choose a longer, less obvious one.")


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=120)
    role: Literal["farmer", "buyer", "courier"]
    buyer_type: BuyerType | None = None
    location: str = Field(min_length=1, max_length=120)
    # Couriers only: what they drive and which provinces they will work in.
    vehicle: Literal["bicycle", "motorbike", "car", "van", "truck"] | None = None
    covers: list[str] = Field(default_factory=list, max_length=10)
    # Agreement to the Terms of Use and Privacy Policy. Required: refused on the server, not only in the form.
    accept_terms: bool = False
    terms_version: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")

    @field_validator("name", "location")
    @classmethod
    def tidy(cls, v: str) -> str:
        return _clean(v)

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: str) -> str:
        return v.lower()

    @model_validator(mode="after")
    def password_not_obvious(self):
        check_password_strength(self.password, self.email)
        return self


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)
    id: int
    email: str
    name: str
    role: str
    buyer_type: str | None
    location: str
    picture_url: str | None = None
    email_notifications: bool = True


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=8, max_length=128)


class NotificationsIn(BaseModel):
    enabled: bool


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class _CropMixin(BaseModel):
    crop: str = Field(min_length=1, max_length=60)

    @field_validator("crop")
    @classmethod
    def normalise_crop(cls, v: str) -> str:
        return _clean(v).lower()


def _check_category(v: str | None) -> str | None:
    if v is not None and v not in catalog.CATEGORIES:
        raise ValueError("Please choose a category from the list.")
    return v


def _check_unit(v: str | None) -> str | None:
    if v is not None and v not in catalog.UNITS:
        raise ValueError("Please choose a unit from the list.")
    return v


class HarvestIn(_CropMixin):
    quantity_kg: int = Field(gt=0, le=1_000_000)  # in `unit`; the name is kept for compatibility
    expected_date: date
    asking_price_per_kg: Decimal = Field(ge=0, max_digits=10, decimal_places=2)  # per `unit`
    location: str = Field(min_length=1, max_length=120)
    category: str | None = None  # guessed from the crop when left out
    unit: str = "kg"
    minimum_order: int | None = Field(default=None, gt=0, le=1_000_000)
    description: str = Field(default="", max_length=500)
    quality: str = Field(default="", max_length=120)

    _cat = field_validator("category")(lambda cls, v: _check_category(v))
    _unit = field_validator("unit")(lambda cls, v: _check_unit(v))

    @field_validator("description", "quality")
    @classmethod
    def tidy_text(cls, v: str) -> str:
        return v.strip()

    @model_validator(mode="after")
    def minimum_fits(self):
        if self.minimum_order is not None and self.minimum_order > self.quantity_kg:
            raise ValueError("The minimum order cannot be more than the quantity you have.")
        return self


class HarvestUpdate(BaseModel):
    """Everything optional: send only what changes."""

    crop: str | None = Field(default=None, min_length=1, max_length=60)
    quantity_kg: int | None = Field(default=None, gt=0, le=1_000_000)
    expected_date: date | None = None
    asking_price_per_kg: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    location: str | None = Field(default=None, min_length=1, max_length=120)
    category: str | None = None
    unit: str | None = None
    minimum_order: int | None = Field(default=None, gt=0, le=1_000_000)
    description: str | None = Field(default=None, max_length=500)
    quality: str | None = Field(default=None, max_length=120)

    _cat = field_validator("category")(lambda cls, v: _check_category(v))
    _unit = field_validator("unit")(lambda cls, v: _check_unit(v))

    @field_validator("crop")
    @classmethod
    def normalise_crop(cls, v: str | None) -> str | None:
        return None if v is None else _clean(v).lower()

    @field_validator("description", "quality")
    @classmethod
    def tidy_text(cls, v: str | None) -> str | None:
        return None if v is None else v.strip()


class ImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    url: str


class HarvestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    crop: str
    quantity_kg: int
    expected_date: date
    asking_price_per_kg: Decimal
    location: str
    category: str = "other"
    unit: str = "kg"
    minimum_order: int | None = None
    description: str = ""
    quality: str = ""
    currency: str = "ZMW"
    status: str = "available"  # worked out from the numbers, see listings.derive_status
    available_quantity: int | None = None
    images: list[ImageOut] = []
    created_at: datetime | None = None
    updated_at: datetime | None = None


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
    available_kg: int  # in `unit`
    unit: str = "kg"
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


# --- marketplace --------------------------------------------------------------


class SellerOut(BaseModel):
    """The public face of the farmer on a listing."""

    id: int
    name: str
    picture_url: str | None
    location: str
    province: str | None
    district: str | None
    verification_status: str


class MarketListingOut(BaseModel):
    id: int
    crop: str
    category: str
    description: str
    quality: str
    quantity: int
    available_quantity: int
    unit: str
    price: Decimal  # per unit
    currency: str
    minimum_order: int | None
    expected_date: date
    status: str
    images: list[ImageOut]
    created_at: datetime | None
    updated_at: datetime | None
    seller: SellerOut
    distance_km: int | None  # approximate, rounded to 5 km; None when either place is unknown


class PublicProduceOut(BaseModel):
    """What anyone may see without an account. Deliberately a short, explicit list:
    no seller id, picture, profile link, distance or contact details."""

    id: int
    crop: str
    category: str
    description: str
    quality: str
    available_quantity: int
    unit: str
    price: Decimal
    currency: str
    minimum_order: int | None
    expected_date: date
    status: str
    images: list[ImageOut]
    updated_at: datetime | None
    seller_name: str
    province: str | None
    district: str | None


class PublicPageOut(BaseModel):
    results: list[PublicProduceOut]
    total: int


class MarketPageOut(BaseModel):
    results: list[MarketListingOut]
    total: int
    search_area: SearchAreaOut | None = None


class OptionOut(BaseModel):
    value: str
    label: str


class CatalogOut(BaseModel):
    currency: str
    categories: list[OptionOut]
    units: list[OptionOut]
    crop_categories: dict[str, str]


# --- purchase enquiries ----------------------------------------------------------------


class EnquiryIn(BaseModel):
    listing_id: int
    quantity: int = Field(gt=0, le=1_000_000)
    proposed_price: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)  # per unit, optional
    message: str = Field(default="", max_length=500)

    _msg = field_validator("message")(lambda cls, v: v.strip())


class EnquiryRespondIn(BaseModel):
    action: Literal["accept", "reject"]
    note: str = Field(default="", max_length=300)

    _note = field_validator("note")(lambda cls, v: v.strip())


class PartyOut(BaseModel):
    """The public face of someone in an enquiry. Never an email, phone number or exact place."""

    id: int
    name: str
    picture_url: str | None
    area: str
    buyer_type: str | None = None


class EnquiryListingOut(BaseModel):
    id: int
    crop: str
    unit: str
    price: Decimal
    currency: str
    status: str
    image_url: str | None


class EnquiryOut(BaseModel):
    id: int
    status: str
    quantity: int
    unit: str
    message: str
    response: str
    proposed_price: Decimal | None  # what the buyer offered per unit, if they said
    estimated_total: Decimal  # quantity x asking price; a guide only, the real price is agreed directly
    currency: str
    created_at: datetime
    updated_at: datetime
    responded_at: datetime | None
    listing: EnquiryListingOut
    buyer: PartyOut
    seller: PartyOut
    unread: bool  # True only for the buyer, while a reply has not been opened yet
    delivery: "DeliverySummaryOut | None" = None  # the latest delivery that was not cancelled


class EnquiryCountOut(BaseModel):
    count: int


# --- account settings -------------------------------------------------------------------


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


# --- couriers and deliveries ----------------------------------------------------------------


class CourierProfileIn(BaseModel):
    vehicle: Literal["bicycle", "motorbike", "car", "van", "truck"]
    covers: list[str] = Field(min_length=1, max_length=10)
    available: bool = True


class CourierProfileOut(BaseModel):
    vehicle: str
    covers: list[str]
    available: bool


class DeliveryRequestIn(BaseModel):
    enquiry_id: int
    note: str = Field(default="", max_length=300)

    @field_validator("note")
    @classmethod
    def tidy_note(cls, v: str) -> str:
        return _clean(v)


class DeliverySummaryOut(BaseModel):
    """Shown on an enquiry card."""

    id: int
    status: str
    courier_id: int | None
    courier_name: str | None
    vehicle: str | None


class DeliveryOut(BaseModel):
    """A job. Names appear only for the two people in the sale and for the courier who took the job."""

    id: int
    enquiry_id: int
    status: str
    crop: str
    quantity: int
    unit: str
    note: str
    pickup_area: str  # district and province only, never an exact place
    dropoff_area: str
    farmer_name: str | None
    buyer_name: str | None
    courier_id: int | None
    courier_name: str | None
    vehicle: str | None
    created_at: datetime
    accepted_at: datetime | None
    picked_up_at: datetime | None
    delivered_at: datetime | None
    mine: bool  # True when the viewer is the courier on this job


EnquiryOut.model_rebuild()
