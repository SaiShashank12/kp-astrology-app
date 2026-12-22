"""
models.py — Dataclasses for KP Astrology chart data.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PlanetInfo:
    """Holds KP positional data for one planet."""
    name: str
    longitude: float          # Sidereal longitude 0–360°
    sign: str
    sign_lord: str
    degree_in_sign: float     # 0–30°
    nakshatra: str
    star_lord: str
    sub_lord: str
    house: int                # House the planet occupies (1–12)
    is_retrograde: bool = False
    speed: float = 0.0        # degrees/day

    @property
    def dms(self) -> str:
        """Return longitude as Degrees°Minutes'Seconds format."""
        deg = int(self.degree_in_sign)
        mins = int((self.degree_in_sign - deg) * 60)
        secs = int(((self.degree_in_sign - deg) * 60 - mins) * 60)
        return f"{deg:02d}°{mins:02d}'{secs:02d}\""

    @property
    def retro_marker(self) -> str:
        return " ℞" if self.is_retrograde else ""


@dataclass
class CuspInfo:
    """Holds KP data for one house cusp."""
    house: int                # 1–12
    longitude: float          # Sidereal longitude 0–360°
    sign: str
    sign_lord: str
    degree_in_sign: float     # 0–30°
    nakshatra: str
    star_lord: str
    sub_lord: str

    @property
    def dms(self) -> str:
        deg = int(self.degree_in_sign)
        mins = int((self.degree_in_sign - deg) * 60)
        secs = int(((self.degree_in_sign - deg) * 60 - mins) * 60)
        return f"{deg:02d}°{mins:02d}'{secs:02d}\""


@dataclass
class AspectInfo:
    """Holds Western aspect data between two astrological bodies."""
    body1: str
    body2: str
    aspect_name: str    # "Conjunction", "Sextile", "Square", "Trine", "Opposition"
    aspect_symbol: str  # ☌, ⚹, □, △, ☍
    angle: float        # e.g. 120.4°
    exact_angle: float  # 0, 60, 90, 120, 180
    orb: float          # difference from exact
    nature: str         # "Harmonious", "Challenging", "Neutral"
    color: str          # hex color for lines/badges


@dataclass
class DashaPeriod:
    """Represents a Vimshottari Dasha or Antardasha period."""
    planet: str
    start_date: str
    end_date: str
    level: int = 1   # 1 = Mahadasha, 2 = Antardasha, 3 = Pratiantardasha


@dataclass
class KPChart:
    """Full KP birth chart."""
    # Birth details
    name: str
    birth_date: str           # "DD-MM-YYYY"
    birth_time: str           # "HH:MM"
    birth_place: str
    latitude: float
    longitude_place: float
    timezone_offset: float    # hours from UTC (e.g., +5.5 for IST)
    julian_day: float

    # Ayanamsa
    ayanamsa: float           # degrees

    # Chart data
    lagna_longitude: float    # Ascendant sidereal longitude
    tz_name: str = "UTC"      # Timezone string (e.g. "Asia/Kolkata")
    planets: list = field(default_factory=list)        # List[PlanetInfo]
    outer_planets: list = field(default_factory=list)  # List[PlanetInfo] (Uranus, Neptune, Pluto)
    cusps: list = field(default_factory=list)          # List[CuspInfo]
    dashas: list = field(default_factory=list)         # List[DashaPeriod]

    @property
    def lagna_sign(self) -> str:
        from backend.constants import get_sign
        return get_sign(self.lagna_longitude)

    def get_planet(self, name: str) -> Optional[PlanetInfo]:
        for p in self.planets:
            if p.name == name:
                return p
        return None

    def get_cusp(self, house: int) -> Optional[CuspInfo]:
        for c in self.cusps:
            if c.house == house:
                return c
        return None
