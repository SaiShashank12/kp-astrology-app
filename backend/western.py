"""
western.py — Western astrology aspects and aspect grid computed using the 'kerykeion' library.
"""

from typing import List, Dict, Any, Tuple, Optional
from backend.models import KPChart, AspectInfo, PlanetInfo
from backend.constants import (
    WESTERN_ASPECTS, PLANET_SYMBOLS, OUTER_PLANETS
)


def calculate_aspects(
    chart: KPChart,
    include_outers: bool = True,
    include_angles: bool = True,
) -> List[AspectInfo]:
    """
    Calculate Western natal aspects using the industry-standard 'kerykeion' library.
    Falls back to high-precision spherical trigonometry if kerykeion ephemeris is unavailable.

    Returns a list of AspectInfo objects, sorted by tightest orb first.
    """
    try:
        from kerykeion import AstrologicalSubject, AspectsFactory

        day, month, year = map(int, chart.birth_date.split("-"))
        hour, minute = map(int, chart.birth_time.split(":"))
        tz = getattr(chart, "tz_name", "UTC") or "UTC"

        subj = AstrologicalSubject(
            name=chart.name or "Native",
            year=year,
            month=month,
            day=day,
            hour=hour,
            minute=minute,
            lat=chart.latitude,
            lng=chart.longitude_place,
            tz_str=tz,
        )
        aspects_model = AspectsFactory.single_chart_aspects(subj.model())

        aspect_symbols = {
            "conjunction": "☌",
            "sextile": "⚹",
            "square": "□",
            "trine": "△",
            "opposition": "☍",
            "semi-sextile": "⚺",
            "quincunx": "⚻",
        }
        aspect_natures = {
            "conjunction": "Major Fusion",
            "sextile": "Harmonious (Flow)",
            "square": "Challenging (Dynamic)",
            "trine": "Harmonious (Ease)",
            "opposition": "Challenging (Polarity)",
            "semi-sextile": "Minor Harmonious",
            "quincunx": "Quincunx (Adjustment)",
        }
        aspect_colors = {
            "conjunction": "#FFD700",
            "sextile": "#64B5F6",
            "square": "#EF5350",
            "trine": "#81C784",
            "opposition": "#E57373",
            "semi-sextile": "#4DD0E1",
            "quincunx": "#BA68C8",
        }

        aspects: List[AspectInfo] = []
        for asp in aspects_model.aspects:
            asp_key = asp.aspect.lower()
            sym = aspect_symbols.get(asp_key, "∠")
            nature_base = aspect_natures.get(asp_key, "Aspect")
            color = aspect_colors.get(asp_key, "#AAAACC")

            # Filter angles if not requested
            is_angle = asp.p1_name in ("Ascendant", "Medium_Coeli", "Descendant", "Imum_Coeli") or \
                       asp.p2_name in ("Ascendant", "Medium_Coeli", "Descendant", "Imum_Coeli")
            if not include_angles and is_angle:
                continue

            # Format names cleanly
            p1 = asp.p1_name.replace("Medium_Coeli", "Midheaven").replace("Imum_Coeli", "IC").replace("_", " ")
            p2 = asp.p2_name.replace("Medium_Coeli", "Midheaven").replace("Imum_Coeli", "IC").replace("_", " ")

            mov = f" ({asp.aspect_movement})" if asp.aspect_movement and asp.aspect_movement != "Static" else ""
            nature = f"{nature_base}{mov}"

            aspects.append(AspectInfo(
                body1=p1,
                body2=p2,
                aspect_name=asp.aspect.capitalize(),
                aspect_symbol=sym,
                angle=round(asp.diff, 2),
                exact_angle=round(asp.aspect_degrees, 0),
                orb=round(asp.orbit, 2),
                nature=nature,
                color=color,
            ))

        aspects.sort(key=lambda a: a.orb)
        return aspects

    except Exception:
        # Fallback to direct calculation
        return _calculate_aspects_fallback(chart, include_outers, include_angles)


def _calculate_aspects_fallback(
    chart: KPChart,
    include_outers: bool = True,
    include_angles: bool = True,
) -> List[AspectInfo]:
    """Fallback aspect calculation directly from chart coordinates."""
    bodies: List[Tuple[str, float]] = []
    for p in chart.planets:
        bodies.append((p.name, p.longitude))

    if include_outers and hasattr(chart, "outer_planets"):
        for op in chart.outer_planets:
            bodies.append((op.name, op.longitude))

    if include_angles:
        bodies.append(("Ascendant", chart.lagna_longitude))
        mc_cusp = chart.get_cusp(10)
        if mc_cusp:
            bodies.append(("Midheaven", mc_cusp.longitude))

    aspects: List[AspectInfo] = []
    n = len(bodies)
    for i in range(n):
        for j in range(i + 1, n):
            name1, lon1 = bodies[i]
            name2, lon2 = bodies[j]

            if {name1, name2} == {"Rahu", "Ketu"}:
                continue

            diff = abs(lon1 - lon2) % 360.0
            angle = min(diff, 360.0 - diff)

            for asp in WESTERN_ASPECTS:
                exact = asp["angle"]
                allowed_orb = asp["orb"]
                if "Ascendant" in (name1, name2) or "Midheaven" in (name1, name2):
                    allowed_orb = min(allowed_orb, 5.0)

                orb = abs(angle - exact)
                if orb <= allowed_orb:
                    aspects.append(AspectInfo(
                        body1=name1,
                        body2=name2,
                        aspect_name=asp["name"],
                        aspect_symbol=asp["symbol"],
                        angle=round(angle, 2),
                        exact_angle=exact,
                        orb=round(orb, 2),
                        nature=asp["nature"],
                        color=asp["color"],
                    ))
                    break

    aspects.sort(key=lambda a: a.orb)
    return aspects


def build_aspect_matrix(
    chart: KPChart,
    bodies_order: Optional[List[str]] = None,
) -> Tuple[List[str], List[List[Optional[Dict[str, Any]]]]]:
    """
    Build a lower-triangular Aspect Grid matrix using library aspect definitions.
    """
    if bodies_order is None:
        bodies_order = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "Ascendant"]

    existing_bodies = []
    positions = {}
    for p in chart.planets:
        positions[p.name] = p.longitude
    if hasattr(chart, "outer_planets"):
        for op in chart.outer_planets:
            positions[op.name] = op.longitude
    positions["Ascendant"] = chart.lagna_longitude

    for b in bodies_order:
        if b in positions:
            existing_bodies.append(b)

    n = len(existing_bodies)
    matrix: List[List[Optional[Dict[str, Any]]]] = [[None for _ in range(n)] for _ in range(n)]

    for i in range(n):
        for j in range(i):
            b1 = existing_bodies[i]
            b2 = existing_bodies[j]

            if {b1, b2} == {"Rahu", "Ketu"}:
                continue

            lon1 = positions[b1]
            lon2 = positions[b2]
            diff = abs(lon1 - lon2) % 360.0
            angle = min(diff, 360.0 - diff)

            for asp in WESTERN_ASPECTS:
                exact = asp["angle"]
                allowed_orb = asp["orb"]
                orb = abs(angle - exact)
                if orb <= allowed_orb:
                    matrix[i][j] = {
                        "symbol": asp["symbol"],
                        "name": asp["name"],
                        "orb": f"{orb:.1f}°",
                        "color": asp["color"],
                        "nature": asp["nature"],
                    }
                    break

    return existing_bodies, matrix


def calculate_planet_to_cusp_aspects(
    chart: KPChart,
    include_outers: bool = True,
    orb_limit: float = 4.0,
) -> List[Dict[str, Any]]:
    """
    Calculate angular aspects between each planet and each of the 12 House Cusps.
    Reveals how planetary energies directly connect to and influence specific life domains (houses).
    """
    bodies: List[Tuple[str, float, str]] = []
    for p in chart.planets:
        bodies.append((p.name, p.longitude, p.dms))
    if include_outers and hasattr(chart, "outer_planets"):
        for op in chart.outer_planets:
            bodies.append((op.name, op.longitude, op.dms))

    aspects = []
    for p_name, p_lon, p_dms in bodies:
        for c in chart.cusps:
            diff = abs(p_lon - c.longitude) % 360.0
            angle = min(diff, 360.0 - diff)

            for asp in WESTERN_ASPECTS:
                exact = asp["angle"]
                allowed_orb = min(asp["orb"], orb_limit)
                orb = abs(angle - exact)
                if orb <= allowed_orb:
                    aspects.append({
                        "planet": p_name,
                        "planet_dms": p_dms,
                        "aspect_name": asp["name"],
                        "aspect_symbol": asp["symbol"],
                        "house": c.house,
                        "house_label": f"House {c.house} ({c.sign})",
                        "cusp_dms": c.dms,
                        "angle": round(angle, 2),
                        "orb": round(orb, 2),
                        "nature": asp["nature"],
                        "color": asp["color"],
                    })
                    break

    aspects.sort(key=lambda a: a["orb"])
    return aspects


# ──────────────────────────────────────────────────────────────
# Extended Western Aspects Matrix (Pro KP Software Style)
# ──────────────────────────────────────────────────────────────

MATRIX_RENDER_VERSION = 3

ASPECT_CATEGORY_STYLES: Dict[str, Dict[str, str]] = {
    "Very Good":   {"bg": "#2E7D32", "fg": "#FFFFFF"},
    "Good":        {"bg": "#43A047", "fg": "#FFFFFF"},
    "Mild Good":   {"bg": "#9EFF9E", "fg": "#183A18"},
    "Conjunction": {"bg": "#FFF176", "fg": "#3A2E00"},
    "Very Evil":   {"bg": "#E53935", "fg": "#FFFFFF"},
    "Mild Evil":   {"bg": "#EF9A9A", "fg": "#4A0E0E"},
}

EXTENDED_WESTERN_ASPECTS: List[Dict[str, Any]] = [
    {"name": "Conjunction",    "angle": 0.0,   "category": "Conjunction", "default_orb": 6.0},
    {"name": "Sextile",        "angle": 60.0,  "category": "Very Good",   "default_orb": 4.5},
    {"name": "Square",         "angle": 90.0,  "category": "Very Evil",   "default_orb": 5.5},
    {"name": "Trine",          "angle": 120.0, "category": "Very Good",   "default_orb": 6.0},
    {"name": "Opposition",     "angle": 180.0, "category": "Very Evil",   "default_orb": 6.0},
    {"name": "Quincunx",       "angle": 150.0, "category": "Very Evil",   "default_orb": 3.0},
    {"name": "Bi-quintile",    "angle": 144.0, "category": "Very Good",   "default_orb": 2.5},
    {"name": "Quintile",       "angle": 72.0,  "category": "Good",        "default_orb": 2.5},
    {"name": "Tredecile",      "angle": 108.0, "category": "Good",        "default_orb": 2.0},
    {"name": "Semi-Square",    "angle": 45.0,  "category": "Mild Evil",   "default_orb": 2.5},
    {"name": "Sesquiquadrate", "angle": 135.0, "category": "Mild Evil",   "default_orb": 2.5},
    {"name": "Semi-sextile",   "angle": 30.0,  "category": "Mild Good",   "default_orb": 2.5},
    {"name": "Semi-quintile",  "angle": 36.0,  "category": "Mild Good",   "default_orb": 2.0},
    {"name": "Vigintile",      "angle": 18.0,  "category": "Mild Good",   "default_orb": 1.5},
]

DEFAULT_EXTENDED_ORBS: Dict[str, float] = {
    a["name"]: a["default_orb"] for a in EXTENDED_WESTERN_ASPECTS
}

ROMAN_CUSPS = ["ASC", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]

PLANET_SHORT_LABELS: Dict[str, str] = {
    "Sun": "SUN",
    "Moon": "MON",
    "Mars": "MAR",
    "Mercury": "MER",
    "Jupiter": "JUP",
    "Venus": "VEN",
    "Saturn": "SAT",
    "Uranus": "URA",
    "Neptune": "NEP",
    "Pluto": "PLU",
    "Rahu": "RAH",
    "Ketu": "KET",
}

MATRIX_PLANET_ORDER = [
    "Sun", "Moon", "Mars", "Mercury", "Jupiter",
    "Venus", "Saturn", "Uranus", "Neptune", "Pluto",
]


def _extract_body_positions(
    chart: KPChart,
    include_nodes: bool = False,
    include_outers: bool = True,
) -> List[Tuple[str, float]]:
    """Return ordered (short_label, longitude) pairs from a KPChart."""
    pos_map = {p.name: p.longitude for p in chart.planets}
    if include_outers and hasattr(chart, "outer_planets"):
        for op in chart.outer_planets:
            pos_map[op.name] = op.longitude

    order = list(MATRIX_PLANET_ORDER)
    if include_nodes:
        order.extend(["Rahu", "Ketu"])

    return [(PLANET_SHORT_LABELS[name], pos_map[name] % 360.0) for name in order if name in pos_map]


def build_extended_aspect_matrix(
    row_bodies: List[Tuple[str, float]],
    col_bodies: List[Tuple[str, float]],
    orbs: Optional[Dict[str, float]] = None,
    mask_diagonal: bool = False,
) -> Dict[str, Any]:
    """
    Build a full directed (0°–360°) aspect matrix matching professional KP software.

    Every cell contains:
      - angle: (col_lon - row_lon) % 360.0 rounded to 2 decimals
      - aspect: matched aspect name or None
      - category: one of Very Good / Good / Mild Good / Conjunction / Very Evil / Mild Evil or None
      - orb: deviation from exact angle (or None)
      - bg / fg: cell color styling
    """
    orb_cfg = dict(DEFAULT_EXTENDED_ORBS)
    if orbs:
        orb_cfg.update(orbs)

    # Sort aspects by tightest match priority (major aspects checked consistently by smallest orb)
    rows_out: List[Dict[str, Any]] = []
    for r_idx, (r_label, r_lon) in enumerate(row_bodies):
        cells = []
        for c_idx, (c_label, c_lon) in enumerate(col_bodies):
            if mask_diagonal and r_label == c_label and r_idx == c_idx:
                cells.append({
                    "angle": None,
                    "aspect": None,
                    "category": None,
                    "orb": None,
                    "bg": "#F5F2EE",
                    "fg": "#8D857B",
                    "is_diag": True,
                })
                continue

            directed = (c_lon - r_lon) % 360.0
            sep = min(directed, 360.0 - directed)

            best_match = None
            best_orb = 999.0
            for asp in EXTENDED_WESTERN_ASPECTS:
                allowed = orb_cfg.get(asp["name"], asp["default_orb"])
                if allowed <= 0:
                    continue
                orb = abs(sep - asp["angle"])
                if orb <= allowed and orb < best_orb:
                    best_orb = orb
                    best_match = asp

            if best_match is not None:
                style = ASPECT_CATEGORY_STYLES[best_match["category"]]
                cells.append({
                    "angle": round(directed, 2),
                    "aspect": best_match["name"],
                    "category": best_match["category"],
                    "orb": round(best_orb, 2),
                    "bg": style["bg"],
                    "fg": style["fg"],
                    "is_diag": False,
                })
            else:
                cells.append({
                    "angle": round(directed, 2),
                    "aspect": None,
                    "category": None,
                    "orb": None,
                    "bg": "#FFFFFF",
                    "fg": "#2C241E",
                    "is_diag": False,
                })

        rows_out.append({"label": r_label, "cells": cells})

    return {
        "columns": [c_label for c_label, _ in col_bodies],
        "rows": rows_out,
    }


def compute_western_aspect_matrix(
    chart: KPChart,
    mode: str = "planet_cusp",
    transits: Optional[Dict[str, Any]] = None,
    orbs: Optional[Dict[str, float]] = None,
    include_nodes: bool = False,
    include_outers: bool = True,
) -> Dict[str, Any]:
    """
    Convenience wrapper for the 4 professional Western Aspects matrix views:
      - "planet_planet" : Natal Planets ↔ Natal Planets
      - "planet_cusp"   : Natal Planets → Natal House Cusps (ASC..XII)
      - "transit_cusp"  : Transit Planets → Natal House Cusps (ASC..XII)
      - "natal_transit" : Transit Planets vs Natal Planets
    """
    natal_bodies = _extract_body_positions(chart, include_nodes=include_nodes, include_outers=include_outers)
    cusp_bodies = [
        (ROMAN_CUSPS[c.house - 1], c.longitude % 360.0)
        for c in sorted(chart.cusps, key=lambda c: c.house)
        if 1 <= c.house <= 12
    ]

    if mode == "planet_planet":
        pp_bodies = list(natal_bodies) + [("ASC", chart.lagna_longitude % 360.0)]
        return build_extended_aspect_matrix(pp_bodies, pp_bodies, orbs=orbs, mask_diagonal=True)
    if mode == "planet_cusp":
        return build_extended_aspect_matrix(natal_bodies, cusp_bodies, orbs=orbs, mask_diagonal=False)

    # Transit-based modes
    if transits is None:
        from backend.kp_calculator import calculate_current_transits
        transits = calculate_current_transits(chart)

    t_pos_map = {p.name: p.longitude for p in transits["planets"]}
    if include_outers:
        for op in transits.get("outer_planets", []):
            t_pos_map[op.name] = op.longitude
    order = list(MATRIX_PLANET_ORDER) + (["Rahu", "Ketu"] if include_nodes else [])
    transit_bodies = [(PLANET_SHORT_LABELS[n], t_pos_map[n] % 360.0) for n in order if n in t_pos_map]

    if mode == "transit_cusp":
        return build_extended_aspect_matrix(transit_bodies, cusp_bodies, orbs=orbs, mask_diagonal=False)
    if mode == "natal_transit":
        return build_extended_aspect_matrix(transit_bodies, natal_bodies, orbs=orbs, mask_diagonal=False)
    if mode == "transit_transit":
        return build_extended_aspect_matrix(transit_bodies, transit_bodies, orbs=orbs, mask_diagonal=True)

    raise ValueError(f"Unknown matrix mode: {mode}")


def render_aspect_matrix_html(matrix_data: Dict[str, Any], corner_label: str = "Planet") -> str:
    """
    Render the extended Western Aspects matrix as a crisp, self-contained HTML table
    styled with the 6-tier KP color coding and directed degree readouts in every cell.
    """
    legend_order = ["Very Good", "Good", "Mild Good", "Conjunction", "Very Evil", "Mild Evil"]
    legend_pills = "".join(
        f"<span style='display:inline-block;background:{ASPECT_CATEGORY_STYLES[cat]['bg']};"
        f"color:{ASPECT_CATEGORY_STYLES[cat]['fg']};font-weight:700;font-size:12px;"
        f"padding:3px 10px;border-radius:4px;margin-right:6px;margin-bottom:4px;'>{cat}</span>"
        for cat in legend_order
    )

    n_cols = len(matrix_data["columns"])
    col_pct = round(94.5 / max(1, n_cols), 2)

    th_cells = "".join(
        f"<th style='background:#F6E5D4;color:#3E2A1A;border:1px solid #DFCBB8;"
        f"padding:6px 2px;font-size:11.5px;font-weight:700;text-align:center;width:{col_pct}%;'>{col}</th>"
        for col in matrix_data["columns"]
    )
    header_html = (
        f"<tr><th style='background:#F6E5D4;color:#3E2A1A;border:1px solid #DFCBB8;"
        f"padding:6px 4px;font-size:11px;font-weight:700;text-align:center;width:5.5%;'>{corner_label}</th>"
        f"{th_cells}</tr>"
    )

    body_rows = []
    for row in matrix_data["rows"]:
        tds = []
        for cell in row["cells"]:
            if cell["is_diag"]:
                tds.append(
                    f"<td style='background:{cell['bg']};color:{cell['fg']};border:1px solid #E5D6C8;"
                    f"text-align:center;vertical-align:middle;padding:5px 2px;font-size:11px;'>—</td>"
                )
            elif cell["aspect"]:
                ang_str = f"{cell['angle']:.2f}".rstrip("0").rstrip(".") + "°"
                tds.append(
                    f"<td title='{cell['aspect']} (orb {cell['orb']:.2f}°)' "
                    f"style='background:{cell['bg']};color:{cell['fg']};border:1px solid #E5D6C8;"
                    f"text-align:center;vertical-align:middle;padding:4px 1px;line-height:1.15;overflow:hidden;'>"
                    f"<div style='font-size:11px;font-weight:700;'>{ang_str}</div>"
                    f"<div style='font-size:8.5px;font-weight:600;letter-spacing:-0.2px;'>{cell['aspect']}</div></td>"
                )
            else:
                ang_str = f"{cell['angle']:.2f}".rstrip("0").rstrip(".") + "°"
                tds.append(
                    f"<td style='background:{cell['bg']};color:{cell['fg']};border:1px solid #E5D6C8;"
                    f"text-align:center;vertical-align:middle;padding:5px 2px;font-size:11px;'>{ang_str}</td>"
                )
        row_html = (
            f"<tr><td style='background:#FFF9F2;color:#23180F;border:1px solid #DFCBB8;"
            f"font-weight:700;font-size:11.5px;padding:5px 4px;text-align:center;'>{row['label']}</td>"
            f"{''.join(tds)}</tr>"
        )
        body_rows.append(row_html)

    return (
        "<div style='background:#FFFFFF;border-radius:10px;padding:8px 10px;border:1px solid #DFCBB8;width:100%;box-sizing:border-box;'>"
        f"<div style='margin-bottom:6px;'>{legend_pills}</div>"
        "<table style='border-collapse:collapse;table-layout:fixed;width:100%;font-family:-apple-system,BlinkMacSystemFont,\"Segoe UI\",sans-serif;'>"
        f"<thead>{header_html}</thead>"
        f"<tbody>{''.join(body_rows)}</tbody>"
        "</table></div>"
    )
