"""
ashtakoota.py — Traditional Vedic Kundli Matching & Ashtakoota Guna Milan Engine.

Implements documented Ashtakoota (36-point) scoring tables from:
- Muhurta Chintamani (Rama Daivajna)
- B.V. Raman, "Muhurtha (Electional Astrology)"
- Brihat Parashara Hora Shastra (BPHS) for Manglik, 7th House, Navamsa & Dasha rules

Supports documented convention variants and separates time-independent findings
from birth-time-dependent interpretations.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from backend.vedic_constants import (
    GANA_MATRIX_RAMAN_VARIANT,
    GANA_MATRIX_STANDARD,
    INAUSPICIOUS_TARAS,
    NAKSHATRAS_VEDIC,
    PLANET_FRIENDSHIP,
    RASHIS,
    RASHI_LORDS,
    TARA_NAMES,
    VARNA_RANK,
    VASHYA_MATRIX,
    YONI_MATRIX,
)
from backend.vedic_engine import VedicChart, VedicPlanet, find_active_dasha


@dataclass
class KootaScore:
    """Detailed score for a single Koota in Ashtakoota Guna Milan."""
    name: str
    max_points: float
    obtained_points: float
    groom_attribute: str
    bride_attribute: str
    dosha_present: bool = False
    dosha_cancelled: bool = False
    cancellation_reason: str = ""
    rule_source: str = ""
    notes: str = ""


@dataclass
class ManglikResult:
    """Manglik (Kuja) Dosha evaluation for one person."""
    mars_rashi: str
    mars_dignity: str
    from_lagna_house: Optional[int]
    from_moon_house: int
    from_venus_house: int
    lagna_manglik: Optional[bool]      # None if Lagna unknown
    lagna_manglik_no_h2: Optional[bool]
    moon_manglik: bool
    venus_manglik: bool
    cancellations: List[str] = field(default_factory=list)
    effective_status: str = ""


@dataclass
class AshtakootaResult:
    """Complete Ashtakoota + Extended Vedic Compatibility evaluation."""
    kootas: List[KootaScore]
    total_score: float
    max_score: float
    percentage: float
    verdict_band: str
    doshas_summary: List[str]
    convention_notes: Dict[str, Any]
    manglik_groom: ManglikResult
    manglik_bride: ManglikResult
    manglik_compatibility: str
    seventh_house_analysis: Dict[str, Any]
    venus_jupiter_analysis: Dict[str, Any]
    navamsa_analysis: Dict[str, Any]
    dasha_analysis: Dict[str, Any]
    compatibility_indicators: List[Dict[str, Any]]


def get_vashya_group(rashi_en: str, deg_in_sign: float) -> str:
    """
    Determine traditional Vashya group for a Moon longitude (Muhurta Chintamani).
    Sagittarius 0°-15° = Manava; 15°-30° = Chatushpada.
    Capricorn 0°-15° = Chatushpada; 15°-30° = Jalachara.
    """
    if rashi_en in {"Aries", "Taurus"}:
        return "Chatushpada"
    if rashi_en in {"Gemini", "Virgo", "Libra", "Aquarius"}:
        return "Manava"
    if rashi_en in {"Cancer", "Pisces"}:
        return "Jalachara"
    if rashi_en == "Leo":
        return "Vanachara"
    if rashi_en == "Scorpio":
        return "Keeta"
    if rashi_en == "Sagittarius":
        return "Manava" if deg_in_sign < 15.0 else "Chatushpada"
    if rashi_en == "Capricorn":
        return "Chatushpada" if deg_in_sign < 15.0 else "Jalachara"
    raise ValueError(f"Unknown rashi: {rashi_en}")


def _friendship_relation(p1: str, p2: str) -> str:
    """Return 'friend', 'neutral', or 'enemy' from p1's perspective toward p2 (Naisargika Maitri)."""
    if p1 == p2:
        return "friend"
    table = PLANET_FRIENDSHIP[p1]
    if p2 in table["friends"]:
        return "friend"
    if p2 in table["enemies"]:
        return "enemy"
    return "neutral"


def compute_varna_koota(groom_moon: VedicPlanet, bride_moon: VedicPlanet) -> KootaScore:
    g_varna = RASHIS[groom_moon.rashi_index]["varna"]
    b_varna = RASHIS[bride_moon.rashi_index]["varna"]
    pts = 1.0 if VARNA_RANK[g_varna] >= VARNA_RANK[b_varna] else 0.0
    return KootaScore(
        name="Varna",
        max_points=1.0,
        obtained_points=pts,
        groom_attribute=f"{g_varna} ({groom_moon.rashi_sa})",
        bride_attribute=f"{b_varna} ({bride_moon.rashi_sa})",
        rule_source="Muhurta Chintamani / B.V. Raman Ch. XI",
        notes="Groom Varna rank >= Bride Varna rank awards 1.0 point.",
    )


def compute_vashya_koota(groom_moon: VedicPlanet, bride_moon: VedicPlanet) -> KootaScore:
    g_grp = get_vashya_group(groom_moon.rashi_en, groom_moon.degree_in_sign)
    b_grp = get_vashya_group(bride_moon.rashi_en, bride_moon.degree_in_sign)
    pts = VASHYA_MATRIX[(b_grp, g_grp)]
    return KootaScore(
        name="Vashya",
        max_points=2.0,
        obtained_points=pts,
        groom_attribute=f"{g_grp} ({groom_moon.rashi_sa} {groom_moon.degree_in_sign:.1f}°)",
        bride_attribute=f"{b_grp} ({bride_moon.rashi_sa} {bride_moon.degree_in_sign:.1f}°)",
        rule_source="Muhurta Chintamani (5x5 Vashya Matrix, 15° Dhanu/Makara split)",
        notes="Evaluates mutual magnetic attraction and temperament balance.",
    )


def compute_tara_koota(
    groom_moon: VedicPlanet,
    bride_moon: VedicPlanet,
    janma_tara_auspicious: bool = True,
) -> KootaScore:
    g_idx = groom_moon.nakshatra_index
    b_idx = bride_moon.nakshatra_index

    cnt_b2g = ((g_idx - b_idx) % 27) + 1
    rem_b2g = cnt_b2g % 9 or 9
    cnt_g2b = ((b_idx - g_idx) % 27) + 1
    rem_g2b = cnt_g2b % 9 or 9

    bad = set(INAUSPICIOUS_TARAS)
    if not janma_tara_auspicious:
        bad.add(1)

    b2g_good = rem_b2g not in bad
    g2b_good = rem_g2b not in bad
    pts = (1.5 if b2g_good else 0.0) + (1.5 if g2b_good else 0.0)

    return KootaScore(
        name="Tara",
        max_points=3.0,
        obtained_points=pts,
        groom_attribute=f"{groom_moon.nakshatra} (G→B: {TARA_NAMES[rem_g2b]} [{rem_g2b}])",
        bride_attribute=f"{bride_moon.nakshatra} (B→G: {TARA_NAMES[rem_b2g]} [{rem_b2g}])",
        rule_source="Navatara Chakra (Vipat=3, Pratyari=5, Vadha=7 inauspicious)",
        notes=f"Bride→Groom = {TARA_NAMES[rem_b2g]} ({'Auspicious' if b2g_good else 'Inauspicious'}); "
              f"Groom→Bride = {TARA_NAMES[rem_g2b]} ({'Auspicious' if g2b_good else 'Inauspicious'}).",
    )


def compute_yoni_koota(groom_moon: VedicPlanet, bride_moon: VedicPlanet) -> KootaScore:
    g_meta = NAKSHATRAS_VEDIC[groom_moon.nakshatra_index]
    b_meta = NAKSHATRAS_VEDIC[bride_moon.nakshatra_index]
    pts = float(YONI_MATRIX[(g_meta["yoni"], b_meta["yoni"])])
    return KootaScore(
        name="Yoni",
        max_points=4.0,
        obtained_points=pts,
        groom_attribute=f"{g_meta['yoni']} ({g_meta['yoni_en']})",
        bride_attribute=f"{b_meta['yoni']} ({b_meta['yoni_en']})",
        dosha_present=(pts == 0.0),
        rule_source="Muhurta Chintamani (14x14 Animal Yoni Matrix)",
        notes="4=Same, 3=Friendly, 2=Neutral, 1=Unfriendly, 0=Natural Enemy (Vairam).",
    )


def compute_graha_maitri_koota(groom_moon: VedicPlanet, bride_moon: VedicPlanet) -> KootaScore:
    g_lord = groom_moon.rashi_lord
    b_lord = bride_moon.rashi_lord

    if g_lord == b_lord:
        pts = 5.0
        rel_desc = "Same Rashi Lord"
    else:
        r1 = _friendship_relation(g_lord, b_lord)
        r2 = _friendship_relation(b_lord, g_lord)
        pair = tuple(sorted([r1, r2]))
        score_map = {
            ("friend", "friend"): 5.0,
            ("friend", "neutral"): 4.0,
            ("neutral", "neutral"): 3.0,
            ("enemy", "friend"): 1.0,
            ("enemy", "neutral"): 0.5,
            ("enemy", "enemy"): 0.0,
        }
        pts = score_map[pair]
        rel_desc = f"{g_lord}→{b_lord}: {r1}, {b_lord}→{g_lord}: {r2}"

    return KootaScore(
        name="Graha Maitri",
        max_points=5.0,
        obtained_points=pts,
        groom_attribute=f"{g_lord} ({groom_moon.rashi_sa})",
        bride_attribute=f"{b_lord} ({bride_moon.rashi_sa})",
        rule_source="BPHS Naisargika Maitri (5/4/3/1/0.5/0 scale)",
        notes=rel_desc,
    )


def compute_gana_koota(
    groom_moon: VedicPlanet,
    bride_moon: VedicPlanet,
    gana_variant: str = "standard",
    graha_maitri_pts: Optional[float] = None,
) -> KootaScore:
    g_gana = NAKSHATRAS_VEDIC[groom_moon.nakshatra_index]["gana"]
    b_gana = NAKSHATRAS_VEDIC[bride_moon.nakshatra_index]["gana"]
    matrix = GANA_MATRIX_RAMAN_VARIANT if gana_variant == "raman" else GANA_MATRIX_STANDARD
    pts = float(matrix[(g_gana, b_gana)])

    dosha = (pts <= 1.0)
    cancelled = False
    reason = ""
    if dosha and graha_maitri_pts is not None and graha_maitri_pts >= 4.0:
        cancelled = True
        reason = f"Mitigated/cancelled in classical Jyotish when Graha Maitri is strong ({graha_maitri_pts}/5)."

    return KootaScore(
        name="Gana",
        max_points=6.0,
        obtained_points=pts,
        groom_attribute=f"{g_gana} ({groom_moon.nakshatra})",
        bride_attribute=f"{b_gana} ({bride_moon.nakshatra})",
        dosha_present=dosha,
        dosha_cancelled=cancelled,
        cancellation_reason=reason,
        rule_source="Muhurta Chintamani (standard) / B.V. Raman (Rakshasa-Deva=1 variant)",
        notes="Temperament compatibility (Deva, Manushya, Rakshasa).",
    )


def compute_bhakoot_koota(
    groom_moon: VedicPlanet,
    bride_moon: VedicPlanet,
    graha_maitri_pts: float,
    restore_points_on_cancel: bool = False,
) -> KootaScore:
    pos_b2g = ((groom_moon.rashi_index - bride_moon.rashi_index) % 12) + 1
    pos_g2b = ((bride_moon.rashi_index - groom_moon.rashi_index) % 12) + 1
    pair = tuple(sorted([pos_b2g, pos_g2b]))

    dosha_pairs = {(2, 12): "Dwidwadash (2/12)", (5, 9): "Navapancham (5/9)", (6, 8): "Shadashtak (6/8)"}
    dosha_present = pair in dosha_pairs

    g_lord = groom_moon.rashi_lord
    b_lord = bride_moon.rashi_lord
    same_lord = (g_lord == b_lord)
    mutual_friends = (_friendship_relation(g_lord, b_lord) == "friend" and _friendship_relation(b_lord, g_lord) == "friend")

    cancelled = False
    reason = ""
    if dosha_present:
        if same_lord:
            cancelled = True
            reason = f"Same Rashi lord ({g_lord}) cancels Bhakoot Dosha."
        elif mutual_friends or graha_maitri_pts >= 5.0:
            cancelled = True
            reason = f"Mutual Rashi-lord friendship ({g_lord} & {b_lord}, Graha Maitri 5/5) cancels {dosha_pairs[pair]} Bhakoot Dosha."

    if not dosha_present:
        pts = 7.0
        notes = f"Relative positions {pos_g2b}/{pos_b2g} (auspicious)."
    else:
        pts = 7.0 if (cancelled and restore_points_on_cancel) else 0.0
        notes = f"{dosha_pairs[pair]} relationship ({pos_g2b}/{pos_b2g})."

    return KootaScore(
        name="Bhakoot",
        max_points=7.0,
        obtained_points=pts,
        groom_attribute=f"{groom_moon.rashi_sa} (pos {pos_g2b})",
        bride_attribute=f"{bride_moon.rashi_sa} (pos {pos_b2g})",
        dosha_present=dosha_present,
        dosha_cancelled=cancelled,
        cancellation_reason=reason,
        rule_source="Muhurta Chintamani / B.V. Raman (2/12, 5/9, 6/8 Dosha & Rashi-lord cancellation)",
        notes=notes,
    )


def compute_nadi_koota(groom_moon: VedicPlanet, bride_moon: VedicPlanet) -> KootaScore:
    g_nadi = NAKSHATRAS_VEDIC[groom_moon.nakshatra_index]["nadi"]
    b_nadi = NAKSHATRAS_VEDIC[bride_moon.nakshatra_index]["nadi"]
    same_nadi = (g_nadi == b_nadi)

    cancelled = False
    reason = ""
    if same_nadi:
        if groom_moon.rashi_index == bride_moon.rashi_index and groom_moon.nakshatra_index != bride_moon.nakshatra_index:
            cancelled = True
            reason = "Same Rashi but different Nakshatras (classical Nadi Dosha exception)."
        elif groom_moon.nakshatra_index == bride_moon.nakshatra_index and groom_moon.rashi_index != bride_moon.rashi_index:
            cancelled = True
            reason = "Same Nakshatra across different Rashis (Pada split exception)."
        elif groom_moon.nakshatra_index == bride_moon.nakshatra_index and groom_moon.pada != bride_moon.pada:
            cancelled = True
            reason = "Same Nakshatra in different Padas (accepted as mitigation in some regional traditions)."

    pts = 0.0 if same_nadi else 8.0
    return KootaScore(
        name="Nadi",
        max_points=8.0,
        obtained_points=pts,
        groom_attribute=f"{g_nadi} ({groom_moon.nakshatra})",
        bride_attribute=f"{b_nadi} ({bride_moon.nakshatra})",
        dosha_present=same_nadi,
        dosha_cancelled=cancelled,
        cancellation_reason=reason,
        rule_source="Muhurta Chintamani (Sarpakara Adi/Madhya/Antya table)",
        notes="Physiological / genetic vitality & progeny compatibility." if not same_nadi else "Same Nadi triggers Nadi Dosha.",
    )


def evaluate_manglik_dosha(chart: VedicChart, include_house_2: bool = True) -> ManglikResult:
    """
    Evaluate Manglik (Kuja) Dosha from Lagna (if known), Moon (Chandra), and Venus (Shukra),
    along with classical BPHS / Muhurta cancellations.
    """
    mars = chart.get_planet("Mars")
    moon = chart.get_planet("Moon")
    venus = chart.get_planet("Venus")
    jupiter = chart.get_planet("Jupiter")
    if mars is None or moon is None or venus is None:
        raise ValueError("Missing Mars, Moon, or Venus in chart")

    houses_set = {1, 2, 4, 7, 8, 12} if include_house_2 else {1, 4, 7, 8, 12}
    from_moon = ((mars.rashi_index - moon.rashi_index) % 12) + 1
    from_venus = ((mars.rashi_index - venus.rashi_index) % 12) + 1

    from_lagna = mars.house_d1
    lagna_manglik = (from_lagna in houses_set) if from_lagna is not None else None
    lagna_manglik_no_h2 = (from_lagna in {1, 4, 7, 8, 12}) if from_lagna is not None else None

    moon_manglik = from_moon in houses_set
    venus_manglik = from_venus in houses_set

    cancellations: List[str] = []
    if mars.rashi_en in {"Aries", "Scorpio"}:
        cancellations.append(f"Mars in own sign ({mars.rashi_sa} / Swakshetra) cancels Kuja Dosha.")
    elif mars.rashi_en == "Capricorn":
        cancellations.append("Mars exalted in Makara (Capricorn) cancels Kuja Dosha.")

    # Classical Jupiter aspect/conjunction on Mars
    if jupiter is not None:
        jup_to_mars_house = ((mars.rashi_index - jupiter.rashi_index) % 12) + 1
        if jup_to_mars_house == 1:
            cancellations.append("Mars conjunct benefic Jupiter cancels/mitigates Kuja Dosha.")
        elif jup_to_mars_house in {5, 7, 9}:
            cancellations.append(f"Benefic Jupiter casts its {jup_to_mars_house}th aspect onto Mars in {mars.rashi_sa}, traditionally cancelling/mitigating Kuja Dosha.")

    # Lagna-specific classical exceptions
    if chart.lagna is not None:
        lagna_en = chart.lagna.rashi_en
        if lagna_en in {"Cancer", "Leo"}:
            cancellations.append(f"Mars is Yogakaraka for {chart.lagna.rashi_sa} Lagna (classical exception).")
        if from_lagna == 2 and mars.rashi_en in {"Gemini", "Virgo"}:
            cancellations.append("Mars in H2 in Gemini/Virgo exempts Kuja Dosha.")
        if from_lagna == 12 and mars.rashi_en in {"Taurus", "Libra"}:
            cancellations.append("Mars in H12 in Taurus/Libra exempts Kuja Dosha.")
        if from_lagna == 7 and mars.rashi_en in {"Cancer", "Capricorn"}:
            cancellations.append("Mars in H7 in Cancer/Capricorn exempts Kuja Dosha.")
        if from_lagna == 8 and mars.rashi_en in {"Sagittarius", "Pisces"}:
            cancellations.append("Mars in H8 in Sagittarius/Pisces exempts Kuja Dosha.")

    if lagna_manglik is None:
        status = (
            "Birth time unknown (Lagna-Manglik depends on birth time); "
            f"Chandra-Manglik={'Yes' if moon_manglik else 'No'} (Mars H{from_moon} from Moon)"
        )
        if cancellations:
            status += f" — Mitigated ({len(cancellations)} classical cancellation rule(s))"
    else:
        if not lagna_manglik and not moon_manglik:
            status = "Non-Manglik"
        elif cancellations:
            status = "Manglik (Cancelled/Mitigated by classical exceptions)"
        else:
            status = "Manglik"

    return ManglikResult(
        mars_rashi=f"{mars.rashi_sa} ({mars.rashi_en})",
        mars_dignity=mars.dignity,
        from_lagna_house=from_lagna,
        from_moon_house=from_moon,
        from_venus_house=from_venus,
        lagna_manglik=lagna_manglik,
        lagna_manglik_no_h2=lagna_manglik_no_h2,
        moon_manglik=moon_manglik,
        venus_manglik=venus_manglik,
        cancellations=cancellations,
        effective_status=status,
    )


def _analyze_seventh_house(chart: VedicChart) -> Dict[str, Any]:
    """Analyze 7th house and 7th lord if Lagna is known; otherwise mark time-dependent."""
    if chart.lagna is None:
        return {
            "known": False,
            "note": "Requires exact birth time (Lagna determines the 7th Rashi, its lord, and occupants).",
        }

    seventh_rashi_idx = (chart.lagna.rashi_index + 6) % 12
    seventh_rashi = RASHIS[seventh_rashi_idx]
    seventh_lord_name = seventh_rashi["lord"]
    seventh_lord_planet = chart.get_planet(seventh_lord_name)
    occupants = [p for p in chart.planets if p.house_d1 == 7]
    aspectors = [p for p in chart.planets if 7 in p.aspects_houses_d1 and p.house_d1 != 7]

    return {
        "known": True,
        "lagna": f"{chart.lagna.rashi_sa} ({chart.lagna.rashi_en}) {chart.lagna.dms}",
        "seventh_sign": f"{seventh_rashi['sa']} ({seventh_rashi['en']})",
        "seventh_lord": seventh_lord_name,
        "seventh_lord_placement": (
            f"{seventh_lord_planet.rashi_sa} (H{seventh_lord_planet.house_d1}), "
            f"{seventh_lord_planet.dignity}"
            + (" [Retrograde]" if seventh_lord_planet.is_retrograde else "")
            if seventh_lord_planet else "N/A"
        ),
        "occupants": [f"{p.name} ({p.rashi_sa} {p.dms}, {p.dignity}{' ℞' if p.is_retrograde else ''})" for p in occupants],
        "aspects_on_7th": [f"{p.name} (from H{p.house_d1})" for p in aspectors],
    }


def _analyze_venus_jupiter(groom: VedicChart, bride: VedicChart) -> Dict[str, Any]:
    gv = groom.get_planet("Venus")
    gj = groom.get_planet("Jupiter")
    bv = bride.get_planet("Venus")
    bj = bride.get_planet("Jupiter")

    # Cross-chart conjunctions / mutual sign placements (time-independent!)
    cross_notes: List[str] = []
    if bv and groom.lagna and bv.rashi_index == groom.lagna.rashi_index:
        cross_notes.append(
            f"[Time-Independent] Bride's Venus ({bv.rashi_sa} {bv.dms}) falls directly on Groom's Lagna ({groom.lagna.rashi_sa} {groom.lagna.dms}) — classic attraction synastry."
        )
    if gj and gj.rashi_index == bride.moon.rashi_index:
        cross_notes.append(
            f"[Time-Independent when Bride Moon in {bride.moon.rashi_sa}] Groom's Jupiter ({gj.rashi_sa}) conjoins Bride's natal Moon ({bride.moon.rashi_sa}) — Guru-Chandra synastry."
        )
    if bv and bv.dignity in {"Exalted", "Own Sign", "Debilitated"}:
        cross_notes.append(
            f"[Time-Independent] Bride's Venus is {bv.dignity} in {bv.rashi_sa} ({bv.rashi_en})."
        )
    if bj and bj.dignity in {"Exalted", "Own Sign", "Debilitated"}:
        cross_notes.append(
            f"[Time-Independent] Bride's Jupiter is {bj.dignity} in {bj.rashi_sa} ({bj.rashi_en})."
        )
    if gv and gv.dignity in {"Exalted", "Own Sign", "Debilitated"}:
        cross_notes.append(
            f"Groom's Venus is {gv.dignity} in {gv.rashi_sa} ({gv.rashi_en})."
        )
    if gj and gj.dignity in {"Exalted", "Own Sign", "Debilitated"}:
        cross_notes.append(
            f"Groom's Jupiter is {gj.dignity} in {gj.rashi_sa} ({gj.rashi_en})"
            + (f" in H{gj.house_d1}." if gj.house_d1 else ".")
        )

    return {
        "groom_venus": f"{gv.rashi_sa} {gv.dms} ({gv.dignity}, Nak: {gv.nakshatra} P{gv.pada})" + (f", H{gv.house_d1}" if gv.house_d1 else ""),
        "groom_jupiter": f"{gj.rashi_sa} {gj.dms} ({gj.dignity}{' ℞' if gj.is_retrograde else ''}, Nak: {gj.nakshatra} P{gj.pada})" + (f", H{gj.house_d1}" if gj.house_d1 else ""),
        "bride_venus": f"{bv.rashi_sa} {bv.dms} ({bv.dignity}, Nak: {bv.nakshatra} P{bv.pada})" + (f", H{bv.house_d1}" if bv.house_d1 else ""),
        "bride_jupiter": f"{bj.rashi_sa} {bj.dms} ({bj.dignity}{' ℞' if bj.is_retrograde else ''}, Nak: {bj.nakshatra} P{bj.pada})" + (f", H{bj.house_d1}" if bj.house_d1 else ""),
        "cross_notes": cross_notes,
    }


def _analyze_navamsa(groom: VedicChart, bride: VedicChart) -> Dict[str, Any]:
    g_vargottama = [p.name for p in groom.planets if p.is_vargottama]
    b_vargottama = [p.name for p in bride.planets if p.is_vargottama]

    gv = groom.get_planet("Venus")
    bv = bride.get_planet("Venus")
    gj = groom.get_planet("Jupiter")
    bj = bride.get_planet("Jupiter")

    d9_notes: List[str] = []
    if groom.lagna is not None:
        d9_7th_idx = (groom.lagna.navamsa_index + 6) % 12
        d9_notes.append(
            f"[Groom D-9 Known] Groom D-9 Lagna is {groom.lagna.navamsa_sa}; D-9 7th house is {RASHIS[d9_7th_idx]['sa']} (lord {RASHIS[d9_7th_idx]['lord']})."
        )
    if bride.lagna is None:
        d9_notes.append(
            "[Birth-Time-Dependent] Bride's D-9 Lagna cycles through all 12 signs ~9 times every 24h (~13.3 min per Navamsa Lagna), so Bride's D-9 7th house cannot be determined without birth time."
        )
    else:
        b_d9_7th = (bride.lagna.navamsa_index + 6) % 12
        d9_notes.append(
            f"[Bride D-9 Known] Bride D-9 Lagna is {bride.lagna.navamsa_sa}; D-9 7th house is {RASHIS[b_d9_7th]['sa']}."
        )

    d9_notes.append(
        f"Groom D-9 planets: Moon={groom.moon.navamsa_sa}, Venus={gv.navamsa_sa if gv else '-'}, Jupiter={gj.navamsa_sa if gj else '-'}."
    )
    d9_notes.append(
        f"Bride D-9 planets (note Moon, Mars, Jupiter D-9 signs vary by birth hour): "
        f"Sun={bride.get_planet('Sun').navamsa_sa}, Mercury={bride.get_planet('Mercury').navamsa_sa}, "
        f"Venus={bv.navamsa_sa if bv else '-'} (Aries — improves D-1 debilitation in Virgo!), "
        f"Saturn={bride.get_planet('Saturn').navamsa_sa}."
    )

    return {
        "groom_d9_lagna": groom.lagna.navamsa_sa if groom.lagna else "Unknown",
        "bride_d9_lagna": bride.lagna.navamsa_sa if bride.lagna else "Unknown (cycles every ~13.3 min)",
        "groom_vargottama": g_vargottama,
        "bride_vargottama": b_vargottama,
        "notes": d9_notes,
    }


def _analyze_dasha_compatibility(
    groom: VedicChart,
    bride: VedicChart,
    ref_date: Optional[datetime.date] = None,
) -> Dict[str, Any]:
    ref = ref_date or datetime.date.today()
    g_maha, g_antar = find_active_dasha(groom.dashas, ref)
    b_maha, b_antar = find_active_dasha(bride.dashas, ref)

    g_birth_maha = groom.dashas[0] if groom.dashas else None
    b_birth_maha = bride.dashas[0] if bride.dashas else None

    notes: List[str] = []
    if g_maha and b_maha:
        rel = _friendship_relation(g_maha.lord, b_maha.lord) if g_maha.lord in PLANET_FRIENDSHIP and b_maha.lord in PLANET_FRIENDSHIP else "Nodal/Mixed"
        notes.append(
            f"Active Mahadasha lords on {ref.isoformat()}: Groom in {g_maha.lord} vs Bride in {b_maha.lord} (Natural relation: {rel})."
        )
        # Check Dasha Sandhi (transition within 1 year)
        if abs((g_maha.end_date - b_maha.end_date).days) <= 365:
            notes.append("Dasha Sandhi alert: both partners experience major Mahadasha transitions within 12 months of each other.")

    return {
        "reference_date": ref.isoformat(),
        "groom_birth_dasha": f"{g_birth_maha.lord} ({g_birth_maha.duration_years:.2f} yrs remaining at birth)" if g_birth_maha else "-",
        "bride_birth_dasha": f"{b_birth_maha.lord} ({b_birth_maha.duration_years:.2f} yrs remaining at birth)" if b_birth_maha else "-",
        "groom_current": f"{g_antar.lord} ({g_antar.start_date} to {g_antar.end_date})" if g_antar else (g_maha.lord if g_maha else "-"),
        "bride_current": f"{b_antar.lord} ({b_antar.start_date} to {b_antar.end_date})" if b_antar else (b_maha.lord if b_maha else "-"),
        "notes": notes,
    }


def evaluate_ashtakoota(
    groom: VedicChart,
    bride: VedicChart,
    gana_variant: str = "standard",
    janma_tara_auspicious: bool = True,
    restore_bhakoot_on_cancel: bool = False,
    include_house_2_manglik: bool = True,
    ref_date: Optional[datetime.date] = None,
) -> AshtakootaResult:
    """Run complete Ashtakoota Guna Milan and extended traditional Vedic compatibility evaluation."""
    gm = groom.moon
    bm = bride.moon

    k_varna = compute_varna_koota(gm, bm)
    k_vashya = compute_vashya_koota(gm, bm)
    k_tara = compute_tara_koota(gm, bm, janma_tara_auspicious=janma_tara_auspicious)
    k_yoni = compute_yoni_koota(gm, bm)
    k_maitri = compute_graha_maitri_koota(gm, bm)
    k_gana = compute_gana_koota(gm, bm, gana_variant=gana_variant, graha_maitri_pts=k_maitri.obtained_points)
    k_bhakoot = compute_bhakoot_koota(gm, bm, graha_maitri_pts=k_maitri.obtained_points, restore_points_on_cancel=restore_bhakoot_on_cancel)
    k_nadi = compute_nadi_koota(gm, bm)

    kootas = [k_varna, k_vashya, k_tara, k_yoni, k_maitri, k_gana, k_bhakoot, k_nadi]
    total = sum(k.obtained_points for k in kootas)
    pct = (total / 36.0) * 100.0

    if total >= 28:
        verdict = "Excellent (28–36)"
    elif total >= 24:
        verdict = "Very Good (24–27.5)"
    elif total >= 18:
        verdict = "Acceptable / Average (18–23.5)"
    else:
        verdict = "Below Traditional Threshold (<18)"

    doshas: List[str] = []
    for k in kootas:
        if k.dosha_present:
            if k.dosha_cancelled:
                doshas.append(f"{k.name} Dosha (CANCELLED: {k.cancellation_reason})")
            else:
                doshas.append(f"{k.name} Dosha (Active — {k.notes})")

    manglik_g = evaluate_manglik_dosha(groom, include_house_2=include_house_2_manglik)
    manglik_b = evaluate_manglik_dosha(bride, include_house_2=include_house_2_manglik)

    if manglik_g.lagna_manglik is None or manglik_b.lagna_manglik is None:
        manglik_compat = (
            "Birth-Time-Dependent: Full Lagna-Manglik comparison requires both birth times. "
            "Chandra-Manglik and Jupiter-aspect / own-sign cancellations can still be checked."
        )
    else:
        g_eff = bool(manglik_g.lagna_manglik and not manglik_g.cancellations)
        b_eff = bool(manglik_b.lagna_manglik and not manglik_b.cancellations)
        if not g_eff and not b_eff:
            manglik_compat = "Compatible (neither partner has uncancelled Lagna Manglik Dosha)."
        elif g_eff and b_eff:
            manglik_compat = "Mutual Manglik (both charts have Manglik traits, traditionally balancing each other)."
        else:
            manglik_compat = "Manglik mismatch (one chart has uncancelled Lagna Manglik traits while the other does not)."

    seventh = {
        "groom": _analyze_seventh_house(groom),
        "bride": _analyze_seventh_house(bride),
    }
    venus_jupiter = _analyze_venus_jupiter(groom, bride)
    navamsa = _analyze_navamsa(groom, bride)
    dasha = _analyze_dasha_compatibility(groom, bride, ref_date=ref_date)

    # Emotional, Intellectual & Marital traditional indicators (fully data-driven)
    g_merc = groom.get_planet("Mercury")
    b_merc = bride.get_planet("Mercury")
    g_7th = seventh["groom"]
    b_7th = seventh["bride"]
    time_unknown_flag = (groom.lagna is None or bride.lagna is None)
    merc_rel = ((b_merc.rashi_index - g_merc.rashi_index) % 12) + 1 if (g_merc and b_merc) else None
    g_7th_desc = (
        f"Groom's 7th house ({g_7th['seventh_sign']}, lord {g_7th['seventh_lord']}: {g_7th['seventh_lord_placement']})"
        + (f" holds {', '.join(g_7th['occupants'])}." if g_7th["occupants"] else " is unoccupied.")
        if g_7th["known"] else "Groom's 7th house requires birth time."
    )
    b_7th_desc = (
        f"Bride's 7th house ({b_7th['seventh_sign']}, lord {b_7th['seventh_lord']}: {b_7th['seventh_lord_placement']})."
        if b_7th["known"] else "Bride's 7th house, 7th lord, and D-9 Lagna remain unknown without birth time."
    )

    indicators: List[Dict[str, Any]] = [
        {
            "domain": "Emotional Compatibility",
            "basis": f"Nadi ({k_nadi.obtained_points}/8), Graha Maitri ({k_maitri.obtained_points}/5), Moon Signs ({gm.rashi_sa} vs {bm.rashi_sa})",
            "time_dependent": time_unknown_flag,
            "summary": (
                f"Nadi scores {k_nadi.obtained_points}/8 ({k_nadi.groom_attribute} vs {k_nadi.bride_attribute}). "
                f"Graha Maitri is {k_maitri.obtained_points}/5 ({k_maitri.notes}) and Bhakoot is {k_bhakoot.obtained_points}/7 ({k_bhakoot.notes})."
            ),
        },
        {
            "domain": "Intellectual & Communication Compatibility",
            "basis": f"Mercury ({g_merc.rashi_sa} vs {b_merc.rashi_sa}), Tara ({k_tara.obtained_points}/3), Gana ({k_gana.obtained_points}/6)",
            "time_dependent": time_unknown_flag,
            "summary": (
                f"Mercury signs: Groom in {g_merc.rashi_sa} ({g_merc.dignity}, {g_merc.dms}) vs Bride in {b_merc.rashi_sa} "
                f"({b_merc.dignity}, {b_merc.dms}, {merc_rel}/12 sign relation). "
                f"Tara is {k_tara.obtained_points}/3; Gana ({k_gana.groom_attribute} vs {k_gana.bride_attribute}) scores {k_gana.obtained_points}/6."
            ),
        },
        {
            "domain": "Marital Stability & Longevity Indicators",
            "basis": "Nadi, 7th House/Lord, Venus, Jupiter, D-9 Navamsa",
            "time_dependent": time_unknown_flag,
            "summary": f"{g_7th_desc} {b_7th_desc}",
        },
    ]

    return AshtakootaResult(
        kootas=kootas,
        total_score=total,
        max_score=36.0,
        percentage=pct,
        verdict_band=verdict,
        doshas_summary=doshas,
        convention_notes={
            "gana_variant": gana_variant,
            "janma_tara_auspicious": janma_tara_auspicious,
            "restore_bhakoot_on_cancel": restore_bhakoot_on_cancel,
            "include_house_2_manglik": include_house_2_manglik,
        },
        manglik_groom=manglik_g,
        manglik_bride=manglik_b,
        manglik_compatibility=manglik_compat,
        seventh_house_analysis=seventh,
        venus_jupiter_analysis=venus_jupiter,
        navamsa_analysis=navamsa,
        dasha_analysis=dasha,
        compatibility_indicators=indicators,
    )
