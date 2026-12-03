"""The bridge between the interface values and the design engine."""
import copy
import json

import pytest

from slipsurface import pile
from slipsurface.pile import design_forms, forms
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


def test_borehole_payload_reports_per_log_status_and_handles_sockets():
    payload = Session(lang="en").analyse_boreholes(values())
    log_table = payload["tables"][1]
    statuses = [row["cells"][4] for row in log_table["rows"]]
    assert all(status in ("OK", "NOT OK") for status in statuses)

    cfg = pile.default_config("socket")
    cfg["boreholes"] = [
        {"name": "R-1", "soil_profile": cfg["soil_profile"], "socket": {"qu": 12.0}},
        {"name": "R-2", "soil_profile": cfg["soil_profile"], "socket": {"qu": 8.0}},
    ]
    socket_env = pile.analyse(cfg)
    socket_payload = design_forms.borehole_payload(socket_env, "en", {})
    assert len(socket_payload["tables"][1]["rows"]) == 2
    assert all(row["cells"][4] in ("OK", "NOT OK") for row in socket_payload["tables"][1]["rows"])


def test_socket_logs_and_pile_type_survive_a_project_round_trip():
    cfg = pile.default_config("socket")
    cfg["boreholes"] = [
        {"name": "BH-1", "soil_profile": copy.deepcopy(cfg["soil_profile"]),
         "groundwater": {"depth": 2.0},
         "socket": {"rock_depth": 10.0, "qu": 25.0, "RQD": 80.0}},
        {"name": "BH-2", "soil_profile": copy.deepcopy(cfg["soil_profile"]),
         "groundwater": {"depth": 3.0},
         "socket": {"rock_depth": 14.0, "qu": 18.0, "RQD": 55.0}},
    ]
    data = {"format": forms.FILE_FORMAT, "version": forms.FILE_VERSION, **cfg}
    session = Session()
    loaded = session.load_project(data)["values"]
    assert loaded["pile_type"] == "socket"
    assert loaded["borehole_sockets"]["BH-1"]["qu"] == 25.0
    assert design_forms.read_boreholes(loaded)[0]["socket"]["rock_depth"] == 10.0
    assert design_forms.design_config(loaded, True)["pile_type"] == "socket"

    saved = json.loads(json.dumps(session.project_file(loaded)))
    assert saved["pile_type"] == "socket"
    logs = {log["name"]: log for log in saved["boreholes"]}
    assert logs["BH-1"]["socket"]["qu"] == 25.0
    assert logs["BH-2"]["socket"]["rock_depth"] == 14.0


@pytest.mark.parametrize("mutate", [
    lambda data: data["boreholes"][0]["groundwater"].__setitem__("depth", "abc"),
    lambda data: data["boreholes"][0]["soil_profile"][0].__setitem__("bogus", 1),
    lambda data: data["optimizer"].__setitem__("L_min", "abc"),
    lambda data: data["optimizer"].__setitem__("mode", "nonsense"),
    lambda data: data["spt"].__setitem__("boreholes", "oops"),
    lambda data: data["spt"]["boreholes"][0]["records"][0].__setitem__("depth", "x"),
    lambda data: data["study"].__setitem__("n", "200"),
    lambda data: data["study"].__setitem__("method", "nonsense"),
])
def test_invalid_project_blocks_are_refused_instead_of_silently_replaced(mutate):
    session = Session()
    values = session.meta()["defaults"]
    values["study_variables"] = [{"path": "loading.Q", "mode": "range", "min": 1, "max": 2}]
    data = json.loads(json.dumps(session.project_file(values)))
    mutate(data)
    with pytest.raises(ValueError):
        session.load_project(data)
