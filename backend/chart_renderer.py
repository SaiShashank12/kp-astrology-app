"""
chart_renderer.py — Circular KP birth chart wheel using matplotlib.

Draws:
- Outer zodiac ring (12 signs)
- 27 Nakshatra segments
- 12 Placidus house divisions
- Planet glyphs at their sidereal positions
- House numbers at cusp midpoints
- Ascendant marker
"""

import math
import numpy as np
import matplotlib
matplotlib.use("Agg")  # Non-interactive backend for Streamlit
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import Arc, FancyArrowPatch
from matplotlib.lines import Line2D
from typing import List

from backend.models import KPChart, PlanetInfo, CuspInfo
from backend.constants import (
    SIGN_SYMBOLS, PLANET_SYMBOLS, PLANET_COLORS, SIGNS
)


# ─────────────────────────────────────────────
# Radius constants
# ─────────────────────────────────────────────
R_OUTER      = 1.00  # outer zodiac ring edge
R_SIGN_INNER = 0.85  # inner edge of sign ring
R_NAK_OUTER  = 0.85  # outer edge of nakshatra ring
R_NAK_INNER  = 0.75  # inner edge of nakshatra ring
R_HOUSE_RING = 0.75  # house division lines up to here
R_PLANET     = 0.60  # planet glyphs placed here
R_HOUSE_NUM  = 0.45  # house numbers placed here
R_INNER      = 0.30  # inner circle (birth info)

SIGN_COLORS = [
    "#FF6B6B", "#FFB347", "#FFD700", "#90EE90",
    "#87CEEB", "#DDA0DD", "#FF6B6B", "#FFB347",
    "#FFD700", "#90EE90", "#87CEEB", "#DDA0DD",
]

NAK_COLORS = ["#F0F4FF", "#E8F0F8"]   # alternating light colors for nakshatra segments


# ─────────────────────────────────────────────
# Geometry helpers
# ─────────────────────────────────────────────

def _deg_to_xy(deg: float, radius: float):
    """Convert astrological degree to (x, y). 0° Aries = East (right), counter-clockwise."""
    # Astrological convention: 0° at right (East), counter-clockwise
    rad = math.radians(deg)
    x = radius * math.cos(rad)
    y = radius * math.sin(rad)
    return x, y


def _lon_to_angle(longitude: float, asc_lon: float) -> float:
    """
    Convert sidereal longitude to chart angle.
    The Ascendant is always placed at the left (180° in matplotlib terms).
    Rotation: chart_angle = 180° - (lon - asc_lon)
    """
    offset = (longitude - asc_lon) % 360.0
    chart_angle = (180.0 - offset) % 360.0
    return chart_angle


# ─────────────────────────────────────────────
# Main chart renderer
# ─────────────────────────────────────────────

def render_chart(
    chart: KPChart,
    figsize: float = 9.0,
    show_aspects: bool = True,
    include_outers: bool = True,
) -> plt.Figure:
    """
    Render the KP birth chart wheel and return a matplotlib Figure.
    Optionally draws Western aspect chords across the inner hub.
    """
    fig, ax = plt.subplots(figsize=(figsize, figsize), facecolor="#1A1A2E")
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_xlim(-1.2, 1.2)
    ax.set_ylim(-1.2, 1.2)
    fig.patch.set_facecolor("#1A1A2E")

    asc_lon = chart.lagna_longitude

    # ── Outer background circle ──
    outer_circle = plt.Circle((0, 0), R_OUTER, color="#2D2D44", zorder=0)
    ax.add_patch(outer_circle)

    # ── 1. Draw 12 Zodiac Sign sectors ──
    _draw_sign_ring(ax, asc_lon)

    # ── 2. Draw 27 Nakshatra sectors ──
    _draw_nakshatra_ring(ax, asc_lon)

    # ── 3. Draw Placidus House lines ──
    _draw_house_lines(ax, chart.cusps, asc_lon)

    # ── 4. Draw House numbers ──
    _draw_house_numbers(ax, chart.cusps, asc_lon)

    # ── 5. Draw Western Aspect Lines ──
    if show_aspects:
        _draw_aspect_lines(ax, chart, asc_lon)

    # ── 6. Draw Planets (Main + Outers) ──
    display_planets = list(chart.planets)
    if include_outers and hasattr(chart, "outer_planets") and chart.outer_planets:
        display_planets.extend(chart.outer_planets)
    _draw_planets(ax, display_planets, asc_lon)

    # ── 7. Inner circle & chart info ──
    inner = plt.Circle((0, 0), R_INNER, color="#0F0F1E", zorder=5)
    ax.add_patch(inner)

    ax.text(0, 0.12, chart.name or "Birth Chart", ha="center", va="center",
            fontsize=9, color="white", fontweight="bold", zorder=10)
    ax.text(0, 0.02, f"{chart.birth_date}  {chart.birth_time}", ha="center", va="center",
            fontsize=7, color="#AAAACC", zorder=10)
    ax.text(0, -0.07, chart.birth_place, ha="center", va="center",
            fontsize=6.5, color="#AAAACC", zorder=10)
    ax.text(0, -0.17, f"KP Ayanamsa: {chart.ayanamsa:.4f}°", ha="center", va="center",
            fontsize=6, color="#8888AA", zorder=10)

    # ── 8. Legend ──
    _draw_legend(ax, display_planets)

    plt.tight_layout(pad=0.5)
    return fig


def render_jyotichart_north(chart: KPChart) -> str:
    """
    Render North Indian Kundali SVG using the specialized open-source 'jyotichart' library.
    Returns the SVG content string.
    """
    try:
        import jyotichart
        import tempfile
        import os

        nc = jyotichart.NorthChart("Lagna", chart.name or "Birth Chart")
        nc.set_ascendantsign(chart.lagna_sign)

        planet_map = {
            "Sun": jyotichart.SUN,
            "Moon": jyotichart.MOON,
            "Mars": jyotichart.MARS,
            "Mercury": jyotichart.MERCURY,
            "Jupiter": jyotichart.JUPITER,
            "Venus": jyotichart.VENUS,
            "Saturn": jyotichart.SATURN,
            "Rahu": jyotichart.RAHU,
            "Ketu": jyotichart.KETU,
        }
        planet_colors = {
            "Sun": "#FFB300",
            "Moon": "#90CAF9",
            "Mars": "#EF9A9A",
            "Mercury": "#A5D6A7",
            "Jupiter": "#FFE082",
            "Venus": "#F48FB1",
            "Saturn": "#B0BEC5",
            "Rahu": "#CE93D8",
            "Ketu": "#FFCCBC",
        }

        for p in chart.planets:
            if p.name in planet_map:
                jp = planet_map[p.name]
                deg = int(p.degree_in_sign)
                r = " ℞" if p.is_retrograde else ""
                sym = f"{p.name[:2]}{r} {deg}°"
                nc.add_planet(
                    jp,
                    sym,
                    p.house,
                    retrograde=p.is_retrograde,
                    colour=planet_colors.get(p.name, "white"),
                )

        nc.updatechartcfg(
            aspect=False,
            clr_background="#0D0D2B",
            clr_outbox="#9B59B6",
            clr_line="#7C4DFF",
            clr_sign="#E0D4FF",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            nc.draw(tmpdir, "chart", "svg")
            svg_file = os.path.join(tmpdir, "chart.svg")
            if os.path.exists(svg_file):
                with open(svg_file, encoding="utf-16", errors="ignore") as f:
                    svg_content = f.read()
                # Clean up problematic metadata & fallback message
                svg_content = svg_content.replace('charset="utf-16"', '')
                svg_content = svg_content.replace("Sorry, your browser does not support inline SVG.", "")
                return svg_content

    except Exception:
        pass
    return ""


def render_north_indian_chart(
    chart: KPChart,
    figsize: float = 8.0,
    include_outers: bool = False,
    lagna_label: str = "ASC / LAGNA",
    accent_color: str = "#B388FF",
    line_color: str = "#7C4DFF",
    planet_color: str = "#FFF59D",
) -> plt.Figure:
    """
    Render traditional North Indian (Diamond / Kundali) chart.
    Features:
    - 12 houses with fixed positions (H1 at top diamond, counter-clockwise)
    - Kendra houses (1, 4, 7, 10) highlighted
    - Zodiac sign numbers (1..12) dynamically calculated from Lagna sign
    - Planet glyphs, names, retrogrades, and exact degrees in sign
    - Royal Vedic dark theme with glowing lilac borders
    """
    fig, ax = plt.subplots(figsize=(figsize, figsize), facecolor='#0F0F1E')
    ax.set_facecolor('#0F0F1E')
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.02)
    ax.axis('off')

    # Outer square background
    rect = plt.Rectangle((0, 0), 1, 1, facecolor='#16162A', edgecolor=accent_color, linewidth=2.5)
    ax.add_patch(rect)

    # Draw geometric lines
    lines = [
        [(0,0), (1,1)], [(0,1), (1,0)],
        [(0.5, 1), (1, 0.5)], [(1, 0.5), (0.5, 0)], [(0.5, 0), (0, 0.5)], [(0, 0.5), (0.5, 1)]
    ]
    for p1, p2 in lines:
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=line_color, lw=1.6, alpha=0.9)

    # Kendra houses highlight (1, 4, 7, 10)
    kendras = [
        [(0.5, 0.5), (0.25, 0.75), (0.5, 1.0), (0.75, 0.75)],
        [(0.5, 0.5), (0.25, 0.75), (0, 0.5), (0.25, 0.25)],
        [(0.5, 0.5), (0.25, 0.25), (0.5, 0), (0.75, 0.25)],
        [(0.5, 0.5), (0.75, 0.25), (1, 0.5), (0.75, 0.75)],
    ]
    for pts in kendras:
        poly = mpatches.Polygon(pts, facecolor='#251842', alpha=0.55, edgecolor='#9575CD', linewidth=0.8)
        ax.add_patch(poly)

    lagna_idx = SIGNS.index(chart.lagna_sign) if chart.lagna_sign in SIGNS else 0

    house_centers = {
        1: (0.50, 0.77), 2: (0.22, 0.90), 3: (0.09, 0.77), 4: (0.22, 0.50),
        5: (0.09, 0.23), 6: (0.22, 0.10), 7: (0.50, 0.23), 8: (0.78, 0.10),
        9: (0.91, 0.23), 10: (0.78, 0.50), 11: (0.91, 0.77), 12: (0.78, 0.90),
    }
    sign_num_pos = {
        1: (0.50, 0.58), 2: (0.28, 0.78), 3: (0.18, 0.70), 4: (0.38, 0.50),
        5: (0.18, 0.30), 6: (0.28, 0.22), 7: (0.50, 0.42), 8: (0.72, 0.22),
        9: (0.82, 0.30), 10: (0.62, 0.50), 11: (0.82, 0.70), 12: (0.72, 0.78),
    }

    all_planets = list(chart.planets)
    if include_outers and hasattr(chart, "outer_planets") and chart.outer_planets:
        all_planets.extend(chart.outer_planets)

    house_planets = {h: [] for h in range(1, 13)}
    for p in all_planets:
        if 1 <= p.house <= 12:
            house_planets[p.house].append(p)

    for h in range(1, 13):
        # Sign number (1=Aries ... 12=Pisces)
        sign_n = ((lagna_idx + (h - 1)) % 12) + 1
        sx, sy = sign_num_pos[h]
        ax.text(sx, sy, str(sign_n), fontsize=10.5, color='#C5CAE9', fontweight='bold', ha='center', va='center')

        if h == 1:
            ax.text(0.5, 0.93, lagna_label, fontsize=7.5, color='#FFD54F', fontweight='bold', ha='center', va='center')

        cx, cy = house_centers[h]
        plist = house_planets[h]
        if plist:
            lines_p = []
            for pl in plist:
                r = ' ℞' if pl.is_retrograde else ''
                sym = PLANET_SYMBOLS.get(pl.name, pl.name[:2])
                lines_p.append(f"{sym} {pl.name[:2]}{r} {int(pl.degree_in_sign)}°")
            ax.text(cx, cy, '\n'.join(lines_p), fontsize=8.0, color=planet_color, fontweight='bold', ha='center', va='center', linespacing=1.25)

    plt.tight_layout(pad=0.5)
    return fig


def _draw_aspect_lines(ax, chart: KPChart, asc_lon: float):
    """Draw Western aspect chords inside the chart center."""
    try:
        from backend.western import calculate_aspects
        aspects = calculate_aspects(chart, include_outers=True, include_angles=False)
        positions = {p.name: p.longitude for p in chart.planets}
        if hasattr(chart, "outer_planets"):
            for op in chart.outer_planets:
                positions[op.name] = op.longitude

        r_chord = R_INNER
        for asp in aspects:
            if asp.body1 in positions and asp.body2 in positions:
                ang1 = _lon_to_angle(positions[asp.body1], asc_lon)
                ang2 = _lon_to_angle(positions[asp.body2], asc_lon)
                x1, y1 = _deg_to_xy(ang1, r_chord)
                x2, y2 = _deg_to_xy(ang2, r_chord)

                lw = 1.1 if asp.orb < 2.5 else 0.7
                alpha = 0.6 if asp.orb < 2.5 else 0.35
                ax.plot([x1, x2], [y1, y2], color=asp.color, linewidth=lw, alpha=alpha, zorder=4)
    except Exception:
        pass


def _draw_sign_ring(ax, asc_lon: float):
    """Draw 12 zodiac sign sectors in the outer ring."""
    for i, sign in enumerate(SIGNS):
        # Longitude of sign start = i * 30
        sign_start_lon = i * 30.0
        angle_start = _lon_to_angle(sign_start_lon, asc_lon)
        angle_end = _lon_to_angle(sign_start_lon + 30.0, asc_lon)

        # Correct arc direction (counter-clockwise in our convention)
        a1 = angle_start
        a2 = angle_end
        # matplotlib draws counter-clockwise, our coords are also CCW
        wedge = mpatches.Wedge(
            center=(0, 0),
            r=R_OUTER,
            theta1=a2, theta2=a1,  # reversed for CCW
            width=R_OUTER - R_SIGN_INNER,
            facecolor=SIGN_COLORS[i],
            edgecolor="#1A1A2E",
            linewidth=0.5,
            alpha=0.8,
            zorder=1,
        )
        ax.add_patch(wedge)

        # Sign symbol label
        mid_angle = _lon_to_angle(sign_start_lon + 15.0, asc_lon)
        r_label = (R_OUTER + R_SIGN_INNER) / 2
        lx, ly = _deg_to_xy(mid_angle, r_label)
        ax.text(lx, ly, SIGN_SYMBOLS[sign], ha="center", va="center",
                fontsize=9, color="#1A1A2E", fontweight="bold", zorder=3)


def _draw_nakshatra_ring(ax, asc_lon: float):
    """Draw 27 nakshatra segments in the inner ring."""
    nak_span = 360.0 / 27.0  # 13.333°
    from backend.constants import NAKSHATRAS
    for i, nak in enumerate(NAKSHATRAS):
        nak_start_lon = nak["start"]
        angle_start = _lon_to_angle(nak_start_lon, asc_lon)
        angle_end = _lon_to_angle(nak_start_lon + nak_span, asc_lon)

        color = NAK_COLORS[i % 2]
        wedge = mpatches.Wedge(
            center=(0, 0),
            r=R_NAK_OUTER,
            theta1=angle_end, theta2=angle_start,
            width=R_NAK_OUTER - R_NAK_INNER,
            facecolor=color,
            edgecolor="#555577",
            linewidth=0.3,
            alpha=0.7,
            zorder=1,
        )
        ax.add_patch(wedge)

        # Nakshatra abbreviated label (first 3 chars)
        mid_angle = _lon_to_angle(nak_start_lon + nak_span / 2, asc_lon)
        r_label = (R_NAK_OUTER + R_NAK_INNER) / 2
        lx, ly = _deg_to_xy(mid_angle, r_label)
        ax.text(lx, ly, nak["name"][:3], ha="center", va="center",
                fontsize=4.0, color="#222244", fontweight="bold",
                rotation=mid_angle - 90, rotation_mode="anchor", zorder=3)


def _draw_house_lines(ax, cusps: List[CuspInfo], asc_lon: float):
    """Draw radial lines for each house cusp."""
    for cusp in cusps:
        angle = _lon_to_angle(cusp.longitude, asc_lon)
        x0, y0 = _deg_to_xy(angle, R_NAK_INNER)
        x1, y1 = _deg_to_xy(angle, 0.0)  # centre

        lw = 1.5 if cusp.house in (1, 4, 7, 10) else 0.7
        color = "#FFFFFF" if cusp.house in (1, 4, 7, 10) else "#8888BB"
        ax.plot([x0, x1], [y0, y1], color=color, linewidth=lw, zorder=4)


def _draw_house_numbers(ax, cusps: List[CuspInfo], asc_lon: float):
    """Place house numbers at the midpoint of each house sector."""
    for i, cusp in enumerate(cusps):
        next_cusp = cusps[(i + 1) % 12]
        start_lon = cusp.longitude
        end_lon = next_cusp.longitude

        if end_lon < start_lon:
            mid_lon = (start_lon + end_lon + 360.0) / 2.0 % 360.0
        else:
            mid_lon = (start_lon + end_lon) / 2.0

        mid_angle = _lon_to_angle(mid_lon, asc_lon)
        lx, ly = _deg_to_xy(mid_angle, R_HOUSE_NUM)
        ax.text(lx, ly, str(cusp.house), ha="center", va="center",
                fontsize=7.5, color="#DDDDFF", fontweight="bold", zorder=6,
                bbox=dict(boxstyle="circle,pad=0.15", facecolor="#2D2D44",
                          edgecolor="#6666AA", linewidth=0.5, alpha=0.8))


def _draw_planets(ax, planets: List[PlanetInfo], asc_lon: float):
    """Draw planet glyphs at their sidereal positions."""
    # Track positions to avoid overlapping labels
    placed: List[float] = []

    for planet in planets:
        angle = _lon_to_angle(planet.longitude, asc_lon)

        # Nudge if too close to another planet
        nudge = 0.0
        for prev_angle in placed:
            if abs(angle - prev_angle) < 8 or abs(angle - prev_angle - 360) < 8:
                nudge += 8.0
        placed.append(angle)
        final_angle = (angle + nudge) % 360.0

        r = R_PLANET
        px, py = _deg_to_xy(final_angle, r)

        color = PLANET_COLORS.get(planet.name, "#FFFFFF")
        symbol = PLANET_SYMBOLS.get(planet.name, planet.name[:2])

        # Glyph circle
        circle = plt.Circle((px, py), 0.045, color=color, alpha=0.9, zorder=8)
        ax.add_patch(circle)

        # Symbol
        ax.text(px, py + 0.01, symbol, ha="center", va="center",
                fontsize=9, color="#1A1A2E", fontweight="bold", zorder=9)

        # Planet name + retrograde
        label = planet.name[:3] + ("℞" if planet.is_retrograde else "")
        ax.text(px, py - 0.055, label, ha="center", va="top",
                fontsize=5.5, color=color, fontweight="bold", zorder=9)

        # Degree label
        deg_label = f"{planet.degree_in_sign:.1f}°"
        ax.text(px, py - 0.085, deg_label, ha="center", va="top",
                fontsize=4.5, color="#AAAACC", zorder=9)

        # Thin line from planet to its true position on nakshatra ring
        true_angle = _lon_to_angle(planet.longitude, asc_lon)
        tx, ty = _deg_to_xy(true_angle, R_NAK_INNER - 0.01)
        ax.plot([px, tx], [py, ty], color=color, linewidth=0.4, alpha=0.4, zorder=7)


def _draw_legend(ax, planets: List[PlanetInfo]):
    """Draw a small planet color legend outside the chart."""
    handles = []
    for p in planets:
        color = PLANET_COLORS.get(p.name, "#FFFFFF")
        symbol = PLANET_SYMBOLS.get(p.name, "?")
        patch = mpatches.Patch(color=color, label=f"{symbol} {p.name}")
        handles.append(patch)

    ax.legend(
        handles=handles,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.12),
        ncol=5,
        fontsize=6.5,
        facecolor="#1A1A2E",
        edgecolor="#6666AA",
        labelcolor="white",
        framealpha=0.85,
    )
