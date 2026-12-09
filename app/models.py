from __future__ import annotations

import enum
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Index, Integer, Numeric, String, text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from .database import Base


def _now() -> datetime:
    return datetime.now(UTC)


class UTCDateTime(TypeDecorator):
    """A time that always comes back as UTC.

    SQLite drops the timezone, so a plain DateTime(timezone=True) returns naive times and the
    API would send "2026-11-23T22:02:16" with no zone, which browsers read as local time.
    The database column is unchanged, so no migration is needed.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value  # naive values are taken to be UTC already
        return value.astimezone(UTC)

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


def _enum(cls):
    """Store enum values as short strings and always load them back as the enum."""
    return SAEnum(cls, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e])


class Role(str, enum.Enum):
    FARMER = "farmer"
    BUYER = "buyer"
    COURIER = "courier"


class OfferStatus(str, enum.Enum):
    PENDING = "pending"  # offered, buyer has not answered
    ACCEPTED = "accepted"  # buyer confirmed the full quantity
    PARTIALLY_ACCEPTED = "partially_accepted"  # buyer confirmed less than offered
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class EnquiryStatus(str, enum.Enum):
    PENDING = "pending"  # buyer asked, farmer has not answered
    ACCEPTED = "accepted"  # farmer agreed to sell; the quantity is held for the buyer
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    COMPLETED = "completed"  # farmer marked the sale as done


# Statuses whose quantity counts as a confirmed destination.
CONFIRMED_STATUSES = (OfferStatus.ACCEPTED, OfferStatus.PARTIALLY_ACCEPTED)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[Role] = mapped_column(_enum(Role))
    buyer_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    location: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now)
    # Sign-in tokens issued before this time are refused (set when the password changes).
    password_changed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    # Email about enquiries and replies. On by default; each person can switch it off.
    # When, and which version of the Terms and Privacy Policy, this person agreed to at sign-up.
    # Empty for accounts made before consent was recorded.
    terms_accepted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    terms_version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    email_notifications: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")

    # Public profile details. The row is created the first time it is needed.
    profile: Mapped["Profile | None"] = relationship(back_populates="user", uselist=False, lazy="joined")
    # Private structured location (district and optional exact GPS). See Location.
    place: Mapped["Location | None"] = relationship(back_populates="user", uselist=False)
    courier_profile: Mapped["CourierProfile | None"] = relationship(uselist=False, viewonly=True)

    @property
    def picture_url(self) -> str | None:
        if self.profile is not None and self.profile.picture:
            return f"/media/profiles/{self.profile.picture}"
        return None


class Profile(Base):
    """Public-facing profile. Private account data (email, password) stays on User."""

    __tablename__ = "profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    description: Mapped[str] = mapped_column(String(500), default="", server_default="")
    picture: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Nothing in the app sets this yet. Registering never makes anyone "verified".
    verification_status: Mapped[str] = mapped_column(String(20), default="unverified", server_default="unverified")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now, onupdate=_now)

    user: Mapped[User] = relationship(back_populates="profile")


class Location(Base):
    """Where a farmer's farm or a buyer's business is. PRIVATE.

    Province, district and town are shown publicly as a general area. The exact
    latitude and longitude are never returned by any endpoint except to their
    owner, and distances shown to others use a coarsened point (see geo.py).
    """

    __tablename__ = "locations"
    __table_args__ = (
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="ck_locations_coordinates_pair"),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    province: Mapped[str] = mapped_column(String(40))
    district: Mapped[str] = mapped_column(String(60))
    town: Mapped[str | None] = mapped_column(String(80), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(10), default="manual")  # "manual" or "gps"
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now, onupdate=_now)

    user: Mapped[User] = relationship(back_populates="place")


class HarvestPlan(Base):
    __tablename__ = "harvest_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    crop: Mapped[str] = mapped_column(String(60), index=True)
    quantity_kg: Mapped[int] = mapped_column(Integer)
    expected_date: Mapped[date] = mapped_column(Date)
    asking_price_per_kg: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    location: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now)

    # Marketplace details. quantity_kg and asking_price_per_kg are in `unit` (kg unless stated).
    category: Mapped[str] = mapped_column(String(30), default="other", server_default="other")
    unit: Mapped[str] = mapped_column(String(10), default="kg", server_default="kg")
    minimum_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str] = mapped_column(String(500), default="", server_default="")
    quality: Mapped[str] = mapped_column(String(120), default="", server_default="")
    currency: Mapped[str] = mapped_column(String(3), default="ZMW", server_default="ZMW")
    updated_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), default=_now, onupdate=_now, nullable=True)

    farmer: Mapped[User] = relationship()
    images: Mapped[list["ProduceImage"]] = relationship(
        cascade="all, delete-orphan", order_by="ProduceImage.id", lazy="selectin"
    )


class ProduceImage(Base):
    """A photo of a listing. `filename` is a random name we generated, never the uploaded one."""

    __tablename__ = "produce_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    harvest_id: Mapped[int] = mapped_column(ForeignKey("harvest_plans.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now)

    @property
    def url(self) -> str:
        return f"/media/produce/{self.filename}"


class DemandListing(Base):
    __tablename__ = "demand_listings"

    id: Mapped[int] = mapped_column(primary_key=True)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    crop: Mapped[str] = mapped_column(String(60), index=True)
    quantity_kg: Mapped[int] = mapped_column(Integer)
    price_per_kg: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    needed_by: Mapped[date] = mapped_column(Date)
    location: Mapped[str] = mapped_column(String(120))
    is_open: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now)

    buyer: Mapped[User] = relationship()


class Offer(Base):
    __tablename__ = "offers"

    id: Mapped[int] = mapped_column(primary_key=True)
    harvest_id: Mapped[int] = mapped_column(ForeignKey("harvest_plans.id"), index=True)
    demand_id: Mapped[int] = mapped_column(ForeignKey("demand_listings.id"), index=True)
    quantity_offered_kg: Mapped[int] = mapped_column(Integer)
    quantity_confirmed_kg: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[OfferStatus] = mapped_column(_enum(OfferStatus), default=OfferStatus.PENDING)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now)
    responded_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)

    harvest: Mapped[HarvestPlan] = relationship()
    demand: Mapped[DemandListing] = relationship()


class Enquiry(Base):
    """A buyer asking a farmer to sell some of a marketplace listing. Works for every unit."""

    __tablename__ = "enquiries"

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("harvest_plans.id"), index=True)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)  # in the listing's unit
    proposed_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)  # per unit, optional
    message: Mapped[str] = mapped_column(String(500), default="", server_default="")
    status: Mapped[EnquiryStatus] = mapped_column(_enum(EnquiryStatus), default=EnquiryStatus.PENDING)
    response: Mapped[str] = mapped_column(String(300), default="", server_default="")  # the farmer's note
    # False after the farmer answers or cancels, until the buyer opens their enquiries.
    buyer_seen: Mapped[bool] = mapped_column(default=True, server_default="1")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now, onupdate=_now)
    responded_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)

    listing: Mapped[HarvestPlan] = relationship()
    buyer: Mapped[User] = relationship()


# Enquiry statuses that hold quantity back from other buyers.
ENQUIRY_HELD = (EnquiryStatus.PENDING, EnquiryStatus.ACCEPTED, EnquiryStatus.COMPLETED)


class PasswordReset(Base):
    """A one-time link to choose a new password. Only a hash of the secret is stored."""

    __tablename__ = "password_resets"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class DeliveryStatus(str, enum.Enum):
    REQUESTED = "requested"  # waiting for a courier to take it
    ACCEPTED = "accepted"  # a courier has taken it
    PICKED_UP = "picked_up"  # the courier has the produce
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


# A delivery still in progress. An enquiry can have only one of these at a time.
DELIVERY_LIVE = (DeliveryStatus.REQUESTED, DeliveryStatus.ACCEPTED, DeliveryStatus.PICKED_UP)
VEHICLES = ("bicycle", "motorbike", "car", "van", "truck")


class CourierProfile(Base):
    """What a courier offers: a vehicle and the provinces they will work in."""

    __tablename__ = "courier_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    vehicle: Mapped[str] = mapped_column(String(20))
    provinces: Mapped[str] = mapped_column(String(300))  # province names joined with "|"
    available: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now, onupdate=_now)

    @property
    def covers(self) -> list[str]:
        return [p for p in self.provinces.split("|") if p]


class Delivery(Base):
    """A request to carry the produce of an accepted enquiry from the farmer to the buyer."""

    __tablename__ = "deliveries"
    __table_args__ = (
        Index(
            "uq_deliveries_one_live",
            "enquiry_id",
            unique=True,
            sqlite_where=text("status IN ('requested','accepted','picked_up')"),
            postgresql_where=text("status IN ('requested','accepted','picked_up')"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    enquiry_id: Mapped[int] = mapped_column(ForeignKey("enquiries.id"), index=True)
    courier_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    requested_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[DeliveryStatus] = mapped_column(_enum(DeliveryStatus), default=DeliveryStatus.REQUESTED)
    note: Mapped[str] = mapped_column(String(300), default="", server_default="")  # where and when, written by the requester
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now, onupdate=_now)
    accepted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    picked_up_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)

    enquiry: Mapped[Enquiry] = relationship(backref="deliveries")
    courier: Mapped["User | None"] = relationship(foreign_keys=[courier_id])
    requested_by: Mapped[User] = relationship(foreign_keys=[requested_by_id])
