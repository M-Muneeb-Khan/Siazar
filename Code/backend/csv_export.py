"""Render spreadsheet-readable exports from a frozen comparison snapshot."""

import csv
import io
import unicodedata

from .csv_import import resolve_mapping
from .reconciliation import Classification


def _spreadsheet_text(value: str) -> str:
    trimmed = value.lstrip()
    prefix = value[:len(value) - len(trimmed)]
    has_leading_control = any(unicodedata.category(char) == "Cc" for char in prefix)
    if has_leading_control or (trimmed and (
        unicodedata.category(trimmed[0]) == "Cc" or trimmed.startswith(("=", "+", "-", "@"))
    )):
        return "'" + value
    return value


def inventory_csv(table, mapping, items) -> str:
    columns = resolve_mapping(table, mapping)
    inventory_sources = {
        row["line_number"]: (row, item)
        for item in items
        for row in item["sources"]["inventory"]
    }
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(map(_spreadsheet_text, table.headers))
    for row in table.rows:
        old, item = inventory_sources[row.line_number]
        cells = list(map(_spreadsheet_text, row.values))
        for field in ("price", "stock"):
            column = columns[field]
            if item["decision"] == "approve":
                cells[column] = item["supplier"][field]
            elif old[field] is not None:
                cells[column] = row.values[column]
        writer.writerow(cells)
    return output.getvalue()


def exceptions_csv(items) -> str:
    reasons = {
        Classification.INVENTORY_ONLY: "SKU is missing from the supplier CSV.",
        Classification.SUPPLIER_ONLY: "SKU is missing from the inventory CSV.",
        Classification.DUPLICATE: "SKU is duplicated in at least one CSV.",
    }
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["source", "row", "sku", "reason", "classification"])
    for item in items:
        classification = item["classification"]
        if classification in (Classification.CHANGED, Classification.UNCHANGED):
            continue
        for kind, rows in item["sources"].items():
            for row in rows:
                messages = [f'{issue["field"]}: {issue["message"]}' for issue in row["issues"]]
                if classification in reasons:
                    messages.insert(0, reasons[classification])
                if messages:
                    writer.writerow([
                        kind, row["line_number"], _spreadsheet_text(item["sku"]),
                        " ".join(messages), classification,
                    ])
    return output.getvalue()
