from __future__ import annotations

import enum
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, Float, ForeignKey, Integer, Numeric, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _now() -> datetime:
    return datetime.now(UTC)


def _enum(cls):
    """Store enum values as short strings and always load them back as the enum."""
    return SAEnum(cls, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e])


class Role(str, enum.Enum):
    FARMER = "farmer"
    BUYER = "buyer"


class OfferStatus(str, enum.Enum):
    PENDING = "pending"  # offered, buyer has not answered
    ACCEPTED = "accepted"  # buyer confirmed the full quantity
    PARTIALLY_ACCEPTED = "partially_accepted"  # buyer confirmed less than offered
    REJECTED = "rejected"
    CANCELLED = "cancelled"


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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    # Public profile details. The row is created the first time it is needed.
    profile: Mapped["Profile | None"] = relationship(back_populates="user", uselist=False, lazy="joined")
    # Private structured location (district and optional exact GPS). See Location.
    place: Mapped["Location | None"] = relationship(back_populates="user", uselist=False)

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
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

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
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    farmer: Mapped[User] = relationship()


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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    buyer: Mapped[User] = relationship()


class Offer(Base):
    __tablename__ = "offers"

    id: Mapped[int] = mapped_column(primary_key=True)
    harvest_id: Mapped[int] = mapped_column(ForeignKey("harvest_plans.id"), index=True)
    demand_id: Mapped[int] = mapped_column(ForeignKey("demand_listings.id"), index=True)
    quantity_offered_kg: Mapped[int] = mapped_column(Integer)
    quantity_confirmed_kg: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[OfferStatus] = mapped_column(_enum(OfferStatus), default=OfferStatus.PENDING)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    harvest: Mapped[HarvestPlan] = relationship()
    demand: Mapped[DemandListing] = relationship()
