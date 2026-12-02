"""SPT records in the interface -> the design engine's profile and back."""
import json

import pytest

from slipsurface.pile import spt_forms
from slipsurface.pile.session import Session


def values():
    return Session().meta()["defaults"]


def test_tables_become_engine_boreholes_without_empty_lab_cells():
    holes = spt_forms.read_holes(values())
    assert [hole["name"] for hole in holes] == ["SK-1", "SK-2"]
    first = holes[0]["records"][0]
    assert first == {"depth": 1.5, "N": 8.0, "uscs": "SM", "fines": 18.0}
    assert holes[0]["water_depth"] == 2.0 and holes[0]["liner"] is True


def test_a_dry_log_and_blank_optional_cells():
    v = values()
    v["spt_logs"][0]["dry"] = True
    v["spt_records"][0]["fines"] = None
    hole = spt_forms.read_holes(v)[0]
    assert "water_depth" not in hole
    assert "fines" not in hole["records"][0]


def test_records_of_an_undefined_log_or_no_records_are_refused():
    v = values()
    v["spt_records"][0]["borehole"] = "SK-9"
    with pytest.raises(ValueError):
        spt_forms.read_holes(v)
    v = values()
    v["spt_records"] = []
    with pytest.raises(ValueError):
        Session().derive_spt(v)


def test_derived_profile_keeps_laboratory_values_first():
    payload = Session(lang="en").derive_spt(values())
    assert payload["ok"] and payload["headline"].startswith("10 layers")
    assert "measured" in payload["text"]
    session = Session()
    session.derive_spt(values())
    stiff = [layer for layer in session.spt.profiles[0].layers if "CH" in layer["name"]][0]
    assert stiff["cu"] == pytest.approx(120.0) and stiff["E"] == pytest.approx(45.0)


def test_transfers_feed_the_single_profile_and_the_envelope():
    session = Session()
    soil = session.spt_transfer(values(), "soil")["values"]
    assert soil["soil_profile"] == [dict(layer) for layer in session.spt.profiles[0].layers]
    assert soil["water_depth"] == 2.0
    assert session.analyse(soil)["ok"]
    holes = session.spt_transfer(dict(values(), spt_apply_log="SK-2"), "boreholes")["values"]
    assert [log["name"] for log in holes["borehole_logs"]] == ["SK-1", "SK-2"]
    assert session.analyse_boreholes(holes)["ok"]
    picked = session.spt_transfer(dict(values(), spt_apply_log="SK-2"), "soil")["values"]
    assert picked["water_depth"] == 3.5
    with pytest.raises(ValueError):
        session.spt_transfer(dict(values(), spt_apply_log="SK-7"), "soil")


def test_spt_report_and_project_round_trip(tmp_path):
    session = Session()
    session.derive_spt(values())
    path = tmp_path / "spt.pdf"
    session.report("pdf", str(path), target="spt")
    assert path.read_bytes()[:4] == b"%PDF"
    data = json.loads(json.dumps(session.project_file(values())))
    assert len(data["spt"]["boreholes"]) == 2
    restored = session.load_project(data)["values"]
    assert spt_forms.read_holes(restored) == spt_forms.read_holes(values())


def test_dry_spt_transfer_sets_water_dry_flag():
    v = values()
    v["spt_logs"][0]["dry"] = True
    session = Session()
    moved = session.spt_transfer(v, "soil")["values"]
    assert moved["water_dry"] is True
    assert session.analyse(moved)["ok"]
    assert session.analysis.profile.zw == float("inf")
