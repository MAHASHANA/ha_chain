"""Liquidity fills and match estimates with realistic (non-1:1) FX rates.

Orders are in the sender's currency, LP positions in the recipient's, so
amounts must be converted before they are compared or subtracted.
"""

from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
from app.services import fx_rates
from app.services.liquidity_service import LP_SPREAD, LiquidityService
from app.services.matching_engine import PROTOCOL_FEE, MatchingEngine
from app.services.pool_manager import PoolManager

# units of currency per 1 USD
RATES = {"USD": 1.0, "INR": 83.5, "EUR": 0.92}


@pytest.fixture(autouse=True)
def fixed_fx(monkeypatch):
    async def _get_rate(src, tgt):
        return RATES[tgt.upper()] / RATES[src.upper()]
    monkeypatch.setattr(fx_rates, "get_rate", _get_rate)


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


async def _fill_via_engine(session, order, amount):
    return await MatchingEngine(session).fill_from_liquidity(order, remaining=amount)


async def _fill_via_service(session, order, amount):
    result = await LiquidityService(session).fill_order(order.id, amount)
    return result if result.success else None


both_paths = pytest.mark.parametrize("fill", [_fill_via_engine, _fill_via_service])


@both_paths
async def test_fill_draws_converted_amount_from_pool(session, fill):
    lp = await LiquidityService(session).add_liquidity(_uid(), "INR", 10_000.0)
    order = await MatchingEngine(session).submit_order(_uid(), "USD", "INR", 100.0)

    assert await fill(session, order, 100.0)

    assert lp.amount == pytest.approx(10_000 - 8_350)
    assert lp.earned_fees == pytest.approx(8_350 * LP_SPREAD, abs=0.01)
    assert order.amount_matched == 100.0
    assert order.amount_unmatched == 0.0
    assert order.status == "filled"
    assert order.matched_at is not None


@both_paths
async def test_pool_too_small_in_its_own_currency_is_not_used(session, fill):
    """Rs 150 is about $1.80: it cannot fill a $100 order."""
    lp = await LiquidityService(session).add_liquidity(_uid(), "INR", 150.0)
    order = await MatchingEngine(session).submit_order(_uid(), "USD", "INR", 100.0)

    assert await fill(session, order, 100.0) is None

    assert lp.amount == 150.0
    assert order.status == "pending"
    assert order.amount_unmatched == 100.0


@both_paths
async def test_pool_large_enough_only_after_conversion_is_used(session, fill):
    """Rs 8,350 needs just $100, even though 8,350 > 120."""
    lp = await LiquidityService(session).add_liquidity(_uid(), "USD", 120.0)
    order = await MatchingEngine(session).submit_order(_uid(), "INR", "USD", 8_350.0)

    assert await fill(session, order, 8_350.0)

    assert lp.amount == pytest.approx(20.0)
    assert order.status == "filled"


@both_paths
async def test_partial_fill(session, fill):
    lp = await LiquidityService(session).add_liquidity(_uid(), "INR", 10_000.0)
    order = await MatchingEngine(session).submit_order(_uid(), "USD", "INR", 100.0)

    assert await fill(session, order, 40.0)

    assert lp.amount == pytest.approx(10_000 - 3_340)
    assert order.amount_unmatched == 60.0
    assert order.status == "partially_matched"


@both_paths
async def test_fill_never_exceeds_order(session, fill):
    lp = await LiquidityService(session).add_liquidity(_uid(), "INR", 100_000.0)
    order = await MatchingEngine(session).submit_order(_uid(), "USD", "INR", 100.0)

    assert await fill(session, order, 500.0)

    assert lp.amount == pytest.approx(100_000 - 8_350)
    assert order.amount_matched == 100.0


async def test_closed_order_is_not_filled(session):
    lp = await LiquidityService(session).add_liquidity(_uid(), "INR", 10_000.0)
    order = await MatchingEngine(session).submit_order(_uid(), "USD", "INR", 100.0)
    order.status = "cancelled"

    assert await _fill_via_engine(session, order, 100.0) is None
    assert await _fill_via_service(session, order, 100.0) is None
    assert lp.amount == 10_000.0


async def test_estimate_converts_volumes_to_the_senders_currency(session):
    me = MatchingEngine(session)
    await me.submit_order(_uid(), "INR", "USD", 4_175.0)                   # $50
    await LiquidityService(session).add_liquidity(_uid(), "INR", 2_087.5)  # $25

    est = await PoolManager(session).estimate_match_rate("USD", "INR", 100.0)

    assert est.match_pct == pytest.approx(50.0)
    assert est.estimated_fee == pytest.approx(
        50 * PROTOCOL_FEE + 25 * (PROTOCOL_FEE + LP_SPREAD), abs=1e-4)
    assert est.estimated_time == 3600.0  # $75 available for $100
