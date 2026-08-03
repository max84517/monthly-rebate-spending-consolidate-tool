"""Discover supplier reports under the source root.

Expected layout::

    <source_root>/
        <Supplier>/                     e.g. Acrox, Chicony, ...
            Spending and rebate/        (name matched case-insensitively)
                *.xlsx                  many monthly reports
                Spending and rebate_Clickpad/   (FP/TP mode, optional)
                    *.xlsx

For each supplier the tool collects the Excel files in the appropriate
subfolder sorted newest-first (by modified time), so the latest report is
selected by default.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# Folder inside each supplier directory that holds the reports.
SPENDING_FOLDER_NAME = "spending and rebate"

# Optional subfolder inside the spending folder used in FP/TP mode.
CLICKPAD_SUBFOLDER_NAME = "spending and rebate_clickpad"


def _is_excel(p: Path) -> bool:
    return (
        p.is_file()
        and p.suffix.lower() in {".xlsx", ".xlsm"}
        and not p.name.startswith("~$")  # skip Excel lock/temp files
    )


def _find_spending_folder(supplier_dir: Path) -> Path | None:
    for child in supplier_dir.iterdir():
        if child.is_dir() and child.name.strip().lower() == SPENDING_FOLDER_NAME:
            return child
    return None


def _find_clickpad_folder(spending_folder: Path) -> Path | None:
    """Return the Clickpad subfolder inside *spending_folder*, or None."""
    for child in spending_folder.iterdir():
        if child.is_dir() and child.name.strip().lower() == CLICKPAD_SUBFOLDER_NAME:
            return child
    return None


@dataclass
class SupplierReports:
    """The reports found for one supplier, with a selectable current file."""

    supplier: str
    folder: Path
    files: list[Path] = field(default_factory=list)  # newest first
    index: int = 0

    @property
    def current(self) -> Path | None:
        if not self.files:
            return None
        return self.files[self.index]

    @property
    def count(self) -> int:
        return len(self.files)

    def prev(self) -> None:
        """Move toward newer files."""
        if self.files:
            self.index = (self.index - 1) % len(self.files)

    def next(self) -> None:
        """Move toward older files."""
        if self.files:
            self.index = (self.index + 1) % len(self.files)


def scan_suppliers(source_root: str | Path, mode: str = "KBD") -> list[SupplierReports]:
    """Return one :class:`SupplierReports` per supplier folder under the root.

    In ``"FP/TP"`` mode the Clickpad subfolder inside each supplier's
    *Spending and rebate* folder is preferred; if it does not exist the
    regular *Spending and rebate* folder is used as a fallback.
    """
    root = Path(source_root)
    if not root.is_dir():
        raise NotADirectoryError(f"Source path is not a folder: {root}")

    results: list[SupplierReports] = []
    for supplier_dir in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not supplier_dir.is_dir():
            continue
        spending = _find_spending_folder(supplier_dir)
        if spending is None:
            continue

        if mode == "FP/TP":
            clickpad = _find_clickpad_folder(spending)
            scan_folder = clickpad if clickpad is not None else spending
        else:
            scan_folder = spending

        files = [p for p in scan_folder.iterdir() if _is_excel(p)]
        files.sort(key=lambda p: p.stat().st_mtime, reverse=True)  # newest first
        if files:
            results.append(SupplierReports(supplier=supplier_dir.name, folder=scan_folder, files=files))
    return results
