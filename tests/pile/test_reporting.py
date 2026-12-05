"""The one presentation layer: English reports, bilingual screen texts, every result."""

import copy
import math
import re

import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from slipsurface import pile
from slipsurface.pile import report, summary
from slipsurface.pile.config import SOCKET_SIDE_METHODS
from slipsurface.pile.i18n import TRANSLATIONS
from slipsurface.pile.plotting import SOCKET_PLOT_KEYS, Plotter, available_figures


def envelope_config():
    cfg = pile.default_config()
    cfg["pile"].update(D=0.8, L=15, top=0)
    cfg["group"].update(nx=1, ny=1)
    cfg["loading"]["Q"] = 300
    cfg["seismic"]["enabled"] = False
    layer = {**cfg["soil_profile"][0], "name": "Sand", "thickness": 40,
             "phi": 25, "E": 150}
    cfg["boreholes"] = [
        {"name": "BH-capacity", "soil_profile": [layer], "groundwater": {"depth": 2}},
        {"name": "BH-settlement", "soil_profile": [{**layer, "phi": 40, "E": 7}],
         "groundwater": {"depth": None}},
    ]
    return cfg


@pytest.fixture(scope="module")
def socket():
    cfg = pile.default_config("socket")
    cfg["socket"].update(base_design="none", modulus_method="direct", Em=100.0)
    return pile.analyse(cfg)


def _draw(analysis, key, lang="en"):
    fig = Figure(figsize=(10, 7))
    Plotter(analysis, lang, "paper").draw(key, fig)
    FigureCanvasAgg(fig).draw()
    return fig


# ------------------------------------------------------------------ reports (English)

def test_the_report_is_english_whatever_the_interface_language(tmp_path):
    analysis = pile.analyse(pile.default_config())
    html = report.build_html({}, analysis=analysis)
    assert "Required whole-metre length" in html and "Single pile (FS)" in html
    for turkish in ("Kazık", "Hesap Raporu", "UYGUN", "Oturma"):
        assert turkish not in html
    assert "lang" not in report.export_pdf.__code__.co_varnames


def test_envelope_report_identifies_both_controlling_logs_and_shared_design():
    result = pile.analyse(envelope_config())
    html = report.build_html({}, analysis=result)
    assert "Governing borehole" in html
    assert "Borehole BH-capacity" in html and "Borehole BH-settlement" in html
    assert "Common recommended whole-metre length: L = 30 m" in html
    assert "Every log was recalculated at this exact length" in html
    assert "Dry (no water table)" in html
    assert "An individual length search was not requested" in html


def test_envelope_figures_reach_the_pdf(tmp_path):
    result = pile.analyse(envelope_config(), with_length=False)
    figures = report.render_figures(result, keys=["log0:section", "log1:section"], dpi=40)
    html = report.build_html(figures, analysis=result, img_src=lambda key: f"fig://{key}")
    assert "fig://log0:section" in html and "fig://log1:section" in html
    from slipsurface.pile.pdf import html_to_pdf
    with_figures, without = tmp_path / "with.pdf", tmp_path / "without.pdf"
    html_to_pdf(str(with_figures), html, figures)
    html_to_pdf(str(without), html, {})
    assert with_figures.stat().st_size > without.stat().st_size + 5000


def test_seismic_group_compression_is_reported():
    result = pile.analyse(pile.default_config(), with_length=False)
    assert "seismic_group_compression" in result.results["checks"]
    html = report.build_html({}, analysis=result)
    assert "Seismic, group compression (FS)" in html
    assert "Allowable group compression" in html


def test_socket_report_shows_every_check_and_the_selected_settlement(socket):
    html = report.build_html({}, analysis=socket)
    assert "Rock-socketed pile" in html
    assert "Minimum socket length (m)" in html
    assert "Randolph &amp; Wroth, side only" in html
    assert "Continuous capacity estimate (diagnostic)" in html
    assert f"<b>{socket.results['Ls_design']:.2f}</b>" in html


def test_socket_envelope_reports_each_embedment():
    cfg = pile.default_config("socket")
    cfg["socket"]["Ls"] = 0
    cfg["boreholes"] = [
        {"name": "Rock-A", "soil_profile": copy.deepcopy(cfg["soil_profile"]),
         "socket": {"qu": 10}},
        {"name": "Rock-B", "soil_profile": copy.deepcopy(cfg["soil_profile"]),
         "socket": {"qu": 3}},
    ]
    result = pile.analyse(cfg)
    length = result.results["required_length"]
    assert math.isfinite(length)
    html = report.build_html({}, analysis=result)
    assert f"Common recommended whole-metre length: L = {length:.0f} m" in html
    assert "Socket embedment in each borehole" in html
    assert "Borehole Rock-B" in html
    text = summary.borehole_text(result, "tr")
    assert "soket gömülmesi" in text and "Rock-A" in text


def test_spt_and_optimisation_sections(tmp_path):
    logs = [
        {"name": "Wet sand", "water_depth": 1,
         "records": [{"depth": 2, "N": 10, "uscs": "SP"}, {"depth": 25, "N": 30, "uscs": "SP"}]},
        {"name": "Dry clay", "water_depth": None,
         "records": [{"depth": 2, "N": 10, "uscs": "CL", "cu": 30},
                     {"depth": 25, "N": 20, "uscs": "CL", "cu": 80}]},
    ]
    investigation = pile.derive_profile(logs)
    cfg = investigation.apply(pile.default_config())
    cfg["pile"]["L"] = 12
    result = pile.analyse(cfg, with_length=False)
    html = report.build_html({}, analysis=result, spt=investigation)
    assert "Soil profile from the SPT boreholes" in html
    assert "Borehole Wet sand (water table: 1.00 m)" in html
    assert "Borehole Dry clay (water table: dry)" in html
    outcome = pile.optimize_length(pile.default_config(), L_bounds=(5, 40))
    best = pile.analyse({**pile.default_config(),
                         "pile": {**pile.default_config()["pile"], "L": outcome["best_L"]}})
    path = tmp_path / "opt.pdf"
    report.export_pdf(str(path), analysis=best, optimisation={
        "outcome": outcome, "mode": "length", "boreholes": False, "L_bounds": (5, 40),
        "D_bounds": (0.4, 1.5), "cost_a": 1.0, "cost_b": 0.1})
    assert path.read_bytes()[:5] == b"%PDF-"
    html = report.build_html({}, analysis=best, optimisation={
        "outcome": outcome, "mode": "length", "boreholes": False, "L_bounds": (5, 40)})
    assert "Design optimisation" in html and "Shortest safe length" in html


def test_the_only_report_format_is_pdf(tmp_path, socket):
    from slipsurface.pile.session import Session

    path = tmp_path / "r.pdf"
    report.export_pdf(str(path), analysis=pile.analyse(envelope_config(), with_length=False),
                      socket=socket)
    assert path.read_bytes()[:5] == b"%PDF-"
    assert not hasattr(report, "export_html")
    assert not hasattr(report, "export_docx")
    assert not hasattr(report, "export_report")
    with pytest.raises(ValueError, match="PDF only"):
        Session().report("html", str(tmp_path / "r.html"))


# ------------------------------------------------------------------ figures

def test_every_socket_figure_renders(socket):
    assert available_figures(socket) == SOCKET_PLOT_KEYS
    for key in available_figures(socket):
        assert _draw(socket, key).axes


def test_socket_length_bars_show_rechecked_integer_designs(socket):
    ax = _draw(socket, "socket_length").axes[0]
    expected = [socket.results["side"][key]["Ls_req"] for key in SOCKET_SIDE_METHODS
                if math.isfinite(socket.results["side"][key]["Ls_req"])]
    assert len(ax.patches) >= len(expected) > 0


@pytest.mark.parametrize("kind, child_key", [("bored", "section"), ("socket", "socket_section")])
def test_envelope_figures_are_prefixed_and_keep_borehole_identity(kind, child_key):
    cfg = pile.default_config(kind)
    cfg["seismic"]["enabled"] = False
    cfg["boreholes"] = [
        {"name": "BH: West", "soil_profile": copy.deepcopy(cfg["soil_profile"])},
        {"name": "BH-East", "soil_profile": copy.deepcopy(cfg["soil_profile"])},
    ]
    analysis = pile.analyse(cfg, with_length=False)
    keys = available_figures(analysis)
    assert all(key.startswith(("log0:", "log1:")) for key in keys)
    assert f"log0:{child_key}" in keys and f"log1:{child_key}" in keys
    fig = Figure(figsize=(10, 7))
    Plotter(analysis, "en", "dark").draw(f"log0:{child_key}", fig)
    assert any("BH: West" in text.get_text() for text in fig.texts)
    assert not any("BH-East" in text.get_text() for text in fig.texts)
    with pytest.raises(ValueError):
        Plotter(analysis).draw(child_key, Figure())


def test_seismic_plot_exposes_group_failure_in_both_languages():
    cfg = pile.default_config("bored")
    cfg["loading"]["Q"] = 100.0
    cfg["seismic"].update(V=24709.080608388136, M_B=0.0, M_L=0.0)
    analysis = pile.analyse(cfg, with_length=False)
    assert "Group compression: u = 1.22 — NOT OK" in _draw(analysis, "seismic").axes[1].get_title()
    assert "Grup basıncı: u = 1.22 — UYGUN DEĞİL" in \
        _draw(analysis, "seismic", "tr").axes[1].get_title()


# ------------------------------------------------------------------ screen texts

def test_screen_texts_follow_the_language():
    analysis = pile.analyse(envelope_config())
    en, tr = summary.borehole_text(analysis, "en"), summary.borehole_text(analysis, "tr")
    assert "BOREHOLE ENVELOPE" in en and "SONDAJ ZARFI" in tr
    for check in analysis.results["checks"].values():
        assert check["governing_borehole"] in tr


def test_skipping_the_length_search_is_not_reported_as_a_failed_search():
    single = pile.analyse(pile.default_config("bored"), with_length=False)
    text = summary.results_text(single, "en")
    assert "An individual length search was not requested" in text
    assert "No whole-metre length" not in text


def test_dry_profile_text_does_not_print_an_infinite_water_depth():
    cfg = pile.default_config("bored")
    cfg["groundwater"]["depth"] = None
    text = summary.results_text(pile.analyse(cfg, with_length=False), "tr")
    assert "kuru zemin" in text and "Su tablası inf" not in text


def test_every_text_exists_in_both_languages_with_the_same_placeholders():
    en, tr = TRANSLATIONS["en"], TRANSLATIONS["tr"]
    assert set(en) == set(tr)
    for key in en:
        assert set(re.findall(r"\{(\w+)", en[key])) == set(re.findall(r"\{(\w+)", tr[key])), key


def test_socket_side_only_presentation_uses_active_settlement_model(socket):
    st = socket.results["settlement"]
    assert st["method"] == "rw_side"
    assert st["s"] == pytest.approx(st["rw_side"]["total"])
    assert st["s"] != pytest.approx(st["rw"]["total"])

    head = summary.socket_headline(socket, "en")
    assert f"s = {1000 * st['s']:.1f} mm" in head
    cards = {c["key"]: c for c in summary.socket_cards(socket, "en")}
    assert "0 %" in cards["socket_settlement"]["sub"]

    fig = _draw(socket, "socket_settlement")
    texts = [t.get_text() for t in fig.axes[0].texts]
    assert any(f"{1000 * st['s']:.1f} mm" in text for text in texts)

    html = report.build_html({}, analysis=socket)
    cap = socket.results["checks"]["capacity"]
    assert (f"<tr><td>Capacity Q / Qall</td><td>{cap['actual']:,.0f} kN</td>"
            f"<td>≤ {cap['allowable']:,.0f} kN</td>") in html


def test_section_plot_draws_full_two_to_one_raft_spread():
    analysis = pile.analyse(pile.default_config("bored"), with_length=False)
    fig = _draw(analysis, "section")
    ax = fig.axes[0]
    raft = analysis.results["settlement"]["raft"]["z_raft"]
    Bg = analysis.results["settlement"]["Bg"]
    # Find the right dashed spread line starting at (+Bg/2, raft).
    spread_lines = [
        line for line in ax.lines
        if line.get_linestyle() == "--" and len(line.get_xdata()) == 2
        and math.isclose(line.get_xdata()[0], Bg / 2, rel_tol=1e-6)
        and math.isclose(line.get_ydata()[0], raft, rel_tol=1e-6)
    ]
    assert len(spread_lines) == 1
    xs, ys = spread_lines[0].get_xdata(), spread_lines[0].get_ydata()
    depth = ys[1] - ys[0]
    assert xs[1] - xs[0] == pytest.approx(depth / analysis.spread)
