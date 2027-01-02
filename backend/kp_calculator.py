"""
kp_calculator.py — Core KP Astrology calculation engine.

Uses pyswisseph (Swiss Ephemeris) for:
- Julian Day conversion
- Sidereal planetary positions (KP Ayanamsa)
- Placidus house cusps

Computes for each planet and cusp:
- Sign, Nakshatra, Star Lord, Sub Lord
- House placement (for planets)

Also computes Vimshottari Dasha sequence from Moon's position.
"""

import math
import datetime
from typing import Tuple, List, Optional, Dict, Any

import swisseph as swe
import pytz
from timezonefinder import TimezoneFinder

from backend.constants import (
    PLANETS, SIGNS, SIGN_LORDS, NAKSHATRAS, WESTERN_ASPECTS,
    VIMSHOTTARI_ORDER, VIMSHOTTARI_YEARS, VIMSHOTTARI_TOTAL,
    get_sign, get_degree_in_sign, get_nakshatra_info, get_sub_lord
)
from backend.models import PlanetInfo, CuspInfo, DashaPeriod, KPChart


# ──────────────────────────────────────────────
# Swiss Ephemeris planet IDs
# ──────────────────────────────────────────────
SWE_PLANETS = {
    "Sun":     swe.SUN,
    "Moon":    swe.MOON,
    "Mercury": swe.MERCURY,
    "Venus":   swe.VENUS,
    "Mars":    swe.MARS,
    "Jupiter": swe.JUPITER,
    "Saturn":  swe.SATURN,
    "Rahu":    swe.MEAN_NODE,   # North node (Rahu)
}

# KP Ayanamsa = SIDM_KRISHNAMURTI (mode 5)
KP_AYANAMSA_MODE = swe.SIDM_KRISHNAMURTI


# ──────────────────────────────────────────────
# Geocoding helper
# ──────────────────────────────────────────────

def geocode_city(city: str) -> Tuple[float, float, str]:
    """
    Returns (latitude, longitude, timezone_name) for a city string.
    Calls Nominatim via requests (SSL verification disabled for macOS compatibility).
    Uses timezonefinder for timezone lookup.
    """
    KNOWN_CITIES = {
        "fort wayne, in, usa": (41.079273, -85.139351, "America/Indiana/Indianapolis"),
        "fort wayne, in": (41.079273, -85.139351, "America/Indiana/Indianapolis"),
        "fort wayne": (41.079273, -85.139351, "America/Indiana/Indianapolis"),
        "erode, tamil nadu, india": (11.3410, 77.7172, "Asia/Kolkata"),
        "erode": (11.3410, 77.7172, "Asia/Kolkata"),
    }
    normalized = city.strip().lower()
    if normalized in KNOWN_CITIES:
        return KNOWN_CITIES[normalized]

    import requests
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": city, "format": "json", "limit": 1}
    headers = {"User-Agent": "kp_astrology_app/1.0"}

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=10, verify=False)
        resp.raise_for_status()
        results = resp.json()
    except Exception as e:
        # If network is unavailable and city is not in known cache
        for k, v in KNOWN_CITIES.items():
            if k in normalized or normalized in k:
                return v
        raise ValueError(f"Geocoding request failed for '{city}': {e}")

    if not results:
        raise ValueError(f"City not found: '{city}'. Try a more specific name (e.g. 'Mumbai, India').")

    lat = float(results[0]["lat"])
    lon = float(results[0]["lon"])

    tf = TimezoneFinder()
    tz_name = tf.timezone_at(lat=lat, lng=lon) or "UTC"
    return lat, lon, tz_name


# ──────────────────────────────────────────────
# Julian Day conversion
# ──────────────────────────────────────────────

def to_julian_day(
    year: int, month: int, day: int,
    hour: int, minute: int, second: int,
    tz_name: str
) -> float:
    """Convert local birth time to Julian Day (UT)."""
    tz = pytz.timezone(tz_name)
    local_dt = tz.localize(datetime.datetime(year, month, day, hour, minute, second))
    utc_dt = local_dt.astimezone(pytz.utc)

    ut_hours = utc_dt.hour + utc_dt.minute / 60.0 + utc_dt.second / 3600.0
    jd = swe.julday(utc_dt.year, utc_dt.month, utc_dt.day, ut_hours)
    return jd


# ──────────────────────────────────────────────
# House determination
# ──────────────────────────────────────────────

def get_house_for_longitude(longitude: float, cusp_longitudes: List[float]) -> int:
    """
    Determine which Placidus house (1-12) a sidereal longitude falls in.
    cusp_longitudes: list of 12 cusp degrees (sidereal), index 0 = house 1.
    """
    lon = longitude % 360.0
    for i in range(12):
        cusp_start = cusp_longitudes[i] % 360.0
        cusp_end = cusp_longitudes[(i + 1) % 12] % 360.0

        if cusp_end > cusp_start:
            if cusp_start <= lon < cusp_end:
                return i + 1
        else:
            # House spans the 0°/360° boundary
            if lon >= cusp_start or lon < cusp_end:
                return i + 1
    return 1  # Fallback


# ──────────────────────────────────────────────
# Core chart calculation
# ──────────────────────────────────────────────

def calculate_kp_chart(
    name: str,
    birth_date: str,    # "DD-MM-YYYY"
    birth_time: str,    # "HH:MM"
    city: str,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    tz_name: Optional[str] = None,
) -> KPChart:
    """
    Main entry point: calculate a full KP birth chart.

    Parameters
    ----------
    name        : Person's name (label only)
    birth_date  : Date string "DD-MM-YYYY"
    birth_time  : Time string "HH:MM"
    city        : Birth city (used for geocoding if lat/lon not provided)
    lat, lon    : Optional — override geocoding
    tz_name     : Optional — override timezone (e.g. "Asia/Kolkata")

    Returns
    -------
    KPChart dataclass with planets, cusps, dashas populated.
    """
    # 1. Parse date/time
    day, month, year = map(int, birth_date.split("-"))
    hour, minute = map(int, birth_time.split(":"))

    # 2. Geocode if needed
    if lat is None or lon is None or tz_name is None:
        lat, lon, tz_name = geocode_city(city)

    # 3. Julian Day (UT)
    jd = to_julian_day(year, month, day, hour, minute, 0, tz_name)

    # 4. Set KP Ayanamsa
    swe.set_sid_mode(KP_AYANAMSA_MODE)
    ayanamsa = swe.get_ayanamsa(jd)

    # 5. Calculate Placidus house cusps (sidereal)
    cusps_raw, ascmc = swe.houses_ex(
        jd, lat, lon, b'P', swe.FLG_SIDEREAL
    )
    # cusps_raw[0..11] = house cusps 1..12 in sidereal degrees
    # ascmc[0] = Ascendant (same as cusps_raw[0])
    cusp_lons = list(cusps_raw[:12])
    lagna_lon = ascmc[0]  # Ascendant longitude

    # 6. Build CuspInfo objects
    cusps: List[CuspInfo] = []
    for i, clon in enumerate(cusp_lons):
        clon = clon % 360.0
        sign = get_sign(clon)
        nak_info = get_nakshatra_info(clon)
        cusps.append(CuspInfo(
            house=i + 1,
            longitude=clon,
            sign=sign,
            sign_lord=SIGN_LORDS[sign],
            degree_in_sign=get_degree_in_sign(clon),
            nakshatra=nak_info["nakshatra"],
            star_lord=nak_info["star_lord"],
            sub_lord=get_sub_lord(clon),
        ))

    # 7. Calculate planet positions
    planets: List[PlanetInfo] = []
    planet_lons: dict = {}

    for pname in PLANETS:
        if pname == "Ketu":
            # Ketu = exactly 180° opposite Rahu
            rahu_lon = planet_lons.get("Rahu")
            if rahu_lon is None:
                continue
            plon = (rahu_lon + 180.0) % 360.0
            is_retro = False
            speed = 0.0
        else:
            swe_id = SWE_PLANETS[pname]
            flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
            result, _ = swe.calc_ut(jd, swe_id, flags)
            plon = result[0] % 360.0
            speed = result[3]
            is_retro = speed < 0

        planet_lons[pname] = plon
        sign = get_sign(plon)
        nak_info = get_nakshatra_info(plon)
        house = get_house_for_longitude(plon, cusp_lons)

        planets.append(PlanetInfo(
            name=pname,
            longitude=plon,
            sign=sign,
            sign_lord=SIGN_LORDS[sign],
            degree_in_sign=get_degree_in_sign(plon),
            nakshatra=nak_info["nakshatra"],
            star_lord=nak_info["star_lord"],
            sub_lord=get_sub_lord(plon),
            house=house,
            is_retrograde=is_retro,
            speed=speed,
        ))

    # 7b. Calculate Western Outer Planets (Uranus, Neptune, Pluto)
    outer_swe = {
        "Uranus":  swe.URANUS,
        "Neptune": swe.NEPTUNE,
        "Pluto":   swe.PLUTO,
    }
    outer_planets: List[PlanetInfo] = []
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
    for op_name, op_id in outer_swe.items():
        res, _ = swe.calc_ut(jd, op_id, flags)
        op_lon = res[0] % 360.0
        op_speed = res[3]
        op_retro = op_speed < 0
        op_sign = get_sign(op_lon)
        op_nak = get_nakshatra_info(op_lon)
        op_house = get_house_for_longitude(op_lon, cusp_lons)
        outer_planets.append(PlanetInfo(
            name=op_name,
            longitude=op_lon,
            sign=op_sign,
            sign_lord=SIGN_LORDS[op_sign],
            degree_in_sign=get_degree_in_sign(op_lon),
            nakshatra=op_nak["nakshatra"],
            star_lord=op_nak["star_lord"],
            sub_lord=get_sub_lord(op_lon),
            house=op_house,
            is_retrograde=op_retro,
            speed=op_speed,
        ))

    # 8. Calculate Vimshottari Dasha from Moon
    moon_planet = next((p for p in planets if p.name == "Moon"), None)
    dashas = []
    if moon_planet:
        dashas = _calculate_dashas(moon_planet.longitude, jd, year, month, day)

    # 9. Timezone offset (for display)
    tz_obj = pytz.timezone(tz_name)
    local_dt = datetime.datetime(year, month, day, hour, minute)
    tz_offset = tz_obj.utcoffset(local_dt).total_seconds() / 3600.0

    return KPChart(
        name=name,
        birth_date=birth_date,
        birth_time=birth_time,
        birth_place=city,
        latitude=lat,
        longitude_place=lon,
        timezone_offset=tz_offset,
        tz_name=tz_name,
        julian_day=jd,
        ayanamsa=ayanamsa,
        lagna_longitude=lagna_lon % 360.0,
        planets=planets,
        outer_planets=outer_planets,
        cusps=cusps,
        dashas=dashas,
    )


# ──────────────────────────────────────────────
# Vimshottari Dasha calculation
# ──────────────────────────────────────────────

def _calculate_dashas(
    moon_lon: float,
    jd_birth: float,
    year: int, month: int, day: int
) -> List[DashaPeriod]:
    """
    Calculate Vimshottari Mahadasha and Antardasha periods.

    Moon's nakshatra determines the ruling Dasha at birth.
    The remaining portion of that Dasha is calculated from
    how far Moon has traversed its nakshatra.
    """
    # Find Moon's nakshatra
    nak_info = get_nakshatra_info(moon_lon)
    nak_idx = nak_info["nak_index"]
    star_lord = nak_info["star_lord"]

    # Degrees traversed within the nakshatra
    nak_start = NAKSHATRAS[nak_idx]["start"]
    nak_span = 800 / 60.0  # 13.3333°
    traversed = moon_lon - nak_start
    remaining_fraction = 1.0 - (traversed / nak_span)

    # Starting Dasha planet
    start_dasha_idx = VIMSHOTTARI_ORDER.index(star_lord)
    remaining_years = VIMSHOTTARI_YEARS[star_lord] * remaining_fraction

    # Build birth datetime
    birth_dt = datetime.date(year, month, day)

    dashas = []
    current_date = birth_dt

    for i in range(9):
        planet_idx = (start_dasha_idx + i) % 9
        planet = VIMSHOTTARI_ORDER[planet_idx]
        years = VIMSHOTTARI_YEARS[planet] if i > 0 else remaining_years

        end_date = _add_years(current_date, years)
        dashas.append(DashaPeriod(
            planet=planet,
            start_date=current_date.strftime("%d-%m-%Y"),
            end_date=end_date.strftime("%d-%m-%Y"),
            level=1,
        ))

        # Add Antardasha and Pratyantardasha
        antardasha_start = current_date
        for j in range(9):
            sub_idx = (planet_idx + j) % 9
            sub_planet = VIMSHOTTARI_ORDER[sub_idx]
            sub_years = (VIMSHOTTARI_YEARS[planet] / VIMSHOTTARI_TOTAL) * VIMSHOTTARI_YEARS[sub_planet]
            if i == 0:
                sub_years = sub_years * (remaining_years / VIMSHOTTARI_YEARS[planet])
            antardasha_end = _add_years(antardasha_start, sub_years)
            dashas.append(DashaPeriod(
                planet=f"{planet} / {sub_planet}",
                start_date=antardasha_start.strftime("%d-%m-%Y"),
                end_date=antardasha_end.strftime("%d-%m-%Y"),
                level=2,
            ))

            # Add Pratyantardasha (sub-sub periods within this Antardasha)
            prat_start = antardasha_start
            for k in range(9):
                prat_idx = (sub_idx + k) % 9
                prat_planet = VIMSHOTTARI_ORDER[prat_idx]
                prat_years = sub_years * (VIMSHOTTARI_YEARS[prat_planet] / VIMSHOTTARI_TOTAL)
                prat_end = _add_years(prat_start, prat_years)
                dashas.append(DashaPeriod(
                    planet=f"{planet} / {sub_planet} / {prat_planet}",
                    start_date=prat_start.strftime("%d-%m-%Y"),
                    end_date=prat_end.strftime("%d-%m-%Y"),
                    level=3,
                ))
                prat_start = prat_end

            antardasha_start = antardasha_end

        current_date = end_date

    return dashas


def _add_years(dt: datetime.date, years: float) -> datetime.date:
    """Add fractional years to a date."""
    days = years * 365.25
    return dt + datetime.timedelta(days=days)


def find_current_dasha(
    dashas: List[DashaPeriod],
    ref_date: Optional[datetime.date] = None,
) -> Tuple[Optional[DashaPeriod], Optional[DashaPeriod], Optional[DashaPeriod]]:
    """Return the active Mahadasha, Antardasha, and Pratyantardasha for ref_date (defaults to today)."""
    today = ref_date if ref_date is not None else datetime.date.today()

    current_maha = None
    current_antar = None
    current_prat = None

    for d in dashas:
        start = datetime.datetime.strptime(d.start_date, "%d-%m-%Y").date()
        end = datetime.datetime.strptime(d.end_date, "%d-%m-%Y").date()
        if start <= today <= end:
            if d.level == 1:
                current_maha = d
            elif d.level == 2:
                current_antar = d
            elif d.level == 3:
                current_prat = d

    return current_maha, current_antar, current_prat


def calculate_kp_significators(chart: KPChart) -> Dict[str, Any]:
    """
    Calculate 4-Fold KP Significators (Levels A, B, C, D) for houses and planets.

    KP 4-Tier Hierarchy of Signification:
      - Level A (Strongest): Planets in the Star of an Occupant of the house.
      - Level B: Planets occupying the house directly.
      - Level C: Planets in the Star of the Lord of the house.
      - Level D (Weakest): Lord of the house itself.

    Returns:
      {
        "house_significators": { 1: {"A": [...], "B": [...], "C": [...], "D": [...]}, ... },
        "planet_significators": { "Sun": { "houses": [...], "details": ... }, ... }
      }
    """
    cusp_lords = {c.house: c.sign_lord for c in chart.cusps}
    occupants = {h: [p.name for p in chart.planets if p.house == h] for h in range(1, 13)}

    house_signif = {}
    for h in range(1, 13):
        occ = occupants[h]
        lord = cusp_lords.get(h, "")

        # Level A: in the star of an occupant of H
        lvl_a = [p.name for p in chart.planets if p.star_lord in occ]
        # Level B: occupant of H
        lvl_b = list(occ)
        # Level C: in the star of the lord of H
        lvl_c = [p.name for p in chart.planets if p.star_lord == lord] if lord else []
        # Level D: lord of H
        lvl_d = [lord] if lord else []

        house_signif[h] = {
            "A": list(dict.fromkeys(lvl_a)),
            "B": list(dict.fromkeys(lvl_b)),
            "C": list(dict.fromkeys(lvl_c)),
            "D": list(dict.fromkeys(lvl_d)),
        }

    # Invert mapping for each planet: which houses does it signify?
    planet_signif = {}
    for p in chart.planets:
        signified_houses = []
        for h in range(1, 13):
            grades = []
            if p.name in house_signif[h]["A"]:
                grades.append("A")
            if p.name in house_signif[h]["B"]:
                grades.append("B")
            if p.name in house_signif[h]["C"]:
                grades.append("C")
            if p.name in house_signif[h]["D"]:
                grades.append("D")
            if grades:
                signified_houses.append((h, "".join(grades)))

        planet_signif[p.name] = {
            "star_lord": p.star_lord,
            "house_occupied": p.house,
            "houses_signified": signified_houses,
            "houses_list": [h for h, _ in signified_houses],
        }

    return {
        "house_significators": house_signif,
        "planet_significators": planet_signif,
    }


def _angular_separation(lon1: float, lon2: float) -> float:
    """Shortest angular distance (0–180°) between two ecliptic longitudes."""
    diff = abs((lon1 % 360.0) - (lon2 % 360.0))
    return min(diff, 360.0 - diff)


def relative_house(ref_house: int, count_house: int) -> int:
    """
    Inclusive 12-house rotation formula (Bhavat Bhavam / turning the chart):
      R = ((A + B - 2) mod 12) + 1
    where A = reference house (1–12), B = counted house from A (1–12).
    """
    return ((ref_house + count_house - 2) % 12) + 1


def house_distance(ref_house: int, target_house: int) -> int:
    """Inverse of relative_house: which house number (1–12) target_house is when ref_house = 1."""
    return ((target_house - ref_house) % 12) + 1


def calculate_current_transits(
    chart: KPChart,
    target_dt_utc: Optional[datetime.datetime] = None,
    planet_orb: float = 3.5,
    cusp_orb: float = 3.0,
) -> Dict[str, Any]:
    """
    Calculate current sidereal planetary transits (Gochar) under KP Ayanamsa,
    mapped onto the native's Placidus houses, Moon sign (Chandra Lagna),
    and tight Western aspects to natal planets and house cusps.
    """
    if target_dt_utc is None:
        dt_utc = datetime.datetime.now(datetime.timezone.utc)
    elif target_dt_utc.tzinfo is None:
        dt_utc = target_dt_utc.replace(tzinfo=datetime.timezone.utc)
    else:
        dt_utc = target_dt_utc.astimezone(datetime.timezone.utc)

    ut_hours = dt_utc.hour + dt_utc.minute / 60.0 + dt_utc.second / 3600.0
    jd = swe.julday(dt_utc.year, dt_utc.month, dt_utc.day, ut_hours)

    swe.set_sid_mode(KP_AYANAMSA_MODE)
    ayanamsa = swe.get_ayanamsa(jd)

    cusp_lons = [c.longitude for c in sorted(chart.cusps, key=lambda c: c.house)]
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED

    transit_planets: List[PlanetInfo] = []
    planet_lons: Dict[str, float] = {}
    planet_speeds_rahu: float = 0.0

    for pname in PLANETS:
        if pname == "Ketu":
            rahu_lon = planet_lons.get("Rahu")
            if rahu_lon is None:
                continue
            plon = (rahu_lon + 180.0) % 360.0
            is_retro = True
            speed = planet_speeds_rahu
        else:
            swe_id = SWE_PLANETS[pname]
            result, _ = swe.calc_ut(jd, swe_id, flags)
            plon = result[0] % 360.0
            speed = result[3]
            is_retro = speed < 0
            if pname == "Rahu":
                planet_speeds_rahu = speed

        planet_lons[pname] = plon
        sign = get_sign(plon)
        nak_info = get_nakshatra_info(plon)
        house = get_house_for_longitude(plon, cusp_lons) if len(cusp_lons) == 12 else 1

        transit_planets.append(PlanetInfo(
            name=pname,
            longitude=plon,
            sign=sign,
            sign_lord=SIGN_LORDS[sign],
            degree_in_sign=get_degree_in_sign(plon),
            nakshatra=nak_info["nakshatra"],
            star_lord=nak_info["star_lord"],
            sub_lord=get_sub_lord(plon),
            house=house,
            is_retrograde=is_retro,
            speed=speed,
        ))

    outer_swe = {
        "Uranus":  swe.URANUS,
        "Neptune": swe.NEPTUNE,
        "Pluto":   swe.PLUTO,
    }
    transit_outers: List[PlanetInfo] = []
    for op_name, op_id in outer_swe.items():
        res, _ = swe.calc_ut(jd, op_id, flags)
        op_lon = res[0] % 360.0
        op_speed = res[3]
        op_sign = get_sign(op_lon)
        op_nak = get_nakshatra_info(op_lon)
        op_house = get_house_for_longitude(op_lon, cusp_lons) if len(cusp_lons) == 12 else 1
        transit_outers.append(PlanetInfo(
            name=op_name,
            longitude=op_lon,
            sign=op_sign,
            sign_lord=SIGN_LORDS[op_sign],
            degree_in_sign=get_degree_in_sign(op_lon),
            nakshatra=op_nak["nakshatra"],
            star_lord=op_nak["star_lord"],
            sub_lord=get_sub_lord(op_lon),
            house=op_house,
            is_retrograde=op_speed < 0,
            speed=op_speed,
        ))

    # Vedic Gochar house counted from natal Moon sign (1–12)
    natal_moon = chart.get_planet("Moon")
    moon_sign_idx = SIGNS.index(natal_moon.sign) if (natal_moon and natal_moon.sign in SIGNS) else None
    moon_houses: Dict[str, int] = {}
    if moon_sign_idx is not None:
        for tp in transit_planets + transit_outers:
            t_idx = SIGNS.index(tp.sign) if tp.sign in SIGNS else 0
            moon_houses[tp.name] = ((t_idx - moon_sign_idx) % 12) + 1

    # Transit-to-Natal Planet aspects (tight orbs)
    natal_aspects: List[Dict[str, Any]] = []
    natal_targets = list(chart.planets)
    for tp in transit_planets + transit_outers:
        for np in natal_targets:
            sep = _angular_separation(tp.longitude, np.longitude)
            for asp in WESTERN_ASPECTS:
                orb = abs(sep - asp["angle"])
                if orb <= planet_orb:
                    natal_aspects.append({
                        "transit_planet": tp.name,
                        "transit_retro": tp.is_retrograde,
                        "transit_sign": tp.sign,
                        "transit_dms": tp.dms,
                        "transit_house": tp.house,
                        "natal_planet": np.name,
                        "natal_sign": np.sign,
                        "natal_dms": np.dms,
                        "natal_house": np.house,
                        "aspect_name": asp["name"],
                        "aspect_symbol": asp["symbol"],
                        "angle": round(sep, 2),
                        "orb": round(orb, 2),
                        "nature": asp["nature"],
                        "color": asp["color"],
                    })
                    break
    natal_aspects.sort(key=lambda a: a["orb"])

    # Transit-to-Natal House Cusp aspects (tight orbs)
    cusp_aspects: List[Dict[str, Any]] = []
    for tp in transit_planets + transit_outers:
        for c in chart.cusps:
            sep = _angular_separation(tp.longitude, c.longitude)
            for asp in WESTERN_ASPECTS:
                orb = abs(sep - asp["angle"])
                if orb <= cusp_orb:
                    cusp_aspects.append({
                        "transit_planet": tp.name,
                        "transit_retro": tp.is_retrograde,
                        "transit_sign": tp.sign,
                        "transit_dms": tp.dms,
                        "house": c.house,
                        "cusp_sign": c.sign,
                        "cusp_dms": c.dms,
                        "cusp_sub_lord": c.sub_lord,
                        "aspect_name": asp["name"],
                        "aspect_symbol": asp["symbol"],
                        "angle": round(sep, 2),
                        "orb": round(orb, 2),
                        "nature": asp["nature"],
                        "color": asp["color"],
                    })
                    break
    cusp_aspects.sort(key=lambda a: a["orb"])

    return {
        "timestamp_utc": dt_utc.strftime("%d-%m-%Y %H:%M UTC"),
        "date_iso": dt_utc.date().isoformat(),
        "julian_day": jd,
        "ayanamsa": ayanamsa,
        "planets": transit_planets,
        "outer_planets": transit_outers,
        "moon_houses": moon_houses,
        "natal_aspects": natal_aspects,
        "cusp_aspects": cusp_aspects,
    }


def calculate_transit_significators(
    chart: KPChart,
    transits: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Compute KP Transit Significators (Gochar × Natal Significators × Active Dasha).

    For each transiting planet (9 KP planets):
      - Sign Lord  -> natal houses signified (backdrop / environment)
      - Star Lord  -> natal houses signified (strongest delivery trigger)
      - Sub Lord   -> natal houses signified (decisive confirmation / gatekeeper)
      - Own Natal  -> natal houses the planet itself signifies
      - Dasha Match -> overlap between Transit (Star/Sub Lord) houses and active
                       Mahadasha / Antardasha / Pratyantardasha signified houses

    Also builds an inverted House 1–12 activation matrix showing which transits
    currently activate each house (Physical, via Star Lord, via Sub Lord, via Sign Lord).
    """
    if transits is None:
        transits = calculate_current_transits(chart)

    natal_sig = calculate_kp_significators(chart)["planet_significators"]

    def _houses_of(lord_name: str) -> List[int]:
        return list(natal_sig.get(lord_name, {}).get("houses_list", []))

    # Active Dasha Triad (checked as of the transit date when available)
    ref_date = None
    if transits.get("date_iso"):
        try:
            ref_date = datetime.date.fromisoformat(transits["date_iso"])
        except Exception:
            ref_date = None
    maha, antar, prat = find_current_dasha(chart.dashas, ref_date)

    maha_lord = maha.planet if maha else ""
    antar_lord = antar.planet.split(" / ")[1] if (antar and " / " in antar.planet) else ""
    prat_lord = prat.planet.split(" / ")[2] if (prat and " / " in prat.planet) else ""

    dasha_house_map: Dict[int, List[str]] = {h: [] for h in range(1, 13)}
    for role, lord in [("Maha", maha_lord), ("Antar", antar_lord), ("Prat", prat_lord)]:
        if not lord:
            continue
        for h in _houses_of(lord):
            dasha_house_map[h].append(f"{role}:{lord}")

    active_dasha_houses = sorted(h for h, lords in dasha_house_map.items() if lords)
    # Houses promised by 2+ active Dasha lords (sharper KP convergence than union of all 3)
    core_dasha_houses = sorted(h for h, lords in dasha_house_map.items() if len(lords) >= 2)
    peak_dasha_houses = sorted(h for h, lords in dasha_house_map.items() if len(lords) >= 3)
    match_target_set = set(core_dasha_houses) if core_dasha_houses else set(active_dasha_houses)
    peak_set = set(peak_dasha_houses)

    # Planet-wise transit significators
    by_planet: List[Dict[str, Any]] = []
    by_house: Dict[int, Dict[str, Any]] = {
        h: {
            "occupying": [],
            "via_star_lord": [],
            "via_sub_lord": [],
            "via_sign_lord": [],
            "dasha_active": h in match_target_set,
            "dasha_lords": dasha_house_map[h],
        }
        for h in range(1, 13)
    }

    for tp in transits["planets"]:
        sign_h = _houses_of(tp.sign_lord)
        star_h = _houses_of(tp.star_lord)
        sub_h = _houses_of(tp.sub_lord)
        own_h = _houses_of(tp.name)

        star_match = sorted(set(star_h) & match_target_set)
        sub_match = sorted(set(sub_h) & match_target_set)
        combined_match = sorted(set(star_match) | set(sub_match))
        hits_peak = bool((set(star_h) & set(sub_h)) & peak_set)

        if hits_peak:
            agreement = "🔥 Peak (3/3 Star+Sub)"
        elif star_match and sub_match:
            agreement = "⭐ Strong (Star+Sub)"
        elif star_match:
            agreement = "⚡ Active (Star Lord)"
        elif sub_match:
            agreement = "✨ Confirmed (Sub Lord)"
        else:
            agreement = "—"

        by_planet.append({
            "planet": tp.name,
            "retro": tp.is_retrograde,
            "sign": tp.sign,
            "dms": tp.dms,
            "natal_house": tp.house,
            "moon_house": transits["moon_houses"].get(tp.name),
            "sign_lord": tp.sign_lord,
            "sign_lord_houses": sign_h,
            "star_lord": tp.star_lord,
            "star_lord_houses": star_h,
            "sub_lord": tp.sub_lord,
            "sub_lord_houses": sub_h,
            "own_natal_houses": own_h,
            "all_houses": sorted(set([tp.house] + sign_h + star_h + sub_h)),
            "star_dasha_match": star_match,
            "sub_dasha_match": sub_match,
            "dasha_match_houses": combined_match,
            "agreement": agreement,
        })

        # Populate inverted house view
        tag = f"{tp.name}{'℞' if tp.is_retrograde else ''}"
        if 1 <= tp.house <= 12:
            by_house[tp.house]["occupying"].append(tag)
        for h in star_h:
            if 1 <= h <= 12:
                by_house[h]["via_star_lord"].append(f"{tp.name} (SL:{tp.star_lord})")
        for h in sub_h:
            if 1 <= h <= 12:
                by_house[h]["via_sub_lord"].append(f"{tp.name} (Sub:{tp.sub_lord})")
        for h in sign_h:
            if 1 <= h <= 12:
                by_house[h]["via_sign_lord"].append(f"{tp.name} (Sign:{tp.sign_lord})")

    return {
        "dasha_triad": {
            "maha": maha_lord,
            "antar": antar_lord,
            "prat": prat_lord,
            "maha_houses": _houses_of(maha_lord) if maha_lord else [],
            "antar_houses": _houses_of(antar_lord) if antar_lord else [],
            "prat_houses": _houses_of(prat_lord) if prat_lord else [],
            "active_houses": active_dasha_houses,
            "core_houses": core_dasha_houses,
            "peak_houses": peak_dasha_houses,
        },
        "by_planet": by_planet,
        "by_house": by_house,
    }


def build_transit_in_natal_chart(
    chart: KPChart,
    transits: Optional[Dict[str, Any]] = None,
) -> KPChart:
    """
    Build a KPChart representing TRANSITING planets placed inside the native's
    NATAL Placidus house cusps & natal Lagna.

    This returned KPChart works directly with:
      - render_north_indian_chart(transit_chart)   -> Diamond Kundali
      - calculate_kp_significators(transit_chart)  -> 4-Fold A/B/C/D Significators
        (Levels A/B from transit occupants & their current star lords;
         Levels C/D from natal cusp lords & transit planets in their stars)
    """
    if transits is None:
        transits = calculate_current_transits(chart)

    ts_parts = transits["timestamp_utc"].split(" ")
    t_date = ts_parts[0] if len(ts_parts) >= 1 else ""
    t_time = ts_parts[1] if len(ts_parts) >= 2 else "00:00"

    return KPChart(
        name=f"{chart.name} (Transit in Natal Cusps)",
        birth_date=t_date,
        birth_time=t_time,
        birth_place=chart.birth_place,
        latitude=chart.latitude,
        longitude_place=chart.longitude_place,
        timezone_offset=0.0,
        tz_name="UTC",
        julian_day=transits["julian_day"],
        ayanamsa=transits["ayanamsa"],
        lagna_longitude=chart.lagna_longitude,
        planets=list(transits["planets"]),
        outer_planets=list(transits["outer_planets"]),
        cusps=list(chart.cusps),
        dashas=list(chart.dashas),
    )
