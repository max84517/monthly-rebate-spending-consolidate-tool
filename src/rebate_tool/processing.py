"""Core data-processing logic for rebate & spending reports.

The transformation logic (``clean_data``, ``map_month``, ``map_quarter``,
aggregation) is kept faithful to the original validated script. Only the I/O
plumbing around it has changed so it can be driven from an explicit list of
selected files and write into a ``YYYY_MM`` output folder.
"""

from __future__ import annotations

import os
import tempfile
from os import scandir
from pathlib import Path
from typing import Callable, Iterable

import numpy as np
import pandas as pd

# Type alias for an optional logging/progress callback.
Logger = Callable[[str], None]

# Type alias for an optional warning callback (blocks until user confirms).
Warner = Callable[[str], None]


def fiscal_year_for(year: int, month: int) -> str:
    """Return the HP fiscal-year sheet name (e.g. ``"FY26"``) for a calendar
    year/month.

    HP's fiscal year starts in November: November and December belong to the
    *next* fiscal year, every other month belongs to the fiscal year matching
    its calendar year.
    """
    fy = year + 1 if month in (11, 12) else year
    return f"FY{fy % 100:02d}"


_EXPECTED_VALUE_VARS = [
    "Table Price Nov", "Table Price Dec", "Table Price Jan", "Table Price Feb", "Table Price Mar",
    "Table Price Apr", "Table Price May", "Table Price Jun", "Table Price Jul", "Table Price Aug",
    "Table Price Sep", "Table Price Oct", "Unit Rebate Nov", "Unit Rebate Dec", "Unit Rebate Jan",
    "Unit Rebate Feb", "Unit Rebate Mar", "Unit Rebate Apr", "Unit Rebate May", "Unit Rebate Jun",
    "Unit Rebate Jul", "Unit Rebate Aug", "Unit Rebate Sep", "Unit Rebate Oct", "Nov Q'ty", "Nov Rebate Amount",
    "Dec Q'ty", "Dec Rebate Amount", "Jan Q'ty", "Jan Rebate Amount", "Feb Q'ty", "Feb Rebate Amount",
    "Mar Q'ty", "Mar Rebate Amount", "Apr Q'ty", "Apr Rebate Amount", "May Q'ty", "May Rebate Amount",
    "Jun Q'ty", "Jun Rebate Amount", "Jul Q'ty", "Jul Rebate Amount", "Aug Q'ty", "Aug Rebate Amount",
    "Sep Q'ty", "Sep Rebate Amount", "Oct Q'ty", "Oct Rebate Amount",
]


def clean_data(
    file_path: Path,
    output_dir: Path,
    fyyear: str,
    file_index: int,
    warn: Warner | None = None,
) -> None:
    """Transform a single supplier report and write an intermediate file.

    This body preserves the original, validated transformation exactly.
    """
    # Resolve the actual sheet name, ignoring spaces and case differences
    # e.g. "FY 26" or "fy26" will both match the expected "FY26"
    xl = pd.ExcelFile(file_path)
    normalised = {s.replace(" ", "").upper(): s for s in xl.sheet_names}
    actual_sheet = normalised.get(fyyear.replace(" ", "").upper())
    if actual_sheet is None:
        raise ValueError(
            f"Sheet '{fyyear}' not found. Available sheets: {xl.sheet_names}"
        )

    df = pd.read_excel(file_path, sheet_name=actual_sheet, skiprows=1)

    # Rename the first column to the normalised fyyear name regardless of
    # how it is spelled in the file (e.g. "FY 26" → "FY26").
    df = df.rename(columns={df.columns[0]: fyyear})

    df[fyyear] = df[fyyear].ffill()
    df["SPM (Project Owner)"] = df["SPM (Project Owner)"].ffill()
    df["GTK Suppliers"] = df["GTK Suppliers"].ffill()
    df["Category"] = df["Category"].ffill()
    df["Segment"] = df["Segment"].ffill()
    df["Series"] = df["Series"].ffill()
    df["Size"] = df["Size"].replace("NA/", "none")
    df["Size"] = df["Size"].astype(object).fillna("none")
    df["Color"] = df["Color"].astype(object).fillna("none")
    df["Location"] = df["Location"].replace(r"^\s*$", np.nan, regex=True)
    df["Location"] = df["Location"].astype(object).fillna("none")
    df["Supplier Part#"] = df["Supplier Part#"].astype(object).fillna("none")
    df["Comment"] = df["Comment"].astype("string").fillna("none")
    df["Region"] = df["Region"].replace(r"^\s*$", np.nan, regex=True)
    df["Region"] = df["Region"].fillna("NA ")  # 先以用空格的狀態儲存成字串
    df["HP/ODM Part#"] = df["HP/ODM Part#"].astype(object).fillna("none")
    df = df.dropna(subset=["Platforms"])
    df.insert(0, "ID", range(0, len(df)))

    # ── Detect missing expected columns and warn the user ──────────────────
    missing_cols = [c for c in _EXPECTED_VALUE_VARS if c not in df.columns]
    if missing_cols:
        msg = (
            f"File: {file_path.name}\n"
            f"Missing columns ({len(missing_cols)}):\n"
            + "\n".join(f"  • {c}" for c in missing_cols)
            + "\n\nThese columns will be treated as empty (NaN). Processing will continue."
        )
        if warn:
            warn(msg)
        for c in missing_cols:
            df[c] = np.nan
    # ──────────────────────────────────────────────────────────────────────

    df = df.melt(
        id_vars=["ID", fyyear, "SPM (Project Owner)", "GTK Suppliers", "Category", "Segment", "Series", "Production Year",
                 "Platforms", "Product", "Size", "Color", "Location", "ODM", "Supplier Part#", "Comment", "Region", "HP/ODM Part#"],
        value_vars=_EXPECTED_VALUE_VARS,
    )

    df["Month"] = df["variable"].apply(map_month)

    df["variable"] = df["variable"].replace(regex=r"Table Price.*", value="Table Price")
    df["variable"] = df["variable"].replace(regex=r"Unit Rebate.*", value="Unit Rebate")
    df["variable"] = df["variable"].replace(regex=r".*Q'ty", value="Q'ty")
    df["variable"] = df["variable"].replace(regex=r".*Rebate Amount", value="Rebate Amount")

    df["Duplicated"] = df.duplicated(subset=[fyyear, "SPM (Project Owner)", "GTK Suppliers", "Category", "Segment",
                                             "Series", "Production Year", "Platforms", "Product", "Size", "Color",
                                             "Location", "ODM", "Month", "variable"], keep=False)

    df = df.pivot(index=["ID", fyyear, "SPM (Project Owner)", "GTK Suppliers", "Category", "Segment", "Series",
                         "Production Year", "Platforms", "Product", "Size", "Color", "Location", "ODM",
                         "Month", "Duplicated", "Comment", "Region", "Supplier Part#", "HP/ODM Part#"],
                  columns="variable", values="value")

    df = df.reset_index(allow_duplicates=True)
    df["Q'ty"] = pd.to_numeric(df["Q'ty"], errors="coerce").fillna(0)
    df["Actual Cost"] = df["Table Price"] - df["Unit Rebate"]
    df["Spending Amount"] = df["Table Price"] * df["Q'ty"]
    df["Actual Spending"] = df["Actual Cost"] * df["Q'ty"]

    df["FY"] = df["Month"].apply(lambda x: f"{fyyear} {map_quarter(x)}")
    df["Year"] = df["Month"].apply(lambda x: int(fyyear[-2:]) + 1999 if x in [11, 12] else int(fyyear[-2:]) + 2000)

    df = df.drop(columns=fyyear)
    df = df.rename(columns={"Table Price": "ODM price", "Actual Cost": "HP Cost"})
    df["GTK Type"] = "KEYBOARD/MOUSE"
    df = df.reindex(columns=["GTK Type", "SPM (Project Owner)", "GTK Suppliers", "ODM", "Category", "Segment",
                             "Series", "Production Year", "Platforms", "Product", "Size", "Color", "Supplier Part#",
                             "Location", "ODM price", "Unit Rebate", "HP Cost", "Q'ty", "Rebate Amount", "Spending Amount", "Actual Spending", "FY", "Year",
                             "Month", "Comment", "Duplicated", "Region", "HP/ODM Part#", "Mask"])

    output_file = Path(output_dir) / f"test_{file_index}.xlsx"
    df.to_excel(output_file, index=False)


def map_month(variable):
    month_mapping = {
        "Nov": 11, "Dec": 12, "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10,
    }
    for key in month_mapping:
        if key in variable:
            return month_mapping[key]
    return None


def map_quarter(month):
    if month in [11, 12, 1]:
        return "Q1"
    elif month in [2, 3, 4]:
        return "Q2"
    elif month in [5, 6, 7]:
        return "Q3"
    elif month in [8, 9, 10]:
        return "Q4"
    return None


def aggregate_data(temp_dir: Path, output_file: Path) -> None:
    """Concatenate all intermediate files into the final consolidated report."""
    df_list = []
    with scandir(temp_dir) as entries:
        for entry in entries:
            if entry.name.startswith("test"):
                df_list.append(pd.read_excel(entry))
                os.unlink(entry)

    df_all = pd.concat(df_list)
    df_all["Region"] = df_all["Region"].str.strip()  # 把空格刪除
    df_all.to_excel(output_file, index=False)


def consolidate(
    selected_files: Iterable[tuple[str, Path]],
    output_root: Path,
    year: int,
    month: int,
    log: Logger | None = None,
    warn: Warner | None = None,
) -> Path:
    """Process the selected supplier files and write a consolidated report.

    ``selected_files`` is an iterable of ``(supplier_name, file_path)`` pairs.
    A ``YYYY_MM`` folder is created under ``output_root`` and the consolidated
    ``YYYY_MM.xlsx`` is written inside it. Returns the path to that file.
    """
    def emit(msg: str) -> None:
        if log:
            log(msg)

    files = list(selected_files)
    if not files:
        raise ValueError("No files selected to consolidate.")

    fyyear = fiscal_year_for(year, month)
    folder_name = f"{year:04d}_{month:02d}"
    out_dir = Path(output_root) / folder_name
    out_dir.mkdir(parents=True, exist_ok=True)
    final_path = out_dir / f"{folder_name}.xlsx"

    emit(f"Fiscal year sheet: {fyyear}")
    emit(f"Output folder: {out_dir}")

    processed = 0
    with tempfile.TemporaryDirectory(prefix="rebate_") as tmp:
        tmp_dir = Path(tmp)
        for supplier, path in files:
            try:
                emit(f"Processing {supplier}: {path.name} ...")
                clean_data(path, tmp_dir, fyyear, processed, warn=warn)
                processed += 1
            except Exception as exc:  # noqa: BLE001 - surface per-file errors in the UI
                emit(f"  ! Failed on {supplier} ({path.name}): {exc}")
                if warn:
                    warn(
                        f"Supplier: {supplier}\n"
                        f"File: {path.name}\n\n"
                        f"Processing failed:\n  {exc}\n\n"
                        f"This supplier will be skipped."
                    )

        if processed == 0:
            raise RuntimeError("No files were processed successfully.")

        emit(f"Aggregating {processed} file(s) ...")
        aggregate_data(tmp_dir, final_path)

    emit(f"Done. Wrote {final_path}")
    return final_path
