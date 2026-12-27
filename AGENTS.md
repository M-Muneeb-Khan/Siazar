# Siazar project guidance

- Read documentation/README.md and the six numbered design documents before implementation. They are the agreed MVP scope and proposed design.
- Keep application code, tests and fictional fixtures under Code/. Use one Git repository at the project root.
- Follow the development plan in order: baseline, reconciliation engine, API and persistence, UI, validation, portfolio delivery. Work on one stage at a time and review the result with Muneeb.
- Keep local development lightweight. Use project-local dependencies, no paid services, no unrelated project changes.
- Preserve SKU strings, use Decimal prices and integer stock, and test edge cases before building the API. Never invent test results. Update documentation when decisions change.
