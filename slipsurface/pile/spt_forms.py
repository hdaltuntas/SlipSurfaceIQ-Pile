"""SPT records -> soil profile, for the desktop application.

The interpretation itself is `slipsurface.pile.spt` (Skempton's N60
corrections, (N1)60, classification from USCS / Atterberg limits, layering
of alike tests and the published correlations, with laboratory values taking
precedence). This module is the bridge to the interface:

    spt_section       the "SPT" tab: two tables and the layering options
    read_holes        flat table rows -> engine borehole dictionaries
    derive            the derived profile(s) for the current values
    payload           a derived profile as cards, tables and text
    to_soil_values    a derived log -> the soil table and water depth
    to_borehole_values every derived log -> the borehole tables
    project_block / read_project_block   the SPT data in project files
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from . import spt as engine

SPT_DEFAULTS = {
    "spt_tolerance": 50.0,
    "spt_min_n_difference": 5.0,
    "spt_min_thickness": 1.0,
    "spt_apply_log": "",
}

_TEXT = {
    "tab": ("SPT", "SPT"),
    "group": ("SPT'den zemin profili", "Soil profile from SPT"),
    "note": (
        "Her sondaj ayrı yorumlanır: N60 = N·(ER/60)·CB·CS·CR (Skempton 1986), "
        "(N1)60 = CN·N60 (Liao & Whitman 1986). Benzer davranışlı komşu deneyler bir "
        "katmanda birleşir; laboratuvar değerleri korelasyonlara göre önceliklidir. "
        "Boş bırakılan laboratuvar hücreleri ölçülmemiş sayılır. Sonucu 'Profil üret' "
        "ile inceleyin, ardından zemin tabakalarına veya sondajlara aktarın.",
        "Each borehole is interpreted on its own: N60 = N·(ER/60)·CB·CS·CR "
        "(Skempton 1986), (N1)60 = CN·N60 (Liao & Whitman 1986). Alike adjacent tests "
        "join into one layer; laboratory values take precedence over the "
        "correlations. Empty laboratory cells count as not measured. Review the "
        "result with 'Derive profile', then transfer it to the soil layers or to "
        "the boreholes."),
    "spt_tolerance": ("N60 birleştirme toleransı", "N60 joining tolerance"),
    "spt_min_n_difference": ("En küçük N60 farkı", "Minimum N60 difference"),
    "spt_min_thickness": ("En küçük katman kalınlığı", "Minimum layer thickness"),
    "spt_apply_log": ("Zemin tabakalarına aktarılacak sondaj (boş = ilk)",
                      "Borehole for the soil layers (empty = first)"),
    "logs_note": ("SPT sondajları: ad, yeraltı suyu, tokmak enerji oranı, kuyu çapı, "
                  "numune alıcı astarı.",
                  "SPT boreholes: name, groundwater, hammer energy ratio, borehole "
                  "diameter, sampler liner."),
    "records_note": ("SPT kayıtları: derinlik ve N zorunlu; diğerleri numunede ölçülenler.",
                     "SPT records: depth and N are required; the rest is what was "
                     "measured on the sample."),
    "col_borehole": ("Sondaj", "Borehole"),
    "col_water": ("YASS derinliği (m)", "Water depth (m)"),
    "col_dry": ("Kuru", "Dry"),
    "col_er": ("Enerji oranı ER (%)", "Energy ratio ER (%)"),
    "col_diameter": ("Kuyu çapı (mm)", "Borehole diameter (mm)"),
    "col_liner": ("Astarlı", "Liner"),
    "col_depth": ("Derinlik (m)", "Depth (m)"),
    "col_N": ("N", "N"),
    "col_uscs": ("USCS", "USCS"),
    "col_fines": ("İnce dane (%)", "Fines (%)"),
    "col_LL": ("LL (%)", "LL (%)"),
    "col_PL": ("PL (%)", "PL (%)"),
    "col_w": ("w (%)", "w (%)"),
    "col_gamma": ("γn (kN/m³)", "γn (kN/m³)"),
    "col_cu": ("cu (kPa)", "cu (kPa)"),
    "col_phi": ("φ' (°)", "φ' (°)"),
    "col_E": ("E (MPa)", "E (MPa)"),
    "col_sigma_p": ("σ'p (kPa)", "σ'p (kPa)"),
    "act_derive": ("Profil üret", "Derive profile"),
    "act_soil": ("Zemin tabakalarına aktar", "Use as soil layers"),
    "act_boreholes": ("Sondajlara aktar", "Use as boreholes"),
    # results
    "card_logs": ("Sondaj", "Boreholes"),
    "card_layers": ("Türetilen katman", "Derived layers"),
    "card_tests": ("SPT deneyi", "SPT tests"),
    "card_depth": ("Profil derinliği", "Profile depth"),
    "headline": ("{n} sondajdan {k} katman türetildi.",
                 "{k} layers derived from {n} borehole(s)."),
    "table_layers": ("Türetilen katmanlar — {name}", "Derived layers — {name}"),
    "table_records": ("Düzeltilmiş SPT kayıtları", "Corrected SPT records"),
    "head_layer": ("Katman", "Layer"),
    "head_range": ("Derinlik (m)", "Depth (m)"),
    "head_behaviour": ("Davranış", "Behaviour"),
    "beh_granular": ("Granüler", "Granular"),
    "beh_cohesive": ("Kohezyonlu", "Cohesive"),
    "dry": ("kuru", "dry"),
    "err_no_records": ("SPT tablosunda derinliği ve N değeri olan kayıt yok.",
                       "The SPT table has no record with a depth and N."),
    "err_unknown_log": ("SPT kaydı tanımsız sondaja ait: {name}",
                        "An SPT record belongs to an undefined borehole: {name}"),
    "err_apply_log": ("Aktarılacak sondaj bulunamadı: {name}",
                      "No derived borehole named {name}"),
}

#: Optional laboratory columns of the record table (empty -> not measured)
LAB_COLUMNS = ("fines", "LL", "PL", "w", "gamma", "cu", "phi", "E", "sigma_p")


def t(lang: str, key: str, **params) -> str:
    tr, en = _TEXT[key]
    text = tr if lang == "tr" else en
    return text.format(**params) if params else text


# --------------------------------------------------------------------------- #
#  Schema and defaults
# --------------------------------------------------------------------------- #

def log_columns(lang: str = "en") -> List[dict]:
    return [
        {"key": "name", "label": t(lang, "col_borehole"), "kind": "text"},
        {"key": "water_depth", "label": t(lang, "col_water"), "kind": "number"},
        {"key": "dry", "label": t(lang, "col_dry"), "kind": "check"},
        {"key": "energy_ratio", "label": t(lang, "col_er"), "kind": "number"},
        {"key": "borehole_diameter", "label": t(lang, "col_diameter"), "kind": "number"},
        {"key": "liner", "label": t(lang, "col_liner"), "kind": "check"},
    ]


def record_columns(lang: str = "en") -> List[dict]:
    columns = [
        {"key": "borehole", "label": t(lang, "col_borehole"), "kind": "text"},
        {"key": "depth", "label": t(lang, "col_depth"), "kind": "number"},
        {"key": "N", "label": t(lang, "col_N"), "kind": "number"},
        {"key": "uscs", "label": t(lang, "col_uscs"), "kind": "text"},
    ]
    columns += [{"key": key, "label": t(lang, f"col_{key}"), "kind": "number",
                 "optional": True} for key in LAB_COLUMNS]
    return columns


def default_logs() -> List[dict]:
    return [
        {"name": "SK-1", "water_depth": 2.0, "dry": False, "energy_ratio": 60.0,
         "borehole_diameter": 100.0, "liner": True},
        {"name": "SK-2", "water_depth": 3.5, "dry": False, "energy_ratio": 60.0,
         "borehole_diameter": 100.0, "liner": True},
    ]


def _sand(name, depth, N, uscs="SP", fines=5.0, **lab):
    return {"borehole": name, "depth": depth, "N": N, "uscs": uscs, "fines": fines, **lab}


def _clay(name, depth, N, uscs="CL", LL=40.0, PL=20.0, w=30.0, **lab):
    return {"borehole": name, "depth": depth, "N": N, "uscs": uscs, "LL": LL, "PL": PL,
            "w": w, **lab}


def default_records() -> List[dict]:
    """Two illustrative logs: fill, soft clay, medium sand, stiff clay, dense sand."""
    rows = []
    for name, shift in (("SK-1", 0.0), ("SK-2", 1.5)):
        rows += [_sand(name, 1.5, 8, "SM", 18.0)]
        clay_depths = [3.0, 4.5, 6.0, 7.5] + ([9.0] if shift else [])
        rows += [_clay(name, z, 4, cu=30.0 if z == 4.5 else None) for z in clay_depths]
        rows += [_sand(name, z + shift, n) for z, n in ((9.0, 15), (10.5, 17), (12.0, 18),
                                                        (13.5, 20))]
        rows += [_clay(name, z + shift, 14, "CH", 50.0, 22.0, 26.0, cu=120.0, E=45.0,
                       sigma_p=450.0)
                 for z in (15.0, 16.5, 18.0)]
        rows += [_sand(name, z + shift, n, "SW", 4.0) for z, n in ((19.5, 32), (21.0, 36),
                                                                   (22.5, 40), (24.0, 42),
                                                                   (25.5, 45))]
    return [{key: value for key, value in row.items() if value is not None} for row in rows]


def spt_section(lang: str = "en") -> dict:
    d = SPT_DEFAULTS

    def number(key, default, unit, lo, hi, dec, step):
        return {"key": key, "label": t(lang, key), "kind": "number", "default": default,
                "unit": unit, "min": lo, "max": hi, "decimals": dec, "step": step}

    return {
        "groups": [{
            "title": t(lang, "group"), "note": t(lang, "note"),
            "fields": [
                number("spt_tolerance", d["spt_tolerance"], "%", 0, 500, 0, 5),
                number("spt_min_n_difference", d["spt_min_n_difference"], "", 0, 100, 1, 1),
                number("spt_min_thickness", d["spt_min_thickness"], "m", 0, 20, 2, 0.25),
                {"key": "spt_apply_log", "label": t(lang, "spt_apply_log"), "kind": "text",
                 "default": d["spt_apply_log"]},
            ],
        }],
        "actions": [
            {"key": "spt_derive", "label": t(lang, "act_derive")},
            {"key": "spt_to_soil", "label": t(lang, "act_soil")},
            {"key": "spt_to_boreholes", "label": t(lang, "act_boreholes")},
        ],
        "tables": [
            {"key": "spt_logs", "columns": log_columns(lang), "rows": default_logs(),
             "note": t(lang, "logs_note")},
            {"key": "spt_records", "columns": record_columns(lang), "rows": default_records(),
             "note": t(lang, "records_note")},
        ],
    }


def defaults() -> Dict[str, Any]:
    return {**SPT_DEFAULTS, "spt_logs": default_logs(), "spt_records": default_records()}


# --------------------------------------------------------------------------- #
#  Readers
# --------------------------------------------------------------------------- #

def _number(value) -> Optional[float]:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def read_holes(values: dict, lang: str = "en") -> List[dict]:
    """Engine borehole dictionaries; logs without a record are left out."""
    holes, by_name = [], {}
    for row in values.get("spt_logs") or []:
        name = str(row.get("name") or "").strip()
        if not name or name in by_name:
            continue
        hole = {"name": name, "records": []}
        if not row.get("dry"):
            hole["water_depth"] = _number(row.get("water_depth")) or 0.0
        for key in ("energy_ratio", "borehole_diameter"):
            number = _number(row.get(key))
            if number:
                hole[key] = number
        hole["liner"] = bool(row.get("liner", True))
        holes.append(hole)
        by_name[name] = hole
    for row in values.get("spt_records") or []:
        name = str(row.get("borehole") or "").strip()
        depth, N = _number(row.get("depth")), _number(row.get("N"))
        if not name and depth is None:
            continue
        if name not in by_name:
            raise ValueError(t(lang, "err_unknown_log", name=name or "—"))
        if depth is None or N is None:
            continue
        record = {"depth": depth, "N": N}
        uscs = str(row.get("uscs") or "").strip().upper()
        if uscs:
            record["uscs"] = uscs
        for key in LAB_COLUMNS:
            number = _number(row.get(key))
            if number is not None:
                record[key] = number
        by_name[name]["records"].append(record)
    out = [hole for hole in holes if hole["records"]]
    if not out:
        raise ValueError(t(lang, "err_no_records"))
    return out


def options(values: dict) -> Dict[str, float]:
    def get(key):
        number = _number(values.get(key))
        return SPT_DEFAULTS[key] if number is None else number

    return {"tolerance": get("spt_tolerance") / 100.0,
            "min_n_difference": get("spt_min_n_difference"),
            "min_thickness": get("spt_min_thickness")}


def derive(values: dict, lang: str = "en"):
    """An SPTProfile (one log) or an SPTInvestigation (several logs)."""
    return engine.derive_profile(read_holes(values, lang), **options(values))


def profiles_of(result) -> list:
    return list(result.profiles) if hasattr(result, "profiles") else [result]


# --------------------------------------------------------------------------- #
#  Transfers
# --------------------------------------------------------------------------- #

def _soil_rows(profile) -> List[dict]:
    return [dict(layer) for layer in profile.layers]


def pick(result, name: str = "", lang: str = "en"):
    profiles = profiles_of(result)
    name = (name or "").strip()
    if not name:
        return profiles[0]
    for profile in profiles:
        if profile.name == name:
            return profile
    raise ValueError(t(lang, "err_apply_log", name=name))


def to_soil_values(values: dict, result, lang: str = "en") -> dict:
    """The current values with one derived log as the soil table and water table."""
    profile = pick(result, values.get("spt_apply_log", ""), lang)
    out = dict(values)
    out["soil_profile"] = _soil_rows(profile)
    if profile.water_depth is not None:
        out["water_dry"] = False
        out["water_depth"] = profile.water_depth
    else:
        out["water_dry"] = True
    return out


def to_borehole_values(values: dict, result) -> dict:
    """The current values with every derived log in the borehole tables."""
    out = dict(values)
    out.pop("borehole_sockets", None)     # the logs are replaced, not edited
    logs, layers = [], []
    for profile in profiles_of(result):
        dry = profile.water_depth is None
        logs.append({"name": profile.name, "water_depth": 0.0 if dry else profile.water_depth,
                     "dry": dry})
        layers += [{"borehole": profile.name, **row} for row in _soil_rows(profile)]
    out["borehole_logs"], out["borehole_layers"] = logs, layers
    return out


# --------------------------------------------------------------------------- #
#  Project files
# --------------------------------------------------------------------------- #

def project_block(values: dict) -> Dict[str, Any]:
    block = {key[4:]: values.get(key, default) for key, default in SPT_DEFAULTS.items()}
    try:
        block["boreholes"] = read_holes(values)
    except ValueError:
        block["boreholes"] = []
    return {"spt": block}


def read_project_block(data: dict, values: dict) -> dict:
    out = dict(values)
    block = data.get("spt")
    if not isinstance(block, dict):
        return out
    for key in SPT_DEFAULTS:
        if key[4:] in block:
            out[key] = block[key[4:]]
    holes = block.get("boreholes")
    if isinstance(holes, list) and holes:
        logs, records = [], []
        for index, hole in enumerate(holes):
            if not isinstance(hole, dict):
                continue
            name = str(hole.get("name") or f"BH-{index + 1}")
            water = hole.get("water_depth")
            logs.append({"name": name, "water_depth": 0.0 if water is None else float(water),
                         "dry": water is None,
                         "energy_ratio": float(hole.get("energy_ratio") or 60.0),
                         "borehole_diameter": float(hole.get("borehole_diameter") or 100.0),
                         "liner": bool(hole.get("liner", True))})
            for record in hole.get("records") or []:
                if isinstance(record, dict):
                    records.append({"borehole": name, **record})
        out["spt_logs"], out["spt_records"] = logs, records
    return out


def check_project_block(data: dict) -> None:
    """Validate the SPT block of a project file before it is read."""
    block = data.get("spt")
    if block is None:
        return
    if not isinstance(block, dict):
        raise ValueError("spt: must be an object")
    allowed = {key[4:] for key in SPT_DEFAULTS} | {"boreholes"}
    extra = set(block) - allowed
    if extra:
        raise ValueError(f"spt: unknown field(s): {', '.join(sorted(extra))}")
    for key, lo, hi in (("tolerance", 0.0, 500.0), ("min_n_difference", 0.0, 100.0),
                        ("min_thickness", 0.0, 20.0)):
        if key not in block:
            continue
        value = block[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            raise ValueError(f"spt.{key}: must be a finite number")
        if not lo <= value <= hi:
            raise ValueError(f"spt.{key}: must be between {lo:g} and {hi:g}")
    if "apply_log" in block and not isinstance(block["apply_log"], str):
        raise ValueError("spt.apply_log: must be a borehole name")
    holes = block.get("boreholes", [])
    if not isinstance(holes, list):
        raise ValueError("spt.boreholes: must be a list")
    hole_keys = {"name", "water_depth", "energy_ratio", "borehole_diameter", "liner",
                 "records"}
    record_keys = {"depth", "N", "uscs"} | set(LAB_COLUMNS)
    seen = set()
    for index, hole in enumerate(holes):
        path = f"spt.boreholes[{index}]"
        if not isinstance(hole, dict):
            raise ValueError(f"{path}: must be an object")
        extra = set(hole) - hole_keys
        if extra:
            raise ValueError(f"{path}: unknown field(s): {', '.join(sorted(extra))}")
        name = str(hole.get("name") or "").strip()
        if not name or name in seen:
            raise ValueError(f"{path}.name: must be nonempty and unique")
        seen.add(name)
        if "liner" in hole and not isinstance(hole["liner"], bool) \
                and hole["liner"] not in (0, 1):
            raise ValueError(f"{path}.liner: must be true or false")
        for key, minimum in (("water_depth", 0.0), ("energy_ratio", 0.0),
                             ("borehole_diameter", 0.0)):
            if key not in hole or hole[key] is None:
                continue
            value = hole[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) \
                    or not math.isfinite(value) or value < minimum:
                raise ValueError(f"{path}.{key}: must be a finite number >= {minimum:g}")
        records = hole.get("records", [])
        if not isinstance(records, list):
            raise ValueError(f"{path}.records: must be a list")
        for j, record in enumerate(records):
            spot = f"{path}.records[{j}]"
            if not isinstance(record, dict):
                raise ValueError(f"{spot}: must be an object")
            extra = set(record) - record_keys
            if extra:
                raise ValueError(f"{spot}: unknown field(s): {', '.join(sorted(extra))}")
            for key, minimum in (("depth", 0.0), ("N", 0.0)):
                if key not in record:
                    raise ValueError(f"{spot}.{key}: is required")
                value = record[key]
                if isinstance(value, bool) or not isinstance(value, (int, float)) \
                        or not math.isfinite(value) or value < minimum:
                    raise ValueError(f"{spot}.{key}: must be a finite number >= {minimum:g}")
            if "uscs" in record and record["uscs"] is not None \
                    and not isinstance(record["uscs"], str):
                raise ValueError(f"{spot}.uscs: must be text")
            for key in LAB_COLUMNS:
                if key in record and record[key] is not None:
                    value = record[key]
                    if isinstance(value, bool) or not isinstance(value, (int, float)) \
                            or not math.isfinite(value):
                        raise ValueError(f"{spot}.{key}: must be a finite number")
    if holes:
        read_holes(read_project_block({"spt": block}, {}))


# --------------------------------------------------------------------------- #
#  Results
# --------------------------------------------------------------------------- #

def _f(value, nd=1) -> str:
    number = _number(value)
    return "—" if number is None else f"{number:,.{nd}f}"


def payload(result, lang: str) -> dict:
    profiles = profiles_of(result)
    n_layers = sum(len(p.layers) for p in profiles)
    n_tests = sum(len(p.records) for p in profiles)
    cards = [
        {"key": "logs", "title": t(lang, "card_logs"), "value": str(len(profiles)),
         "sub": ", ".join(p.name for p in profiles)},
        {"key": "layers", "title": t(lang, "card_layers"), "value": str(n_layers), "sub": ""},
        {"key": "tests", "title": t(lang, "card_tests"), "value": str(n_tests), "sub": ""},
        {"key": "depth", "title": t(lang, "card_depth"),
         "value": " / ".join(f"{p.depth:.1f} m" for p in profiles), "sub": ""},
    ]
    tables = []
    for profile in profiles:
        rows, top = [], 0.0
        for layer in profile.layers:
            bottom = top + layer["thickness"]
            rows.append({"cells": [layer["name"], f"{top:.2f}–{bottom:.2f}",
                                   t(lang, f"beh_{layer['behaviour']}"), _f(layer["N60"]),
                                   _f(layer["gamma"]), _f(layer["phi"]), _f(layer["cu"]),
                                   _f(layer["E"]), _f(layer["OCR"], 2)],
                         "states": [""] * 9, "primary": False})
            top = bottom
        tables.append({"title": t(lang, "table_layers", name=profile.name),
                       "columns": [t(lang, "head_layer"), t(lang, "head_range"),
                                   t(lang, "head_behaviour"), "N60", "γ (kN/m³)", "φ' (°)",
                                   "cu (kPa)", "E (MPa)", "OCR"],
                       "rows": rows})
    records = [{"cells": [r["borehole"], _f(r["depth"], 2), _f(r["N"], 0), _f(r["N60"]),
                          _f(r["N1_60"]), _f(r["sigma_eff"]), r["uscs"] or "—",
                          t(lang, f"beh_{r['behaviour']}"), str(r["layer"])],
                "states": [""] * 9, "primary": False}
               for p in profiles for r in p.records]
    tables.append({"title": t(lang, "table_records"),
                   "columns": [t(lang, "col_borehole"), "z (m)", "N", "N60", "(N1)60",
                               "σ'v0 (kPa)", "USCS", t(lang, "head_behaviour"),
                               t(lang, "head_layer")],
                   "rows": records})
    lines = []
    for profile in profiles:
        zw = t(lang, "dry") if profile.water_depth is None else f"{profile.water_depth:.2f} m"
        lines.append(f"{profile.name} — YASS / water table: {zw}")
        top = 0.0
        for index, (layer, sources) in enumerate(zip(profile.layers, profile.sources), 1):
            bottom = top + layer["thickness"]
            lines.append(f"  {index}. {layer['name']}  {top:.2f}–{bottom:.2f} m  "
                         f"({layer['behaviour']})")
            for key, source in sources.items():
                value = layer.get(key)
                shown = _f(value, 3 if key in ("Cc", "Cr", "e0") else 1)
                lines.append(f"       {key:<9} = {shown:>9}   {source}")
            top = bottom
        lines.append("")
    warnings = [w for p in profiles for w in
                (f"{p.name}: {item}" for item in p.warnings)]
    return {
        "ok": True, "cards": cards, "tables": tables,
        "headline": t(lang, "headline", n=len(profiles), k=n_layers),
        "text": "\n".join(lines).rstrip(), "warnings": warnings, "figures": [],
    }
