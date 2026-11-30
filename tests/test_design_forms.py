"""The bridge between the interface values and the design engine."""
import json

import pytest

from slipsurface.pile import design_forms
from slipsurface.pile.session import Session


def values():
    return Session().meta()["defaults"]


def test_tables_become_independent_logs():
    logs = design_forms.read_boreholes(values())
    assert [log["name"] for log in logs] == ["SK-1", "SK-2"]
    assert logs[0]["groundwater"]["depth"] == 2.0
    assert sum(l["thickness"] for l in logs[1]["soil_profile"]) == \
        sum(l["thickness"] for l in logs[0]["soil_profile"]) + 2


def test_a_dry_log_has_no_water_table_and_unknown_logs_are_refused():
    v = values()
    v["borehole_logs"][0]["dry"] = True
    assert design_forms.read_boreholes(v)[0]["groundwater"]["depth"] is None
    v["borehole_layers"][0]["borehole"] = "SK-9"
    with pytest.raises(ValueError):
        design_forms.read_boreholes(v)


def test_no_layers_means_no_envelope():
    v = values()
    v["borehole_layers"] = []
    with pytest.raises(ValueError):
        Session(lang="en").analyse_boreholes(v)


def test_envelope_payload_names_the_governing_log():
    payload = Session(lang="en").analyse_boreholes(values())
    assert payload["ok"]
    assert payload["required_length"] == 21
    assert "SK-2" in payload["headline"]
    assert all(key.startswith("log") for key in payload["figures"])


def test_project_file_keeps_the_logs_in_engine_format():
    session = Session()
    data = json.loads(json.dumps(session.project_file(values())))
    assert [log["name"] for log in data["boreholes"]] == ["SK-1", "SK-2"]
    assert data["optimizer"]["mode"] == "length"
    restored = session.load_project(data)["values"]
    assert design_forms.read_boreholes(restored) == design_forms.read_boreholes(values())


def test_old_project_files_without_logs_still_open():
    session = Session()
    data = session.project_file(values())
    data.pop("boreholes")
    data.pop("optimizer")
    restored = session.load_project(data)["values"]
    assert restored["borehole_logs"] == design_forms.default_logs()
