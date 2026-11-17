from decimal import Decimal

import pytest

from app.matching import Demand, build_status, match


def D(id, buyer_type, kg, price):
    return Demand(id=id, buyer_type=buyer_type, remaining_kg=kg, price_per_kg=Decimal(str(price)))


# The worked example from the project document: 500 kg of tomatoes,
# buyers want 100 + 50 + 100 kg.
TOMATO_MARKET = [D(1, "trader", 100, 16), D(2, "restaurant", 50, 18), D(3, "trader", 100, 15)]
TOMATO_ALT = [
    D(4, "processor", 150, 9),
    D(5, "processor", 60, 7),
    D(6, "food_recovery", 80, 0),
]


def test_tomato_example_flags_250kg_surplus():
    r = match(500, TOMATO_MARKET)
    assert r.matched_market_kg == 250
    assert r.surplus_kg == 250
    assert r.unplaced_kg == 250  # no alternative channels registered yet


def test_surplus_goes_to_alternatives_in_order():
    r = match(500, TOMATO_MARKET + TOMATO_ALT)
    assert r.surplus_kg == 250
    # processors first (150 then 60), then recovery partner takes the last 40
    assert [(a.demand_id, a.quantity_kg) for a in r.alternative] == [(4, 150), (5, 60), (6, 40)]
    assert r.alternative_kg == 250
    assert r.unplaced_kg == 0


def test_demand_exceeds_supply_no_surplus():
    r = match(100, TOMATO_MARKET)
    assert r.matched_market_kg == 100
    assert r.surplus_kg == 0
    assert r.unplaced_kg == 0
    # highest price served first: restaurant (K18) then trader at K16
    assert [(a.demand_id, a.quantity_kg) for a in r.market] == [(2, 50), (1, 50)]


def test_multiple_buyers_same_price_earlier_listing_first():
    r = match(60, [D(7, "trader", 50, 10), D(3, "trader", 50, 10)])
    assert [(a.demand_id, a.quantity_kg) for a in r.market] == [(3, 50), (7, 10)]


def test_zero_supply_and_zero_demand():
    assert match(0, TOMATO_MARKET).matched_market_kg == 0
    r = match(300, [])
    assert r.surplus_kg == 300 and r.unplaced_kg == 300


def test_exhausted_demand_is_ignored():
    r = match(100, [D(1, "trader", 0, 20), D(2, "trader", 100, 10)])
    assert [(a.demand_id, a.quantity_kg) for a in r.market] == [(2, 100)]


def test_alternatives_never_take_stock_before_market_buyers():
    # Processor pays more, but market buyers are served first by design.
    r = match(100, [D(1, "trader", 100, 5), D(2, "processor", 100, 50)])
    assert [a.demand_id for a in r.market] == [1]
    assert r.alternative == ()


def test_invalid_input_rejected():
    with pytest.raises(ValueError):
        match(-1, [])
    with pytest.raises(ValueError):
        match(10, [D(1, "wizard", 10, 5)])
    with pytest.raises(ValueError):
        match(10, [D(1, "trader", -5, 5)])


# --- status: offered vs matched vs confirmed ---------------------------------


def test_status_with_no_activity():
    s, _ = build_status(500, 0, 0, TOMATO_MARKET)
    assert (s.expected_kg, s.confirmed_kg, s.offered_kg, s.available_kg) == (500, 0, 0, 500)
    assert s.matched_market_kg == 250 and s.surplus_kg == 250
    assert s.surplus_warning is True
    assert s.needs_attention_kg == 500


def test_status_after_processor_confirms_150():
    # Document example: matched to buyers 250, confirmed with processor 150,
    # remaining unplaced 100.
    remaining_processor = [D(4, "processor", 0, 9)]  # processor demand now used up
    s, _ = build_status(500, 150, 0, TOMATO_MARKET + remaining_processor)
    assert s.confirmed_kg == 150
    assert s.matched_market_kg == 250
    assert s.surplus_kg == 100
    assert s.unplaced_kg == 100
    assert s.needs_attention_kg == 350


def test_pending_offer_is_not_confirmed_and_not_counted_as_saved():
    s, _ = build_status(500, 0, 200, TOMATO_MARKET)
    assert s.offered_kg == 200
    assert s.confirmed_kg == 0  # an unanswered offer is not a sale
    assert s.available_kg == 300
    assert s.needs_attention_kg == 500


def test_everything_confirmed_means_nothing_needs_attention():
    s, _ = build_status(100, 100, 0, [])
    assert s.needs_attention_kg == 0
    assert s.surplus_warning is False


def test_status_rejects_overcommitted_harvest():
    with pytest.raises(ValueError):
        build_status(100, 80, 30, [])
