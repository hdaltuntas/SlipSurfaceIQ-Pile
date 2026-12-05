"""
Configuration of SlipSurfaceIQ Pile: the default project, the choice lists,
and the colours of the figures (dark on screen, paper in the report).

The application name and version live in ``slipsurface/__init__.py``; the
texts in `slipsurface.pile.i18n`.
"""

from . import APP_NAME
from . import __version__ as APP_VERSION

__all__ = ["APP_NAME", "APP_VERSION", "DEFAULT_CONFIG", "THEMES", "PLOT_PALETTE",
           "SOIL_FILL", "METHOD_COLORS", "SHAPES", "INSTALLATIONS", "BEHAVIOURS",
           "CLAY_METHODS", "TIP_METHODS", "EFFICIENCY_METHODS", "GROUP_SETTLEMENT",
           "SKIN_DISTRIBUTIONS", "SOCKET_SIDE_METHODS", "SOCKET_BASE_METHODS",
           "SOCKET_DESIGN", "SOCKET_BASE_DESIGN", "MODULUS_METHODS", "PA",
           "OVERBURDEN_FRICTION", "MIN_SOCKET_RATIO"]

#: Atmospheric pressure, the reference stress of the normalised correlations [kPa]
PA = 101.325

# --- Choice lists (the first entry is the default where one is needed) -----
SHAPES = ["circular", "square"]

#: How the pile is put in the ground: bored (or CFA), driven with a small
#: displacement (H section, open pipe), driven with a large one (precast
#: concrete, closed pipe). It sets the lateral earth pressure along the shaft.
INSTALLATIONS = ["bored", "driven_low", "driven_high"]

BEHAVIOURS = ["granular", "cohesive"]

#: Shaft friction in clay; a granular layer is always K·σ'v·tan δ
CLAY_METHODS = ["alpha_api", "alpha_kulhawy", "alpha_sladen", "beta", "lambda"]

#: Base resistance
TIP_METHODS = ["meyerhof", "vesic", "janbu"]

#: Group efficiency; `unity` takes the group as n single piles
EFFICIENCY_METHODS = ["converse_labarre", "los_angeles", "seiler_keeney", "feld", "unity"]

#: The group settlement the check is made against
GROUP_SETTLEMENT = ["raft", "vesic", "meyerhof"]

#: How the shaft friction is spread along the pile, for its elastic shortening
SKIN_DISTRIBUTIONS = ["uniform", "triangular"]

#: Unit side shear of a rock socket: every correlation the program knows
SOCKET_SIDE_METHODS = [
    "rosenberg_journeaux", "horvath_kenney", "meigh_wolski", "williams",
    "reynolds_kaderabek", "gupton_logan", "rowe_armitage", "carter_kulhawy",
    "toh", "zhang_einstein", "oneill_reese", "kulhawy_2005",
]

#: Base resistance of a rock socket
SOCKET_BASE_METHODS = ["coates", "rowe_armitage", "carter_kulhawy", "zhang_einstein",
                       "aashto", "cfem"]

#: Which side shear the design length is taken from: a statistic of the
#: correlations that apply, or one correlation by name
SOCKET_DESIGN = ["mean", "median", "lower", "upper"] + SOCKET_SIDE_METHODS
SOCKET_BASE_DESIGN = ["none", "min", "mean"] + SOCKET_BASE_METHODS

#: The rock mass modulus: from RQD (Gardner), from GSI (Hoek & Diederichs), or entered
MODULUS_METHODS = ["rqd", "gsi", "direct"]

# --- Figure themes ---------------------------------------------------------
#: "dark" for the screen (the window's Nordic palette), "paper" for the
#: report.  ``grid`` is a softer line than ``border``; ``accent_soft`` is the
#: translucent wash used for safe zones and highlights.
THEMES = {
    "dark": dict(bg="#2B303B", panel="#333B48", fg="#EDF1F7", fg_dim="#B5C1CE",
                 border="#4E5B6B", grid="#3D4857", muted="#7C8A9A",
                 accent="#8FC9C3", accent_soft="#385960"),
    "paper": dict(bg="#FFFFFF", panel="#FCFCFB", fg="#1D2733", fg_dim="#5C6976",
                  border="#DCE2E8", grid="#EDF1F4", muted="#9AA6B2",
                  accent="#2F7E8A", accent_soft="#E7F2F1"),
}

# Semantic colours: the same quantity is the same colour in every figure.
# The palette is muted enough for dense engineering drawings, but the
# contrast between capacity (coral), allowable (teal) and design (green)
# stays easy to read when printed in grey.
PLOT_PALETTE = dict(
    shaft="#3E7CB1", base="#7E6BAA", weight="#D9A55B",
    ultimate="#D26A4A", allowable="#2F9E8F", applied="#C4453D", design="#4C8C4A",
    water="#4FA3C7", pile="#8C949C", cap="#5C6670", stress="#C07C2A",
    limit="#B77818", block="#C4453D", settlement="#3E7CB1", rock="#9A938A",
    consolidation="#7E6BAA", elastic="#D9A55B",
)

#: One colour per method, so a method keeps its colour in every figure.
METHOD_COLORS = {
    "alpha_api": "#5B8DB8", "alpha_kulhawy": "#4E9A8A", "alpha_sladen": "#6FA8C7",
    "beta": "#8C6BB1", "lambda": "#D9A55B", "spt": "#73726C",
    "meyerhof": "#C6613F", "vesic": "#5E8C4A", "janbu": "#A26A12",
    "converse_labarre": "#5B8DB8", "los_angeles": "#8C6BB1", "seiler_keeney": "#D9A55B",
    "feld": "#4E9A8A", "unity": "#B7B4AA", "block": "#B0413E",
    "raft": "#8C6BB1", "vesic_group": "#5E8C4A", "meyerhof_spt": "#73726C",
}

# Fill colours of the soil behaviours in the section, per theme (a light sandy
# tone reads poorly on a dark background).
SOIL_FILL = {
    "paper": {"granular": "#E3C98F", "cohesive": "#A7B8A0", "rock": "#B9B3A8"},
    "dark": {"granular": "#8A7250", "cohesive": "#5E6E58", "rock": "#6E6A62"},
}

#: Whether the soil above the rock adds shaft friction to a socketed pile
OVERBURDEN_FRICTION = ["none", "soil"]
#: A rock socket is never shorter than this many pile diameters
MIN_SOCKET_RATIO = 3.0

DEFAULT_CONFIG = {
    "project_info": {
        "title": "Project: Bored pile group in layered ground",
        "analyst": "",
    },
    "pile": {
        "shape": "circular",
        "D": 0.80,                 # diameter, or side of a square pile [m]
        "L": 20.0,                 # length below the pile head [m]
        "top": 1.5,                # depth of the pile head, the underside of the cap [m]
        "installation": "bored",
        "gamma_p": 25.0,           # unit weight of the pile material [kN/m³]
        "Ep": 30000.0,             # Young's modulus of the pile material [MPa]
    },
    # The vertical load on the whole group (on the one pile when the group is
    # 1 × 1), at the underside of the cap; the cap's own weight belongs in it.
    "loading": {
        "Q": 10000.0,              # [kN]
    },
    "group": {
        "nx": 3,                   # piles along B
        "ny": 3,                   # piles along L
        "sx": 2.40,                # centre-to-centre spacing along B [m]
        "sy": 2.40,                # centre-to-centre spacing along L [m]
        "efficiency": "converse_labarre",
        "block": True,             # check block failure of the group as well
    },
    "groundwater": {
        "depth": 2.5,              # below ground surface [m]
        "gamma_water": 9.81,       # [kN/m³]
    },
    # Layers from the ground surface down. φ' is the effective friction angle
    # (of a clay too: the β method and the drained checks use it), cu the
    # undrained shear strength, OCR the overconsolidation ratio, N60 the SPT
    # blow count (0: not measured), E [MPa] and ν the elastic constants, Cc, Cr
    # and e0 the compressibility of a clay for the settlement of the group.
    "soil_profile": [
        {"name": "Fill", "thickness": 2.0, "behaviour": "granular", "gamma": 18.0,
         "gamma_sat": 19.0, "phi": 28.0, "cu": 0.0, "OCR": 1.0, "N60": 8.0, "E": 10.0,
         "nu": 0.30, "Cc": 0.0, "Cr": 0.0, "e0": 0.0},
        {"name": "Soft clay", "thickness": 6.0, "behaviour": "cohesive", "gamma": 17.0,
         "gamma_sat": 18.0, "phi": 22.0, "cu": 35.0, "OCR": 1.5, "N60": 0.0, "E": 8.0,
         "nu": 0.40, "Cc": 0.35, "Cr": 0.05, "e0": 1.00},
        {"name": "Medium dense sand", "thickness": 7.0, "behaviour": "granular", "gamma": 19.0,
         "gamma_sat": 20.0, "phi": 32.0, "cu": 0.0, "OCR": 1.0, "N60": 20.0, "E": 30.0,
         "nu": 0.30, "Cc": 0.0, "Cr": 0.0, "e0": 0.0},
        {"name": "Stiff clay", "thickness": 5.0, "behaviour": "cohesive", "gamma": 19.5,
         "gamma_sat": 20.0, "phi": 26.0, "cu": 120.0, "OCR": 3.0, "N60": 0.0, "E": 45.0,
         "nu": 0.35, "Cc": 0.18, "Cr": 0.02, "e0": 0.70},
        {"name": "Dense sand", "thickness": 12.0, "behaviour": "granular", "gamma": 20.0,
         "gamma_sat": 21.0, "phi": 36.0, "cu": 0.0, "OCR": 1.0, "N60": 40.0, "E": 70.0,
         "nu": 0.30, "Cc": 0.0, "Cr": 0.0, "e0": 0.0},
    ],
    "options": {
        "clay_method": "alpha_api",
        "tip_method": "meyerhof",
        "K_ratio": 0.0,            # K / K0 along the shaft in sand (0: by installation)
        "delta_ratio": 0.75,       # δ / φ' of the pile–soil interface
        "critical_depth": True,    # σ'v in sand held constant below zc = ratio·D
        "zc_ratio": 15.0,
        "janbu_eta": 90.0,         # Janbu's angle of the failure surface η' [°]
        "sladen_C": 0.0,           # Sladen's C (0: 0.4 bored, 0.5 driven)
        "subtract_weight": True,   # the pile's weight is taken off the capacity
        "buoyant_weight": True,    # below the water table the pile weighs γp − γw
        "spt_method": True,        # Meyerhof's SPT rule beside the others, where N60 is given
    },
    "settlement": {
        "group_method": "raft",    # the group settlement the check uses
        "raft_fraction": 0.667,    # depth of the equivalent raft, as a share of L
        "spread": 2.0,             # load spread below the raft, vertical : horizontal
        "distribution": "uniform", # shaft friction along the pile, for its shortening
    },
    # The seismic load combination on the group, from the structural analysis:
    # the vertical load and the overturning moments at the underside of the
    # cap. The rigid cap shares them among the piles, the outer ones in the
    # direction of the moment take more, those opposite less — and in tension
    # when the moment is large enough. Uplift is resisted by the shaft friction
    # in tension and by the pile's own weight.
    "seismic": {
        "enabled": True,
        "V": 8000.0,               # vertical load on the group [kN] (negative: uplift)
        "M_B": 16000.0,            # overturning moment, loads varying along B [kN·m]
        "M_L": 0.0,                # overturning moment, loads varying along L [kN·m]
        "tension_sand": 0.75,      # shaft friction in tension / in compression, sand
        "tension_clay": 1.0,       # the same in clay
        "cyclic": 1.0,             # reduction of the shaft friction for cyclic loading
        "FS_compression": 1.5,     # factor of safety in compression, seismic case
        "FS_tension": 2.0,         # factor of safety on the shaft friction in tension
    },
    "criteria": {
        "FS": 2.5,                 # factor of safety on the ultimate capacity (Qall = Qult/FS − W)
        "s_allow": 40.0,           # allowable settlement [mm]
        "L_min": 4.0,              # the shortest pile the length search tries [m]
        "L_step": 0.25,            # legacy v1 project key (length search uses whole metres)
    },
    # A pile socketed into rock, analysed on its own: the socket carries the
    # load, the overburden above the rock only its own share of the weight.
    "socket": {
        "D": 1.00,                 # socket diameter [m]
        "Ls": 4.0,                 # socket length being checked [m]
        "top": 1.0,                # depth of the pile head below the ground [m]
        "rock_depth": 12.0,        # depth of the rock surface below the ground [m]
        "Q": 9000.0,               # vertical load on the pile [kN]
        "qu": 20.0,                # uniaxial compressive strength of the intact rock [MPa]
        "RQD": 70.0,               # rock quality designation [%]
        "Ei": 20000.0,             # modulus of the intact rock [MPa]
        "modulus_method": "rqd",
        "Em": 8000.0,              # rock mass modulus, when entered directly [MPa]
        "GSI": 60.0,               # Geological Strength Index
        "mi": 10.0,                # Hoek–Brown constant of the intact rock
        "D_blast": 0.0,            # disturbance factor
        "nu_r": 0.25,              # Poisson's ratio of the rock mass
        "Eb_ratio": 1.0,           # modulus below the base / along the socket
        "spacing": 0.60,           # spacing of the discontinuities [m]
        "aperture": 1.0,           # aperture of the discontinuities [mm]
        "fc": 30.0,                # concrete cylinder strength [MPa]
        "Ec": 30000.0,             # concrete modulus [MPa]
        "gamma_c": 25.0,           # unit weight of the concrete [kN/m³]
        "design": "mean",
        "base_design": "min",
        "FS_side": 2.5,
        "FS_base": 3.0,
        # Shaft friction in the soil above the rock: "none" leaves it out (it
        # needs far more movement than the socket to mobilise), "soil" takes
        # it from the soil profile
        "overburden_friction": "none",
        "min_ratio": 3.0,          # the socket is at least this many diameters long (≥ 3)
        "weak_rock": 5.0,          # the linear rules hold below this qu [MPa]
    },
}
