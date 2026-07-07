# Monthly Rebate & Spending Consolidate Tool

A small desktop tool (Tkinter UI) that fetches suppliers' monthly **Rebate &
Spending** reports and consolidates them into a single monthly report.

It replaces the old manual script: paths are chosen in the UI and remembered,
the latest report per supplier is fetched automatically, and the consolidated
output is written into a dated `YYYY_MM` folder.

## Features

- **Remembered paths** — pick the *Source* and *Output* folders once; they are
  saved and restored on the next launch.
- **Fetch data** — scans the source folder for every supplier and picks the
  **latest** report (by file modified time) inside each supplier's
  `Spending and rebate` subfolder. Use the ◀ / ▶ buttons to select a different
  file per supplier.
- **Consolidate** — creates a `YYYY_MM` folder under the output path (e.g.
  `2026_06`) and writes the processed `YYYY_MM.xlsx` inside it.
- **Automatic fiscal year** — the FY sheet (e.g. `FY26`) is derived from the
  selected year/month (HP fiscal year starts in November).

## Expected source layout

```
<source_root>/
├── Acrox/
│   └── Spending and rebate/
│       ├── Rebate and Spending report Acrox_2026 05.xlsx
│       └── Rebate and Spending report Acrox_2026 06.xlsx   <- latest, selected by default
├── Chicony/
│   └── Spending and rebate/
│       └── ...
└── ...
```

The `Spending and rebate` folder name is matched case-insensitively.

## Install

Dependencies are managed with [Poetry](https://python-poetry.org/).

```bash
poetry install
```

This creates a project-local virtualenv (`.venv`) with the dependencies
(`pandas`, `numpy`, `openpyxl`) and the `rebate-tool` command.

## Run

```bash
poetry run rebate-tool
# or:
poetry run python -m rebate_tool
```

## Project layout

```
src/
└── rebate_tool/
    ├── app.py           # Tkinter UI
    ├── source_scan.py   # discover suppliers / latest reports
    ├── processing.py    # data transformation + consolidation (validated logic)
    ├── config.py        # remembered settings (paths, last date)
    └── __main__.py      # python -m rebate_tool
```

## Notes

- Spreadsheets and generated reports are **git-ignored** — no `.xlsx`/`.xls`
  files are committed.
- Settings are stored at `%APPDATA%\MonthlyRebateTool\settings.json`.
