"""Rutas de datos del usuario (compatibles con versiones anteriores: ~/.echoz)."""

import os
from pathlib import Path


def data_dir() -> Path:
    override = os.environ.get("ECHOZ_DATA_DIR")
    base = Path(override) if override else Path.home() / ".echoz"
    base.mkdir(parents=True, exist_ok=True)
    return base


def settings_file() -> Path:
    return data_dir() / "settings.json"


def legacy_config_file() -> Path:
    """config.json de Echoz v7 y anteriores (solo se lee, nunca se modifica)."""
    return data_dir() / "config.json"


def custom_icons_dir() -> Path:
    d = data_dir() / "icons" / "custom"
    d.mkdir(parents=True, exist_ok=True)
    return d


def legacy_icons_dir() -> Path:
    """Iconos descargados por v7 (se usan solo como respaldo)."""
    return data_dir() / "icons"


def log_file() -> Path:
    return data_dir() / "echoz.log"
