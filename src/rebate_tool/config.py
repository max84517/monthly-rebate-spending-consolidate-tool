"""Persistent user settings (remembered paths and last-used date).

Settings are stored as JSON in the per-user application-data directory so the
tool remembers the source/output paths between runs.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path


def _config_dir() -> Path:
    base = os.getenv("APPDATA") or os.getenv("XDG_CONFIG_HOME") or str(Path.home())
    return Path(base) / "MonthlyRebateTool"


CONFIG_PATH = _config_dir() / "settings.json"


def _default_project_root() -> Path:
    """Folder to anchor the default output path to.

    - Frozen (PyInstaller) exe: the folder containing the .exe, so
      ``sys._MEIPASS`` (a temp extraction dir) is never used.
    - Running from source: the repo root
      (src/rebate_tool/config.py -> src/rebate_tool -> src -> repo root).
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


PROJECT_ROOT = _default_project_root()
DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "output"


@dataclass
class Settings:
    source_root: str = ""
    output_root: str = ""
    year: str = ""
    month: str = ""
    product_mode: str = "KBD"  # "KBD" or "FP/TP"
    # Supplier names the user unchecked last time; anything not in this list
    # (including suppliers seen for the first time) defaults to checked.
    excluded_suppliers: list[str] = field(default_factory=list)

    @classmethod
    def load(cls) -> "Settings":
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            data = {}
        settings = cls(
            source_root=data.get("source_root", ""),
            output_root=data.get("output_root", ""),
            year=data.get("year", ""),
            month=data.get("month", ""),
            product_mode=data.get("product_mode", "KBD"),
            excluded_suppliers=list(data.get("excluded_suppliers", [])),
        )
        if not settings.output_root:
            settings.output_root = str(DEFAULT_OUTPUT_ROOT)
        return settings

    def save(self) -> None:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
