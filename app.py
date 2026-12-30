"""
app.py — KP Astrology Chart Demo (Streamlit)

Stakeholder demo showcasing:
  1. Birth Data Input
  2. KP Chart Wheel (matplotlib)
  3. Planetary Positions Table
  4. House Cusps Table
  5. Vimshottari Dasha Timeline
  6. 🤖 AI Predictions (Gemini LLM)

Session state is used to persist the chart across button clicks —
this prevents the page from resetting to the home screen when any
button (AI prediction, Q&A, etc.) is clicked.
"""

import datetime
import streamlit as st
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from backend.kp_calculator import (
    calculate_kp_chart, find_current_dasha,
    calculate_kp_significators, calculate_current_transits,
    calculate_transit_significators, build_transit_in_natal_chart,
)
# KP Astrology App - Refreshed
from backend.chart_renderer import render_chart, render_north_indian_chart, render_jyotichart_north
from backend.western import calculate_aspects, build_aspect_matrix, calculate_planet_to_cusp_aspects
from backend.constants import (
    PLANET_SYMBOLS, PLANET_COLORS, SIGN_SYMBOLS, SIGNS
)

# ─────────────────────────────────────────────
# Page Config
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="KP Astrology Chart + AI",
    page_icon="🔮",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────
# Session State Initialisation
# ─────────────────────────────────────────────
if "chart" not in st.session_state:
    st.session_state.chart = None
if "gemini_api_key" not in st.session_state:
    st.session_state.gemini_api_key = ""
if "ai_output" not in st.session_state:
    st.session_state.ai_output = {}   # prediction_type -> text
if "qa_output" not in st.session_state:
    st.session_state.qa_output = ""

# ─────────────────────────────────────────────
# Custom CSS
# ─────────────────────────────────────────────
st.markdown("""
<style>
    .stApp { background-color: #0F0F1E; }
    .block-container { padding-top: 1rem; padding-left: 1.5rem; padding-right: 1.5rem; max-width: 100%; }

    .kp-card {
        background: linear-gradient(135deg, #1A1A2E 0%, #16213E 100%);
        border: 1px solid #7C5CBF44;
        border-radius: 12px;
        padding: 1.2rem 1.5rem;
        margin-bottom: 1rem;
    }
    .kp-title  { color: #C8B6FF; font-size: 1.3rem; font-weight: 700; margin-bottom: 0.5rem; }
    .kp-subtitle { color: #8888BB; font-size: 0.85rem; }

    .metric-box {
        background: #1A1A2E;
        border: 1px solid #444466;
        border-radius: 8px;
        padding: 0.6rem 1rem;
        text-align: center;
    }
    .metric-label { color: #8888BB; font-size: 0.75rem; }
    .metric-value { color: #C8B6FF; font-size: 1.2rem; font-weight: bold; }

    [data-testid="stVerticalBlockBorderWrapper"] {
        background: linear-gradient(135deg, #0D0D2B 0%, #1A0A2E 100%) !important;
        border: 1px solid #9B59B655 !important;
        border-radius: 12px !important;
        padding: 1.2rem 1.6rem !important;
        margin-top: 0.5rem;
    }
    .ai-output {
        background: linear-gradient(135deg, #0D0D2B 0%, #1A0A2E 100%);
        border: 1px solid #9B59B6;
        border-radius: 12px;
        padding: 1.5rem 2rem;
        font-size: 0.95rem;
        line-height: 1.7;
        color: #E8E0FF;
    }
    .gemini-badge {
        display: inline-block;
        background: linear-gradient(90deg, #4285F4, #9B59B6, #E91E8C);
        color: white;
        padding: 0.2rem 0.8rem;
        border-radius: 20px;
        font-size: 0.75rem;
        font-weight: bold;
        margin-bottom: 0.5rem;
    }
    [data-testid="stSidebar"] { background-color: #16213E; }
    [data-testid="stSidebar"] label { color: #C8B6FF !important; }
    .stDataFrame { border-radius: 8px; overflow: hidden; }
    thead tr th { background-color: #2D2D44 !important; color: #C8B6FF !important; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# Sidebar — Birth Data + API Key
# ─────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🔮 KP Astrology + AI")
    st.markdown("**Krishnamurti Paddhati × Gemini**")
    st.markdown("---")

    st.markdown("### 👤 Birth Details")
    name = st.text_input("Full Name", value="Sai", placeholder="Enter name...")

    col_d, col_m, col_y = st.columns(3)
    with col_d:
        day   = st.number_input("Day",   min_value=1,    max_value=31,   value=7)
    with col_m:
        month = st.number_input("Month", min_value=1,    max_value=12,   value=10)
    with col_y:
        year  = st.number_input("Year",  min_value=1800, max_value=2100, value=1997)

    col_h, col_min = st.columns(2)
    with col_h:
        hour   = st.number_input("Hour (24h)", min_value=0, max_value=23, value=5)
    with col_min:
        minute = st.number_input("Minute",     min_value=0, max_value=59, value=21)

    city = st.text_input("Birth City", value="Fort Wayne, IN, USA",
                         placeholder="City, Country...")

    st.markdown("---")
    st.markdown("### 🤖 AI Settings")
    _secret_key = ""
    try:
        _secret_key = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        pass

    if _secret_key:
        st.caption("🟢 Using server-configured Gemini API key")

    gemini_api_key = st.text_input(
        "Gemini API Key (optional override)" if _secret_key else "Gemini API Key",
        value="",
        type="password",
        placeholder="Override server key..." if _secret_key else "Paste your key or add to secrets.toml",
        help="Server secrets are kept private and never sent to the browser input box.",
    )
    # Persist user-provided override key in session state; fall back to server secret
    if gemini_api_key.strip():
        st.session_state.gemini_api_key = gemini_api_key.strip()

    st.markdown("---")
    st.markdown("### ⚙️ Display")
    show_wheel   = st.checkbox("Birth Charts (Vedic & Western)", value=True)
    show_western = st.checkbox("Planetary Aspects",               value=True)
    show_planets = st.checkbox("Planetary Table",                 value=True)
    show_cusps   = st.checkbox("House Cusps",                     value=True)
    show_signif   = st.checkbox("KP Significators (A, B, C, D)",   value=True)
    show_dasha    = st.checkbox("Dasha Timeline",                  value=True)
    show_transits = st.checkbox("Current Transits (Gochar)",       value=True)

    st.markdown("---")
    generate_btn = st.button("✨ Generate Chart", type="primary", use_container_width=True)

    # Clear chart if user explicitly re-generates
    if generate_btn:
        st.session_state.chart = None
        st.session_state.ai_output = {}
        st.session_state.qa_output = ""

    st.markdown("---")
    st.markdown("""
    <div style='color:#666688; font-size:0.75rem;'>
    Engine:<br>
    • Swiss Ephemeris (pyswisseph)<br>
    • KP Ayanamsa · Placidus Houses<br>
    • Vimsottari Dasha<br>
    • Gemini 3.6-flash (AI)<br>
    </div>
    """, unsafe_allow_html=True)


# ─────────────────────────────────────────────
# Compute chart (only when needed)
# ─────────────────────────────────────────────
if generate_btn or st.session_state.chart is None:
    if generate_btn:
        birth_date_str = f"{int(day):02d}-{int(month):02d}-{int(year)}"
        birth_time_str = f"{int(hour):02d}:{int(minute):02d}"

        with st.spinner("🔭 Calculating planetary positions..."):
            try:
                chart = calculate_kp_chart(
                    name=name,
                    birth_date=birth_date_str,
                    birth_time=birth_time_str,
                    city=city,
                )
                st.session_state.chart = chart   # ← persist in session state
            except Exception as e:
                st.error(f"❌ Calculation error: {e}")
                st.stop()

# ─────────────────────────────────────────────
# Main content
# ─────────────────────────────────────────────
st.markdown("# 🔮 KP Astrology Chart + AI Predictions")
st.markdown("*Krishnamurti Paddhati · Swiss Ephemeris · Gemini AI*")
st.markdown("---")

if st.session_state.chart is None:
    # ── Welcome screen ──
    st.markdown("""
    <div class="kp-card">
        <div class="kp-title">Welcome to the KP Astrology AI Demo</div>
        <div class="kp-subtitle">Enter birth details in the sidebar, then click <b>Generate Chart</b></div>
        <br>
        <ul style="color:#AAAACC; font-size:0.9rem;">
            <li>🪐 Precise planetary positions via Swiss Ephemeris</li>
            <li>⭐ KP Sub-Lord system (Star Lord + Sub Lord for every degree)</li>
            <li>🏠 Placidus unequal house cusps</li>
            <li>🌀 Vimshottari Dasha timeline from Moon nakshatra</li>
            <li>🤖 Gemini AI reads the full chart and predicts the future</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)
    st.info("💡 Try: **Sai** · 07-10-1997 · 05:21 · Fort Wayne, IN, USA")

else:
    # ── Retrieve persisted chart ──
    chart = st.session_state.chart
    api_key = st.session_state.gemini_api_key or _secret_key

    # ── Header metrics ──
    lagna_sign  = chart.lagna_sign
    moon_planet = chart.get_planet("Moon")
    maha, antar, prat = find_current_dasha(chart.dashas)

    cols = st.columns(5)
    summary = [
        ("Ascendant",      f"{SIGN_SYMBOLS.get(lagna_sign,'')} {lagna_sign}"),
        ("KP Ayanamsa",    f"{chart.ayanamsa:.4f}°"),
        ("Latitude",       f"{chart.latitude:.4f}°"),
        ("Longitude",      f"{chart.longitude_place:.4f}°"),
        ("Moon Nakshatra", moon_planet.nakshatra if moon_planet else "—"),
    ]
    for col, (label, value) in zip(cols, summary):
        col.markdown(f"""
        <div class="metric-box">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("")
    if maha:
        antar_name = antar.planet.split(" / ")[1] if antar else "—"
        prat_name = prat.planet.split(" / ")[2] if prat else "—"
        st.success(
            f"🌀 **Active Ruling Triad:** "
            f"**Mahadasha:** {maha.planet}  ·  "
            f"**Antardasha:** {antar_name}  ·  "
            f"**Pratyantardasha:** {prat_name}  ·  "
            f"**Prat Ends:** {prat.end_date if prat else maha.end_date}"
        )

    st.markdown("---")

    # ─────────────────────────────────────────
    # TABS
    # ─────────────────────────────────────────
    tab_chart, tab_western, tab_planets, tab_cusps, tab_signif, tab_dasha, tab_transits, tab_ai = st.tabs([
        "🎯 Birth Charts",
        "📐 Aspects",
        "🪐 Planets",
        "🏠 House Cusps",
        "👑 KP Significators",
        "🌀 Dashas",
        "🌠 Transits",
        "🤖 AI Predictions",
    ])

    # ── TAB 1: Birth Charts (Vedic & Western) ──
    with tab_chart:
        if show_wheel:
            chart_view = st.radio(
                "Select Chart Style:",
                ["💎 North Indian Kundali", "☸️ Western / KP Wheel", "🔄 Side-by-Side Comparison"],
                horizontal=True,
                key="chart_view_mode",
            )

            if chart_view == "💎 North Indian Kundali":
                col_chart, col_details = st.columns([1.2, 1])
                with col_chart:
                    with st.spinner("Rendering North Indian Kundali canvas..."):
                        fig_north = render_north_indian_chart(chart, figsize=8.0)
                        st.pyplot(fig_north)
                        plt.close(fig_north)

                    # Optional experimental SVG view via base64 img (safe from text dumps)
                    with st.expander("📦 View as SVG (jyotichart library)"):
                        svg_code = render_jyotichart_north(chart)
                        if svg_code:
                            import base64
                            b64 = base64.b64encode(svg_code.encode("utf-8")).decode("utf-8")
                            st.markdown(
                                f'<div style="display:flex;justify-content:center;background:#0D0D2B;border-radius:8px;padding:8px;"><img src="data:image/svg+xml;base64,{b64}" style="max-width:100%;height:auto;" /></div>',
                                unsafe_allow_html=True,
                            )

                with col_details:
                    st.markdown("#### 💎 Traditional North Indian Kundali (Lagna Chart)")
                    st.markdown("""
                    - **Library Engine:** Built using the open-source **`jyotichart`** Vedic chart renderer library.
                    - **Fixed Houses:** House 1 (Lagna / Ascendant) is always the **top central diamond**. Houses proceed **counter-clockwise** (H1 → H12).
                    - **Moving Signs:** Numbers in each house designate the zodiac sign (**1 = Aries ♈, 2 = Taurus ♉ ... 12 = Pisces ♓**).
                    - **Kendra Houses:** Houses 1, 4, 7, and 10 represent the cornerstone foundations of vitality and manifestation.
                    """)
                    st.markdown("##### 🏠 House-by-House Breakdown")
                    h_data = []
                    lagna_idx = SIGNS.index(chart.lagna_sign) if chart.lagna_sign in SIGNS else 0
                    for h in range(1, 13):
                        sign_n = ((lagna_idx + (h - 1)) % 12) + 1
                        sign_name = SIGNS[sign_n - 1]
                        cusp = chart.get_cusp(h)
                        planets_in_h = [f"{PLANET_SYMBOLS.get(p.name,'')} {p.name}{p.retro_marker}" for p in chart.planets if p.house == h]
                        h_data.append({
                            "House": f"House {h}" + (" (Asc)" if h == 1 else ""),
                            "Sign": f"{sign_n} · {SIGN_SYMBOLS.get(sign_name, '')} {sign_name}",
                            "Cusp (KP)": cusp.dms if cusp else "—",
                            "Planets": ", ".join(planets_in_h) if planets_in_h else "—",
                        })
                    st.dataframe(pd.DataFrame(h_data), use_container_width=True, hide_index=True)

            elif chart_view == "☸️ Western / KP Wheel":
                col_chart, col_guide = st.columns([2, 1])
                with col_chart:
                    show_aspect_chords = st.checkbox("📐 Draw Western Aspect Chords in Wheel Center", value=True)
                    with st.spinner("Drawing Western / KP chart wheel..."):
                        fig_wheel = render_chart(chart, figsize=9.0, show_aspects=show_aspect_chords)
                        st.pyplot(fig_wheel, use_container_width=True)
                        plt.close(fig_wheel)
                with col_guide:
                    st.markdown("#### 🗝️ Ring Guide")
                    st.markdown("""
| Ring | Description |
|------|-------------|
| **Outer Ring** | 12 Zodiac Signs & Glyphs |
| **Middle Ring** | 27 Vedic Nakshatra Sectors |
| **Inner Ring** | Placidus House Lines (1–12) |
| **Central Chords** | Western Major Aspects (Trine, Sextile, Square, Opp) |
| **Planet Badges** | Sidereal Longitudes & Retrograde (℞) |
""")
                    st.markdown("#### ⭐ Cardinal Angles")
                    for h, label in [(1, "Lagna / ASC"), (4, "IC 4th Cusp"), (7, "DSC 7th Cusp"), (10, "MC / Midheaven")]:
                        c = chart.get_cusp(h)
                        if c:
                            st.markdown(f"**{label}:** {c.sign} {c.dms}")

            else:  # Side-by-Side Comparison
                st.markdown("#### 🔄 East Meets West: Vedic North Indian & Modern KP Wheel")
                col_left, col_right = st.columns([1, 1])
                with col_left:
                    st.caption("💎 **North Indian Vedic Kundali (Fixed Houses, Moving Signs)**")
                    fig_n = render_north_indian_chart(chart, figsize=7.0)
                    st.pyplot(fig_n, use_container_width=True)
                    plt.close(fig_n)
                with col_right:
                    st.caption("☸️ **Western / KP Circular Wheel (Fixed Zodiac, Aspect Chords)**")
                    fig_w = render_chart(chart, figsize=7.0, show_aspects=True)
                    st.pyplot(fig_w, use_container_width=True)
                    plt.close(fig_w)

    # ── TAB 2: Planetary Aspects (Pro Western Aspects Matrix) ──
    with tab_western:
        if show_western:
            import importlib
            import backend.western as _wmod
            if getattr(_wmod, "MATRIX_RENDER_VERSION", 0) < 2:
                _wmod = importlib.reload(_wmod)

            st.markdown("### 📐 Western Aspects")
            col_wnodes, col_wouters = st.columns([1, 1])
            with col_wnodes:
                w_inc_nodes = st.checkbox("Include RAH / KET", value=False, key="wa_inc_nodes")
            with col_wouters:
                w_inc_outers = st.checkbox("Include URA / NEP / PLU", value=True, key="wa_inc_outers")

            # Orb settings stored in session state
            if "wa_orbs" not in st.session_state:
                st.session_state.wa_orbs = dict(_wmod.DEFAULT_EXTENDED_ORBS)

            with st.expander("⚙️ Orb Settings…"):
                orb_cols = st.columns(5)
                updated_orbs = {}
                for idx, asp_def in enumerate(_wmod.EXTENDED_WESTERN_ASPECTS):
                    aname = asp_def["name"]
                    with orb_cols[idx % 5]:
                        updated_orbs[aname] = st.number_input(
                            f"{aname} ({int(asp_def['angle'])}°)",
                            min_value=0.0,
                            max_value=12.0,
                            value=float(st.session_state.wa_orbs.get(aname, asp_def["default_orb"])),
                            step=0.5,
                            key=f"orb_{aname}",
                        )
                st.session_state.wa_orbs = updated_orbs
                if st.button("Reset Default Orbs", key="reset_wa_orbs"):
                    st.session_state.wa_orbs = dict(_wmod.DEFAULT_EXTENDED_ORBS)
                    st.rerun()

            wa_transits = calculate_current_transits(chart)

            tab_pp, tab_pc, tab_tc, tab_nt = st.tabs([
                "Planet ↔ Planet",
                "Planet → Cusp",
                "Transit → Cusp",
                "Natal vs Transit",
            ])

            with tab_pp:
                mat_pp = _wmod.compute_western_aspect_matrix(
                    chart, mode="planet_planet", transits=wa_transits,
                    orbs=st.session_state.wa_orbs, include_nodes=w_inc_nodes, include_outers=w_inc_outers,
                )
                st.markdown(_wmod.render_aspect_matrix_html(mat_pp, corner_label="Planet"), unsafe_allow_html=True)

            with tab_pc:
                mat_pc = _wmod.compute_western_aspect_matrix(
                    chart, mode="planet_cusp", transits=wa_transits,
                    orbs=st.session_state.wa_orbs, include_nodes=w_inc_nodes, include_outers=w_inc_outers,
                )
                st.markdown(_wmod.render_aspect_matrix_html(mat_pc, corner_label="Planet"), unsafe_allow_html=True)

            with tab_tc:
                st.caption(f"Live Transits ({wa_transits['timestamp_utc']}) → Natal Placidus Cusps")
                mat_tc = _wmod.compute_western_aspect_matrix(
                    chart, mode="transit_cusp", transits=wa_transits,
                    orbs=st.session_state.wa_orbs, include_nodes=w_inc_nodes, include_outers=w_inc_outers,
                )
                st.markdown(_wmod.render_aspect_matrix_html(mat_tc, corner_label="Transit"), unsafe_allow_html=True)

            with tab_nt:
                st.caption(f"Live Transits ({wa_transits['timestamp_utc']}) vs Natal Planets (Rows = Transit, Cols = Natal)")
                mat_nt = _wmod.compute_western_aspect_matrix(
                    chart, mode="natal_transit", transits=wa_transits,
                    orbs=st.session_state.wa_orbs, include_nodes=w_inc_nodes, include_outers=w_inc_outers,
                )
                st.markdown(_wmod.render_aspect_matrix_html(mat_nt, corner_label="T \\ N"), unsafe_allow_html=True)

            st.markdown("")
            with st.expander("📋 Detailed Aspect List (Kerykeion & Cusp Degrees)"):
                aspects_list = calculate_aspects(chart, include_outers=True)
                det_p, det_c = st.tabs(["🪐 Planet-to-Planet List", "🏠 Planet-to-Cusp List"])
                with det_p:
                    if aspects_list:
                        asp_rows = [
                            {
                                "Planet 1": f"{PLANET_SYMBOLS.get(asp.body1, '')} {asp.body1}".strip(),
                                "Aspect": f"{asp.aspect_symbol} {asp.aspect_name}",
                                "Planet 2": f"{PLANET_SYMBOLS.get(asp.body2, '')} {asp.body2}".strip(),
                                "Angle": f"{asp.angle:.2f}°",
                                "Orb": f"{asp.orb:.2f}°",
                                "Nature": asp.nature,
                            }
                            for asp in aspects_list
                        ]
                        st.dataframe(pd.DataFrame(asp_rows), use_container_width=True, hide_index=True)
                    else:
                        st.info("No major aspects found within standard orb tolerances.")
                with det_c:
                    cusp_aspects = calculate_planet_to_cusp_aspects(chart, include_outers=True, orb_limit=4.0)
                    if cusp_aspects:
                        c_rows = [
                            {
                                "Planet": f"{PLANET_SYMBOLS.get(asp['planet'], '')} {asp['planet']}".strip(),
                                "Planet Degree": asp["planet_dms"],
                                "Aspect": f"{asp['aspect_symbol']} {asp['aspect_name']}",
                                "House Cusp": asp["house_label"],
                                "Cusp Degree": asp["cusp_dms"],
                                "Angle": f"{asp['angle']:.2f}°",
                                "Orb": f"{asp['orb']:.2f}°",
                                "Quality": asp["nature"],
                            }
                            for asp in cusp_aspects
                        ]
                        st.dataframe(pd.DataFrame(c_rows), use_container_width=True, hide_index=True)
                    else:
                        st.info("No planet-to-house cusp aspects found within 4.0° orb.")

    # ── TAB 2: Planetary Positions ─────────────
    with tab_planets:
        if show_planets:
            st.markdown("### 🪐 Planetary Positions — KP Sidereal")
            rows = []
            for p in chart.planets:
                rows.append({
                    "Planet":      f"{PLANET_SYMBOLS.get(p.name,'')} {p.name}{p.retro_marker}",
                    "House":       p.house,
                    "Sign":        f"{SIGN_SYMBOLS.get(p.sign,'')} {p.sign}",
                    "Sign Lord":   p.sign_lord,
                    "Deg in Sign": p.dms,
                    "Nakshatra":   p.nakshatra,
                    "★ Star Lord": p.star_lord,
                    "⭐ Sub Lord": p.sub_lord,
                    "Longitude":   f"{p.longitude:.4f}°",
                })
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # ── TAB 3: House Cusps ─────────────────────
    with tab_cusps:
        if show_cusps:
            st.markdown("### 🏠 House Cusps — Placidus System")
            cusp_rows = []
            for c in chart.cusps:
                label = {1:"Lagna",4:"IC",7:"DSC",10:"MC"}.get(c.house,"")
                cusp_rows.append({
                    "House":       f"H{c.house}" + (f" ({label})" if label else ""),
                    "Sign":        f"{SIGN_SYMBOLS.get(c.sign,'')} {c.sign}",
                    "Sign Lord":   c.sign_lord,
                    "Deg in Sign": c.dms,
                    "Nakshatra":   c.nakshatra,
                    "★ Star Lord": c.star_lord,
                    "⭐ Sub Lord": c.sub_lord,
                    "Longitude":   f"{c.longitude:.4f}°",
                })
            st.dataframe(pd.DataFrame(cusp_rows), use_container_width=True, hide_index=True)

    # ── TAB 4: KP Significators ────────────────
    with tab_signif:
        if show_signif:
            st.markdown("### 👑 KP 4-Fold Significators (Levels A, B, C, D)")
            st.markdown(
                "In Krishnamurti Paddhati, events are manifested by planets according to the houses they signify. "
                "Significations operate under a **strict 4-tier hierarchy of strength**:"
            )
            st.markdown("""
| Tier | Signification Hierarchy | Strength |
| :--- | :--- | :--- |
| **Level A** | Planet in the **Star (Nakshatra)** of an Occupant of the house | **1st (Strongest)** |
| **Level B** | Planet **Occupying** the house directly | **2nd** |
| **Level C** | Planet in the **Star** of the Lord of the house | **3rd** |
| **Level D** | Planet **Owning** the house directly | **4th (Base)** |
""")
            signif_res = calculate_kp_significators(chart)
            h_signif = signif_res["house_significators"]
            p_signif = signif_res["planet_significators"]

            subtab_house, subtab_planet = st.tabs(["🏠 House Significators (A, B, C, D)", "🪐 Planetary Significations"])

            with subtab_house:
                h_rows = []
                for h in range(1, 13):
                    c_obj = chart.get_cusp(h)
                    info = h_signif[h]
                    h_rows.append({
                        "House": f"House {h}",
                        "Sign": c_obj.sign if c_obj else "—",
                        "Sub Lord": c_obj.sub_lord if c_obj else "—",
                        "Level A (Star of Occ)": ", ".join(info["A"]) if info["A"] else "—",
                        "Level B (Occupant)": ", ".join(info["B"]) if info["B"] else "—",
                        "Level C (Star of Lord)": ", ".join(info["C"]) if info["C"] else "—",
                        "Level D (Lord)": ", ".join(info["D"]) if info["D"] else "—",
                    })
                st.dataframe(pd.DataFrame(h_rows), use_container_width=True, hide_index=True)

            with subtab_planet:
                p_rows = []
                for p in chart.planets:
                    data = p_signif.get(p.name, {})
                    houses_with_grades = [f"H{h} ({gr})" for h, gr in data.get("houses_signified", [])]
                    p_rows.append({
                        "Planet": f"{PLANET_SYMBOLS.get(p.name, '')} {p.name}".strip(),
                        "Star Lord": data.get("star_lord", "—"),
                        "House Occupied": f"House {data.get('house_occupied', '—')}",
                        "Houses Signified": ", ".join(houses_with_grades) if houses_with_grades else "—",
                    })
                st.dataframe(pd.DataFrame(p_rows), use_container_width=True, hide_index=True)

    # ── TAB 5: Dasha Timeline ──────────────────
    with tab_dasha:
        if show_dasha:
            st.markdown("### 🌀 Vimshottari Dasha Timeline")
            today_date = datetime.date.today()
            tab_unified, tab_maha, tab_antar, tab_prat = st.tabs([
                "🌟 Unified View",
                "Mahadasha (Major)",
                "Antardasha (Sub)",
                "Pratyantardasha (Sub-Sub)",
            ])

            with tab_unified:
                cur_m, cur_a, cur_p = find_current_dasha(chart.dashas, today_date)

                # Active Triad progress cards
                u_cols = st.columns(3)
                triad_cards = [
                    ("Mahadasha (Major)", cur_m, cur_m.planet if cur_m else "—"),
                    ("Antardasha (Sub)", cur_a, cur_a.planet.split(" / ")[1] if (cur_a and " / " in cur_a.planet) else "—"),
                    ("Pratyantardasha (Sub-Sub)", cur_p, cur_p.planet.split(" / ")[2] if (cur_p and " / " in cur_p.planet) else "—"),
                ]
                for ucol, (lvl_lbl, d_obj, lord_n) in zip(u_cols, triad_cards):
                    with ucol:
                        if d_obj:
                            ds = datetime.datetime.strptime(d_obj.start_date, "%d-%m-%Y").date()
                            de = datetime.datetime.strptime(d_obj.end_date, "%d-%m-%Y").date()
                            total_d = max(1, (de - ds).days)
                            elapsed_d = min(total_d, max(0, (today_date - ds).days))
                            rem_d = max(0, (de - today_date).days)
                            pct = elapsed_d / total_d
                            ucol.markdown(
                                f"""
                                <div class="metric-box" style="margin-bottom:0.35rem;">
                                    <div class="metric-label">{lvl_lbl}</div>
                                    <div class="metric-value">{PLANET_SYMBOLS.get(lord_n,'')} {lord_n}</div>
                                    <div class="metric-label" style="margin-top:0.2rem;">{d_obj.start_date} → {d_obj.end_date} · {rem_d}d left</div>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )
                            st.progress(pct, text=f"{pct*100:.0f}% complete")
                        else:
                            ucol.markdown(
                                f"""
                                <div class="metric-box">
                                    <div class="metric-label">{lvl_lbl}</div>
                                    <div class="metric-value">—</div>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )

                st.markdown("")
                unified_scope = st.radio(
                    "Show Periods:",
                    ["Active & Nearby (±1 yr)", "Current Mahadasha", "All Periods"],
                    horizontal=True,
                    key="dasha_unified_scope",
                )

                active_maha_name = cur_m.planet if cur_m else ""
                unified_items = []
                for d in chart.dashas:
                    start = datetime.datetime.strptime(d.start_date, "%d-%m-%Y").date()
                    end   = datetime.datetime.strptime(d.end_date,   "%d-%m-%Y").date()
                    is_cur = start <= today_date <= end
                    parts = d.planet.split(" / ")
                    maha_n = parts[0]
                    antar_n = parts[1] if len(parts) > 1 else ""
                    prat_n = parts[2] if len(parts) > 2 else ""

                    if unified_scope == "Active & Nearby (±1 yr)":
                        in_window = is_cur or (
                            start <= today_date + datetime.timedelta(days=365)
                            and end >= today_date - datetime.timedelta(days=365)
                        )
                        if not in_window:
                            continue
                    elif unified_scope == "Current Mahadasha":
                        if active_maha_name and maha_n != active_maha_name:
                            continue

                    days_len = (end - start).days
                    if d.level == 1:
                        lvl_tag = "1 · Maha"
                        dur_str = f"{days_len / 365.25:.1f} yrs"
                    elif d.level == 2:
                        lvl_tag = "2 · Antar"
                        dur_str = f"{days_len / 30.44:.1f} mos"
                    else:
                        lvl_tag = "3 · Prat"
                        dur_str = f"{days_len} days"

                    unified_items.append((
                        start,
                        d.level,
                        {
                            "Level": lvl_tag,
                            "Mahadasha": f"{PLANET_SYMBOLS.get(maha_n,'')} {maha_n}",
                            "Antardasha": f"{PLANET_SYMBOLS.get(antar_n,'')} {antar_n}" if antar_n else "—",
                            "Pratyantardasha": f"{PLANET_SYMBOLS.get(prat_n,'')} {prat_n}" if prat_n else "—",
                            "Start": d.start_date,
                            "End": d.end_date,
                            "Duration": dur_str,
                            "Status": "🟢 ACTIVE NOW" if is_cur else ("⏳ Upcoming" if start > today_date else "✅ Past"),
                        },
                    ))

                unified_items.sort(key=lambda item: (item[0], item[1]))
                unified_rows = [row for _, _, row in unified_items]
                if unified_rows:
                    import html as _html
                    import streamlit.components.v1 as components

                    # Target the tightest active row (Level 3 Prat > Level 2 Antar > Level 1 Maha)
                    target_idx = -1
                    target_lvl = 0
                    for idx, r in enumerate(unified_rows):
                        if "ACTIVE NOW" in r["Status"]:
                            lvl_num = int(r["Level"][0])
                            if lvl_num >= target_lvl:
                                target_lvl = lvl_num
                                target_idx = idx

                    col_order = ["Level", "Mahadasha", "Antardasha", "Pratyantardasha", "Start", "End", "Duration", "Status"]
                    th_html = "".join(f"<th>{_html.escape(c)}</th>" for c in col_order)
                    tr_list = []
                    for idx, r in enumerate(unified_rows):
                        is_active = "ACTIVE NOW" in r["Status"]
                        is_target = idx == target_idx
                        cls = "active-row target-row" if is_target else ("active-row" if is_active else "")
                        rid = ' id="current-dasha-row"' if is_target else ""
                        tds = "".join(f"<td>{_html.escape(str(r[c]))}</td>" for c in col_order)
                        tr_list.append(f'<tr class="{cls}"{rid}>{tds}</tr>')

                    table_html = f"""
                    <!DOCTYPE html>
                    <html>
                    <head>
                    <style>
                        body {{ margin: 0; padding: 0; background: transparent; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #E8E0FF; }}
                        .toolbar {{ display: flex; justify-content: flex-end; margin-bottom: 6px; }}
                        .jump-btn {{
                            background: #2D2D44; color: #C8B6FF; border: 1px solid #7C4DFF88;
                            border-radius: 6px; padding: 4px 10px; font-size: 12px; cursor: pointer;
                        }}
                        .jump-btn:hover {{ background: #3D3D5C; }}
                        .scroll-wrap {{
                            max-height: 410px; overflow-y: auto; overflow-x: auto;
                            border: 1px solid #3A3A5A; border-radius: 8px; background: #0E1117;
                        }}
                        table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
                        thead th {{
                            position: sticky; top: 0; z-index: 2;
                            background: #2D2D44; color: #C8B6FF; text-align: left;
                            padding: 9px 10px; border-bottom: 1px solid #4A4A70; white-space: nowrap;
                        }}
                        tbody td {{
                            padding: 7px 10px; border-bottom: 1px solid #1F2335; white-space: nowrap;
                        }}
                        tbody tr:hover {{ background: #1E2238; }}
                        tbody tr.active-row {{
                            background: #1B3A26; color: #C8F7D6; font-weight: 600;
                        }}
                        tbody tr.target-row {{
                            background: #224D30; box-shadow: inset 4px 0 0 #66BB6A;
                        }}
                    </style>
                    </head>
                    <body>
                        <div class="toolbar">
                            <button class="jump-btn" onclick="jumpToCurrent()">🎯 Jump to Current Dasha</button>
                        </div>
                        <div class="scroll-wrap" id="dasha-scroll">
                            <table>
                                <thead><tr>{th_html}</tr></thead>
                                <tbody>{''.join(tr_list)}</tbody>
                            </table>
                        </div>
                        <script>
                            function jumpToCurrent() {{
                                var wrap = document.getElementById('dasha-scroll');
                                var row = document.getElementById('current-dasha-row');
                                if (wrap && row) {{
                                    var targetTop = row.offsetTop - (wrap.clientHeight / 2) + (row.clientHeight / 2);
                                    wrap.scrollTop = Math.max(0, targetTop);
                                }}
                            }}
                            setTimeout(jumpToCurrent, 60);
                        </script>
                    </body>
                    </html>
                    """
                    components.html(table_html, height=455, scrolling=False)
                else:
                    st.info("No Dasha periods match the selected range.")

            with tab_maha:
                maha_rows = []
                for d in [x for x in chart.dashas if x.level == 1]:
                    start = datetime.datetime.strptime(d.start_date, "%d-%m-%Y").date()
                    end   = datetime.datetime.strptime(d.end_date,   "%d-%m-%Y").date()
                    is_cur = start <= today_date <= end
                    dur    = (end - start).days / 365.25
                    maha_rows.append({
                        "Planet":   f"{PLANET_SYMBOLS.get(d.planet,'')} {d.planet}",
                        "Start":    d.start_date,
                        "End":      d.end_date,
                        "Duration": f"{dur:.1f} yrs",
                        "Status":   "🟢 ACTIVE" if is_cur else ("⏳ Future" if start > today_date else "✅ Past"),
                    })
                st.dataframe(pd.DataFrame(maha_rows), use_container_width=True, hide_index=True)

            with tab_antar:
                antar_rows = []
                for d in [x for x in chart.dashas if x.level == 2]:
                    start  = datetime.datetime.strptime(d.start_date, "%d-%m-%Y").date()
                    end    = datetime.datetime.strptime(d.end_date,   "%d-%m-%Y").date()
                    is_cur = start <= today_date <= end
                    maha_n, antar_n = d.planet.split(" / ")
                    antar_rows.append({
                        "Mahadasha":  f"{PLANET_SYMBOLS.get(maha_n,'')} {maha_n}",
                        "Antardasha": f"{PLANET_SYMBOLS.get(antar_n,'')} {antar_n}",
                        "Start":      d.start_date,
                        "End":        d.end_date,
                        "Status":     "🟢 ACTIVE" if is_cur else ("⏳ Future" if start > today_date else "✅ Past"),
                    })
                st.dataframe(pd.DataFrame(antar_rows), use_container_width=True, hide_index=True)

            with tab_prat:
                prat_rows = []
                for d in [x for x in chart.dashas if x.level == 3]:
                    start  = datetime.datetime.strptime(d.start_date, "%d-%m-%Y").date()
                    end    = datetime.datetime.strptime(d.end_date,   "%d-%m-%Y").date()
                    is_cur = start <= today_date <= end
                    parts = d.planet.split(" / ")
                    maha_n, antar_n, prat_n = parts[0], parts[1], parts[2]

                    # Filter to current antardasha or upcoming within 1 year
                    if is_cur or (start <= today_date + datetime.timedelta(days=365) and end >= today_date - datetime.timedelta(days=180)):
                        dur_days = (end - start).days
                        prat_rows.append({
                            "Mahadasha": f"{PLANET_SYMBOLS.get(maha_n,'')} {maha_n}",
                            "Antardasha": f"{PLANET_SYMBOLS.get(antar_n,'')} {antar_n}",
                            "Pratyantardasha": f"{PLANET_SYMBOLS.get(prat_n,'')} {prat_n}",
                            "Start": d.start_date,
                            "End": d.end_date,
                            "Duration": f"{dur_days} days",
                            "Status": "🟢 ACTIVE NOW" if is_cur else ("⏳ Upcoming" if start > today_date else "✅ Past"),
                        })
                st.dataframe(pd.DataFrame(prat_rows), use_container_width=True, hide_index=True)

    # ── TAB 6: Current Transits (Gochar) ───────
    with tab_transits:
        if show_transits:
            st.markdown("### 🌠 Current Planetary Transits (Gochar)")
            col_tmode, col_tdate, col_touter = st.columns([1.2, 1.2, 1])
            with col_tmode:
                transit_mode = st.radio(
                    "Transit Time:",
                    ["🟢 Live (Now UTC)", "📅 Pick Date"],
                    horizontal=True,
                    key="transit_mode",
                )
            with col_tdate:
                if transit_mode == "📅 Pick Date":
                    chosen_date = st.date_input(
                        "Transit Date (12:00 UTC):",
                        value=datetime.date.today(),
                        key="transit_custom_date",
                    )
                    target_dt = datetime.datetime(
                        chosen_date.year, chosen_date.month, chosen_date.day,
                        12, 0, tzinfo=datetime.timezone.utc,
                    )
                else:
                    target_dt = None
                    st.caption("Showing live sidereal positions (KP Ayanamsa).")
            with col_touter:
                include_outer_t = st.checkbox(
                    "Include Uranus / Neptune / Pluto",
                    value=False,
                    key="transit_include_outers",
                )

            transits = calculate_current_transits(chart, target_dt_utc=target_dt)
            st.caption(
                f"🕒 **{transits['timestamp_utc']}**  ·  "
                f"KP Ayanamsa: `{transits['ayanamsa']:.4f}°`  ·  "
                f"Mapped to **{chart.name}**'s natal Placidus cusps & Moon sign"
            )

            # Major slow-planet highlight cards
            slow_names = ["Jupiter", "Saturn", "Rahu", "Ketu"]
            t_by_name = {tp.name: tp for tp in transits["planets"]}
            scols = st.columns(4)
            for scol, sname in zip(scols, slow_names):
                tp = t_by_name.get(sname)
                if tp:
                    r_tag = " ℞" if tp.is_retrograde else ""
                    mh = transits["moon_houses"].get(sname, "—")
                    scol.markdown(
                        f"""
                        <div class="metric-box">
                            <div class="metric-label">{PLANET_SYMBOLS.get(sname,'')} {sname}{r_tag}</div>
                            <div class="metric-value">{SIGN_SYMBOLS.get(tp.sign,'')} {tp.sign}</div>
                            <div class="metric-label" style="margin-top:0.2rem;">Natal H{tp.house} · Moon H{mh}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            st.markdown("")
            sub_tkundali, sub_tpos, sub_tsignif, sub_tnatal, sub_tcusp, sub_ttransit = st.tabs([
                "💎 Transit Kundali",
                "🪐 Transit Positions",
                "👑 Dasha × Transit",
                "📐 Transit → Natal Planets",
                "🏠 Transit → Natal Cusps",
                "🌐 Transit ↔ Transit",
            ])

            with sub_tkundali:
                transit_chart = build_transit_in_natal_chart(chart, transits)
                tk_sig = calculate_kp_significators(transit_chart)

                st.markdown(
                    f"""
                    <div class="kp-card" style="padding:0.8rem 1.2rem; margin-bottom:0.8rem;">
                        <div style="font-size:0.88rem; color:#4DD0E1; font-weight:bold;">
                            💎 Transit Planets in Natal Cusps Kundali ({transits['timestamp_utc']})
                        </div>
                        <div style="font-size:0.8rem; color:#AAAACC; margin-top:0.2rem;">
                            Fixed <b>Natal Lagna ({chart.lagna_sign}) & Placidus Cusps</b> with live <b>Transiting Planets</b> placed inside each natal house.
                            The 4-fold KP significators below are computed directly from <i>this</i> Kundali.
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                col_tk, col_tk_houses = st.columns([1.15, 1])
                with col_tk:
                    fig_tk = render_north_indian_chart(
                        transit_chart,
                        figsize=7.5,
                        include_outers=include_outer_t,
                        lagna_label="NATAL LAGNA · TRANSITS",
                        accent_color="#4DD0E1",
                        line_color="#00ACC1",
                        planet_color="#80DEEA",
                    )
                    st.pyplot(fig_tk, use_container_width=True)
                    plt.close(fig_tk)

                with col_tk_houses:
                    st.markdown("##### 🏠 Transiting Planets in Natal Houses")
                    tk_hrows = []
                    display_tk = list(transit_chart.planets) + (
                        list(transit_chart.outer_planets) if include_outer_t else []
                    )
                    for h in range(1, 13):
                        c_obj = chart.get_cusp(h)
                        occ = [
                            f"{PLANET_SYMBOLS.get(p.name,'')} {p.name}{p.retro_marker} ({int(p.degree_in_sign)}°)"
                            for p in display_tk if p.house == h
                        ]
                        tk_hrows.append({
                            "House": f"H{h}" + (" (Asc)" if h == 1 else ""),
                            "Natal Sign": f"{SIGN_SYMBOLS.get(c_obj.sign,'')} {c_obj.sign}" if c_obj else "—",
                            "Natal Cusp": c_obj.dms if c_obj else "—",
                            "Cusp Lord": c_obj.sign_lord if c_obj else "—",
                            "Transit Planets Inside": ", ".join(occ) if occ else "—",
                        })
                    st.dataframe(pd.DataFrame(tk_hrows), use_container_width=True, hide_index=True)

                st.markdown("#### 👑 4-Fold KP Significators for This Transit Kundali")
                st.caption(
                    "**Level A:** Transit planet in Star of transit occupant · "
                    "**Level B:** Transit occupant · "
                    "**Level C:** Transit planet in Star of natal cusp lord · "
                    "**Level D:** Natal cusp lord"
                )
                tk_tab_planet, tk_tab_house = st.tabs([
                    "🪐 Planetary Significators",
                    "🏠 House Significators (A, B, C, D)",
                ])

                with tk_tab_planet:
                    tk_ps = tk_sig["planet_significators"]
                    tk_prows = []
                    for tp in transit_chart.planets:
                        pdata = tk_ps.get(tp.name, {})
                        hg = [f"H{h} ({gr})" for h, gr in pdata.get("houses_signified", [])]
                        tk_prows.append({
                            "Planet": f"{PLANET_SYMBOLS.get(tp.name,'')} {tp.name}{tp.retro_marker}",
                            "Transit Sign / Deg": f"{SIGN_SYMBOLS.get(tp.sign,'')} {tp.sign} {tp.dms}",
                            "Transit House": f"Natal H{tp.house}",
                            "Transit Star Lord": tp.star_lord,
                            "Transit Sub Lord": tp.sub_lord,
                            "Houses Signified (A–D)": ", ".join(hg) if hg else "—",
                        })
                    st.dataframe(pd.DataFrame(tk_prows), use_container_width=True, hide_index=True)

                with tk_tab_house:
                    tk_hs = tk_sig["house_significators"]
                    tk_hsrows = []
                    for h in range(1, 13):
                        c_obj = chart.get_cusp(h)
                        info = tk_hs[h]
                        tk_hsrows.append({
                            "House": f"House {h}",
                            "Natal Sign": c_obj.sign if c_obj else "—",
                            "Sub Lord": c_obj.sub_lord if c_obj else "—",
                            "Level A (Star of T.Occ)": ", ".join(info["A"]) if info["A"] else "—",
                            "Level B (T.Occupant)": ", ".join(info["B"]) if info["B"] else "—",
                            "Level C (Star of Lord)": ", ".join(info["C"]) if info["C"] else "—",
                            "Level D (Natal Lord)": ", ".join(info["D"]) if info["D"] else "—",
                        })
                    st.dataframe(pd.DataFrame(tk_hsrows), use_container_width=True, hide_index=True)

            with sub_tpos:
                display_list = list(transits["planets"]) + (
                    list(transits["outer_planets"]) if include_outer_t else []
                )
                t_rows = []
                for tp in display_list:
                    mh = transits["moon_houses"].get(tp.name, "—")
                    t_rows.append({
                        "Planet": f"{PLANET_SYMBOLS.get(tp.name,'')} {tp.name}{tp.retro_marker}",
                        "Sign": f"{SIGN_SYMBOLS.get(tp.sign,'')} {tp.sign}",
                        "Degree": tp.dms,
                        "Natal House": f"House {tp.house}",
                        "From Moon": f"H{mh}",
                        "Nakshatra": tp.nakshatra,
                        "Star Lord": tp.star_lord,
                        "Sub Lord": tp.sub_lord,
                        "Speed (°/d)": f"{tp.speed:+.3f}",
                    })
                st.dataframe(pd.DataFrame(t_rows), use_container_width=True, hide_index=True)

            with sub_tsignif:
                t_sig = calculate_transit_significators(chart, transits)
                dt = t_sig["dasha_triad"]
                st.markdown(
                    f"""
                    <div class="kp-card" style="padding:0.9rem 1.2rem; margin-bottom:0.8rem;">
                        <div style="font-size:0.85rem; color:#C8B6FF; font-weight:bold;">
                            ⚡ KP Rule: Dasha Proposes · Transit Star Lord Delivers · Transit Sub Lord Confirms
                        </div>
                        <div style="font-size:0.82rem; color:#AAAACC; margin-top:0.3rem;">
                            Active Dasha on <b>{transits['date_iso']}</b>:
                            <b>Maha:</b> {dt['maha'] or '—'} ({', '.join(f'H{h}' for h in dt['maha_houses']) or '—'}) &nbsp;·&nbsp;
                            <b>Antar:</b> {dt['antar'] or '—'} ({', '.join(f'H{h}' for h in dt['antar_houses']) or '—'}) &nbsp;·&nbsp;
                            <b>Prat:</b> {dt['prat'] or '—'} ({', '.join(f'H{h}' for h in dt['prat_houses']) or '—'})
                            <br><b>Shared Core (2+ lords):</b> {', '.join(f'H{h}' for h in dt['core_houses']) or '—'} &nbsp;·&nbsp;
                            <b>Peak (All 3 lords):</b> {', '.join(f'H{h}' for h in dt['peak_houses']) or '—'}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                ts_view = st.radio(
                    "View Transit Significators By:",
                    ["🪐 By Transit Planet", "🏠 By House (1–12)"],
                    horizontal=True,
                    key="transit_signif_view",
                )

                if ts_view == "🪐 By Transit Planet":
                    p_sig_rows = []
                    for row in t_sig["by_planet"]:
                        r_tag = " ℞" if row["retro"] else ""
                        sgn_h = ", ".join(f"H{h}" for h in row["sign_lord_houses"]) or "—"
                        sl_h = ", ".join(f"H{h}" for h in row["star_lord_houses"]) or "—"
                        sub_h = ", ".join(f"H{h}" for h in row["sub_lord_houses"]) or "—"
                        own_h = ", ".join(f"H{h}" for h in row["own_natal_houses"]) or "—"
                        m_h = ", ".join(f"H{h}" for h in row["dasha_match_houses"]) or "—"
                        p_sig_rows.append({
                            "Transit Planet": f"{PLANET_SYMBOLS.get(row['planet'],'')} {row['planet']}{r_tag}",
                            "In Natal": f"H{row['natal_house']} ({SIGN_SYMBOLS.get(row['sign'],'')} {row['sign']})",
                            "Sign Lord → Houses": f"{row['sign_lord']}: {sgn_h}",
                            "Star Lord → Houses (Delivery)": f"{row['star_lord']}: {sl_h}",
                            "Sub Lord → Houses (Confirm)": f"{row['sub_lord']}: {sub_h}",
                            "Own Natal": own_h,
                            "Dasha Overlap": m_h,
                            "Agreement": row["agreement"],
                        })
                    st.dataframe(pd.DataFrame(p_sig_rows), use_container_width=True, hide_index=True)
                else:
                    h_sig_rows = []
                    for h in range(1, 13):
                        hd = t_sig["by_house"][h]
                        c_obj = chart.get_cusp(h)
                        h_sig_rows.append({
                            "House": f"House {h}",
                            "Cusp Sub Lord": c_obj.sub_lord if c_obj else "—",
                            "Dasha Active": "🟢 Yes" if hd["dasha_active"] else "—",
                            "Physical Transit": ", ".join(hd["occupying"]) or "—",
                            "Via Star Lord (Strong)": ", ".join(hd["via_star_lord"]) or "—",
                            "Via Sub Lord (Confirm)": ", ".join(hd["via_sub_lord"]) or "—",
                            "Via Sign Lord": ", ".join(hd["via_sign_lord"]) or "—",
                        })
                    st.dataframe(pd.DataFrame(h_sig_rows), use_container_width=True, hide_index=True)

                with st.expander("ℹ️ How to Read KP Transit Significators"):
                    st.markdown("""
- **Sign Lord → Houses:** Background environment the transiting planet moves through.
- **Star Lord → Houses (Delivery):** The **strongest** KP transit trigger — shows which natal houses this planet delivers right now.
- **Sub Lord → Houses (Confirm):** The **final gatekeeper** — confirms whether those house results actually manifest.
- **Dasha Overlap (`🔥 Strong`):** Houses simultaneously signified by the active **Maha / Antar / Pratyantardasha** *and* the transiting planet's **Star Lord + Sub Lord** — prime timing windows for events.
                    """)

            with sub_tnatal:
                import importlib
                import backend.western as _twmod
                if getattr(_twmod, "MATRIX_RENDER_VERSION", 0) < 2:
                    _twmod = importlib.reload(_twmod)

                if "wa_orbs" not in st.session_state:
                    st.session_state.wa_orbs = dict(_twmod.DEFAULT_EXTENDED_ORBS)
                col_tn1, col_tn2 = st.columns([1, 1])
                with col_tn1:
                    tn_inc_nodes = st.checkbox("Include RAH / KET", value=False, key="tn_inc_nodes")
                with col_tn2:
                    tn_inc_outers = st.checkbox("Include URA / NEP / PLU", value=True, key="tn_inc_outers")

                st.caption(f"Transits ({transits['timestamp_utc']}) vs Natal Planets · Rows = Transit, Cols = Natal · Adjust orbs in **📐 Aspects → Orb Settings…**")
                mat_tn = _twmod.compute_western_aspect_matrix(
                    chart, mode="natal_transit", transits=transits,
                    orbs=st.session_state.wa_orbs, include_nodes=tn_inc_nodes, include_outers=tn_inc_outers,
                )
                st.markdown(_twmod.render_aspect_matrix_html(mat_tn, corner_label="T \\ N"), unsafe_allow_html=True)

                with st.expander("📋 Detailed Transit → Natal Planet List"):
                    t_natal = transits["natal_aspects"]
                    if t_natal:
                        an_rows = []
                        for a in t_natal:
                            r_tag = " ℞" if a["transit_retro"] else ""
                            an_rows.append({
                                "Transit Planet": f"{PLANET_SYMBOLS.get(a['transit_planet'],'')} {a['transit_planet']}{r_tag}",
                                "Transit Pos": f"{SIGN_SYMBOLS.get(a['transit_sign'],'')} {a['transit_sign']} {a['transit_dms']}",
                                "Aspect": f"{a['aspect_symbol']} {a['aspect_name']}",
                                "Natal Planet": f"{PLANET_SYMBOLS.get(a['natal_planet'],'')} {a['natal_planet']} (H{a['natal_house']})",
                                "Natal Pos": f"{SIGN_SYMBOLS.get(a['natal_sign'],'')} {a['natal_sign']} {a['natal_dms']}",
                                "Orb": f"{a['orb']:.2f}°",
                                "Nature": a["nature"],
                            })
                        st.dataframe(pd.DataFrame(an_rows), use_container_width=True, hide_index=True)
                    else:
                        st.info("No major transit-to-natal aspects within 3.5° orb on this date.")

            with sub_tcusp:
                import importlib
                import backend.western as _tcmod
                if getattr(_tcmod, "MATRIX_RENDER_VERSION", 0) < 2:
                    _tcmod = importlib.reload(_tcmod)

                if "wa_orbs" not in st.session_state:
                    st.session_state.wa_orbs = dict(_tcmod.DEFAULT_EXTENDED_ORBS)
                col_tc1, col_tc2 = st.columns([1, 1])
                with col_tc1:
                    tc_inc_nodes = st.checkbox("Include RAH / KET", value=False, key="tc_inc_nodes")
                with col_tc2:
                    tc_inc_outers = st.checkbox("Include URA / NEP / PLU", value=True, key="tc_inc_outers")

                st.caption(f"Transits ({transits['timestamp_utc']}) → Natal Placidus House Cusps (ASC..XII) · Adjust orbs in **📐 Aspects → Orb Settings…**")
                mat_tc_tab = _tcmod.compute_western_aspect_matrix(
                    chart, mode="transit_cusp", transits=transits,
                    orbs=st.session_state.wa_orbs, include_nodes=tc_inc_nodes, include_outers=tc_inc_outers,
                )
                st.markdown(_tcmod.render_aspect_matrix_html(mat_tc_tab, corner_label="Transit"), unsafe_allow_html=True)

                with st.expander("📋 Detailed Transit → Natal Cusp List"):
                    t_cusps = transits["cusp_aspects"]
                    if t_cusps:
                        ac_rows = []
                        for a in t_cusps:
                            r_tag = " ℞" if a["transit_retro"] else ""
                            ac_rows.append({
                                "Transit Planet": f"{PLANET_SYMBOLS.get(a['transit_planet'],'')} {a['transit_planet']}{r_tag}",
                                "Transit Pos": f"{SIGN_SYMBOLS.get(a['transit_sign'],'')} {a['transit_sign']} {a['transit_dms']}",
                                "Aspect": f"{a['aspect_symbol']} {a['aspect_name']}",
                                "Natal Cusp": f"House {a['house']} ({a['cusp_sign']} {a['cusp_dms']})",
                                "Cusp Sub Lord": a["cusp_sub_lord"],
                                "Orb": f"{a['orb']:.2f}°",
                                "Nature": a["nature"],
                            })
                        st.dataframe(pd.DataFrame(ac_rows), use_container_width=True, hide_index=True)
                    else:
                        st.info("No major transit-to-cusp aspects within 3.0° orb on this date.")

            with sub_ttransit:
                import importlib
                import backend.western as _ttmod
                if getattr(_ttmod, "MATRIX_RENDER_VERSION", 0) < 2:
                    _ttmod = importlib.reload(_ttmod)

                if "wa_orbs" not in st.session_state:
                    st.session_state.wa_orbs = dict(_ttmod.DEFAULT_EXTENDED_ORBS)
                col_tt1, col_tt2 = st.columns([1, 1])
                with col_tt1:
                    tt_inc_nodes = st.checkbox("Include RAH / KET", value=False, key="tt_inc_nodes")
                with col_tt2:
                    tt_inc_outers = st.checkbox("Include URA / NEP / PLU", value=True, key="tt_inc_outers")

                st.caption(f"Live Transit-to-Transit Aspects ({transits['timestamp_utc']}) · Adjust orbs in **📐 Aspects → Orb Settings…**")
                mat_tt = _ttmod.compute_western_aspect_matrix(
                    chart, mode="transit_transit", transits=transits,
                    orbs=st.session_state.wa_orbs, include_nodes=tt_inc_nodes, include_outers=tt_inc_outers,
                )
                st.markdown(_ttmod.render_aspect_matrix_html(mat_tt, corner_label="Transit"), unsafe_allow_html=True)
        else:
            st.info("Enable **Current Transits (Gochar)** in the sidebar to view live transits.")

    # ── TAB 7: AI Predictions ─────────────────
    with tab_ai:
        from backend.llm_predictor import (
            stream_prediction, get_question_answer,
            build_kp_chart_prompt, get_model_options,
            get_model_description, DEFAULT_MODEL,
        )

        # ── Model selector ──────────────────────
        model_options = get_model_options()           # [(label, model_id), ...]
        model_labels  = [label for label, _ in model_options]
        model_ids     = [mid   for _, mid   in model_options]

        default_idx = model_ids.index(DEFAULT_MODEL) if DEFAULT_MODEL in model_ids else 0

        col_badge, col_selector = st.columns([1, 2])
        with col_selector:
            selected_label = st.selectbox(
                "🤖 Gemini Model",
                options=model_labels,
                index=default_idx,
                key="model_selector",
                help="All models are available on your API key. Pro = smarter, Flash = faster.",
            )
        selected_model_id = model_ids[model_labels.index(selected_label)]
        model_desc = get_model_description(selected_model_id)

        with col_badge:
            st.markdown(f"""
            <div style='padding-top:1.8rem;'>
                <span class="gemini-badge">✨ {selected_label.split("  ")[0].strip()}</span><br>
                <span style='color:#8888BB; font-size:0.75rem;'>{model_desc}</span>
            </div>
            """, unsafe_allow_html=True)

        # Persist selected model in session state
        st.session_state["selected_model"] = selected_model_id

        # ── Rate Limiter & Scheduling Health ──
        from backend.rate_limiter import scheduler

        rpm_limit = scheduler.get_rpm(selected_model_id)
        rpd_limit = scheduler.get_rpd_limit(selected_model_id)
        daily_used = scheduler.get_daily_calls(selected_model_id)
        rem_daily = max(0, rpd_limit - daily_used)
        min_int = scheduler.get_min_interval(selected_model_id)
        calls_window = scheduler.get_calls_in_window(selected_model_id)
        in_cd, rem_cd, cd_reason = scheduler.is_in_cooldown(selected_model_id)

        if daily_used >= rpd_limit:
            quota_badge = f'<span style="background:#EF535022; border:1px solid #EF5350; border-radius:12px; padding:3px 10px; font-size:0.75rem; color:#EF9A9A;">🛑 Daily Limit Reached ({daily_used}/{rpd_limit} RPD) · Auto-failover to backup models active</span>'
        elif in_cd:
            quota_badge = f'<span style="background:#FFA72622; border:1px solid #FFA726; border-radius:12px; padding:3px 10px; font-size:0.75rem; color:#FFB74D;">⏳ Cooldown active ({rem_cd}s remaining) · {daily_used}/{rpd_limit} RPD used</span>'
        else:
            quota_badge = f'<span style="background:#66BB6A22; border:1px solid #66BB6A; border-radius:12px; padding:3px 10px; font-size:0.75rem; color:#A5D6A7;">🟢 Free Tier: {rpm_limit} RPM · {min_int}s Pacing Sleep · {daily_used}/{rpd_limit} RPD Used Today ({rem_daily} left)</span>'

        st.markdown(f"<div style='margin-top:0.4rem; margin-bottom:0.8rem;'>{quota_badge}</div>", unsafe_allow_html=True)

        with st.expander("⏱️ Free Tier Quotas & Multi-Model Scheduling Strategy"):
            st.markdown(r"""
            **Free Tier (Google AI Studio) Pacing & Daily Pool Strategy:**
            * **5 RPM with 12.0s Pacing Sleep:** Google allows 5 requests/min. The scheduler enforces a 12.0s sleep interval between consecutive requests to guarantee you never trigger rate limit errors.
            * **250k TPM Ceiling:** 250,000 tokens/min bandwidth (chart prompts consume ~2-4k tokens, well within limits).
            * **20 RPD per Model + Multi-Model Cascading Pool:** Each model has a separate 20 requests/day cap. When a model reaches 20 requests (e.g. Gemini 3.8 Flash $\rightarrow$ 3.6 Flash $\rightarrow$ 3.1 Flash Lite $\rightarrow$ 3.5 Flash), the scheduler **automatically cascades traffic** to the next available model, giving you **$80\text{--}100\text{ total requests/day}$** for free!
            """)

            # Live Table
            status_list = scheduler.get_status_summary()
            table_rows = []
            for item in status_list:
                m_label = item["model"].replace("models/", "")
                rpd_val = item.get("rpd", 20)
                used_val = item.get("daily_used", 0)
                table_rows.append({
                    "Model": m_label,
                    "RPM Limit": f"{item['rpm']} RPM",
                    "Pacing Sleep": f"{item['min_interval_sec']}s",
                    "Today's Requests": f"{used_val} / {rpd_val} RPD",
                    "Rolling (60s)": f"{item['calls_last_60s']} / {item['rpm']}",
                    "Status": item.get("status_text", "🟢 Ready"),
                })
            st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)

            # Interactive Quota Tuner
            col_t1, col_t2, col_t3 = st.columns([2, 1, 1])
            with col_t1:
                custom_model = st.selectbox("Select Model to Adjust:", [item["model"] for item in status_list], key="custom_rpm_model")
            with col_t2:
                cur_r = scheduler.get_rpm(custom_model)
                new_rpm = st.number_input("RPM Limit:", min_value=1, max_value=2000, value=cur_r, step=1, key="custom_rpm_input")
                if new_rpm != cur_r:
                    scheduler.set_rpm(custom_model, new_rpm)
                    st.success(f"Set {custom_model.split('/')[-1]} to {new_rpm} RPM")
            with col_t3:
                cur_d = scheduler.get_daily_calls(custom_model)
                new_d = st.number_input("Today's Used Calls:", min_value=0, max_value=1000, value=cur_d, step=1, key="custom_daily_input")
                if new_d != cur_d:
                    scheduler.set_daily_calls(custom_model, new_d)
                    st.success(f"Updated daily usage to {new_d}")

        # ── Chain of Thought settings & explanation ──
        col_cot_toggle, col_cot_info = st.columns([1, 2])
        with col_cot_toggle:
            enable_cot = st.toggle(
                "🧠 Chain of Thought (Reasoning Mode)",
                value=True,
                key="enable_cot",
                help="Guides the AI to demonstrate its 5-step KP astrological deduction before providing predictions.",
            )
        with col_cot_info:
            if enable_cot:
                st.caption("🟢 **CoT Active**: The AI explicitly reasons through Houses → Sub-Lords → Occupants → Dashas → Synthesis.")
            else:
                st.caption("⚪ **CoT Inactive**: Direct astrological predictions without displaying intermediate deduction steps.")

        with st.expander("🤔 What is Chain of Thought (CoT) & Why is it Vital for Astrology?"):
            st.markdown("""
### 🧠 What is Chain of Thought (CoT) Prompting?
**Chain of Thought (CoT)** is an AI reasoning architecture where the model is required to generate intermediate logical reasoning steps before providing its final conclusion. Instead of guessing or hallucinating an answer directly, it works through the problem like a human expert.

---

### 🪐 Why CoT is Essential for KP Astrology
Krishnamurti Paddhati (KP) is a rigorous, algorithmic discipline:
* **The Planet Proposes, The Sub-Lord Disposes:** Even if a planet is well-placed, the **Cusp Sub-Lord** is the final authority that allows or denies the event.
* **Multi-House Interplay:** Every life event (marriage, career rise, property purchase) requires simultaneous coordination between multiple houses (e.g. H2, H6, H10, H11 for career).
* **Dasha Activation:** A promise in the chart remains dormant until triggered by the ruling **Mahadasha** and **Antardasha** periods.

When CoT is enabled, Gemini is strictly guided through a **5-step astrological reasoning protocol**:

```
┌─────────────────────────────────────────────────────────────┐
│             KP ASTROLOGICAL REASONING PROTOCOL              │
└──────────────────────────────┬──────────────────────────────┘
                               │
       ┌───────────────────────┼───────────────────────┐
       ▼                       ▼                       ▼
  Step 1: Houses         Step 2: Sub-Lords       Step 3: Occupants
  Map relevant house     Evaluate Cusp Sub-Lords Analyze planetary
  cusps & significators  & their Star Lords      residents & aspects
       │                       │                       │
       └───────────────────────┼───────────────────────┘
                               ▼
                    Step 4: Dasha Activation
                    Correlate running Mahadasha/Antardasha
                               ▼
                    Step 5: KP Synthesis & Verdict
                    Combine evidence into a definitive reading
```

### 🎯 Key Benefits:
1. **Eliminates Generic Horoscopes:** Every sentence stems directly from verified chart degrees, sub-lords, and dasha timings.
2. **Transparent & Auditable:** Astrologers and stakeholders can review the exact logical pathway the AI used.
3. **Higher Precision:** Resolves conflicting planetary signals before giving advice.
            """)

        st.markdown("---")
        st.markdown("### 🤖 AI Astrology Predictions")
        st.markdown(
            f"*AI reads the full KP chart of **{chart.name}** and predicts their future "
            f"using planetary positions, sub-lords, and dasha periods.*"
        )

        if not api_key:
            st.warning("⚠️ Enter your Gemini API key in the sidebar to enable AI predictions.")
        else:
            # ── Prediction type selector ──
            pred_options = {
                "🌟 Full Reading":    "full",
                "👤 Personality":     "personality",
                "💼 Career":          "career",
                "💑 Love & Marriage": "love",
                "🏥 Health":          "health",
                "🌀 Current Dasha":   "dasha",
            }
            selected_type = st.radio(
                "Select focus area:",
                options=list(pred_options.keys()),
                horizontal=True,
                label_visibility="collapsed",
            )
            prediction_key = pred_options[selected_type]
            cache_key = f"{prediction_key}_{enable_cot}"

            st.markdown("---")
            col_predict, col_qa = st.columns([1, 1])

            # ── Helper for clean streaming ──
            def _consume_stream(chunk_gen, status_holder, label, expected_mid):
                for ch in chunk_gen:
                    if ch.startswith("\x00MODEL:") and ch.endswith("\x00"):
                        act_mid = ch[7:-1]
                        if act_mid != expected_mid:
                            status_holder.warning(
                                f"⚡ Switched to **{act_mid.split('/')[-1]}** (primary busy)"
                            )
                        continue
                    yield ch

            # ── Generate Prediction ──
            with col_predict:
                st.markdown(f"**{selected_type}** {'(with CoT 🧠)' if enable_cot else ''}")
                predict_btn = st.button(
                    "🔮 Generate Prediction",
                    type="primary",
                    use_container_width=True,
                    key="predict_btn",
                )

                if predict_btn:
                    status_box = st.empty()
                    cot_badge_text = " + Chain of Thought 🧠" if enable_cot else ""
                    status_box.markdown(f"""
                    <div class="gemini-badge">🌀 {selected_label.split("  ")[0].strip()}{cot_badge_text} is reading the stars...</div>
                    """, unsafe_allow_html=True)

                    try:
                        raw_stream = stream_prediction(
                            chart, api_key, prediction_key,
                            model=selected_model_id,
                            chain_of_thought=enable_cot,
                        )
                        with st.container(border=True):
                            full_text = st.write_stream(
                                _consume_stream(raw_stream, status_box, selected_label, selected_model_id)
                            )
                        status_box.empty()
                        st.session_state.ai_output[cache_key] = full_text

                    except Exception as e:
                        err = str(e)
                        if "nodename nor servname" in err.lower() or "connecterror" in err.lower() or "nameresolutionerror" in err.lower() or "errno 8" in err.lower():
                            st.error("🌐 Network / DNS Error: Could not reach Google's Gemini API (`generativelanguage.googleapis.com`).")
                            st.info("💡 Check your internet connection, VPN/firewall, or restart the Streamlit server if your network changed after startup.")
                        elif "503" in err or "UNAVAILABLE" in err or "high demand" in err.lower():
                            st.error("⏳ All models are temporarily overloaded. Please wait 10–20 seconds and try again.")
                        else:
                            st.error(f"❌ Error: {e}")
                            st.info("💡 Check your API key and try again.")

                # Show previously generated output if it exists
                elif cache_key in st.session_state.ai_output:
                    with st.container(border=True):
                        st.markdown(st.session_state.ai_output[cache_key])
                else:
                    st.info("👆 Click **Generate Prediction** to get your AI reading.")

            # ── Q&A ──
            with col_qa:
                st.markdown(f"**💬 Ask the Stars a Question** {'(with CoT 🧠)' if enable_cot else ''}")
                user_question = st.text_area(
                    "Your question:",
                    placeholder="e.g. When will I get married? Will I get a promotion this year?",
                    height=100,
                    label_visibility="collapsed",
                    key="qa_question",
                )
                ask_btn = st.button("🔮 Ask", use_container_width=True, key="ask_btn")

                if ask_btn and user_question.strip():
                    qa_status = st.empty()
                    cot_qa_badge = " + CoT 🧠" if enable_cot else ""
                    qa_status.markdown(f"""<div class="gemini-badge">🌀 Reading the stars{cot_qa_badge}...</div>""", unsafe_allow_html=True)
                    try:
                        raw_qa_stream = get_question_answer(
                            chart, api_key, user_question,
                            model=selected_model_id,
                            chain_of_thought=enable_cot,
                        )
                        with st.container(border=True):
                            qa_text = st.write_stream(
                                _consume_stream(raw_qa_stream, qa_status, selected_label, selected_model_id)
                            )
                        qa_status.empty()
                        st.session_state.qa_output = qa_text

                    except Exception as e:
                        err = str(e)
                        if "nodename nor servname" in err.lower() or "connecterror" in err.lower() or "nameresolutionerror" in err.lower() or "errno 8" in err.lower():
                            st.error("🌐 Network / DNS Error: Could not reach Google's Gemini API (`generativelanguage.googleapis.com`).")
                            st.info("💡 Check your internet connection, VPN/firewall, or restart the Streamlit server if your network changed after startup.")
                        elif "503" in err or "UNAVAILABLE" in err or "high demand" in err.lower():
                            st.error("⏳ All models are temporarily overloaded. Please wait 10–20 seconds and try again.")
                        else:
                            st.error(f"❌ Error: {e}")

                elif not ask_btn and st.session_state.qa_output:
                    with st.container(border=True):
                        st.markdown(st.session_state.qa_output)
                elif not ask_btn:
                    st.info("💬 Type a question and click **Ask**.")

            # ── Prompt preview ──
            cot_label_suffix = " (with CoT reasoning)" if enable_cot else ""
            with st.expander(f"📋 See prompt sent to {selected_label.split('  ')[0].strip()}{cot_label_suffix}"):
                st.code(build_kp_chart_prompt(chart, prediction_key, chain_of_thought=enable_cot), language="text")

    # ── About ──
    with st.expander("ℹ️ About KP Astrology System"):
        st.markdown("""
| Concept | Description |
|---|---|
| **KP Ayanamsa** | ~23.9° sidereal correction |
| **Placidus Cusps** | Unequal houses based on birth time & latitude |
| **Star Lord** | Nakshatra lord — shows *nature* of result |
| **Sub Lord** | Final decision-maker for each degree |
| **Dasha** | Vimshottari 120-year planetary period cycle |

*Calculations use [pyswisseph](https://pypi.org/project/pyswisseph/). AI uses [Gemini](https://ai.google.dev/).*
        """)

st.markdown("""
<div style='text-align:center; color:#444466; font-size:0.75rem; padding:2rem 0 1rem;'>
    KP Astrology Chart App · Python + Streamlit + pyswisseph + Gemini AI<br>
    <i>For educational and research purposes.</i>
</div>
""", unsafe_allow_html=True)
