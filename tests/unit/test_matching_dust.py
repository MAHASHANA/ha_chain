"""Leftover ("dust") handling and termination of the matching engine.

Persona simulation BUG-3 (rounding leftovers kept orders open and created
~$0.01 payments) and BUG-4 (``find_partial_matches`` could loop forever).
"""

from __future__ import annotations

import asyncio
import random
import uuid
from collections import defaultdict

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
from app.models.matching import LocalPayment, Match
from app.services import fx_rates, stellar_service
from app.services.matching_engine import MatchingEngine

MIN_USD = 0.05

# units of currency per 1 USD (rates from the persona run, plus two
# currencies worth more than a dollar)
RATES = {
    "USD": 1.0, "INR": 92.52, "EUR": 0.91, "GBP": 0.76, "MXN": 19.70,
    "NGN": 1365.96, "PHP": 63.78, "KWD": 0.30, "BHD": 0.37,
}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    async def _get_rate(src, tgt):
        return RATES[tgt.upper()] / RATES[src.upper()]

    async def _no_chain(*_a, **_k):
        return None

    monkeypatch.setattr(fx_rates, "get_rate", _get_rate)
    monkeypatch.setattr(stellar_service, "record_match_on_chain", _no_chain)


@pytest_asyncio.fixture
async def session():
    eng = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)
    async with factory() as sess:
        yield sess
    await eng.dispose()


def _uid() -> str:
    return str(uuid.uuid4())


async def test_float_residue_does_not_keep_order_open(session):
    """0.3 - 0.1 - 0.2 is 2.8e-17 in floats; the order must still close."""
    me = MatchingEngine(session)
    a = await me.submit_order(_uid(), "USD", "EUR", 300.30)
    for amount in (91.0, 182.0, 0.273):
        await me.submit_order(_uid(), "EUR", "USD", amount)

    await me.find_partial_matches(a)

    assert a.status == "fully_matched"
    assert a.amount_unmatched == 0.0


async def test_rounding_leftover_closes_order_and_stays_on_record(session):
    me = MatchingEngine(session)
    a = await me.submit_order(_uid(), "USD", "INR", 100.0)
    b = await me.submit_order(_uid(), "INR", "USD", 9252.93)  # Rs 0.93 (~$0.01) too many
    late = await me.submit_order(_uid(), "USD", "INR", 50.0)

    await me.run_matching_cycle()

    assert a.status == b.status == "fully_matched"
    assert late.status == "pending"  # not matched against b's leftover
    # The unpaid remainder is recorded, not claimed as paid.
    assert b.amount_matched + b.amount_unmatched == pytest.approx(9252.93)
    paid = (await session.execute(
        select(LocalPayment).where(LocalPayment.order_id == b.id)
    )).scalars().all()
    assert sum(p.amount for p in paid) == pytest.approx(b.amount_matched, abs=0.005)


async def test_meaningful_leftover_stays_open(session):
    me = MatchingEngine(session)
    a = await me.submit_order(_uid(), "USD", "EUR", 100.0)
    await me.submit_order(_uid(), "EUR", "USD", 90.0)

    await me.find_partial_matches(a)

    assert a.status == "partially_matched"
    assert a.amount_unmatched == pytest.approx(100 - 90 / 0.91, abs=0.01)


async def test_dust_order_does_not_block_the_queue(session):
    """An older counterparty too small to match must be skipped."""
    me = MatchingEngine(session)
    tiny = await me.submit_order(_uid(), "INR", "USD", 0.10)
    real = await me.submit_order(_uid(), "INR", "USD", 9252.0)
    a = await me.submit_order(_uid(), "USD", "INR", 100.0)

    await me.find_partial_matches(a)

    assert tiny.status == "pending"
    assert real.status == "fully_matched"
    assert a.status == "fully_matched"


async def test_dust_order_does_not_block_triangles(session):
    me = MatchingEngine(session)
    await me.submit_order(_uid(), "INR", "EUR", 0.10)
    b = await me.submit_order(_uid(), "INR", "EUR", 9252.0)
    await me.submit_order(_uid(), "EUR", "USD", 91.0)
    a = await me.submit_order(_uid(), "USD", "INR", 100.0)

    match = await me.find_triangular_match(a)

    assert match is not None and match.order_id_2 == b.id
    assert match.amount == pytest.approx(100.0, abs=0.01)


async def test_partial_matching_terminates_when_amounts_round_to_zero(session):
    """$0.01 is 0.003 KWD / 0.0037 BHD: both legs round to 0.00."""
    me = MatchingEngine(session)
    a = await me.submit_order(_uid(), "KWD", "BHD", 5.0)
    await me.submit_order(_uid(), "BHD", "KWD", 0.004)

    matches = await asyncio.wait_for(me.find_partial_matches(a), timeout=5)

    assert matches == []
    assert a.amount_unmatched == 5.0


async def test_partial_matching_stops_when_a_match_makes_no_progress(session, monkeypatch):
    me = MatchingEngine(session)
    a = await me.submit_order(_uid(), "USD", "INR", 100.0)

    async def _no_progress(_order):
        await asyncio.sleep(0)
        return Match(id=_uid())

    monkeypatch.setattr(me, "find_direct_match", _no_progress)
    matches = await asyncio.wait_for(me.find_partial_matches(a), timeout=5)
    assert len(matches) <= 1


@pytest.mark.parametrize("seed", range(5))
async def test_random_pool_leaves_no_dust(session, seed):
    rng = random.Random(seed)
    me = MatchingEngine(session)
    currencies = ["USD", "INR", "EUR", "GBP", "MXN", "NGN", "PHP"]
    orders = []
    for _ in range(40):
        src, tgt = rng.sample(currencies, 2)
        amount = round(rng.uniform(5, 1000) * RATES[src], 2)
        orders.append(await me.submit_order(_uid(), src, tgt, amount))

    for _ in range(3):
        await asyncio.wait_for(me.run_matching_cycle(), timeout=30)

    matches = (await session.execute(select(Match))).scalars().all()
    assert matches
    assert min(m.amount for m in matches) >= MIN_USD

    paid = defaultdict(float)
    for p in (await session.execute(select(LocalPayment))).scalars():
        paid[p.order_id] += p.amount

    for o in orders:
        left_usd = o.amount_unmatched / RATES[o.source_currency]
        if o.status == "partially_matched":
            assert left_usd >= MIN_USD
        elif o.status == "fully_matched":
            assert left_usd < MIN_USD
        assert o.amount_matched + o.amount_unmatched == pytest.approx(o.amount, abs=0.001)
        # Recorded as matched == actually paid
        assert paid[o.id] == pytest.approx(o.amount_matched, abs=0.02)
