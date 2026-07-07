"""Discover supplier reports under the source root.

Expected layout::

    <source_root>/
        <Supplier>/                     e.g. Acrox, Chicony, ...
            Spending and rebate/        (name matched case-insensitively)
                *.xlsx                  many monthly reports

For each supplier the tool collects the Excel files in that subfolder sorted
newest-first (by modified time), so the latest report is selected by default.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# Folder inside each supplier directory that holds the reports.
SPENDING_FOLDER_NAME = "spending and rebate"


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


def scan_suppliers(source_root: str | Path) -> list[SupplierReports]:
    """Return one :class:`SupplierReports` per supplier folder under the root."""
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
        files = [p for p in spending.iterdir() if _is_excel(p)]
        files.sort(key=lambda p: p.stat().st_mtime, reverse=True)  # newest first
        if files:
            results.append(SupplierReports(supplier=supplier_dir.name, folder=spending, files=files))
    return results
