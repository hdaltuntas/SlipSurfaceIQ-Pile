"""Nordic Dark: one native, accessible PySide6 design system.

One dark theme for the whole window; the report and its figures use their own
paper palette. Widgets are styled through their object names (``app…``).
"""
from __future__ import annotations

THEME_NAME = "Nordic Dark"

# Semantic UI tokens
COLORS = {
    "canvas": "#2B303B",
    "sidebar": "#303744",
    "surface": "#363E4D",
    "raised": "#414B5D",
    "input": "#262D39",
    "text": "#EDF1F7",
    "secondary": "#C2CCD9",
    "muted": "#B5C1CE",
    "border": "#586676",
    "accent": "#8FC9C3",
    "accent_hover": "#A9DEDA",
    "accent_text": "#17292E",
    "selected": "#385960",
    "ok": "#A3BE8C",
    "warning": "#EBCB8B",
    "error": "#E6949D",
}

# Stable, Qt-compatible QSS only.
NORDIC_DARK = """
QWidget {
    background: #2B303B;
    color: #EDF1F7;
    font-family: "Segoe UI";
    font-size: 12px;
}
QMainWindow, QSplitter, QScrollArea, QStackedWidget, QTabWidget::pane {
    background: #2B303B;
}
QMenuBar { background: #303744; color: #EDF1F7; padding: 2px 5px; }
QMenuBar::item { padding: 5px 11px; }
QMenuBar::item:selected, QMenuBar::item:pressed {
    background: #414B5D; color: #EDF1F7;
    border-radius: 5px;
}
QMenu { background: #363E4D; color: #EDF1F7; border: 1px solid #586676; }
QMenu::item { padding: 7px 22px 7px 16px; }
QMenu::item:selected { color: #EDF1F7; background: #385960; }
QMenu::separator { height: 1px; background: #586676; margin: 4px 8px; }
QStatusBar { background: #303744; color: #C2CCD9; border-top: 1px solid #586676; }
QToolTip { color: #EDF1F7; background: #414B5D; border: 1px solid #586676; padding: 5px; }
QPushButton {
    color: #EDF1F7; background: #414B5D;
    border: 1px solid #586676; border-radius: 8px;
    min-height: 25px; padding: 6px 12px;
}
QPushButton:hover { background: #506074; border-color: #8FC9C3; }
QPushButton:pressed { background: #385960; }
QPushButton:focus { border: 2px solid #8FC9C3; }
QPushButton:disabled { color: #9FAEBF; background: #353D4B; border-color: #485464; }
QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox, QTextEdit, QPlainTextEdit {
    color: #EDF1F7; background: #262D39;
    border: 1px solid #586676; border-radius: 7px;
    selection-background-color: #385960; selection-color: #FFFFFF;
    padding: 5px 8px; min-height: 24px;
}
QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus { border: 1px solid #8FC9C3; }
QComboBox QAbstractItemView {
    color: #EDF1F7; background: #303744;
    selection-background-color: #385960; selection-color: #FFFFFF;
    border: 1px solid #586676; outline: none;
}
QComboBox::drop-down { background: #363E4D; border: 0px; border-radius: 5px; width: 22px; }
QListWidget {
    color: #EDF1F7; background: #303744;
    border: 1px solid #465463; border-radius: 9px;
    outline: none;
}
QListWidget::item { padding: 10px 11px; border-radius: 5px; }
QListWidget::item:hover:!selected { background: #414B5D; }
QListWidget::item:selected { color: #EDF1F7; background: #385960; border-left: 3px solid #8FC9C3; }
QTabWidget::pane { border: 1px solid #586676; border-radius: 8px; background: #303744; }
QTabBar::tab {
    color: #C2CCD9; background: #303744;
    padding: 9px 14px; border: 1px solid #495769;
    border-bottom: 0px; border-top-left-radius: 7px; border-top-right-radius: 7px;
    margin-right: 3px;
}
QTabBar::tab:hover:!selected { color: #EDF1F7; background: #414B5D; }
QTabBar::tab:selected { color: #D9FAF5; background: #385960; border-color: #8FC9C3; }
QGroupBox {
    color: #EDF1F7; font-weight: 600; background: #363E4D;
    border: 1px solid #586676; border-radius: 9px;
    margin-top: 17px; padding: 12px 10px 8px 10px;
}
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0px 7px; }
QTableWidget, QTableView {
    color: #EDF1F7; background: #303744;
    alternate-background-color: #363E4D;
    selection-background-color: #385960; selection-color: #FFFFFF;
    gridline-color: #4B5969; border: 1px solid #586676;
    border-radius: 7px;
}
QHeaderView::section {
    background: #414B5D; color: #EDF1F7;
    border: 0px; border-right: 1px solid #586676;
    border-bottom: 1px solid #586676; padding: 7px 9px;
}
QTableCornerButton::section { background: #414B5D; border: 1px solid #586676; }
QScrollBar:vertical { background: #2B303B; width: 12px; margin: 0px; }
QScrollBar::handle:vertical { background: #586676; border-radius: 5px; min-height: 28px; }
QScrollBar:horizontal { background: #2B303B; height: 12px; margin: 0px; }
QScrollBar::handle:horizontal { background: #586676; border-radius: 5px; min-width: 28px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0px; width: 0px; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QCheckBox { color: #EDF1F7; spacing: 8px; }
QCheckBox::indicator { width: 15px; height: 15px; }
QCheckBox::indicator:checked { background: #8FC9C3; border: 1px solid #8FC9C3; border-radius: 3px; }
QCheckBox::indicator:unchecked { background: #262D39; border: 1px solid #8D9BA9; border-radius: 3px; }
QProgressBar {
    color: #EDF1F7; background: #262D39; border: 1px solid #586676; border-radius: 5px;
}
QProgressBar::chunk { background: #8FC9C3; border-radius: 4px; }
QLabel#appToolbarMark, QLabel#appToolbarBrand, QLabel#appResultsHeading {
    background: transparent; border: none;
}
QFrame#appWorkspaceToolbar {
    background: #303744; border: 1px solid #586676; border-radius: 11px;
}
QFrame#appWorkspaceToolbar QPushButton { min-height: 27px; }
QLabel#appToolbarBrand { color: #EDF1F7; font-size: 15px; font-weight: 800; }
QPushButton#appLanguageSwitch {
    color: #EDF1F7; background: #363E4D; border: 1px solid #586676;
}
QPushButton#appLanguageSwitch:hover {
    background: #385960; border-color: #8FC9C3;
}
QPushButton#appDocumentAction { padding: 6px 13px; }
QFrame#appHeader {
    background: #363E4D; border: 1px solid #586676;
    border-left: 4px solid #8FC9C3; border-radius: 11px;
}
QFrame#appHeader QLabel { background: transparent; border: none; }
QLabel#appHeaderOverline { color: #8FC9C3; font-size: 10px; font-weight: 700; }
QLabel#appHeaderTitle { color: #EDF1F7; font-size: 21px; font-weight: 750; }
QLabel#appHeaderSubtitle { color: #C2CCD9; font-size: 12px; }
QLabel#appHeaderIcon {
    background: #414B5D; border: 1px solid #586676; border-radius: 9px;
}
QPushButton#appAnalyzeAction {
    background: #8FC9C3; color: #17292E; border: 1px solid #8FC9C3;
    font-weight: 750; padding: 8px 17px;
}
QPushButton#appAnalyzeAction:hover { background: #A9DEDA; }
QPushButton#appSpecialAction { color: #D9FAF5; background: #385960; border: 1px solid #649E9B; }
QLabel#appSectionHint {
    color: #C2CCD9; background: #363E4D;
    border: 1px solid #586676; border-radius: 7px; padding: 8px 11px;
}
QSplitter#appEditorSplitter::handle:horizontal { background: #586676; width: 8px; }
QSplitter#appEditorSplitter::handle:horizontal:hover { background: #8FC9C3; }
QTableWidget#appInputTable {
    background: #303744; alternate-background-color: #363E4D;
    selection-background-color: #385960; gridline-color: #586676;
}
QLabel#appResultsHeading { color: #EDF1F7; font-size: 17px; font-weight: 750; }
QLabel#appResultsHeadline { color: #C2CCD9; }
QFrame#appResultCard {
    background: #363E4D; border: 1px solid #586676; border-radius: 9px;
}
QFrame#appResultCard[checkState="ok"] { border-left: 4px solid #A3BE8C; }
QFrame#appResultCard[checkState="bad"] { border-left: 4px solid #E6949D; }
QFrame#appResultCard[checkState="warn"] { border-left: 4px solid #EBCB8B; }
QLabel#appMetricTitle { color: #C2CCD9; font-size: 11px; }
QLabel#appMetricValue { color: #EDF1F7; font-size: 20px; font-weight: 750; }
QLabel#appMetricDetail { color: #B5C1CE; }
QLabel#appResultWarnings {
    background: #594A44; border: 1px solid #EBCB8B;
    color: #F6DFB3; border-radius: 7px; padding: 9px;
}
QFrame#appResultTablePanel {
    background: #363E4D; border: 1px solid #586676; border-radius: 8px;
}
QLabel#appResultTableTitle { color: #C2CCD9; font-weight: 650; }

/* Data-first editing and display. The plot PNG is painted without recoloring
   its scientific legends; the dark panel is not an image filter. */
QWidget#appPlotPanel, QScrollArea#appPlotScroll {
    background: #303744;
}
QLabel#appPlotCanvas {
    background: #262D39; color: #C2CCD9;
    border: 1px solid #586676; border-radius: 8px;
    padding: 8px;
}
QTextEdit#appResultDetails {
    background: #262D39; color: #EDF1F7;
    border: 1px solid #586676; padding: 12px;
    selection-background-color: #385960;
}
QScrollArea#appResultsScroll { background: #2B303B; }
QWidget#appResultsOverview { background: #2B303B; }
QTableWidget#appResultTable {
    background: #303744; alternate-background-color: #363E4D;
    gridline-color: #586676;
}
QPushButton#appAddRow, QPushButton#appDuplicateRow {
    background: #414B5D; color: #EDF1F7;
}
QPushButton#appRemoveRow {
    background: #493C43; border: 1px solid #996977; color: #F5DDE1;
}
QPushButton#appRemoveRow:hover { background: #594650; }
QLabel#appFieldUnit { color: #C2CCD9; background: transparent; }
QLabel#appGroupNote { color: #AEB9C8; background: transparent; padding: 2px 0 6px 0; }

/* About dialog shares one dark surface; licenses and links stay readable. */
QDialog#appAboutDialog { background: #2B303B; }
QFrame#appAboutHero {
    background: #303744; border: 1px solid #586676; border-radius: 12px;
}
QFrame#appAboutHero QLabel { background: transparent; border: none; }
QLabel#appAboutTitle { color: #EDF1F7; font-size: 21px; font-weight: 750; }
QLabel#appAboutDescriptor { color: #C2CCD9; }
QLabel#appAboutEdition { color: #8FC9C3; }
"""

def stylesheet() -> str:
    """The application's one theme, Nordic Dark."""
    return NORDIC_DARK
