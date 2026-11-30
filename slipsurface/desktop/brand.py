"""SlipSurfaceIQ brand: colours, names and the SVG marks and icons."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QIcon

BRAND_ASSETS = Path(__file__).resolve().parent / "assets" / "brand"
PALETTE = {
    "midnight": "#0B1529",
    "cyan": "#00DDF5",
    "blue": "#238CFF",
    "iris": "#6B4CFF",
    "violet": "#B629F4",
    "mist": "#EFF5FD",
}
BRAND_NAME = "SlipSurfaceIQ"
BRAND_DESCRIPTOR = "PILE FOUNDATION DESIGN"


def symbol_icon() -> QIcon:
    """Editable source SVG; scales sharply in headers and on HiDPI screens."""
    return QIcon(str(BRAND_ASSETS / "symbol.svg"))


def application_icon() -> QIcon:
    """Square logo for operating-system windows and desktop task switching."""
    return QIcon(str(BRAND_ASSETS / "app_icon.svg"))


def pile_icon() -> QIcon:
    """The pile icon of the workspace header."""
    return QIcon(str(BRAND_ASSETS.parent / "icons" / "pile.svg"))
