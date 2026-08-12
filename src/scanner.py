from __future__ import annotations

import json
from pathlib import Path

from .api_client import AlbionApiClient
from .config import CITIES, DEFAULT_RRR, HISTORY_DAYS
from .demand import analyze_demand
from .gear import gear_category, is_weapon_or_armor
from .item_filters import ShopFilter, classify_item, filter_results, shop_subcategory_label, slot_label_ru
from .localization import ItemLocalizer
from .profit import calculate_craft_cost, calculate_profit

CRAFT_QUALITY = 1


class CraftScanner:
    def __init__(self, recipes_path: Path, on_progress=None, localizer: ItemLocalizer | None = None):
        self.recipes_path = recipes_path
        self.on_progress = on_progress or (lambda _message: None)
        self.localizer = localizer or ItemLocalizer()
        self.recipes = self._load_recipes()
        self.gear_recipes = self._filter_gear_recipes()

    def _load_recipes(self) -> list[dict]:
        with self.recipes_path.open(encoding="utf-8") as handle:
            return json.load(handle)

    def _filter_gear_recipes(self) -> list[dict]:
        filtered = []
        for recipe in self.recipes:
            category = recipe.get("category")
            if category in ("weapon", "armor"):
                filtered.append(recipe)
            elif is_weapon_or_armor(recipe["item_id"]):
                filtered.append(recipe)
        return filtered

    def collect_item_ids(self, recipes: list[dict] | None = None) -> list[str]:
        recipes = recipes or self.gear_recipes
        item_ids: set[str] = set()
        for recipe in recipes:
            item_ids.add(recipe["item_id"])
            for material in recipe["materials"]:
                item_ids.add(material["item_id"])
        return sorted(item_ids)

    def _get_price(
        self,
        prices: dict,
        item_id: str,
        city: str,
        quality: int = CRAFT_QUALITY,
    ) -> dict[str, int] | None:
        return prices.get(item_id, {}).get(city, {}).get(quality)

    def scan(
        self,
        region: str = "Europe",
        cities: list[str] | None = None,
        tier: int = 5,
        rrr_percent: float = DEFAULT_RRR,
        premium: bool = True,
        use_buy_orders: bool = True,
        min_profit: float = 1.0,
    ) -> list[dict]:
        cities = cities or CITIES
        filtered_recipes = [
            recipe for recipe in self.gear_recipes if recipe["tier"] == tier
        ]

        api = AlbionApiClient(region=region, on_progress=self.on_progress)
        item_ids = self.collect_item_ids(filtered_recipes)
        self.on_progress(
            f"Скан T{tier} оружия и брони: {len(filtered_recipes)} рецептов, "
            f"{len(item_ids)} предметов в {len(cities)} городах..."
        )
        prices = api.fetch_prices(item_ids, cities, quality=CRAFT_QUALITY)

        product_ids = sorted({recipe["item_id"] for recipe in filtered_recipes})
        self.on_progress(
            f"Загрузка истории продаж за {HISTORY_DAYS} дн. для {len(product_ids)} предметов..."
        )
        sales_history = api.fetch_sales_history(
            product_ids,
            cities,
            quality=CRAFT_QUALITY,
            days=HISTORY_DAYS,
        )

        opportunities: list[dict] = []

        for recipe in filtered_recipes:
            item_id = recipe["item_id"]
            item_info = self.localizer.describe_item(item_id, quality=CRAFT_QUALITY)
            filter_info = classify_item(item_id)
            for city in cities:
                material_prices = {}
                missing_price = False

                for material in recipe["materials"]:
                    material_id = material["item_id"]
                    city_prices = self._get_price(prices, material_id, city)
                    if not city_prices:
                        missing_price = True
                        break

                    buy_price = city_prices["sell_min"]
                    if buy_price <= 0:
                        missing_price = True
                        break
                    material_prices[material_id] = buy_price

                if missing_price:
                    continue

                craft = calculate_craft_cost(
                    materials=recipe["materials"],
                    prices=material_prices,
                    rrr_percent=rrr_percent,
                    workshop_fee=recipe["silver"],
                    use_buy_orders=use_buy_orders,
                )
                if craft is None:
                    continue

                product_prices = self._get_price(prices, item_id, city)
                if not product_prices:
                    continue

                sell_min = product_prices["sell_min"]
                buy_max = product_prices["buy_max"]
                sell_min_date = product_prices.get("sell_min_date")
                if sell_min <= 0 and buy_max <= 0:
                    continue

                profit = calculate_profit(
                    item_id=item_id,
                    city=city,
                    craft_cost=craft.total_cost,
                    sell_price_min=sell_min,
                    buy_price_max=buy_max,
                    premium=premium,
                )

                best_profit = max(profit.profit_sell_order, profit.profit_instant_sell)
                if best_profit < min_profit:
                    continue

                history_rows = (
                    sales_history.get(item_id, {}).get(city, {}).get(CRAFT_QUALITY)
                )
                demand = analyze_demand(
                    history_rows=history_rows,
                    sell_min=sell_min,
                    buy_max=buy_max,
                    sell_min_date=sell_min_date,
                    profit_instant=profit.profit_instant_sell,
                    profit_sell_order=profit.profit_sell_order,
                    history_days=HISTORY_DAYS,
                )

                opportunities.append(
                    {
                        "item_id": item_id,
                        "name_ru": item_info["name_ru"],
                        "tier": recipe["tier"],
                        "tier_name_ru": item_info["tier_name_ru"],
                        "enchant": item_info["enchant"],
                        "enchant_label": item_info["enchant_label"],
                        "quality": CRAFT_QUALITY,
                        "quality_name_ru": item_info["quality_name_ru"],
                        "slot": filter_info["slot"],
                        "slot_label_ru": slot_label_ru(filter_info["slot"] or ""),
                        "shop_primary": filter_info["shop_primary"],
                        "shop_subcategory": filter_info["shop_subcategory"],
                        "shop_subcategory_label": shop_subcategory_label(
                            filter_info["shop_primary"] or "all",
                            filter_info["shop_subcategory"] or "all",
                        ),
                        "category": recipe.get("category", gear_category(item_id)),
                        "city": city,
                        "city_ru": self.localizer.get_city_name_ru(city),
                        "craft_cost": round(craft.total_cost),
                        "min_sell_price": round(profit.min_sell_price),
                        "market_sell_price": sell_min,
                        "market_buy_price": buy_max,
                        "profit_sell_order": round(profit.profit_sell_order),
                        "profit_instant_sell": round(profit.profit_instant_sell),
                        "profit_margin_pct": round(profit.profit_margin_pct, 1),
                        "sales_per_day": demand.sales_per_day,
                        "sales_period": demand.sales_period,
                        "avg_sale_price": demand.avg_sale_price,
                        "demand_level": demand.demand_level,
                        "sell_likelihood": demand.sell_likelihood,
                        "price_warning": demand.price_warning,
                        "materials": recipe["materials"],
                        "workshop_fee": recipe["silver"],
                    }
                )

        opportunities.sort(
            key=lambda row: max(row["profit_sell_order"], row["profit_instant_sell"]),
            reverse=True,
        )
        self.on_progress(f"Найдено {len(opportunities)} прибыльных крафтов.")
        return opportunities

