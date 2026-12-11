"""Logging setup from configs/logging.yaml (falls back to a simple format)."""

from __future__ import annotations

import logging
import logging.config
import os

import yaml

from surveillance.config import resolve_path


def setup_logging() -> None:
    path = resolve_path("configs/logging.yaml")
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    if path.exists() and path.stat().st_size > 0:
        with open(path, encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        cfg.setdefault("root", {})["level"] = level
        logging.config.dictConfig(cfg)
    else:
        logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    for noisy in ("cmdstanpy", "prophet", "httpx"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
