"""
report_builder.py — Structured downloadable compatibility report generator (HTML, TXT, JSON).

Clearly separates:
1. Astronomical & Chronological facts (Swiss Ephemeris Lahiri)
2. Time-independent vs Birth-time-dependent findings
3. Traditional Vedic compatibility rules & documented conflicting conventions
4. Epistemic disclaimer distinguishing astronomy from traditional Jyotish interpretation
"""

from __future__ import annotations

import html
import json
from typing import Any, Dict, Optional

from backend.ashtakoota import AshtakootaResult
from backend.unknown_time_analysis import UnknownTimeAnalysisResult
from backend.vedic_constants import CONFLICTING_CONVENTIONS
from backend.vedic_engine import VedicChart


DISCLAIMER_TEXT = (
    "EPISTEMIC & SCIENTIFIC BOUNDARY: Planetary longitudes, Sidereal Lahiri Ayanamsa, "
    "Panchang boundaries, and timezone conversions are computed deterministically via "
    "Swiss Ephemeris and standard astronomical models. Traditional Vedic astrology "
    "(Ashtakoota Guna Milan, Doshas, Navamsa, Dasha, and marital compatibility rules) "
    "represents classical cultural/scriptural conventions and is NOT a scientifically "
    "validated predictor of marriage outcomes."
)


def build_json_report(
    groom_chart: VedicChart,
    bride_chart: Optional[VedicChart],
    ashtakoota_sample: Optional[AshtakootaResult],
    unknown_analysis: Optional[UnknownTimeAnalysisResult],
) -> str:
    payload: Dict[str, Any] = {
        "disclaimer": DISCLAIMER_TEXT,
        "groom": {
            "label": groom_chart.label,
            "birth_date": groom_chart.birth_date.isoformat(),
            "birth_time": groom_chart.birth_time.strftime("%H:%M:%S") if groom_chart.birth_time else "Unknown",
            "location": {
                "place": groom_chart.location.place_name,
                "latitude": groom_chart.location.latitude,
                "longitude": groom_chart.location.longitude,
                "tz_name": groom_chart.location.tz_name,
                "utc_offset_hours": groom_chart.location.utc_offset_hours,
                "source": groom_chart.location.source,
            },
            "ayanamsa_deg": round(groom_chart.ayanamsa_deg, 6),
            "lagna": f"{groom_chart.lagna.rashi_sa} {groom_chart.lagna.dms}" if groom_chart.lagna else "Unknown",
            "moon": f"{groom_chart.moon.rashi_sa} {groom_chart.moon.dms} ({groom_chart.moon.nakshatra} P{groom_chart.moon.pada})",
            "planets": [
                {
                    "name": p.name,
                    "longitude_deg": round(p.longitude, 5),
                    "rashi": p.rashi_sa,
                    "dms": p.dms,
                    "nakshatra": p.nakshatra,
                    "pada": p.pada,
                    "house_d1": p.house_d1,
                    "navamsa": p.navamsa_sa,
                    "dignity": p.dignity,
                    "retrograde": p.is_retrograde,
                }
                for p in groom_chart.planets
            ],
        },
        "conflicting_conventions": CONFLICTING_CONVENTIONS,
    }

    if unknown_analysis is not None:
        payload["unknown_birth_time_analysis"] = {
            "unknown_role": unknown_analysis.unknown_person_role,
            "date": unknown_analysis.unknown_date.isoformat(),
            "location": unknown_analysis.location_label,
            "possible_rashis": unknown_analysis.possible_rashis,
            "possible_nakshatras": unknown_analysis.possible_nakshatras,
            "score_range_standard": [unknown_analysis.min_score, unknown_analysis.max_score],
            "score_range_restore_bhakoot": [unknown_analysis.min_score_restore_bhakoot, unknown_analysis.max_score_restore_bhakoot],
            "score_range_raman_gana": [unknown_analysis.min_score_raman_gana, unknown_analysis.max_score_raman_gana],
            "regimes": [
                {
                    "start": r.start_time,
                    "end": r.end_time,
                    "duration_minutes": r.duration_minutes,
                    "pct_of_day": round(r.pct_of_day, 2),
                    "moon_rashi": r.moon_rashi,
                    "moon_nakshatra": r.moon_nakshatra,
                    "padas": r.padas_covered,
                    "total_score": r.total_score,
                    "koota_breakdown": r.koota_breakdown,
                    "doshas": r.doshas,
                }
                for r in unknown_analysis.regimes
            ],
            "transitions": [
                {
                    "body": t.body,
                    "type": t.transition_type,
                    "timestamp": t.timestamp_local,
                    "from": t.from_state,
                    "to": t.to_state,
                    "boundary_deg": round(t.boundary_deg, 4),
                }
                for t in unknown_analysis.transitions
            ],
            "time_independent_findings": unknown_analysis.time_independent_findings,
            "time_dependent_findings": unknown_analysis.time_dependent_findings,
        }
    elif bride_chart is not None and ashtakoota_sample is not None:
        payload["bride"] = {
            "label": bride_chart.label,
            "birth_date": bride_chart.birth_date.isoformat(),
            "birth_time": bride_chart.birth_time.strftime("%H:%M:%S") if bride_chart.birth_time else "Unknown",
            "lagna": f"{bride_chart.lagna.rashi_sa} {bride_chart.lagna.dms}" if bride_chart.lagna else "Unknown",
            "moon": f"{bride_chart.moon.rashi_sa} {bride_chart.moon.dms} ({bride_chart.moon.nakshatra} P{bride_chart.moon.pada})",
        }
        payload["ashtakoota"] = {
            "total_score": ashtakoota_sample.total_score,
            "max_score": ashtakoota_sample.max_score,
            "verdict_band": ashtakoota_sample.verdict_band,
            "kootas": [
                {
                    "name": k.name,
                    "obtained": k.obtained_points,
                    "max": k.max_points,
                    "dosha_present": k.dosha_present,
                    "dosha_cancelled": k.dosha_cancelled,
                    "notes": k.notes,
                }
                for k in ashtakoota_sample.kootas
            ],
        }

    return json.dumps(payload, indent=2)


def build_text_report(
    groom_chart: VedicChart,
    bride_chart: Optional[VedicChart],
    ashtakoota_result: Optional[AshtakootaResult],
    unknown_analysis: Optional[UnknownTimeAnalysisResult],
) -> str:
    lines = [
        "========================================================================",
        "VEDIC KUNDLI MATCHING & ASTRONOMICAL COMPATIBILITY REPORT",
        "========================================================================",
        DISCLAIMER_TEXT,
        "",
        f"GROOM ({groom_chart.label}): {groom_chart.birth_date} {groom_chart.birth_time} {groom_chart.location.tz_name}",
        f"  Coordinates: {groom_chart.location.latitude:.4f} N, {groom_chart.location.longitude:.4f} E (UTC+{groom_chart.location.utc_offset_hours:.2f}h)",
        f"  Ayanamsa ({groom_chart.ayanamsa_mode}): {groom_chart.ayanamsa_deg:.6f}° | Engine: {groom_chart.ephemeris_engine}",
        f"  Lagna: {groom_chart.lagna.rashi_sa} {groom_chart.lagna.dms} (D-9: {groom_chart.lagna.navamsa_sa})" if groom_chart.lagna else "  Lagna: Unknown",
        f"  Moon : {groom_chart.moon.rashi_sa} {groom_chart.moon.dms} | {groom_chart.moon.nakshatra} P{groom_chart.moon.pada} (D-9: {groom_chart.moon.navamsa_sa})",
        "",
    ]

    if unknown_analysis is not None:
        lines.extend([
            f"UNKNOWN BIRTH TIME 24-HOUR SWEEP ({unknown_analysis.unknown_person_role}: {unknown_analysis.unknown_date}, {unknown_analysis.location_label})",
            f"  Standard Guna Milan Range: {unknown_analysis.min_score:.1f} to {unknown_analysis.max_score:.1f} / 36",
            f"  If Bhakoot Cancellation Restores 7 pts: {unknown_analysis.min_score_restore_bhakoot:.1f} to {unknown_analysis.max_score_restore_bhakoot:.1f} / 36",
            f"  If B.V. Raman Rakshasa-Deva=1 Gana Variant: {unknown_analysis.min_score_raman_gana:.1f} to {unknown_analysis.max_score_raman_gana:.1f} / 36",
            f"  Possible Moon Rashis: {', '.join(unknown_analysis.possible_rashis)}",
            f"  Possible Nakshatras : {', '.join(unknown_analysis.possible_nakshatras)}",
            "",
            "REGIMES ACROSS 24 HOURS:",
        ])
        for r in unknown_analysis.regimes:
            lines.append(
                f"  - {r.start_time}–{r.end_time} ({r.duration_minutes}m, {r.pct_of_day:.1f}%): "
                f"{r.moon_rashi} | {r.moon_nakshatra} ({r.padas_covered}) -> {r.total_score:.1f}/36 | "
                f"Doshas: {', '.join(r.doshas) if r.doshas else 'None'}"
            )
        lines.append("")
        lines.append("TIME-INDEPENDENT FINDINGS:")
        for item in unknown_analysis.time_independent_findings:
            lines.append(f"  * {item}")
        lines.append("")
        lines.append("BIRTH-TIME-DEPENDENT FINDINGS:")
        for item in unknown_analysis.time_dependent_findings:
            lines.append(f"  * {item}")
    elif bride_chart is not None and ashtakoota_result is not None:
        lines.extend([
            f"BRIDE ({bride_chart.label}): {bride_chart.birth_date} {bride_chart.birth_time} {bride_chart.location.tz_name}",
            f"  Lagna: {bride_chart.lagna.rashi_sa} {bride_chart.lagna.dms}" if bride_chart.lagna else "  Lagna: Unknown",
            f"  Moon : {bride_chart.moon.rashi_sa} {bride_chart.moon.dms} | {bride_chart.moon.nakshatra} P{bride_chart.moon.pada}",
            f"  Ashtakoota Score: {ashtakoota_result.total_score:.1f} / 36 ({ashtakoota_result.verdict_band})",
            "",
        ])
        for k in ashtakoota_result.kootas:
            lines.append(f"  {k.name:12s}: {k.obtained_points:4.1f} / {k.max_points:3.1f} | {k.notes}")

    lines.append("")
    lines.append("CONFLICTING ASTROLOGICAL CONVENTIONS:")
    for c in CONFLICTING_CONVENTIONS:
        lines.append(f"  - {c['topic']}: {c['standard']} vs {c['alternative']} ({c['impact']})")

    return "\n".join(lines)


def build_html_report(
    groom_chart: VedicChart,
    bride_chart: Optional[VedicChart],
    ashtakoota_result: Optional[AshtakootaResult],
    unknown_analysis: Optional[UnknownTimeAnalysisResult],
) -> str:
    txt = html.escape(build_text_report(groom_chart, bride_chart, ashtakoota_result, unknown_analysis))
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<title>Vedic Kundli Matching Report</title>"
        "<style>body{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;background:#0f1424;color:#e2e8f0;}"
        "pre{white-space:pre-wrap;background:#151c32;padding:1.5rem;border-radius:10px;border:1px solid #334155;line-height:1.5;}</style>"
        f"</head><body><h1>Vedic Kundli Matching Report</h1><pre>{txt}</pre></body></html>"
    )
