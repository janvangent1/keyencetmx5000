"""Configuration management for Keyence TMX-5000 application."""

import json
from pathlib import Path
from typing import Any, Dict, Optional

from .app_paths import get_app_dir

DEFAULT_IP = "192.168.0.10"
DEFAULT_PORT = 8600
CONFIG_FILENAME = "config.json"


def _config_path() -> Path:
    """Return path to config file (next to exe or in project root)."""
    return get_app_dir() / CONFIG_FILENAME


def load_config() -> Dict[str, Any]:
    """Load configuration from JSON file. Merges with defaults for missing keys."""
    defaults = get_default_config()
    path = _config_path()
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                defaults.update(loaded)
                return defaults
        except (json.JSONDecodeError, OSError):
            pass
    return defaults


def save_config(config: Dict[str, Any]) -> None:
    """Save configuration to JSON file."""
    path = _config_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
    except OSError:
        pass


def get_default_config() -> Dict[str, Any]:
    """Return default configuration."""
    default_data_dir = str(get_app_dir() / "data")
    return {
        "ip_address": DEFAULT_IP,
        "port": DEFAULT_PORT,
        "last_recipe": 1,
        "last_lot_number": "",
        "window_geometry": "800x600",
        "data_dir": default_data_dir,
    }


def get_ip_address() -> str:
    """Get configured IP address."""
    return load_config().get("ip_address", DEFAULT_IP)


def get_port() -> int:
    """Get configured port."""
    return int(load_config().get("port", DEFAULT_PORT))


def set_ip_address(ip: str) -> None:
    """Save IP address to config."""
    cfg = load_config()
    cfg["ip_address"] = str(ip).strip()
    save_config(cfg)


def set_port(port: int) -> None:
    """Save port to config."""
    cfg = load_config()
    cfg["port"] = int(port)
    save_config(cfg)


def update_config(
    ip_address: Optional[str] = None,
    port: Optional[int] = None,
    last_recipe: Optional[int] = None,
    last_lot_number: Optional[str] = None,
    window_geometry: Optional[str] = None,
    data_dir: Optional[str] = None,
) -> None:
    """Update one or more config values."""
    cfg = load_config()
    if ip_address is not None:
        cfg["ip_address"] = str(ip_address).strip()
    if port is not None:
        cfg["port"] = int(port)
    if last_recipe is not None:
        cfg["last_recipe"] = int(last_recipe)
    if last_lot_number is not None:
        cfg["last_lot_number"] = str(last_lot_number)
    if window_geometry is not None:
        cfg["window_geometry"] = str(window_geometry)
    if data_dir is not None:
        cfg["data_dir"] = str(data_dir).strip()
    save_config(cfg)
