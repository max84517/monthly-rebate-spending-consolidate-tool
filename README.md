# Monthly Rebate & Spending Consolidate Tool

A small desktop tool (Tkinter UI) that fetches suppliers' monthly **Rebate &
Spending** reports and consolidates them into a single monthly report.

It replaces the old manual script: paths are chosen in the UI and remembered,
the latest report per supplier is fetched automatically, and the consolidated
output is written into a dated `YYYY_MM` folder — no more digging through
folders or renaming files by hand.

## Features

- **Remembered paths** — pick the *Source* and *Output* folders once; they
  are saved and restored on the next launch (see [Settings](#settings)
  below).
- **Fetch data** — scans the source folder for every supplier and picks the
  **latest** report (by file modified time) inside each supplier's
  `Spending and rebate` subfolder. Use the ◀ / ▶ buttons to switch to a
  different file per supplier if the latest one isn't the right one.
- **Per-supplier checkboxes** — untick any supplier you don't want in this
  run's consolidated report. Your unticked suppliers are remembered and
  restored (still unticked) the next time you fetch data; any new supplier
  folder defaults to ticked. `Select all` / `Select none` toggle everything
  at once.
- **Consolidate** — creates a `YYYY_MM` folder under the output path (e.g.
  `2026_06`) and writes the processed `YYYY_MM.xlsx` inside it.
- **Automatic fiscal year** — the FY sheet (e.g. `FY26`) is derived from the
  selected year/month (HP's fiscal year starts in November, so Nov/Dec roll
  into the next FY).
- **Live log** — every step (files found, files processed, errors per
  supplier) is shown in the log panel while consolidating.

## Quick start

**No Python?** Download `RebateConsolidateTool.exe` from the
[Releases page](https://github.com/max84517/monthly-rebate-spending-consolidate-tool/releases)
and double-click it — no install required.

**From source:**

```bash
poetry install
poetry run rebate-tool
```

Then in the UI:

1. **Source** → `Browse…` and select the folder that contains your supplier
   folders (see [layout](#expected-source-layout) below).
2. **Output** → defaults to the `output/` folder inside this project; change
   it if you want reports written elsewhere.
3. Pick **Year** / **Month** — the fiscal year updates automatically.
4. Click **Fetch data** — each supplier's latest report is listed; adjust
   with ◀ / ▶ if needed, and untick any supplier to exclude it.
5. Click **Consolidate** — the result lands in
   `<output>/<YYYY_MM>/<YYYY_MM>.xlsx`.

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
Non-Excel files, temp/lock files (`~$...`), and suppliers without that
subfolder are ignored.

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
packaging/
└── entry_point.py       # PyInstaller build entry point
output/                  # default consolidate destination (git-ignored)
```

## Settings

User settings (source/output paths, last-used year & month, excluded
suppliers) are stored at `%APPDATA%\MonthlyRebateTool\settings.json` and
reloaded on every launch — this works identically whether you run from
source or from the packaged `.exe`.

The **output** path defaults to an `output/` folder next to wherever the
app runs from (the repo root when run from source, or the folder
containing `RebateConsolidateTool.exe` when packaged) until you pick a
different one via `Browse…` — after that, your choice is remembered.

## Building the .exe

The packaged executable is built with [PyInstaller](https://pyinstaller.org/):

```bash
poetry install
poetry run pyinstaller --name RebateConsolidateTool --onefile --windowed \
  --paths src --distpath dist --workpath build/pyinstaller --specpath build \
  packaging/entry_point.py
```

The result is `dist/RebateConsolidateTool.exe`. `packaging/entry_point.py` is
a small standalone launcher (absolute import instead of package-relative)
because PyInstaller can't run a package's `__main__.py` directly.

## Notes

- Spreadsheets and generated reports are **git-ignored** — no `.xlsx`/`.xls`
  files (source data or generated output) are committed to this repo.
- The core transformation logic in `processing.py` is unchanged from the
  original, validated script — only the file-selection and I/O around it
  were rebuilt for the UI.
