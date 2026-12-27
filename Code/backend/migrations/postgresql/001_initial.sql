-- Apply in the private application schema using backend.postgres_storage.
-- SKU text is ordered bytewise and is never indexed as an unbounded key.
CREATE TABLE IF NOT EXISTS reconciliation_run (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    currency TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'compared', 'finalized')),
    revision INTEGER NOT NULL DEFAULT 0,
    finalized_at TEXT
);

CREATE TABLE IF NOT EXISTS import_file (
    run_id TEXT NOT NULL REFERENCES reconciliation_run(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('inventory', 'supplier')),
    display_name TEXT NOT NULL,
    headers TEXT NOT NULL,
    mapping TEXT,
    PRIMARY KEY (run_id, kind)
);

CREATE TABLE IF NOT EXISTS import_row (
    run_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    line_number INTEGER NOT NULL,
    original_values TEXT NOT NULL,
    sku TEXT,
    price TEXT,
    stock TEXT,
    issues TEXT,
    PRIMARY KEY (run_id, kind, line_number),
    FOREIGN KEY (run_id, kind) REFERENCES import_file(run_id, kind) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS comparison_item (
    run_id TEXT NOT NULL REFERENCES reconciliation_run(id) ON DELETE CASCADE,
    id TEXT NOT NULL,
    sku TEXT COLLATE "C" NOT NULL,
    classification TEXT NOT NULL,
    PRIMARY KEY (run_id, id)
);

CREATE TABLE IF NOT EXISTS comparison_source (
    run_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    line_number INTEGER NOT NULL,
    PRIMARY KEY (run_id, item_id, kind, line_number),
    UNIQUE (run_id, kind, line_number),
    FOREIGN KEY (run_id, item_id) REFERENCES comparison_item(run_id, id) ON DELETE CASCADE,
    FOREIGN KEY (run_id, kind, line_number)
        REFERENCES import_row(run_id, kind, line_number) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS review_decision (
    run_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('approve', 'skip')),
    decided_at TEXT NOT NULL,
    PRIMARY KEY (run_id, item_id),
    FOREIGN KEY (run_id, item_id) REFERENCES comparison_item(run_id, id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS comparison_item_filter
    ON comparison_item(run_id, classification);
