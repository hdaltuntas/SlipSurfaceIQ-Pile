"""Borehole envelopes and design optimisation for the desktop application.

The calculations are `slipsurface.pile.analysis` (independent borehole logs
and the conservative envelope of their checks) and `slipsurface.pile.optimizer`
(the whole-metre length / length–diameter cost search). This module is their
side of the interface:

    schema parts         the "Boreholes" and "Optimisation" tabs
    read_boreholes       flat table rows -> engine ``boreholes`` logs
    design_config        flat interface values -> engine configuration
    borehole_payload     a BoreholeAnalysis as cards, tables and text
    optimisation_payload an optimisation result as cards, tables and text

Every label here is bilingual (Turkish / English); the calculation report is
always in English (`slipsurface.pile.report`).
"""

from __future__ import annotations

import copy
import math
from typing import Any, Dict, List, Optional

from . import forms, summary
from .config import BEHAVIOURS, DEFAULT_CONFIG

#: Flat keys of the optimisation inputs and their defaults
OPT_DEFAULTS = {
    "opt_mode": "length",
    "opt_use_boreholes": False,
    "opt_L_min": 5.0,
    "opt_L_max": 40.0,
    "opt_D_min": 0.4,
    "opt_D_max": 1.5,
    "opt_cost_a": 1.0,
    "opt_cost_b": 0.1,
}

OPT_MODES = ("length", "cost")

_TEXT = {
    "tab_boreholes": ("Sondajlar", "Boreholes"),
    "tab_optimizer": ("Optimizasyon", "Optimisation"),
    "group_boreholes": ("Sondaj logları", "Borehole logs"),
    "boreholes_note": (
        "Her sondaj logu ayrı analiz edilir; katman özellikleri loglar arasında "
        "ortalanmaz. Ortak kazık geometrisi her logda her kontrolü sağlamalıdır. "
        "Aşağıdaki tabloda her logun yeraltı suyu derinliğini, ikinci tabloda "
        "katmanlarını (Sondaj sütunu ile) girin. Kazık, yük, grup ve analiz "
        "ayarları diğer sekmelerden alınır.",
        "Each borehole log is analysed on its own; layer properties are never "
        "pooled between logs. A common pile geometry must pass every check in "
        "every log. Enter each log's groundwater depth in the first table and its "
        "layers (with the Borehole column) in the second. Pile, loading, group and "
        "analysis settings come from the other tabs."),
    "logs_note": ("Sondaj logları: ad ve yeraltı suyu derinliği (Kuru işaretliyse su yok).",
                  "Borehole logs: name and groundwater depth (Dry = no water table)."),
    "layers_note": ("Sondaj katmanları: yukarıdan aşağıya, her satır bir loga aittir.",
                    "Borehole layers: top to bottom, each row belongs to one log."),
    "col_borehole": ("Sondaj", "Borehole"),
    "col_water": ("YASS derinliği (m)", "Water depth (m)"),
    "col_dry": ("Kuru", "Dry"),
    "group_optimizer": ("Tasarım optimizasyonu", "Design optimisation"),
    "optimizer_note": (
        "Boy araması: sınırlar içinde tüm aktif kontrolleri sağlayan en kısa tam "
        "metre boy. Maliyet araması: tam metre boy ve sürekli çap ile "
        "a·L·D² + b·L maliyetini en aza indirir (diferansiyel evrim). "
        "Kaya soketli kazıklar için kullanılmaz.",
        "Length search: the shortest whole-metre length within the bounds that "
        "passes every active check. Cost search: minimises a·L·D² + b·L with a "
        "whole-metre length and a continuous diameter (differential evolution). "
        "Not for rock-socketed piles."),
    "opt_mode": ("Arama türü", "Search"),
    "opt_mode_length": ("En kısa güvenli boy", "Shortest safe length"),
    "opt_mode_cost": ("En düşük maliyet (boy + çap)", "Lowest cost (length + diameter)"),
    "opt_use_boreholes": ("Sondaj zarfına göre", "Against the borehole envelope"),
    "opt_L_min": ("En küçük boy Lmin", "Minimum length Lmin"),
    "opt_L_max": ("En büyük boy Lmax", "Maximum length Lmax"),
    "opt_D_min": ("En küçük çap Dmin", "Minimum diameter Dmin"),
    "opt_D_max": ("En büyük çap Dmax", "Maximum diameter Dmax"),
    "opt_cost_a": ("Maliyet katsayısı a (·L·D²)", "Cost coefficient a (·L·D²)"),
    "opt_cost_b": ("Maliyet katsayısı b (·L)", "Cost coefficient b (·L)"),
    # results
    "ok": ("UYGUN", "OK"), "bad": ("UYGUN DEĞİL", "NOT OK"), "na": ("—", "N/A"),
    "card_status": ("Zarf durumu", "Envelope status"),
    "card_governing": ("Belirleyici kontrol", "Governing check"),
    "card_utilisation": ("En büyük kullanım oranı", "Largest utilisation"),
    "card_common_length": ("Önerilen ortak boy", "Recommended common length"),
    "card_logs": ("Sondaj sayısı", "Boreholes"),
    "card_none": ("Bulunamadı", "None found"),
    "head_check": ("Kontrol", "Check"),
    "head_actual": ("Değer", "Actual"),
    "head_allowable": ("Sınır", "Limit"),
    "head_util": ("Kullanım", "Utilisation"),
    "head_status": ("Durum", "Status"),
    "head_log": ("Belirleyici sondaj", "Governing borehole"),
    "head_borehole": ("Sondaj", "Borehole"),
    "head_water": ("YASS (m)", "Water (m)"),
    "head_depth": ("Profil derinliği (m)", "Profile depth (m)"),
    "table_envelope": ("Zarf kontrolleri (her kontrolün en elverişsiz logu)",
                       "Envelope checks (the least favourable log of each check)"),
    "table_logs": ("Sondaj bazında sonuçlar", "Results by borehole"),
    "headline_boreholes": ("{n} sondaj, L = {L:.2f} m: {status}. Belirleyici: {check} ({log}).",
                           "{n} boreholes, L = {L:.2f} m: {status}. Governing: {check} ({log})."),
    "headline_length": ("Önerilen ortak boy: {L}.", "Recommended common length: {L}."),
    "card_best_L": ("Optimum boy L", "Optimum length L"),
    "card_best_D": ("Optimum çap D", "Optimum diameter D"),
    "card_cost": ("Maliyet a·L·D² + b·L", "Cost a·L·D² + b·L"),
    "card_feasible": ("Tüm kontroller", "All checks"),
    "card_evals": ("Değerlendirme sayısı", "Evaluations"),
    "headline_opt_ok": ("Uygun tasarım: L = {L:.0f} m, D = {D:.3f} m.",
                        "Feasible design: L = {L:.0f} m, D = {D:.3f} m."),
    "headline_opt_bad": ("Sınırlar içinde uygun tasarım bulunamadı (en iyi deneme: "
                         "L = {L:.0f} m, D = {D:.3f} m).",
                         "No feasible design within the bounds (best trial: "
                         "L = {L:.0f} m, D = {D:.3f} m)."),
    "opt_not_found": ("Sınırlar ve arama bütçesi içinde uygun tasarım bulunamadı.",
                      "No feasible design within the bounds and the search budget."),
    "table_opt": ("Optimum tasarımdaki kontroller", "Checks at the optimum design"),
    "err_no_logs": ("Sondaj tablosunda katmanı olan en az bir log gerekli.",
                    "At least one borehole log with layers is required."),
    "err_socket": ("Optimizasyon kaya soketli kazıklar için kullanılamaz.",
                   "The optimisation does not support rock-socketed piles."),
    "err_unknown_log": ("Katman satırı tanımsız sondaja ait: {name}",
                        "A layer row belongs to an undefined borehole: {name}"),
    "fig_section": ("kesit", "section"),
}

def t(lang: str, key: str, **params) -> str:
    tr, en = _TEXT[key]
    text = tr if lang == "tr" else en
    return text.format(**params) if params else text


def check_label(lang: str, key: Optional[str]) -> str:
    from .i18n import TRANSLATIONS
    from .summary import check_label as label
    return label(TRANSLATIONS.get(lang, TRANSLATIONS["en"]), key)


# --------------------------------------------------------------------------- #
#  Schema
# --------------------------------------------------------------------------- #

def _field(key, kind, default, lang, unit="", lo=None, hi=None, dec=2, step=None,
           options=None, when=None):
    item = {"key": key, "label": t(lang, key), "kind": kind, "default": default,
            "decimals": dec}
    if unit:
        item["unit"] = unit
    if lo is not None:
        item["min"] = lo
    if hi is not None:
        item["max"] = hi
    if step is not None:
        item["step"] = step
    if options:
        item["options"] = options
    if when:
        item["when"] = when
    return item


def borehole_log_columns(lang: str = "en") -> List[dict]:
    return [
        {"key": "name", "label": t(lang, "col_borehole"), "kind": "text"},
        {"key": "water_depth", "label": t(lang, "col_water"), "kind": "number"},
        {"key": "dry", "label": t(lang, "col_dry"), "kind": "check"},
    ]


def borehole_layer_columns(lang: str = "en") -> List[dict]:
    return ([{"key": "borehole", "label": t(lang, "col_borehole"), "kind": "text"}]
            + forms.soil_columns(lang))


def default_logs() -> List[dict]:
    return [{"name": "SK-1", "water_depth": 2.0, "dry": False},
            {"name": "SK-2", "water_depth": 3.5, "dry": False}]


def default_layers() -> List[dict]:
    """Two logs of the starter profile; SK-2 has a thicker soft clay."""
    rows = []
    for name, extra in (("SK-1", 0.0), ("SK-2", 2.0)):
        for layer in DEFAULT_CONFIG["soil_profile"]:
            row = {"borehole": name, **copy.deepcopy(layer)}
            if layer["behaviour"] == "cohesive" and layer is DEFAULT_CONFIG["soil_profile"][1]:
                row["thickness"] = layer["thickness"] + extra
            rows.append(row)
    return rows


def borehole_section(lang: str = "en") -> dict:
    return {
        "groups": [{"title": t(lang, "group_boreholes"), "fields": [],
                    "note": t(lang, "boreholes_note")}],
        "tables": [
            {"key": "borehole_logs", "columns": borehole_log_columns(lang),
             "rows": default_logs(), "note": t(lang, "logs_note")},
            {"key": "borehole_layers", "columns": borehole_layer_columns(lang),
             "rows": default_layers(), "note": t(lang, "layers_note")},
        ],
    }


def optimizer_section(lang: str = "en") -> dict:
    cost = [{"key": "opt_mode", "in": ["cost"]}]
    modes = [{"value": m, "label": t(lang, f"opt_mode_{m}")} for m in OPT_MODES]
    d = OPT_DEFAULTS
    return {"groups": [{
        "title": t(lang, "group_optimizer"),
        "note": t(lang, "optimizer_note"),
        "fields": [
            _field("opt_mode", "select", d["opt_mode"], lang, options=modes),
            _field("opt_use_boreholes", "check", d["opt_use_boreholes"], lang),
            _field("opt_L_min", "number", d["opt_L_min"], lang, "m", 1, 200, 1, 1),
            _field("opt_L_max", "number", d["opt_L_max"], lang, "m", 1, 200, 1, 1),
            _field("opt_D_min", "number", d["opt_D_min"], lang, "m", 0.1, 5, 2, 0.05, when=cost),
            _field("opt_D_max", "number", d["opt_D_max"], lang, "m", 0.1, 5, 2, 0.05, when=cost),
            _field("opt_cost_a", "number", d["opt_cost_a"], lang, "", 0, 1e9, 3, 0.1, when=cost),
            _field("opt_cost_b", "number", d["opt_cost_b"], lang, "", 0, 1e9, 3, 0.01, when=cost),
        ],
    }]}


def defaults() -> Dict[str, Any]:
    return {**OPT_DEFAULTS, "borehole_logs": default_logs(),
            "borehole_layers": default_layers()}


# --------------------------------------------------------------------------- #
#  Readers
# --------------------------------------------------------------------------- #

def read_boreholes(values: dict, lang: str = "en") -> List[dict]:
    """Engine ``boreholes`` logs from the two tables (logs without layers dropped).

    Log-specific rock properties are not editable in the tables, so a project
    loaded from a file keeps them in ``borehole_sockets`` and they are attached
    again here by borehole name.
    """
    from .project import BOREHOLE_SOCKET_KEYS

    sockets = values.get("borehole_sockets") or {}
    logs = []
    names = []
    for row in values.get("borehole_logs") or []:
        name = str(row.get("name") or "").strip()
        if not name or name in names:
            continue
        names.append(name)
        dry = bool(row.get("dry"))
        try:
            depth = float(row.get("water_depth") or 0.0)
        except (TypeError, ValueError):
            depth = 0.0
        logs.append({"name": name, "groundwater": {"depth": None if dry else depth},
                     "rows": []})
    by_name = {log["name"]: log for log in logs}
    for row in values.get("borehole_layers") or []:
        name = str(row.get("borehole") or "").strip()
        if not name:
            continue
        if name not in by_name:
            raise ValueError(t(lang, "err_unknown_log", name=name))
        by_name[name]["rows"].append(row)
    out = []
    for log in logs:
        profile = forms.read_soil_profile({"soil_profile": log["rows"]})
        if profile:
            clean = {"name": log["name"], "soil_profile": profile,
                     "groundwater": log["groundwater"]}
            socket = sockets.get(log["name"])
            if isinstance(socket, dict):
                kept = {key: socket[key] for key in BOREHOLE_SOCKET_KEYS if key in socket}
                if kept:
                    clean["socket"] = kept
            out.append(clean)
    return out


def design_config(values: dict, with_boreholes: bool, lang: str = "en") -> Dict[str, Any]:
    """The engine configuration, optionally with the borehole logs."""
    cfg = forms.to_config(values)
    gamma_water = cfg["groundwater"].get("gamma_water")
    if with_boreholes:
        logs = read_boreholes(values, lang)
        if not logs:
            raise ValueError(t(lang, "err_no_logs"))
        for log in logs:
            if gamma_water is not None:
                log["groundwater"]["gamma_water"] = gamma_water
        cfg["boreholes"] = logs
    return cfg


def boreholes_to_rows(logs: list) -> tuple:
    """Engine ``boreholes`` (from a project file) back to the two tables."""
    log_rows, layer_rows = [], []
    base = DEFAULT_CONFIG["soil_profile"][0]
    for index, log in enumerate(logs or []):
        if not isinstance(log, dict):
            continue
        name = str(log.get("name") or f"BH-{index + 1}")
        depth = (log.get("groundwater") or {}).get("depth", None)
        log_rows.append({"name": name, "water_depth": 0.0 if depth is None else float(depth),
                         "dry": depth is None})
        for layer in log.get("soil_profile") or []:
            if isinstance(layer, dict):
                layer_rows.append({"borehole": name, **base, **layer})
    return log_rows, layer_rows


def borehole_sockets(logs: list) -> Dict[str, dict]:
    """The per-log rock properties of engine ``boreholes``, by borehole name."""
    sockets = {}
    for log in logs or []:
        if not isinstance(log, dict) or not isinstance(log.get("socket"), dict):
            continue
        name = str(log.get("name") or "").strip()
        if name:
            sockets[name] = copy.deepcopy(log["socket"])
    return sockets


def project_block(values: dict) -> Dict[str, Any]:
    """The extra project-file content: borehole logs and optimisation settings."""
    block: Dict[str, Any] = {"optimizer": {key[4:]: values.get(key, default)
                                           for key, default in OPT_DEFAULTS.items()}}
    try:
        logs = read_boreholes(values)
    except ValueError:
        logs = []
    if logs:
        block["boreholes"] = logs
    return block


def check_project_block(data: dict) -> None:
    """Validate the optimisation settings of a project file.

    Invalid values are refused rather than silently replaced by the defaults
    when the interface later reads them.
    """
    optimizer = data.get("optimizer")
    if optimizer is None:
        return
    if not isinstance(optimizer, dict):
        raise ValueError("optimizer: must be an object")
    allowed = {key[4:] for key in OPT_DEFAULTS}
    extra = set(optimizer) - allowed
    if extra:
        raise ValueError(f"optimizer: unknown field(s): {', '.join(sorted(extra))}")
    if "mode" in optimizer and optimizer["mode"] not in OPT_MODES:
        raise ValueError(f"optimizer.mode: must be one of {', '.join(OPT_MODES)}")
    if "use_boreholes" in optimizer and not isinstance(optimizer["use_boreholes"], bool) \
            and optimizer["use_boreholes"] not in (0, 1):
        raise ValueError("optimizer.use_boreholes: must be true or false")
    for key in ("L_min", "L_max", "D_min", "D_max", "cost_a", "cost_b"):
        if key not in optimizer:
            continue
        value = optimizer[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            raise ValueError(f"optimizer.{key}: must be a finite number")
    L_min = optimizer.get("L_min", OPT_DEFAULTS["opt_L_min"])
    L_max = optimizer.get("L_max", OPT_DEFAULTS["opt_L_max"])
    D_min = optimizer.get("D_min", OPT_DEFAULTS["opt_D_min"])
    D_max = optimizer.get("D_max", OPT_DEFAULTS["opt_D_max"])
    if L_min <= 0 or L_max <= 0 or L_min > L_max:
        raise ValueError("optimizer: the length bounds must satisfy 0 < L_min <= L_max")
    if D_min <= 0 or D_max <= 0 or D_min > D_max:
        raise ValueError("optimizer: the diameter bounds must satisfy 0 < D_min <= D_max")
    for key in ("cost_a", "cost_b"):
        if optimizer.get(key, OPT_DEFAULTS[f"opt_{key}"]) < 0:
            raise ValueError(f"optimizer.{key}: must not be negative")


def read_project_block(data: dict, values: dict) -> dict:
    out = dict(values)
    boreholes = data.get("boreholes")
    if isinstance(boreholes, list) and boreholes:
        out["borehole_logs"], out["borehole_layers"] = boreholes_to_rows(boreholes)
        sockets = borehole_sockets(boreholes)
        if sockets:
            out["borehole_sockets"] = sockets
        else:
            out.pop("borehole_sockets", None)
    optimizer = data.get("optimizer")
    if isinstance(optimizer, dict):
        for key in OPT_DEFAULTS:
            if key[4:] in optimizer:
                out[key] = optimizer[key[4:]]
    return out


def option(values: dict, key: str):
    value = values.get(key, OPT_DEFAULTS[key])
    if key == "opt_mode":
        return value if value in OPT_MODES else OPT_DEFAULTS[key]
    if key == "opt_use_boreholes":
        return bool(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return OPT_DEFAULTS[key]


# --------------------------------------------------------------------------- #
#  Payloads
# --------------------------------------------------------------------------- #

def _num(value, nd=2) -> str:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return "—"
    return f"{value:,.{nd}f}" if math.isfinite(value) else "—"


def _status(lang: str, status: str) -> tuple:
    if status == "N/A":
        return t(lang, "na"), "na"
    return (t(lang, "ok"), "ok") if status == "OK" else (t(lang, "bad"), "bad")


def _check_rows(lang: str, checks: dict, with_log: bool) -> List[dict]:
    rows = []
    for key, check in checks.items():
        text, state = _status(lang, check.get("status", "NOT OK"))
        cells = [check_label(lang, key), _num(check.get("actual")),
                 _num(check.get("allowable")), _num(check.get("utilisation"), 3), text]
        states = ["", "", "", state, state]
        if with_log:
            cells.append(check.get("governing_borehole") or "—")
            states.append("")
        rows.append({"cells": cells, "states": states, "primary": False})
    return rows


def _check_columns(lang: str, with_log: bool) -> List[str]:
    columns = [t(lang, "head_check"), t(lang, "head_actual"), t(lang, "head_allowable"),
               t(lang, "head_util"), t(lang, "head_status")]
    return columns + [t(lang, "head_log")] if with_log else columns


def figure_labels(analysis, lang: str, base_labels: dict) -> Dict[str, str]:
    """Readable names of the engine's figure keys (``log0:section`` …)."""
    from .plotting import available_figures
    names = list(getattr(analysis, "analyses", {}) or {})
    labels = {}
    for key in available_figures(analysis):
        if ":" in key and key.startswith("log"):
            prefix, child = key.split(":", 1)
            index = int(prefix[3:])
            name = names[index] if index < len(names) else prefix
            labels[key] = f"{name} · {base_labels.get(child, child)}"
        else:
            labels[key] = base_labels.get(key, key)
    return labels


def _warnings(items, lang: str = "en") -> List[str]:
    from .i18n import warning_text
    out = []
    for item in items or []:
        try:
            out.append(warning_text(lang, item))
        except (KeyError, TypeError, ValueError, IndexError):
            out.append(str(item))
    return out


def borehole_payload(analysis, lang: str, base_labels: dict) -> dict:
    from .plotting import available_figures

    res = analysis.results
    checks = res["checks"]
    status_text, state = _status(lang, res["status"])
    length = res.get("required_length", float("nan"))
    has_length = isinstance(length, (int, float)) and math.isfinite(length)
    cards = [
        {"key": "status", "title": t(lang, "card_status"), "value": status_text,
         "sub": f"L = {res['L']:.2f} m · D = {res['D']:.2f} m", "state": state},
        {"key": "governing", "title": t(lang, "card_governing"),
         "value": check_label(lang, res.get("governing_check")),
         "sub": res.get("governing_borehole") or "—"},
        {"key": "utilisation", "title": t(lang, "card_utilisation"),
         "value": _num(res.get("utilisation"), 3), "sub": "",
         "state": "ok" if res["status"] == "OK" else "bad"},
        {"key": "length", "title": t(lang, "card_common_length"),
         "value": f"{length:.0f} m" if has_length else t(lang, "card_none"),
         "sub": (f"{check_label(lang, res.get('design_governing_check'))} · "
                 f"{res.get('design_governing_borehole') or '—'}") if has_length else "",
         "state": "" if has_length else "na"},
        {"key": "logs", "title": t(lang, "card_logs"), "value": str(len(analysis.analyses)),
         "sub": ", ".join(analysis.analyses)},
    ]
    log_rows = []
    for name, child in analysis.analyses.items():
        checks_child = child.results.get("checks") or {}
        if "status" in child.results:
            raw_status = child.results["status"]
        elif checks_child:
            raw_status = ("OK" if all(c.get("status") in ("OK", "N/A")
                                      for c in checks_child.values()) else "NOT OK")
        else:
            raw_status = None
        child_status, child_state = _status(lang, raw_status) if raw_status else ("—", "")
        worst = max((c.get("utilisation", 0.0) for c in checks_child.values()
                     if c.get("status") != "N/A" and isinstance(c.get("utilisation"), (int, float))),
                    default=float("nan"))
        if hasattr(child, "profile"):
            zw = child.profile.zw
            depth = child.profile.depth
        else:
            zw = child.zw
            depth = child.rock_depth + child.results.get("Ls_check", 0.0)
        log_rows.append({"cells": [name, _num(zw) if math.isfinite(zw) else "—",
                                   _num(depth), _num(worst, 3), child_status],
                         "states": ["", "", "", child_state, child_state], "primary": False})
    tables = [
        {"title": t(lang, "table_envelope"), "columns": _check_columns(lang, True),
         "rows": _check_rows(lang, checks, True)},
        {"title": t(lang, "table_logs"),
         "columns": [t(lang, "head_borehole"), t(lang, "head_water"), t(lang, "head_depth"),
                     t(lang, "head_util"), t(lang, "head_status")],
         "rows": log_rows},
    ]
    headline = t(lang, "headline_boreholes", n=len(analysis.analyses), L=res["L"],
                 status=status_text, check=check_label(lang, res.get("governing_check")),
                 log=res.get("governing_borehole") or "—")
    headline += " " + t(lang, "headline_length",
                        L=f"{length:.0f} m" if has_length else t(lang, "card_none"))
    return {
        "ok": True, "cards": cards, "tables": tables, "headline": headline,
        "text": summary.borehole_text(analysis, lang),
        "warnings": _warnings(res.get("warnings"), lang),
        "figures": available_figures(analysis),
        "figure_labels": figure_labels(analysis, lang, base_labels),
        "required_length": length,
    }


def optimisation_payload(outcome: dict, analysis, mode: str, lang: str,
                         base_labels: dict) -> dict:
    from .plotting import available_figures

    best_L = outcome["best_L"]
    best_D = outcome.get("best_D", analysis.config["pile"]["D"] if analysis else float("nan"))
    feasible = bool(outcome.get("feasible"))
    status_text, state = _status(lang, "OK" if feasible else "NOT OK")
    checks = (outcome.get("best_results") or {}).get("checks") or {}
    cards = [
        {"key": "best_L", "title": t(lang, "card_best_L"), "value": f"{best_L:.0f} m",
         "sub": "", "state": state},
        {"key": "best_D", "title": t(lang, "card_best_D"), "value": f"{best_D:.3f} m",
         "sub": "" if mode == "cost" else t(lang, "opt_mode_length")},
        {"key": "feasible", "title": t(lang, "card_feasible"), "value": status_text,
         "sub": "" if feasible else t(lang, "opt_not_found"), "state": state},
        {"key": "evals", "title": t(lang, "card_evals"), "value": str(outcome.get("nfev", "—")),
         "sub": ""},
    ]
    if mode == "cost":
        cards.insert(2, {"key": "cost", "title": t(lang, "card_cost"),
                         "value": _num(outcome.get("best_cost"), 3), "sub": ""})
    envelope = bool(analysis is not None and analysis.results.get("envelope"))
    tables = [{"title": t(lang, "table_opt"), "columns": _check_columns(lang, envelope),
               "rows": _check_rows(lang, checks, envelope)}] if checks else []
    headline = t(lang, "headline_opt_ok" if feasible else "headline_opt_bad", L=best_L, D=best_D)
    lines = [headline, "",
             f"{t(lang, 'opt_mode')}: {t(lang, f'opt_mode_{mode}')}",
             f"{t(lang, 'card_evals')}: {outcome.get('nfev', '—')}"]
    if mode == "cost":
        lines.append(f"{t(lang, 'card_cost')}: {_num(outcome.get('best_cost'), 3)}")
    if analysis is not None:
        lines.append("")
        lines.append(summary.borehole_text(analysis, lang) if envelope
                     else summary.results_text(analysis, lang))
    return {
        "ok": True, "cards": cards, "tables": tables, "headline": headline,
        "text": "\n".join(lines),
        "warnings": [] if feasible else [t(lang, "opt_not_found")],
        "figures": available_figures(analysis) if analysis is not None else [],
        "figure_labels": figure_labels(analysis, lang, base_labels) if analysis is not None
        else {},
        "best_L": best_L, "best_D": best_D, "feasible": feasible,
    }


__all__ = ["OPT_DEFAULTS", "borehole_section", "optimizer_section", "defaults",
           "read_boreholes", "design_config", "project_block", "read_project_block",
           "borehole_payload", "optimisation_payload", "BEHAVIOURS"]
