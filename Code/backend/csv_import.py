"""Parse bounded UTF-8 CSV input and resolve the required inventory fields."""

import csv
from dataclasses import dataclass
import io
import re

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 5_000

_FIELD_ALIASES = {
    "sku": {"sku", "product sku", "product code", "item code"},
    "price": {"price", "retail price", "unit price", "new price"},
    "stock": {"stock", "quantity", "stock quantity", "on hand", "available"},
}


class CsvImportError(ValueError):
    """The file could not be imported as a rectangular CSV."""


class MappingError(ValueError):
    """The required fields do not map to distinct CSV columns."""


@dataclass(frozen=True)
class CsvRow:
    line_number: int
    values: tuple[str, ...]


@dataclass(frozen=True)
class CsvTable:
    headers: tuple[str, ...]
    rows: tuple[CsvRow, ...]


def parse_csv(contents: bytes) -> CsvTable:
    if len(contents) > MAX_BYTES:
        raise CsvImportError(f"CSV exceeds the {MAX_BYTES}-byte limit.")
    try:
        decoded = contents.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CsvImportError("CSV must use UTF-8 encoding.") from exc
    if "\x00" in decoded:
        raise CsvImportError("CSV contains a NUL character.")

    reader = csv.reader(io.StringIO(decoded, newline=""), strict=True)
    try:
        headers = tuple(next(reader, ()))
        if not headers or any(not header.strip() for header in headers):
            raise CsvImportError("CSV needs a header row with nonblank column names.")
        if len(set(headers)) != len(headers):
            raise CsvImportError("CSV contains duplicate column names.")

        rows = []
        while True:
            line_number = reader.line_num + 1
            values = next(reader, None)
            if values is None:
                break
            if not values:
                continue
            if len(values) != len(headers):
                raise CsvImportError(
                    f"Line {line_number} has {len(values)} fields. Expected {len(headers)}."
                )
            if len(rows) >= MAX_ROWS:
                raise CsvImportError(f"CSV exceeds the {MAX_ROWS}-row limit.")
            rows.append(CsvRow(line_number, tuple(values)))
    except csv.Error as exc:
        raise CsvImportError(f"Invalid CSV near line {reader.line_num}: {exc}") from exc

    return CsvTable(headers, tuple(rows))


def suggest_mapping(table: CsvTable) -> dict[str, str]:
    normalized = [
        re.sub(r"[\s_-]+", " ", header.strip().casefold())
        for header in table.headers
    ]
    suggestions = {}
    for field, aliases in _FIELD_ALIASES.items():
        matches = [
            header for header, label in zip(table.headers, normalized) if label in aliases
        ]
        if len(matches) == 1:
            suggestions[field] = matches[0]
    return suggestions


def resolve_mapping(table: CsvTable, mapping: dict[str, str]) -> dict[str, int]:
    if mapping.keys() != _FIELD_ALIASES.keys():
        raise MappingError("Map exactly the SKU, price and stock fields.")
    if any(header not in table.headers for header in mapping.values()):
        raise MappingError("Each mapped column must exist in the CSV headers.")
    if len(set(mapping.values())) != len(mapping):
        raise MappingError("Map each required field to a distinct column.")
    return {field: table.headers.index(header) for field, header in mapping.items()}
