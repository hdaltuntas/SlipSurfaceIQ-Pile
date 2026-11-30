"""The command line runs project files without a display."""
import json

from slipsurface.pile import cli, forms


def test_example_and_run(tmp_path, capsys):
    project = tmp_path / "project.json"
    assert cli.main(["example", "-o", str(project)]) == 0
    assert json.loads(project.read_text(encoding="utf-8"))
    assert cli.main(["run", str(project)]) == 0
    assert capsys.readouterr().out.strip()


def test_defaults_are_complete():
    assert forms.defaults()["soil_profile"]


def test_boreholes_and_optimize_commands(tmp_path, capsys):
    project = tmp_path / "project.json"
    assert cli.main(["example", "-o", str(project)]) == 0
    assert cli.main(["boreholes", str(project)]) == 0
    assert "SK-2" in capsys.readouterr().out
    report = tmp_path / "opt.pdf"
    assert cli.main(["optimize", str(project), "--cost", "-o", str(report)]) == 0
    assert report.read_bytes()[:4] == b"%PDF"


def test_spt_command(tmp_path, capsys):
    project = tmp_path / "project.json"
    assert cli.main(["example", "-o", str(project)]) == 0
    report = tmp_path / "spt.pdf"
    assert cli.main(["spt", str(project), "-o", str(report)]) == 0
    assert "Skempton" in capsys.readouterr().out
    assert report.read_bytes()[:4] == b"%PDF"
