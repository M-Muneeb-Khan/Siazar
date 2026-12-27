"""Normalize and compare inventory snapshots without changing source rows."""

from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
import re

from .csv_import import CsvRow, CsvTable, resolve_mapping

_PRICE = re.compile(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
_STOCK = re.compile(r"[0-9]+")


class Classification(StrEnum):
    CHANGED = "changed"
    UNCHANGED = "unchanged"
    INVENTORY_ONLY = "inventory-only"
    SUPPLIER_ONLY = "supplier-only"
    INVALID = "invalid"
    DUPLICATE = "duplicate"


@dataclass(frozen=True)
class RowIssue:
    field: str
    message: str


@dataclass(frozen=True)
class NormalizedRow:
    source: CsvRow
    sku: str
    price: Decimal | None
    stock: int | None
    issues: tuple[RowIssue, ...]


@dataclass(frozen=True)
class ComparisonItem:
    sku: str
    classification: Classification
    inventory: tuple[NormalizedRow, ...]
    supplier: tuple[NormalizedRow, ...]

    @property
    def selectable(self) -> bool:
        return self.classification == Classification.CHANGED


@dataclass(frozen=True)
class Comparison:
    items: tuple[ComparisonItem, ...]

    @property
    def counts(self) -> dict[Classification, int]:
        totals = Counter(item.classification for item in self.items)
        return {classification: totals[classification] for classification in Classification}


def normalize_rows(table: CsvTable, mapping: dict[str, str]) -> tuple[NormalizedRow, ...]:
    columns = resolve_mapping(table, mapping)
    return tuple(_normalize_row(row, columns) for row in table.rows)


def _normalize_row(row: CsvRow, columns: dict[str, int]) -> NormalizedRow:
    sku = row.values[columns["sku"]].strip()
    price_text = row.values[columns["price"]].strip()
    stock_text = row.values[columns["stock"]].strip()
    issues = []

    if not sku:
        issues.append(RowIssue("sku", "SKU is required."))

    price = None
    if _PRICE.fullmatch(price_text):
        price = Decimal(price_text)
    else:
        issues.append(RowIssue("price", "Price must be a nonnegative decimal number."))

    stock = None
    if _STOCK.fullmatch(stock_text):
        try:
            stock = int(stock_text)
        except ValueError:
            issues.append(RowIssue("stock", "Stock has too many digits."))
    else:
        issues.append(RowIssue("stock", "Stock must be a nonnegative integer."))

    return NormalizedRow(row, sku, price, stock, tuple(issues))


def compare(
    inventory: CsvTable,
    inventory_mapping: dict[str, str],
    supplier: CsvTable,
    supplier_mapping: dict[str, str],
) -> Comparison:
    inventory_groups, inventory_blank = _group_rows(normalize_rows(inventory, inventory_mapping))
    supplier_groups, supplier_blank = _group_rows(normalize_rows(supplier, supplier_mapping))

    items = []
    for sku in inventory_groups.keys() | supplier_groups.keys():
        old = tuple(inventory_groups.get(sku, ()))
        new = tuple(supplier_groups.get(sku, ()))
        items.append(ComparisonItem(sku, _classify(old, new), old, new))

    items.sort(key=lambda item: item.sku)
    items.extend(
        ComparisonItem("", Classification.INVALID, (row,), ()) for row in inventory_blank
    )
    items.extend(
        ComparisonItem("", Classification.INVALID, (), (row,)) for row in supplier_blank
    )
    return Comparison(tuple(items))


def _group_rows(
    rows: tuple[NormalizedRow, ...],
) -> tuple[dict[str, list[NormalizedRow]], list[NormalizedRow]]:
    groups: dict[str, list[NormalizedRow]] = {}
    blanks = []
    for row in rows:
        if row.sku:
            groups.setdefault(row.sku, []).append(row)
        else:
            blanks.append(row)
    return groups, blanks


def _classify(
    inventory: tuple[NormalizedRow, ...], supplier: tuple[NormalizedRow, ...]
) -> Classification:
    if len(inventory) > 1 or len(supplier) > 1:
        return Classification.DUPLICATE
    if any(row.issues for row in inventory + supplier):
        return Classification.INVALID
    if not supplier:
        return Classification.INVENTORY_ONLY
    if not inventory:
        return Classification.SUPPLIER_ONLY
    if (inventory[0].price, inventory[0].stock) == (supplier[0].price, supplier[0].stock):
        return Classification.UNCHANGED
    return Classification.CHANGED
