from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable

from .config import (
    HISTORY_BATCH_SIZE,
    MAX_API_RETRIES,
    PRICE_BATCH_SIZE,
    RATE_LIMIT_BASE_WAIT_SEC,
    REGIONS,
    REQUEST_DELAY_SEC,
)


class AlbionApiClient:
    def __init__(self, region: str = "Europe", on_progress: Callable[[str], None] | None = None):
        if region not in REGIONS:
            raise ValueError(f"Unknown region: {region}")
        self.base_url = REGIONS[region]
        self.on_progress = on_progress or (lambda _message: None)

    def _wait_for_rate_limit(self, attempt: int, retry_after: float | None = None) -> None:
        if retry_after is not None and retry_after > 0:
            wait_sec = retry_after
        else:
            wait_sec = min(RATE_LIMIT_BASE_WAIT_SEC * (2**attempt), 120.0)
        self.on_progress(
            f"API ограничил запросы (429). Ждём {wait_sec:.0f} сек и повторяем..."
        )
        time.sleep(wait_sec)

    def _get_json(self, path: str) -> list | dict:
        url = f"{self.base_url}{path}"
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "AlbionCraftScanner/1.0"},
        )

        last_error: Exception | None = None
        for attempt in range(MAX_API_RETRIES):
            try:
                with urllib.request.urlopen(request, timeout=90) as response:
                    return json.load(response)
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code in (429, 503) and attempt < MAX_API_RETRIES - 1:
                    retry_after = None
                    retry_header = exc.headers.get("Retry-After")
                    if retry_header:
                        try:
                            retry_after = float(retry_header)
                        except ValueError:
                            retry_after = None
                    self._wait_for_rate_limit(attempt, retry_after)
                    continue
                raise
            except urllib.error.URLError as exc:
                last_error = exc
                if attempt < MAX_API_RETRIES - 1:
                    wait_sec = min(4 * (attempt + 1), 30)
                    self.on_progress(f"Ошибка сети. Повтор через {wait_sec} сек...")
                    time.sleep(wait_sec)
                    continue
                raise

        raise RuntimeError(f"API request failed after retries: {last_error}")

    def fetch_prices(
        self,
        item_ids: list[str],
        cities: list[str],
        quality: int | None = 1,
    ) -> dict[str, dict[str, dict[int, dict[str, int]]]]:
        """
        Returns mapping:
        item_id -> city -> quality -> {
            "sell_min": int,
            "buy_max": int,
            "sell_min_date": str | None,
            "buy_max_date": str | None,
        }
        """
        unique_ids = sorted(set(item_ids))
        result: dict[str, dict[str, dict[int, dict[str, int]]]] = {}

        # Request one city at a time to keep each call smaller and reduce 429 errors.
        for city_index, city in enumerate(cities, start=1):
            locations = urllib.parse.quote(city)
            total_batches = (len(unique_ids) + PRICE_BATCH_SIZE - 1) // PRICE_BATCH_SIZE

            for batch_index, start in enumerate(range(0, len(unique_ids), PRICE_BATCH_SIZE), start=1):
                batch = unique_ids[start : start + PRICE_BATCH_SIZE]
                ids_param = ",".join(batch)
                path = f"/api/v2/stats/prices/{ids_param}.json?locations={locations}"
                if quality is not None:
                    path += f"&qualities={quality}"

                self.on_progress(
                    f"Загрузка цен: {city} ({city_index}/{len(cities)}), "
                    f"пакет {batch_index}/{total_batches}"
                )

                payload = self._get_json(path)

                if isinstance(payload, dict) and "value" in payload:
                    payload = payload["value"]

                for row in payload or []:
                    item_id = row.get("item_id")
                    row_city = row.get("city")
                    if not item_id or not row_city:
                        continue

                    sell_min = int(row.get("sell_price_min") or 0)
                    buy_max = int(row.get("buy_price_max") or 0)
                    sell_min_date = row.get("sell_price_min_date")
                    buy_max_date = row.get("buy_price_max_date")
                    row_quality = int(row.get("quality") or 1)
                    result.setdefault(item_id, {}).setdefault(row_city, {}).setdefault(
                        row_quality,
                        {
                            "sell_min": 0,
                            "buy_max": 0,
                            "sell_min_date": None,
                            "buy_max_date": None,
                        },
                    )
                    city_prices = result[item_id][row_city][row_quality]
                    if sell_min > 0:
                        if city_prices["sell_min"] == 0 or sell_min < city_prices["sell_min"]:
                            city_prices["sell_min"] = sell_min
                            city_prices["sell_min_date"] = sell_min_date
                    if buy_max > 0:
                        if buy_max > city_prices["buy_max"]:
                            city_prices["buy_max"] = buy_max
                            city_prices["buy_max_date"] = buy_max_date

                if batch_index < total_batches or city_index < len(cities):
                    time.sleep(REQUEST_DELAY_SEC)

        return result

    def fetch_sales_history(
        self,
        item_ids: list[str],
        cities: list[str],
        quality: int | None = 1,
        days: int = 7,
    ) -> dict[str, dict[str, dict[int, list[dict]]]]:
        """
        Returns mapping:
        item_id -> city -> quality -> [{"item_count": int, "avg_price": int, "timestamp": str}]
        """
        unique_ids = sorted(set(item_ids))
        if not unique_ids:
            return {}

        result: dict[str, dict[str, dict[int, list[dict]]]] = {}

        for city_index, city in enumerate(cities, start=1):
            locations = urllib.parse.quote(city)
            total_batches = (len(unique_ids) + HISTORY_BATCH_SIZE - 1) // HISTORY_BATCH_SIZE

            for batch_index, start in enumerate(range(0, len(unique_ids), HISTORY_BATCH_SIZE), start=1):
                batch = unique_ids[start : start + HISTORY_BATCH_SIZE]
                ids_param = ",".join(batch)
                path = (
                    f"/api/v2/stats/history/{ids_param}.json"
                    f"?locations={locations}&time-scale=24&count={days}"
                )
                if quality is not None:
                    path += f"&qualities={quality}"

                self.on_progress(
                    f"Загрузка истории продаж: {city} ({city_index}/{len(cities)}), "
                    f"пакет {batch_index}/{total_batches}"
                )

                payload = self._get_json(path)
                if isinstance(payload, dict) and "value" in payload:
                    payload = payload["value"]

                for row in payload or []:
                    item_id = row.get("item_id")
                    row_city = row.get("location") or row.get("city")
                    if not item_id or not row_city:
                        continue

                    row_quality = int(row.get("quality") or 1)
                    history_data = row.get("data") or []
                    result.setdefault(item_id, {}).setdefault(row_city, {})[row_quality] = history_data

                if batch_index < total_batches or city_index < len(cities):
                    time.sleep(REQUEST_DELAY_SEC)

        return result
