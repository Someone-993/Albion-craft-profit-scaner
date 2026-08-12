# Albion Craft Profit Scanner

A desktop application for **Albion Online** that scans live market prices and finds **profitable same-city crafts** for weapons and armor. Built with Python and Tkinter, powered by the [Albion Online Data Project](https://www.albion-online-data.com/) API.

The app helps crafters answer one question: *"Which items can I craft in this city right now and actually sell for a profit?"*

---

## Features

### Craft profit scanning
- Scans **weapons and armor only** (no tools, potions, etc.)
- Supports **tiers T1–T8**
- Evaluates **all royal cities**: Bridgewatch, Fort Sterling, Lymhurst, Martlock, Thetford, Caerleon
- Supports all three server regions: **Europe**, **Americas**, **Asia**
- Same-city logic: materials are bought and finished items are sold in the **same city**
- Configurable **Resource Return Rate (RRR)**, **Premium tax**, **minimum profit**, and **buy order fee**

### Accurate marketplace fee calculation
Calculates break-even and profit using real Albion sell-order fees:
- **2.5%** listing (setup) fee
- **4%** sales tax with Premium, **8%** without Premium

Break-even sell price:

```
min_sell = craft_cost / (1 - 0.025 - tax)
```

| Account type | Total fee | Break-even multiplier |
|---|---|---|
| Premium | 6.5% | ×1.0696 |
| Free | 10.5% | ×1.1173 |

Both **sell order profit** and **instant sell (buy order) profit** are shown.

### In-game style filters (client-side)
After scanning, filters are applied **instantly to loaded results** — no need to rescan when changing filters.

Filter hierarchy mirrors the in-game market UI:
- **Category:** All, Weapon, Chest, Helmet, Shoes, Off-hand
- **Subcategory:** Bows, Swords, Daggers, Cloth/Leather/Plate armor, Shields, Spellbooks, etc.
- **Name search:** filter by Russian item name or item ID

### Sales demand & liquidity analysis
To avoid false positives from stale or overpriced listings, the app loads **7-day sales history** per item and city and estimates how likely an item is to actually sell:

- **Sales per day** — average daily sales volume
- **Demand level** — High / Medium / Low / Dead
- **Sell likelihood** — human-readable estimate (e.g. "~5 sales/day — ~1 day to sell")
- **Price warnings** — flags suspicious prices when sell listings are much higher than recent average sales, or when market data is stale

If a **buy order exists with instant profit**, the item is marked as immediately sellable.

### Localization
- Russian item names from [ao-bin-dumps](https://github.com/ao-data/ao-bin-dumps)
- Displays tier number, enchant level, quality, and city names in Russian

---

## How it works

1. **Recipe database** is built from official game data (`items.json` from ao-bin-dumps)
2. On scan, the app fetches **live prices** for all craft materials and finished products in the selected tier
3. For each recipe × city combination, it calculates:
   - Material cost (with RRR and optional buy order fee)
   - Workshop (silver) fee
   - Minimum break-even sell price
   - Profit via sell order and instant sell
4. It then fetches **sales history** for finished products to estimate demand
5. Results are displayed in a sortable table; filters and name search work on cached data

---

## Requirements

- **Python 3.10+**
- No external dependencies — uses only the Python standard library (`tkinter`, `urllib`, etc.)

---

## Setup

```bash
# 1. Build the recipe database (~1000+ weapon/armor recipes)
python scripts/build_recipes.py

# 2. Build Russian item name localization
python scripts/build_item_names.py

# 3. Run the app
python main.py
```

Data files are saved to `data/`:
- `data/recipes.json` — craft recipes
- `data/item_names_ru.json` — Russian item names

Re-run the build scripts when game data updates.

---

## Usage

1. Select **region**, **tier**, **RRR**, and **minimum profit**
2. Enable **Premium** if you have it (affects sales tax)
3. Click **Scan** — this takes a few minutes due to API rate limiting
4. Browse results; use **category**, **subcategory**, and **name** filters without rescanning
5. Pay attention to **Demand** and **Sell likelihood** columns — high profit with dead demand often means a fake or stale listing

---

## Project structure

```
├── main.py                  # Tkinter GUI
├── scripts/
│   ├── build_recipes.py     # Parse ao-bin-dumps → recipes.json
│   └── build_item_names.py  # Build Russian name localization
├── src/
│   ├── api_client.py        # Albion Data Project API client (prices + history)
│   ├── scanner.py           # Main scan logic
│   ├── profit.py            # Craft cost & profit calculations
│   ├── demand.py            # Sales volume & demand analysis
│   ├── item_filters.py      # In-game style category filters
│   ├── localization.py      # Russian names & labels
│   ├── gear.py              # Weapon/armor detection
│   └── config.py            # Regions, cities, fees, API settings
└── data/
    ├── recipes.json
    └── item_names_ru.json
```

---

## Data source & limitations

- Market data comes from the **[Albion Online Data Project](https://www.albion-online-data.com/)** — community-uploaded prices from players running the data client in-game
- Prices may differ from what you see live if a city or market has not been scanned recently
- Sales history reflects **completed market transactions**, not just active listings
- Scanning is rate-limited to avoid HTTP 429 errors; a full tier scan typically takes **3–5 minutes**
- Only **quality 1 (Normal)** items are evaluated
- Focus and refining bonuses beyond RRR are not modeled

---

## Formulas

**Craft cost:**

```
craft_cost = Σ(material_price × quantity × (1 - RRR/100) for RRR-eligible materials)
           + workshop_silver_fee
           + optional 2.5% buy order fee on material purchases
```

**Sell order profit:**

```
profit = sell_price × (1 - 0.025 - tax) - craft_cost
```

**Instant sell (buy order) profit:**

```
profit = buy_order_price × (1 - tax) - craft_cost
```

Instant sell does not include the 2.5% listing fee.

---

## Disclaimer

This tool is for informational purposes only. Market prices in Albion Online change constantly. Always verify prices in-game before crafting or listing items.
