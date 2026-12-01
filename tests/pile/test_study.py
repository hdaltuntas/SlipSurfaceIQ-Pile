"""Parametric and probabilistic (reliability) studies."""
import math

import numpy as np
import pytest

from slipsurface import pile
from slipsurface.pile import report, study, study_plots
from slipsurface.pile.i18n import TRANSLATIONS


def test_column_preserves_valid_zeros_and_marks_missing_as_nan():
    rows = [{"a": 0.0}, {"a": 2.5}, {"a": None}, {"a": ""}, {}]
    col = study._column(rows, "a")
    assert col[0] == 0.0
    assert col[1] == 2.5
    assert all(math.isnan(v) for v in col[2:])


def test_spearman_handles_ties_and_returns_nan_for_constant_arrays():
    x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    const = np.array([7.0, 7.0, 7.0, 7.0, 7.0])
    assert math.isnan(study.spearman(const, const))
    assert math.isnan(study.spearman(x, const))
    assert math.isnan(study.spearman(const, x))

    # Ties receive average ranks: symmetric tied arrays stay perfectly correlated.
    tied = np.array([1.0, 2.0, 2.0, 2.0, 5.0])
    assert study.spearman(tied, tied) == pytest.approx(1.0)
    assert study.spearman(tied, -tied) == pytest.approx(-1.0)


def test_reliability_counts_zero_utilisation_samples_as_safe():
    cfg = pile.default_config("bored")
    cfg["seismic"].update(enabled=True, V=8000.0, M_B=0.0, M_L=0.0)
    variables = [
        study.StudyVariable("loading.Q", "Load Q", mode="range", vmin=5000.0, vmax=12000.0),
    ]
    run = study.Study(cfg, variables, method="lhs", n=12, seed=42).run()
    # Zero tension across all samples must remain 0.0 (not dropped as NaN).
    t_stats = run.summary["stats"]["T_pile"]
    assert t_stats["n"] == 12
    assert t_stats["mean"] == 0.0
    assert t_stats["max"] == 0.0
    assert math.isnan(run.summary["spearman"]["T_pile"]["loading.Q"])

    text = study_plots.summary_text(run, TRANSLATIONS["en"])
    assert "STUDY" in text
    html = report.build_html({}, analysis=pile.analyse(cfg, with_length=False), study=run)
    assert "+nan" not in html


def test_oat_and_lhs_studies_compute_statistics_and_sensitivities():
    cfg = pile.default_config("bored")
    cfg["seismic"]["enabled"] = False
    variables = [
        study.StudyVariable("loading.Q", "Load Q", mode="dist", dist="lognormal",
                            mean=10000.0, cov=0.15, n_points=5),
        study.StudyVariable("soil_profile.1.cu", "Soft clay cu", mode="dist",
                            dist="normal", mean=35.0, cov=0.20, n_points=5),
    ]
    lhs = study.Study(cfg, variables, method="lhs", n=25, seed=7).run()
    assert lhs.summary["n_ok"] == 25
    assert lhs.summary["spearman"]["FS"]["loading.Q"] < -0.5
    assert lhs.summary["reliability"]["ls_pile"]["n"] == 25

    oat = study.Study(cfg, variables, method="oat").run()
    assert oat.summary["n_total"] == 10
    assert oat.summary["n_ok"] == 10
    assert oat.summary["spearman"] == {}
