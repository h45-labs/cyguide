"""Ordered Textual CSS stylesheet manifest for CyGuide."""

from pathlib import Path
from typing import List, Tuple

STYLES_DIR: Path = Path(__file__).resolve().parent

STYLESHEET_NAMES: Tuple[str, ...] = (
    "base.tcss",
    "learning.tcss",
    "power.tcss",
    "modals.tcss",
    "catalogue.tcss",
    "command_palette.tcss",
    "config.tcss",
    "toasts_checkpoints.tcss",
    "home.tcss",
)

STYLESHEET_PATHS: List[Path] = [STYLES_DIR / name for name in STYLESHEET_NAMES]
