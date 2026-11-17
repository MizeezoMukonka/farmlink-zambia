"""FarmLink matching engine.

Pure functions only: no database, no web framework. This is the part of the
system that decides whether FarmLink works, so it is kept small and fully
unit-tested.

Quantities are whole kilograms. Prices are Decimal (Kwacha per kg).

How matching works
------------------
1. Market buyers (trader, restaurant, retailer, institution) are served first,
   highest price first, then earliest listing first.
2. Whatever is left is the *surplus*. This is what triggers the early warning.
3. The surplus is then suggested to alternative channels: processors first,
   then food recovery partners, highest price first within each group.
4. Anything still left has no suggested destination yet ("unplaced").

Matching produces *suggestions*. A suggestion is not an offer and not a sale.
Only a confirmed order (see services.py) counts as produce with a destination.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

MARKET_BUYER_TYPES = frozenset({"trader", "restaurant", "retailer", "institution"})
ALTERNATIVE_BUYER_TYPES = frozenset({"processor", "food_recovery"})
ALL_BUYER_TYPES = MARKET_BUYER_TYPES | ALTERNATIVE_BUYER_TYPES

# Processors pay something; food recovery partners usually take donations.
_ALTERNATIVE_RANK = {"processor": 0, "food_recovery": 1}


@dataclass(frozen=True)
class Demand:
    """Remaining demand from one buyer listing."""

    id: int
    buyer_type: str
    remaining_kg: int
    price_per_kg: Decimal


@dataclass(frozen=True)
class Allocation:
    demand_id: int
    quantity_kg: int


@dataclass(frozen=True)
class MatchResult:
    market: tuple[Allocation, ...]
    alternative: tuple[Allocation, ...]
    matched_market_kg: int
    surplus_kg: int  # available minus market matches: the early-warning number
    alternative_kg: int
    unplaced_kg: int  # no suggested destination at all


@dataclass(frozen=True)
class HarvestStatus:
    """Everything a farmer needs to see about one harvest plan."""

    expected_kg: int
    confirmed_kg: int  # buyer accepted: has a confirmed destination
    offered_kg: int  # offer sent, buyer has not answered yet
    available_kg: int  # neither confirmed nor offered
    matched_market_kg: int  # suggested to market buyers (not yet offered)
    surplus_kg: int  # available minus matched_market: potential waste
    alternative_kg: int  # suggested to processors / recovery partners
    unplaced_kg: int  # available with no suggested destination
    needs_attention_kg: int  # expected minus confirmed
    surplus_warning: bool


def _allocate(quantity_kg: int, demands: list[Demand]) -> tuple[list[Allocation], int]:
    left = quantity_kg
    allocations: list[Allocation] = []
    for demand in demands:
        if left <= 0:
            break
        take = min(left, demand.remaining_kg)
        if take > 0:
            allocations.append(Allocation(demand.id, take))
            left -= take
    return allocations, left


def match(available_kg: int, demands: list[Demand]) -> MatchResult:
    """Suggest destinations for `available_kg` of produce."""
    if available_kg < 0:
        raise ValueError("available_kg cannot be negative")
    for d in demands:
        if d.buyer_type not in ALL_BUYER_TYPES:
            raise ValueError(f"unknown buyer type: {d.buyer_type!r}")
        if d.remaining_kg < 0:
            raise ValueError("remaining_kg cannot be negative")

    market = sorted(
        (d for d in demands if d.buyer_type in MARKET_BUYER_TYPES and d.remaining_kg > 0),
        key=lambda d: (-d.price_per_kg, d.id),
    )
    alternative = sorted(
        (d for d in demands if d.buyer_type in ALTERNATIVE_BUYER_TYPES and d.remaining_kg > 0),
        key=lambda d: (_ALTERNATIVE_RANK[d.buyer_type], -d.price_per_kg, d.id),
    )

    market_allocs, surplus = _allocate(available_kg, market)
    alt_allocs, unplaced = _allocate(surplus, alternative)

    return MatchResult(
        market=tuple(market_allocs),
        alternative=tuple(alt_allocs),
        matched_market_kg=available_kg - surplus,
        surplus_kg=surplus,
        alternative_kg=surplus - unplaced,
        unplaced_kg=unplaced,
    )


def build_status(
    expected_kg: int, confirmed_kg: int, offered_kg: int, demands: list[Demand]
) -> tuple[HarvestStatus, MatchResult]:
    """Combine a harvest plan's numbers with current demand into one status."""
    if min(expected_kg, confirmed_kg, offered_kg) < 0:
        raise ValueError("quantities cannot be negative")
    available = expected_kg - confirmed_kg - offered_kg
    if available < 0:
        raise ValueError("confirmed plus offered quantity exceeds the expected harvest")

    result = match(available, demands)
    status = HarvestStatus(
        expected_kg=expected_kg,
        confirmed_kg=confirmed_kg,
        offered_kg=offered_kg,
        available_kg=available,
        matched_market_kg=result.matched_market_kg,
        surplus_kg=result.surplus_kg,
        alternative_kg=result.alternative_kg,
        unplaced_kg=result.unplaced_kg,
        needs_attention_kg=expected_kg - confirmed_kg,
        surplus_warning=result.surplus_kg > 0,
    )
    return status, result
