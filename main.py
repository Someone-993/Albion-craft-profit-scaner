from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from src.config import CITIES, DEFAULT_RRR, REGIONS, SETUP_FEE, TAX_FREE, TAX_PREMIUM
from src.item_filters import SHOP_PRIMARY, SHOP_SUBCATEGORIES, ShopFilter, filter_results
from src.localization import ItemLocalizer
from src.profit import break_even_multiplier, total_sell_order_fee_rate
from src.scanner import CraftScanner

ROOT = Path(__file__).resolve().parent
RECIPES_PATH = ROOT / "data" / "recipes.json"
NAMES_PATH = ROOT / "data" / "item_names_ru.json"


class AlbionCraftApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Albion Craft Profit Scanner")
        self.geometry("1380x720")
        self.minsize(1100, 600)

        self.scanner: CraftScanner | None = None
        self.localizer = ItemLocalizer(NAMES_PATH)
        self.all_results: list[dict] = []
        self._scan_thread: threading.Thread | None = None
        self._filter_update_job: str | None = None

        self._build_ui()
        self._load_scanner()

    def _build_ui(self) -> None:
        settings = ttk.LabelFrame(self, text="Настройки")
        settings.pack(fill="x", padx=10, pady=8)

        ttk.Label(settings, text="Регион:").grid(row=0, column=0, padx=6, pady=6, sticky="w")
        self.region_var = tk.StringVar(value="Europe")
        ttk.Combobox(
            settings,
            textvariable=self.region_var,
            values=list(REGIONS.keys()),
            state="readonly",
            width=12,
        ).grid(row=0, column=1, padx=6, pady=6, sticky="w")

        ttk.Label(settings, text="Тир:").grid(row=0, column=2, padx=6, pady=6, sticky="w")
        self.tier_var = tk.IntVar(value=5)
        ttk.Spinbox(settings, from_=1, to=8, textvariable=self.tier_var, width=5).grid(
            row=0, column=3, padx=6, pady=6, sticky="w"
        )

        ttk.Label(settings, text="% возврата (RRR):").grid(row=0, column=4, padx=6, pady=6, sticky="w")
        self.rrr_var = tk.DoubleVar(value=DEFAULT_RRR)
        ttk.Spinbox(settings, from_=0, to=53, increment=1, textvariable=self.rrr_var, width=6).grid(
            row=0, column=5, padx=6, pady=6, sticky="w"
        )

        ttk.Label(settings, text="Мин. профит:").grid(row=0, column=6, padx=6, pady=6, sticky="w")
        self.min_profit_var = tk.IntVar(value=100)
        ttk.Spinbox(settings, from_=0, to=1000000, increment=100, textvariable=self.min_profit_var, width=8).grid(
            row=0, column=7, padx=6, pady=6, sticky="w"
        )

        self.premium_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            settings,
            text="Premium (налог 4% вместо 8%)",
            variable=self.premium_var,
            command=self._update_fee_hint,
        ).grid(row=1, column=0, columnspan=2, padx=6, pady=4, sticky="w")

        self.buy_orders_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(settings, text="Покупка через buy order (+2.5%)", variable=self.buy_orders_var).grid(
            row=1, column=2, columnspan=3, padx=6, pady=4, sticky="w"
        )

        self.scan_button = ttk.Button(settings, text="Сканировать", command=self.start_scan)
        self.scan_button.grid(row=1, column=7, padx=6, pady=4, sticky="e")

        filters = ttk.LabelFrame(self, text="Фильтры (как в магазине — применяются к загруженным данным)")
        filters.pack(fill="x", padx=10, pady=4)

        ttk.Label(filters, text="Категория:").grid(row=0, column=0, padx=6, pady=6, sticky="w")
        self.filter_primary_var = tk.StringVar(value="all")
        self.filter_primary_combo = ttk.Combobox(
            filters,
            textvariable=self.filter_primary_var,
            state="readonly",
            width=18,
        )
        self.filter_primary_combo.grid(row=0, column=1, padx=6, pady=6, sticky="w")
        self.filter_primary_combo.bind("<<ComboboxSelected>>", self._on_primary_changed)

        ttk.Label(filters, text="Подкатегория:").grid(row=0, column=2, padx=6, pady=6, sticky="w")
        self.filter_subcategory_var = tk.StringVar(value="all")
        self.filter_subcategory_combo = ttk.Combobox(
            filters,
            textvariable=self.filter_subcategory_var,
            state="readonly",
            width=22,
        )
        self.filter_subcategory_combo.grid(row=0, column=3, padx=6, pady=6, sticky="w")
        self.filter_subcategory_combo.bind("<<ComboboxSelected>>", self._on_filter_changed)

        ttk.Label(filters, text="Название:").grid(row=0, column=4, padx=6, pady=6, sticky="w")
        self.filter_name_var = tk.StringVar()
        name_entry = ttk.Entry(filters, textvariable=self.filter_name_var, width=24)
        name_entry.grid(row=0, column=5, padx=6, pady=6, sticky="w")
        self.filter_name_var.trace_add("write", self._on_name_filter_changed)

        self.filter_count_var = tk.StringVar(value="Нет данных — нажмите «Сканировать»")
        ttk.Label(filters, textvariable=self.filter_count_var).grid(
            row=0, column=6, padx=6, pady=6, sticky="w"
        )

        self._refresh_primary_options()
        self._refresh_subcategory_options()

        formula = ttk.LabelFrame(self, text="Комиссии рынка при продаже через sell order")
        formula.pack(fill="x", padx=10, pady=4)
        self.fee_hint_var = tk.StringVar()
        ttk.Label(formula, textvariable=self.fee_hint_var, justify="left").pack(anchor="w", padx=8, pady=4)
        formula_text = (
            "Себестоимость = (Σ цена×кол-во × (1 − RRR/100) для ресурсов с возвратом) + комиссия мастерской\n"
            "Мин. цена (sell order) = себестоимость / (1 − 2.5% размещение − налог продажи)\n"
            "Профит (sell order) = цена × (1 − 2.5% − налог) − себестоимость\n"
            "Профит (instant) = buy order × (1 − только налог) − себестоимость — без 2.5% размещения"
        )
        ttk.Label(formula, text=formula_text, justify="left").pack(anchor="w", padx=8, pady=6)
        self._update_fee_hint()

        self.status_var = tk.StringVar(value="Готово")
        ttk.Label(self, textvariable=self.status_var).pack(anchor="w", padx=12, pady=4)

        table_frame = ttk.Frame(self)
        table_frame.pack(fill="both", expand=True, padx=10, pady=8)

        columns = (
            "name_ru",
            "shop_subcategory_label",
            "tier",
            "demand_level",
            "sales_per_day",
            "sell_likelihood",
            "city_ru",
            "craft_cost",
            "min_sell",
            "sell_price",
            "buy_price",
            "profit_order",
            "profit_instant",
            "margin",
        )
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings")
        headings = {
            "name_ru": "Название",
            "shop_subcategory_label": "Тип",
            "tier": "Тир",
            "demand_level": "Спрос",
            "sales_per_day": "Продаж/день",
            "sell_likelihood": "Вероятность продажи",
            "city_ru": "Город",
            "craft_cost": "Себестоимость",
            "min_sell": "Мин. продажа",
            "sell_price": "Sell min",
            "buy_price": "Buy max",
            "profit_order": "Профит (sell order)",
            "profit_instant": "Профит (instant)",
            "margin": "Маржа %",
        }
        widths = {
            "name_ru": 200,
            "shop_subcategory_label": 100,
            "tier": 45,
            "demand_level": 80,
            "sales_per_day": 80,
            "sell_likelihood": 260,
            "city_ru": 100,
            "craft_cost": 95,
            "min_sell": 95,
            "sell_price": 85,
            "buy_price": 85,
            "profit_order": 110,
            "profit_instant": 110,
            "margin": 65,
        }
        for column in columns:
            self.tree.heading(column, text=headings[column])
            anchor = "w" if column in ("name_ru", "shop_subcategory_label", "sell_likelihood") else "center"
            self.tree.column(column, width=widths[column], anchor=anchor)

        y_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

    def _filter_key_from_display(self, value: str) -> str:
        return value.split(":", 1)[0] if ":" in value else value

    def _set_filter_display(self, var: tk.StringVar, key: str, labels: dict[str, str]) -> None:
        var.set(f"{key}:{labels.get(key, key)}")

    def _refresh_primary_options(self) -> None:
        self.filter_primary_combo["values"] = [
            f"{key}:{label}" for key, label in SHOP_PRIMARY.items()
        ]
        current = self._filter_key_from_display(self.filter_primary_var.get())
        if current not in SHOP_PRIMARY:
            current = "all"
        self._set_filter_display(self.filter_primary_var, current, SHOP_PRIMARY)

    def _refresh_subcategory_options(self) -> None:
        primary = self._filter_key_from_display(self.filter_primary_var.get())
        subcategories = SHOP_SUBCATEGORIES.get(primary, [("all", "Все")])
        self.filter_subcategory_combo["values"] = [
            f"{key}:{label}" for key, label in subcategories
        ]
        current = self._filter_key_from_display(self.filter_subcategory_var.get())
        valid_keys = {key for key, _ in subcategories}
        if current not in valid_keys:
            current = "all"
        labels = {key: label for key, label in subcategories}
        self._set_filter_display(self.filter_subcategory_var, current, labels)

    def _build_shop_filter(self) -> ShopFilter:
        return ShopFilter(
            primary=self._filter_key_from_display(self.filter_primary_var.get()),
            subcategory=self._filter_key_from_display(self.filter_subcategory_var.get()),
            name_query=self.filter_name_var.get(),
        )

    def _on_primary_changed(self, _event=None) -> None:
        self._refresh_subcategory_options()
        self._apply_client_filters()

    def _on_filter_changed(self, _event=None) -> None:
        self._apply_client_filters()

    def _on_name_filter_changed(self, *_args) -> None:
        if self._filter_update_job is not None:
            self.after_cancel(self._filter_update_job)
        self._filter_update_job = self.after(200, self._apply_client_filters)

    def _apply_client_filters(self) -> None:
        self._filter_update_job = None
        if not self.all_results:
            self.filter_count_var.set("Нет данных — нажмите «Сканировать»")
            return

        shop_filter = self._build_shop_filter()
        filtered = filter_results(self.all_results, shop_filter)
        self._render_results(filtered)

        total = len(self.all_results)
        shown = len(filtered)
        if shown == total:
            self.filter_count_var.set(f"Показано {shown} из {total}")
        else:
            self.filter_count_var.set(f"Показано {shown} из {total} (фильтр активен)")

    def _render_results(self, results: list[dict]) -> None:
        self.tree.delete(*self.tree.get_children())
        for row in results:
            likelihood = row.get("sell_likelihood", "")
            warning = row.get("price_warning")
            if warning:
                likelihood = f"{likelihood} ⚠ {warning}"
            self.tree.insert(
                "",
                "end",
                values=(
                    row["name_ru"],
                    row.get("shop_subcategory_label", ""),
                    row["tier"],
                    row.get("demand_level", ""),
                    row.get("sales_per_day", ""),
                    likelihood,
                    row["city_ru"],
                    f"{row['craft_cost']:,}",
                    f"{row['min_sell_price']:,}",
                    f"{row['market_sell_price']:,}",
                    f"{row['market_buy_price']:,}",
                    f"{row['profit_sell_order']:,}",
                    f"{row['profit_instant_sell']:,}",
                    row["profit_margin_pct"],
                ),
            )

    def _update_fee_hint(self) -> None:
        premium = self.premium_var.get()
        tax = TAX_PREMIUM if premium else TAX_FREE
        total = total_sell_order_fee_rate(premium)
        multiplier = break_even_multiplier(premium)
        tax_pct = int(tax * 100)
        total_pct = total * 100
        setup_pct = SETUP_FEE * 100
        self.fee_hint_var.set(
            f"Sell order: {setup_pct:.1f}% размещение + {tax_pct}% налог = {total_pct:.1f}% всего "
            f"(мин. цена ×{multiplier:.4f})"
        )

    def _load_scanner(self) -> None:
        if not RECIPES_PATH.exists():
            self.status_var.set(
                "Нет data/recipes.json. Запустите: python scripts/build_recipes.py"
            )
            self.scan_button.state(["disabled"])
            return

        if not self.localizer.loaded:
            self.status_var.set(
                "Нет data/item_names_ru.json. Запустите: python scripts/build_item_names.py"
            )
            self.scan_button.state(["disabled"])
            return

        self.scanner = CraftScanner(
            RECIPES_PATH,
            on_progress=self._set_status_threadsafe,
            localizer=self.localizer,
        )
        self.status_var.set(
            f"Загружено рецептов оружия и брони: {len(self.scanner.gear_recipes)} | "
            f"русских названий: {self.localizer.count}"
        )

    def _set_status_threadsafe(self, message: str) -> None:
        self.after(0, lambda: self.status_var.set(message))

    def start_scan(self) -> None:
        if self.scanner is None:
            messagebox.showerror("Ошибка", "База рецептов не загружена.")
            return
        if self._scan_thread and self._scan_thread.is_alive():
            return

        self.scan_button.state(["disabled"])
        self.status_var.set("Сканирование...")
        self.tree.delete(*self.tree.get_children())
        self.all_results = []

        def worker() -> None:
            try:
                premium = self.premium_var.get()
                self.after(0, self._update_fee_hint)
                multiplier = break_even_multiplier(premium)
                total_fee = total_sell_order_fee_rate(premium) * 100
                self._set_status_threadsafe(
                    f"Комиссии sell order: 2.5% + {'4' if premium else '8'}% = {total_fee:.1f}% | "
                    f"мин. цена ×{multiplier:.4f}"
                )
                results = self.scanner.scan(
                    region=self.region_var.get(),
                    cities=CITIES,
                    tier=int(self.tier_var.get()),
                    rrr_percent=float(self.rrr_var.get()),
                    premium=premium,
                    use_buy_orders=self.buy_orders_var.get(),
                    min_profit=float(self.min_profit_var.get()),
                )
                self.after(0, lambda: self._show_results(results))
            except Exception as exc:  # noqa: BLE001 - show error in UI
                self.after(0, lambda: messagebox.showerror("Ошибка сканирования", str(exc)))
            finally:
                self.after(0, lambda: self.scan_button.state(["!disabled"]))

        self._scan_thread = threading.Thread(target=worker, daemon=True)
        self._scan_thread.start()

    def _show_results(self, results: list[dict]) -> None:
        self.all_results = results
        self._apply_client_filters()
        shown = len(filter_results(self.all_results, self._build_shop_filter()))
        self.status_var.set(
            f"Сканирование завершено. Загружено {len(results)} крафтов. "
            f"Фильтры применяются мгновенно без повторного сканирования."
        )
        if shown != len(results):
            self.filter_count_var.set(f"Показано {shown} из {len(results)} (фильтр активен)")


def main() -> None:
    app = AlbionCraftApp()
    app.mainloop()


if __name__ == "__main__":
    main()
