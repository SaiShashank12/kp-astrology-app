"""
vedic_charts.py — North Indian, South Indian, and Birth-Time Sensitivity chart renderers.

Supports:
- North Indian Diamond Kundli (D-1 Rashi, D-9 Navamsa, or Chandra Kundli when Lagna is unknown)
- South Indian Fixed-Sign Grid Kundli (D-1 Rashi or D-9 Navamsa; works natively with or without Lagna)
- 24-hour Birth-Time Sensitivity Timeline (Guna Milan score, Moon regimes, and Manglik windows)
"""

from __future__ import annotations

from typing import Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt

from backend.unknown_time_analysis import UnknownTimeAnalysisResult
from backend.vedic_constants import RASHIS, RASHI_NAMES_SA
from backend.vedic_engine import VedicChart, VedicPlanet


ABBREV = {
    "Sun": "Su", "Moon": "Mo", "Mars": "Ma", "Mercury": "Me",
    "Jupiter": "Ju", "Venus": "Ve", "Saturn": "Sa", "Rahu": "Ra", "Ketu": "Ke",
}

DIGNITY_TAG = {
    "Exalted": "↑",
    "Debilitated": "↓",
    "Own Sign": "★",
}

SOUTH_SIGN_COORDS: Dict[int, tuple] = {
    11: (0, 3), 0: (1, 3), 1: (2, 3), 2: (3, 3),
    10: (0, 2),                       3: (3, 2),
    9:  (0, 1),                       4: (3, 1),
    8:  (0, 0), 7: (1, 0), 6: (2, 0), 5: (3, 0),
}


def _format_planet_line(p: VedicPlanet, use_d9: bool = False) -> str:
    abbr = ABBREV.get(p.name, p.name[:2])
    retro = "℞" if p.is_retrograde and p.name not in {"Rahu", "Ketu"} else ""
    if use_d9:
        vg = " (V)" if p.is_vargottama else ""
        return f"{abbr}{retro}{vg}"
    tag = DIGNITY_TAG.get(p.dignity, "")
    return f"{abbr}{retro}{tag} {int(p.degree_in_sign)}°"


def render_south_indian_chart(
    chart: VedicChart,
    chart_type: str = "D1",
    title: Optional[str] = None,
    use_chandra_if_unknown: bool = False,
) -> plt.Figure:
    """
    Render traditional South Indian 4x4 fixed-sign grid chart.
    Works seamlessly even when Lagna is unknown (no Lagna slash shown unless Lagna is known
    or `use_chandra_if_unknown` is requested).
    """
    use_d9 = chart_type.upper() == "D9"
    fig, ax = plt.subplots(figsize=(5.6, 5.6), facecolor="#0F1424")
    ax.set_facecolor("#0F1424")
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 4)
    ax.axis("off")

    lagna_idx: Optional[int] = None
    if chart.lagna is not None:
        lagna_idx = chart.lagna.navamsa_index if use_d9 else chart.lagna.rashi_index
    elif use_chandra_if_unknown:
        lagna_idx = chart.moon.navamsa_index if use_d9 else chart.moon.rashi_index

    sign_planets: Dict[int, List[str]] = {i: [] for i in range(12)}
    for p in chart.planets:
        s_idx = p.navamsa_index if use_d9 else p.rashi_index
        sign_planets[s_idx].append(_format_planet_line(p, use_d9=use_d9))

    for s_idx, (cx, cy) in SOUTH_SIGN_COORDS.items():
        is_lagna_box = (lagna_idx == s_idx)
        face = "#1E2A4A" if is_lagna_box else "#151C32"
        rect = mpatches.Rectangle((cx, cy), 1, 1, facecolor=face, edgecolor="#7E8CE0", linewidth=1.4)
        ax.add_patch(rect)

        if is_lagna_box:
            ax.plot([cx, cx + 0.28], [cy + 0.72, cy + 1.0], color="#FFD54F", lw=1.6)
            lbl = "As" if chart.lagna is not None else "Mo-Lg"
            ax.text(cx + 0.14, cy + 0.88, lbl, fontsize=7.5, color="#FFD54F", fontweight="bold", ha="center", va="center")

        rashi_sa = RASHIS[s_idx]["sa"][:4]
        ax.text(cx + 0.94, cy + 0.88, f"{s_idx + 1} {rashi_sa}", fontsize=7.0, color="#93A3D1", ha="right", va="center")

        plist = sign_planets[s_idx]
        if plist:
            # Wrap into two columns if >= 4 planets
            if len(plist) > 3:
                col1 = "\n".join(plist[:3])
                col2 = "\n".join(plist[3:])
                ax.text(cx + 0.28, cy + 0.43, col1, fontsize=7.8, color="#FFF3B0", fontweight="bold", ha="center", va="center", linespacing=1.25)
                ax.text(cx + 0.74, cy + 0.43, col2, fontsize=7.8, color="#FFF3B0", fontweight="bold", ha="center", va="center", linespacing=1.25)
            else:
                ax.text(cx + 0.50, cy + 0.43, "\n".join(plist), fontsize=8.2, color="#FFF3B0", fontweight="bold", ha="center", va="center", linespacing=1.3)

    # Center 2x2 information box
    center_rect = mpatches.Rectangle((1, 1), 2, 2, facecolor="#10172A", edgecolor="#7E8CE0", linewidth=1.6)
    ax.add_patch(center_rect)

    chart_title = title or f"{chart.label} ({'Navamsa D-9' if use_d9 else 'Rashi D-1'})"
    sub = "South Indian Style"
    if chart.lagna is None:
        sub += "\nLagna Unknown (Time Missing)"
        if use_chandra_if_unknown:
            sub += "\nChandra Reference Marked"
    else:
        lg_name = chart.lagna.navamsa_sa if use_d9 else f"{chart.lagna.rashi_sa} {chart.lagna.dms}"
        sub += f"\nLagna: {lg_name}"

    ax.text(2.0, 2.25, chart_title, fontsize=10.5, color="#E2E8F0", fontweight="bold", ha="center", va="center")
    ax.text(2.0, 1.65, sub, fontsize=8.0, color="#A5B4FC", ha="center", va="center", linespacing=1.45)

    plt.tight_layout(pad=0.3)
    return fig


def render_north_indian_chart(
    chart: VedicChart,
    chart_type: str = "D1",
    title: Optional[str] = None,
    use_chandra_reference: bool = False,
) -> plt.Figure:
    """
    Render traditional North Indian Diamond Kundli (D-1 or D-9).
    When Lagna is unknown and `use_chandra_reference=True`, renders Chandra Kundli
    (Moon's sign placed in top diamond H1) and clearly labels it as Chandra Lagna.
    """
    use_d9 = chart_type.upper() == "D9"
    fig, ax = plt.subplots(figsize=(5.6, 5.6), facecolor="#0F1424")
    ax.set_facecolor("#0F1424")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.04, 1.06)
    ax.axis("off")

    if chart.lagna is not None:
        ref_idx = chart.lagna.navamsa_index if use_d9 else chart.lagna.rashi_index
        ref_label = "LAGNA"
    elif use_chandra_reference:
        ref_idx = chart.moon.navamsa_index if use_d9 else chart.moon.rashi_index
        ref_label = "CHANDRA"
    else:
        ref_idx = 0
        ref_label = "NATURAL (ARIES=1)"

    rect = mpatches.Rectangle((0, 0), 1, 1, facecolor="#151C32", edgecolor="#7E8CE0", linewidth=2.0)
    ax.add_patch(rect)

    # Highlight Kendra houses (1, 4, 7, 10)
    kendras = [
        [(0.5, 0.5), (0.25, 0.75), (0.5, 1.0), (0.75, 0.75)],
        [(0.5, 0.5), (0.25, 0.75), (0, 0.5), (0.25, 0.25)],
        [(0.5, 0.5), (0.25, 0.25), (0.5, 0), (0.75, 0.25)],
        [(0.5, 0.5), (0.75, 0.25), (1, 0.5), (0.75, 0.75)],
    ]
    for pts in kendras:
        ax.add_patch(mpatches.Polygon(pts, facecolor="#1E2A4A", alpha=0.6, edgecolor="none"))

    lines = [
        [(0, 0), (1, 1)], [(0, 1), (1, 0)],
        [(0.5, 1), (1, 0.5)], [(1, 0.5), (0.5, 0)], [(0.5, 0), (0, 0.5)], [(0, 0.5), (0.5, 1)],
    ]
    for p1, p2 in lines:
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color="#7E8CE0", lw=1.4)

    house_centers = {
        1: (0.50, 0.76), 2: (0.25, 0.89), 3: (0.11, 0.75), 4: (0.25, 0.50),
        5: (0.11, 0.25), 6: (0.25, 0.11), 7: (0.50, 0.24), 8: (0.75, 0.11),
        9: (0.89, 0.25), 10: (0.75, 0.50), 11: (0.89, 0.75), 12: (0.75, 0.89),
    }
    sign_num_pos = {
        1: (0.50, 0.58), 2: (0.28, 0.78), 3: (0.19, 0.70), 4: (0.39, 0.50),
        5: (0.19, 0.30), 6: (0.28, 0.22), 7: (0.50, 0.42), 8: (0.72, 0.22),
        9: (0.81, 0.30), 10: (0.61, 0.50), 11: (0.81, 0.70), 12: (0.72, 0.78),
    }

    house_planets: Dict[int, List[str]] = {h: [] for h in range(1, 13)}
    for p in chart.planets:
        s_idx = p.navamsa_index if use_d9 else p.rashi_index
        h = ((s_idx - ref_idx) % 12) + 1
        house_planets[h].append(_format_planet_line(p, use_d9=use_d9))

    for h in range(1, 13):
        sign_num = ((ref_idx + (h - 1)) % 12) + 1
        sx, sy = sign_num_pos[h]
        ax.text(sx, sy, str(sign_num), fontsize=9.0, color="#93A3D1", fontweight="bold", ha="center", va="center")

        if h == 1:
            ax.text(0.50, 0.94, ref_label, fontsize=7.2, color="#FFD54F", fontweight="bold", ha="center", va="center")

        cx, cy = house_centers[h]
        plist = house_planets[h]
        if plist:
            ax.text(
                cx, cy, "\n".join(plist),
                fontsize=7.6, color="#FFF3B0", fontweight="bold",
                ha="center", va="center", linespacing=1.22,
            )

    chart_title = title or f"{chart.label} — North Indian {'D-9' if use_d9 else 'D-1'}"
    ax.text(0.50, 1.03, chart_title, fontsize=10.0, color="#E2E8F0", fontweight="bold", ha="center", va="center")
    plt.tight_layout(pad=0.3)
    return fig


def render_sensitivity_timeline(analysis: UnknownTimeAnalysisResult) -> plt.Figure:
    """
    Plot the 24-hour sensitivity timeline showing:
    1) Ashtakoota Guna Milan score (Standard + Bhakoot-restored convention)
    2) Moon Rashi & Nakshatra transitions
    3) Lagna-Manglik vs Non-Manglik time windows
    """
    rows = analysis.timeline_rows
    hours = [r["minute"] / 60.0 for r in rows]
    scores_std = [r["total_score"] for r in rows]
    scores_rest = [r["total_score_restore_bhakoot"] for r in rows]
    manglik_flags = [1 if r["lagna_manglik"] else 0 for r in rows]

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(10.5, 5.2), sharex=True,
        gridspec_kw={"height_ratios": [3.0, 1.0]},
        facecolor="#0F1424",
    )
    for ax in (ax1, ax2):
        ax.set_facecolor("#151C32")
        ax.tick_params(colors="#CBD5E1", labelsize=9)
        for spine in ax.spines.values():
            spine.set_color("#334155")

    ax1.step(hours, scores_std, where="post", color="#38BDF8", lw=2.4, label="Ashtakoota Score (Standard)")
    if scores_rest != scores_std:
        ax1.step(hours, scores_rest, where="post", color="#F59E0B", lw=1.6, ls="--", label="If Bhakoot Cancellation Restores 7 pts")
    ax1.axhline(18.0, color="#22C55E", lw=1.0, ls=":", alpha=0.8, label="Traditional Minimum Threshold (18/36)")

    # Shade regimes lightly
    palette = ["#1E3A5F", "#1B4332", "#4A2545"]
    for idx, reg in enumerate(analysis.regimes):
        h0 = int(reg.start_time.split(":")[0]) + int(reg.start_time.split(":")[1]) / 60.0
        h1 = int(reg.end_time.split(":")[0]) + (int(reg.end_time.split(":")[1]) + 1) / 60.0
        ax1.axvspan(h0, h1, color=palette[idx % len(palette)], alpha=0.22)
        mid = (h0 + h1) / 2.0
        if (h1 - h0) >= 1.2:
            y_pos = min(max(scores_std) + 2.0, 33.5)
            ax1.text(
                mid, y_pos,
                f"{reg.moon_rashi.split(' ')[0]}\n{reg.moon_nakshatra}",
                color="#E2E8F0", fontsize=8.2, ha="center", va="bottom", fontweight="bold",
            )

    ax1.set_ylim(0, 38)
    ax1.set_ylabel("Guna Milan Score (/36)", color="#E2E8F0", fontsize=10)
    ax1.set_title(
        f"24-Hour Birth-Time Sensitivity ({analysis.unknown_date.isoformat()}, {analysis.location_label})",
        color="#F8FAFC", fontsize=11.5, fontweight="bold", pad=10,
    )
    ax1.grid(True, color="#334155", alpha=0.4, lw=0.6)
    ax1.legend(loc="lower right", facecolor="#0F1424", edgecolor="#475569", labelcolor="#E2E8F0", fontsize=8.5)

    # Bottom panel: Lagna-Manglik windows
    ax2.fill_between(hours, 0, manglik_flags, step="post", color="#EF4444", alpha=0.55, label="Mars in {1,2,4,7,8,12} from Lagna")
    ax2.set_ylim(0, 1.15)
    ax2.set_yticks([0, 1])
    ax2.set_yticklabels(["Non-Manglik", "Lagna-Manglik"], fontsize=8.5)
    ax2.set_xlim(0, 24)
    ax2.set_xticks(range(0, 25, 2))
    ax2.set_xticklabels([f"{h:02d}:00" for h in range(0, 25, 2)])
    ax2.set_xlabel(f"Local Birth Time ({analysis.tz_name})", color="#E2E8F0", fontsize=10)
    ax2.grid(True, color="#334155", alpha=0.4, lw=0.6)

    plt.tight_layout(pad=0.8)
    return fig
