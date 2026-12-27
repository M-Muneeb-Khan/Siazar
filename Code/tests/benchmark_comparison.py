"""Time the local API comparison with two fictional 5,000-row CSVs."""

from pathlib import Path
import resource
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from fastapi.testclient import TestClient

from backend.api import create_app

ROWS = 5_000
TRIALS = 5
RUNS = "/api/v1/runs"
MAPPING = {"sku": "SKU", "price": "Price", "stock": "Stock"}


def fixture(*, supplier: bool) -> bytes:
    rows = ["SKU,Price,Stock,Product"]
    for index in range(ROWS):
        price = "12.49" if supplier and index % 2 == 0 else "11.99"
        stock = index % 200
        rows.append(f"{index:05d},{price},{stock},Demo product {index}")
    return ("\n".join(rows) + "\n").encode()


def peak_rss_mib() -> float:
    units_per_mib = 1024 ** 2 if sys.platform == "darwin" else 1024
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / units_per_mib


def main() -> None:
    files = {"inventory": fixture(supplier=False), "supplier": fixture(supplier=True)}
    durations = []
    print(f"{TRIALS} trials, {ROWS:,} rows per CSV, FastAPI TestClient + file-backed SQLite")
    print(f"Input: {sum(map(len, files.values())):,} bytes total")
    with TemporaryDirectory() as temp, TestClient(create_app(Path(temp) / "benchmark.sqlite3")) as api:
        print(f"Peak process RSS before trials: {peak_rss_mib():.1f} MiB")
        for trial in range(TRIALS):
            run = api.post(RUNS).raise_for_status().json()
            path = f'{RUNS}/{run["id"]}'
            revision = run["revision"]
            for kind, contents in files.items():
                response = api.put(
                    f"{path}/files/{kind}",
                    params={"revision": revision},
                    files={"file": (f"{kind}.csv", contents, "text/csv")},
                ).raise_for_status().json()
                assert response["row_count"] == ROWS
                revision = response["revision"]
            mapped = api.put(f"{path}/mapping", json={
                "revision": revision, "inventory": MAPPING, "supplier": MAPPING,
            }).raise_for_status().json()

            start = perf_counter()
            result = api.post(f"{path}/compare", json={"revision": mapped["revision"]})
            elapsed = perf_counter() - start
            result = result.raise_for_status().json()
            assert result["status"] == "compared" and result["approval_count"] == 0
            assert result["counts"] == {
                "changed": ROWS // 2, "unchanged": ROWS // 2, "inventory-only": 0,
                "supplier-only": 0, "invalid": 0, "duplicate": 0,
            }
            durations.append(elapsed)
            print(f"Trial {trial + 1}: {elapsed:.3f} s")

        middle = median(durations)
        print(f"Median: {middle:.3f} s ({ROWS / middle:,.0f} matched SKUs/s)")
        print(f"Range: {min(durations):.3f}–{max(durations):.3f} s")
        print(f"Peak process RSS after trials: {peak_rss_mib():.1f} MiB")


if __name__ == "__main__":
    main()
