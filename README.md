# SlipSurfaceIQ Pile

Pile foundation design in a Python / PySide6 desktop application: axial
capacity, group action, settlement, rock sockets, borehole envelopes, length
and cost optimisation, and soil profiles from SPT records.

![SlipSurfaceIQ Pile](docs/screenshots/pile-desktop.png)

## Start

Requirements: Python 3.10+.

```bash
python -m pip install -r requirements.txt
python main.py
```

Options: `--lang en` (or `tr`, the default) and `--no-splash`. Installed as a
package (`python -m pip install -e .`), the program is the
`slipsurfaceiq-pile` command.

## The window

The input tabs are on the left; the summary, details and figures on the
right. The header actions run the analyses:

| Action | What it does |
| --- | --- |
| **Hesapla / Analyze** | Single pile and group: capacity, settlement, seismic case, required length |
| **Kaya soketi / Rock socket** | Rock-socketed pile: side shear, base, socket length, settlement |
| **Sondaj zarfı / Borehole envelope** | Every borehole log at one geometry; each check governed by its least favourable log |
| **Optimize et / Optimise** | Shortest safe length, or the cheapest length and diameter |

The **SPT** tab derives soil layers from SPT records and copies them into the
soil layers or the borehole logs. The interface is Turkish or English and can
be switched at any time without losing inputs or results. Projects are saved
and opened as JSON; the calculation report is exported **only as PDF** and is
always in English. Its figures use the same clean, annotated style as the
window, with the governing values written beside the curves.

![Borehole envelope](docs/screenshots/pile-boreholes.png)

## Methods

- **Stresses** down the shaft, with a water table or dry ground.
- **Shaft friction:** α methods (API RP 2A, Kulhawy & Phoon, Sladen), β and λ
  methods in clay; K·σ'v·tan δ in sand with Meyerhof's critical depth; the SPT
  rule.
- **Base resistance:** Meyerhof, Vesić (Nσ* on the mean effective stress,
  USACE EM 1110-1-1905) and Janbu; 9·cu, Vesić's and Janbu's Nc* in clay.
- **Pile weight,** buoyant below the water table.
- **Group:** efficiency by Converse–Labarre, Los Angeles, Seiler–Keeney and
  Feld; block failure.
- **Settlement:** single pile (Vesić); group by the equivalent raft (load
  spreading 2·z/spread, consolidation and elastic), Vesić's √(Bg/D) rule and
  Meyerhof's SPT rule.
- **Seismic case:** axial pile forces from the vertical force and the moments
  on a rigid cap; compression, uplift, block uplift and group compression. A
  moment the pile layout cannot resist through a lever arm is an input error.
  This is not a lateral or dynamic analysis.
- **Required length:** the shortest whole-metre length passing every check,
  settlement included, each length checked on its own.
- **Rock socket:** unit side shear of every published correlation, base
  resistance, a socket at least 3·D long, settlement (Randolph & Wroth;
  Vesić), optionally the shaft friction of the soil above the rock.
- **Borehole envelope:** several logs, each with its own layers and water
  table, analysed separately — properties are never averaged between logs;
  one common whole-metre length must pass every check in every log.
- **Optimisation:** an ordered whole-metre length search, or the minimum of
  a·L·D² + b·L with an integer length and a continuous diameter
  (constrained differential evolution); against one profile or the borehole
  envelope.
- **SPT:** N60 and (N1)60 corrections, classification from USCS and
  Atterberg limits, layering of alike tests and the published correlations,
  with laboratory values taking precedence and the source of every value
  recorded.
- **Studies:** parametric sweeps and reliability (sampling) studies with
  sensitivities and the probability of failure, run from the command line.

See [Methods and validation](docs/METHODS_AND_VALIDATION.md). The supplied
project is an example; methods and assumptions need project-specific review,
and automated tests do not replace independent engineering validation.

## Project files

A project is one JSON file of format `slipsurfaceiq-pile`, version `1`: the
engine configuration plus the borehole logs, the SPT records, the
optimisation settings and the study definition. Any other format or version
is refused, as is a file whose values the engine does not accept (the reason
is shown).

## Command line

The same engine runs without a display:

```bash
python -m slipsurface.pile example -o project.json
python -m slipsurface.pile run project.json -o report.pdf
python -m slipsurface.pile socket project.json
python -m slipsurface.pile study project.json -o samples.csv
python -m slipsurface.pile spt project.json -o spt.pdf
python -m slipsurface.pile boreholes project.json -o envelope.pdf
python -m slipsurface.pile optimize project.json --cost --boreholes -o design.pdf
```

Without a command, `python -m slipsurface.pile` opens the window. Reports are
written as PDF only; `-o` names the PDF file (a `.pdf` suffix is added when
none is given).

As a library:

```python
from slipsurface import pile

cfg = pile.default_config("bored")      # or "driven", "socket"
cfg["pile"]["L"] = 18.0
result = pile.analyse(cfg)              # PileAnalysis, SocketAnalysis or BoreholeAnalysis
print(result.results["checks"])
best = pile.optimize_length(cfg, L_bounds=(5, 40))
```

## Layout

    main.py               launcher
    slipsurface/pile/     engine, texts (Turkish / English), figures, report, session, CLI
    slipsurface/desktop/  the PySide6 window, its theme and brand assets
    tests/                engine, report, interface and command-line tests

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m compileall -q main.py slipsurface
QT_QPA_PLATFORM=offscreen python -m pytest -q
ruff check main.py slipsurface tests
```

## License

Copyright © 2026 Hasan Deniz Altuntaş. Licensed under the **GNU Affero
General Public License, Version 3 only (AGPL-3.0-only)**. See [LICENSE](LICENSE),
[NOTICE](NOTICE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Third-party dependencies retain their separate licenses.
