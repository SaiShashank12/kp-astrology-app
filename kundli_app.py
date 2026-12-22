"""
kundli_app.py — Reusable Sidereal Vedic Kundli Matching & Unknown-Birth-Time Dashboard.

Run with:
    streamlit run kundli_app.py
"""

from __future__ import annotations

import datetime
import pandas as pd
import streamlit as st

from backend.ashtakoota import evaluate_ashtakoota
from backend.report_builder import (
    DISCLAIMER_TEXT,
    build_html_report,
    build_json_report,
    build_text_report,
)
from backend.unknown_time_analysis import run_24h_unknown_time_analysis
from backend.vedic_charts import (
    render_north_indian_chart,
    render_sensitivity_timeline,
    render_south_indian_chart,
)
from backend.vedic_constants import CONFLICTING_CONVENTIONS
from backend.vedic_engine import calculate_vedic_chart

st.set_page_config(
    page_title="Vedic Kundli Matching Engine",
    page_icon="🪐",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .stApp { background-color: #0B1020; color: #E2E8F0; }
    .block-container { padding-top: 1.2rem; padding-bottom: 2rem; }
    .banner-box {
        background: linear-gradient(135deg, #151C32 0%, #1E293B 100%);
        border: 1px solid #475569;
        border-radius: 10px;
        padding: 0.9rem 1.2rem;
        margin-bottom: 1rem;
    }
    .disclaimer-box {
        background: #172033;
        border-left: 4px solid #38BDF8;
        padding: 0.75rem 1rem;
        border-radius: 6px;
        font-size: 0.88rem;
        color: #CBD5E1;
        margin-bottom: 1rem;
    }
    [data-testid="stSidebar"] { background-color: #111827; }
</style>
""", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def cached_chart(
    label: str,
    bdate: datetime.date,
    btime: datetime.time,
    place: str,
    lat: float | None,
    lon: float | None,
    ayanamsa_mode: str,
    node_mode: str,
    include_lagna: bool,
):
    return calculate_vedic_chart(
        label=label,
        birth_date=bdate,
        birth_time=btime,
        place_name=place,
        latitude=lat,
        longitude=lon,
        ayanamsa_mode=ayanamsa_mode,
        node_mode=node_mode,
        include_lagna=include_lagna,
    )


@st.cache_data(show_spinner="Sweeping 1,440 one-minute intervals across 24 hours...")
def cached_24h_sweep(
    known_label: str,
    known_date: datetime.date,
    known_time: datetime.time,
    known_place: str,
    known_lat: float | None,
    known_lon: float | None,
    unknown_label: str,
    unknown_role: str,
    unknown_date: datetime.date,
    unknown_place: str,
    unknown_lat: float | None,
    unknown_lon: float | None,
    ayanamsa_mode: str,
    node_mode: str,
    include_h2_manglik: bool,
):
    known_chart = calculate_vedic_chart(
        label=known_label,
        birth_date=known_date,
        birth_time=known_time,
        place_name=known_place,
        latitude=known_lat,
        longitude=known_lon,
        ayanamsa_mode=ayanamsa_mode,
        node_mode=node_mode,
        include_lagna=True,
    )
    return run_24h_unknown_time_analysis(
        known_chart=known_chart,
        unknown_label=unknown_label,
        unknown_role=unknown_role,
        unknown_date=unknown_date,
        unknown_place=unknown_place,
        unknown_lat=unknown_lat,
        unknown_lon=unknown_lon,
        ayanamsa_mode=ayanamsa_mode,
        node_mode=node_mode,
        include_house_2_manglik=include_h2_manglik,
    )


# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR INPUTS
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🪐 Birth & Convention Inputs")
    run_btn_top = st.button("🔮 Run Compatibility Analysis", type="primary", use_container_width=True, key="run_top")

    st.subheader("Person 1 (Groom)")
    g_name = st.text_input("Groom Label", value="Person 1 (Male)")
    g_date = st.date_input("Groom DOB", value=datetime.date(1997, 10, 7), min_value=datetime.date(1900, 1, 1), max_value=datetime.date(2100, 12, 31))
    g_time_unknown = st.checkbox("Groom Birth Time Unknown", value=False)
    g_time = st.time_input("Groom Birth Time (Local)", value=datetime.time(5, 21), step=60, disabled=g_time_unknown)
    g_place = st.text_input("Groom Birthplace", value="Nagpur, Maharashtra, India")
    g_override_coords = st.checkbox("Override Groom Lat/Lon", value=False)
    g_lat = st.number_input("Groom Lat", value=21.1458, format="%.4f") if g_override_coords else None
    g_lon = st.number_input("Groom Lon", value=79.0882, format="%.4f") if g_override_coords else None

    st.divider()
    st.subheader("Person 2 (Bride)")
    b_name = st.text_input("Bride Label", value="Person 2 (Female)")
    b_date = st.date_input("Bride DOB", value=datetime.date(1999, 11, 14), min_value=datetime.date(1900, 1, 1), max_value=datetime.date(2100, 12, 31))
    b_time_unknown = st.checkbox("Bride Birth Time Unknown (24h Sweep)", value=True)
    b_time = st.time_input("Bride Birth Time (Local)", value=datetime.time(6, 0), step=60, disabled=b_time_unknown)
    b_place = st.text_input("Bride Birthplace", value="Bangalore, Karnataka, India")
    b_override_coords = st.checkbox("Override Bride Lat/Lon", value=False)
    b_lat = st.number_input("Bride Lat", value=12.9716, format="%.4f") if b_override_coords else None
    b_lon = st.number_input("Bride Lon", value=77.5946, format="%.4f") if b_override_coords else None

    st.divider()
    st.subheader("Astrological Conventions")
    ayanamsa_mode = st.selectbox("Ayanamsa", ["lahiri", "true_citra"], index=0, help="lahiri = Rashtriya Panchang (SIDM_LAHIRI); true_citra = Spica 180° (DrikPanchang)")
    node_mode = st.selectbox("Lunar Nodes (Rahu/Ketu)", ["mean", "true"], index=0)
    gana_variant = st.selectbox("Gana Rakshasa–Deva Rule", ["standard", "raman"], index=0, help="standard = 0/6; raman = 1/6")
    restore_bhakoot = st.checkbox("Restore 7/7 Bhakoot pts on cancellation", value=False)
    include_h2_manglik = st.checkbox("Include House 2 in Manglik Check", value=True)

    run_btn_bottom = st.button("🔮 Run Compatibility Analysis", type="primary", use_container_width=True, key="run_bottom")

draft_params = {
    "g_name": g_name, "g_date": g_date, "g_time_unknown": g_time_unknown, "g_time": g_time,
    "g_place": g_place, "g_lat": g_lat, "g_lon": g_lon,
    "b_name": b_name, "b_date": b_date, "b_time_unknown": b_time_unknown, "b_time": b_time,
    "b_place": b_place, "b_lat": b_lat, "b_lon": b_lon,
    "ayanamsa_mode": ayanamsa_mode, "node_mode": node_mode,
    "gana_variant": gana_variant, "restore_bhakoot": restore_bhakoot,
    "include_h2_manglik": include_h2_manglik,
}
if "committed_params" not in st.session_state:
    st.session_state["committed_params"] = draft_params

if run_btn_top or run_btn_bottom:
    st.session_state["committed_params"] = draft_params

active = st.session_state["committed_params"]
pending_changes = (draft_params != active)

# ─────────────────────────────────────────────────────────────────────────────
# HEADER & COMPUTATION
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("## Sidereal Vedic Kundli Matching & Astronomical Engine")
st.markdown(f"<div class='disclaimer-box'>{DISCLAIMER_TEXT}</div>", unsafe_allow_html=True)

if pending_changes:
    c_warn, c_btn = st.columns([3, 1])
    with c_warn:
        st.warning("Sidebar inputs were modified. Click **Run Compatibility Analysis** to update the results.")
    with c_btn:
        if st.button("🔮 Run Compatibility Analysis", type="primary", use_container_width=True, key="run_main"):
            st.session_state["committed_params"] = draft_params
            st.rerun()

g_name = active["g_name"]
g_date = active["g_date"]
g_time_unknown = active["g_time_unknown"]
g_time = active["g_time"]
g_place = active["g_place"]
g_lat = active["g_lat"]
g_lon = active["g_lon"]
b_name = active["b_name"]
b_date = active["b_date"]
b_time_unknown = active["b_time_unknown"]
b_time = active["b_time"]
b_place = active["b_place"]
b_lat = active["b_lat"]
b_lon = active["b_lon"]
ayanamsa_mode = active["ayanamsa_mode"]
node_mode = active["node_mode"]
gana_variant = active["gana_variant"]
restore_bhakoot = active["restore_bhakoot"]
include_h2_manglik = active["include_h2_manglik"]

if g_time_unknown and b_time_unknown:
    st.warning("Both birth times are marked unknown. Please supply at least one known birth time for matching.")
    st.stop()

unknown_mode = g_time_unknown or b_time_unknown

try:
    if unknown_mode:
        if b_time_unknown:
            known_chart = cached_chart(g_name, g_date, g_time, g_place, g_lat, g_lon, ayanamsa_mode, node_mode, True)
            sweep = cached_24h_sweep(
                g_name, g_date, g_time, g_place, g_lat, g_lon,
                b_name, "Bride", b_date, b_place, b_lat, b_lon,
                ayanamsa_mode, node_mode, include_h2_manglik,
            )
            groom_chart = known_chart
            bride_chart = None
        else:
            known_chart = cached_chart(b_name, b_date, b_time, b_place, b_lat, b_lon, ayanamsa_mode, node_mode, True)
            sweep = cached_24h_sweep(
                b_name, b_date, b_time, b_place, b_lat, b_lon,
                g_name, "Groom", g_date, g_place, g_lat, g_lon,
                ayanamsa_mode, node_mode, include_h2_manglik,
            )
            bride_chart = known_chart
            groom_chart = None
    else:
        sweep = None
        groom_chart = cached_chart(g_name, g_date, g_time, g_place, g_lat, g_lon, ayanamsa_mode, node_mode, True)
        bride_chart = cached_chart(b_name, b_date, b_time, b_place, b_lat, b_lon, ayanamsa_mode, node_mode, True)
except Exception as exc:
    st.error(f"Calculation error: {exc}")
    st.stop()


# Candidate inspection time for Unknown Birth Time Mode (strictly marked hypothetical, never defaults to noon!)
inspect_chart = None
if unknown_mode and sweep is not None:
    st.info(
        f"**Unknown Birth Time Mode Active ({sweep.unknown_person_role})**: Evaluating all **1,440 one-minute intervals** "
        f"(00:00–23:59 {sweep.tz_name}). No birth time (such as noon) is assumed."
    )
    with st.expander("Inspect a Hypothetical Candidate Timestamp (Optional Sensitivity Check — NOT Assumed Birth Time)", expanded=False):
        sel_regime_idx = st.selectbox(
            "Jump to regime or pick any minute (0..1439):",
            options=list(range(len(sweep.regimes))),
            format_func=lambda idx: f"{sweep.regimes[idx].start_time}–{sweep.regimes[idx].end_time} | {sweep.regimes[idx].moon_rashi} / {sweep.regimes[idx].moon_nakshatra} ({sweep.regimes[idx].total_score:.1f}/36)",
        )
        default_min = int(sweep.regimes[sel_regime_idx].start_time.split(":")[0]) * 60 + int(sweep.regimes[sel_regime_idx].start_time.split(":")[1])
        inspect_min = st.slider("Inspection Minute of Day", min_value=0, max_value=1439, value=default_min, format="%d min")
        inspect_time = datetime.time(inspect_min // 60, inspect_min % 60)
        st.caption(f"Inspecting hypothetical timestamp: **{inspect_time.strftime('%H:%M')} {sweep.tz_name}** (strictly for sensitivity exploration)")
        if b_time_unknown:
            inspect_chart = cached_chart(
                f"{b_name} [Sensitivity @ {inspect_time.strftime('%H:%M')}]",
                b_date, inspect_time, b_place, b_lat, b_lon, ayanamsa_mode, node_mode, False,
            )
        else:
            inspect_chart = cached_chart(
                f"{g_name} [Sensitivity @ {inspect_time.strftime('%H:%M')}]",
                g_date, inspect_time, g_place, g_lat, g_lon, ayanamsa_mode, node_mode, False,
            )
else:
    inspect_chart = None

# Active chart pair for Ashtakoota breakdown display
if not unknown_mode:
    eval_result = evaluate_ashtakoota(
        groom_chart, bride_chart,
        gana_variant=gana_variant,
        restore_bhakoot_on_cancel=restore_bhakoot,
        include_house_2_manglik=include_h2_manglik,
    )
else:
    if b_time_unknown:
        bride_for_eval = inspect_chart
        groom_for_eval = groom_chart
    else:
        groom_for_eval = inspect_chart
        bride_for_eval = bride_chart
    eval_result = evaluate_ashtakoota(
        groom_for_eval, bride_for_eval,
        gana_variant=gana_variant,
        restore_bhakoot_on_cancel=restore_bhakoot,
        include_house_2_manglik=include_h2_manglik,
    )


# ─────────────────────────────────────────────────────────────────────────────
# TABS
# ─────────────────────────────────────────────────────────────────────────────
tab_overview, tab_timeline, tab_charts, tab_extended, tab_report = st.tabs([
    "1. Overview & Guna Milan",
    "2. 24h Birth-Time Sensitivity",
    "3. North & South Indian Charts",
    "4. Doshas, 7th House, D-9 & Dasha",
    "5. Conventions & Download Report",
])

with tab_overview:
    if unknown_mode and sweep is not None:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Guna Milan Range (Standard)", f"{sweep.min_score:.1f} – {sweep.max_score:.1f} / 36")
        c2.metric("If Bhakoot Cancel Restores 7 pts", f"{sweep.min_score_restore_bhakoot:.1f} – {sweep.max_score_restore_bhakoot:.1f} / 36")
        c3.metric("Possible Moon Rashis", " / ".join(r.split(" ")[0] for r in sweep.possible_rashis))
        c4.metric("Possible Nakshatras", " / ".join(sweep.possible_nakshatras))
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Ashtakoota Score", f"{eval_result.total_score:.1f} / 36")
        c2.metric("Percentage", f"{eval_result.percentage:.1f}%")
        c3.metric("Traditional Band", eval_result.verdict_band)
        c4.metric("Active Doshas", str(len(eval_result.doshas_summary)))

    st.subheader("Astronomical & Panchang Reference Verification")
    known_ref = groom_chart if groom_chart is not None else bride_chart
    if known_ref is not None and known_ref.panchang is not None:
        loc = known_ref.location
        st.markdown(
            f"**{known_ref.label}**: `{known_ref.birth_date}` `{known_ref.birth_time}` `{loc.tz_name}` (UTC`+{loc.utc_offset_hours:.2f}h`) | "
            f"Coords: `{loc.latitude:.4f}°N, {loc.longitude:.4f}°E` (*{loc.source}*) | "
            f"JD (UT): `{known_ref.julian_day_ut:.6f}` | Lahiri Ayanamsa: `{known_ref.ayanamsa_deg:.6f}°` | "
            f"Engine: `{known_ref.ephemeris_engine}`"
        )
        st.markdown(
            f"**Panchang Cross-Check**: Moon = **{known_ref.moon.rashi_sa}** ({known_ref.moon.dms}), "
            f"Nakshatra = **{known_ref.moon.nakshatra}** Pada **{known_ref.moon.pada}**, "
            f"Lagna = **{known_ref.lagna.rashi_sa}** ({known_ref.lagna.dms}), "
            f"Tithi = **{known_ref.panchang.tithi_name}** ({known_ref.panchang.tithi_progress_pct:.1f}%), "
            f"Sunrise = `{known_ref.panchang.sunrise_local}`, Hindu Vara = `{known_ref.panchang.hindu_vara}`"
        )

    st.subheader(
        "Ashtakoota Guna Milan Breakdown"
        + (f" (for Sensitivity Inspection Timestamp {inspect_chart.birth_time.strftime('%H:%M')} — see Tab 2 for all 24h regimes)" if unknown_mode and inspect_chart else "")
    )
    k_rows = [
        {
            "Koota": k.name,
            "Obtained": k.obtained_points,
            "Max": k.max_points,
            "Groom": k.groom_attribute,
            "Bride": k.bride_attribute,
            "Dosha / Cancellation": (
                f"Cancelled: {k.cancellation_reason}" if k.dosha_cancelled
                else ("Active Dosha" if k.dosha_present else "None")
            ),
            "Traditional Source": k.rule_source,
            "Notes": k.notes,
        }
        for k in eval_result.kootas
    ]
    st.dataframe(pd.DataFrame(k_rows), use_container_width=True, hide_index=True)


with tab_timeline:
    if not unknown_mode or sweep is None:
        st.info("Enable **Unknown Birth Time Mode** in the sidebar to run the full 24-hour (1,440-minute) birth-time sweep.")
    else:
        st.pyplot(render_sensitivity_timeline(sweep), use_container_width=True)

        st.subheader("Moon Rashi & Nakshatra Compatibility Regimes Across 24 Hours")
        reg_df = pd.DataFrame([
            {
                "Window (Local)": f"{r.start_time} – {r.end_time}",
                "Duration": f"{r.duration_minutes} min ({r.pct_of_day:.1f}%)",
                "Moon Rashi": r.moon_rashi,
                "Nakshatra (Padas)": f"{r.moon_nakshatra} ({r.padas_covered})",
                "Standard Score": f"{r.total_score:.1f} / 36",
                "If Bhakoot Restored": f"{r.total_score_restore_bhakoot:.1f} / 36",
                "Raman Gana": f"{r.total_score_raman_gana:.1f} / 36",
                "Graha Maitri": r.koota_breakdown["Graha Maitri"],
                "Bhakoot": r.koota_breakdown["Bhakoot"],
                "Nadi": r.koota_breakdown["Nadi"],
                "Mars H from Moon": f"H{r.moon_manglik_house}",
                "Doshas": ", ".join(r.doshas) if r.doshas else "None",
            }
            for r in sweep.regimes
        ])
        st.dataframe(reg_df, use_container_width=True, hide_index=True)

        col_a, col_b = st.columns(2)
        with col_a:
            st.subheader("Time-Independent Findings (Invariant 24h)")
            for item in sweep.time_independent_findings:
                st.success(item)
        with col_b:
            st.subheader("Birth-Time-Dependent Findings")
            for item in sweep.time_dependent_findings:
                st.warning(item)

        st.subheader("Exact Numerically Refined Astronomical Transitions")
        tr_df = pd.DataFrame([
            {
                "Body": t.body,
                "Transition": t.transition_type,
                "Exact Timestamp": t.timestamp_local,
                "From": t.from_state,
                "To": t.to_state,
                "Boundary (°)": f"{t.boundary_deg:.4f}°",
            }
            for t in sweep.transitions
        ])
        st.dataframe(tr_df, use_container_width=True, hide_index=True)

        st.subheader("24-Hour Non-Moon Planetary Stability & All 12 Lagna Windows")
        c_p, c_l = st.columns(2)
        with c_p:
            st.dataframe(pd.DataFrame(sweep.stationary_planet_summary), use_container_width=True, hide_index=True)
        with c_l:
            st.dataframe(pd.DataFrame(sweep.lagna_windows), use_container_width=True, hide_index=True)


with tab_charts:
    chart_div = st.radio("Chart Division", ["D1 (Rashi)", "D9 (Navamsa)"], horizontal=True)
    div_key = "D1" if chart_div.startswith("D1") else "D9"

    c_groom = groom_chart if groom_chart is not None else inspect_chart
    c_bride = bride_chart if bride_chart is not None else inspect_chart

    col1, col2 = st.columns(2)
    with col1:
        st.subheader(f"Groom: {c_groom.label}")
        st.pyplot(render_north_indian_chart(c_groom, chart_type=div_key, use_chandra_reference=(c_groom.lagna is None)), use_container_width=True)
        st.pyplot(render_south_indian_chart(c_groom, chart_type=div_key, use_chandra_if_unknown=(c_groom.lagna is None)), use_container_width=True)

    with col2:
        st.subheader(f"Bride: {c_bride.label}")
        if c_bride.lagna is None:
            st.caption("Birth time unknown: North Indian chart uses **Chandra Lagna (Moon sign = H1)**; South Indian grid shows fixed signs without Lagna.")
        st.pyplot(render_north_indian_chart(c_bride, chart_type=div_key, use_chandra_reference=(c_bride.lagna is None)), use_container_width=True)
        st.pyplot(render_south_indian_chart(c_bride, chart_type=div_key, use_chandra_if_unknown=(c_bride.lagna is None)), use_container_width=True)

    st.subheader("Planetary Longitudes, Nakshatra, Pada & Navamsa Tables")
    t1, t2 = st.columns(2)
    for col_widget, ch in [(t1, c_groom), (t2, c_bride)]:
        rows = []
        if ch.lagna is not None:
            rows.append({
                "Body": "Lagna", "Sidereal": f"{ch.lagna.longitude:.4f}°",
                "Rashi": f"{ch.lagna.rashi_sa} {ch.lagna.dms}", "Nak (Pada)": f"{ch.lagna.nakshatra} (P{ch.lagna.pada})",
                "H(D1)": 1, "D-9": ch.lagna.navamsa_sa, "Dignity": "Ascendant",
            })
        for p in ch.planets:
            rows.append({
                "Body": p.name + (" ℞" if p.is_retrograde and p.name not in {"Rahu", "Ketu"} else ""),
                "Sidereal": f"{p.longitude:.4f}°",
                "Rashi": f"{p.rashi_sa} {p.dms}",
                "Nak (Pada)": f"{p.nakshatra} (P{p.pada})",
                "H(D1)": p.house_d1 if p.house_d1 else "Time-Dep",
                "D-9": p.navamsa_sa + (" (V)" if p.is_vargottama else ""),
                "Dignity": p.dignity + (" [Combust]" if p.is_combust else ""),
            })
        with col_widget:
            st.markdown(f"**{ch.label}**")
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


with tab_extended:
    st.subheader("Manglik (Kuja) Dosha Analysis")
    mc1, mc2 = st.columns(2)
    with mc1:
        mg = eval_result.manglik_groom
        st.markdown(f"**Groom**: {mg.effective_status}")
        st.write(f"Mars in {mg.mars_rashi} ({mg.mars_dignity}) | From Lagna: `H{mg.from_lagna_house}` | From Moon: `H{mg.from_moon_house}` | From Venus: `H{mg.from_venus_house}`")
        for c in mg.cancellations:
            st.success(c)
    with mc2:
        mb = eval_result.manglik_bride
        st.markdown(f"**Bride**: {mb.effective_status}")
        st.write(f"Mars in {mb.mars_rashi} ({mb.mars_dignity}) | From Lagna: `{mb.from_lagna_house or 'Unknown'}` | From Moon: `H{mb.from_moon_house}` | From Venus: `H{mb.from_venus_house}`")
        for c in mb.cancellations:
            st.success(c)
    st.info(eval_result.manglik_compatibility)

    st.subheader("7th House, 7th Lord, Venus & Jupiter, Navamsa (D-9), and Vimshottari Dasha")
    s1, s2 = st.columns(2)
    with s1:
        st.markdown("**Groom 7th House & Lord**")
        st.json(eval_result.seventh_house_analysis["groom"])
        st.markdown("**Venus & Jupiter Placements**")
        st.json(eval_result.venus_jupiter_analysis)
    with s2:
        st.markdown("**Bride 7th House & Lord**")
        st.json(eval_result.seventh_house_analysis["bride"])
        st.markdown("**Navamsa (D-9) & Vimshottari Dasha**")
        st.json({"navamsa": eval_result.navamsa_analysis, "dasha": eval_result.dasha_analysis})

    st.subheader("Traditional Emotional, Intellectual & Marital Compatibility Indicators")
    for ind in eval_result.compatibility_indicators:
        tag = "[Birth-Time-Dependent]" if ind["time_dependent"] else "[Time-Independent]"
        st.markdown(f"**{ind['domain']}** `{tag}` — *Basis: {ind['basis']}*")
        st.write(ind["summary"])


with tab_report:
    st.subheader("Documented Conflicting Astrological Conventions")
    st.dataframe(pd.DataFrame(CONFLICTING_CONVENTIONS), use_container_width=True, hide_index=True)

    st.subheader("Downloadable Compatibility Report")
    g_for_rep = groom_chart if groom_chart is not None else inspect_chart
    b_for_rep = bride_chart if bride_chart is not None else inspect_chart

    txt_rep = build_text_report(g_for_rep, b_for_rep, eval_result, sweep)
    html_rep = build_html_report(g_for_rep, b_for_rep, eval_result, sweep)
    json_rep = build_json_report(g_for_rep, b_for_rep, eval_result, sweep)

    d1, d2, d3 = st.columns(3)
    d1.download_button("Download Text Report (.txt)", data=txt_rep, file_name="kundli_compatibility_report.txt", mime="text/plain")
    d2.download_button("Download HTML Report (.html)", data=html_rep, file_name="kundli_compatibility_report.html", mime="text/html")
    d3.download_button("Download JSON Data (.json)", data=json_rep, file_name="kundli_compatibility_report.json", mime="application/json")

    with st.expander("Preview Text Report"):
        st.code(txt_rep, language="text")
