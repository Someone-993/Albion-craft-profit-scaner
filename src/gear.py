from __future__ import annotations

import re

TIER_RE = re.compile(r"^T([1-8])_")
ARMOR_PREFIXES = ("HEAD_", "ARMOR_", "SHOES_")
WEAPON_PREFIXES = ("MAIN_", "OFF_")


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
