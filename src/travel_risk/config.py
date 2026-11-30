"""Load project configuration and resolve paths."""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config" / "config.yaml"


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Return the parsed config.yaml as a dict."""
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def resolve(path_key: str, cfg: dict | None = None) -> Path:
    """Resolve a configured relative path (e.g. 'raw') to an absolute Path under ROOT."""
    cfg = cfg or load_config()
    return ROOT / cfg["paths"][path_key]
