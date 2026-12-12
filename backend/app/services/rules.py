"""Loads editable agronomic/config rules from YAML files (spec M13)."""
from functools import lru_cache
from typing import Any

import yaml

from app.config import get_settings


@lru_cache
def load_rules(name: str) -> dict[str, Any]:
    path = get_settings().config_dir / f"{name}.yaml"
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}
