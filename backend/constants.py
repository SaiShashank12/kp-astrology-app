"""
constants.py — KP Astrology static reference tables.

Contains:
- 12 Zodiac signs
- 27 Nakshatras with their Star Lords
- Vimsottari Dasha order and years
- Full 249-entry KP sub-lord table (pre-computed for all 360°)
- Planet display colors and symbols
"""

# ─────────────────────────────────────────────
# ZODIAC SIGNS
# ─────────────────────────────────────────────
SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer",
    "Leo", "Virgo", "Libra", "Scorpio",
    "Sagittarius", "Capricorn", "Aquarius", "Pisces"
]

SIGN_LORDS = {
    "Aries": "Mars",
    "Taurus": "Venus",
    "Gemini": "Mercury",
    "Cancer": "Moon",
    "Leo": "Sun",
    "Virgo": "Mercury",
    "Libra": "Venus",
    "Scorpio": "Mars",
    "Sagittarius": "Jupiter",
    "Capricorn": "Saturn",
    "Aquarius": "Saturn",
    "Pisces": "Jupiter",
}

SIGN_SYMBOLS = {
    "Aries": "♈", "Taurus": "♉", "Gemini": "♊", "Cancer": "♋",
    "Leo": "♌", "Virgo": "♍", "Libra": "♎", "Scorpio": "♏",
    "Sagittarius": "♐", "Capricorn": "♑", "Aquarius": "♒", "Pisces": "♓"
}

# ─────────────────────────────────────────────
# PLANETS
# ─────────────────────────────────────────────
PLANETS = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Rahu", "Ketu"]

PLANET_COLORS = {
    "Sun":     "#FFB300",   # Amber
    "Moon":    "#90CAF9",   # Light Blue
    "Mercury": "#A5D6A7",   # Light Green
    "Venus":   "#F48FB1",   # Pink
    "Mars":    "#EF9A9A",   # Red
    "Jupiter": "#FFE082",   # Yellow
    "Saturn":  "#B0BEC5",   # Blue Grey
    "Rahu":    "#CE93D8",   # Purple
    "Ketu":    "#FFCCBC",   # Deep Orange light
}

PLANET_SYMBOLS = {
    "Sun":     "☉",
    "Moon":    "☽",
    "Mercury": "☿",
    "Venus":   "♀",
    "Mars":    "♂",
    "Jupiter": "♃",
    "Saturn":  "♄",
    "Rahu":    "☊",
    "Ketu":    "☋",
    "Uranus":  "♅",
    "Neptune": "♆",
    "Pluto":   "♇",
}

# ─────────────────────────────────────────────
# WESTERN ASTROLOGY ELEMENTS & MODALITIES
# ─────────────────────────────────────────────
ELEMENT_SIGNS = {
    "Fire":  ["Aries", "Leo", "Sagittarius"],
    "Earth": ["Taurus", "Virgo", "Capricorn"],
    "Air":   ["Gemini", "Libra", "Aquarius"],
    "Water": ["Cancer", "Scorpio", "Pisces"],
}
ELEMENT_EMOJIS = {"Fire": "🔥", "Earth": "🌍", "Air": "💨", "Water": "💧"}
ELEMENT_COLORS = {"Fire": "#FF5722", "Earth": "#8BC34A", "Air": "#00BCD4", "Water": "#2196F3"}
ELEMENT_DESCRIPTIONS = {
    "Fire":  "Vitality, enthusiasm, inspiration, spontaneity, and creative drive.",
    "Earth": "Practicality, discipline, material focus, reliability, and realism.",
    "Air":   "Intellect, communication, conceptual thinking, ideas, and social connection.",
    "Water": "Emotional depth, intuition, empathy, psychic receptivity, and compassion.",
}

MODALITY_SIGNS = {
    "Cardinal": ["Aries", "Cancer", "Libra", "Capricorn"],
    "Fixed":    ["Taurus", "Leo", "Scorpio", "Aquarius"],
    "Mutable":  ["Gemini", "Virgo", "Sagittarius", "Pisces"],
}
MODALITY_EMOJIS = {"Cardinal": "⚡", "Fixed": "🏛️", "Mutable": "🌊"}
MODALITY_DESCRIPTIONS = {
    "Cardinal": "Initiators, pioneers, action-oriented leaders who set projects in motion.",
    "Fixed":    "Stabilizers, determined builders, loyal sustainers who see things through.",
    "Mutable":  "Adaptable mediators, flexible thinkers, resourcefully navigating transitions.",
}

WESTERN_ASPECTS = [
    {"name": "Conjunction", "symbol": "☌", "angle": 0.0,   "orb": 8.0, "nature": "Major Fusion",         "color": "#FFD700"},
    {"name": "Sextile",     "symbol": "⚹", "angle": 60.0,  "orb": 6.0, "nature": "Harmonious (Flow)",     "color": "#64B5F6"},
    {"name": "Square",      "symbol": "□", "angle": 90.0,  "orb": 7.0, "nature": "Challenging (Dynamic)", "color": "#EF5350"},
    {"name": "Trine",       "symbol": "△", "angle": 120.0, "orb": 8.0, "nature": "Harmonious (Ease)",     "color": "#81C784"},
    {"name": "Opposition",  "symbol": "☍", "angle": 180.0, "orb": 8.0, "nature": "Challenging (Polarity)","color": "#E57373"},
]

OUTER_PLANETS = ["Uranus", "Neptune", "Pluto"]
PLANET_COLORS.update({
    "Uranus":  "#4DD0E1",
    "Neptune": "#7986CB",
    "Pluto":   "#BA68C8",
})

# ─────────────────────────────────────────────
# NAKSHATRAS (27 stars)
# Each spans 13°20' = 13.3333...°
# ─────────────────────────────────────────────
NAKSHATRAS = [
    {"name": "Ashwini",      "lord": "Ketu",    "start":   0.0000},
    {"name": "Bharani",      "lord": "Venus",   "start":  13.3333},
    {"name": "Krittika",     "lord": "Sun",     "start":  26.6667},
    {"name": "Rohini",       "lord": "Moon",    "start":  40.0000},
    {"name": "Mrigashira",   "lord": "Mars",    "start":  53.3333},
    {"name": "Ardra",        "lord": "Rahu",    "start":  66.6667},
    {"name": "Punarvasu",    "lord": "Jupiter", "start":  80.0000},
    {"name": "Pushya",       "lord": "Saturn",  "start":  93.3333},
    {"name": "Ashlesha",     "lord": "Mercury", "start": 106.6667},
    {"name": "Magha",        "lord": "Ketu",    "start": 120.0000},
    {"name": "Purva Phalguni","lord": "Venus",  "start": 133.3333},
    {"name": "Uttara Phalguni","lord":"Sun",    "start": 146.6667},
    {"name": "Hasta",        "lord": "Moon",    "start": 160.0000},
    {"name": "Chitra",       "lord": "Mars",    "start": 173.3333},
    {"name": "Swati",        "lord": "Rahu",    "start": 186.6667},
    {"name": "Vishakha",     "lord": "Jupiter", "start": 200.0000},
    {"name": "Anuradha",     "lord": "Saturn",  "start": 213.3333},
    {"name": "Jyeshtha",     "lord": "Mercury", "start": 226.6667},
    {"name": "Mula",         "lord": "Ketu",    "start": 240.0000},
    {"name": "Purva Ashadha","lord": "Venus",   "start": 253.3333},
    {"name": "Uttara Ashadha","lord":"Sun",     "start": 266.6667},
    {"name": "Shravana",     "lord": "Moon",    "start": 280.0000},
    {"name": "Dhanishtha",   "lord": "Mars",    "start": 293.3333},
    {"name": "Shatabhisha",  "lord": "Rahu",    "start": 306.6667},
    {"name": "Purva Bhadrapada","lord":"Jupiter","start":320.0000},
    {"name": "Uttara Bhadrapada","lord":"Saturn","start":333.3333},
    {"name": "Revati",       "lord": "Mercury", "start": 346.6667},
]

# ─────────────────────────────────────────────
# VIMSOTTARI DASHA — order and years
# ─────────────────────────────────────────────
VIMSHOTTARI_ORDER = [
    "Ketu", "Venus", "Sun", "Moon", "Mars",
    "Rahu", "Jupiter", "Saturn", "Mercury"
]
VIMSHOTTARI_YEARS = {
    "Ketu":    7,
    "Venus":   20,
    "Sun":     6,
    "Moon":    10,
    "Mars":    7,
    "Rahu":    18,
    "Jupiter": 16,
    "Saturn":  19,
    "Mercury": 17,
}
VIMSHOTTARI_TOTAL = 120  # years


# ─────────────────────────────────────────────
# KP SUB-LORD TABLE (pre-computed)
# Generates a list of (start_degree, end_degree, nakshatra_index, star_lord, sub_lord)
# covering the full 360° zodiac.
# ─────────────────────────────────────────────

def _build_sub_lord_table():
    """
    Pre-compute the KP sub-lord table for all 360°.
    
    Each of the 27 Nakshatras (13°20' each) is divided into 9 subs
    in Vimsottari order, proportional to Dasha years.
    Total subs = 27 × 9 = 243 entries.
    """
    table = []
    nak_span = 800.0  # arc-minutes per nakshatra (13°20' = 800')
    total_years = VIMSHOTTARI_TOTAL

    for nak_idx, nak in enumerate(NAKSHATRAS):
        star_lord = nak["lord"]
        # Find the starting sub in Vimsottari order for this nakshatra
        # The sub sequence starts from the star_lord itself
        start_idx = VIMSHOTTARI_ORDER.index(star_lord)

        current_deg = nak["start"]

        for i in range(9):
            sub_planet = VIMSHOTTARI_ORDER[(start_idx + i) % 9]
            sub_years = VIMSHOTTARI_YEARS[sub_planet]
            sub_span_deg = (sub_years / total_years) * (800 / 60.0)  # convert minutes→degrees

            table.append({
                "start":      round(current_deg, 6),
                "end":        round(current_deg + sub_span_deg, 6),
                "nak_index":  nak_idx,
                "nakshatra":  nak["name"],
                "star_lord":  star_lord,
                "sub_lord":   sub_planet,
            })
            current_deg += sub_span_deg

    return table


# Build the table at module import time
KP_SUB_LORD_TABLE = _build_sub_lord_table()


def get_nakshatra_info(longitude: float) -> dict:
    """Return nakshatra name and star lord for a sidereal longitude (0–360)."""
    lon = longitude % 360.0
    idx = int(lon / (800 / 60.0))  # 800 arcmin = 13.333° per nakshatra
    idx = min(idx, 26)
    nak = NAKSHATRAS[idx]
    return {"nakshatra": nak["name"], "star_lord": nak["lord"], "nak_index": idx}


def get_sub_lord(longitude: float) -> str:
    """Return the KP sub-lord for a given sidereal longitude (0–360)."""
    lon = longitude % 360.0
    for entry in KP_SUB_LORD_TABLE:
        if entry["start"] <= lon < entry["end"]:
            return entry["sub_lord"]
    # Edge case: exactly 360.0
    return KP_SUB_LORD_TABLE[-1]["sub_lord"]


def get_sign(longitude: float) -> str:
    """Return the zodiac sign for a sidereal longitude (0–360)."""
    lon = longitude % 360.0
    idx = int(lon / 30.0)
    return SIGNS[idx]


def get_degree_in_sign(longitude: float) -> float:
    """Return degrees within the sign (0–30)."""
    return longitude % 30.0
