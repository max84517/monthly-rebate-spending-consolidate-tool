"""Persistent user settings (remembered paths and last-used date).

Settings are stored as JSON in the per-user application-data directory so the
tool remembers the source/output paths between runs.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


def _config_dir() -> Path:
    base = os.getenv("APPDATA") or os.getenv("XDG_CONFIG_HOME") or str(Path.home())
    return Path(base) / "MonthlyRebateTool"


CONFIG_PATH = _config_dir() / "settings.json"


@dataclass
class Settings:
    source_root: str = ""
    output_root: str = ""
    year: str = ""
    month: str = ""

    @classmethod
    def load(cls) -> "Settings":
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return cls()
        known = {f: data.get(f, "") for f in cls.__dataclass_fields__}
        return cls(**known)

    def save(self) -> None:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
