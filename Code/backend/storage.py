"""SQLite transaction management and reconciliation run workflow."""

from contextlib import closing, contextmanager
from dataclasses import asdict
from datetime import UTC, datetime
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from .csv_import import CsvRow, CsvTable, resolve_mapping, suggest_mapping
from .reconciliation import Classification, compare

KINDS = ("inventory", "supplier")


class RunError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def now() -> str:
    return datetime.now(UTC).isoformat()


class BaseRunStore:
    """Shared run workflow for the SQLite and PostgreSQL stores."""

    _row_lock = ""
    _sku_search = "instr(lower(c.sku), lower(?)) > 0"

    def initialize(self):
        raise NotImplementedError

    def _transaction(self, *, write=False):
        raise NotImplementedError

    def create(self, currency, sample):
        run_id = uuid4().hex
        with self._transaction(write=True) as db:
            db.execute(
                "INSERT INTO reconciliation_run (id, created_at, currency) VALUES (?, ?, ?)",
                (run_id, now(), currency),
            )
            for kind, (name, table) in sample.items():
                self._save_file(db, run_id, kind, name, table, suggest_mapping(table))
            return self._detail(db, run_id)

    def list_runs(self, page, page_size):
        with self._transaction() as db:
            ids = db.execute(
                """SELECT id FROM reconciliation_run
                   ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?""",
                (page_size, (page - 1) * page_size),
            ).fetchall()
            total = db.execute("SELECT COUNT(*) AS total FROM reconciliation_run").fetchone()["total"]
            return {
                "runs": [self._detail(db, row["id"]) for row in ids],
                "page": page,
                "page_size": page_size,
                "total": total,
            }

    def get(self, run_id, *, previews=False):
        with self._transaction() as db:
            return self._detail(db, run_id, previews=previews)

    def delete(self, run_id):
        with self._transaction(write=True) as db:
            self._run(db, run_id, lock=True)
            db.execute("DELETE FROM reconciliation_run WHERE id = ?", (run_id,))

    def upload(self, run_id, kind, name, table, revision):
        with self._transaction(write=True) as db:
            self._check_mutation(db, run_id, revision)
            self._reset_comparison(db, run_id)
            db.execute("DELETE FROM import_file WHERE run_id = ? AND kind = ?", (run_id, kind))
            self._save_file(db, run_id, kind, name, table)
            updated = self._advance(db, run_id, "draft")
            return {
                "kind": kind,
                "display_name": name,
                "headers": table.headers,
                "row_count": len(table.rows),
                "preview_rows": [asdict(row) for row in table.rows[:5]],
                "suggested_mapping": suggest_mapping(table),
                "revision": updated["revision"],
            }

    def set_mapping(self, run_id, revision, mappings):
        with self._transaction(write=True) as db:
            self._check_mutation(db, run_id, revision)
            for kind, mapping in mappings.items():
                table, _ = self._load_file(db, run_id, kind)
                resolve_mapping(table, mapping)
                db.execute(
                    "UPDATE import_file SET mapping = ? WHERE run_id = ? AND kind = ?",
                    (json.dumps(mapping), run_id, kind),
                )
            self._reset_comparison(db, run_id)
            return self._advance(db, run_id, "draft")

    def compare_run(self, run_id, revision):
        with self._transaction(write=True) as db:
            self._check_mutation(db, run_id, revision, status="draft")
            inventory, old_mapping = self._load_file(db, run_id, "inventory")
            supplier, new_mapping = self._load_file(db, run_id, "supplier")
            if old_mapping is None or new_mapping is None:
                raise RunError(422, "Confirm both column mappings before comparing.")
            comparison = compare(inventory, old_mapping, supplier, new_mapping)
            items = []
            normalized_rows = []
            sources = []
            for item in comparison.items:
                item_id = uuid4().hex
                items.append((run_id, item_id, item.sku, item.classification))
                for kind, rows in zip(KINDS, (item.inventory, item.supplier)):
                    for row in rows:
                        line = row.source.line_number
                        normalized_rows.append((
                            row.sku, format(row.price, "f") if row.price is not None else None,
                            str(row.stock) if row.stock is not None else None,
                            json.dumps([asdict(issue) for issue in row.issues]),
                            run_id, kind, line,
                        ))
                        sources.append((run_id, item_id, kind, line))
            db.executemany("INSERT INTO comparison_item VALUES (?, ?, ?, ?)", items)
            db.executemany(
                """UPDATE import_row SET sku = ?, price = ?, stock = ?, issues = ?
                   WHERE run_id = ? AND kind = ? AND line_number = ?""",
                normalized_rows,
            )
            db.executemany("INSERT INTO comparison_source VALUES (?, ?, ?, ?)", sources)
            return self._advance(db, run_id, "compared")

    def items(self, run_id, classification, search, page, page_size):
        with self._transaction() as db:
            self._run(db, run_id)
            conditions = ["c.run_id = ?"]
            params = [run_id]
            if classification is not None:
                conditions.append("c.classification = ?")
                params.append(classification)
            if "\x00" in search:
                conditions.append("1 = 0")
            elif search:
                conditions.append(self._sku_search)
                params.append(search)
            where = " AND ".join(conditions)
            total = db.execute(
                f"SELECT COUNT(*) AS total FROM comparison_item c WHERE {where}", params
            ).fetchone()["total"]
            rows = db.execute(
                f"""SELECT c.*, d.decision FROM comparison_item c
                    LEFT JOIN review_decision d ON (d.run_id, d.item_id) = (c.run_id, c.id)
                    WHERE {where} ORDER BY c.sku, c.id LIMIT ? OFFSET ?""",
                (*params, page_size, (page - 1) * page_size),
            ).fetchall()
            return {
                "items": self._items_with_sources(db, run_id, rows),
                "page": page,
                "page_size": page_size,
                "total": total,
            }

    def decide(self, run_id, revision, decisions):
        with self._transaction(write=True) as db:
            self._check_mutation(db, run_id, revision, status="compared")
            item_ids = tuple(decisions)
            classifications = {}
            # Keep each IN clause below SQLite's legacy bind limit.
            valid_ids = [item_id for item_id in item_ids if "\x00" not in item_id]
            for offset in range(0, len(valid_ids), 500):
                batch = valid_ids[offset:offset + 500]
                placeholders = ", ".join("?" for _ in batch)
                rows = db.execute(
                    f"""SELECT id, classification FROM comparison_item
                        WHERE run_id = ? AND id IN ({placeholders})""",
                    (run_id, *batch),
                )
                classifications.update((row["id"], row["classification"]) for row in rows)

            for item_id, decision in decisions.items():
                if item_id not in classifications:
                    raise RunError(404, f"Item {item_id} was not found in this run.")
                if decision == "approve" and classifications[item_id] != Classification.CHANGED:
                    raise RunError(409, "Only valid changed items can be approved.")
            decided_at = now()
            db.executemany(
                """INSERT INTO review_decision VALUES (?, ?, ?, ?)
                   ON CONFLICT (run_id, item_id) DO UPDATE SET
                   decision = excluded.decision, decided_at = excluded.decided_at""",
                ((run_id, item_id, decision, decided_at) for item_id, decision in decisions.items()),
            )
            return self._advance(db, run_id, "compared")

    def finalize(self, run_id, revision):
        with self._transaction(write=True) as db:
            self._check_mutation(db, run_id, revision, status="compared")
            db.execute("UPDATE reconciliation_run SET finalized_at = ? WHERE id = ?", (now(), run_id))
            return self._advance(db, run_id, "finalized")

    def export_snapshot(self, run_id):
        with self._transaction() as db:
            run = self._run(db, run_id)
            if run["status"] != "finalized":
                raise RunError(409, "Finalize the run before downloading its CSVs.")
            table, mapping = self._load_file(db, run_id, "inventory")
            items = db.execute(
                """SELECT c.*, d.decision FROM comparison_item c
                   LEFT JOIN review_decision d ON (d.run_id, d.item_id) = (c.run_id, c.id)
                   WHERE c.run_id = ? ORDER BY c.sku, c.id""",
                (run_id,),
            ).fetchall()
            return table, mapping, self._items_with_sources(db, run_id, items, all_sources=True)

    @staticmethod
    def _save_file(db, run_id, kind, name, table, mapping=None):
        db.execute(
            "INSERT INTO import_file VALUES (?, ?, ?, ?, ?)",
            (run_id, kind, name, json.dumps(table.headers), json.dumps(mapping)),
        )
        db.executemany(
            """INSERT INTO import_row (run_id, kind, line_number, original_values)
               VALUES (?, ?, ?, ?)""",
            ((run_id, kind, row.line_number, json.dumps(row.values)) for row in table.rows),
        )

    @staticmethod
    def _load_file(db, run_id, kind):
        file = db.execute(
            "SELECT * FROM import_file WHERE run_id = ? AND kind = ?", (run_id, kind)
        ).fetchone()
        if file is None:
            raise RunError(409, f"Upload the {kind} CSV first.")
        rows = db.execute(
            """SELECT line_number, original_values FROM import_row
               WHERE run_id = ? AND kind = ? ORDER BY line_number""",
            (run_id, kind),
        )
        table = CsvTable(
            tuple(json.loads(file["headers"])),
            tuple(CsvRow(row["line_number"], tuple(json.loads(row["original_values"]))) for row in rows),
        )
        return table, json.loads(file["mapping"])

    def _run(self, db, run_id, *, lock=False):
        if "\x00" in run_id:
            raise RunError(404, "Run was not found.")
        query = "SELECT * FROM reconciliation_run WHERE id = ?"
        if lock:
            query += self._row_lock
        run = db.execute(query, (run_id,)).fetchone()
        if run is None:
            raise RunError(404, "Run was not found.")
        return run

    def _detail(self, db, run_id, *, previews=False):
        run = dict(self._run(db, run_id))
        files = db.execute(
            """SELECT f.*, (SELECT COUNT(*) FROM import_row r
                            WHERE (r.run_id, r.kind) = (f.run_id, f.kind)) AS row_count
               FROM import_file f WHERE f.run_id = ? ORDER BY f.kind""",
            (run_id,),
        )
        run["files"] = {
            row["kind"]: {
                "display_name": row["display_name"],
                "headers": json.loads(row["headers"]),
                "mapping": json.loads(row["mapping"]),
                "row_count": row["row_count"],
            }
            for row in files
        }
        if previews:
            for kind, file in run["files"].items():
                rows = db.execute(
                    """SELECT line_number, original_values FROM import_row
                       WHERE run_id = ? AND kind = ? ORDER BY line_number LIMIT 5""",
                    (run_id, kind),
                )
                file["preview_rows"] = [
                    {"line_number": row["line_number"], "values": json.loads(row["original_values"])}
                    for row in rows
                ]
                file["suggested_mapping"] = suggest_mapping(CsvTable(tuple(file["headers"]), ()))
        run["counts"] = dict.fromkeys(Classification, 0)
        for row in db.execute(
            """SELECT classification, COUNT(*) AS total FROM comparison_item
               WHERE run_id = ? GROUP BY classification""",
            (run_id,),
        ):
            run["counts"][row["classification"]] = row["total"]
        run["approval_count"] = db.execute(
            "SELECT COUNT(*) AS total FROM review_decision WHERE run_id = ? AND decision = 'approve'",
            (run_id,),
        ).fetchone()["total"]
        return run

    @staticmethod
    def _items_with_sources(db, run_id, items, *, all_sources=False):
        if not items:
            return []
        groups = {item["id"]: {kind: [] for kind in KINDS} for item in items}
        query = """SELECT s.item_id, r.kind, r.line_number, r.price, r.stock, r.issues
                   FROM comparison_source s JOIN import_row r
                     ON (s.run_id, s.kind, s.line_number) = (r.run_id, r.kind, r.line_number)
                   WHERE s.run_id = ?"""
        params = [run_id]
        if not all_sources:
            placeholders = ", ".join("?" for _ in items)
            query += f" AND s.item_id IN ({placeholders})"
            params.extend(groups)
        rows = db.execute(query + " ORDER BY r.line_number", params)
        for row in rows:
            groups[row["item_id"]][row["kind"]].append({
                "line_number": row["line_number"],
                "price": row["price"],
                "stock": int(row["stock"]) if row["stock"] is not None else None,
                "stock_text": row["stock"],
                "issues": json.loads(row["issues"]),
            })
        return [BaseRunStore._serialize_item(item, groups[item["id"]]) for item in items]

    @staticmethod
    def _serialize_item(item, sources):
        return {
            "id": item["id"],
            "sku": item["sku"],
            "classification": item["classification"],
            "decision": item["decision"],
            "selectable": item["classification"] == Classification.CHANGED,
            "sources": sources,
            **{kind: rows[0] if len(rows) == 1 else None for kind, rows in sources.items()},
        }

    def _check_mutation(self, db, run_id, revision, *, status=None):
        run = self._run(db, run_id, lock=True)
        if run["status"] == "finalized":
            raise RunError(409, "Finalized runs are read-only.")
        if revision is not None and revision != run["revision"]:
            raise RunError(409, "Run revision is stale. Reload the run and try again.")
        if status is not None and run["status"] != status:
            raise RunError(409, f"This operation requires a {status} run.")

    @staticmethod
    def _reset_comparison(db, run_id):
        db.execute("DELETE FROM comparison_item WHERE run_id = ?", (run_id,))
        db.execute(
            "UPDATE import_row SET sku = NULL, price = NULL, stock = NULL, issues = NULL WHERE run_id = ?",
            (run_id,),
        )

    def _advance(self, db, run_id, status):
        db.execute(
            "UPDATE reconciliation_run SET status = ?, revision = revision + 1 WHERE id = ?",
            (status, run_id),
        )
        return self._detail(db, run_id)


class RunStore(BaseRunStore):
    """SQLite storage for local development."""

    def __init__(self, path: Path):
        self.path = path

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db:
            db.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))

    def _connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    @contextmanager
    def _transaction(self, *, write=False):
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
