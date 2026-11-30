"""Every part of the program — window, command line, library — uses the same engine and presentation modules."""
import pkgutil

import slipsurface.pile as pile
from slipsurface.pile import design_forms, engine, forms, socket, study
from slipsurface.pile.session import Session


def test_one_package_one_copy_of_every_module():
    names = [module.name for module in pkgutil.walk_packages(pile.__path__)]
    assert names.count("engine") == 1
    assert not any(name.startswith("design.") or name == "design" for name in names)
    for presenter in ("summary", "plotting", "report", "render"):
        assert names.count(presenter) == 1


def test_the_interface_and_the_library_share_the_engine_classes():
    assert pile.PileAnalysis is engine.PileAnalysis
    assert pile.SocketAnalysis is socket.SocketAnalysis
    assert study.PileAnalysis is engine.PileAnalysis
    session = Session()
    values = session.meta()["defaults"]
    session.analyse(values)
    session.analyse_socket(values)
    session.analyse_boreholes(values)
    assert type(session.analysis) is engine.PileAnalysis
    assert type(session.socket) is socket.SocketAnalysis
    for child in session.boreholes.analyses.values():
        assert type(child) is engine.PileAnalysis


def test_the_form_and_the_library_give_the_same_result():
    values = Session().meta()["defaults"]
    cfg = forms.to_config(values)
    by_form = Session().analyse(values)
    by_library = pile.analyse(cfg)
    assert by_form["FS"] == by_library.results["FS"]
    assert by_form["required_length"] == by_library.results["required_length"]
    assert float(by_form["required_length"]).is_integer()
    envelope = pile.analyse(design_forms.design_config(values, True))
    assert envelope.results["envelope"]


def test_socket_inputs_of_the_engine_are_on_the_form():
    values = Session().meta()["defaults"]
    assert values["min_ratio"] == 3.0
    assert values["overburden_friction"] == "none"
    with_soil = Session().analyse_socket(dict(values, overburden_friction="soil"))
    without = Session().analyse_socket(values)
    assert with_soil["cards"][3]["value"] != without["cards"][3]["value"]
    assert any(card["key"] == "socket_min_length" for card in without["cards"])
