from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class DemandAnalysis:
    sales_per_day: float
    sales_period: int
    avg_sale_price: int
    demand_level: str
    sell_likelihood: str
    price_warning: str | None


def _parse_api_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _summarize_history(
    history_rows: list[dict] | None,
    days: int,
) -> tuple[float, int, int]:
    if not history_rows:
        return 0.0, 0, 0

    recent = history_rows[-days:] if len(history_rows) > days else history_rows
    if not recent:
        return 0.0, 0, 0

    total_sales = sum(int(row.get("item_count") or 0) for row in recent)
    weighted_price = 0.0
    for row in recent:
        count = int(row.get("item_count") or 0)
        price = int(row.get("avg_price") or 0)
        weighted_price += count * price

    avg_sale_price = int(weighted_price / total_sales) if total_sales > 0 else 0
    period_days = max(len(recent), 1)
    sales_per_day = total_sales / period_days
    return sales_per_day, total_sales, avg_sale_price


def _demand_level(sales_per_day: float, has_buy_order: bool, instant_profit: float) -> str:
    if has_buy_order and instant_profit > 0:
        return "Высокий"
    if sales_per_day >= 10:
        return "Высокий"
    if sales_per_day >= 3:
        return "Средний"
    if sales_per_day >= 1:
        return "Низкий"
    if sales_per_day > 0:
        return "Очень низкий"
    return "Мёртвый"


def analyze_demand(
    history_rows: list[dict] | None,
    sell_min: int,
    buy_max: int,
    sell_min_date: str | None,
    profit_instant: float,
    profit_sell_order: float,
    history_days: int = 7,
) -> DemandAnalysis:
    sales_per_day, sales_period, avg_sale_price = _summarize_history(history_rows, history_days)
    has_buy_order = buy_max > 0
    demand_level = _demand_level(sales_per_day, has_buy_order, profit_instant)

    price_warning: str | None = None
    if avg_sale_price > 0 and sell_min > avg_sale_price * 1.4 and sales_per_day < 3:
        price_warning = "Цена выше средней — мало покупок"
    elif avg_sale_price > 0 and sell_min > avg_sale_price * 1.2 and sales_per_day < 1:
        price_warning = "Завышенная цена при низком спросе"

    sell_date = _parse_api_date(sell_min_date)
    if sell_date is not None:
        age_hours = (datetime.now(timezone.utc) - sell_date.astimezone(timezone.utc)).total_seconds() / 3600
        if age_hours > 72 and sales_per_day < 2:
            stale_note = "Старая цена на рынке"
            price_warning = f"{price_warning}; {stale_note}" if price_warning else stale_note

    if has_buy_order and profit_instant > 0:
        sell_likelihood = "Можно продать сразу по buy order"
    elif sales_period == 0:
        sell_likelihood = "Нет данных о продажах — риск, что не купят"
    elif sales_per_day >= 10:
        sell_likelihood = f"~{sales_per_day:.0f} продаж/день — продастся быстро"
    elif sales_per_day >= 3:
        days_estimate = max(1, round(1 / sales_per_day))
        sell_likelihood = f"~{sales_per_day:.1f} продаж/день — ~{days_estimate} дн. на продажу"
    elif sales_per_day >= 1:
        days_estimate = max(1, round(1 / sales_per_day))
        sell_likelihood = f"~{sales_per_day:.1f} продаж/день — может стоять {days_estimate}+ дн."
    else:
        sell_likelihood = "Почти не продаётся — высокий риск"

    if profit_sell_order <= 0 and profit_instant <= 0:
        sell_likelihood = "Невыгодно при текущих ценах"

    return DemandAnalysis(
        sales_per_day=round(sales_per_day, 1),
        sales_period=sales_period,
        avg_sale_price=avg_sale_price,
        demand_level=demand_level,
        sell_likelihood=sell_likelihood,
        price_warning=price_warning,
    )
