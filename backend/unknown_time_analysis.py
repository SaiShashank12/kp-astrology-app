"""
unknown_time_analysis.py — Full 24-hour (1-minute interval) sensitivity engine.

Evaluates an unknown birth time across 00:00..23:59 (1,440 minutes) and numerically
refines every astronomical boundary (Rashi, Nakshatra, Pada, Navamsa, Lagna) to
sub-second precision using Swiss Ephemeris. Never assumes noon as the birth time.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import swisseph as swe

from backend.ashtakoota import (
    compute_bhakoot_koota,
    compute_gana_koota,
    compute_graha_maitri_koota,
    compute_nadi_koota,
    compute_tara_koota,
    compute_varna_koota,
    compute_vashya_koota,
    compute_yoni_koota,
    evaluate_manglik_dosha,
)
from backend.vedic_constants import (
    NAKSHATRAS_VEDIC,
    NAKSHATRA_SPAN_DEG,
    NAVAMSA_SPAN_DEG,
    PADA_SPAN_DEG,
    RASHIS,
)
from backend.vedic_engine import (
    SWE_PLANET_IDS,
    VedicChart,
    build_vedic_planet,
    calculate_vedic_chart,
    find_exact_crossing,
    local_to_utc_and_jd,
    resolve_location,
)


@dataclass
class BoundaryTransition:
    """Exact numerically refined astronomical transition within the 24h window."""
    body: str
    transition_type: str       # Rashi, Nakshatra, Pada/D-9, Lagna
    timestamp_local: str
    from_state: str
    to_state: str
    boundary_deg: float


@dataclass
class RegimeSummary:
    """Contiguous Moon-Rashi / Nakshatra compatibility regime within the 24h window."""
    start_time: str
    end_time: str
    duration_minutes: int
    pct_of_day: float
    moon_rashi: str
    moon_nakshatra: str
    padas_covered: str
    total_score: float
    total_score_restore_bhakoot: float
    total_score_raman_gana: float
    koota_breakdown: Dict[str, float]
    doshas: List[str]
    moon_manglik_house: int


@dataclass
class UnknownTimeAnalysisResult:
    """Complete 24-hour sweep output for an unknown-time person."""
    known_person_role: str               # "Groom" or "Bride"
    unknown_person_role: str             # "Bride" or "Groom"
    unknown_date: datetime.date
    location_label: str
    tz_name: str
    utc_offset_hours: float
    ayanamsa_mode: str
    node_mode: str
    timeline_rows: List[Dict[str, Any]]
    transitions: List[BoundaryTransition]
    lagna_windows: List[Dict[str, str]]
    regimes: List[RegimeSummary]
    possible_rashis: List[str]
    possible_nakshatras: List[str]
    possible_lagnas: List[str]
    possible_d9_lagnas: List[str]
    min_score: float
    max_score: float
    min_score_restore_bhakoot: float
    max_score_restore_bhakoot: float
    min_score_raman_gana: float
    max_score_raman_gana: float
    time_independent_findings: List[str]
    time_dependent_findings: List[str]
    stationary_planet_summary: List[Dict[str, Any]]


def _swe_planet_lon(jd: float, pid: int) -> float:
    res, _ = swe.calc_ut(jd, pid, swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED)
    return res[0] % 360.0


def _swe_lagna_lon(jd: float, lat: float, lon: float) -> float:
    _, ascmc = swe.houses_ex(jd, lat, lon, b"W", swe.FLG_SIDEREAL)
    return ascmc[0] % 360.0


def run_24h_unknown_time_analysis(
    known_chart: VedicChart,
    unknown_label: str,
    unknown_role: str,                 # "Bride" or "Groom"
    unknown_date: datetime.date,
    unknown_place: str,
    unknown_lat: Optional[float] = None,
    unknown_lon: Optional[float] = None,
    unknown_tz: Optional[str] = None,
    ayanamsa_mode: str = "lahiri",
    node_mode: str = "mean",
    include_house_2_manglik: bool = True,
) -> UnknownTimeAnalysisResult:
    """
    Sweep all 1,440 minutes (00:00..23:59) for the person whose birth time is unknown,
    refine every boundary numerically, and compute compatibility bounds.
    """
    loc = resolve_location(
        place_name=unknown_place,
        birth_date=unknown_date,
        birth_time=datetime.time(0, 0, 0),
        latitude=unknown_lat,
        longitude=unknown_lon,
        tz_name=unknown_tz,
    )
    tz = ZoneInfo(loc.tz_name)
    swe_sid_mode = swe.SIDM_TRUE_CITRA if ayanamsa_mode == "true_citra" else swe.SIDM_LAHIRI
    swe.set_sid_mode(swe_sid_mode)
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
    node_id = swe.TRUE_NODE if node_mode == "true" else swe.MEAN_NODE

    # Compute Sun, Mars, Mercury, Jupiter, Venus, Saturn, Rahu at 00:00 and 23:59 for planet transition scan
    start_local = datetime.datetime.combine(unknown_date, datetime.time(0, 0, 0), tzinfo=tz)
    timeline_rows: List[Dict[str, Any]] = []
    transitions: List[BoundaryTransition] = []

    prev_moon = None
    prev_lagna_idx = None
    prev_local_dt = None
    lagna_windows: List[Dict[str, str]] = []
    cur_lagna_start_str = "00:00:00"

    # Pre-scan 1,440 one-minute intervals
    for minute in range(1440):
        cur_local = start_local + datetime.timedelta(minutes=minute)
        _, jd = local_to_utc_and_jd(cur_local.date(), cur_local.time(), loc.tz_name)

        _, ascmc = swe.houses_ex(jd, loc.latitude, loc.longitude, b"W", swe.FLG_SIDEREAL)
        lagna_lon = ascmc[0] % 360.0
        lagna_rashi_idx = int(lagna_lon // 30.0) % 12
        lagna_d9_idx = int(lagna_lon // NAVAMSA_SPAN_DEG) % 12

        moon_res, _ = swe.calc_ut(jd, swe.MOON, flags)
        mars_res, _ = swe.calc_ut(jd, swe.MARS, flags)
        jup_res, _ = swe.calc_ut(jd, swe.JUPITER, flags)

        moon_p = build_vedic_planet("Moon", moon_res[0], moon_res[3], lagna_rashi_idx, lagna_d9_idx)
        mars_p = build_vedic_planet("Mars", mars_res[0], mars_res[3], lagna_rashi_idx, lagna_d9_idx)

        if unknown_role == "Bride":
            gm, bm = known_chart.moon, moon_p
        else:
            gm, bm = moon_p, known_chart.moon

        k_va = compute_varna_koota(gm, bm)
        k_vs = compute_vashya_koota(gm, bm)
        k_ta = compute_tara_koota(gm, bm)
        k_yo = compute_yoni_koota(gm, bm)
        k_gm = compute_graha_maitri_koota(gm, bm)
        k_ga = compute_gana_koota(gm, bm, gana_variant="standard", graha_maitri_pts=k_gm.obtained_points)
        k_ga_raman = compute_gana_koota(gm, bm, gana_variant="raman", graha_maitri_pts=k_gm.obtained_points)
        k_bh = compute_bhakoot_koota(gm, bm, graha_maitri_pts=k_gm.obtained_points, restore_points_on_cancel=False)
        k_bh_rest = compute_bhakoot_koota(gm, bm, graha_maitri_pts=k_gm.obtained_points, restore_points_on_cancel=True)
        k_na = compute_nadi_koota(gm, bm)

        total_std = sum(k.obtained_points for k in [k_va, k_vs, k_ta, k_yo, k_gm, k_ga, k_bh, k_na])
        total_rest = total_std - k_bh.obtained_points + k_bh_rest.obtained_points
        total_raman = total_std - k_ga.obtained_points + k_ga_raman.obtained_points

        houses_manglik = {1, 2, 4, 7, 8, 12} if include_house_2_manglik else {1, 4, 7, 8, 12}
        lagna_manglik = mars_p.house_d1 in houses_manglik
        from_moon_mars = ((mars_p.rashi_index - moon_p.rashi_index) % 12) + 1
        moon_manglik = from_moon_mars in houses_manglik

        # Detect exact Moon transitions
        if prev_moon is not None and prev_local_dt is not None:
            if moon_p.rashi_index != prev_moon.rashi_index:
                target_deg = (moon_p.rashi_index * 30.0) % 360.0
                exact_dt = find_exact_crossing(
                    prev_local_dt, cur_local,
                    lambda j: _swe_planet_lon(j, swe.MOON), target_deg,
                )
                transitions.append(BoundaryTransition(
                    body="Moon",
                    transition_type="Rashi",
                    timestamp_local=exact_dt.strftime("%H:%M:%S %Z"),
                    from_state=f"{prev_moon.rashi_sa} ({prev_moon.rashi_en})",
                    to_state=f"{moon_p.rashi_sa} ({moon_p.rashi_en})",
                    boundary_deg=target_deg,
                ))
            if moon_p.nakshatra_index != prev_moon.nakshatra_index:
                target_deg = (moon_p.nakshatra_index * NAKSHATRA_SPAN_DEG) % 360.0
                exact_dt = find_exact_crossing(
                    prev_local_dt, cur_local,
                    lambda j: _swe_planet_lon(j, swe.MOON), target_deg,
                )
                transitions.append(BoundaryTransition(
                    body="Moon",
                    transition_type="Nakshatra",
                    timestamp_local=exact_dt.strftime("%H:%M:%S %Z"),
                    from_state=prev_moon.nakshatra,
                    to_state=moon_p.nakshatra,
                    boundary_deg=target_deg,
                ))
            if moon_p.pada != prev_moon.pada or moon_p.nakshatra_index != prev_moon.nakshatra_index:
                global_pada_idx = moon_p.nakshatra_index * 4 + (moon_p.pada - 1)
                target_deg = (global_pada_idx * PADA_SPAN_DEG) % 360.0
                exact_dt = find_exact_crossing(
                    prev_local_dt, cur_local,
                    lambda j: _swe_planet_lon(j, swe.MOON), target_deg,
                )
                transitions.append(BoundaryTransition(
                    body="Moon",
                    transition_type="Pada / Navamsa",
                    timestamp_local=exact_dt.strftime("%H:%M:%S %Z"),
                    from_state=f"{prev_moon.nakshatra} P{prev_moon.pada} (D9 {prev_moon.navamsa_sa})",
                    to_state=f"{moon_p.nakshatra} P{moon_p.pada} (D9 {moon_p.navamsa_sa})",
                    boundary_deg=target_deg,
                ))

        # Detect exact Lagna transitions
        if prev_lagna_idx is not None and lagna_rashi_idx != prev_lagna_idx and prev_local_dt is not None:
            target_deg = (lagna_rashi_idx * 30.0) % 360.0
            exact_dt = find_exact_crossing(
                prev_local_dt, cur_local,
                lambda j: _swe_lagna_lon(j, loc.latitude, loc.longitude), target_deg,
            )
            exact_str = exact_dt.strftime("%H:%M:%S")
            lagna_windows.append({
                "lagna_sa": RASHIS[prev_lagna_idx]["sa"],
                "lagna_en": RASHIS[prev_lagna_idx]["en"],
                "start_time": cur_lagna_start_str,
                "end_time": exact_str,
            })
            cur_lagna_start_str = exact_str
            transitions.append(BoundaryTransition(
                body="Lagna",
                transition_type="Lagna Rashi",
                timestamp_local=exact_dt.strftime("%H:%M:%S %Z"),
                from_state=f"{RASHIS[prev_lagna_idx]['sa']} ({RASHIS[prev_lagna_idx]['en']})",
                to_state=f"{RASHIS[lagna_rashi_idx]['sa']} ({RASHIS[lagna_rashi_idx]['en']})",
                boundary_deg=target_deg,
            ))

        timeline_rows.append({
            "minute": minute,
            "time_str": cur_local.strftime("%H:%M"),
            "moon_lon": moon_p.longitude,
            "moon_rashi": moon_p.rashi_sa,
            "moon_rashi_en": moon_p.rashi_en,
            "moon_nakshatra": moon_p.nakshatra,
            "moon_pada": moon_p.pada,
            "moon_d9": moon_p.navamsa_sa,
            "lagna_lon": lagna_lon,
            "lagna_rashi": RASHIS[lagna_rashi_idx]["sa"],
            "lagna_rashi_en": RASHIS[lagna_rashi_idx]["en"],
            "lagna_d9": RASHIS[lagna_d9_idx]["sa"],
            "mars_house_d1": mars_p.house_d1,
            "mars_from_moon": from_moon_mars,
            "lagna_manglik": lagna_manglik,
            "moon_manglik": moon_manglik,
            "total_score": total_std,
            "total_score_restore_bhakoot": total_rest,
            "total_score_raman_gana": total_raman,
            "Varna": k_va.obtained_points,
            "Vashya": k_vs.obtained_points,
            "Tara": k_ta.obtained_points,
            "Yoni": k_yo.obtained_points,
            "Graha Maitri": k_gm.obtained_points,
            "Gana": k_ga.obtained_points,
            "Bhakoot": k_bh.obtained_points,
            "Nadi": k_na.obtained_points,
            "bhakoot_cancelled": k_bh.dosha_cancelled,
            "gana_cancelled": k_ga.dosha_cancelled,
            "jup_lon": jup_res[0] % 360.0,
            "mars_lon": mars_res[0] % 360.0,
        })

        prev_moon = moon_p
        prev_lagna_idx = lagna_rashi_idx
        prev_local_dt = cur_local

    # Close final Lagna window
    if prev_lagna_idx is not None:
        lagna_windows.append({
            "lagna_sa": RASHIS[prev_lagna_idx]["sa"],
            "lagna_en": RASHIS[prev_lagna_idx]["en"],
            "start_time": cur_lagna_start_str,
            "end_time": "23:59:59",
        })

    # Detect non-Moon planetary transitions (Sun, Mars, Mercury, Jupiter, Venus, Saturn, Rahu) at 1-min resolution
    stationary_planet_summary: List[Dict[str, Any]] = []
    start_dt = start_local
    end_dt = start_local + datetime.timedelta(minutes=1439)
    _, jd_start = local_to_utc_and_jd(start_dt.date(), start_dt.time(), loc.tz_name)
    _, jd_end = local_to_utc_and_jd(end_dt.date(), end_dt.time(), loc.tz_name)

    scan_planets = {**SWE_PLANET_IDS, "Rahu": node_id}
    for pname, pid in scan_planets.items():
        if pname == "Moon":
            continue
        r0, _ = swe.calc_ut(jd_start, pid, flags)
        r1, _ = swe.calc_ut(jd_end, pid, flags)
        p0 = build_vedic_planet(pname, r0[0], r0[3], None, None)
        p1 = build_vedic_planet(pname, r1[0], r1[3], None, None)

        changed_fields: List[str] = []
        if p0.rashi_index != p1.rashi_index:
            changed_fields.append(f"Rashi ({p0.rashi_sa} → {p1.rashi_sa})")
            target_deg = (max(p0.rashi_index, p1.rashi_index) * 30.0) % 360.0 if abs(p1.rashi_index - p0.rashi_index) == 1 else (p1.rashi_index * 30.0) % 360.0
            exact_dt = find_exact_crossing(start_dt, end_dt, lambda j, i=pid: _swe_planet_lon(j, i), target_deg)
            transitions.append(BoundaryTransition(
                body=pname, transition_type="Rashi",
                timestamp_local=exact_dt.strftime("%H:%M:%S %Z"),
                from_state=p0.rashi_sa, to_state=p1.rashi_sa, boundary_deg=target_deg,
            ))
        if p0.nakshatra_index != p1.nakshatra_index:
            changed_fields.append(f"Nakshatra ({p0.nakshatra} → {p1.nakshatra})")
            boundary_idx = p1.nakshatra_index if p1.speed >= 0 else p0.nakshatra_index
            target_deg = (boundary_idx * NAKSHATRA_SPAN_DEG) % 360.0
            exact_dt = find_exact_crossing(start_dt, end_dt, lambda j, i=pid: _swe_planet_lon(j, i), target_deg)
            transitions.append(BoundaryTransition(
                body=pname, transition_type="Nakshatra",
                timestamp_local=exact_dt.strftime("%H:%M:%S %Z"),
                from_state=p0.nakshatra, to_state=p1.nakshatra, boundary_deg=target_deg,
            ))
        if p0.pada != p1.pada or p0.navamsa_index != p1.navamsa_index:
            changed_fields.append(f"Pada/D-9 ({p0.nakshatra} P{p0.pada} [{p0.navamsa_sa}] → {p1.nakshatra} P{p1.pada} [{p1.navamsa_sa}])")
            # Forward motion enters p1's pada boundary; retrograde crosses p0's lower pada boundary
            g_pada = (p1.nakshatra_index * 4 + (p1.pada - 1)) if p0.speed >= 0 else (p0.nakshatra_index * 4 + (p0.pada - 1))
            target_deg = (g_pada * PADA_SPAN_DEG) % 360.0
            exact_dt = find_exact_crossing(start_dt, end_dt, lambda j, i=pid: _swe_planet_lon(j, i), target_deg)
            transitions.append(BoundaryTransition(
                body=pname, transition_type="Pada / Navamsa",
                timestamp_local=exact_dt.strftime("%H:%M:%S %Z"),
                from_state=f"{p0.nakshatra} P{p0.pada} (D9 {p0.navamsa_sa})",
                to_state=f"{p1.nakshatra} P{p1.pada} (D9 {p1.navamsa_sa})",
                boundary_deg=target_deg,
            ))

        stationary_planet_summary.append({
            "planet": pname,
            "start_lon": f"{p0.rashi_sa} {p0.dms}",
            "end_lon": f"{p1.rashi_sa} {p1.dms}",
            "retrograde": p0.is_retrograde,
            "dignity": p0.dignity,
            "rashi_constant": (p0.rashi_index == p1.rashi_index),
            "nakshatra_constant": (p0.nakshatra_index == p1.nakshatra_index),
            "navamsa_constant": (p0.navamsa_index == p1.navamsa_index),
            "changes_24h": "; ".join(changed_fields) if changed_fields else "Invariant all 24h",
        })

    # Group contiguous Moon Rashi + Nakshatra regimes
    regimes: List[RegimeSummary] = []
    if timeline_rows:
        grp_start = 0
        for idx in range(1, len(timeline_rows) + 1):
            changed = (
                idx == len(timeline_rows)
                or timeline_rows[idx]["moon_rashi"] != timeline_rows[grp_start]["moon_rashi"]
                or timeline_rows[idx]["moon_nakshatra"] != timeline_rows[grp_start]["moon_nakshatra"]
            )
            if changed:
                sl = timeline_rows[grp_start:idx]
                first = sl[0]
                last = sl[-1]
                padas = sorted({str(r["moon_pada"]) for r in sl})
                dosha_list: List[str] = []
                if first["Bhakoot"] == 0.0:
                    dosha_list.append("Bhakoot Dosha (Cancelled)" if first["bhakoot_cancelled"] else "Bhakoot Dosha (Active)")
                if first["Gana"] <= 1.0:
                    dosha_list.append("Gana Dosha (Mitigated)" if first["gana_cancelled"] else "Gana Dosha (Active)")
                if first["Nadi"] == 0.0:
                    dosha_list.append("Nadi Dosha")
                regimes.append(RegimeSummary(
                    start_time=first["time_str"],
                    end_time=last["time_str"],
                    duration_minutes=len(sl),
                    pct_of_day=(len(sl) / 1440.0) * 100.0,
                    moon_rashi=f"{first['moon_rashi']} ({first['moon_rashi_en']})",
                    moon_nakshatra=first["moon_nakshatra"],
                    padas_covered=", ".join(f"P{p}" for p in padas),
                    total_score=first["total_score"],
                    total_score_restore_bhakoot=first["total_score_restore_bhakoot"],
                    total_score_raman_gana=first["total_score_raman_gana"],
                    koota_breakdown={
                        k: first[k]
                        for k in ["Varna", "Vashya", "Tara", "Yoni", "Graha Maitri", "Gana", "Bhakoot", "Nadi"]
                    },
                    doshas=dosha_list,
                    moon_manglik_house=first["mars_from_moon"],
                ))
                grp_start = idx

    possible_rashis = list(dict.fromkeys(r["moon_rashi"] + f" ({r['moon_rashi_en']})" for r in timeline_rows))
    possible_nakshatras = list(dict.fromkeys(r["moon_nakshatra"] for r in timeline_rows))
    possible_lagnas = list(dict.fromkeys(r["lagna_rashi"] + f" ({r['lagna_rashi_en']})" for r in timeline_rows))
    possible_d9_lagnas = list(dict.fromkeys(r["lagna_d9"] for r in timeline_rows))

    scores_std = [r["total_score"] for r in timeline_rows]
    scores_rest = [r["total_score_restore_bhakoot"] for r in timeline_rows]
    scores_raman = [r["total_score_raman_gana"] for r in timeline_rows]

    # Identify which Kootas are invariant across all 1,440 minutes
    time_indep: List[str] = []
    time_dep: List[str] = []

    for kname in ["Varna", "Vashya", "Tara", "Yoni", "Graha Maitri", "Gana", "Bhakoot", "Nadi"]:
        vals = sorted({r[kname] for r in timeline_rows})
        if len(vals) == 1:
            time_indep.append(f"{kname} Koota is constant all 24h at {vals[0]} pts.")
        else:
            time_dep.append(f"{kname} Koota varies across the 24h window: possible values {vals}.")

    # Planet Rashi invariance
    inv_planets = [s["planet"] for s in stationary_planet_summary if s["rashi_constant"]]
    if inv_planets:
        time_indep.append(
            f"All non-Moon D-1 Rashis remain invariant all 24h: {', '.join(inv_planets)}."
        )
    dep_planets = [f"{s['planet']} ({s['changes_24h']})" for s in stationary_planet_summary if not s["navamsa_constant"]]
    if dep_planets:
        time_dep.append(f"Planetary Pada / D-9 transitions within 24h: {'; '.join(dep_planets)}.")

    # Manglik windows & actual classical cancellations for this date
    sample_no_lagna = calculate_vedic_chart(
        label=unknown_label,
        birth_date=unknown_date,
        birth_time=datetime.time(0, 0),
        place_name=unknown_place,
        latitude=loc.latitude,
        longitude=loc.longitude,
        tz_name=loc.tz_name,
        ayanamsa_mode=ayanamsa_mode,
        node_mode=node_mode,
        include_lagna=False,
    )
    sample_mg = evaluate_manglik_dosha(sample_no_lagna, include_house_2=include_house_2_manglik)
    cancel_note = (
        " Time-independent cancellations active: " + "; ".join(sample_mg.cancellations)
        if sample_mg.cancellations
        else " No time-independent planetary cancellations (own/exalted Mars or Jupiter aspect/conjunction) apply on this date; Lagna-specific exceptions remain birth-time-dependent."
    )
    lagna_manglik_mins = sum(1 for r in timeline_rows if r["lagna_manglik"])
    time_dep.append(
        f"Lagna cycles through all 12 signs; Lagna-Manglik condition occurs in {lagna_manglik_mins}/1440 min "
        f"({lagna_manglik_mins/1440*100:.1f}% of day).{cancel_note}"
    )
    time_dep.append(
        "7th house, 7th lord, house placements of Venus/Jupiter, D-9 Lagna (~13.3 min per sign), and exact Vimshottari Dasha balance all require the true birth time."
    )

    known_role = "Groom" if unknown_role == "Bride" else "Bride"
    transitions.sort(key=lambda t: t.timestamp_local)

    return UnknownTimeAnalysisResult(
        known_person_role=known_role,
        unknown_person_role=unknown_role,
        unknown_date=unknown_date,
        location_label=loc.place_name,
        tz_name=loc.tz_name,
        utc_offset_hours=loc.utc_offset_hours,
        ayanamsa_mode=ayanamsa_mode,
        node_mode=node_mode,
        timeline_rows=timeline_rows,
        transitions=transitions,
        lagna_windows=lagna_windows,
        regimes=regimes,
        possible_rashis=possible_rashis,
        possible_nakshatras=possible_nakshatras,
        possible_lagnas=possible_lagnas,
        possible_d9_lagnas=possible_d9_lagnas,
        min_score=min(scores_std),
        max_score=max(scores_std),
        min_score_restore_bhakoot=min(scores_rest),
        max_score_restore_bhakoot=max(scores_rest),
        min_score_raman_gana=min(scores_raman),
        max_score_raman_gana=max(scores_raman),
        time_independent_findings=time_indep,
        time_dependent_findings=time_dep,
        stationary_planet_summary=stationary_planet_summary,
    )
