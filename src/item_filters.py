from __future__ import annotations

import re
from dataclasses import dataclass

from .gear import gear_category

TIER_RE = re.compile(r"^T([1-8])_")
ARTIFACT_MARKERS = ("_HELL", "_KEEPER", "_MORGANA", "_UNDEAD", "_AVALON", "_CRYSTAL", "_ROYAL", "_GENERAL")

# Как в магазине игры — первый уровень
SHOP_PRIMARY = {
    "all": "Все",
    "weapon": "Оружие",
    "armor": "Нагрудник",
    "head": "Шлем",
    "shoes": "Обувь",
    "offhand": "Левая рука",
}

# Второй уровень — зависит от первого
SHOP_SUBCATEGORIES: dict[str, list[tuple[str, str]]] = {
    "all": [("all", "Все")],
    "weapon": [
        ("all", "Все"),
        ("bows", "Луки"),
        ("crossbows", "Арбалеты"),
        ("axes", "Топоры"),
        ("daggers", "Кинжалы"),
        ("hammers", "Молоты"),
        ("knuckles", "Боевые перчатки"),
        ("maces", "Булавы"),
        ("quarterstaffs", "Шесты"),
        ("spears", "Копья"),
        ("swords", "Мечи"),
        ("arcane", "Мистический"),
        ("cursed", "Проклятый"),
        ("fire", "Огненный"),
        ("frost", "Морозный"),
        ("holy", "Священный посох"),
        ("nature", "Древесный посох"),
        ("shapeshifter", "Посох оборотня"),
    ],
    "armor": [
        ("all", "Все"),
        ("cloth", "Тканевые мантии"),
        ("leather", "Кожаные куртки"),
        ("plate", "Латная броня"),
    ],
    "head": [
        ("all", "Все"),
        ("cloth", "Тканевый колпак"),
        ("leather", "Кожаный капюшон"),
        ("plate", "Латный шлем"),
    ],
    "shoes": [
        ("all", "Все"),
        ("cloth", "Тканевые сандалии"),
        ("leather", "Кожаная обувь"),
        ("plate", "Латные сапоги"),
    ],
    "offhand": [
        ("all", "Все"),
        ("shield", "Щит"),
        ("book", "Книга заклинаний"),
        ("torch", "Факел"),
        ("horn", "Рог"),
        ("other", "Другое"),
    ],
}

WEAPON_SUBTYPE_MAP: dict[str, str] = {
    "BOW": "bows",
    "LONGBOW": "bows",
    "WARBOW": "bows",
    "CROSSBOW": "crossbows",
    "CROSSBOWLARGE": "crossbows",
    "AXE": "axes",
    "CLEAVER": "axes",
    "HALBERD": "axes",
    "DAGGER": "daggers",
    "CLAWPAIR": "daggers",
    "HAMMER": "hammers",
    "KNUCKLES": "knuckles",
    "IRONGAUNTLETS": "knuckles",
    "MACE": "maces",
    "QUARTERSTAFF": "quarterstaffs",
    "COMBATSTAFF": "quarterstaffs",
    "SPEAR": "spears",
    "SWORD": "swords",
    "CLAYMORE": "swords",
    "ARCANESTAFF": "arcane",
    "CURSEDSTAFF": "cursed",
    "FIRESTAFF": "fire",
    "INFERNOSTAFF": "fire",
    "FROSTSTAFF": "frost",
    "HOLYSTAFF": "holy",
    "NATURESTAFF": "nature",
    "SHAPESHIFTER": "shapeshifter",
}

OFFHAND_SUBTYPE_MAP: dict[str, str] = {
    "SHIELD": "shield",
    "BOOK": "book",
    "TORCH": "torch",
    "HORN": "horn",
}

ARMOR_SLOTS = ("head", "armor", "shoes")
WEAPON_SLOTS = ("mainhand", "twohand", "offhand")

SLOT_LABELS_RU = {
    "head": "Шлем",
    "armor": "Нагрудник",
    "shoes": "Обувь",
    "mainhand": "Одноручное",
    "twohand": "Двуручное",
    "offhand": "Левая рука",
}


@dataclass(frozen=True)
class ShopFilter:
    primary: str = "all"
    subcategory: str = "all"
    name_query: str = ""


def _strip_artifact_suffix(value: str) -> str:
    result = value
    for marker in ARTIFACT_MARKERS:
        if marker in result:
            result = result.split(marker)[0]
    if "_SET" in result:
        result = result.split("_SET")[0]
    return result.rstrip("_")


def classify_item(item_id: str) -> dict[str, str | None]:
    match = TIER_RE.match(item_id)
    if not match:
        return {
            "category": None,
            "slot": None,
            "material": None,
            "subtype": None,
            "shop_primary": None,
            "shop_subcategory": None,
        }

    rest = item_id[match.end() :]
    slot: str | None = None
    subtype: str | None = None
    material: str | None = None

    if rest.startswith("HEAD_"):
        slot = "head"
        body = rest[5:]
    elif rest.startswith("ARMOR_"):
        slot = "armor"
        body = rest[6:]
    elif rest.startswith("SHOES_"):
        slot = "shoes"
        body = rest[6:]
    elif rest.startswith("MAIN_"):
        slot = "mainhand"
        body = rest[5:]
    elif rest.startswith("2H_") and not rest.startswith("2H_TOOL"):
        slot = "twohand"
        body = rest[3:]
    elif rest.startswith("OFF_"):
        slot = "offhand"
        body = rest[4:]
    else:
        return {
            "category": None,
            "slot": None,
            "material": None,
            "subtype": None,
            "shop_primary": None,
            "shop_subcategory": None,
        }

    body = _strip_artifact_suffix(body)

    if slot in ARMOR_SLOTS:
        for mat_key, mat_value in (("CLOTH", "cloth"), ("LEATHER", "leather"), ("PLATE", "plate")):
            if body.startswith(mat_key):
                material = mat_value
                subtype = mat_key
                break
        if subtype is None:
            subtype = body.split("_")[0] if body else None
        shop_primary = slot
        shop_subcategory = material or "all"
    elif slot in WEAPON_SLOTS:
        subtype = body.split("_")[0] if body else None
        if slot == "offhand":
            shop_primary = "offhand"
            shop_subcategory = OFFHAND_SUBTYPE_MAP.get(subtype or "", "other")
        else:
            shop_primary = "weapon"
            shop_subcategory = WEAPON_SUBTYPE_MAP.get(subtype or "", "other")
    else:
        shop_primary = None
        shop_subcategory = None

    return {
        "category": gear_category(item_id),
        "slot": slot,
        "material": material,
        "subtype": subtype,
        "shop_primary": shop_primary,
        "shop_subcategory": shop_subcategory,
    }


def shop_subcategory_label(primary: str, subcategory: str) -> str:
    for key, label in SHOP_SUBCATEGORIES.get(primary, []):
        if key == subcategory:
            return label
    return subcategory


def slot_label_ru(slot: str) -> str:
    return SLOT_LABELS_RU.get(slot, slot)


def filter_results(results: list[dict], shop_filter: ShopFilter) -> list[dict]:
    query = shop_filter.name_query.strip().casefold()
    filtered: list[dict] = []

    for row in results:
        primary = row.get("shop_primary")
        subcategory = row.get("shop_subcategory")
        if primary is None:
            continue

        if shop_filter.primary != "all" and primary != shop_filter.primary:
            continue

        if shop_filter.subcategory != "all" and subcategory != shop_filter.subcategory:
            continue

        if query:
            name = row.get("name_ru", "").casefold()
            item_id = row.get("item_id", "").casefold()
            if query not in name and query not in item_id:
                continue

        filtered.append(row)

    return filtered
