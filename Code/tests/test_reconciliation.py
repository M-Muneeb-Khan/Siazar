import unittest
from decimal import Decimal
from pathlib import Path

from backend.csv_import import (
    MAX_BYTES,
    MAX_ROWS,
    CsvImportError,
    MappingError,
    parse_csv,
    resolve_mapping,
    suggest_mapping,
)
from backend.reconciliation import Classification, compare, normalize_rows

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
HEADER = b"SKU,Price,Stock\n"
MAPPING = {"sku": "SKU", "price": "Price", "stock": "Stock"}


class CsvImportTests(unittest.TestCase):
    def test_utf8_bom_quoted_cells_and_source_lines(self):
        table = parse_csv(
            '\ufeffSKU,Price,Stock,Name\r\nA,1,2,"Café,\r\nLamp"\r\n\r\nB,2,3,Stand\r\n'.encode()
        )
        self.assertEqual(table.headers, ("SKU", "Price", "Stock", "Name"))
        self.assertEqual(table.rows[0].values[3], "Café,\r\nLamp")
        self.assertEqual([row.line_number for row in table.rows], [2, 5])

    def test_rejects_invalid_imports(self):
        cases = [
            (b"", "header"),
            (b"SKU,,Stock\n", "header"),
            (b"SKU,SKU,Stock\n", "duplicate"),
            (HEADER + b"A,1\n", "Line 2"),
            (HEADER + b"A,1,2,extra\n", "Line 2"),
            (HEADER + b'A,"1,2\n', "Invalid CSV"),
            (HEADER + b'A,"1"x,2\n', "Invalid CSV"),
            (HEADER + b"A,1,2\xff", "UTF-8"),
            (HEADER + b"A,1,2\x00", "NUL"),
        ]
        for contents, message in cases:
            with self.subTest(contents=contents):
                with self.assertRaisesRegex(CsvImportError, message):
                    parse_csv(contents)

    def test_limits(self):
        within_rows = HEADER + b"A,1,2\n" * MAX_ROWS
        self.assertEqual(len(parse_csv(within_rows).rows), MAX_ROWS)
        with self.assertRaisesRegex(CsvImportError, "row limit"):
            parse_csv(within_rows + b"B,1,2\n")
        within_bytes = HEADER + b"\n" * (MAX_BYTES - len(HEADER))
        self.assertEqual(parse_csv(within_bytes).rows, ())
        with self.assertRaisesRegex(CsvImportError, "byte limit"):
            parse_csv(within_bytes + b"\n")

    def test_suggestions_skip_ambiguous_and_missing_fields(self):
        table = parse_csv(b" Product_Code ,Price,New Price,Warehouse\n")
        self.assertEqual(suggest_mapping(table), {"sku": " Product_Code "})
        self.assertEqual(
            resolve_mapping(
                table, {"sku": " Product_Code ", "price": "New Price", "stock": "Warehouse"}
            ),
            {"sku": 0, "price": 2, "stock": 3},
        )

    def test_rejects_incomplete_unknown_and_reused_mappings(self):
        table = parse_csv(HEADER)
        for mapping in (
            {"sku": "SKU", "price": "Price"},
            {**MAPPING, "unexpected": "Stock"},
            {**MAPPING, "stock": "Unknown"},
            {**MAPPING, "stock": "Price"},
        ):
            with self.subTest(mapping=mapping):
                with self.assertRaises(MappingError):
                    resolve_mapping(table, mapping)


class ReconciliationTests(unittest.TestCase):
    def test_fictional_fixture(self):
        inventory = parse_csv((FIXTURES / "inventory.csv").read_bytes())
        supplier = parse_csv((FIXTURES / "supplier.csv").read_bytes())
        self.assertEqual(suggest_mapping(inventory), MAPPING)
        self.assertEqual(
            suggest_mapping(supplier),
            {"sku": "Product Code", "price": "New Price", "stock": "Available"},
        )
        result = compare(inventory, MAPPING, supplier, suggest_mapping(supplier))
        self.assertEqual(
            result.counts,
            {
                Classification.CHANGED: 2,
                Classification.UNCHANGED: 1,
                Classification.INVENTORY_ONLY: 1,
                Classification.SUPPLIER_ONLY: 1,
                Classification.INVALID: 1,
                Classification.DUPLICATE: 1,
            },
        )
        by_sku = {item.sku: item for item in result.items}
        self.assertEqual({item.sku for item in result.items if item.selectable}, {"00124", "S-003"})
        self.assertEqual(by_sku["00124"].inventory[0].price, Decimal("19.99"))
        self.assertEqual(by_sku["00124"].supplier[0].price, Decimal("21.49"))
        self.assertEqual(by_sku["00124"].supplier[0].stock, 8)
        self.assertEqual(by_sku["S-003"].supplier[0].stock, 0)
        self.assertEqual(by_sku["124"].classification, Classification.UNCHANGED)
        self.assertEqual(by_sku["S-004"].classification, Classification.INVENTORY_ONLY)
        self.assertEqual(by_sku["NEW-01"].classification, Classification.SUPPLIER_ONLY)
        self.assertEqual(by_sku["S-005"].classification, Classification.INVALID)
        self.assertEqual(by_sku["S-005"].supplier[0].issues[0].field, "stock")
        duplicate = by_sku["S-006"]
        self.assertEqual(duplicate.classification, Classification.DUPLICATE)
        self.assertEqual([row.source.line_number for row in duplicate.supplier], [6, 7])
        self.assertEqual(inventory.rows[0].values, ("00124", "Desk Lamp", "19.99", "10", "Lighting"))

    def test_exact_trimmed_sku_and_decimal_equality(self):
        result = self.compare_rows(b" Ab ,1.000,2\nab,3,4\n", b"Ab,1,02\nAB,3,4\n")
        self.assertEqual(
            {item.sku: item.classification for item in result.items},
            {
                "Ab": Classification.UNCHANGED,
                "ab": Classification.INVENTORY_ONLY,
                "AB": Classification.SUPPLIER_ONLY,
            },
        )

    def test_duplicate_inventory_blocks_updates_and_preserves_invalid_rows(self):
        result = self.compare_rows(b" A ,1,2\nA,-1,3\n", b"A,3,4\n")
        item, = result.items
        self.assertEqual(item.classification, Classification.DUPLICATE)
        self.assertFalse(item.selectable)
        self.assertEqual([row.source.line_number for row in item.inventory], [2, 3])
        self.assertEqual(item.inventory[1].issues[0].field, "price")

    def test_blank_skus_are_reported_individually(self):
        result = self.compare_rows(b",5,1\n   ,6,2\n", b",7,2\n")
        self.assertEqual(result.counts[Classification.INVALID], 3)
        self.assertEqual(
            [row.source.line_number for item in result.items for row in item.inventory], [2, 3]
        )
        self.assertEqual(result.items[2].supplier[0].issues[0].field, "sku")

    def test_invalid_supplier_only_and_invalid_inventory_match(self):
        result = self.compare_rows(b"A,wrong,2\n", b"A,1,2\nB,2,1.5\n")
        self.assertEqual(result.counts[Classification.INVALID], 2)
        self.assertTrue(all(not item.selectable for item in result.items))

    def test_numeric_edge_cases(self):
        table = parse_csv(
            HEADER
            + b"A,0.123456789012345678901234567891,0\nB,NaN,-2\nC,Infinity,\n"
            + b"D,-0,1.0\nE,1e2,1e2\nF,,one\nG,.5,0003\n"
        )
        rows = normalize_rows(table, MAPPING)
        self.assertEqual(rows[0].price, Decimal("0.123456789012345678901234567891"))
        self.assertIs(type(rows[0].stock), int)
        for row in rows[1:6]:
            with self.subTest(row=row.sku):
                self.assertIsNone(row.price)
                self.assertIsNone(row.stock)
                self.assertEqual([issue.field for issue in row.issues], ["price", "stock"])
        self.assertEqual((rows[6].price, rows[6].stock), (Decimal("0.5"), 3))

    def test_empty_tables_have_zero_counts(self):
        result = self.compare_rows(b"", b"")
        self.assertEqual(result.items, ())
        self.assertEqual(result.counts, dict.fromkeys(Classification, 0))

    @staticmethod
    def compare_rows(inventory: bytes, supplier: bytes):
        return compare(parse_csv(HEADER + inventory), MAPPING, parse_csv(HEADER + supplier), MAPPING)
