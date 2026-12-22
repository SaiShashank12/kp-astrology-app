"""
test_vedic_engine.py — Automated validation suite for Sidereal Vedic Engine & Ashtakoota Matching.
"""

import datetime
import pytest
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
    evaluate_ashtakoota,
    evaluate_manglik_dosha,
    get_vashya_group,
)
from backend.unknown_time_analysis import run_24h_unknown_time_analysis
from backend.vedic_constants import (
    NAKSHATRAS_VEDIC,
    NAKSHATRA_SPAN_DEG,
    PADA_SPAN_DEG,
    YONI_MATRIX,
    YONI_ORDER,
)
from backend.vedic_engine import (
    build_vedic_planet,
    calculate_vedic_chart,
    find_exact_crossing,
    local_to_utc_and_jd,
    resolve_location,
)


def test_historical_timezone_conversion():
    loc_nagpur = resolve_location("Nagpur, Maharashtra, India", datetime.date(1997, 10, 7), datetime.time(5, 21))
    assert loc_nagpur.tz_name == "Asia/Kolkata"
    assert loc_nagpur.utc_offset_hours == 5.5
    assert not loc_nagpur.dst_active

    loc_blr = resolve_location("Bangalore, Karnataka, India", datetime.date(1999, 11, 14))
    assert loc_blr.tz_name == "Asia/Kolkata"
    assert loc_blr.utc_offset_hours == 5.5

    # DST-aware check (New York winter vs summer)
    ny_winter = resolve_location("NY", datetime.date(2020, 1, 15), datetime.time(12, 0), 40.7128, -74.0060, "America/New_York")
    ny_summer = resolve_location("NY", datetime.date(2020, 7, 15), datetime.time(12, 0), 40.7128, -74.0060, "America/New_York")
    assert ny_winter.utc_offset_hours == -5.0
    assert ny_summer.utc_offset_hours == -4.0

    # Julian Day check: 2000-01-01 12:00 UTC == JD 2451545.0
    utc_dt, jd = local_to_utc_and_jd(datetime.date(2000, 1, 1), datetime.time(12, 0), "UTC")
    assert utc_dt.hour == 12
    assert abs(jd - 2451545.0) < 1e-9


def test_nakshatra_pada_navamsa_boundaries():
    # 0.0° -> Ashwini P1, Aries D1, Aries D9
    p0 = build_vedic_planet("Moon", 0.0, 12.0, 0, 0)
    assert (p0.nakshatra, p0.pada, p0.rashi_en, p0.navamsa_en) == ("Ashwini", 1, "Aries", "Aries")

    # 13.3333° (just below vs just above) -> Ashwini P4 vs Bharani P1
    p_before = build_vedic_planet("Moon", NAKSHATRA_SPAN_DEG - 1e-5, 12.0, 0, 0)
    p_after = build_vedic_planet("Moon", NAKSHATRA_SPAN_DEG + 1e-5, 12.0, 0, 0)
    assert (p_before.nakshatra, p_before.pada) == ("Ashwini", 4)
    assert (p_after.nakshatra, p_after.pada) == ("Bharani", 1)

    # 270.0° -> Uttara Ashadha P2, Capricorn D1, Capricorn D9
    p270 = build_vedic_planet("Moon", 270.0 + 1e-5, 12.0, 0, 0)
    assert (p270.nakshatra, p270.pada, p270.rashi_en, p270.navamsa_en) == ("Uttara Ashadha", 2, "Capricorn", "Capricorn")

    # 280.0° -> Shravana P1, Capricorn D1, Aries D9
    p280 = build_vedic_planet("Moon", 280.0 + 1e-5, 12.0, 0, 0)
    assert (p280.nakshatra, p280.pada, p280.rashi_en, p280.navamsa_en) == ("Shravana", 1, "Capricorn", "Aries")

    # Verify Sarpakara Nadi cycle balance: 9 Adi, 9 Madhya, 9 Antya
    counts = {"Adi": 0, "Madhya": 0, "Antya": 0}
    for n in NAKSHATRAS_VEDIC:
        counts[n["nadi"]] += 1
    assert counts == {"Adi": 9, "Madhya": 9, "Antya": 9}
    assert NAKSHATRAS_VEDIC[17]["name"] == "Jyeshtha" and NAKSHATRAS_VEDIC[17]["nadi"] == "Adi"
    assert NAKSHATRAS_VEDIC[20]["name"] == "Uttara Ashadha" and NAKSHATRAS_VEDIC[20]["nadi"] == "Antya"
    assert NAKSHATRAS_VEDIC[21]["name"] == "Shravana" and NAKSHATRAS_VEDIC[21]["nadi"] == "Antya"


def test_person1_chart_and_panchang_cross_validation():
    chart1 = calculate_vedic_chart(
        label="Person 1 (Male)",
        birth_date=datetime.date(1997, 10, 7),
        birth_time=datetime.time(5, 21),
        place_name="Nagpur, Maharashtra, India",
    )
    assert chart1.moon.rashi_sa == "Vrischika"
    assert chart1.moon.nakshatra == "Jyeshtha"
    assert chart1.moon.pada == 1
    assert chart1.lagna is not None and chart1.lagna.rashi_sa == "Kanya"
    assert chart1.panchang is not None
    assert chart1.panchang.tithi_name == "Shukla Panchami"

    # Cross-validate Tithi Panchami end (~06:28 IST) and Jyeshtha end (~01:11 IST Oct 8)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    tz = chart1.location.tz_name
    from zoneinfo import ZoneInfo
    z = ZoneInfo(tz)

    def _tithi_elong(jd):
        s, _ = swe.calc_ut(jd, swe.SUN, swe.FLG_SWIEPH | swe.FLG_SIDEREAL)
        m, _ = swe.calc_ut(jd, swe.MOON, swe.FLG_SWIEPH | swe.FLG_SIDEREAL)
        return (m[0] - s[0]) % 360.0

    tithi_end = find_exact_crossing(
        datetime.datetime(1997, 10, 7, 5, 21, tzinfo=z),
        datetime.datetime(1997, 10, 7, 8, 0, tzinfo=z),
        _tithi_elong, 60.0,
    )
    assert (tithi_end.hour, tithi_end.minute) == (6, 28)

    jyeshtha_end = find_exact_crossing(
        datetime.datetime(1997, 10, 7, 23, 0, tzinfo=z),
        datetime.datetime(1997, 10, 8, 3, 0, tzinfo=z),
        lambda jd: swe.calc_ut(jd, swe.MOON, swe.FLG_SWIEPH | swe.FLG_SIDEREAL)[0][0] % 360.0,
        240.0,
    )
    assert (jyeshtha_end.day, jyeshtha_end.hour, jyeshtha_end.minute) == (8, 1, 11)


def test_ashtakoota_scoring_tables():
    # Symmetry and diagonal of 14x14 Yoni matrix
    for y1 in YONI_ORDER:
        assert YONI_MATRIX[(y1, y1)] == 4
        for y2 in YONI_ORDER:
            assert YONI_MATRIX[(y1, y2)] == YONI_MATRIX[(y2, y1)]

    # Vashya 15 deg split
    assert get_vashya_group("Sagittarius", 10.0) == "Manava"
    assert get_vashya_group("Sagittarius", 20.0) == "Chatushpada"
    assert get_vashya_group("Capricorn", 10.0) == "Chatushpada"
    assert get_vashya_group("Capricorn", 20.0) == "Jalachara"

    # Identical Nakshatra/Moon -> Varna 1, Vashya 2, Tara 3, Yoni 4, Maitri 5, Gana 6, Bhakoot 7, Nadi 0 (Nadi Dosha) = 28
    m_same = build_vedic_planet("Moon", 229.38, 12.0, 0, 0)
    assert compute_varna_koota(m_same, m_same).obtained_points == 1.0
    assert compute_vashya_koota(m_same, m_same).obtained_points == 2.0
    assert compute_tara_koota(m_same, m_same).obtained_points == 3.0
    assert compute_yoni_koota(m_same, m_same).obtained_points == 4.0
    assert compute_graha_maitri_koota(m_same, m_same).obtained_points == 5.0
    assert compute_gana_koota(m_same, m_same).obtained_points == 6.0
    assert compute_bhakoot_koota(m_same, m_same, 5.0).obtained_points == 7.0
    assert compute_nadi_koota(m_same, m_same).obtained_points == 0.0

    # Specific case: Jyeshtha (Scorpio) vs Uttara Ashadha (Sagittarius 28.5° vs Capricorn 5°)
    m_groom = build_vedic_planet("Moon", 229.38, 12.0, 0, 0)       # Scorpio / Jyeshtha P1
    m_bride_sag = build_vedic_planet("Moon", 268.5, 12.0, 0, 0)    # Sagittarius / Uttara Ashadha P1
    m_bride_cap = build_vedic_planet("Moon", 275.0, 12.0, 0, 0)    # Capricorn / Uttara Ashadha P3
    m_bride_shr = build_vedic_planet("Moon", 280.01, 12.0, 0, 0)   # Capricorn / Shravana P1

    # Sagittarius regime -> 18.5 (with Bhakoot 2/12 cancelled by Mars-Jupiter friendship!)
    gm_sag = compute_graha_maitri_koota(m_groom, m_bride_sag)
    bh_sag = compute_bhakoot_koota(m_groom, m_bride_sag, gm_sag.obtained_points, restore_points_on_cancel=False)
    assert gm_sag.obtained_points == 5.0
    assert bh_sag.obtained_points == 0.0 and bh_sag.dosha_present and bh_sag.dosha_cancelled
    assert compute_bhakoot_koota(m_groom, m_bride_sag, gm_sag.obtained_points, restore_points_on_cancel=True).obtained_points == 7.0

    # Capricorn Uttara Ashadha regime -> Graha Maitri 0.5, Bhakoot 7, Nadi 8
    assert compute_graha_maitri_koota(m_groom, m_bride_cap).obtained_points == 0.5
    assert compute_bhakoot_koota(m_groom, m_bride_cap, 0.5).obtained_points == 7.0
    assert compute_nadi_koota(m_groom, m_bride_cap).obtained_points == 8.0

    # Shravana (Deva) vs Jyeshtha (Rakshasa): standard=0, raman=1
    assert compute_gana_koota(m_groom, m_bride_shr, "standard").obtained_points == 0.0
    assert compute_gana_koota(m_groom, m_bride_shr, "raman").obtained_points == 1.0


def test_24h_unknown_time_analysis_bounds_and_transitions():
    chart1 = calculate_vedic_chart(
        label="Person 1 (Male)",
        birth_date=datetime.date(1997, 10, 7),
        birth_time=datetime.time(5, 21),
        place_name="Nagpur, Maharashtra, India",
    )
    res = run_24h_unknown_time_analysis(
        known_chart=chart1,
        unknown_label="Person 2 (Female)",
        unknown_role="Bride",
        unknown_date=datetime.date(1999, 11, 14),
        unknown_place="Bangalore, Karnataka, India",
    )
    assert len(res.timeline_rows) == 1440
    assert len(res.possible_lagnas) == 12
    assert len(res.possible_d9_lagnas) == 12
    assert [r.split(" ")[0] for r in res.possible_rashis] == ["Dhanu", "Makara"]
    assert res.possible_nakshatras == ["Uttara Ashadha", "Shravana"]
    assert res.min_score == 18.5
    assert res.max_score == 21.0
    assert res.max_score_restore_bhakoot == 25.5
    assert res.max_score_raman_gana == 22.0

    # Verify Manglik cancellation on Person 1 (own sign Scorpio) and Person 2 (Jupiter 9th aspect)
    m1 = evaluate_manglik_dosha(chart1)
    assert m1.lagna_manglik is False
    assert m1.moon_manglik is True
    assert any("own sign" in c for c in m1.cancellations)

    sample_p2 = calculate_vedic_chart(
        label="Sample P2",
        birth_date=datetime.date(1999, 11, 14),
        birth_time=datetime.time(6, 0),
        place_name="Bangalore, Karnataka, India",
    )
    m2 = evaluate_manglik_dosha(sample_p2)
    assert any("9th aspect" in c for c in m2.cancellations)


def test_dasha_bhakoot_nadi_cancellations_and_reports():
    from backend.vedic_engine import compute_vimshottari_dashas
    from backend.report_builder import build_html_report, build_json_report, build_text_report

    # Midpoint of Jyeshtha (Mercury 17y) -> 50% remaining = 8.5 years
    mid_jyeshtha = 17 * NAKSHATRA_SPAN_DEG + NAKSHATRA_SPAN_DEG / 2.0
    dashas = compute_vimshottari_dashas(mid_jyeshtha, datetime.date(1997, 10, 7))
    mahas = [d for d in dashas if d.level == 1]
    assert len(mahas) == 9
    assert mahas[0].lord == "Mercury"
    assert abs(mahas[0].duration_years - 8.5) < 1e-6
    assert abs(sum(d.duration_years for d in mahas) - (120.0 - 8.5)) < 1e-6

    # Bhakoot 6/8 Dosha (Aries vs Scorpio -> Mars-Mars same lord -> cancelled!)
    m_aries = build_vedic_planet("Moon", 10.0, 12.0, 0, 0)
    m_scorpio = build_vedic_planet("Moon", 220.0, 12.0, 0, 0)
    bh_68 = compute_bhakoot_koota(m_aries, m_scorpio, 5.0)
    assert bh_68.dosha_present and bh_68.dosha_cancelled

    # Nadi Dosha cancelled: Same Rashi (Taurus), different Nakshatras (Rohini=Antya vs Krittika=Antya)
    m_krittika_tau = build_vedic_planet("Moon", 35.0, 12.0, 0, 0)  # Taurus, Krittika (Antya)
    m_rohini_tau = build_vedic_planet("Moon", 45.0, 12.0, 0, 0)    # Taurus, Rohini (Antya)
    nadi_same_rashi = compute_nadi_koota(m_krittika_tau, m_rohini_tau)
    assert nadi_same_rashi.dosha_present and nadi_same_rashi.dosha_cancelled

    # Report generation smoke check
    c1 = calculate_vedic_chart("Groom", datetime.date(1997, 10, 7), datetime.time(5, 21), "Nagpur, Maharashtra, India")
    sweep = run_24h_unknown_time_analysis(c1, "Bride", "Bride", datetime.date(1999, 11, 14), "Bangalore, Karnataka, India")
    c2_sample = calculate_vedic_chart("Sample", datetime.date(1999, 11, 14), datetime.time(6, 0), "Bangalore, Karnataka, India", include_lagna=False)
    res = evaluate_ashtakoota(c1, c2_sample)
    assert "18.5 to 21.0" in build_text_report(c1, c2_sample, res, sweep)
    assert "\"min_score\": 18.5" or "18.5" in build_json_report(c1, c2_sample, res, sweep)
    assert "<html>" in build_html_report(c1, c2_sample, res, sweep)


def test_streamlit_app_smoke():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app_path = Path(__file__).resolve().parent.parent / "kundli_app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    assert not at.exception

