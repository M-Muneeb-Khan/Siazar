from concurrent.futures import ThreadPoolExecutor
import csv
import io
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient

from backend.api import create_app
from backend.csv_import import MAX_BYTES, MAX_ROWS
from backend.storage import RunStore

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
ROOT = "/api/v1/runs"
MAPPING = {
    "inventory": {"sku": "SKU", "price": "Price", "stock": "Stock"},
    "supplier": {"sku": "Product Code", "price": "New Price", "stock": "Available"},
}


class ApiIntegrationTests(unittest.TestCase):
    integrity_error = sqlite3.IntegrityError

    def setUp(self):
        self.store = self.make_store()
        self.client = self.enterContext(TestClient(create_app(store=self.store)))

    def make_store(self):
        temp = self.enterContext(TemporaryDirectory())
        return RunStore(Path(temp) / "integration.sqlite3")

    def request(self, method, path, status=200, **kwargs):
        response = self.client.request(method, path, **kwargs)
        self.assertEqual(response.status_code, status, response.text[:1000])
        return response

    def new_run(self, sample=False):
        run = self.request("POST", ROOT, 201, json={"sample": sample}).json()
        return f'{ROOT}/{run["id"]}', run

    def upload(self, path, kind, contents, status=200, **kwargs):
        return self.request(
            "PUT", f"{path}/files/{kind}", status,
            files={"file": (f"{kind}.csv", contents, "text/plain")}, **kwargs,
        ).json()

    def compare_sample(self):
        path, draft = self.new_run(sample=True)
        result = self.request("POST", path + "/compare", json={"revision": draft["revision"]})
        return path, result.json()

    def decide(self, path, revision, decisions, status=200):
        return self.request(
            "PUT", path + "/decisions", status,
            json={"revision": revision, "decisions": [
                {"item_id": item_id, "decision": decision} for item_id, decision in decisions
            ]},
        ).json()

    def test_uploaded_fixture_review_exports_and_reopen(self):
        path, run = self.new_run()
        self.assertEqual((run["status"], run["revision"]), ("draft", 0))
        for kind, expected_rows in (("inventory", 6), ("supplier", 7)):
            uploaded = self.upload(path, kind, (FIXTURES / f"{kind}.csv").read_bytes())
            self.assertEqual(uploaded["suggested_mapping"], MAPPING[kind])
            self.assertEqual(uploaded["row_count"], expected_rows)
            self.assertEqual(len(uploaded["preview_rows"]), 5)
        reopened = self.request("GET", path, params={"include_previews": "true"}).json()
        self.assertEqual(reopened["files"]["inventory"]["preview_rows"][0]["values"][0], "00124")
        self.assertEqual(reopened["files"]["supplier"]["suggested_mapping"], MAPPING["supplier"])
        mapped = self.request("PUT", path + "/mapping", json={
            "revision": uploaded["revision"], **MAPPING,
        }).json()
        compared = self.request("POST", path + "/compare", json={"revision": mapped["revision"]}).json()
        self.assertEqual(compared["counts"], {
            "changed": 2, "unchanged": 1, "inventory-only": 1, "supplier-only": 1,
            "invalid": 1, "duplicate": 1,
        })
        self.assertEqual(compared["approval_count"], 0)
        page = self.request("GET", path + "/items", params={
            "classification": "changed", "search": "001", "page_size": 1,
        }).json()
        self.assertEqual(page["total"], 1)
        item, = page["items"]
        self.assertEqual(item["sku"], "00124")
        self.assertEqual(item["inventory"]["price"], "19.99")
        self.assertEqual(item["supplier"]["price"], "21.49")
        self.assertEqual(item["supplier"]["stock"], 8)
        self.assertIsNone(item["decision"])
        self.request("GET", path + "/export/inventory", 409)
        reviewed = self.decide(path, compared["revision"], [(item["id"], "approve")])
        self.assertEqual(reviewed["approval_count"], 1)
        finalized = self.request(
            "POST", path + "/finalize", json={"revision": reviewed["revision"]}
        ).json()
        self.assertEqual(finalized["status"], "finalized")
        self.assertIsNotNone(finalized["finalized_at"])

        export = self.request("GET", path + "/export/inventory")
        self.assertEqual(export.headers["content-disposition"], 'attachment; filename="inventory.csv"')
        rows = list(csv.reader(io.StringIO(export.text)))
        with (FIXTURES / "inventory.csv").open(newline="", encoding="utf-8") as fixture:
            expected = list(csv.reader(fixture))
        expected[1][2:4] = ["21.49", "8"]
        self.assertEqual(rows, expected)
        exceptions = self.request("GET", path + "/export/exceptions")
        report = list(csv.DictReader(io.StringIO(exceptions.text)))
        self.assertEqual(
            [row["row"] for row in report if row["sku"] == "S-006" and row["source"] == "supplier"],
            ["6", "7"],
        )
        self.assertEqual({row["sku"] for row in report}, {"S-004", "S-005", "S-006", "NEW-01"})

        with TestClient(create_app(store=self.store)) as restarted:
            self.assertEqual(restarted.get(ROOT).json()["runs"], [finalized])
            self.assertEqual(restarted.get(path + "/export/inventory").content, export.content)
            self.assertEqual(restarted.get(path + "/export/exceptions").content, exceptions.content)

        for method, endpoint, payload in (
            ("PUT", "/mapping", MAPPING),
            ("PUT", "/decisions", {"decisions": [{"item_id": item["id"], "decision": "skip"}]}),
            ("POST", "/compare", {}),
            ("POST", "/finalize", {}),
        ):
            self.request(method, path + endpoint, 409, json={
                "revision": finalized["revision"], **payload,
            })
        self.upload(path, "inventory", b"SKU,Price,Stock\n", 409)

    def test_mapping_and_replacement_invalidate_stale_comparisons(self):
        path, compared = self.compare_sample()
        page = self.request("GET", path + "/items", params={
            "classification": "changed", "page": 2, "page_size": 1,
        }).json()
        self.assertEqual(page["total"], 2)
        item, = page["items"]
        reviewed = self.decide(path, compared["revision"], [(item["id"], "approve")])
        invalid = {**MAPPING, "supplier": {**MAPPING["supplier"], "stock": "New Price"}}
        self.request("PUT", path + "/mapping", 422, json={"revision": reviewed["revision"], **invalid})
        self.assertEqual(self.request("GET", path).json(), reviewed)
        mapped = self.request("PUT", path + "/mapping", json={
            "revision": reviewed["revision"], **MAPPING,
        }).json()
        self.assertEqual(mapped["status"], "draft")
        self.assertEqual(mapped["approval_count"], 0)
        self.assertEqual(self.request("GET", path + "/items").json()["total"], 0)
        self.decide(path, reviewed["revision"], [(item["id"], "approve")], 409)
        compared = self.request("POST", path + "/compare", json={"revision": mapped["revision"]}).json()
        self.upload(path, "supplier", b"SKU,Price,Stock\n", 409, params={"revision": mapped["revision"]})
        replaced = self.upload(path, "supplier", b"SKU,Price,Stock\n00124,1,2\n", params={
            "revision": compared["revision"],
        })
        self.assertEqual(self.request("GET", path + "/items").json()["items"], [])
        self.request("POST", path + "/compare", 422, json={"revision": replaced["revision"]})

    def test_invalid_batches_roll_back_and_cannot_use_another_runs_item(self):
        path, compared = self.compare_sample()
        other_path, _ = self.compare_sample()
        items = self.request("GET", path + "/items").json()["items"]
        changed = next(item for item in items if item["selectable"])
        for blocked in (item for item in items if item["classification"] in {"invalid", "duplicate"}):
            self.decide(path, compared["revision"], [
                (changed["id"], "approve"), (blocked["id"], "approve"),
            ], 409)
        foreign = self.request("GET", other_path + "/items").json()["items"][0]
        self.decide(path, compared["revision"], [(foreign["id"], "skip")], 404)
        self.decide(path, compared["revision"], [
            (changed["id"], "approve"), (changed["id"], "skip"),
        ], 400)
        self.assertEqual(self.request("GET", path).json(), compared)
        reviewed = self.decide(path, compared["revision"], [(changed["id"], "approve")])
        self.decide(path, compared["revision"], [(changed["id"], "skip")], 409)
        skipped = self.decide(path, reviewed["revision"], [(changed["id"], "skip")])
        self.assertEqual(skipped["approval_count"], 0)

    def test_concurrent_review_requests_cannot_both_use_the_same_revision(self):
        path, compared = self.compare_sample()
        item = next(item for item in self.request("GET", path + "/items").json()["items"]
                    if item["selectable"])

        def submit(decision):
            return self.client.put(path + "/decisions", json={
                "revision": compared["revision"],
                "decisions": [{"item_id": item["id"], "decision": decision}],
            }).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(submit, ["approve", "skip"])), [200, 409])

    def test_invalid_uploads_leave_run_unchanged(self):
        path, before = self.new_run(sample=True)
        header = b"SKU,Price,Stock\n"
        for contents, status in (
            (header + b'A,"1,2\n', 400),
            (header + b"A,1,2\xff", 400),
            (header + b"A,1,2\n" * (MAX_ROWS + 1), 400),
            (b"X" * (MAX_BYTES + 1), 413),
            (b"X" * (MAX_BYTES + 100_000), 413),
        ):
            with self.subTest(status=status, length=len(contents)):
                self.assertIn("message", self.upload(path, "inventory", contents, status))
        self.assertEqual(self.request("GET", path).json(), before)

    def test_export_neutralizes_formula_like_text_and_preserves_numeric_cells(self):
        path, _ = self.new_run()
        self.upload(path, "inventory", (
            b'SKU,Price,Stock,=Header,Product\n'
            b'=A, 1.00 ,02,"\tvalue","  @SUM(1,2)"\n'
            b'-B,2,0,+text,"\nline"\n'
        ))
        uploaded = self.upload(path, "supplier", b"Product Code,New Price,Available\n=A,2,0\n")
        mapped = self.request("PUT", path + "/mapping", json={
            "revision": uploaded["revision"], **MAPPING,
        }).json()
        compared = self.request("POST", path + "/compare", json={"revision": mapped["revision"]}).json()
        self.request("POST", path + "/finalize", json={"revision": compared["revision"]})
        rows = list(csv.reader(io.StringIO(self.request("GET", path + "/export/inventory").text)))
        self.assertEqual(rows, [
            ["SKU", "Price", "Stock", "'=Header", "Product"],
            ["'=A", " 1.00 ", "02", "'\tvalue", "'  @SUM(1,2)"],
            ["'-B", "2", "0", "'+text", "'\nline"],
        ])
        report = list(csv.DictReader(io.StringIO(self.request("GET", path + "/export/exceptions").text)))
        self.assertEqual(report[0]["sku"], "'-B")

    def test_export_keeps_small_decimal_and_large_stock_exact(self):
        path, _ = self.new_run()
        self.upload(path, "inventory", b"SKU,Price,Stock\n001,1,2\n")
        stock = 2 ** 63
        uploaded = self.upload(
            path, "supplier", f"Product Code,New Price,Available\n001,0.00000001,{stock}\n".encode()
        )
        mapped = self.request("PUT", path + "/mapping", json={
            "revision": uploaded["revision"], **MAPPING,
        }).json()
        compared = self.request("POST", path + "/compare", json={"revision": mapped["revision"]}).json()
        item, = self.request("GET", path + "/items").json()["items"]
        self.assertEqual(item["supplier"]["price"], "0.00000001")
        self.assertEqual(item["supplier"]["stock"], stock)
        self.assertEqual(item["supplier"]["stock_text"], str(stock))
        reviewed = self.decide(path, compared["revision"], [(item["id"], "approve")])
        self.request("POST", path + "/finalize", json={"revision": reviewed["revision"]})
        rows = list(csv.reader(io.StringIO(self.request("GET", path + "/export/inventory").text)))
        self.assertEqual(rows[1], ["001", "0.00000001", str(stock)])

    def test_long_unicode_skus_match_exactly_and_search_is_literal(self):
        path, _ = self.new_run()
        sku = "Áb_%001" + "".join(f"{index:04x}" for index in range(1_000))
        inventory = f"SKU,Price,Stock\n{sku},1,2\n".encode()
        supplier = f"Product Code,New Price,Available\n {sku} ,2,3\n{sku.lower()},1,2\n".encode()
        self.upload(path, "inventory", inventory)
        uploaded = self.upload(path, "supplier", supplier)
        mapped = self.request("PUT", path + "/mapping", json={
            "revision": uploaded["revision"], **MAPPING,
        }).json()
        result = self.request("POST", path + "/compare", json={"revision": mapped["revision"]}).json()
        self.assertEqual(result["counts"]["changed"], 1)
        self.assertEqual(result["counts"]["supplier-only"], 1)
        matches = self.request("GET", path + "/items", params={"search": "ÁB_%001"}).json()
        self.assertEqual([item["sku"] for item in matches["items"]], [sku])
        self.assertEqual(self.request("GET", path + "/items", params={"search": "\x00"}).json()["total"], 0)

    def test_database_rejects_cross_run_source_and_cascades_deletion(self):
        path, reviewed = self.compare_sample()
        _, other = self.new_run(sample=True)
        item = next(item for item in self.request("GET", path + "/items").json()["items"]
                    if item["selectable"])
        self.decide(path, reviewed["revision"], [(item["id"], "approve")])
        with self.assertRaises(self.integrity_error), self.store._transaction(write=True) as db:
            db.execute(
                "INSERT INTO comparison_source VALUES (?, ?, ?, ?)",
                (other["id"], item["id"], "inventory", 2),
            )
        self.request("DELETE", path, 204)
        self.request("GET", path, 404)
        with self.store._transaction() as db:
            for table in ("import_file", "import_row", "comparison_item", "comparison_source",
                          "review_decision"):
                with self.subTest(table=table):
                    self.assertEqual(db.execute(
                        f"SELECT COUNT(*) AS total FROM {table} WHERE run_id = ?", (reviewed["id"],),
                    ).fetchone()["total"], 0)
        self.assertEqual(self.request("GET", ROOT, params={"page_size": 1}).json()["total"], 1)

    def test_json_errors_and_local_cors(self):
        self.assertIn("message", self.request("GET", ROOT + "/missing", 404).json())
        invalid = self.request("POST", ROOT, 422, json={"currency": "usd"}).json()
        self.assertEqual(invalid["details"][0]["field"], ["body", "currency"])
        for origin, status in (("http://localhost:5173", 200), ("https://example.com", 400)):
            response = self.request("OPTIONS", ROOT, status, headers={
                "Origin": origin, "Access-Control-Request-Method": "POST",
            })
            self.assertEqual(response.headers.get("access-control-allow-origin"),
                             origin if status == 200 else None)


def load_tests(loader, suite, _pattern):
    database_url = os.environ.get("SIAZAR_TEST_POSTGRES_URL")
    if not database_url:
        return suite

    import psycopg

    from tests.postgres_support import temporary_postgres_store

    class PostgresApiIntegrationTests(ApiIntegrationTests):
        integrity_error = psycopg.IntegrityError

        def make_store(self):
            return self.enterContext(temporary_postgres_store(database_url))

    suite.addTests(loader.loadTestsFromTestCase(PostgresApiIntegrationTests))
    return suite
