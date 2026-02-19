"""
File logger for offline troubleshooting.
All output is written to keyence_debug.log (next to exe or in project root).
When connected to the device, internet may drop - disconnect and share this log file.
"""

import logging
import sys
from datetime import datetime
from pathlib import Path

from .app_paths import get_app_dir

LOG_FILENAME = "keyence_debug.log"
_log_initialized = False


def _log_path() -> Path:
    """Log file next to exe or in project root."""
    return get_app_dir() / LOG_FILENAME


def init_logging() -> logging.Logger:
    """Initialize file logging. Returns the logger."""
    global _log_initialized
    if _log_initialized:
        return logging.getLogger("keyence")

    log_path = _log_path()
    logger = logging.getLogger("keyence")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    # File handler - always write to file
    fh = logging.FileHandler(log_path, mode="a", encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
    logger.addHandler(fh)

    # Console handler - also print to terminal when possible
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG)
    ch.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(ch)

    _log_initialized = True
    logger.info("=" * 60)
    logger.info(f"Session started at {datetime.now().isoformat()}")
    logger.info(f"Log file: {log_path}")
    logger.info("=" * 60)
    return logger


def get_logger() -> logging.Logger:
    """Get or create the keyence logger."""
    if not _log_initialized:
        return init_logging()
    return logging.getLogger("keyence")


def log_path() -> Path:
    """Return path to the log file."""
    return _log_path()
