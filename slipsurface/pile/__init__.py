"""
The calculation engine of SlipSurfaceIQ Pile, with its texts, figures and report.

It works out how much load a pile, or a group of piles, in a layered soil
profile can carry, how long it has to be and how much it settles:

    1. Stresses        — σv0, u0 and σ'v0 down the shaft, with the water table
                         (or dry ground)
    2. Shaft friction  — the α methods (API RP 2A, Kulhawy & Phoon, Sladen),
                         the β method and the λ method in clay; K·σ'v·tan δ in
                         sand, with Meyerhof's critical depth; the SPT rule
    3. Base resistance — Meyerhof, Vesić (on the mean effective stress) and
                         Janbu; 9·cu, Vesić's Nc* and Janbu's Nc* in clay
    4. Pile weight     — subtracted from the ultimate capacity, buoyant below
                         the water table
    5. Group action    — the efficiency by Converse–Labarre, Los Angeles,
                         Seiler–Keeney and Feld, and block failure
    6. Settlement      — a single pile (Vesić), and the group by the
                         equivalent raft (consolidation and elastic), Vesić's
                         √(Bg/D) rule and Meyerhof's SPT rule
    7. Seismic case    — axial pile forces from the vertical force and the
                         moments on a rigid cap: compression, uplift, group
    8. Required length — the shortest whole-metre pile passing every check
    9. Rock socket     — the unit side shear of every published correlation,
                         the base resistance, the socket length (at least
                         3·D), its settlement, and optionally the shaft
                         friction of the soil above the rock
   10. Boreholes       — several logs analysed separately at one geometry, the
                         least favourable log governing each check
   11. Optimisation    — the shortest safe length, or the cheapest length and
                         diameter
   12. SPT             — layers and parameters derived from SPT records and
                         the tests on their samples
   13. Studies         — parametric sweeps and reliability (sampling) studies

Package layout
--------------
  engine
    config         defaults, choice lists, figure palettes
    project        a complete, validated configuration (normalize)
    profile        the layered soil column and its stresses
    axial          unit shaft friction and base resistance, per method
    group          group efficiency and block failure
    settlement     pile and pile group settlement
    engine         the pile analysis (PileAnalysis)
    socket         the rock-socketed pile (SocketAnalysis)
    analysis       dispatch, and the borehole envelope (BoreholeAnalysis)
    optimizer      shortest safe length, cheapest length and diameter
    spt            the soil profile from SPT records
    study          parametric / reliability studies
    errors         the input error and the recorded warnings
  presentation
    i18n           every text of the program, in English and Turkish
    summary        results as text, cards and tables
    plotting, study_plots, plot_style, render   figures
    report, pdf    the calculation report, always in English: PDF, DOCX, HTML
  interface
    forms          the input schema and its readers
    design_forms   borehole and optimisation inputs and results
    spt_forms      SPT inputs and results
    session        one working session: analyses, figures, reports, project files
    cli            the command line

As a library:  from slipsurface import pile;  pile.analyse(pile.default_config())
"""

from slipsurface import APP_NAME, __version__

from .analysis import BoreholeAnalysis
from .engine import PileAnalysis, analyse
from .errors import PileError
from .optimizer import optimize_cost, optimize_length
from .project import default_config, normalize
from .socket import SocketAnalysis, analyse_socket
from .spt import SPTInvestigation, SPTProfile, derive_profile

__all__ = ["__version__", "APP_NAME", "analyse", "PileAnalysis", "BoreholeAnalysis",
           "analyse_socket", "SocketAnalysis", "default_config", "normalize",
           "optimize_length", "optimize_cost", "derive_profile", "SPTProfile",
           "SPTInvestigation", "PileError"]
