# Siazar

Siazar helps inventory operators compare a supplier CSV with their current catalog, review proposed price and stock changes, and export an updated inventory and an exceptions report. The planned local application uses React and Vite, FastAPI, a pure Python reconciliation engine, and SQLite run history.

The React workspace connects to FastAPI and local SQLite history. Upload two CSVs or start with the fictional sample data, then map columns, approve changes, and download both reports. See the [project documentation](documentation/README.md) for the agreed MVP and design, and [local development](Code/README.md) for setup and verification.
