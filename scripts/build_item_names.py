"""Build Russian item name lookup from ao-bin-dumps formatted/items.json."""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
ITEMS_URL = "https://raw.githubusercontent.com/ao-data/ao-bin-dumps/master/formatted/items.json"
OUTPUT = DATA_DIR / "item_names_ru.json"


def download_items() -> list[dict]:
    last_error: Exception | None = None
    for attempt in range(5):
        try:
            print(f"Download attempt {attempt + 1}/5 ...")
            with urllib.request.urlopen(ITEMS_URL, timeout=120) as response:
                return json.load(response)
        except Exception as exc:  # noqa: BLE001 - retry network failures
            last_error = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Failed to download item names: {last_error}")


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {ITEMS_URL} ...")
    items = download_items()

    names: dict[str, str] = {}
    for item in items:
        unique_name = item.get("UniqueName")
        if not unique_name:
            continue
        localized = item.get("LocalizedNames") or {}
        ru_name = localized.get("RU-RU")
        if ru_name:
            names[unique_name] = ru_name

    OUTPUT.write_text(json.dumps(names, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(names)} Russian item names to {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
