"""
vedic_constants.py — Traditional Parashari Jyotish and Ashtakoota reference tables.

Primary Sources:
- Brihat Parashara Hora Shastra (BPHS) — Rashis, Graha Maitri, Navamsa (D-9), Manglik exceptions
- Muhurta Chintamani (Rama Daivajna) & B.V. Raman's "Muhurtha" — Ashtakoota Guna Milan tables
- Surya Siddhanta / Rashtriya Panchang — Lahiri Chitrapaksha Ayanamsa & Panchang elements
"""

from typing import Dict, List, Tuple

# ─────────────────────────────────────────────────────────────────────────────
# 12 ZODIAC SIGNS (RASHIS) — 0-indexed (0 = Mesha/Aries .. 11 = Meena/Pisces)
# ─────────────────────────────────────────────────────────────────────────────
RASHIS: List[Dict[str, str]] = [
    {"index": 0,  "en": "Aries",       "sa": "Mesha",      "lord": "Mars",    "element": "Fire",  "varna": "Kshatriya", "symbol": "♈"},
    {"index": 1,  "en": "Taurus",      "sa": "Vrishabha",  "lord": "Venus",   "element": "Earth", "varna": "Vaishya",   "symbol": "♉"},
    {"index": 2,  "en": "Gemini",      "sa": "Mithuna",    "lord": "Mercury", "element": "Air",   "element_short": "Air", "varna": "Shudra", "symbol": "♊"},
    {"index": 3,  "en": "Cancer",      "sa": "Karka",      "lord": "Moon",    "element": "Water", "varna": "Brahmin",   "symbol": "♋"},
    {"index": 4,  "en": "Leo",         "sa": "Simha",      "lord": "Sun",     "element": "Fire",  "varna": "Kshatriya", "symbol": "♌"},
    {"index": 5,  "en": "Virgo",       "sa": "Kanya",      "lord": "Mercury", "element": "Earth", "varna": "Vaishya",   "symbol": "♍"},
    {"index": 6,  "en": "Libra",       "sa": "Tula",       "lord": "Venus",   "element": "Air",   "varna": "Shudra",    "symbol": "♎"},
    {"index": 7,  "en": "Scorpio",     "sa": "Vrischika",  "lord": "Mars",    "element": "Water", "varna": "Brahmin",   "symbol": "♏"},
    {"index": 8,  "en": "Sagittarius", "sa": "Dhanu",      "lord": "Jupiter", "element": "Fire",  "varna": "Kshatriya", "symbol": "♐"},
    {"index": 9,  "en": "Capricorn",   "sa": "Makara",     "lord": "Saturn",  "element": "Earth", "varna": "Vaishya",   "symbol": "♑"},
    {"index": 10, "en": "Aquarius",    "sa": "Kumbha",     "lord": "Saturn",  "element": "Air",   "varna": "Shudra",    "symbol": "♒"},
    {"index": 11, "en": "Pisces",      "sa": "Meena",      "lord": "Jupiter", "element": "Water", "varna": "Brahmin",   "symbol": "♓"},
]

RASHI_NAMES_EN = [r["en"] for r in RASHIS]
RASHI_NAMES_SA = [r["sa"] for r in RASHIS]
RASHI_LORDS = {r["en"]: r["lord"] for r in RASHIS}
RASHI_SA_BY_EN = {r["en"]: r["sa"] for r in RASHIS}
RASHI_EN_BY_SA = {r["sa"]: r["en"] for r in RASHIS}

# ─────────────────────────────────────────────────────────────────────────────
# 27 NAKSHATRAS (13°20' = 800 arcmin each; 4 padas of 3°20' = 200 arcmin)
# Nadi follows the classical Sarpakara (snake) 3-cycle:
#   Adi, Madhya, Antya | Antya, Madhya, Adi | ...
# ─────────────────────────────────────────────────────────────────────────────
NAKSHATRA_SPAN_DEG = 40.0 / 3.0       # 13.333333333333334°
PADA_SPAN_DEG = 10.0 / 3.0            # 3.3333333333333335°
NAVAMSA_SPAN_DEG = 30.0 / 9.0         # 3.3333333333333335°

NAKSHATRAS_VEDIC: List[Dict[str, str]] = [
    {"index": 0,  "name": "Ashwini",          "lord": "Ketu",    "gana": "Deva",      "nadi": "Adi",    "yoni": "Ashwa",   "yoni_en": "Horse"},
    {"index": 1,  "name": "Bharani",          "lord": "Venus",   "gana": "Manushya",  "nadi": "Madhya", "yoni": "Gaja",    "yoni_en": "Elephant"},
    {"index": 2,  "name": "Krittika",         "lord": "Sun",     "gana": "Rakshasa",  "nadi": "Antya",  "yoni": "Mesha",   "yoni_en": "Sheep"},
    {"index": 3,  "name": "Rohini",           "lord": "Moon",    "gana": "Manushya",  "nadi": "Antya",  "yoni": "Sarpa",   "yoni_en": "Serpent"},
    {"index": 4,  "name": "Mrigashira",       "lord": "Mars",    "gana": "Deva",      "nadi": "Madhya", "yoni": "Sarpa",   "yoni_en": "Serpent"},
    {"index": 5,  "name": "Ardra",            "lord": "Rahu",    "gana": "Manushya",  "nadi": "Adi",    "yoni": "Shwana",  "yoni_en": "Dog"},
    {"index": 6,  "name": "Punarvasu",        "lord": "Jupiter", "gana": "Deva",      "nadi": "Adi",    "yoni": "Marjara", "yoni_en": "Cat"},
    {"index": 7,  "name": "Pushya",           "lord": "Saturn",  "gana": "Deva",      "nadi": "Madhya", "yoni": "Mesha",   "yoni_en": "Sheep"},
    {"index": 8,  "name": "Ashlesha",         "lord": "Mercury", "gana": "Rakshasa",  "nadi": "Antya",  "yoni": "Marjara", "yoni_en": "Cat"},
    {"index": 9,  "name": "Magha",            "lord": "Ketu",    "gana": "Rakshasa",  "nadi": "Antya",  "yoni": "Mushaka", "yoni_en": "Rat"},
    {"index": 10, "name": "Purva Phalguni",   "lord": "Venus",   "gana": "Manushya",  "nadi": "Madhya", "yoni": "Mushaka", "yoni_en": "Rat"},
    {"index": 11, "name": "Uttara Phalguni",  "lord": "Sun",     "gana": "Manushya",  "nadi": "Adi",    "yoni": "Gau",     "yoni_en": "Cow"},
    {"index": 12, "name": "Hasta",            "lord": "Moon",    "gana": "Deva",      "nadi": "Adi",    "yoni": "Mahisha", "yoni_en": "Buffalo"},
    {"index": 13, "name": "Chitra",           "lord": "Mars",    "gana": "Rakshasa",  "nadi": "Madhya", "yoni": "Vyaghra", "yoni_en": "Tiger"},
    {"index": 14, "name": "Swati",            "lord": "Rahu",    "gana": "Deva",      "nadi": "Adi",    "yoni": "Mahisha", "yoni_en": "Buffalo"},
    {"index": 15, "name": "Vishakha",         "lord": "Jupiter", "gana": "Rakshasa",  "nadi": "Antya",  "yoni": "Vyaghra", "yoni_en": "Tiger"},
    {"index": 16, "name": "Anuradha",         "lord": "Saturn",  "gana": "Deva",      "nadi": "Madhya", "yoni": "Mriga",   "yoni_en": "Deer"},
    {"index": 17, "name": "Jyeshtha",         "lord": "Mercury", "gana": "Rakshasa",  "nadi": "Adi",    "yoni": "Mriga",   "yoni_en": "Deer"},
    {"index": 18, "name": "Mula",             "lord": "Ketu",    "gana": "Rakshasa",  "nadi": "Adi",    "yoni": "Shwana",  "yoni_en": "Dog"},
    {"index": 19, "name": "Purva Ashadha",    "lord": "Venus",   "gana": "Manushya",  "nadi": "Madhya", "yoni": "Vanara",  "yoni_en": "Monkey"},
    {"index": 20, "name": "Uttara Ashadha",   "lord": "Sun",     "gana": "Manushya",  "nadi": "Antya",  "yoni": "Nakula",  "yoni_en": "Mongoose"},
    {"index": 21, "name": "Shravana",         "lord": "Moon",    "gana": "Deva",      "nadi": "Antya",  "yoni": "Vanara",  "yoni_en": "Monkey"},
    {"index": 22, "name": "Dhanishtha",       "lord": "Mars",    "gana": "Rakshasa",  "nadi": "Madhya", "yoni": "Simha",   "yoni_en": "Lion"},
    {"index": 23, "name": "Shatabhisha",      "lord": "Rahu",    "gana": "Rakshasa",  "nadi": "Adi",    "yoni": "Ashwa",   "yoni_en": "Horse"},
    {"index": 24, "name": "Purva Bhadrapada", "lord": "Jupiter", "gana": "Manushya",  "nadi": "Adi",    "yoni": "Simha",   "yoni_en": "Lion"},
    {"index": 25, "name": "Uttara Bhadrapada","lord": "Saturn",  "gana": "Manushya",  "nadi": "Madhya", "yoni": "Gau",     "yoni_en": "Cow"},
    {"index": 26, "name": "Revati",           "lord": "Mercury", "gana": "Deva",      "nadi": "Antya",  "yoni": "Gaja",    "yoni_en": "Elephant"},
]

# Wait — verify Swati Nadi! Look closely at index 14 (15th nakshatra):
# 13 Hasta=Adi, 14 Chitra=Madhya, 15 Swati=Antya!
# Let's enforce the exact Sarpakara pattern programmatically/explicitly:
# Cycle of 6: [Adi, Madhya, Antya, Antya, Madhya, Adi]
_SARPAKARA_6 = ["Adi", "Madhya", "Antya", "Antya", "Madhya", "Adi"]
for _i, _n in enumerate(NAKSHATRAS_VEDIC):
    _n["nadi"] = _SARPAKARA_6[_i % 6]

# Verify:
# 0 Ashwini=Adi, 1 Bharani=Madhya, 2 Krittika=Antya, 3 Rohini=Antya, 4 Mrigashira=Madhya, 5 Ardra=Adi
# 6 Punarvasu=Adi, 7 Pushya=Madhya, 8 Ashlesha=Antya, 9 Magha=Antya, 10 P.Phalguni=Madhya, 11 U.Phalguni=Adi
# 12 Hasta=Adi, 13 Chitra=Madhya, 14 Swati=Antya, 15 Vishakha=Antya, 16 Anuradha=Madhya, 17 Jyeshtha=Adi
# 18 Mula=Adi, 19 P.Ashadha=Madhya, 20 U.Ashadha=Antya, 21 Shravana=Antya, 22 Dhanishtha=Madhya, 23 Shatabhisha=Adi
# 24 P.Bhadrapada=Adi, 25 U.Bhadrapada=Madhya, 26 Revati=Antya

# ─────────────────────────────────────────────────────────────────────────────
# 1. VARNA KOOTA (Max 1 pt) — Muhurta Chintamani
# ─────────────────────────────────────────────────────────────────────────────
VARNA_RANK: Dict[str, int] = {
    "Shudra": 1,
    "Vaishya": 2,
    "Kshatriya": 3,
    "Brahmin": 4,
}

# ─────────────────────────────────────────────────────────────────────────────
# 2. VASHYA KOOTA (Max 2 pts) — Muhurta Chintamani / B.V. Raman
# Keys: (bride_vashya, groom_vashya) -> score
# Groups: Chatushpada, Manava, Jalachara, Vanachara, Keeta
# ─────────────────────────────────────────────────────────────────────────────
VASHYA_MATRIX: Dict[Tuple[str, str], float] = {
    ("Chatushpada", "Chatushpada"): 2.0,
    ("Chatushpada", "Manava"):      1.0,
    ("Chatushpada", "Jalachara"):   1.0,
    ("Chatushpada", "Vanachara"):   0.5,
    ("Chatushpada", "Keeta"):       1.0,

    ("Manava",      "Chatushpada"): 1.0,
    ("Manava",      "Manava"):      2.0,
    ("Manava",      "Jalachara"):   0.5,
    ("Manava",      "Vanachara"):   0.0,
    ("Manava",      "Keeta"):       1.0,

    ("Jalachara",   "Chatushpada"): 1.0,
    ("Jalachara",   "Manava"):      0.5,
    ("Jalachara",   "Jalachara"):   2.0,
    ("Jalachara",   "Vanachara"):   0.0,
    ("Jalachara",   "Keeta"):       1.0,

    ("Vanachara",   "Chatushpada"): 0.5,
    ("Vanachara",   "Manava"):      0.0,
    ("Vanachara",   "Jalachara"):   0.0,
    ("Vanachara",   "Vanachara"):   2.0,
    ("Vanachara",   "Keeta"):       0.0,

    ("Keeta",       "Chatushpada"): 1.0,
    ("Keeta",       "Manava"):      1.0,
    ("Keeta",       "Jalachara"):   1.0,
    ("Keeta",       "Vanachara"):   0.0,
    ("Keeta",       "Keeta"):       2.0,
}

# ─────────────────────────────────────────────────────────────────────────────
# 3. TARA KOOTA (Max 3 pts) — Navatara Chakra
# Remainders 1..9 (0 mapped to 9)
# ─────────────────────────────────────────────────────────────────────────────
TARA_NAMES: Dict[int, str] = {
    1: "Janma",
    2: "Sampat",
    3: "Vipat",
    4: "Kshema",
    5: "Pratyari",
    6: "Sadhaka",
    7: "Vadha",
    8: "Mitra",
    9: "Ati-Mitra",
}
INAUSPICIOUS_TARAS = {3, 5, 7}

# ─────────────────────────────────────────────────────────────────────────────
# 4. YONI KOOTA (Max 4 pts) — 14 x 14 Matrix (Muhurta Chintamani)
# ─────────────────────────────────────────────────────────────────────────────
YONI_ORDER = [
    "Ashwa", "Gaja", "Mesha", "Sarpa", "Shwana", "Marjara", "Mushaka",
    "Gau", "Mahisha", "Vyaghra", "Mriga", "Vanara", "Nakula", "Simha",
]

_YONI_ROWS = [
    # Ash Gaj Mes Sar Shw Mar Mus Gau Mah Vya Mri Van Nak Sim
    [4,   2,  2,  3,  2,  2,  2,  1,  0,  1,  3,  3,  2,  1],  # Ashwa (Horse)
    [2,   4,  3,  3,  2,  2,  2,  2,  3,  1,  2,  3,  2,  0],  # Gaja (Elephant)
    [2,   3,  4,  2,  1,  2,  1,  3,  3,  1,  2,  0,  3,  1],  # Mesha (Sheep)
    [3,   3,  2,  4,  2,  1,  1,  1,  1,  2,  2,  2,  0,  2],  # Sarpa (Serpent)
    [2,   2,  1,  2,  4,  2,  1,  2,  2,  1,  0,  2,  2,  2],  # Shwana (Dog)
    [2,   2,  2,  1,  2,  4,  0,  2,  2,  1,  3,  3,  2,  1],  # Marjara (Cat)
    [2,   2,  1,  1,  1,  0,  4,  2,  2,  3,  2,  2,  2,  1],  # Mushaka (Rat)
    [1,   2,  3,  1,  2,  2,  2,  4,  2,  0,  2,  2,  2,  1],  # Gau (Cow)
    [0,   3,  3,  1,  2,  2,  2,  2,  4,  3,  2,  2,  2,  1],  # Mahisha (Buffalo)
    [1,   1,  1,  2,  1,  1,  3,  0,  3,  4,  2,  2,  2,  2],  # Vyaghra (Tiger)
    [3,   2,  2,  2,  0,  3,  2,  2,  2,  2,  4,  2,  2,  1],  # Mriga (Deer)
    [3,   3,  0,  2,  2,  3,  2,  2,  2,  2,  2,  4,  2,  1],  # Vanara (Monkey)
    [2,   2,  3,  0,  2,  2,  2,  2,  2,  2,  2,  2,  4,  1],  # Nakula (Mongoose)
    [1,   0,  1,  2,  2,  1,  1,  1,  1,  2,  1,  1,  1,  4],  # Simha (Lion)
]

YONI_MATRIX: Dict[Tuple[str, str], int] = {
    (YONI_ORDER[i], YONI_ORDER[j]): _YONI_ROWS[i][j]
    for i in range(len(YONI_ORDER))
    for j in range(len(YONI_ORDER))
}

# ─────────────────────────────────────────────────────────────────────────────
# 5. GRAHA MAITRI (Max 5 pts) — Naisargika Maitri (Natural Friendship, BPHS)
# ─────────────────────────────────────────────────────────────────────────────
PLANET_FRIENDSHIP: Dict[str, Dict[str, str]] = {
    "Sun":     {"friends": {"Moon", "Mars", "Jupiter"},      "neutral": {"Mercury"},                  "enemies": {"Venus", "Saturn"}},
    "Moon":    {"friends": {"Sun", "Mercury"},               "neutral": {"Mars", "Jupiter", "Venus", "Saturn"}, "enemies": set()},
    "Mars":    {"friends": {"Sun", "Moon", "Jupiter"},       "neutral": {"Venus", "Saturn"},          "enemies": {"Mercury"}},
    "Mercury": {"friends": {"Sun", "Venus"},                 "neutral": {"Mars", "Jupiter", "Saturn"},  "enemies": {"Moon"}},
    "Jupiter": {"friends": {"Sun", "Moon", "Mars"},          "neutral": {"Saturn"},                   "enemies": {"Mercury", "Venus"}},
    "Venus":   {"friends": {"Mercury", "Saturn"},            "neutral": {"Mars", "Jupiter"},          "enemies": {"Sun", "Moon"}},
    "Saturn":  {"friends": {"Mercury", "Venus"},             "neutral": {"Jupiter"},                  "enemies": {"Sun", "Moon", "Mars"}},
}

# ─────────────────────────────────────────────────────────────────────────────
# 6. GANA KOOTA (Max 6 pts)
# Standard North Indian / Muhurta Chintamani vs B.V. Raman variant
# Key: (groom_gana, bride_gana)
# ─────────────────────────────────────────────────────────────────────────────
GANA_MATRIX_STANDARD: Dict[Tuple[str, str], int] = {
    ("Deva",     "Deva"):     6,
    ("Deva",     "Manushya"): 6,
    ("Deva",     "Rakshasa"): 0,
    ("Manushya", "Deva"):     5,
    ("Manushya", "Manushya"): 6,
    ("Manushya", "Rakshasa"): 0,
    ("Rakshasa", "Deva"):     0,
    ("Rakshasa", "Manushya"): 0,
    ("Rakshasa", "Rakshasa"): 6,
}

GANA_MATRIX_RAMAN_VARIANT: Dict[Tuple[str, str], int] = {
    **GANA_MATRIX_STANDARD,
    ("Deva", "Rakshasa"): 1,
    ("Rakshasa", "Deva"): 1,
}

# ─────────────────────────────────────────────────────────────────────────────
# VEDIC PLANETARY DIGNITIES & ASPECTS (BPHS)
# ─────────────────────────────────────────────────────────────────────────────
EXALTATION_SIGN: Dict[str, str] = {
    "Sun": "Aries", "Moon": "Taurus", "Mars": "Capricorn", "Mercury": "Virgo",
    "Jupiter": "Cancer", "Venus": "Pisces", "Saturn": "Libra",
    "Rahu": "Taurus", "Ketu": "Scorpio",
}

DEBILITATION_SIGN: Dict[str, str] = {
    "Sun": "Libra", "Moon": "Scorpio", "Mars": "Cancer", "Mercury": "Pisces",
    "Jupiter": "Capricorn", "Venus": "Virgo", "Saturn": "Aries",
    "Rahu": "Scorpio", "Ketu": "Taurus",
}

OWN_SIGNS: Dict[str, set] = {
    "Sun": {"Leo"},
    "Moon": {"Cancer"},
    "Mars": {"Aries", "Scorpio"},
    "Mercury": {"Gemini", "Virgo"},
    "Jupiter": {"Sagittarius", "Pisces"},
    "Venus": {"Taurus", "Libra"},
    "Saturn": {"Capricorn", "Aquarius"},
    "Rahu": {"Aquarius"},
    "Ketu": {"Scorpio"},
}

# Special Parashari Graha Drishti (house offsets from planet's occupied house, 1-based; 7 is universal)
PLANET_ASPECT_OFFSETS: Dict[str, List[int]] = {
    "Sun":     [7],
    "Moon":    [7],
    "Mercury": [7],
    "Venus":   [7],
    "Mars":    [4, 7, 8],
    "Jupiter": [5, 7, 9],
    "Saturn":  [3, 7, 10],
    "Rahu":    [5, 7, 9],
    "Ketu":    [5, 7, 9],
}

# ─────────────────────────────────────────────────────────────────────────────
# VIMSHOTTARI DASHA & PANCHANG TABLES
# ─────────────────────────────────────────────────────────────────────────────
VIMSHOTTARI_ORDER = ["Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury"]
VIMSHOTTARI_YEARS = {
    "Ketu": 7, "Venus": 20, "Sun": 6, "Moon": 10, "Mars": 7,
    "Rahu": 18, "Jupiter": 16, "Saturn": 19, "Mercury": 17,
}
VIMSHOTTARI_TOTAL_YEARS = 120.0

TITHI_NAMES = [
    "Pratipada", "Dwitiya", "Tritiya", "Chaturthi", "Panchami",
    "Shashthi", "Saptami", "Ashtami", "Navami", "Dashami",
    "Ekadashi", "Dwadashi", "Trayodashi", "Chaturdashi", "Purnima",
    "Pratipada", "Dwitiya", "Tritiya", "Chaturthi", "Panchami",
    "Shashthi", "Saptami", "Ashtami", "Navami", "Dashami",
    "Ekadashi", "Dwadashi", "Trayodashi", "Chaturdashi", "Amavasya",
]

NITYA_YOGAS = [
    "Vishkambha", "Priti", "Ayushman", "Saubhagya", "Shobhana", "Atiganda",
    "Sukarma", "Dhriti", "Shula", "Ganda", "Vriddhi", "Dhruva",
    "Vyaghata", "Harshana", "Vajra", "Siddhi", "Vyatipata", "Variyan",
    "Parigha", "Shiva", "Siddha", "Sadhya", "Shubha", "Shukla",
    "Brahma", "Indra", "Vaidhriti",
]

# ─────────────────────────────────────────────────────────────────────────────
# DOCUMENTED CONFLICTING ASTROLOGICAL CONVENTIONS
# ─────────────────────────────────────────────────────────────────────────────
CONFLICTING_CONVENTIONS: List[Dict[str, str]] = [
    {
        "topic": "Ayanamsa Variant",
        "standard": "Lahiri (Chitrapaksha, Swiss Ephemeris SIDM_LAHIRI = Indian Govt Rashtriya Panchang)",
        "alternative": "True Chitrapaksha (SIDM_TRUE_CITRA, Spica fixed at 180°00'00\", used by DrikPanchang)",
        "impact": "~1.2 arcminutes difference (~2.5 minutes shift on Moon nakshatra ingress around 14 Nov 1999 23:56-23:58 IST).",
    },
    {
        "topic": "Lunar Nodes (Rahu / Ketu)",
        "standard": "Mean Node (swe.MEAN_NODE, default in many traditional Panchangs and KP)",
        "alternative": "True Node (swe.TRUE_NODE, used by DrikPanchang / JHora default)",
        "impact": "On 14 Nov 1999, Mean Rahu is 13°46' Cancer (Pushya P4, Scorpio D-9) vs True Rahu 12°52' Cancer (Pushya P3, Libra D-9).",
    },
    {
        "topic": "Bhakoot Dosha Cancellation Scoring",
        "standard": "Score remains 0/7 when 2/12, 5/9, or 6/8 occurs; cancellation is noted separately as Dosha Nivriti (B.V. Raman / DrikPanchang).",
        "alternative": "Some North Indian matching software restores the full 7/7 points upon cancellation by Rashi-lord friendship.",
        "impact": "Affects 00:00-03:54 IST on 14 Nov 1999 (Vrischika-Dhanu 2/12): 18.5/36 vs 25.5/36.",
    },
    {
        "topic": "Gana Koota (Rakshasa vs Deva)",
        "standard": "0/6 points for Rakshasa-Deva pairing (strict Muhurta Chintamani / modern software).",
        "alternative": "1/6 points for Rakshasa-Deva (B.V. Raman's Muhurtha & some regional tables).",
        "impact": "Affects 23:57-23:59 IST on 14 Nov 1999 (Jyeshtha Rakshasa vs Shravana Deva): 21.0 vs 22.0.",
    },
    {
        "topic": "Manglik (Kuja) Dosha House Set & Reference Lagna",
        "standard": "Houses {1, 2, 4, 7, 8, 12} from Lagna, Moon (Chandra), and sometimes Venus (Shukra).",
        "alternative": "South Indian schools frequently omit House 2 (keeping {1, 4, 7, 8, 12}); some ignore Venus-Lagna or prioritize Lagna over Moon.",
        "impact": "Person 1 has Mars in H3 from Lagna (Non-Manglik) but H1 from Moon & Venus (cancelled by own-sign Scorpio). Person 2 depends on Lagna for Lagna-Manglik, while H1/H12 from Moon (mitigated by Jupiter's 9th aspect).",
    },
    {
        "topic": "Vimshottari Year Length",
        "standard": "365.25 days/year (Julian) or 365.24219 days/year (Tropical solar year).",
        "alternative": "360 days/year (Savana year, traditional Surya Siddhanta).",
        "impact": "Accumulates ~1.5% timing drift over decades; Dasha sequence and starting balance fraction remain identical.",
    },
    {
        "topic": "Vashya Matrix Cross-Group Nuances",
        "standard": "Keeta (Scorpio) vs Chatushpada (Sagittarius 15°-30° / Capricorn 0°-15°) = 1.0/2.0 (Muhurta Chintamani / DrikPanchang).",
        "alternative": "A minority of older digests score Keeta-Chatushpada as 0.0 or 0.5.",
        "impact": "Shifts total score uniformly by -0.5 or -1.0 across all 24 hours without changing the relative timeline.",
    },
]
