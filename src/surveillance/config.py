"""Load configs/settings.yaml and .env once, and expose them as a dict."""

from __future__ import annotations

import os
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SETTINGS_PATH = PROJECT_ROOT / "configs" / "settings.yaml"


@lru_cache(maxsize=1)
def _load(path: str) -> dict[str, Any]:
    load_dotenv(PROJECT_ROOT / ".env")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_settings(path: str | Path | None = None) -> dict[str, Any]:
    """Return a copy of the settings (safe to modify in tests)."""
    settings_path = os.getenv("SURVEILLANCE_SETTINGS", path or DEFAULT_SETTINGS_PATH)
    settings = deepcopy(_load(str(settings_path)))

    db_url = os.getenv("DATABASE_URL")
    if db_url:
        settings.setdefault("database", {})["url"] = db_url
    return settings


def resolve_path(relative: str | Path) -> Path:
    """Paths in settings.yaml are relative to the project root."""
    p = Path(relative)
    return p if p.is_absolute() else PROJECT_ROOT / p
