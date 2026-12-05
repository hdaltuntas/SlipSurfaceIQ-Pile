"""
The analysis figures of SlipSurfaceIQ Pile.

Every figure is drawn on a Matplotlib `Figure` passed in by the caller, so the
same code serves the window (PNG through `render`) and the report. Nothing
here needs a display.

The visual language is shared with `plot_style`: a left-aligned title and a
short subtitle that carries the governing numbers, quiet axes, soft grids and
direct labels on the values that matter.

Pile
    section      section through the group: layers, water table, cap, piles,
                 the critical depth and the equivalent raft
    profile      σ'v and u0, the unit shaft friction of every method, and the
                 load carried down the shaft
    methods      the shaft and the base resistance of every method
    length       capacity against pile length, the load, the required length
    group        plan of the group and the efficiency of every method
    settlement   the equivalent raft's stresses, and the settlement by method
    seismic      the seismic load on every pile of the cap, against the allowable
                 compression and uplift (when the earthquake is on)

Rock socket
    socket_section      the pile, the overburden and the socket
    socket_side         the unit side shear of every correlation
    socket_length       the socket length each correlation needs
    socket_settlement   head settlement against socket length
"""

from __future__ import annotations

import math

import numpy as np
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Rectangle

from .config import (
    CLAY_METHODS,
    METHOD_COLORS,
    PLOT_PALETTE,
    SOCKET_SIDE_METHODS,
    SOIL_FILL,
    TIP_METHODS,
)
from .i18n import TRANSLATIONS
from .plot_style import (
    figure_header,
    label_box,
    panel_title,
    resolve_theme,
    style_axis,
    style_figure,
)

#: The figures, in the order the interface offers them
PLOT_KEYS = ["section", "profile", "methods", "length", "group", "settlement", "seismic"]
SOCKET_PLOT_KEYS = ["socket_section", "socket_side", "socket_length", "socket_settlement"]


def _legend(ax, th, fontsize=8.5, **kwargs):
    kwargs.setdefault("labelspacing", 0.42)
    kwargs.setdefault("handlelength", 1.7)
    kwargs.setdefault("handletextpad", 0.6)
    kwargs.setdefault("borderaxespad", 0.5)
    legend = ax.legend(fontsize=fontsize, frameon=False, **kwargs)
    for text in legend.get_texts():
        text.set_color(th["fg"])
    return legend


def _empty(fig, th, text):
    ax = fig.add_subplot(111)
    style_axis(ax, th, grid=False)
    ax.axis("off")
    ax.text(0.5, 0.5, text, ha="center", va="center", color=th["fg_dim"], fontsize=11)


def _fmt(value) -> str:
    """A value with the precision an engineer reads at a glance."""
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return "—"
    if abs(value) >= 1000:
        return f"{value:,.0f}"
    if abs(value) >= 100:
        return f"{value:,.1f}"
    return f"{value:,.2f}"


class _Base:
    def __init__(self, analysis, lang: str = "en", theme="paper", titles: bool = True):
        self.a = analysis
        self.res = analysis.results
        self.lang = lang
        self.L = TRANSLATIONS.get(lang, TRANSLATIONS["en"])
        self.theme = theme
        self.titles = titles
        self.title_prefix = ""

    def _fills(self):
        name = self.theme if isinstance(self.theme, str) else "paper"
        return SOIL_FILL.get(name, SOIL_FILL["paper"])

    def _title(self, fig, th, key: str, subtitle: str = "") -> None:
        if not self.titles:
            return
        figure_header(fig, th, f"{self.title_prefix}{self.L.get(f'fig_{key}', key)}",
                      subtitle)

    def _finish(self, fig) -> None:
        """Reserve the title band and keep a small, even margin."""
        top = 0.905 if self.titles else 0.992
        fig.tight_layout(rect=(0.004, 0.008, 0.996, top))

    def _method(self, key: str) -> str:
        return self.L.get(f"method_{key}", key)

    def _water(self, ax, z: float, label: bool = True) -> None:
        ax.axhline(z, color=PLOT_PALETTE["water"], linewidth=1.0,
                   linestyle=(0, (5, 4)), zorder=3)
        if label:
            th = resolve_theme(self.theme)
            ax.text(0.985, z, self.L["plot_water"], fontsize=7.8, ha="right",
                    va="bottom", color=PLOT_PALETTE["water"], zorder=6,
                    bbox=label_box(th, 0.85), transform=ax.get_yaxis_transform())


class Plotter(_Base):
    """Draws the figures of one finished analysis.

    A borehole envelope (`BoreholeAnalysis`) is drawn log by log: its keys are
    ``log0:section``, ``log1:profile`` … in the order of ``analysis.analyses``,
    and each figure keeps that log's own profile, with its name in the title.
    A socket analysis is handed to `SocketPlotter`.
    """

    keys = PLOT_KEYS

    def draw(self, key: str, fig: Figure) -> None:
        if self.res.get("envelope"):
            if key not in available_figures(self.a):
                raise ValueError(f"unknown figure: {key}")
            prefix, child_key = key.split(":", 1)
            name, child = list(self.a.analyses.items())[int(prefix[3:])]
            plotter = Plotter(child, self.lang, self.theme, titles=self.titles)
            plotter.title_prefix = f"{name} — "
            return plotter.draw(child_key, fig)
        if "Ls_check" in self.res:
            plotter = SocketPlotter(self.a, self.lang, self.theme, titles=self.titles)
            plotter.title_prefix = self.title_prefix
            return plotter.draw(key, fig)
        if key not in PLOT_KEYS:
            raise ValueError(f"unknown figure: {key}")
        getattr(self, f"_draw_{key}")(fig)

    # ------------------------------------------------------------------ section
    def _draw_section(self, fig: Figure) -> None:
        th = style_figure(fig, self.theme)
        ax = fig.add_subplot(111)
        style_axis(ax, th, grid=False)
        a, res = self.a, self.res
        D, top, tip = a.D, a.top, res["z_tip"]
        xs = sorted({round(x, 6) for x, _ in _positions(a)})
        span = (max(xs) - min(xs)) if len(xs) > 1 else 0.0
        half = max(span / 2.0 + 2.5 * D + 0.35 * tip, 0.45 * tip, 3.0)
        bottom = min(max(tip + max(3.0 * D, 0.25 * tip), tip + 1.0), a.profile.depth)

        # the ground: one soft block per layer, named with its thickness
        fills = self._fills()
        for layer in a.profile.layers:
            if layer["top"] >= bottom:
                break
            y0, y1 = layer["top"], min(layer["bottom"], bottom)
            ax.add_patch(Rectangle((-half, y0), 2 * half, y1 - y0,
                                   facecolor=fills[layer["behaviour"]],
                                   edgecolor=th["border"], linewidth=0.5, zorder=1))
            if y1 - y0 > 0.8:
                ax.text(-half * 0.97, 0.5 * (y0 + y1),
                        f"{layer['name']}\n{layer['thickness']:.1f} m",
                        fontsize=8.0, linespacing=1.25, va="center",
                        color=th["fg"], zorder=6, bbox=label_box(th, 0.82))
        if a.profile.zw < bottom:
            self._water(ax, a.profile.zw)

        # a hairline centreline keeps the eye on the pile axis
        ax.axvline(0, color=th["border"], linewidth=0.7,
                   linestyle=(0, (2, 4)), zorder=2)

        # the cap and the piles of the row along B
        cap_t = min(max(0.9 * D, 0.6), max(top, 0.6))
        left, right = min(xs) - D, max(xs) + D
        ax.add_patch(Rectangle((left, top - cap_t), right - left, cap_t,
                               facecolor=PLOT_PALETTE["cap"], edgecolor=th["border"],
                               linewidth=0.9, zorder=5))
        ax.text(0, top - cap_t / 2, self.L["plot_cap"], fontsize=7.8, ha="center",
                va="center", color=th["bg"], zorder=7)
        for x in xs:
            ax.add_patch(Rectangle((x - D / 2, top), D, tip - top,
                                   facecolor=PLOT_PALETTE["pile"],
                                   edgecolor=th["border"], linewidth=0.9, zorder=5))

        # critical depth and equivalent raft
        zc = res["zc"]
        if math.isfinite(zc) and zc < bottom:
            ax.axhline(zc, color=PLOT_PALETTE["limit"], linestyle=(0, (1, 2)),
                       linewidth=1.1, zorder=4)
            ax.text(half * 0.97, zc,
                    f"{self.L['plot_critical_depth']}  zc = {zc:.1f} m",
                    fontsize=7.8, ha="right", va="bottom", color=th["fg"],
                    zorder=6)
        raft = res["settlement"]["raft"]["z_raft"]
        if a.n > 1:
            Bg = res["settlement"]["Bg"]
            ax.plot([-Bg / 2, Bg / 2], [raft, raft], color=PLOT_PALETTE["consolidation"],
                    linewidth=2.2, zorder=6)
            depth = bottom - raft
            widen = depth / a.spread
            for sign in (-1, 1):
                ax.plot([sign * Bg / 2, sign * (Bg / 2 + widen)], [raft, bottom],
                        color=PLOT_PALETTE["consolidation"], linewidth=1.0,
                        linestyle="--", zorder=6)
            ax.text(Bg / 2 + 0.1, raft, self.L["plot_raft"], fontsize=7.8,
                    va="bottom", color=th["fg"], zorder=7, bbox=label_box(th, 0.85))

        # the load, the dimensions
        arrow_top = top - cap_t - max(0.18 * tip, 1.0)
        ax.annotate("", xy=(0, top - cap_t), xytext=(0, arrow_top),
                    arrowprops=dict(arrowstyle="-|>", color=PLOT_PALETTE["applied"], lw=2.0),
                    zorder=7)
        ax.text(0, arrow_top, f"Q = {a.Q:,.0f} kN", fontsize=8.6, ha="center",
                va="bottom", color=th["fg"], bbox=label_box(th), zorder=8)
        x_dim = max(xs) + D * 0.9
        ax.annotate("", xy=(x_dim, top), xytext=(x_dim, tip),
                    arrowprops=dict(arrowstyle="<->", color=th["fg_dim"], lw=0.9),
                    zorder=7)
        ax.text(x_dim + 0.1, 0.5 * (top + tip), f"L = {a.L:.2f} m", fontsize=8.6,
                va="center", color=th["fg"], bbox=label_box(th), zorder=8)
        ax.text(max(xs) + D * 0.6, tip, f"{self.L['plot_tip']} {tip:.2f} m",
                fontsize=7.8, va="top", color=th["fg"], zorder=8)

        ax.set_xlim(-half, half)
        ax.set_ylim(bottom, arrow_top - 0.8)
        ax.set_xlabel("x (m)", fontsize=9)
        ax.set_ylabel(f"{self.L['plot_depth']} z (m)", fontsize=9)
        self._title(
            fig, th, "section",
            f"{a.nx} × {a.ny} {self.L['plot_piles']} · D = {D:.2f} m · "
            f"L = {a.L:.2f} m · Q = {a.Q:,.0f} kN")
        self._finish(fig)

    # ------------------------------------------------------------------ profile
    def _draw_profile(self, fig: Figure) -> None:
        th = style_figure(fig, self.theme)
        a, res = self.a, self.res
        slices = res["shaft"]["slices"]
        tip = res["z_tip"]
        z = np.array([row["z"] for row in slices])

        ax1 = fig.add_subplot(1, 3, 1)
        style_axis(ax1, th)
        depths = np.linspace(0.0, tip, 120)
        sv = np.array([a.profile.effective_stress(d) for d in depths])
        u0 = np.array([a.profile.pore_pressure(d) for d in depths])
        ax1.fill_betweenx(depths, 0, sv, color=PLOT_PALETTE["stress"], alpha=0.08,
                          linewidth=0, zorder=1)
        ax1.plot(sv, depths, color=PLOT_PALETTE["stress"], linewidth=2.0, label="σ'v0")
        ax1.plot(u0, depths, color=PLOT_PALETTE["water"], linewidth=1.5,
                 linestyle=(0, (5, 4)), label="u0")
        if math.isfinite(res["zc"]):
            used = np.array([a._sigma_sand(d) for d in depths])
            ax1.plot(used, depths, color=PLOT_PALETTE["limit"], linewidth=1.2,
                     linestyle=(0, (1, 2)), label=self.L["plot_sv_sand"])
        panel_title(ax1, th, self.L["plot_effective_stress"])
        ax1.set_xlabel(f"{self.L['plot_stress']} (kPa)", fontsize=9)
        ax1.set_ylabel(f"{self.L['plot_depth']} (m)", fontsize=9)
        _legend(ax1, th, loc="lower left")

        ax2 = fig.add_subplot(1, 3, 2, sharey=ax1)
        style_axis(ax2, th)
        methods = CLAY_METHODS if res["shaft"]["cohesive"] else [a.clay_method]
        for method in methods:
            primary = method == a.clay_method
            ax2.plot([row[method] for row in slices], z, color=METHOD_COLORS[method],
                     linewidth=2.3 if primary else 1.1, alpha=1.0 if primary else 0.62,
                     label=self._method(method) if res["shaft"]["cohesive"]
                     else self.L["method_granular"], drawstyle="steps-mid")
        spt = np.array([row.get("spt", float("nan")) for row in slices], dtype=float)
        if math.isfinite(res["shaft"]["Qs_spt"]):
            ax2.plot(spt, z, color=METHOD_COLORS["spt"], linewidth=1.0,
                     linestyle=(0, (4, 3)), label=self._method("spt"))
        panel_title(ax2, th, self.L["plot_unit_shaft"])
        ax2.set_xlabel("fs (kPa)", fontsize=9)
        _legend(ax2, th, loc="best", fontsize=7.5)

        ax3 = fig.add_subplot(1, 3, 3, sharey=ax1)
        style_axis(ax3, th)
        load = np.cumsum([row[a.clay_method] * res["perimeter"] * row["h"]
                          for row in slices])
        ax3.fill_betweenx(z, 0, load, color=PLOT_PALETTE["shaft"], alpha=0.10,
                          linewidth=0, zorder=1)
        ax3.plot(load, z, color=PLOT_PALETTE["shaft"], linewidth=2.0, label="Qs(z)")
        ax3.scatter([res["Qs"] + res["Qb"]], [tip], s=42,
                    color=PLOT_PALETTE["ultimate"], zorder=6,
                    label=f"Qs + Qb = {res['Q_ult']:,.0f} kN")
        ax3.plot([res["Qs"], res["Qs"] + res["Qb"]], [tip, tip],
                 color=PLOT_PALETTE["base"], linewidth=3.0,
                 label=f"Qb = {res['Qb']:,.0f} kN")
        panel_title(ax3, th, self.L["plot_load_dist"])
        ax3.set_xlabel(f"{self.L['plot_load']} (kN)", fontsize=9)
        _legend(ax3, th, loc="upper right")

        for ax in (ax1, ax2, ax3):
            ax.axhline(a.top, color=th["fg_dim"], linewidth=0.7,
                       linestyle=(0, (1, 3)))
            if math.isfinite(a.profile.zw) and a.profile.zw <= tip:
                ax.axhline(a.profile.zw, color=PLOT_PALETTE["water"], linewidth=0.8,
                           linestyle=(0, (5, 4)))
            ax.set_xlim(left=0)
        ax1.set_ylim(tip * 1.02, 0)
        self._title(
            fig, th, "profile",
            f"D = {a.D:.2f} m · L = {a.L:.2f} m · "
            f"Qs = {res['Qs']:,.0f} kN · Qb = {res['Qb']:,.0f} kN")
        self._finish(fig)

    # ------------------------------------------------------------------ methods
    def _draw_methods(self, fig: Figure) -> None:
        th = style_figure(fig, self.theme)
        a, res = self.a, self.res
        ax1 = fig.add_subplot(1, 2, 1)
        style_axis(ax1, th, axis="x")
        shaft = [(m, res["shaft"]["Qs"][m]) for m in
                 (CLAY_METHODS if res["shaft"]["cohesive"] else [a.clay_method])]
        if math.isfinite(res["shaft"]["Qs_spt"]):
            shaft.append(("spt", res["shaft"]["Qs_spt"]))
        self._bars(ax1, th, shaft, a.clay_method)
        ax1.set_xlabel("Qs (kN)", fontsize=9)
        panel_title(ax1, th, self.L["plot_shaft"])

        ax2 = fig.add_subplot(1, 2, 2)
        style_axis(ax2, th, axis="x")
        base = [(m, res["base"]["methods"][m]["Qb"]) for m in TIP_METHODS]
        if math.isfinite(res["base"]["Qb_spt"]):
            base.append(("spt", res["base"]["Qb_spt"]))
        self._bars(ax2, th, base, a.tip_method)
        ax2.set_xlabel("Qb (kN)", fontsize=9)
        panel_title(ax2, th, self.L["plot_base"])
        self._title(
            fig, th, "methods",
            f"Q = {res['Q_ult']:,.0f} kN · W = {res['W']:,.0f} kN · "
            f"Qult,net = {res['Q_ult_net']:,.0f} kN")
        self._finish(fig)

    def _bars(self, ax, th, items, primary):
        y = np.arange(len(items))
        values = [v for _, v in items]
        colors = [METHOD_COLORS.get(key, th["accent"]) for key, _ in items]
        alphas = [1.0 if key == primary else 0.5 for key, _ in items]
        for index, (value, colour, alpha) in enumerate(zip(values, colors, alphas)):
            ax.barh(y[index], value, color=colour, alpha=alpha, height=0.62,
                    edgecolor=th["panel"], linewidth=0.7, zorder=3)
            ax.text(value, y[index], f"  {value:,.0f}", va="center", fontsize=8.2,
                    color=th["fg"], zorder=4)
        ax.set_yticks(y)
        ax.set_yticklabels([self._method(key) for key, _ in items], fontsize=8.6,
                           color=th["fg"])
        for label, (key, _) in zip(ax.get_yticklabels(), items):
            if key == primary:
                label.set_color(th["accent"])
                label.set_fontweight("bold")
        ax.axvline(0, color=th["border"], linewidth=0.8, zorder=2)
        ax.invert_yaxis()
        ax.set_xlim(0, max(values + [1.0]) * 1.18)
        ax.margins(y=0.02)

    # ------------------------------------------------------------------ length
    def _draw_length(self, fig: Figure) -> None:
        th = style_figure(fig, self.theme)
        a, res = self.a, self.res
        curve = res["length_curve"]
        if not curve:
            return _empty(fig, th, self.L["plot_no_data"])
        ax = fig.add_subplot(111)
        style_axis(ax, th)
        L = np.array([p["L"] for p in curve])
        q_ult = np.array([p["Q_ult_net"] for p in curve])
        q_all = np.array([p["Q_all"] for p in curve])
        required = res["required_length"]
        if math.isfinite(required) and required < L.max():
            ax.axvspan(required, L.max(), color=th["accent"], alpha=0.08,
                       linewidth=0, zorder=0)
            ax.text(required + 0.15, 0.95, self.L["plot_safe"], fontsize=8.0,
                    color=th["accent"], ha="left", va="top",
                    transform=ax.get_xaxis_transform())
        ax.plot(L, q_ult, color=PLOT_PALETTE["ultimate"], linewidth=2.0,
                label=self.L["plot_Q_net"])
        ax.plot(L, q_all, color=PLOT_PALETTE["allowable"], linewidth=2.3,
                label=self.L["plot_Q_all"])
        if a.n > 1:
            ax.plot(L, [p["Qg_all"] / a.n for p in curve], color=PLOT_PALETTE["base"],
                    linewidth=1.6, linestyle="-.", label=self.L["plot_group_per_pile"])
        ax.axhline(res["Q_pile"], color=PLOT_PALETTE["applied"], linestyle="--",
                   linewidth=1.6,
                   label=f"{self.L['plot_pile_load']} = {res['Q_pile']:,.0f} kN")
        ax.axvline(a.L, color=th["fg_dim"], linestyle=(0, (1, 3)), linewidth=1.1)
        ax.text(a.L - 0.12, 0.04, f"L = {a.L:.2f} m", fontsize=8.0,
                color=th["fg_dim"], ha="right", va="bottom",
                bbox=label_box(th, 0.85), transform=ax.get_xaxis_transform())
        if math.isfinite(required):
            ax.axvline(required, color=PLOT_PALETTE["design"], linewidth=1.5)
            near = np.interp(required, L, q_all)
            if L.min() <= required <= L.max():
                ax.scatter([required], [near], s=48, color=PLOT_PALETTE["design"],
                           edgecolor=th["panel"], linewidth=1.2, zorder=6)
            ax.annotate(self.L["plot_required"].format(L=required),
                        xy=(required, res["Q_pile"]), xytext=(10, 18),
                        textcoords="offset points", fontsize=8.5, color=th["fg"],
                        bbox=label_box(th),
                        arrowprops=dict(arrowstyle="-", color=th["fg_dim"], lw=0.8))
        ax.set_xlabel(f"{self.L['plot_length']} (m)", fontsize=9)
        ax.set_ylabel(f"{self.L['plot_load']} (kN)", fontsize=9)
        ax.set_xlim(L.min(), L.max())
        ax.set_ylim(bottom=0)
        _legend(ax, th, loc="upper left")
        self._title(
            fig, th, "length",
            f"{self.L['plot_pile_load']} = {res['Q_pile']:,.0f} kN · "
            + (self.L["plot_required"].format(L=required) if math.isfinite(required)
               else self.L["plot_no_data"]))
        self._finish(fig)

    # ------------------------------------------------------------------ group
    def _draw_group(self, fig: Figure) -> None:
        th = style_figure(fig, self.theme)
        a, res = self.a, self.res
        group = res["group"]
        ax = fig.add_subplot(1, 2, 1)
        style_axis(ax, th, grid=False)
        points = _positions(a)
        Bx = (a.nx - 1) * a.sx + a.D
        By = (a.ny - 1) * a.sy + a.D
        pad = max(0.6 * a.D, 0.4)
        ax.add_patch(Rectangle((-Bx / 2 - pad, -By / 2 - pad), Bx + 2 * pad, By + 2 * pad,
                               facecolor=PLOT_PALETTE["cap"], alpha=0.14,
                               edgecolor=th["border"], linewidth=0.8, zorder=1))
        ax.add_patch(Rectangle((-Bx / 2, -By / 2), Bx, By, fill=False,
                               edgecolor=PLOT_PALETTE["block"], linestyle="--",
                               linewidth=1.2, zorder=2))
        ax.axhline(0, color=th["border"], linewidth=0.6, linestyle=(0, (2, 4)), zorder=1)
        ax.axvline(0, color=th["border"], linewidth=0.6, linestyle=(0, (2, 4)), zorder=1)
        for x, y in points:
            if a.shape == "circular":
                ax.add_patch(Circle((x, y), a.D / 2, facecolor=PLOT_PALETTE["pile"],
                                    edgecolor=th["fg_dim"], linewidth=0.8, zorder=4))
            else:
                ax.add_patch(Rectangle((x - a.D / 2, y - a.D / 2), a.D, a.D,
                                       facecolor=PLOT_PALETTE["pile"],
                                       edgecolor=th["fg_dim"], linewidth=0.8, zorder=4))
        # overall dimensions, kept clear of the cap
        dim_y = By / 2 + pad + 0.45 * pad
        ax.annotate("", xy=(-Bx / 2, dim_y), xytext=(Bx / 2, dim_y),
                    arrowprops=dict(arrowstyle="<->", color=th["fg_dim"], lw=0.8),
                    zorder=5)
        ax.text(0, dim_y + 0.08, f"Bg = {Bx:.2f} m", fontsize=8.0, ha="center",
                va="bottom", color=th["fg_dim"], zorder=6)
        dim_x = Bx / 2 + pad + 0.45 * pad
        ax.annotate("", xy=(dim_x, -By / 2), xytext=(dim_x, By / 2),
                    arrowprops=dict(arrowstyle="<->", color=th["fg_dim"], lw=0.8),
                    zorder=5)
        ax.text(dim_x + 0.08, 0, f"Lg = {By:.2f} m", fontsize=8.0, ha="left",
                va="center", rotation=90, color=th["fg_dim"], zorder=6)
        lim = max(Bx, By) / 2 + 2.4 * pad
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel(f"x (m) · sx = {a.sx:.2f} m", fontsize=8.8)
        ax.set_ylabel(f"y (m) · sy = {a.sy:.2f} m", fontsize=8.8)
        panel_title(ax, th, f"{a.nx} × {a.ny} = {a.n} {self.L.get('plot_piles', 'piles')}")

        ax2 = fig.add_subplot(1, 2, 2)
        style_axis(ax2, th, axis="x")
        items = [(key, value) for key, value in group["eta"].items()
                 if math.isfinite(value)]
        if group["block"] is not None:
            items.append(("block", group["block"]["Q_ult"] / (a.n * res["Q_ult"])))
        y = np.arange(len(items))
        for index, (key, value) in enumerate(items):
            primary = key == a.efficiency_method or (key == "block"
                                                     and group["governing"] == "block")
            ax2.barh(y[index], min(value, 1.5), height=0.62,
                     color=METHOD_COLORS.get(key, th["accent"]),
                     alpha=1.0 if primary else 0.5,
                     edgecolor=th["panel"], linewidth=0.7, zorder=3)
            ax2.text(min(value, 1.5), y[index], f"  {value:.3f}", va="center",
                     fontsize=8.2, color=th["fg"], zorder=4)
        ax2.axvline(1.0, color=th["fg_dim"], linestyle=":", linewidth=1.0, zorder=2)
        ax2.text(1.02, -0.8, "η = 1.0", fontsize=7.8, color=th["fg_dim"])
        ax2.set_yticks(y)
        ax2.set_yticklabels([self.L[f"eff_{key}"] for key, _ in items], fontsize=8.6,
                            color=th["fg"])
        for label, (key, _) in zip(ax2.get_yticklabels(), items):
            if key == a.efficiency_method or (key == "block"
                                              and group["governing"] == "block"):
                label.set_color(th["accent"])
                label.set_fontweight("bold")
        ax2.invert_yaxis()
        ax2.set_xlim(0, 1.7)
        ax2.set_xlabel("η", fontsize=9)
        self._title(
            fig, th, "group",
            f"Qg,all = {group['Q_all']:,.0f} kN · {self.L['plot_governs']}: "
            f"{self.L['gov_' + group['governing']]}")
        self._finish(fig)

    # ------------------------------------------------------------------ settlement
    def _draw_settlement(self, fig: Figure) -> None:
        th = style_figure(fig, self.theme)
        a, res = self.a, self.res
        st = res["settlement"]
        raft = st["raft"]
        ax1 = fig.add_subplot(1, 2, 1)
        style_axis(ax1, th)
        rows = raft["rows"]
        if rows:
            z = [r["z"] for r in rows]
            sigma = np.array([r["sigma0"] for r in rows])
            dsigma = np.array([r["dsigma"] for r in rows])
            ax1.fill_betweenx(z, 0, sigma, color=PLOT_PALETTE["stress"], alpha=0.07,
                              linewidth=0)
            ax1.plot(sigma, z, color=PLOT_PALETTE["stress"], linewidth=1.8, label="σ'v0")
            ax1.plot(dsigma, z, color=PLOT_PALETTE["applied"], linewidth=2.0, label="Δσ")
            ax1.set_ylim(max(z) + 0.5, raft["z_raft"] - 0.5)
        ax1.axhline(raft["z_raft"], color=PLOT_PALETTE["consolidation"], linewidth=1.6)
        ax1.text(0.985, raft["z_raft"], self.L["plot_raft"], fontsize=7.8, ha="right",
                 va="bottom", color=PLOT_PALETTE["consolidation"],
                 transform=ax1.get_yaxis_transform())
        ax1.set_xlabel(f"{self.L['plot_stress']} (kPa)", fontsize=9)
        ax1.set_ylabel(f"{self.L['plot_depth']} (m)", fontsize=9)
        ax1.set_xlim(left=0)
        _legend(ax1, th, loc="lower right")
        panel_title(ax1, th, self.L["plot_raft_title"].format(z=raft["z_raft"]))

        ax2 = fig.add_subplot(1, 2, 2)
        style_axis(ax2, th, axis="y")
        items = [("single", st["single"]["s"], PLOT_PALETTE["pile"]),
                 ("raft", raft["total"], METHOD_COLORS["raft"]),
                 ("vesic", st["vesic"], METHOD_COLORS["vesic_group"])]
        if st["meyerhof"]:
            items.append(("meyerhof", st["meyerhof"]["s"], METHOD_COLORS["meyerhof_spt"]))
        x = np.arange(len(items))
        for index, (key, value, colour) in enumerate(items):
            primary = key == st["method"]
            ax2.bar(x[index], 1000 * value, width=0.6, color=colour,
                    alpha=1.0 if primary else 0.55,
                    edgecolor=th["panel"], linewidth=0.7, zorder=3)
            ax2.text(x[index], 1000 * value, f"{1000 * value:.1f}", ha="center",
                     va="bottom", fontsize=8.4, color=th["fg"], zorder=4)
        if raft["total"] > 0:
            ax2.bar(x[1], 1000 * raft["consolidation"], width=0.6, fill=False,
                    hatch="///", edgecolor=th["fg_dim"], linewidth=0.5, zorder=4)
        ax2.axhline(a.s_allow, color=PLOT_PALETTE["limit"], linestyle="--",
                    linewidth=1.4,
                    label=f"{self.L['plot_allowable']} = {a.s_allow:.0f} mm")
        ax2.set_xticks(x)
        ax2.set_xticklabels([self.L[f"plot_s_{key}"] for key, _, _ in items],
                            fontsize=8.5, color=th["fg"])
        ax2.set_ylabel(f"{self.L['plot_settlement']} (mm)", fontsize=9)
        ax2.set_ylim(0, max([1000 * v for _, v, _ in items] + [a.s_allow]) * 1.2)
        handles, labels = ax2.get_legend_handles_labels()
        handles.append(Rectangle((0, 0), 1, 1, fill=False, hatch="///",
                                 edgecolor=th["fg_dim"], linewidth=0.5))
        labels.append(self.L["plot_consolidation"])
        _legend(ax2, th, handles=handles, labels=labels, loc="upper left")
        self._title(
            fig, th, "settlement",
            f"{self.L['plot_raft']} · z = {raft['z_raft']:.2f} m · "
            f"s = {1000 * raft['total']:.1f} mm · "
            f"{self.L['plot_allowable']} = {a.s_allow:.0f} mm")
        self._finish(fig)

    # ------------------------------------------------------------------ seismic
    def _draw_seismic(self, fig: Figure) -> None:
        th = style_figure(fig, self.theme)
        a, res = self.a, self.res
        seismic = res.get("seismic")
        if not seismic:
            return _empty(fig, th, self.L["plot_no_seismic"])
        loads = seismic["loads"]
        comp, tens = seismic["compression"], seismic["tension"]
        top = max(abs(p["P"]) for p in loads) or 1.0

        ax = fig.add_subplot(1, 2, 1)
        style_axis(ax, th, grid=False)
        Bx = (a.nx - 1) * a.sx + a.D
        By = (a.ny - 1) * a.sy + a.D
        pad = max(0.6 * a.D, 0.4)
        ax.add_patch(Rectangle((-Bx / 2 - pad, -By / 2 - pad), Bx + 2 * pad, By + 2 * pad,
                               facecolor=PLOT_PALETTE["cap"], alpha=0.14,
                               edgecolor=th["border"]))
        for p in loads:
            colour = PLOT_PALETTE["applied"] if p["P"] < 0 else PLOT_PALETTE["shaft"]
            radius = a.D / 2 * (0.55 + 0.45 * abs(p["P"]) / top)
            ax.add_patch(Circle((p["x"], p["y"]), radius, facecolor=colour, alpha=0.85,
                                edgecolor=th["fg_dim"], linewidth=0.7, zorder=4))
            ax.text(p["x"], p["y"] - a.D * 0.78, f"{p['P']:,.0f}", ha="center",
                    va="top", fontsize=7.8, color=th["fg"], zorder=5)
        pmax = max(loads, key=lambda item: item["P"])
        pmin = min(loads, key=lambda item: item["P"])
        ax.text(0.01, 0.99,
                f"Pmax = {pmax['P']:,.0f} kN\nPmin = {pmin['P']:,.0f} kN",
                transform=ax.transAxes, ha="left", va="top", fontsize=8.0,
                color=th["fg"], bbox=label_box(th, 0.85), zorder=7)
        lim = max(Bx, By) / 2 + 2.2 * pad
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel(f"B — M_B = {a.M_B:,.0f} kN·m", fontsize=9)
        ax.set_ylabel(f"L — M_L = {a.M_L:,.0f} kN·m", fontsize=9)
        panel_title(ax, th, f"V = {a.V_E:,.0f} kN")
        handles = [Rectangle((0, 0), 1, 1, facecolor=PLOT_PALETTE["shaft"],
                             label=self.L["plot_compression"]),
                   Rectangle((0, 0), 1, 1, facecolor=PLOT_PALETTE["applied"],
                             label=self.L["plot_tension"])]
        _legend(ax, th, handles=handles, loc="upper center", ncol=2,
                bbox_to_anchor=(0.5, -0.12))

        ax2 = fig.add_subplot(1, 2, 2)
        style_axis(ax2, th, axis="y")
        order = sorted(range(len(loads)), key=lambda i: loads[i]["P"])
        values = [loads[i]["P"] for i in order]
        colours = [PLOT_PALETTE["applied"] if v < 0 else PLOT_PALETTE["shaft"]
                   for v in values]
        ax2.bar(range(len(values)), values, color=colours, width=0.7,
                edgecolor=th["panel"], linewidth=0.7, zorder=3)
        if len(values) <= 16:
            for index, value in enumerate(values):
                ax2.text(index, value, f"{value:,.0f}", ha="center",
                         va="bottom" if value >= 0 else "top", fontsize=6.8,
                         color=th["fg"], zorder=4)
        ax2.axhline(comp["Q_all"], color=PLOT_PALETTE["allowable"], linestyle="--",
                    linewidth=1.5, label=f"Qall,E = {comp['Q_all']:,.0f} kN")
        ax2.axhline(-tens["T_all"], color=PLOT_PALETTE["limit"], linestyle="--",
                    linewidth=1.5,
                    label=f"Tall = {tens['T_all']:,.0f} kN ({self.L['plot_tension']})")
        ax2.axhline(0, color=th["border"], linewidth=1.0)
        ax2.set_xticks([])
        ax2.set_xlabel(self.L["plot_piles_sorted"], fontsize=9)
        ax2.set_ylabel(f"{self.L['plot_pile_force']} (kN)", fontsize=9)
        span = max(comp["Q_all"], tens["T_all"], top) * 1.3
        ax2.set_ylim(-span, span)
        ax2.set_xlim(-0.6, len(values) - 0.4)
        group = seismic.get("group_compression")
        if group is not None and group["P"] > 0:
            check = res["checks"]["seismic_group_compression"]
            status = self.L["ok_short"] if check["status"] == "OK" else self.L["notok_short"]
            ax2.set_title(self.L["plot_group_compression"].format(u=group["utilisation"],
                                                                   status=status),
                          fontsize=9, color=PLOT_PALETTE["applied"]
                          if check["status"] != "OK" else th["fg"])
        _legend(ax2, th, loc="lower right")
        self._title(
            fig, th, "seismic",
            f"V = {a.V_E:,.0f} kN · M_B = {a.M_B:,.0f} kN·m · "
            f"M_L = {a.M_L:,.0f} kN·m")
        self._finish(fig)


def _positions(a):
    from .group import positions
    return positions(a.nx, a.ny, a.sx, a.sy)


# --------------------------------------------------------------------------- #
#  Rock socket
# --------------------------------------------------------------------------- #

class SocketPlotter(_Base):
    """Draws the figures of one finished `SocketAnalysis`."""

    keys = SOCKET_PLOT_KEYS

    def draw(self, key: str, fig: Figure) -> None:
        if key not in SOCKET_PLOT_KEYS:
            raise ValueError(f"unknown figure: {key}")
        getattr(self, f"_draw_{key}")(fig)

    def _side_label(self, key: str) -> str:
        return self.L.get(f"side_{key}", key)

    def _draw_socket_section(self, fig: Figure) -> None:
        th = style_figure(fig, self.theme)
        ax = fig.add_subplot(111)
        style_axis(ax, th, grid=False)
        s, res = self.a, self.res
        D, Ls = s.D, res["Ls_check"]
        tip = s.rock_depth + Ls
        bottom = tip + max(2.0 * D, 0.25 * tip, 1.0)
        half = max(0.45 * bottom, 3.0 * D)
        fills = self._fills()
        ax.add_patch(Rectangle((-half, 0), 2 * half, s.rock_depth,
                               facecolor=fills["granular"], edgecolor=th["border"],
                               linewidth=0.5, zorder=1))
        ax.add_patch(Rectangle((-half, s.rock_depth), 2 * half, bottom - s.rock_depth,
                               facecolor=fills["rock"], edgecolor=th["border"], hatch="//",
                               linewidth=0.5, zorder=1))
        ax.text(-half * 0.97, s.rock_depth / 2, self.L["plot_overburden"],
                fontsize=8.2, va="center", color=th["fg"],
                bbox=label_box(th, 0.82), zorder=6)
        ax.text(-half * 0.97, 0.5 * (s.rock_depth + bottom),
                f"{self.L['plot_rock']}: qu = {s.qu:.1f} MPa", fontsize=8.2,
                va="center", color=th["fg"], bbox=label_box(th, 0.82), zorder=6)
        if s.zw < bottom:
            self._water(ax, s.zw)
        ax.axvline(0, color=th["border"], linewidth=0.7,
                   linestyle=(0, (2, 4)), zorder=2)
        ax.add_patch(Rectangle((-D / 2, s.top), D, s.rock_depth - s.top,
                               facecolor=PLOT_PALETTE["pile"], edgecolor=th["border"],
                               linewidth=0.8, zorder=5))
        ax.add_patch(Rectangle((-D / 2, s.rock_depth), D, Ls,
                               facecolor=PLOT_PALETTE["ultimate"], alpha=0.9,
                               edgecolor=th["border"], linewidth=0.8, zorder=5))
        ax.text(0, s.rock_depth + Ls / 2, self.L["plot_socket"], fontsize=7.8,
                ha="center", va="center", rotation=90, color=th["bg"], zorder=6)
        ax.axhline(s.rock_depth, color=PLOT_PALETTE["limit"], linewidth=1.0,
                   linestyle=(0, (4, 3)), zorder=4)
        ax.text(half * 0.97, s.rock_depth, self.L["plot_rock_surface"], fontsize=7.8,
                ha="right", va="bottom", color=th["fg"], zorder=6)
        arrow_top = s.top - max(0.12 * bottom, 1.0)
        ax.annotate("", xy=(0, s.top), xytext=(0, arrow_top),
                    arrowprops=dict(arrowstyle="-|>", color=PLOT_PALETTE["applied"], lw=2.0),
                    zorder=7)
        ax.text(0, arrow_top, f"Q = {s.Q:,.0f} kN", fontsize=8.6, ha="center",
                va="bottom", color=th["fg"], bbox=label_box(th), zorder=8)
        x_dim = D * 1.2
        ax.annotate("", xy=(x_dim, s.rock_depth), xytext=(x_dim, tip),
                    arrowprops=dict(arrowstyle="<->", color=th["fg_dim"], lw=0.9),
                    zorder=7)
        ax.text(x_dim + 0.1, s.rock_depth + Ls / 2, f"Ls = {Ls:.2f} m", fontsize=8.6,
                va="center", color=th["fg"], bbox=label_box(th), zorder=8)
        ax.text(x_dim + 0.1, s.rock_depth, f"{s.rock_depth:.2f} m", fontsize=7.8,
                va="bottom", color=th["fg"], zorder=8)
        ax.set_xlim(-half, half)
        ax.set_ylim(bottom, arrow_top - 0.8)
        ax.set_xlabel("x (m)", fontsize=9)
        ax.set_ylabel(f"{self.L['plot_depth']} z (m)", fontsize=9)
        self._title(fig, th, "socket_section",
                    f"D = {D:.2f} m · Ls = {Ls:.2f} m · qu = {s.qu:.1f} MPa")
        self._finish(fig)

    def _hbar(self, ax, th, values, design_key):
        side = self.res["side"]
        y = np.arange(len(SOCKET_SIDE_METHODS))
        for index, key in enumerate(SOCKET_SIDE_METHODS):
            value = values[key]
            if not math.isfinite(value):
                continue
            in_range = side[key]["in_range"]
            ax.barh(y[index], value, height=0.62,
                    color=PLOT_PALETTE["ultimate"] if key == design_key
                    else PLOT_PALETTE["shaft"],
                    alpha=1.0 if in_range else 0.3,
                    hatch=None if in_range else "//",
                    edgecolor=th["panel"], linewidth=0.6, zorder=3)
            ax.text(value, y[index], f"  {value:,.2f}" if value < 100
                    else f"  {value:,.0f}", va="center", fontsize=8.0,
                    color=th["fg"], zorder=4)
        ax.set_yticks(y)
        ax.set_yticklabels([self._side_label(key) for key in SOCKET_SIDE_METHODS],
                           fontsize=8.5, color=th["fg"])
        for label, key in zip(ax.get_yticklabels(), SOCKET_SIDE_METHODS):
            if key == design_key:
                label.set_color(th["accent"])
                label.set_fontweight("bold")
        ax.invert_yaxis()
        ax.margins(y=0.02)

    def _draw_socket_side(self, fig: Figure) -> None:
        th = style_figure(fig, self.theme)
        res = self.res
        ax = fig.add_subplot(111)
        style_axis(ax, th, axis="x")
        values = {key: res["side"][key]["fs"] for key in SOCKET_SIDE_METHODS}
        self._hbar(ax, th, values, res["design"])
        ax.axvline(res["fs_design"], color=PLOT_PALETTE["design"], linewidth=1.6,
                   label=f"{self.L['plot_design']} = {res['fs_design']:,.0f} kPa")
        ax.set_xlabel("fs (kPa)", fontsize=9)
        ax.set_xlim(0, max(values.values()) * 1.18)
        handles = [Line2D([0], [0], color=PLOT_PALETTE["design"], linewidth=1.6,
                          label=f"{self.L['plot_design']} = {res['fs_design']:,.0f} kPa"),
                   Rectangle((0, 0), 1, 1, facecolor=PLOT_PALETTE["shaft"], alpha=0.3,
                             hatch="//", label=self.L["plot_out_of_range"])]
        _legend(ax, th, handles=handles, loc="lower right")
        self._title(fig, th, "socket_side", f"qu = {res['qu_side']:.1f} MPa")
        self._finish(fig)

    def _draw_socket_length(self, fig: Figure) -> None:
        th = style_figure(fig, self.theme)
        res = self.res
        ax = fig.add_subplot(111)
        style_axis(ax, th, axis="x")
        values = {key: res["side"][key]["Ls_req"] for key in SOCKET_SIDE_METHODS}
        self._hbar(ax, th, values, res["design"])
        handles = []
        if math.isfinite(res["Ls_design"]):
            ax.axvline(res["Ls_design"], color=PLOT_PALETTE["design"], linewidth=1.6)
            handles.append(Line2D([0], [0], color=PLOT_PALETTE["design"], linewidth=1.6,
                                  label=self.L["plot_design_length"].format(
                                      Ls=res["Ls_design"])))
        if res["Ls"] > 0:
            ax.axvline(res["Ls"], color=PLOT_PALETTE["applied"], linestyle="--",
                       linewidth=1.4)
            handles.append(Line2D([0], [0], color=PLOT_PALETTE["applied"], linestyle="--",
                                  linewidth=1.4,
                                  label=self.L["plot_checked_length"].format(Ls=res["Ls"])))
        finite = [v for v in values.values() if math.isfinite(v)] + [res["Ls"], 1.0]
        ax.set_xlim(0, max(finite) * 1.2)
        ax.set_xlabel("Ls (m)", fontsize=9)
        if handles:
            _legend(ax, th, handles=handles, loc="lower right")
        self._title(fig, th, "socket_length", f"Q = {res['Q']:,.0f} kN")
        self._finish(fig)

    def _draw_socket_settlement(self, fig: Figure) -> None:
        th = style_figure(fig, self.theme)
        s, res = self.a, self.res
        top = max(res["Ls_check"],
                  res["Ls_design"] if math.isfinite(res["Ls_design"]) else 0.0,
                  3.0 * s.D) * 1.6
        curve = s.settlement_curve(np.linspace(s.D, max(top, 2.0 * s.D), 40))
        ax = fig.add_subplot(111)
        style_axis(ax, th)
        Ls = np.array([p["Ls"] for p in curve])
        total = np.array([1000 * p["rw"] for p in curve])
        ax.fill_between(Ls, 0, total, color=PLOT_PALETTE["ultimate"], alpha=0.08,
                        linewidth=0)
        ax.plot(Ls, total, color=PLOT_PALETTE["ultimate"], linewidth=2.2,
                label=self.L["plot_rw"])
        ax.plot(Ls, [1000 * p["rw_side"] for p in curve], color=PLOT_PALETTE["shaft"],
                linewidth=1.6, linestyle="--", label=self.L["plot_rw_side"])
        ax.plot(Ls, [1000 * p["vesic"] for p in curve], color=PLOT_PALETTE["design"],
                linewidth=1.6, linestyle="-.", label=self.L["plot_vesic_socket"])
        current = res["settlement"]
        selected_mm = 1000.0 * current["s"]
        ax.scatter([current["Ls"]], [selected_mm], s=52,
                   color=PLOT_PALETTE["applied"], zorder=6, edgecolor=th["panel"],
                   linewidth=1.2)
        ax.annotate(f"{selected_mm:.1f} mm", xy=(current["Ls"], selected_mm),
                    xytext=(10, 12), textcoords="offset points", fontsize=8.5,
                    color=th["fg"], bbox=label_box(th),
                    arrowprops=dict(arrowstyle="-", color=th["fg_dim"], lw=0.8))
        ax.set_xlabel("Ls (m)", fontsize=9)
        ax.set_ylabel(f"{self.L['plot_settlement']} (mm)", fontsize=9)
        ax.set_ylim(bottom=0)
        _legend(ax, th, loc="upper right")
        self._title(fig, th, "socket_settlement",
                    f"Ls = {current['Ls']:.2f} m · s = {selected_mm:.1f} mm · "
                    f"Em = {res['modulus']['Em']:,.0f} MPa")
        self._finish(fig)


def available_figures(analysis=None) -> list:
    """The figures that can be drawn for the analysis just run: the seismic
    one only when the earthquake is on; per-log keys for a borehole envelope."""
    if analysis is not None and analysis.results.get("envelope"):
        return [f"log{index}:{key}" for index, child in enumerate(analysis.analyses.values())
                for key in available_figures(child)]
    if analysis is not None and "Ls_check" in analysis.results:
        return list(SOCKET_PLOT_KEYS)
    if analysis is not None and not analysis.results.get("seismic"):
        return [key for key in PLOT_KEYS if key != "seismic"]
    return list(PLOT_KEYS)


__all__ = ["PLOT_KEYS", "SOCKET_PLOT_KEYS", "Plotter", "SocketPlotter", "available_figures"]
