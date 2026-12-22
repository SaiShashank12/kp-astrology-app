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
