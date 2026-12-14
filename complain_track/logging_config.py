"""CONSOLE AND ROTATING FILE LOGGING WITHOUT DOCUMENT TEXT OR API SECRETS."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure_logging(log_dir: Path, level: str) -> None:
    """CONFIGURE CONSOLE OUTPUT AND A SIZE-LIMITED ROTATING LOG FILE."""
    log_dir.mkdir(parents=True, exist_ok=True)
    
    root = logging.getLogger()
    root.setLevel(getattr(logging, level, logging.INFO))
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    
    file_handler = RotatingFileHandler(
        log_dir / "complain_track.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    
    # Replace prior handlers so calling setup twice does not duplicate log lines.
    root.handlers.clear()
    root.addHandler(console)
    root.addHandler(file_handler)
