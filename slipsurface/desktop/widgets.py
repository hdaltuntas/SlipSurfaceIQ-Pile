"""Qt components of the pile workspace: its header and the tab captions."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from slipsurface.desktop.brand import pile_icon, symbol_icon

#: The workspace header: (overline, title, subtitle) per language
HEADER = {
    "tr": ("TEMEL VE ZEMİN", "Kazık",
           "Eksenel taşıma gücü, grup etkisi, oturma, kaya soketi, sondaj zarfı, "
           "optimizasyon ve SPT."),
    "en": ("FOUNDATIONS", "Pile",
           "Axial capacity, group action, settlement, rock socket, borehole envelope, "
           "optimisation and SPT."),
}

#: The input tab that opens first, and what the hint line says about the inputs
FIRST_TAB = "pile"
HINT = {
    "tr": "Kazık geometrisi, zemin direnci ve varsa kaya soketini birlikte tanımlayın.",
    "en": "Define pile geometry, shaft resistance and any rock socket.",
}


def workspace_title(language: str) -> str:
    """The name of the workspace, as the header and the status bar show it."""
    return HEADER.get(language, HEADER["en"])[1]


class WorkspaceHeader(QFrame):
    """Icon, title, subtitle and the analysis actions of the workspace."""

    def __init__(self, language: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("appHeader")
        overline, title, subtitle = HEADER.get(language, HEADER["en"])
        outer = QHBoxLayout(self)
        outer.setContentsMargins(18, 13, 18, 13)
        outer.setSpacing(15)

        self.icon_label = QLabel()
        self.icon_label.setObjectName("appHeaderIcon")
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setFixedSize(64, 64)
        self.icon_label.setPixmap(pile_icon().pixmap(48, 48))
        outer.addWidget(self.icon_label)

        title_stack = QVBoxLayout()
        title_stack.setSpacing(3)
        self.group_label = QLabel(overline)
        self.group_label.setObjectName("appHeaderOverline")
        title_stack.addWidget(self.group_label)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("appHeaderTitle")
        title_stack.addWidget(self.title_label)
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setObjectName("appHeaderSubtitle")
        self.subtitle_label.setWordWrap(True)
        title_stack.addWidget(self.subtitle_label)
        outer.addLayout(title_stack, 1)

        self.brand_mark = QLabel()
        self.brand_mark.setObjectName("appHeaderBrand")
        self.brand_mark.setFixedSize(24, 32)
        self.brand_mark.setAlignment(Qt.AlignCenter)
        self.brand_mark.setPixmap(symbol_icon().pixmap(24, 32))
        self.brand_mark.setToolTip("SlipSurfaceIQ")
        outer.addWidget(self.brand_mark)

        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        outer.addLayout(self.actions)

    def add_action(self, widget: QWidget):
        self.actions.addWidget(widget)


TAB_LABELS_TR = {
    "project": "Proje", "pile": "Kazık", "options": "Analiz Ayarları",
    "socket": "Kaya Soketi", "soil": "Zemin Tabakaları",
    "boreholes": "Sondajlar", "optimizer": "Optimizasyon", "spt": "SPT",
}
TAB_LABELS_EN = {"optimizer": "Optimisation", "soil": "Soil Layers", "spt": "SPT"}


def section_title(section: str, language: str) -> str:
    """Localized tab captions; input keys and computations are unchanged."""
    if language == "tr":
        return TAB_LABELS_TR.get(section, section.replace("_", " ").title())
    return TAB_LABELS_EN.get(section, section.replace("_", " ").title())
