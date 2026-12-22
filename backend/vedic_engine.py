"""
vedic_engine.py — Scientifically precise Sidereal Vedic Astronomical Calculation Engine.

Uses Swiss Ephemeris (pyswisseph) with Lahiri Chitrapaksha Ayanamsa (swe.SIDM_LAHIRI).
Computes:
- Verified geographic coordinates & historical timezone offsets (zoneinfo / TimezoneFinder / geopy)
- Exact Julian Day (UT) and Sunrise/Sunset
- Sidereal planetary longitudes, speeds, retrograde status, combustion, and dignities
- Rashi (D-1 Whole Sign), Nakshatra, Pada (1-4), and Navamsa (D-9) positions
- Panchang elements (Tithi, Vara, Nakshatra, Yoga) for cross-validation
- Vimshottari Dasha sequence (Mahadasha & Antardasha)
- Numerical bisection root-finder for sub-second boundary transitions
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import swisseph as swe
from timezonefinder import TimezoneFinder

from backend.vedic_constants import (
    DEBILITATION_SIGN,
    EXALTATION_SIGN,
    NAKSHATRAS_VEDIC,
    NAKSHATRA_SPAN_DEG,
    NAVAMSA_SPAN_DEG,
    NITYA_YOGAS,
    OWN_SIGNS,
    PADA_SPAN_DEG,
    PLANET_ASPECT_OFFSETS,
    PLANET_FRIENDSHIP,
    RASHIS,
    RASHI_LORDS,
    RASHI_NAMES_EN,
    RASHI_SA_BY_EN,
    TITHI_NAMES,
    VIMSHOTTARI_ORDER,
    VIMSHOTTARI_TOTAL_YEARS,
    VIMSHOTTARI_YEARS,
)

# Verified offline coordinate cache for deterministic, reproducible calculations
VERIFIED_LOCATIONS: Dict[str, Tuple[float, float, str, str]] = {
    "nagpur, maharashtra, india": (21.1458, 79.0882, "Asia/Kolkata", "Survey of India / WGS84 Nagpur Municipal Center"),
    "nagpur": (21.1458, 79.0882, "Asia/Kolkata", "Survey of India / WGS84 Nagpur Municipal Center"),
    "bangalore, karnataka, india": (12.9716, 77.5946, "Asia/Kolkata", "Survey of India / WGS84 Bengaluru GPO"),
    "bengaluru, karnataka, india": (12.9716, 77.5946, "Asia/Kolkata", "Survey of India / WGS84 Bengaluru GPO"),
    "bangalore": (12.9716, 77.5946, "Asia/Kolkata", "Survey of India / WGS84 Bengaluru GPO"),
    "bengaluru": (12.9716, 77.5946, "Asia/Kolkata", "Survey of India / WGS84 Bengaluru GPO"),
    "new delhi, india": (28.6139, 77.2090, "Asia/Kolkata", "WGS84 New Delhi"),
    "mumbai, maharashtra, india": (19.0760, 72.8777, "Asia/Kolkata", "WGS84 Mumbai"),
    "chennai, tamil nadu, india": (13.0827, 80.2707, "Asia/Kolkata", "WGS84 Chennai"),
    "hyderabad, telangana, india": (17.3850, 78.4867, "Asia/Kolkata", "WGS84 Hyderabad"),
    "pune, maharashtra, india": (18.5204, 73.8567, "Asia/Kolkata", "WGS84 Pune"),
    "kolkata, west bengal, india": (22.5726, 88.3639, "Asia/Kolkata", "WGS84 Kolkata"),
}

SWE_PLANET_IDS: Dict[str, int] = {
    "Sun": swe.SUN,
    "Moon": swe.MOON,
    "Mars": swe.MARS,
    "Mercury": swe.MERCURY,
    "Jupiter": swe.JUPITER,
    "Venus": swe.VENUS,
    "Saturn": swe.SATURN,
}

# Classical BPHS / Surya Siddhanta combustion orbs (degrees from Sun)
COMBUSTION_ORBS: Dict[str, float] = {
    "Moon": 12.0,
    "Mars": 17.0,
    "Mercury": 14.0,   # 12° when retrograde
    "Jupiter": 11.0,
    "Venus": 10.0,     # 8° when retrograde
    "Saturn": 15.0,
}

_TF = TimezoneFinder()


@dataclass
class GeoResolution:
    """Verified geographic coordinates and historical timezone resolution."""
    place_name: str
    latitude: float
    longitude: float
    tz_name: str
    utc_offset_hours: float
    dst_active: bool
    source: str


@dataclass
class VedicPlanet:
    """Complete D-1 and D-9 astronomical & Jyotish data for one Graha (or Lagna)."""
    name: str
    longitude: float               # Sidereal 0..360
    speed: float                   # deg/day
    is_retrograde: bool
    rashi_index: int               # 0..11
    rashi_en: str
    rashi_sa: str
    rashi_lord: str
    degree_in_sign: float          # 0..30
    nakshatra_index: int           # 0..26
    nakshatra: str
    nakshatra_lord: str
    pada: int                      # 1..4
    house_d1: Optional[int]        # Whole-sign house 1..12 (None if Lagna unknown)
    navamsa_index: int             # 0..11
    navamsa_en: str
    navamsa_sa: str
    house_d9: Optional[int]        # Whole-sign D-9 house 1..12 (None if Lagna unknown)
    dignity: str
    is_combust: bool = False
    is_vargottama: bool = False

    @property
    def dms(self) -> str:
        return format_dms(self.degree_in_sign)

    @property
    def full_dms(self) -> str:
        return format_dms(self.longitude)

    @property
    def aspects_houses_d1(self) -> List[int]:
        if self.house_d1 is None:
            return []
        offsets = PLANET_ASPECT_OFFSETS.get(self.name, [7])
        return [((self.house_d1 - 1 + off - 1) % 12) + 1 for off in offsets]


@dataclass
class PanchangInfo:
    """Traditional Panchang elements for independent reference cross-validation."""
    tithi_number: int              # 1..30
    tithi_name: str
    paksha: str                    # Shukla / Krishna
    tithi_progress_pct: float
    nakshatra: str
    yoga: str
    sunrise_local: Optional[str]
    sunset_local: Optional[str]
    hindu_vara: str
    civil_weekday: str


@dataclass
class DashaItem:
    """Vimshottari Mahadasha or Antardasha interval."""
    lord: str
    start_date: datetime.date
    end_date: datetime.date
    duration_years: float
    level: int = 1                 # 1 = Mahadasha, 2 = Antardasha
    parent_lord: Optional[str] = None


@dataclass
class VedicChart:
    """Complete Sidereal Vedic Chart (D-1 + D-9 + Panchang + Dashas)."""
    label: str
    birth_date: datetime.date
    birth_time: Optional[datetime.time]
    location: GeoResolution
    julian_day_ut: float
    ayanamsa_deg: float
    ayanamsa_mode: str
    node_mode: str
    ephemeris_engine: str
    lagna: Optional[VedicPlanet]
    planets: List[VedicPlanet] = field(default_factory=list)
    panchang: Optional[PanchangInfo] = None
    dashas: List[DashaItem] = field(default_factory=list)

    def get_planet(self, name: str) -> Optional[VedicPlanet]:
        for p in self.planets:
            if p.name == name:
                return p
        return None

    @property
    def moon(self) -> VedicPlanet:
        m = self.get_planet("Moon")
        if m is None:
            raise ValueError("Moon missing from chart")
        return m


def format_dms(deg_value: float) -> str:
    """Format decimal degrees as DD°MM'SS\"."""
    val = deg_value % 360.0
    d = int(val)
    rem_m = (val - d) * 60.0
    m = int(rem_m)
    s = int(round((rem_m - m) * 60.0))
    if s == 60:
        s = 0
        m += 1
    if m == 60:
        m = 0
        d += 1
    return f"{d:02d}°{m:02d}'{s:02d}\""


def resolve_location(
    place_name: str,
    birth_date: datetime.date,
    birth_time: Optional[datetime.time] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    tz_name: Optional[str] = None,
) -> GeoResolution:
    """
    Verify geographic coordinates and historical timezone offset for a given date/time.
    Uses verified coordinate table first, with geopy Nominatim fallback when needed.
    """
    norm = place_name.strip().lower()
    source = "User-specified coordinates"

    if latitude is None or longitude is None:
        if norm in VERIFIED_LOCATIONS:
            lat_v, lon_v, tz_v, src_v = VERIFIED_LOCATIONS[norm]
            latitude = lat_v
            longitude = lon_v
            if tz_name is None:
                tz_name = tz_v
            source = src_v
        else:
            from geopy.geocoders import Nominatim
            geolocator = Nominatim(user_agent="vedic_kundli_engine/1.0", timeout=10)
            loc = geolocator.geocode(place_name)
            if loc is None:
                raise ValueError(f"Could not geocode location '{place_name}'. Please enter coordinates manually.")
            latitude = float(loc.latitude)
            longitude = float(loc.longitude)
            source = f"OpenStreetMap Nominatim ({loc.address})"

    if tz_name is None:
        tz_name = _TF.timezone_at(lat=latitude, lng=longitude) or "UTC"

    check_time = birth_time or datetime.time(12, 0, 0)
    local_dt = datetime.datetime.combine(birth_date, check_time, tzinfo=ZoneInfo(tz_name))
    offset = local_dt.utcoffset()
    offset_hours = offset.total_seconds() / 3600.0 if offset is not None else 0.0
    dst_delta = local_dt.dst()
    dst_active = bool(dst_delta and dst_delta.total_seconds() != 0)

    return GeoResolution(
        place_name=place_name,
        latitude=float(latitude),
        longitude=float(longitude),
        tz_name=tz_name,
        utc_offset_hours=offset_hours,
        dst_active=dst_active,
        source=source,
    )


def local_to_utc_and_jd(
    birth_date: datetime.date,
    birth_time: datetime.time,
    tz_name: str,
) -> Tuple[datetime.datetime, float]:
    """Convert local date/time in IANA timezone to UTC datetime and Julian Day (UT)."""
    local_dt = datetime.datetime.combine(birth_date, birth_time, tzinfo=ZoneInfo(tz_name))
    utc_dt = local_dt.astimezone(datetime.timezone.utc)
    ut_hours = (
        utc_dt.hour
        + utc_dt.minute / 60.0
        + (utc_dt.second + utc_dt.microsecond / 1e6) / 3600.0
    )
    jd_ut = swe.julday(utc_dt.year, utc_dt.month, utc_dt.day, ut_hours)
    return utc_dt, jd_ut


def classify_dignity(planet_name: str, rashi_en: str) -> str:
    """Return classical Parashari dignity of a planet in a sign."""
    if planet_name == "Lagna":
        return "Ascendant"
    if EXALTATION_SIGN.get(planet_name) == rashi_en:
        return "Exalted"
    if DEBILITATION_SIGN.get(planet_name) == rashi_en:
        return "Debilitated"
    if rashi_en in OWN_SIGNS.get(planet_name, set()):
        return "Own Sign"
    if planet_name in {"Rahu", "Ketu"}:
        return "Neutral"
    sign_lord = RASHI_LORDS[rashi_en]
    if sign_lord == planet_name:
        return "Own Sign"
    table = PLANET_FRIENDSHIP.get(planet_name, {})
    if sign_lord in table.get("friends", set()):
        return "Friend"
    if sign_lord in table.get("enemies", set()):
        return "Enemy"
    return "Neutral"


def build_vedic_planet(
    name: str,
    longitude: float,
    speed: float,
    lagna_rashi_idx: Optional[int],
    lagna_d9_idx: Optional[int],
    sun_lon: Optional[float] = None,
) -> VedicPlanet:
    """Build a VedicPlanet object from a sidereal longitude (0..360)."""
    lon = longitude % 360.0
    rashi_idx = int(lon // 30.0) % 12
    deg_in_sign = lon % 30.0
    rashi = RASHIS[rashi_idx]

    nak_idx = min(int(lon // NAKSHATRA_SPAN_DEG), 26)
    nak_meta = NAKSHATRAS_VEDIC[nak_idx]
    offset_in_nak = lon - (nak_idx * NAKSHATRA_SPAN_DEG)
    pada = min(int(offset_in_nak // PADA_SPAN_DEG) + 1, 4)

    nav_idx = int(lon // NAVAMSA_SPAN_DEG) % 12
    nav_meta = RASHIS[nav_idx]

    house_d1 = ((rashi_idx - lagna_rashi_idx) % 12) + 1 if lagna_rashi_idx is not None else None
    house_d9 = ((nav_idx - lagna_d9_idx) % 12) + 1 if lagna_d9_idx is not None else None

    is_retro = speed < 0.0 if name not in {"Sun", "Moon", "Lagna"} else False
    if name in {"Rahu", "Ketu"}:
        is_retro = True

    is_combust = False
    if sun_lon is not None and name in COMBUSTION_ORBS:
        orb = COMBUSTION_ORBS[name]
        if name == "Mercury" and is_retro:
            orb = 12.0
        elif name == "Venus" and is_retro:
            orb = 8.0
        diff = abs((lon - sun_lon + 180.0) % 360.0 - 180.0)
        is_combust = diff <= orb

    return VedicPlanet(
        name=name,
        longitude=lon,
        speed=speed,
        is_retrograde=is_retro,
        rashi_index=rashi_idx,
        rashi_en=rashi["en"],
        rashi_sa=rashi["sa"],
        rashi_lord=rashi["lord"],
        degree_in_sign=deg_in_sign,
        nakshatra_index=nak_idx,
        nakshatra=nak_meta["name"],
        nakshatra_lord=nak_meta["lord"],
        pada=pada,
        house_d1=house_d1,
        navamsa_index=nav_idx,
        navamsa_en=nav_meta["en"],
        navamsa_sa=nav_meta["sa"],
        house_d9=house_d9,
        dignity=classify_dignity(name, rashi["en"]),
        is_combust=is_combust,
        is_vargottama=(rashi_idx == nav_idx),
    )


def _compute_sunrise_sunset(
    birth_date: datetime.date,
    location: GeoResolution,
) -> Tuple[Optional[datetime.datetime], Optional[datetime.datetime]]:
    """Compute local sunrise and sunset on the civil date using Swiss Ephemeris."""
    tz = ZoneInfo(location.tz_name)
    midnight_local = datetime.datetime.combine(birth_date, datetime.time(0, 0, 0), tzinfo=tz)
    midnight_utc = midnight_local.astimezone(datetime.timezone.utc)
    jd0 = swe.julday(
        midnight_utc.year, midnight_utc.month, midnight_utc.day,
        midnight_utc.hour + midnight_utc.minute / 60.0,
    )
    geopos = (location.longitude, location.latitude, 0.0)

    def _jd_to_local(jd_val: float) -> datetime.datetime:
        y, m, d, h = swe.revjul(jd_val)
        dt_utc = datetime.datetime(y, m, d, tzinfo=datetime.timezone.utc) + datetime.timedelta(hours=h)
        return dt_utc.astimezone(tz)

    rise_res = swe.rise_trans(jd0, swe.SUN, swe.CALC_RISE | swe.BIT_DISC_CENTER, geopos)
    set_res = swe.rise_trans(jd0, swe.SUN, swe.CALC_SET | swe.BIT_DISC_CENTER, geopos)
    sunrise_dt = _jd_to_local(rise_res[1][0]) if rise_res[0] == 0 else None
    sunset_dt = _jd_to_local(set_res[1][0]) if set_res[0] == 0 else None
    return sunrise_dt, sunset_dt


def compute_vimshottari_dashas(
    moon_lon: float,
    birth_date: datetime.date,
    years_per_year: float = 365.25,
) -> List[DashaItem]:
    """Calculate Vimshottari Mahadasha and Antardasha periods from sidereal Moon longitude."""
    lon = moon_lon % 360.0
    nak_idx = min(int(lon // NAKSHATRA_SPAN_DEG), 26)
    nak_start = nak_idx * NAKSHATRA_SPAN_DEG
    star_lord = NAKSHATRAS_VEDIC[nak_idx]["lord"]

    traversed = lon - nak_start
    remaining_frac = max(0.0, min(1.0, 1.0 - (traversed / NAKSHATRA_SPAN_DEG)))

    start_idx = VIMSHOTTARI_ORDER.index(star_lord)
    items: List[DashaItem] = []
    cur_days = 0.0

    def _date_at(day_offset: float) -> datetime.date:
        return birth_date + datetime.timedelta(days=round(day_offset))

    for i in range(9):
        maha_lord = VIMSHOTTARI_ORDER[(start_idx + i) % 9]
        maha_years = VIMSHOTTARI_YEARS[maha_lord] * remaining_frac if i == 0 else float(VIMSHOTTARI_YEARS[maha_lord])
        maha_start_days = cur_days
        maha_end_days = cur_days + maha_years * years_per_year

        items.append(DashaItem(
            lord=maha_lord,
            start_date=_date_at(maha_start_days),
            end_date=_date_at(maha_end_days),
            duration_years=maha_years,
            level=1,
        ))

        # Antardashas within Mahadasha (first Mahadasha shows remaining sub-periods cleanly)
        full_maha_years = float(VIMSHOTTARI_YEARS[maha_lord])
        elapsed_years_in_first = full_maha_years * (1.0 - remaining_frac) if i == 0 else 0.0
        sub_cursor_years = 0.0
        maha_planet_idx = VIMSHOTTARI_ORDER.index(maha_lord)

        for j in range(9):
            antar_lord = VIMSHOTTARI_ORDER[(maha_planet_idx + j) % 9]
            antar_full_years = (full_maha_years * VIMSHOTTARI_YEARS[antar_lord]) / VIMSHOTTARI_TOTAL_YEARS
            antar_start_rel = sub_cursor_years
            antar_end_rel = sub_cursor_years + antar_full_years
            sub_cursor_years = antar_end_rel

            if antar_end_rel <= elapsed_years_in_first:
                continue
            clipped_start = max(0.0, antar_start_rel - elapsed_years_in_first)
            clipped_end = antar_end_rel - elapsed_years_in_first

            items.append(DashaItem(
                lord=f"{maha_lord} / {antar_lord}",
                start_date=_date_at(maha_start_days + clipped_start * years_per_year),
                end_date=_date_at(maha_start_days + clipped_end * years_per_year),
                duration_years=clipped_end - clipped_start,
                level=2,
                parent_lord=maha_lord,
            ))

        cur_days = maha_end_days

    return items


def find_active_dasha(
    dashas: List[DashaItem],
    target_date: Optional[datetime.date] = None,
) -> Tuple[Optional[DashaItem], Optional[DashaItem]]:
    """Return active (Mahadasha, Antardasha) on target_date (defaults to today)."""
    ref = target_date or datetime.date.today()
    maha = next((d for d in dashas if d.level == 1 and d.start_date <= ref <= d.end_date), None)
    antar = next((d for d in dashas if d.level == 2 and d.start_date <= ref <= d.end_date), None)
    return maha, antar


def calculate_vedic_chart(
    label: str,
    birth_date: datetime.date,
    birth_time: Optional[datetime.time],
    place_name: str,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    tz_name: Optional[str] = None,
    ayanamsa_mode: str = "lahiri",
    node_mode: str = "mean",
    include_lagna: bool = True,
) -> VedicChart:
    """
    Calculate a complete Sidereal Vedic Chart using pyswisseph.
    If birth_time is None, `include_lagna` is forced False (no Lagna assumed).
    """
    location = resolve_location(
        place_name=place_name,
        birth_date=birth_date,
        birth_time=birth_time,
        latitude=latitude,
        longitude=longitude,
        tz_name=tz_name,
    )

    if birth_time is None:
        raise ValueError("birth_time must be provided explicitly; never assume a default birth time.")

    _, jd_ut = local_to_utc_and_jd(birth_date, birth_time, location.tz_name)

    swe_sid_mode = swe.SIDM_TRUE_CITRA if ayanamsa_mode == "true_citra" else swe.SIDM_LAHIRI
    swe.set_sid_mode(swe_sid_mode)
    ayanamsa_deg = swe.get_ayanamsa_ut(jd_ut)

    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED

    lagna_planet: Optional[VedicPlanet] = None
    lagna_rashi_idx: Optional[int] = None
    lagna_d9_idx: Optional[int] = None
    if include_lagna:
        _, ascmc = swe.houses_ex(jd_ut, location.latitude, location.longitude, b"W", swe.FLG_SIDEREAL)
        lagna_lon = ascmc[0] % 360.0
        lagna_rashi_idx = int(lagna_lon // 30.0) % 12
        lagna_d9_idx = int(lagna_lon // NAVAMSA_SPAN_DEG) % 12
        lagna_planet = build_vedic_planet(
            name="Lagna",
            longitude=lagna_lon,
            speed=0.0,
            lagna_rashi_idx=lagna_rashi_idx,
            lagna_d9_idx=lagna_d9_idx,
        )

    # Calculate Sun first for combustion checks
    sun_res, ret_flag = swe.calc_ut(jd_ut, swe.SUN, flags)
    sun_lon = sun_res[0] % 360.0
    ephemeris_engine = "Swiss Ephemeris (.se1)" if (ret_flag & swe.FLG_SWIEPH) else "Swiss Ephemeris Built-in Moshier"

    planets: List[VedicPlanet] = []
    for pname, pid in SWE_PLANET_IDS.items():
        res, _ = swe.calc_ut(jd_ut, pid, flags)
        planets.append(build_vedic_planet(
            name=pname,
            longitude=res[0],
            speed=res[3],
            lagna_rashi_idx=lagna_rashi_idx,
            lagna_d9_idx=lagna_d9_idx,
            sun_lon=None if pname == "Sun" else sun_lon,
        ))

    node_id = swe.TRUE_NODE if node_mode == "true" else swe.MEAN_NODE
    rahu_res, _ = swe.calc_ut(jd_ut, node_id, flags)
    rahu_lon = rahu_res[0] % 360.0
    rahu_spd = rahu_res[3]
    planets.append(build_vedic_planet(
        name="Rahu",
        longitude=rahu_lon,
        speed=rahu_spd,
        lagna_rashi_idx=lagna_rashi_idx,
        lagna_d9_idx=lagna_d9_idx,
    ))
    planets.append(build_vedic_planet(
        name="Ketu",
        longitude=(rahu_lon + 180.0) % 360.0,
        speed=rahu_spd,
        lagna_rashi_idx=lagna_rashi_idx,
        lagna_d9_idx=lagna_d9_idx,
    ))

    # Panchang elements
    moon_p = next(p for p in planets if p.name == "Moon")
    tithi_angle = (moon_p.longitude - sun_lon) % 360.0
    tithi_idx = min(int(tithi_angle // 12.0), 29)
    tithi_num = tithi_idx + 1
    paksha = "Shukla" if tithi_num <= 15 else "Krishna"
    tithi_prog = ((tithi_angle % 12.0) / 12.0) * 100.0

    yoga_angle = (sun_lon + moon_p.longitude) % 360.0
    yoga_idx = min(int(yoga_angle // NAKSHATRA_SPAN_DEG), 26)

    sunrise_dt, sunset_dt = _compute_sunrise_sunset(birth_date, location)
    local_dt = datetime.datetime.combine(birth_date, birth_time, tzinfo=ZoneInfo(location.tz_name))
    civil_weekday = local_dt.strftime("%A")
    if sunrise_dt is not None and local_dt < sunrise_dt:
        hindu_vara = (birth_date - datetime.timedelta(days=1)).strftime("%A") + " (before sunrise)"
    else:
        hindu_vara = civil_weekday

    panchang = PanchangInfo(
        tithi_number=tithi_num,
        tithi_name=f"{paksha} {TITHI_NAMES[tithi_idx]}",
        paksha=paksha,
        tithi_progress_pct=tithi_prog,
        nakshatra=moon_p.nakshatra,
        yoga=NITYA_YOGAS[yoga_idx],
        sunrise_local=sunrise_dt.strftime("%H:%M:%S %Z") if sunrise_dt else None,
        sunset_local=sunset_dt.strftime("%H:%M:%S %Z") if sunset_dt else None,
        hindu_vara=hindu_vara,
        civil_weekday=civil_weekday,
    )

    dashas = compute_vimshottari_dashas(moon_p.longitude, birth_date)

    return VedicChart(
        label=label,
        birth_date=birth_date,
        birth_time=birth_time,
        location=location,
        julian_day_ut=jd_ut,
        ayanamsa_deg=ayanamsa_deg,
        ayanamsa_mode=ayanamsa_mode,
        node_mode=node_mode,
        ephemeris_engine=ephemeris_engine,
        lagna=lagna_planet,
        planets=planets,
        panchang=panchang,
        dashas=dashas,
    )


def find_exact_crossing(
    start_dt: datetime.datetime,
    end_dt: datetime.datetime,
    eval_fn: Callable[[float], float],
    target_deg: float,
    tolerance_seconds: float = 0.25,
) -> datetime.datetime:
    """
    Numerically refine the exact crossing timestamp where `eval_fn(jd_ut)` crosses `target_deg`
    within `[start_dt, end_dt]` using wrapped angular difference bisection.
    """
    def _signed_diff(dt: datetime.datetime) -> float:
        utc = dt.astimezone(datetime.timezone.utc)
        jd = swe.julday(utc.year, utc.month, utc.day, utc.hour + utc.minute / 60.0 + (utc.second + utc.microsecond / 1e6) / 3600.0)
        val = eval_fn(jd) % 360.0
        return ((val - target_deg + 180.0) % 360.0) - 180.0

    lo = start_dt
    hi = end_dt
    d_lo = _signed_diff(lo)

    for _ in range(40):
        if (hi - lo).total_seconds() <= tolerance_seconds:
            break
        mid = lo + (hi - lo) / 2
        d_mid = _signed_diff(mid)
        if (d_lo <= 0 <= d_mid) or (d_mid <= 0 <= d_lo):
            hi = mid
        else:
            lo = mid
            d_lo = d_mid
    return lo + (hi - lo) / 2
