"""The desktop window of SlipSurfaceIQ Pile.

One window: the input tabs on the left, the summary, details and figures on
the right, the analyses run on a worker thread through `slipsurface.pile.session`.
"""
from __future__ import annotations

import argparse
import copy
import json
import logging
import os
import sys

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from slipsurface import APP_NAME, __version__
from slipsurface.desktop.about import AboutDialog
from slipsurface.desktop.brand import application_icon, symbol_icon
from slipsurface.desktop.results import ResultsPanel
from slipsurface.desktop.splash import BrandSplash
from slipsurface.desktop.theme import stylesheet
from slipsurface.desktop.widgets import (
    FIRST_TAB,
    HINT,
    WorkspaceHeader,
    section_title,
    workspace_title,
)
from slipsurface.pile.session import Session as PileSession

LOG = logging.getLogger(__name__)


def _say(language: str, en: str, tr: str) -> str:
    """One user-facing string in the interface language."""
    return tr if language == "tr" else en


def _number(text: str) -> float:
    """Parse a number typed into a table cell, tolerating a decimal comma.

    A lone ',' is a decimal comma ('1,5' becomes 1.5). When both separators
    appear, the rightmost one is taken as the decimal and the other as a
    thousands separator, so '1.234,5' and '1,234.5' both mean 1234.5.
    """
    cleaned = text.strip().replace("\u00a0", "")
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    else:
        cleaned = cleaned.replace(",", ".")
    return float(cleaned)


def _conditions_match(record: dict, values: dict) -> bool:
    """Whether a field or group is shown: every ``when`` condition holds."""
    return all(values.get(condition["key"]) in condition["in"]
               for condition in record.get("when") or [])


def _details(result: dict) -> str:
    """The details tab: the headline, then the full text of the result."""
    return "\n\n".join(part for part in (result.get("headline"), result.get("text")) if part)


def _table_key(schema_name: str) -> str:
    """Map schema tab names to the project-data keys."""
    if schema_name == "soil":
        return "soil_profile"
    return schema_name


class TaskSignals(QObject):
    finished = Signal(object, object)


class AnalysisTask(QRunnable):
    def __init__(self, operation):
        super().__init__()
        self.operation = operation
        self.signals = TaskSignals()

    def run(self):
        try:
            self.signals.finished.emit(self.operation(), None)
        except Exception as error:
            LOG.exception("Analysis failed")
            self.signals.finished.emit(None, str(error))


class DataTable(QWidget):
    """Native soil/test/anchor/reinforcement input grid with typed editors.

    Choice columns store the engine's internal values, not translated labels.
    Duplicate/insert/delete operations retain the original project schema.
    """

    def __init__(self, specification: dict, rows: list, parent=None, language="tr"):
        super().__init__(parent)
        self.columns = specification.get("columns", [])
        self.language = language
        self.table = QTableWidget(self)
        self.table.setObjectName("appInputTable")
        self.table.setColumnCount(len(self.columns))
        self.table.setHorizontalHeaderLabels([
            str(c.get("label", c.get("key", ""))) for c in self.columns
        ])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(False)
        header.setDefaultSectionSize(118)
        header.setMinimumSectionSize(70)
        for position, column in enumerate(self.columns):
            label = str(column.get("label", column.get("key", "")))
            # Keep full engineering column titles legible without forcing the
            # entire editor pane wider than the splitter; allow horizontal scroll.
            width = max(90, min(235, len(label) * 7 + 34))
            if column.get("kind") == "select":
                width = max(155, width)
            header.resizeSection(position, width)
            item = self.table.horizontalHeaderItem(position)
            if item is not None:
                item.setToolTip(label)
        self.table.verticalHeader().setVisible(True)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setHorizontalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)
        self.table.setMinimumHeight(245)

        add = QPushButton("+ Satır" if language == "tr" else "+ Row")
        add.setObjectName("appAddRow")
        duplicate = QPushButton("Çoğalt" if language == "tr" else "Duplicate")
        duplicate.setObjectName("appDuplicateRow")
        remove = QPushButton("Sil" if language == "tr" else "Remove")
        remove.setObjectName("appRemoveRow")
        add.clicked.connect(self.add_row)
        duplicate.clicked.connect(self.duplicate_selected)
        remove.clicked.connect(self.remove_selected)
        bar = QHBoxLayout()
        bar.addWidget(add)
        bar.addWidget(duplicate)
        bar.addWidget(remove)
        bar.addStretch(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 8, 9, 8)
        layout.setSpacing(9)
        note = specification.get("note")
        if note:
            label = QLabel(str(note))
            label.setWordWrap(True)
            layout.addWidget(label)
        layout.addWidget(self.table)
        layout.addLayout(bar)
        self.set_rows(rows)

    def _append_row(self, row: dict):
        index = self.table.rowCount()
        self.table.insertRow(index)
        for col, spec in enumerate(self.columns):
            key = spec.get("key", "")
            kind = spec.get("kind", "text")
            value = row.get(key, "")
            if kind == "select" and spec.get("options"):
                editor = QComboBox()
                for option in spec["options"]:
                    editor.addItem(str(option.get("label", option.get("value", ""))),
                                   option.get("value"))
                found = editor.findData(value)
                if found >= 0:
                    editor.setCurrentIndex(found)
                self.table.setCellWidget(index, col, editor)
            elif kind == "check":
                editor = QCheckBox()
                editor.setChecked(bool(value))
                self.table.setCellWidget(index, col, editor)
            else:
                item = QTableWidgetItem("" if value is None else str(value))
                item.setToolTip(str(spec.get("label", key)))
                self.table.setItem(index, col, item)

    def add_row(self):
        self._append_row({})
        self.table.setCurrentCell(self.table.rowCount() - 1, 0)

    def duplicate_selected(self):
        index = self.table.currentRow()
        if index < 0:
            return
        source = self.rows()[index]
        self._append_row(source)
        self.table.setCurrentCell(self.table.rowCount() - 1, 0)

    def remove_selected(self):
        index = self.table.currentRow()
        if index >= 0:
            self.table.removeRow(index)

    def set_rows(self, rows: list):
        self.table.setRowCount(0)
        for row in rows:
            self._append_row(row if isinstance(row, dict) else {})

    def rows(self) -> list[dict]:
        result = []
        for index in range(self.table.rowCount()):
            row = {}
            for col, specification in enumerate(self.columns):
                key = specification.get("key", "")
                if not key:
                    continue
                kind = specification.get("kind", "text")
                editor = self.table.cellWidget(index, col)
                if kind == "select" and isinstance(editor, QComboBox):
                    row[key] = editor.currentData()
                    continue
                if kind == "check" and isinstance(editor, QCheckBox):
                    row[key] = editor.isChecked()
                    continue
                item = self.table.item(index, col)
                value = item.text().strip() if item else ""
                if kind == "number":
                    if value:
                        try:
                            row[key] = _number(value)
                        except ValueError as exc:
                            message = _say(
                                self.language,
                                f"Row {index + 1}: {key} must be numeric",
                                f"Satır {index + 1}: {key} alanı sayısal olmalı",
                            )
                            raise ValueError(message) from exc
                    elif specification.get("optional"):
                        row[key] = None    # an empty optional cell: not measured
                    else:
                        row[key] = 0.0
                elif kind == "check":
                    row[key] = value.lower() in ("true", "1", "yes", "evet")
                else:
                    row[key] = value
            result.append(row)
        return result


class FigurePreview(QLabel):
    """Aspect-preserving engineering image viewer inside the dark workspace.

    The raster is not modified. PDF/report output remains handled by the
    module's own report engine, not by the on-screen viewer.
    """

    def __init__(self, placeholder: str, parent=None):
        super().__init__(placeholder, parent)
        self.setObjectName("appPlotCanvas")
        self.setAlignment(Qt.AlignCenter)
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._source_pixmap = QPixmap()

    def sizeHint(self) -> QSize:
        return QSize(420, 330)

    def pixmap(self) -> QPixmap:
        return QPixmap(self._source_pixmap)

    def setPixmap(self, pixmap: QPixmap) -> None:
        self._source_pixmap = QPixmap(pixmap)
        # Clear placeholder without letting QLabel's intrinsic pixmap size
        # force unwanted horizontal scrolling on a narrow results panel.
        super().setText("")
        self.update()

    def setText(self, text: str) -> None:
        self._source_pixmap = QPixmap()
        super().setText(text)
        self.update()

    def paintEvent(self, event) -> None:
        if self._source_pixmap.isNull():
            super().paintEvent(event)
            return
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#262D39"))
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        usable = self.contentsRect().adjusted(12, 12, -12, -12)
        if usable.width() > 0 and usable.height() > 0:
            image_size = self._source_pixmap.size()
            image_size.scale(usable.size(), Qt.AspectRatioMode.KeepAspectRatio)
            origin_x = usable.x() + (usable.width() - image_size.width()) // 2
            origin_y = usable.y() + (usable.height() - image_size.height()) // 2
            painter.drawPixmap(origin_x, origin_y, self._source_pixmap.scaled(
                image_size, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            ))
        painter.end()


class Workspace(QWidget):
    """The pile inputs, results and figures, with their editable state."""

    def __init__(self, language: str = "tr", parent=None, session=None):
        super().__init__(parent)
        self.language = language
        self.session = session if session is not None else PileSession(lang=language)
        self.session.set_language(language)
        self.metadata = self.session.meta()
        self.data = copy.deepcopy(self.metadata["defaults"])
        self.fields = {}
        self.tables = {}
        self.conditional = []
        self.busy = False
        self.last_result = None
        self._task = None
        self._plot_target = "analysis"
        self._pending_plot_target = "analysis"
        # Figures follow the Nordic Dark desktop theme.
        self.session.set_theme("dark")

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 9, 10, 9)
        root.setSpacing(10)
        self.header = WorkspaceHeader(language)
        self.run_button = QPushButton("Hesapla" if language == "tr" else "Analyze")
        self.run_button.setObjectName("appAnalyzeAction")
        self.run_button.clicked.connect(self.analyze)
        self.header.add_action(self.run_button)
        self.socket_button = QPushButton("Kaya soketi" if language == "tr" else "Rock socket")
        self.socket_button.setObjectName("appSpecialAction")
        self.socket_button.clicked.connect(lambda: self.analyze(target="socket"))
        self.header.add_action(self.socket_button)
        self.borehole_button = QPushButton("Sondaj zarfı" if language == "tr"
                                           else "Borehole envelope")
        self.borehole_button.setObjectName("appSpecialAction")
        self.borehole_button.setToolTip(_say(
            language, "Analyse every borehole log and check the common design",
            "Her sondaj logunu analiz et ve ortak tasarımı kontrol et"))
        self.borehole_button.clicked.connect(lambda: self.analyze(target="boreholes"))
        self.header.add_action(self.borehole_button)
        self.optimize_button = QPushButton("Optimize et" if language == "tr" else "Optimise")
        self.optimize_button.setObjectName("appSpecialAction")
        self.optimize_button.setToolTip(_say(
            language, "Shortest safe length or lowest-cost length and diameter",
            "En kısa güvenli boy veya en düşük maliyetli boy ve çap"))
        self.optimize_button.clicked.connect(lambda: self.analyze(target="optimizer"))
        self.header.add_action(self.optimize_button)
        self.special_buttons = [self.socket_button, self.borehole_button,
                                self.optimize_button]
        self.section_actions = {}
        root.addWidget(self.header)

        work = QSplitter(Qt.Horizontal)
        work.setObjectName("appEditorSplitter")
        work.setChildrenCollapsible(False)
        work.setHandleWidth(8)
        self.work_splitter = work
        self.input_tabs = QTabWidget()
        self.input_tabs.setDocumentMode(True)
        self._build_input_tabs()
        input_pane = QWidget()
        input_pane_layout = QVBoxLayout(input_pane)
        input_pane_layout.setContentsMargins(0, 0, 0, 0)
        input_pane_layout.setSpacing(6)
        self.section_hint = QLabel()
        self.section_hint.setObjectName("appSectionHint")
        self.section_hint.setWordWrap(True)
        input_pane_layout.addWidget(self.section_hint)
        input_pane_layout.addWidget(self.input_tabs, 1)
        self.input_tabs.currentChanged.connect(self._update_section_hint)
        primary = section_title(FIRST_TAB, language)
        for index in range(self.input_tabs.count()):
            if self.input_tabs.tabText(index) == primary:
                self.input_tabs.setCurrentIndex(index)
                break
        self._update_section_hint()
        input_pane.setMinimumWidth(310)
        work.addWidget(input_pane)

        right = QTabWidget()
        right.setMinimumWidth(320)
        self.overview = ResultsPanel(language)
        right.addTab(self.overview, "Özet" if language == "tr" else "Summary")
        self.result_text = QTextEdit()
        self.result_text.setObjectName("appResultDetails")
        self.result_text.setReadOnly(True)
        self.result_text.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.result_text.setPlaceholderText(
            "Hesaplama çıktıları bu panelde görüntülenir." if language == "tr"
            else "Analysis results will appear here."
        )
        right.addTab(self.result_text, "Ayrıntılar" if language == "tr" else "Details")
        plot_panel = QWidget()
        plot_panel.setObjectName("appPlotPanel")
        figure_layout = QVBoxLayout(plot_panel)
        figure_layout.setContentsMargins(10, 12, 10, 10)
        figure_layout.setSpacing(10)
        figure_bar = QHBoxLayout()
        self.figure_choice = QComboBox()
        self.figure_choice.currentIndexChanged.connect(self.refresh_plot)
        figure_bar.addWidget(self.figure_choice, 1)
        plot_button = QPushButton("Grafiği yenile" if language == "tr" else "Refresh figure")
        plot_button.clicked.connect(self.refresh_plot)
        figure_bar.addWidget(plot_button)
        figure_layout.addLayout(figure_bar)
        scroll = QScrollArea()
        scroll.setObjectName("appPlotScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.plot_label = FigurePreview(
            "Grafik oluşturmak için analizi çalıştırın."
            if language == "tr" else "Run an analysis to see figures."
        )
        self.plot_label.setAlignment(Qt.AlignCenter)
        self.plot_label.setMinimumHeight(350)
        scroll.setWidget(self.plot_label)
        figure_layout.addWidget(scroll)
        right.addTab(plot_panel, "Grafikler" if language == "tr" else "Figures")
        work.addWidget(right)
        work.setStretchFactor(0, 4)
        work.setStretchFactor(1, 6)
        work.setSizes([480, 720])
        root.addWidget(work, 1)
        self._update_visibility()

    def _update_section_hint(self, *_):
        current = self.input_tabs.tabText(self.input_tabs.currentIndex())
        hint = HINT.get(self.language, HINT["en"])
        self.section_hint.setText(f"{current}  ·  {hint}")

    def _build_input_tabs(self):
        schema = self.metadata.get("schema", {})
        for name, specification in schema.items():
            if isinstance(specification, dict):
                self._add_section(section_title(name, self.language), specification, name)

    def _add_section(self, title: str, section: dict, name: str):
        page = QWidget()
        wrapper = QScrollArea()
        wrapper.setWidgetResizable(True)
        wrapper.setWidget(page)
        column = QVBoxLayout(page)
        column.setContentsMargins(12, 10, 12, 14)
        column.setSpacing(12)
        for group in section.get("groups", []):
            group_box = QGroupBox(group.get("title", "Inputs"))
            group_box.setMaximumWidth(710)
            form = QFormLayout(group_box)
            if group.get("note"):
                note = QLabel(str(group["note"]))
                note.setObjectName("appGroupNote")
                note.setWordWrap(True)
                form.addRow(note)
            form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            form.setHorizontalSpacing(12)
            form.setVerticalSpacing(10)
            for field in group.get("fields", []):
                key = field.get("key")
                if not key:
                    continue
                value = self.data.get(key, field.get("default"))
                widget = self._field_widget(field, value)
                label = QLabel(field.get("label", key))
                label.setWordWrap(True)
                label.setMinimumWidth(128)
                label.setMaximumWidth(185)
                label.setToolTip(str(field.get("label", key)))
                unit = field.get("unit", "")
                box = QWidget()
                line = QHBoxLayout(box)
                line.setContentsMargins(0, 0, 0, 0)
                line.setSpacing(7)
                line.addWidget(widget, 1)
                if unit:
                    unit_label = QLabel(str(unit))
                    unit_label.setObjectName("appFieldUnit")
                    line.addWidget(unit_label)
                form.addRow(label, box)
                self.fields.setdefault(key, []).append((widget, name))
                self.conditional.append((label, box, field))
            self.conditional.append((group_box, None, group))
            column.addWidget(group_box)
        if "columns" in section:
            data_key = _table_key(name)
            initial = self.data.get(data_key, section.get("rows", []))
            table = DataTable(section, initial, language=self.language)
            self.tables[data_key] = table
            column.addWidget(table)
        actions = section.get("actions") or []
        if actions:
            bar = QHBoxLayout()
            bar.setSpacing(8)
            for action in actions:
                button = QPushButton(str(action.get("label", action["key"])))
                button.setObjectName("appSpecialAction")
                button.setProperty("actionKey", action["key"])
                button.clicked.connect(lambda _=False, key=action["key"]: self.run_action(key))
                bar.addWidget(button)
                self.section_actions[action["key"]] = button
                self.special_buttons.append(button)
            bar.addStretch(1)
            column.addLayout(bar)
        for extra in section.get("tables", []):
            data_key = extra["key"]
            initial = self.data.get(data_key, extra.get("rows", []))
            table = DataTable(extra, initial, language=self.language)
            table.setObjectName(f"appTable_{data_key}")
            self.tables[data_key] = table
            column.addWidget(table)
        column.addStretch(1)
        self.input_tabs.addTab(wrapper, title)

    def _field_widget(self, field: dict, value):
        kind = field.get("kind", "number")
        if kind == "check":
            widget = QCheckBox()
            widget.setChecked(bool(value))
            widget.toggled.connect(self._update_visibility)
        elif kind == "select":
            widget = QComboBox()
            for option in field.get("options", []):
                widget.addItem(str(option.get("label", option.get("value", ""))),
                               option.get("value"))
            index = widget.findData(value)
            if index >= 0:
                widget.setCurrentIndex(index)
            widget.currentIndexChanged.connect(self._update_visibility)
        elif kind == "number":
            widget = QDoubleSpinBox()
            lower = field.get("min")
            upper = field.get("max")
            widget.setRange(float(lower) if lower is not None else -1e12,
                            float(upper) if upper is not None else 1e12)
            widget.setDecimals(max(0, min(10, int(field.get("decimals", 3)))))
            widget.setSingleStep(float(field.get("step") or 0.1))
            widget.setValue(float(value or 0))
            widget.valueChanged.connect(self._update_visibility)
        else:
            widget = QLineEdit(str(value or ""))
            widget.textChanged.connect(self._update_visibility)
        return widget

    @staticmethod
    def _read_widget(widget):
        if isinstance(widget, QDoubleSpinBox):
            return widget.value()
        if isinstance(widget, QCheckBox):
            return widget.isChecked()
        if isinstance(widget, QComboBox):
            return widget.currentData()
        return widget.text()

    def _widget_for(self, key: str):
        widgets = self.fields.get(key)
        return widgets[0][0] if widgets else None

    def _field_values(self) -> dict:
        values = copy.deepcopy(self.data)
        for key in self.fields:
            chosen = self._widget_for(key)
            if chosen is not None:
                values[key] = self._read_widget(chosen)
        return values

    def current_values(self) -> dict:
        values = self._field_values()
        for key, table in self.tables.items():
            values[key] = table.rows()
        return values

    def _update_visibility(self, *_):
        if not hasattr(self, "conditional"):
            return
        values = self._field_values()
        for label, field, specification in self.conditional:
            visible = _conditions_match(specification, values)
            label.setVisible(visible)
            if field is not None:
                field.setVisible(visible)

    def apply_values(self, values: dict):
        self.data = copy.deepcopy(values)
        for key, widgets in self.fields.items():
            if key not in values:
                continue
            for widget, _ in widgets:
                value = values[key]
                if isinstance(widget, QDoubleSpinBox):
                    widget.setValue(float(value or 0))
                elif isinstance(widget, QCheckBox):
                    widget.setChecked(bool(value))
                elif isinstance(widget, QComboBox):
                    index = widget.findData(value)
                    if index >= 0:
                        widget.setCurrentIndex(index)
                else:
                    widget.setText(str(value or ""))
        for key, table in self.tables.items():
            table.set_rows(values.get(key, []))
        self._update_visibility()

    #: The engine operation behind each analysis target
    OPERATIONS = {"analysis": "analyse", "socket": "analyse_socket",
                  "boreholes": "analyse_boreholes", "optimizer": "optimise",
                  "spt": "derive_spt"}

    #: Where an SPT transfer puts the derived layers, and the tab it opens
    SPT_TRANSFERS = {"spt_to_soil": ("soil", "soil"),
                     "spt_to_boreholes": ("boreholes", "boreholes")}

    def run_action(self, key: str):
        """A button inside an input tab."""
        if key == "spt_derive":
            self.analyze(target="spt")
        elif key in self.SPT_TRANSFERS:
            self.transfer_spt(*self.SPT_TRANSFERS[key])
        else:
            raise ValueError(f"unknown action: {key}")

    def transfer_spt(self, target: str, tab: str) -> bool:
        """Replace the soil layers or the borehole logs by the SPT-derived profile."""
        if self.busy:
            return False
        title = _say(self.language, "SPT profile", "SPT profili")
        question = _say(
            self.language,
            "Replace the soil layers and the water depth with the SPT-derived profile?",
            "Zemin tabakaları ve yeraltı suyu derinliği SPT'den türetilen profille "
            "değiştirilsin mi?") if target == "soil" else _say(
            self.language,
            "Replace the borehole logs with the SPT-derived profiles?",
            "Sondaj logları SPT'den türetilen profillerle değiştirilsin mi?")
        answer = QMessageBox.question(self, title, question)
        if answer != QMessageBox.StandardButton.Yes:
            return False
        try:
            values = self.current_values()
            moved = self.session.spt_transfer(values, target)["values"]
        except (ValueError, KeyError, TypeError) as error:
            QMessageBox.warning(self, title, str(error))
            return False
        self.apply_values(moved)
        caption = section_title(tab, self.language)
        for index in range(self.input_tabs.count()):
            if self.input_tabs.tabText(index) == caption:
                self.input_tabs.setCurrentIndex(index)
                break
        return True

    def analyze(self, *_, target="analysis", socket=False):
        if self.busy:
            return
        try:
            values = self.current_values()
        except ValueError as error:
            QMessageBox.warning(self, _say(self.language, "Invalid input",
                                           "Geçersiz girdi"), str(error))
            return
        self.data = copy.deepcopy(values)
        self.busy = True
        if socket:
            target = "socket"
        if target not in self.OPERATIONS:
            raise ValueError(f"unknown analysis target: {target}")
        self._pending_plot_target = target
        self.run_button.setEnabled(False)
        for button in self.special_buttons:
            button.setEnabled(False)
        self.result_text.setPlainText("Hesaplanıyor…" if self.language == "tr"
                                      else "Calculating…")
        method = getattr(self.session, self.OPERATIONS[target])

        def operation():
            return method(values)

        self._task = AnalysisTask(operation)
        self._task.signals.finished.connect(self._on_analysis_finished)
        QThreadPool.globalInstance().start(self._task)

    def _on_analysis_finished(self, result, error):
        self.busy = False
        self.run_button.setEnabled(True)
        for button in self.special_buttons:
            button.setEnabled(True)
        self._task = None
        if error:
            self.overview.dashboard.clear_results()
            self.result_text.setPlainText(
                _say(self.language, "Analysis failed:\n", "Analiz başarısız oldu:\n") + error)
            QMessageBox.warning(self, _say(self.language, "Analysis error",
                                           "Analiz hatası"), error)
            return
        if isinstance(result, dict) and result.get("ok") is False:
            self.overview.dashboard.clear_results()
            self.result_text.setPlainText(str(result.get(
                "error", _say(self.language, "Analysis not completed",
                              "Analiz tamamlanmadı"))))
            return
        self.last_result = result
        self._plot_target = self._pending_plot_target
        if isinstance(result, dict):
            self.overview.dashboard.update_results(result)
        self.result_text.setPlainText(_details(result))
        figures = result.get("figures", []) if isinstance(result, dict) else []
        if not figures and self._plot_target in ("analysis", "socket"):
            key = "socket_figures" if self._plot_target == "socket" else "figures"
            figures = self.metadata.get(key) or self.metadata.get("figures", [])
        if isinstance(figures, dict):
            figures = list(figures)
        self.figure_choice.blockSignals(True)
        self.figure_choice.clear()
        labels = dict(self.metadata.get("figure_labels", {}))
        if isinstance(result, dict):
            labels.update(result.get("figure_labels") or {})
        for figure in figures:
            if isinstance(figure, str):
                self.figure_choice.addItem(str(labels.get(figure, figure)), figure)
        self.figure_choice.blockSignals(False)
        if self.figure_choice.count() == 0:
            self.plot_label.setText(_say(self.language, "This result has no figures.",
                                         "Bu sonucun grafiği yok."))
            return
        self.refresh_plot()

    def refresh_plot(self, *_):
        kind = self.figure_choice.currentData()
        if not kind or self.last_result is None:
            return
        try:
            data = self.session.plot(self._plot_target, kind)
            pixmap = QPixmap()
            if not pixmap.loadFromData(data, "PNG"):
                raise ValueError(_say(self.language, "Invalid PNG returned from analysis",
                                       "Analizden geçersiz PNG döndü"))
            self.plot_label.setPixmap(pixmap)
        except Exception as error:
            LOG.exception("Unable to draw figure")
            self.plot_label.setText(str(error))

    def save_project(self, path: str):
        values = self.current_values()
        payload = self.session.project_file(values)
        with open(path, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
        self.data = copy.deepcopy(values)

    def open_project(self, path: str):
        with open(path, encoding="utf-8") as stream:
            payload = json.load(stream)
        loaded = self.session.load_project(payload)
        if loaded.get("ok") is False:
            raise ValueError(str(loaded.get("error")))
        values = loaded["values"]
        if not isinstance(values, dict):
            raise TypeError(_say(self.language, "Project contents are invalid",
                                 "Proje içeriği geçersiz"))
        self.apply_values(values)

    def export_pdf(self, path: str):
        if self.last_result is None:
            raise ValueError(_say(self.language, "First run an analysis",
                                  "Önce bir analiz çalıştırın"))
        self.session.report("pdf", path, target=self._plot_target)


class MainWindow(QMainWindow):
    """The single pile workspace with its document toolbar and menus."""

    def __init__(self, language="tr"):
        super().__init__()
        self.language = language
        self.setWindowTitle(f"{APP_NAME}  ·  {__version__}")
        self.setWindowIcon(application_icon())
        self.resize(1480, 900)
        self.setMinimumSize(950, 600)
        self._create_actions()

        toolbar = QFrame()
        toolbar.setObjectName("appWorkspaceToolbar")
        toolbar.setFixedHeight(54)
        bar = QHBoxLayout(toolbar)
        bar.setContentsMargins(12, 7, 12, 7)
        bar.setSpacing(7)
        self.toolbar_brand_mark = QLabel()
        self.toolbar_brand_mark.setObjectName("appToolbarMark")
        self.toolbar_brand_mark.setFixedSize(25, 34)
        self.toolbar_brand_mark.setAlignment(Qt.AlignCenter)
        self.toolbar_brand_mark.setPixmap(symbol_icon().pixmap(25, 34))
        self.toolbar_brand_mark.setToolTip(APP_NAME)
        bar.addWidget(self.toolbar_brand_mark)
        self.toolbar_brand = QLabel(APP_NAME)
        self.toolbar_brand.setObjectName("appToolbarBrand")
        bar.addWidget(self.toolbar_brand)
        bar.addStretch(1)
        self.language_button = QPushButton()
        self.language_button.setObjectName("appLanguageSwitch")
        self.language_button.clicked.connect(self.toggle_language)
        bar.addWidget(self.language_button)
        bar.addSpacing(12)
        self.toolbar_actions = {}
        for key, callback in (("new", self.new_project), ("open", self.open_project),
                              ("save", self.save_project), ("pdf", self.export_pdf)):
            button = QPushButton()
            button.setObjectName("appDocumentAction")
            button.clicked.connect(callback)
            bar.addWidget(button)
            self.toolbar_actions[key] = button
        self._update_shell_labels()

        self.page = Workspace(language)
        shell = QWidget()
        self.shell_layout = QVBoxLayout(shell)
        self.shell_layout.setContentsMargins(9, 8, 9, 8)
        self.shell_layout.setSpacing(8)
        self.shell_layout.addWidget(toolbar)
        self.shell_layout.addWidget(self.page, 1)
        self.setCentralWidget(shell)
        self.shell_header = toolbar
        self.apply_theme()
        self.statusBar().showMessage(workspace_title(self.language))

    def _create_actions(self):
        self.menuBar().clear()
        file_menu = self.menuBar().addMenu("Dosya" if self.language == "tr" else "File")
        actions = [
            ("Yeni" if self.language == "tr" else "New", self.new_project, "Ctrl+N"),
            ("Aç…" if self.language == "tr" else "Open…", self.open_project, "Ctrl+O"),
            ("Kaydet…" if self.language == "tr" else "Save…", self.save_project, "Ctrl+S"),
            ("PDF aktar…" if self.language == "tr" else "Export PDF…", self.export_pdf, "Ctrl+E"),
        ]
        self.project_actions = []
        for title, callback, shortcut in actions:
            action = QAction(title, self)
            action.setShortcut(shortcut)
            action.triggered.connect(callback)
            file_menu.addAction(action)
            self.project_actions.append(action)
        file_menu.addSeparator()
        exit_action = QAction("Çıkış" if self.language == "tr" else "Exit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        view_menu = self.menuBar().addMenu("Görünüm" if self.language == "tr" else "View")
        language_action = QAction(
            "English / Türkçe" if self.language == "tr" else "Türkçe / English", self
        )
        language_action.triggered.connect(self.toggle_language)
        view_menu.addAction(language_action)

        help_menu = self.menuBar().addMenu("Yardım" if self.language == "tr" else "Help")
        self.about_action = QAction(
            f"{APP_NAME} Hakkında" if self.language == "tr" else f"About {APP_NAME}", self
        )
        self.about_action.setObjectName("appAboutAction")
        self.about_action.triggered.connect(self.show_about)
        help_menu.addAction(self.about_action)

    def show_about(self):
        dialog = AboutDialog(self.language, self)
        dialog.exec()

    def _update_shell_labels(self):
        self.language_button.setText(
            "EN · English" if self.language == "tr" else "TR · Türkçe"
        )
        self.language_button.setToolTip(
            "Switch to English / İngilizceye geç" if self.language == "tr"
            else "Switch to Turkish / Türkçeye geç"
        )
        captions = {
            "new": _say(self.language, "New", "Yeni"),
            "open": _say(self.language, "Open", "Aç"),
            "save": _say(self.language, "Save", "Kaydet"),
            "pdf": "PDF",
        }
        for key, button in self.toolbar_actions.items():
            button.setText(captions[key])

    def toggle_language(self, *_):
        self.set_language("en" if self.language == "tr" else "tr")

    def set_language(self, language: str) -> bool:
        """Relocalize the editor while retaining inputs, session and results."""
        if language not in {"tr", "en"}:
            raise ValueError(f"Unsupported language: {language}")
        if language == self.language:
            return True
        old = self.page
        if old.busy:
            QMessageBox.information(
                self, _say(self.language, "Task in progress", "İşlem sürüyor"),
                _say(self.language, "Finish the analysis before changing language.",
                     "Dili değiştirmeden önce analizi tamamlayın."),
            )
            return False
        try:
            values = old.current_values()
            page = Workspace(language, session=old.session)
            page.apply_values(copy.deepcopy(values))
            page.input_tabs.setCurrentIndex(old.input_tabs.currentIndex())
            page.data = copy.deepcopy(old.data)
            page.last_result = old.last_result
            page._plot_target = old._plot_target
            page._pending_plot_target = old._pending_plot_target
            if old.last_result is not None:
                if isinstance(old.last_result, dict):
                    page.overview.dashboard.update_results(old.last_result)
                page.result_text.setPlainText(old.result_text.toPlainText())
                labels = page.metadata.get("figure_labels", {})
                page.figure_choice.blockSignals(True)
                for index in range(old.figure_choice.count()):
                    figure_key = old.figure_choice.itemData(index)
                    caption = old.figure_choice.itemText(index)
                    page.figure_choice.addItem(str(labels.get(figure_key, caption)), figure_key)
                page.figure_choice.setCurrentIndex(old.figure_choice.currentIndex())
                page.figure_choice.blockSignals(False)
                pixmap = old.plot_label.pixmap()
                if pixmap is not None and not pixmap.isNull():
                    page.plot_label.setPixmap(pixmap)
        except Exception as error:
            LOG.exception("Unable to change UI language")
            QMessageBox.warning(
                self, _say(self.language, "Language change failed", "Dil değiştirilemedi"),
                str(error),
            )
            return False
        self.shell_layout.replaceWidget(old, page)
        old.deleteLater()
        self.page = page
        self.language = language
        self._create_actions()
        self._update_shell_labels()
        self.statusBar().showMessage(workspace_title(self.language))
        return True

    def apply_theme(self):
        """The one theme, Nordic Dark, for the window and the figures."""
        QApplication.instance().setStyleSheet(stylesheet())
        self.page.session.set_theme("dark")

    def current_page(self):
        return self.page

    def new_project(self):
        self.page.apply_values(copy.deepcopy(self.page.metadata["defaults"]))

    def open_project(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, _say(self.language, "Open project", "Proje aç"), "",
            "JSON projects (*.json);;All files (*)"
        )
        if filename:
            try:
                self.page.open_project(filename)
                self.statusBar().showMessage(f"{_say(self.language, 'Opened', 'Açıldı')}: {filename}")
            except Exception as error:
                QMessageBox.warning(
                    self, _say(self.language, "Could not open project", "Proje açılamadı"),
                    str(error))

    def save_project(self):
        filename, _ = QFileDialog.getSaveFileName(
            self, _say(self.language, "Save project", "Projeyi kaydet"), "pile-project.json",
            "JSON projects (*.json)"
        )
        if filename:
            try:
                self.page.save_project(filename)
                self.statusBar().showMessage(
                    f"{_say(self.language, 'Saved', 'Kaydedildi')}: {filename}")
            except Exception as error:
                QMessageBox.warning(
                    self, _say(self.language, "Could not save project", "Proje kaydedilemedi"),
                    str(error))

    def export_pdf(self):
        filename, _ = QFileDialog.getSaveFileName(
            self, _say(self.language, "Export PDF", "PDF aktar"), "pile-report.pdf",
            "PDF files (*.pdf)"
        )
        if filename:
            try:
                self.page.export_pdf(filename)
                self.statusBar().showMessage(
                    f"{_say(self.language, 'PDF exported', 'PDF aktarıldı')}: {filename}")
            except Exception as error:
                QMessageBox.warning(
                    self, _say(self.language, "Could not export PDF", "PDF dışa aktarılamadı"),
                    str(error))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} native PySide6 desktop")
    parser.add_argument("--lang", choices=("tr", "en"), default="tr")
    parser.add_argument(
        "--no-splash", action="store_true",
        help="Skip the branded startup screen (also automatic for headless Qt)"
    )
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(application_icon())
    splash = None
    if (
        not args.no_splash
        and not os.environ.get("SLIPSURFACE_NO_SPLASH")
        and app.platformName().lower() not in {"offscreen", "minimal"}
    ):
        splash = BrandSplash(args.lang)
        splash.show()
        app.processEvents()

    window = MainWindow(args.lang)
    if splash is None:
        window.show()
    else:
        def present_workspace():
            window.show()
            splash.finish(window)

        QTimer.singleShot(850, present_workspace)
    return app.exec()
