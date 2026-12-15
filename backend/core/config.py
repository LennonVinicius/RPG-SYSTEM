from dataclasses import dataclass
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    database: Path

    @classmethod
    def from_env(cls):
        path = Path(os.environ.get("BEBOX_DATABASE", str(ROOT / "data" / "bebox.sqlite3")))
        return cls(path.expanduser().resolve())
