from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES_PATH = ROOT / "data" / "item_names_ru.json"

TIER_RE = re.compile(r"^T([1-8])")
ENCHANT_RE = re.compile(r"^(.+)@(\d+)$")

TIER_NAMES_RU = {
    1: "Неопытный",
    2: "Новичок",
    3: "Странник",
    4: "Знаток",
    5: "Эксперт",
    6: "Мастер",
    7: "Гроссмейстер",
    8: "Старейшина",
}

QUALITY_NAMES_RU = {
    1: "Обычное",
    2: "Хорошее",
    3: "Выдающееся",
    4: "Превосходное",
    5: "Шедевр",
}

CITY_NAMES_RU = {
    "Bridgewatch": "Бриджвотч",
    "Fort Sterling": "Форт Стерлинг",
    "Lymhurst": "Лимхерст",
    "Martlock": "Мартлок",
    "Thetford": "Тетфорд",
    "Caerleon": "Каерлеон",
}


def split_item_id(item_id: str) -> tuple[str, int]:
    match = ENCHANT_RE.match(item_id)
    if match:
        return match.group(1), int(match.group(2))
    return item_id, 0


def tier_from_item_id(item_id: str) -> int | None:
    base_id, _ = split_item_id(item_id)
    match = TIER_RE.match(base_id)
    return int(match.group(1)) if match else None


def format_enchant(enchant: int) -> str:
    return f".{enchant}"


class ItemLocalizer:
    def __init__(self, names_path: Path = NAMES_PATH):
        self.names_path = names_path
        self._names = self._load_names()

    def _load_names(self) -> dict[str, str]:
        if not self.names_path.exists():
            return {}
        with self.names_path.open(encoding="utf-8") as handle:
            return json.load(handle)

    def get_name_ru(self, item_id: str) -> str:
        base_id, _ = split_item_id(item_id)
        return self._names.get(base_id, base_id)

    def get_tier_name_ru(self, item_id: str) -> str:
        tier = tier_from_item_id(item_id)
        if tier is None:
            return "—"
        return TIER_NAMES_RU.get(tier, f"T{tier}")

    def get_quality_name_ru(self, quality: int) -> str:
        return QUALITY_NAMES_RU.get(quality, str(quality))

    def get_city_name_ru(self, city: str) -> str:
        return CITY_NAMES_RU.get(city, city)

    def describe_item(self, item_id: str, quality: int = 1) -> dict[str, str | int]:
        base_id, enchant = split_item_id(item_id)
        tier = tier_from_item_id(item_id)
        return {
            "item_id": item_id,
            "name_ru": self.get_name_ru(item_id),
            "tier": tier or 0,
            "tier_name_ru": self.get_tier_name_ru(item_id),
            "enchant": enchant,
            "enchant_label": format_enchant(enchant),
            "quality": quality,
            "quality_name_ru": self.get_quality_name_ru(quality),
        }

    @property
    def loaded(self) -> bool:
        return bool(self._names)

    @property
    def count(self) -> int:
        return len(self._names)
