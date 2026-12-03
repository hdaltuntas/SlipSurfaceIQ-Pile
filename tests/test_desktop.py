"""Headless Qt tests of the standalone pile desktop application."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MPLBACKEND", "Agg")

import pytest
from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication, QDoubleSpinBox, QMessageBox

from slipsurface import APP_NAME, __version__
from slipsurface.desktop.about import AboutDialog
from slipsurface.desktop.app import MainWindow, Workspace, _conditions_match, _table_key
from slipsurface.desktop.theme import stylesheet
from slipsurface.desktop.widgets import section_title, workspace_title

pytestmark = pytest.mark.desktop


@pytest.fixture
def window():
    _ = QApplication.instance() or QApplication([])
    shell = MainWindow(language="tr")
    yield shell
    shell.close()


def _finish(page: Workspace) -> None:
    QThreadPool.globalInstance().waitForDone(60000)
    for _ in range(50):
        QApplication.processEvents()
        if not page.busy:
            break


def test_identity_and_version():
    assert APP_NAME == "SlipSurfaceIQ Pile"
    assert __version__ == "1.0.0"
    assert workspace_title("tr") == "Kazık" and workspace_title("en") == "Pile"


def test_visibility_predicates_and_table_keys():
    values = {"shape": "circle", "clay_method": "alpha_api"}
    assert _conditions_match({}, values)
    assert _conditions_match({"when": [{"key": "clay_method", "in": ["alpha_api"]}]}, values)
    assert not _conditions_match({"when": [{"key": "clay_method", "in": ["beta"]}]}, values)
    assert _table_key("soil") == "soil_profile"
    assert section_title("socket", "tr") == "Kaya Soketi"
    assert section_title("socket", "en") == "Socket"


def test_window_opens_directly_on_the_pile_workspace(window):
    page = window.current_page()
    assert isinstance(page, Workspace)
    assert page.header.title_label.text() == "Kazık"
    assert page.fields and "soil_profile" in page.tables
    assert window.windowTitle().startswith(APP_NAME)
    assert all(action.isEnabled() for action in window.project_actions)
    assert QApplication.instance().styleSheet() == stylesheet()


def test_analysis_socket_figures_and_report(window, tmp_path):
    page = window.current_page()
    page.analyze()
    _finish(page)
    assert page.last_result is not None
    assert page.figure_choice.count() > 0
    assert not page.plot_label.pixmap().isNull()
    pdf = tmp_path / "pile.pdf"
    page.export_pdf(str(pdf))
    assert pdf.stat().st_size > 1000

    page.analyze(socket=True)
    _finish(page)
    assert page._plot_target == "socket"
    assert page.figure_choice.count() > 0


def test_project_round_trip(window, tmp_path):
    page = window.current_page()
    spin = next(w for widgets in page.fields.values()
                for w, _ in widgets if isinstance(w, QDoubleSpinBox) and w.isEnabled())
    spin.setValue(min(spin.maximum(), spin.value() + 1.0))
    before = page.current_values()
    path = tmp_path / "project.json"
    page.save_project(str(path))
    window.new_project()
    page.open_project(str(path))
    assert page.current_values() == before


def test_language_switch_retains_inputs_session_and_results(window):
    page = window.current_page()
    spin = next(w for widgets in page.fields.values()
                for w, _ in widgets if isinstance(w, QDoubleSpinBox))
    spin.setValue(min(spin.maximum(), spin.value() + 1.0))
    before = page.current_values()
    session = page.session
    result = {"headline": "Earlier calculation", "cards": []}
    page.last_result = result
    page.result_text.setPlainText("Previously computed details")

    assert window.set_language("en")
    switched = window.current_page()
    assert switched is not page
    assert switched.header.title_label.text() == "Pile"
    assert switched.current_values() == before
    assert switched.session is session
    assert switched.last_result is result
    assert switched.result_text.toPlainText() == "Previously computed details"
    assert window.set_language("tr")
    assert window.current_page().header.title_label.text() == "Kazık"


def test_language_switch_is_blocked_during_running_analysis(window, monkeypatch):
    page = window.current_page()
    page.busy = True
    messages = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **kw: messages.append(a[-1]))
    assert not window.set_language("en")
    assert messages and window.language == "tr" and window.current_page() is page
    page.busy = False


def test_about_dialog(window):
    dialog = AboutDialog("en", window)
    try:
        html = dialog.overview.toHtml()
        assert APP_NAME in html and __version__ in html
        assert "AGPL" in html
    finally:
        dialog.close()


def _tab(page: Workspace, title: str) -> int:
    for index in range(page.input_tabs.count()):
        if page.input_tabs.tabText(index) == title:
            return index
    raise AssertionError(f"no tab {title}")


def test_borehole_and_optimiser_tabs_are_built(window):
    page = window.current_page()
    _tab(page, "Sondajlar")
    _tab(page, "Optimizasyon")
    assert {"borehole_logs", "borehole_layers", "soil_profile"} <= set(page.tables)
    assert [row["name"] for row in page.tables["borehole_logs"].rows()] == ["SK-1", "SK-2"]
    assert {"opt_mode", "opt_L_min", "opt_cost_a"} <= set(page.fields)


def test_borehole_envelope_runs_with_figures_and_pdf(window, tmp_path):
    page = window.current_page()
    page.analyze(target="boreholes")
    _finish(page)
    result = page.last_result
    assert result and result["ok"] and page._plot_target == "boreholes"
    assert result["required_length"] == 21
    assert page.figure_choice.count() > 0
    assert page.figure_choice.itemText(0).startswith("SK-1 · ")
    assert not page.plot_label.pixmap().isNull()
    assert len(page.overview.dashboard.metrics) == 5
    pdf = tmp_path / "boreholes.pdf"
    page.export_pdf(str(pdf))
    assert pdf.read_bytes()[:4] == b"%PDF"


def test_optimiser_length_and_cost(window):
    from PySide6.QtWidgets import QCheckBox, QComboBox
    page = window.current_page()
    page.analyze(target="optimizer")
    _finish(page)
    assert page.last_result["feasible"] and page.last_result["best_L"] == 19

    mode = page._widget_for("opt_mode")
    assert isinstance(mode, QComboBox)
    mode.setCurrentIndex(mode.findData("cost"))
    use_logs = page._widget_for("opt_use_boreholes")
    assert isinstance(use_logs, QCheckBox)
    use_logs.setChecked(True)
    page.analyze(target="optimizer")
    _finish(page)
    result = page.last_result
    assert result["feasible"]
    assert 0.4 <= result["best_D"] <= 1.5
    assert any(card["key"] == "cost" for card in result["cards"])
    assert page.figure_choice.count() > 0


def test_boreholes_and_optimiser_settings_round_trip_through_project_files(window, tmp_path):
    page = window.current_page()
    logs = page.tables["borehole_logs"].rows()
    logs[1]["dry"] = True
    page.tables["borehole_logs"].set_rows(logs)
    page._widget_for("opt_L_max").setValue(30)
    before = page.current_values()
    path = tmp_path / "project.json"
    page.save_project(str(path))
    window.new_project()
    page.open_project(str(path))
    after = page.current_values()
    assert after["borehole_logs"][1]["dry"] is True
    assert after["opt_L_max"] == 30
    assert len(after["borehole_layers"]) == len(before["borehole_layers"])


def test_spt_tab_derives_and_transfers(window, monkeypatch, tmp_path):
    page = window.current_page()
    _tab(page, "SPT")
    assert {"spt_logs", "spt_records"} <= set(page.tables)
    rows = page.tables["spt_records"].rows()
    assert rows[0]["LL"] is None and rows[0]["fines"] == 18.0   # blank lab cell stays blank

    page.section_actions["spt_derive"].click()
    _finish(page)
    assert page._plot_target == "spt"
    assert page.last_result["headline"].startswith("2 sondajdan")
    assert page.figure_choice.count() == 0
    pdf = tmp_path / "spt.pdf"
    page.export_pdf(str(pdf))
    assert pdf.read_bytes()[:4] == b"%PDF"

    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **kw: QMessageBox.StandardButton.Yes)
    page.section_actions["spt_to_soil"].click()
    soil = page.tables["soil_profile"].rows()
    assert soil[0]["name"] == "Sand (SM)"
    assert page.input_tabs.tabText(page.input_tabs.currentIndex()) == "Zemin Tabakaları"
    page.section_actions["spt_to_boreholes"].click()
    assert page.tables["borehole_layers"].rows()[0]["borehole"] == "SK-1"
    assert page.input_tabs.tabText(page.input_tabs.currentIndex()) == "Sondajlar"

    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **kw: QMessageBox.StandardButton.No)
    before = page.current_values()
    assert not page.transfer_spt("soil", "soil")
    assert page.current_values() == before


def test_dry_ground_checkbox_hides_water_depth_and_round_trips(window, tmp_path):
    page = window.current_page()
    dry = page._widget_for("water_dry")
    depth = page._widget_for("water_depth")
    assert dry is not None and depth is not None
    assert not dry.isChecked()
    dry.setChecked(True)
    assert depth.parentWidget().isHidden()
    path = tmp_path / "dry.json"
    page.save_project(str(path))
    window.new_project()
    assert not page._widget_for("water_dry").isChecked()
    assert not page._widget_for("water_depth").parentWidget().isHidden()
    page.open_project(str(path))
    assert page._widget_for("water_dry").isChecked()
    assert page._widget_for("water_depth").parentWidget().isHidden()
