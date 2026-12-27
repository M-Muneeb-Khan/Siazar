# Siazar | Project documentation

Siazar is a small inventory reconciliation tool for businesses receiving supplier CSV files. It is designed to compare incoming price and stock changes with an existing catalog and let the operator review them before export.

Status: MVP scope agreed on 27 December 2026. Design documents are proposals for implementation, not completed features or test results.

## Documents

1. [Requirements specification](01-SRS.md)
2. [User flow and wireframes](02-User-Flow.md)
3. [Database design and ERD](03-Database-Design.md)
4. [Architecture and API contract](04-Architecture-and-API.md)
5. [Test plan and fixture](05-Test-Plan.md)
6. [Development plan](06-Development-Plan.md)

Work on the implementation in a separate `Code/` folder. Keep the documentation and implementation under one Git repository when ready, so requirements and code can be reviewed together.

Siazar is the project name agreed on 27 December 2026. The preliminary name search did not identify an exact inventory software match; this is not trademark clearance.

[Optional PostgreSQL storage and migration guide](07-PostgreSQL-Migration.md)
