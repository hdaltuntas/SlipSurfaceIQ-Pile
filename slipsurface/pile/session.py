"""
One working session: the inputs, the latest result of every analysis, their
figures, the report and the project file.

The desktop window and the command line drive it the same way — a flat
dictionary of inputs in, a dictionary of results (cards, tables, text) out —
so everything the interface does is testable without a display. The window
runs each call on a worker thread; the lock keeps the stored results
consistent while it does.
"""

from __future__ import annotations

import threading
from typing import Any, Dict, Optional

from . import design_forms, forms, render, report, spt_forms, study_plots, summary
from . import study as study_mod
from .engine import PileAnalysis
from .errors import PileError
from .i18n import TRANSLATIONS
from .socket import SocketAnalysis
from .study import Study

#: Languages the interface offers
LANGS = ("en", "tr")


class Session:
    """The inputs and results of one project."""

    def __init__(self, lang: str = "en", theme: str = "dark"):
        self.lock = threading.Lock()
        self.lang = lang if lang in LANGS else "en"
        self.theme = theme
        self.analysis: Optional[PileAnalysis] = None
        self.socket: Optional[SocketAnalysis] = None
        self.values: Dict[str, Any] = {}
        self.study: Optional[Study] = None
        # borehole envelope and optimisation
        self.boreholes = None
        self.optimised = None
        self.optimisation: Optional[dict] = None
        # the soil profile derived from SPT records
        self.spt = None
    # ------------------------------------------------------------------ language
    def set_language(self, lang: str) -> str:
        with self.lock:
            self.lang = lang if lang in LANGS else "en"
            return self.lang

    def set_theme(self, theme: str) -> str:
        with self.lock:
            self.theme = theme
            return self.theme

    @property
    def t(self) -> dict:
        return TRANSLATIONS.get(self.lang, TRANSLATIONS["en"])

    def _say(self, key: str, **params) -> str:
        text = self.t[key]
        return text.format(**params) if params else text

    def _explain(self, exc: Exception) -> str:
        """An input error in the user's language."""
        if isinstance(exc, PileError):
            return self.t.get(exc.key, exc.key).format(**exc.params)
        return str(exc)

    # ------------------------------------------------------------------ the form
    def meta(self) -> dict:
        """What the interface builds its form from: the schema, the defaults,
        and the figures with their names."""
        return {
            "schema": self._schema(),
            "defaults": self._defaults(),
            "figures": render.PLOT_KEYS,
            "socket_figures": render.SOCKET_PLOT_KEYS,
            "figure_labels": self._base_figure_labels(),
        }

    def _schema(self) -> dict:
        schema = forms.schema(self.lang)
        ordered = {}
        for key, part in schema.items():
            if key in ("study", "study_vars"):
                continue    # a study is defined in the project file and run from the CLI
            ordered[key] = part
            if key == "socket":
                ordered["spt"] = spt_forms.spt_section(self.lang)
                ordered["boreholes"] = design_forms.borehole_section(self.lang)
                ordered["optimizer"] = design_forms.optimizer_section(self.lang)
        return ordered

    def _defaults(self) -> dict:
        return {**forms.defaults(self.lang), **design_forms.defaults(), **spt_forms.defaults()}

    def _base_figure_labels(self) -> dict:
        return {key: self.t.get(f"fig_{key}", key)
                for key in render.PLOT_KEYS + render.SOCKET_PLOT_KEYS}

    # ================================================================== analysis
    def analyse(self, values: dict) -> dict:
        """Runs the pile analysis on the interface's values."""
        try:
            analysis = PileAnalysis(forms.to_config(values))
            analysis.run()
        except PileError as exc:
            raise ValueError(self._explain(exc)) from exc

        with self.lock:
            self.analysis = analysis
            # A study belongs to the inputs it was run on: analysing the same
            # inputs again (a change of language, which also relabels the
            # study variables) keeps it.
            if analysis.config != forms.to_config(self.values):
                self.study = None
            self.values = dict(values)

        res = analysis.results
        return {
            "ok": True,
            "cards": summary.cards(analysis, self.lang),
            "text": summary.results_text(analysis, self.lang),
            "headline": summary.headline(analysis, self.lang),
            "figures": render.available_figures(analysis),
            "warnings": summary.warnings(analysis, self.lang),
            "table": summary.method_table(analysis, self.lang),
            "Q_ult_net": res["Q_ult_net"],
            "FS": res["FS"],
            "required_length": res["required_length"],
        }

    def analyse_socket(self, values: dict) -> dict:
        """Runs the rock socket on the interface's values."""
        try:
            socket = SocketAnalysis(forms.to_config(values))
            socket.run()
        except PileError as exc:
            raise ValueError(self._explain(exc)) from exc
        with self.lock:
            self.socket = socket
        res = socket.results
        return {
            "ok": True,
            "cards": summary.socket_cards(socket, self.lang),
            "text": summary.socket_text(socket, self.lang),
            "headline": summary.socket_headline(socket, self.lang),
            "figures": list(render.SOCKET_PLOT_KEYS),
            "warnings": summary.socket_warnings(socket, self.lang),
            "table": summary.socket_table(socket, self.lang),
            "Ls_design": res["Ls_design"],
        }

    # ------------------------------------------------------------------ envelope, optimisation
    def _design_error(self, exc: Exception) -> ValueError:
        if isinstance(exc, PileError):
            return ValueError(self._explain(exc))
        return exc if isinstance(exc, ValueError) else ValueError(str(exc))

    def analyse_boreholes(self, values: dict) -> dict:
        """Analyses every borehole log separately and reports their envelope."""
        from .analysis import BoreholeAnalysis
        try:
            cfg = design_forms.design_config(values, True, self.lang)
            analysis = BoreholeAnalysis(cfg)
            analysis.run()
        except (PileError, ValueError) as exc:
            raise self._design_error(exc) from exc
        with self.lock:
            self.boreholes = analysis
            self.values = dict(values)
        return design_forms.borehole_payload(analysis, self.lang, self._base_figure_labels())

    def optimise(self, values: dict, progress=None, is_cancelled=None) -> dict:
        """The shortest safe whole-metre length, or the cheapest length and diameter."""
        from . import optimizer
        from .analysis import analyse as design_analyse
        mode = design_forms.option(values, "opt_mode")
        use_logs = design_forms.option(values, "opt_use_boreholes")
        try:
            cfg = design_forms.design_config(values, use_logs, self.lang)
            if cfg.get("pile_type") == "socket":
                raise ValueError(design_forms.t(self.lang, "err_socket"))
            search = {"mode": mode, "boreholes": use_logs,
                      "L_bounds": (design_forms.option(values, "opt_L_min"),
                                   design_forms.option(values, "opt_L_max")),
                      "D_bounds": (design_forms.option(values, "opt_D_min"),
                                   design_forms.option(values, "opt_D_max")),
                      "cost_a": design_forms.option(values, "opt_cost_a"),
                      "cost_b": design_forms.option(values, "opt_cost_b")}
            L_bounds = search["L_bounds"]
            if mode == "cost":
                outcome = optimizer.optimize_cost(
                    cfg, L_bounds=L_bounds, D_bounds=search["D_bounds"],
                    cost_a=search["cost_a"], cost_b=search["cost_b"],
                    progress=progress, is_cancelled=is_cancelled)
            else:
                outcome = optimizer.optimize_length(cfg, L_bounds=L_bounds,
                                                    progress=progress,
                                                    is_cancelled=is_cancelled)
            best = {**cfg, "pile": {**cfg["pile"], "L": outcome["best_L"]}}
            if "best_D" in outcome:
                best["pile"]["D"] = outcome["best_D"]
            try:
                analysis = design_analyse(best, with_length=False)
            except PileError:
                analysis = None
        except optimizer.Cancelled:
            raise ValueError("Cancelled") from None
        except (PileError, ValueError) as exc:
            raise self._design_error(exc) from exc
        with self.lock:
            self.optimised = analysis
            self.optimisation = {**search, "outcome": outcome}
            self.values = dict(values)
        return design_forms.optimisation_payload(outcome, analysis, mode, self.lang,
                                                 self._base_figure_labels())

    # ------------------------------------------------------------------ SPT
    def derive_spt(self, values: dict) -> dict:
        """The soil profile of every SPT borehole, with each value's source."""
        result = spt_forms.derive(values, self.lang)
        with self.lock:
            self.spt = result
            self.values = dict(values)
        return spt_forms.payload(result, self.lang)

    def spt_transfer(self, values: dict, target: str) -> dict:
        """The interface values with the derived profile(s) moved into ``target``.

        ``soil``: one log becomes the soil layers and the water table;
        ``boreholes``: every log becomes a borehole of the envelope.
        """
        result = spt_forms.derive(values, self.lang)
        with self.lock:
            self.spt = result
        if target == "soil":
            return {"ok": True, "values": spt_forms.to_soil_values(values, result, self.lang)}
        if target == "boreholes":
            return {"ok": True, "values": spt_forms.to_borehole_values(values, result)}
        raise ValueError(f"unknown SPT target: {target}")

    def _report_contents(self, target: str) -> dict:
        """What the report of one result carries."""
        from .analysis import analyse as engine_analyse
        with self.lock:
            analysis, study, socket = self.analysis, self.study, self.socket
            boreholes, optimised, optimisation = self.boreholes, self.optimised, self.optimisation
            spt, values = self.spt, dict(self.values)
        if target == "spt":
            if spt is None:
                raise ValueError(self._say("err_no_results"))
            cfg = spt.apply(design_forms.design_config(values, False, self.lang))
            return {"analysis": engine_analyse(cfg), "spt": spt}
        if target == "boreholes":
            if boreholes is None:
                raise ValueError(self._say("err_no_results"))
            return {"analysis": boreholes}
        if target == "optimizer":
            if optimised is None:
                raise ValueError(self._say("err_no_results"))
            return {"analysis": optimised, "optimisation": optimisation}
        if analysis is None and socket is None:
            raise ValueError(self._say("err_no_results"))
        study = study if (analysis is not None and study is not None and study.rows) else None
        return {"analysis": analysis, "socket": socket, "study": study}

    # ------------------------------------------------------------------ figures
    def plot(self, target: str, kind: str, output: str = "") -> bytes:
        """The requested figure as PNG."""
        if target == "study":
            with self.lock:
                study, theme = self.study, self.theme
            if study is None or not study.rows:
                raise ValueError(self.t["study_no_data"])
            outputs = study_plots.default_outputs(study)
            return render.figure_to_png(render.study_figure(
                study, kind, output or (outputs[0] if outputs else "FS"), self.lang, theme))

        if target in ("boreholes", "optimizer"):
            with self.lock:
                analysis = self.boreholes if target == "boreholes" else self.optimised
                theme = self.theme
            if analysis is None:
                raise ValueError(self._say("err_no_results"))
            return render.figure_to_png(render.analysis_figure(analysis, kind, self.lang, theme))

        if target == "socket":
            with self.lock:
                socket, theme = self.socket, self.theme
            if socket is None:
                raise ValueError(self._say("err_no_socket"))
            return render.figure_to_png(render.socket_figure(socket, kind, self.lang, theme))

        with self.lock:
            analysis, theme = self.analysis, self.theme
        if analysis is None:
            raise ValueError(self._say("err_no_results"))
        return render.figure_to_png(render.analysis_figure(analysis, kind, self.lang, theme))

    # ================================================================== study
    def run_study(self, values: dict, progress=None, is_cancelled=None) -> dict:
        """Runs the parametric / reliability study defined in the values.

        ``progress(done, total)`` is called after each sample; returning
        early through ``is_cancelled()`` keeps the samples taken so far.
        """
        spec = forms.study_spec(values)
        if not spec["variables"]:
            raise ValueError(self._say("study_no_vars"))
        try:
            cfg = forms.to_config(values)
            PileAnalysis(cfg).run(with_length=False)   # the base case must be analysable
            study = Study(cfg, forms.study_variables(values), spec["method"], spec["n"],
                          spec["seed"])
            study.run(progress=progress, is_cancelled=is_cancelled)
        except (PileError, ValueError) as exc:
            raise ValueError(self._say("study_failed", e=self._explain(exc))) from exc
        with self.lock:
            self.study = study
            self.values = dict(values)
        return {"ok": True, "method": study.method, "n": len(study.rows),
                "text": study_plots.summary_text(study, self.t)}

    def export_study(self, kind: str, path: str) -> str:
        """Writes the sampled table as CSV or XLSX and returns the path."""
        with self.lock:
            study = self.study
        if study is None or not study.rows:
            raise ValueError(self.t["study_no_data"])
        (study_mod.to_csv if kind == "csv" else study_mod.to_xlsx)(study, path)
        return path

    # ================================================================== report
    def report(self, fmt: str, path: str, target: str = "analysis") -> str:
        """Writes the calculation report (always in English) in the chosen format.

        ``target`` names the result: ``analysis`` (the pile, with the rock
        socket and the study when they were run), ``socket``, ``boreholes``,
        ``optimizer`` or ``spt``.
        """
        writer = {"pdf": report.export_pdf, "html": report.export_html,
                  "docx": report.export_docx}.get(fmt)
        if writer is None:
            raise ValueError(f"unknown report format: {fmt}")
        writer(path, **self._report_contents(target))
        return path

    # ================================================================== project files
    def project_file(self, values: dict) -> dict:
        """What `Save` downloads."""
        return {**forms.project_file(values), **design_forms.project_block(values),
                **spt_forms.project_block(values)}

    def load_project(self, data: dict) -> dict:
        """Flat interface values from a project file of this program.

        Anything but this program's format and version is refused, as is a
        configuration the engine would not accept.
        """
        try:
            config = forms.check_project(data)
        except PileError as exc:
            raise ValueError(self._say("err_bad_values", e=self._explain(exc))) from exc
        except ValueError as exc:
            raise ValueError(self._say("err_bad_file")) from exc
        try:
            forms.check_study(data.get("study"))
            design_forms.check_project_block(data)
            spt_forms.check_project_block(data)
        except (PileError, ValueError, TypeError) as exc:
            raise ValueError(self._say("err_bad_values", e=self._explain(exc))) from exc
        merged = {**data, **config}
        values = forms.from_config(merged, self._defaults())
        if "pile_type" in data:
            values["pile_type"] = config["pile_type"]
        values = design_forms.read_project_block(merged, values)
        return {"ok": True, "values": spt_forms.read_project_block(data, values)}
