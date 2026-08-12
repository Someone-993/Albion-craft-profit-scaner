from __future__ import annotations

from dataclasses import dataclass

from .config import BUY_ORDER_FEE, SETUP_FEE, TAX_FREE, TAX_PREMIUM


@dataclass(frozen=True)
class CraftCost:
    material_cost: float
    workshop_fee: float
    total_cost: float


@dataclass(frozen=True)
class ProfitResult:
    item_id: str
    city: str
    craft_cost: float
    min_sell_price: float
    market_sell_price: float
    market_buy_price: float
    profit_instant_sell: float
    profit_sell_order: float
    profit_margin_pct: float


def material_unit_cost(price: float, use_buy_orders: bool) -> float:
    if price <= 0:
        return 0.0
    if use_buy_orders:
        return price * (1 + BUY_ORDER_FEE)
    return price


def calculate_craft_cost(
    materials: list[dict],
    prices: dict[str, float],
    rrr_percent: float,
    workshop_fee: float,
    use_buy_orders: bool,
) -> CraftCost | None:
    material_total = 0.0

    for material in materials:
        item_id = material["item_id"]
        count = material["count"]
        price = prices.get(item_id, 0)
        if price <= 0:
            return None

        line_cost = material_unit_cost(price, use_buy_orders) * count
        if material.get("rrr", False) and rrr_percent > 0:
            line_cost *= 1 - (rrr_percent / 100)

        material_total += line_cost

    total = material_total + workshop_fee
    return CraftCost(
        material_cost=material_total,
        workshop_fee=workshop_fee,
        total_cost=total,
    )


def total_sell_order_fee_rate(premium: bool) -> float:
    """Combined listing fee (2.5%) and sales tax (4% or 8%)."""
    tax = TAX_PREMIUM if premium else TAX_FREE
    return SETUP_FEE + tax


def break_even_multiplier(premium: bool) -> float:
    retained = 1 - total_sell_order_fee_rate(premium)
    return 1 / retained


def min_sell_price_for_profit(craft_cost: float, premium: bool) -> float:
    return craft_cost * break_even_multiplier(premium)


def net_revenue_from_sell_order(sell_price: float, premium: bool) -> float:
    return sell_price * (1 - total_sell_order_fee_rate(premium))


def calculate_profit(
    item_id: str,
    city: str,
    craft_cost: float,
    sell_price_min: float,
    buy_price_max: float,
    premium: bool,
) -> ProfitResult:
    min_price = min_sell_price_for_profit(craft_cost, premium)

    instant_sell = 0.0
    if buy_price_max > 0:
        tax = TAX_PREMIUM if premium else TAX_FREE
        instant_sell = buy_price_max * (1 - tax) - craft_cost

    sell_order_profit = 0.0
    if sell_price_min > 0:
        sell_order_profit = net_revenue_from_sell_order(sell_price_min, premium) - craft_cost

    margin = 0.0
    if craft_cost > 0 and sell_order_profit > 0:
        margin = (sell_order_profit / craft_cost) * 100

    return ProfitResult(
        item_id=item_id,
        city=city,
        craft_cost=craft_cost,
        min_sell_price=min_price,
        market_sell_price=sell_price_min,
        market_buy_price=buy_price_max,
        profit_instant_sell=instant_sell,
        profit_sell_order=sell_order_profit,
        profit_margin_pct=margin,
    )
