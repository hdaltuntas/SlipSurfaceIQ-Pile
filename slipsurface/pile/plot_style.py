"""
Matplotlib styling shared by plotting.py (the analysis figures) and
study_plots.py (the study figures): every figure is drawn in the dark screen
theme or the paper report theme.

The look is deliberately quiet: one sans-serif family, a left-aligned title
with a short subtitle, hairline rules, soft grids and no chart junk.  The
same helpers keep the screen and the PDF report visually identical.
"""

from typing import Dict

from matplotlib.lines import Line2D

from .config import THEMES

#: One sans-serif family for figures: crisp on screen and in print
TITLE_FONT = "DejaVu Sans"
BODY_FONT = "DejaVu Sans"

#: Title / subtitle / panel sizes in points
TITLE_SIZE = 15.0
SUBTITLE_SIZE = 9.5
PANEL_SIZE = 10.0


def resolve_theme(theme) -> Dict[str, str]:
    """A theme name ('dark' / 'paper') or an already-resolved dict."""
    return THEMES[theme] if isinstance(theme, str) else theme


def style_figure(fig, theme) -> Dict[str, str]:
    """Sets the figure background to the theme colour and returns the
    resolved theme dict (pass straight to style_axis / annotate_point)."""
    th = resolve_theme(theme)
    fig.patch.set_facecolor(th['bg'])
    return th


def style_axis(ax, th: Dict[str, str], grid: bool = True, axis: str = 'both'):
    """Flat, low-chrome axis: no top/right spine, a soft grid and quiet ticks."""
    ax.set_facecolor(th['panel'])
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    for s in ('left', 'bottom'):
        ax.spines[s].set_color(th['border'])
        ax.spines[s].set_linewidth(0.8)
    if grid:
        ax.grid(True, axis=axis, color=th.get('grid', th['border']),
                linewidth=0.7, alpha=0.9, zorder=0)
    ax.set_axisbelow(True)
    ax.tick_params(colors=th['fg_dim'], labelsize=9, length=3, width=0.8,
                   color=th['border'], pad=4)
    ax.xaxis.label.set_color(th['fg_dim'])
    ax.yaxis.label.set_color(th['fg_dim'])
    ax.xaxis.label.set_size(9.5)
    ax.yaxis.label.set_size(9.5)
    ax.title.set_color(th['fg'])


def panel_title(ax, th: Dict[str, str], text: str, size: float = PANEL_SIZE):
    """A small left-aligned heading above one panel of a figure."""
    ax.set_title(text, loc='left', fontsize=size, color=th['fg'], pad=8,
                 fontweight='bold')


def label_box(th: Dict[str, str], alpha: float = 0.95) -> dict:
    """Rounded label bbox kwargs matching the theme."""
    return dict(boxstyle='round,pad=0.34', fc=th['panel'], ec=th['border'],
                lw=0.7, alpha=alpha)


def annotate_point(ax, x: float, y: float, label: str, th: Dict[str, str],
                   color: str, dx: float = 22, dy: float = 0,
                   ha: str = 'left', va: str = 'center', fontsize: float = 8.8):
    """A small coloured dot at (x, y) with a themed label, connected by a
    thin line when offset."""
    ax.scatter([x], [y], s=28, color=color, zorder=5,
               edgecolor=th['panel'], linewidth=1.1)
    arrow = (dict(arrowstyle='-', color=th['fg_dim'], lw=0.7,
                  shrinkA=0, shrinkB=6) if (dx or dy) else None)
    ax.annotate(label, xy=(x, y), xytext=(dx, dy), textcoords='offset points',
                ha=ha, va=va, fontsize=fontsize, color=th['fg'],
                bbox=label_box(th), arrowprops=arrow)


def figure_header(fig, th: Dict[str, str], title: str, subtitle: str = "",
                  size: float = TITLE_SIZE) -> None:
    """Left-aligned title and subtitle, with a hairline under them."""
    fig.suptitle(title, x=0.012, y=0.987, ha='left', va='top',
                 fontfamily=TITLE_FONT, fontsize=size, fontweight='bold',
                 color=th['fg'])
    if subtitle:
        fig.text(0.012, 0.945, subtitle, ha='left', va='top',
                 fontfamily=BODY_FONT, fontsize=SUBTITLE_SIZE,
                 color=th['fg_dim'])
        line_y = 0.923
    else:
        line_y = 0.945
    fig.add_artist(Line2D([0.012, 0.988], [line_y, line_y],
                          transform=fig.transFigure, color=th['border'],
                          linewidth=0.8, zorder=0))


def figure_title(fig, th: Dict[str, str], text: str, size: float = TITLE_SIZE):
    """The figure's own title, kept for callers that only need a heading."""
    figure_header(fig, th, text, size=size)


def figure_footer(fig, th: Dict[str, str], text: str) -> None:
    """A quiet source/units note at the bottom of the figure."""
    fig.text(0.012, 0.008, text, ha='left', va='bottom',
             fontsize=7.5, color=th['muted'])
