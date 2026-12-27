# Siazar | User flow and low-fidelity screens

Design draft 0.1 | 27 December 2026

## Main journey

```mermaid
flowchart TD
    A[Start new run or load sample] --> B[Upload inventory and supplier CSV]
    B --> C{Files readable and within limits?}
    C -- No --> B
    C -- Yes --> D[Confirm field mappings]
    D --> E[Validate and compare]
    E --> F[Review changes and exceptions]
    F --> G{Approve valid changes?}
    G -- Adjust --> F
    G -- Finalize --> H[Export inventory and exception report]
    H --> I[Run history]
```

## Screens

### 1. Home and upload

A small sidebar: New run, History. Main panel contains a single clear heading and two file drop areas. The sample-data button lets a reviewer try a run without uploading data. Show file name, size, selected rows and any import error.

```
+---------------------------------------------------------+
| Siazar         New run / History                       |
| Compare supplier inventory                              |
| +-----------------------+  +--------------------------+ |
| | Current inventory CSV |  | Incoming supplier CSV    | |
| | Select file           |  | Select file              | |
| +-----------------------+  +--------------------------+ |
| Try sample data                         Continue >      |
+---------------------------------------------------------+
```

### 2. Mapping

Display a preview of both files and three required dropdowns for each. Suggest matches such as "Product Code" to SKU. Disable Continue until all required fields have distinct mappings. Let the user go back and replace a file.

### 3. Review

The main work surface should look like a modern inventory control panel, not a generic landing page. Use a neutral background, compact hierarchy and one strong accent. At the top show counts for changed, unchanged, exceptions and unmatched products. Below, show the following:

```
+-----------------------------------------------------------+
| Review run  R-001                  2 changes | 4 exceptions|
| Filters: All  Changed  Exceptions  Unchanged               |
| Search by SKU                         Select valid changes |
| ---------------------------------------------------------- |
| Select  SKU     Price old/new     Stock old/new    Status  |
| [ ]     00124   19.99 / 21.49      10 / 8           Changed |
| [ ]     S-003   3.20 / 3.50         20 / 0          Changed |
| [x]     S-006   Blocked: duplicate supplier SKU           |
| ---------------------------------------------------------- |
| 0 approved                                     Finalize > |
+-----------------------------------------------------------+
```

The illustration above uses placeholder values and shows a blocked row as nonselectable in implementation. Start with no approved rows. On selecting a row, update the approval counter. Use text labels and icons as well as color.

### 4. Export and history

State how many changes will be applied before confirmation. After finalization show a summary and two download buttons. History lists run date, file names, result counts and status. A finished run is read-only.

## Important UI states

- Empty, loading, success and error states for both uploads.
- Invalid mapping, duplicate SKU and invalid value explanations.
- Empty comparison and no changes found.
- Disabled selection for blocked records.
- Mobile layout: cards or horizontal table scrolling, keyboard-accessible controls.
- No pretend metrics; use actual sample or uploaded data for every count.

The final UI can improve this wireframe without altering the business rules.
