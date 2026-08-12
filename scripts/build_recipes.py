"""Download items.json from ao-bin-dumps and build a compact recipes cache."""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
ITEMS_URL = "https://raw.githubusercontent.com/ao-data/ao-bin-dumps/master/items.json"
OUTPUT = DATA_DIR / "recipes.json"

TIER_RE = re.compile(r"^T([1-8])_")
ARMOR_PREFIXES = ("HEAD_", "ARMOR_", "SHOES_")
WEAPON_PREFIXES = ("MAIN_", "OFF_")
RRR_SUFFIXES = (
    "_PLANKS",
    "_METALBAR",
    "_LEATHER",
    "_CLOTH",
    "_BLOCK",
    "_WOOD",
    "_ORE",
    "_HIDE",
    "_FIBER",
    "_ROCK",
    "_STONEBLOCK",
)


def tier_from_id(item_id: str) -> int | None:
    match = TIER_RE.match(item_id)
    return int(match.group(1)) if match else None


def gear_category(item_id: str) -> str | None:
    match = TIER_RE.match(item_id)
    if not match:
        return None

    rest = item_id[match.end() :]
    if any(rest.startswith(prefix) for prefix in ARMOR_PREFIXES):
        return "armor"
    if any(rest.startswith(prefix) for prefix in WEAPON_PREFIXES):
        return "weapon"
    if rest.startswith("2H_") and not rest.startswith("2H_TOOL"):
        return "weapon"
    return None


def is_weapon_or_armor(item_id: str) -> bool:
    return gear_category(item_id) is not None


def is_rrr_material(item_id: str) -> bool:
    upper = item_id.upper()
    return any(upper.endswith(suffix) for suffix in RRR_SUFFIXES)


def normalize_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def iter_item_nodes(node):
    if isinstance(node, dict):
        if "@uniquename" in node:
            yield node
        for value in node.values():
            yield from iter_item_nodes(value)
    elif isinstance(node, list):
        for item in node:
            yield from iter_item_nodes(item)


def parse_crafting(item: dict) -> dict | None:
    crafting = item.get("craftingrequirements")
    if not crafting:
        return None

    if isinstance(crafting, list):
        crafting = crafting[0] if crafting else None
    if not isinstance(crafting, dict):
        return None

    resources = []
    for resource in normalize_list(crafting.get("craftresource")):
        unique_name = resource.get("@uniquename")
        count = resource.get("@count")
        if not unique_name or not count:
            continue
        resources.append(
            {
                "item_id": unique_name,
                "count": int(count),
                "rrr": is_rrr_material(unique_name),
            }
        )

    if not resources:
        return None

    silver = int(crafting.get("@silver", "0") or "0")
    focus = int(crafting.get("@craftingfocus", "0") or "0")
    craft_time = float(crafting.get("@time", "0") or "0")

    return {
        "silver": silver,
        "focus": focus,
        "craft_time": craft_time,
        "materials": resources,
    }


def should_include(item_id: str, item: dict, crafting: dict) -> bool:
    tier = tier_from_id(item_id)
    if tier is None or tier > 8:
        return False

    unlocked = item.get("@unlockedtocraft", "true")
    if unlocked == "false" and not is_weapon_or_armor(item_id):
        return False

    skip_prefixes = (
        "QUESTITEM",
        "UNIQUE",
        "SKILLBOOK",
        "TROPHY",
        "EXP_TOKEN",
        "GOLDEN",
    )
    if any(item_id.startswith(prefix) for prefix in skip_prefixes):
        return False

    # Skip items that require tokens/artifacts for simple crafting scanner
    artifact_markers = ("ARTEFACT", "ARTIFACT", "RUNE", "SOUL", "RELIC", "AVALON", "CRYSTAL")
    if any(marker in item_id for marker in artifact_markers):
        return False

    if not is_weapon_or_armor(item_id):
        return False

    return True


def build_recipes(items_payload: dict) -> list[dict]:
    recipes: list[dict] = []
    items_root = items_payload.get("items", items_payload)

    for item in iter_item_nodes(items_root):
        item_id = item.get("@uniquename")
        if not item_id:
            continue

        crafting = parse_crafting(item)
        if not crafting or not should_include(item_id, item, crafting):
            continue

        tier = tier_from_id(item_id)
        recipes.append(
            {
                "item_id": item_id,
                "tier": tier,
                "category": gear_category(item_id),
                "name_tag": item.get("@namelocatag", item_id),
                **crafting,
            }
        )

    recipes.sort(key=lambda recipe: (recipe["tier"], recipe["item_id"]))
    return recipes


def download_items() -> dict:
    last_error: Exception | None = None
    for attempt in range(5):
        try:
            print(f"Download attempt {attempt + 1}/5 ...")
            with urllib.request.urlopen(ITEMS_URL, timeout=120) as response:
                return json.load(response)
        except Exception as exc:  # noqa: BLE001 - retry network failures
            last_error = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Failed to download items.json: {last_error}")


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {ITEMS_URL} ...")
    payload = download_items()

    recipes = build_recipes(payload)
    OUTPUT.write_text(json.dumps(recipes, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(recipes)} recipes to {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
