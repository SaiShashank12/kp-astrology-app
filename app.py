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

    st.markdown("### 👥 Saved Profiles")
    from backend.profile_store import (
        load_profiles, upsert_profile, delete_profile,
        save_profiles, export_profiles_json, import_profiles_json,
        DEFAULT_SEED_PROFILE,
    )
    import hashlib as _hashlib

    if "profiles" not in st.session_state:
        st.session_state.profiles = load_profiles()

    # Apply any pending selection reset before instantiating the selectbox widget
    if st.session_state.pop("_reset_profile_select", False):
        st.session_state.selected_profile_name = "(Custom / New)"

    # Initialize Birth Details widget state once from the default seed profile
    for _k, _v in DEFAULT_SEED_PROFILE.items():
        if f"pf_{_k}" not in st.session_state:
            st.session_state[f"pf_{_k}"] = _v

    _pf_flash = st.session_state.pop("_profile_flash", None)
    if _pf_flash:
        st.success(_pf_flash)

    _profile_names = sorted(st.session_state.profiles.keys(), key=lambda s: s.lower())
    _profile_options = ["(Custom / New)"] + _profile_names

    def _apply_selected_profile():
        sel = st.session_state.get("selected_profile_name", "(Custom / New)")
        prof = st.session_state.profiles.get(sel)
        if prof:
            st.session_state.pf_name = prof["name"]
            st.session_state.pf_day = int(prof["day"])
            st.session_state.pf_month = int(prof["month"])
            st.session_state.pf_year = int(prof["year"])
            st.session_state.pf_hour = int(prof["hour"])
            st.session_state.pf_minute = int(prof["minute"])
            st.session_state.pf_city = prof["city"]

    selected_profile = st.selectbox(
        "Load Profile",
        options=_profile_options,
        index=0,
        key="selected_profile_name",
        on_change=_apply_selected_profile,
        help="Pick a saved person to auto-fill their birth date, time, and city.",
    )

    col_psave, col_pdel = st.columns(2)
    with col_psave:
        save_prof_btn = st.button("💾 Save", use_container_width=True, key="save_profile_btn")
    with col_pdel:
        del_prof_btn = st.button(
            "🗑️ Delete",
            use_container_width=True,
            disabled=(selected_profile == "(Custom / New)"),
            key="delete_profile_btn",
        )

    with st.expander("📦 Backup (Export / Import)"):
        st.download_button(
            "⬇️ Download profiles.json",
            data=export_profiles_json(st.session_state.profiles),
            file_name="profiles.json",
            mime="application/json",
            use_container_width=True,
            key="download_profiles_btn",
        )
        uploaded_profiles = st.file_uploader(
            "Upload profiles.json",
            type=["json"],
            key="upload_profiles_file",
            label_visibility="collapsed",
        )
        if uploaded_profiles is not None:
            raw = uploaded_profiles.getvalue()
            sig = _hashlib.sha256(raw).hexdigest()
            if st.session_state.get("_last_imported_profiles_sig") != sig:
                try:
                    imported = import_profiles_json(raw)
                    merged = dict(st.session_state.profiles)
                    merged.update(imported)
                    st.session_state.profiles = merged
                    try:
                        save_profiles(merged)
                    except OSError:
                        pass
                    st.session_state["_last_imported_profiles_sig"] = sig
                    st.success(f"Imported {len(imported)} profile(s).")
                    st.rerun()
                except Exception as imp_err:
                    st.error(f"Import failed: {imp_err}")
        st.caption("Local `profiles.json` persists on your computer. On Streamlit Cloud, download a backup before rebooting.")

    st.markdown("---")
    st.markdown("### 👤 Birth Details")
    name = st.text_input("Full Name", key="pf_name", placeholder="Enter name...")

    col_d, col_m, col_y = st.columns(3)
    with col_d:
        day   = st.number_input("Day",   min_value=1,    max_value=31,   key="pf_day")
    with col_m:
        month = st.number_input("Month", min_value=1,    max_value=12,   key="pf_month")
    with col_y:
        year  = st.number_input("Year",  min_value=1800, max_value=2100, key="pf_year")

    col_h, col_min = st.columns(2)
    with col_h:
        hour   = st.number_input("Hour (24h)", min_value=0, max_value=23, key="pf_hour")
    with col_min:
        minute = st.number_input("Minute",     min_value=0, max_value=59, key="pf_minute")

    city = st.text_input("Birth City", key="pf_city", placeholder="City, Country...")

    if save_prof_btn:
        try:
            st.session_state.profiles = upsert_profile(
                st.session_state.profiles,
                name=name,
                day=int(day),
                month=int(month),
                year=int(year),
                hour=int(hour),
                minute=int(minute),
                city=city,
            )
            st.session_state._profile_flash = f"Saved **{name.strip()}**!"
            st.rerun()
        except Exception as pf_err:
            st.error(f"❌ {pf_err}")

    if del_prof_btn and selected_profile != "(Custom / New)":
        st.session_state.profiles = delete_profile(st.session_state.profiles, selected_profile)
        st.session_state._reset_profile_select = True
        st.session_state._profile_flash = f"Deleted **{selected_profile}**."
        st.rerun()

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
    show_planets = st.checkbox("Planetary Table",                 value=True)
    show_cusps   = st.checkbox("House Cusps",                     value=True)
    show_signif  = st.checkbox("KP Significators (A, B, C, D)",   value=True)
    show_dasha   = st.checkbox("Dasha Timeline",                  value=True)
    show_gochar  = st.checkbox("Gochar & Aspects (Transit + Matrix)", value=True)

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
    tab_chart, tab_planets, tab_cusps, tab_signif, tab_dasha, tab_gochar, tab_ai = st.tabs([
        "🎯 Birth Charts",
        "🪐 Planets",
        "🏠 House Cusps",
        "👑 KP Significators",
        "🌀 Dashas",
        "🌠 Gochar & Aspects",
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
                        "Sign": f"{SIGN_SYMBOLS.get(c_obj.sign, '')} {c_obj.sign}".strip() if c_obj else "—",
                        "Degree": c_obj.dms if c_obj else "—",
                        "Sign Lord": c_obj.sign_lord if c_obj else "—",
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
                        "Planet": f"{PLANET_SYMBOLS.get(p.name, '')} {p.name}{p.retro_marker}".strip(),
                        "Sign": f"{SIGN_SYMBOLS.get(p.sign, '')} {p.sign}".strip(),
                        "Degree": p.dms,
                        "Sign Lord": p.sign_lord,
                        "Star Lord": data.get("star_lord", "—"),
                        "Sub Lord": p.sub_lord,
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

    # ── TAB 6: Gochar & Aspects (Merged KP Transits + Western Aspects) ──
    with tab_gochar:
        if show_gochar:
            st.markdown("### 🌠 Gochar & Aspects — Transits × KP Geometry")
            st.caption("Unified KP timing hub: live **Gochar transits**, **Transit-in-Natal-Cusps Kundali**, **Dasha × Transit significators**, and **full-width color-coded Aspect Matrices**.")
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
                        format="DD/MM/YYYY",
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
            sub_tkundali, sub_hsummary, sub_4level, sub_beta, sub_tsignif, sub_tpos, sub_matrix = st.tabs([
                "💎 Transit Kundali",
                "🏠 House Summary",
                "🧬 4-Level Chain",
                "🧪 Beta: House UI",
                "👑 Dasha × Transit",
                "🪐 Transit Positions",
                "📊 Aspect Matrix",
            ])

            with sub_tkundali:
                # Keep tk_sig aligned with top Gochar selector for House Summary / Beta tabs
                transit_chart = build_transit_in_natal_chart(chart, transits)
                tk_sig = calculate_kp_significators(transit_chart)

                # Lock the top Kundali strictly to Live Current Transit (Now UTC)
                live_transits_now = transits if target_dt is None else calculate_current_transits(chart, target_dt_utc=None)
                live_tk_chart = transit_chart if target_dt is None else build_transit_in_natal_chart(chart, live_transits_now)
                live_tk_sig = tk_sig if target_dt is None else calculate_kp_significators(live_tk_chart)

                st.markdown(
                    f"""
                    <div class="kp-card" style="padding:0.8rem 1.2rem; margin-bottom:0.8rem;">
                        <div style="font-size:0.88rem; color:#4DD0E1; font-weight:bold;">
                            🟢 Current Live Transit Planets in Natal Cusps Kundali ({live_transits_now['timestamp_utc']})
                        </div>
                        <div style="font-size:0.8rem; color:#AAAACC; margin-top:0.2rem;">
                            Fixed <b>Natal Lagna ({chart.lagna_sign}) & Placidus Cusps</b> with <b>Live (Now UTC) Transiting Planets</b> placed inside each natal house.
                            The 4-fold KP significators below are computed directly from <i>this</i> Kundali.
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                col_tk, col_tk_houses = st.columns([1.15, 1])
                with col_tk:
                    fig_tk = render_north_indian_chart(
                        live_tk_chart,
                        figsize=7.5,
                        include_outers=include_outer_t,
                        lagna_label="LIVE TRANSITS (NOW UTC)",
                        accent_color="#4DD0E1",
                        line_color="#00ACC1",
                        planet_color="#80DEEA",
                    )
                    st.pyplot(fig_tk, use_container_width=True)
                    plt.close(fig_tk)

                with col_tk_houses:
                    st.markdown("##### 🏠 Current Transiting Planets in Natal Houses")
                    tk_hrows = []
                    display_tk = list(live_tk_chart.planets) + (
                        list(live_tk_chart.outer_planets) if include_outer_t else []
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
                    tk_ps = live_tk_sig["planet_significators"]
                    tk_prows = []
                    for tp in live_tk_chart.planets:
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
                    tk_hs = live_tk_sig["house_significators"]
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

            with sub_hsummary:
                st.markdown("#### 🏠 House Summary: Sub Lord's Natal vs Transit vs Future Significators")
                col_fdate, col_fnote = st.columns([1, 2.2])
                with col_fdate:
                    future_date = st.date_input(
                        "🔮 Future Transit Date (12:00 UTC):",
                        value=datetime.date.today() + datetime.timedelta(days=30),
                        format="DD/MM/YYYY",
                        key="house_summary_future_date",
                    )

                def _hs_rel(a: int, h_num: int) -> int:
                    """True KP relative house: which house is natal house h_num when House a = 1st."""
                    return ((h_num - a) % 12) + 1

                future_dt = datetime.datetime(
                    future_date.year, future_date.month, future_date.day,
                    12, 0, tzinfo=datetime.timezone.utc,
                )
                future_transits = calculate_current_transits(chart, target_dt_utc=future_dt)
                future_chart = build_transit_in_natal_chart(chart, future_transits)
                future_ps = calculate_kp_significators(future_chart)["planet_significators"]

                with col_fnote:
                    st.caption(
                        f"**Natal** · **Transit** (`{transits['timestamp_utc']}`) · **Future** (`{future_date.strftime('%d/%m/%Y')} 12:00 UTC`)\n"
                        "Compact **5-column** view (KP priority **A → B → C → D**). Top line = houses **`H`**, bottom line = rotated **`(R)`** (`R = ((H − House) mod 12) + 1`, omitted on ①). "
                        "Hover any cell for exact **A–D grades**."
                    )

                natal_ps = calculate_kp_significators(chart)["planet_significators"]
                transit_ps = tk_sig["planet_significators"]
                future_col_label = f"Future · {future_date.strftime('%d/%m/%Y')}"

                _kp_rank = {"A": 0, "B": 1, "C": 2, "D": 3}

                def _kp_priority_key(item):
                    hn, gr = item
                    best = min((_kp_rank.get(ch, 9) for ch in gr), default=9)
                    return (best, -len(gr), hn)

                import html as _hs_html
                import streamlit.components.v1 as _hs_comp

                _hs_circled = {
                    1: "①", 2: "②", 3: "③", 4: "④", 5: "⑤", 6: "⑥",
                    7: "⑦", 8: "⑧", 9: "⑨", 10: "⑩", 11: "⑪", 12: "⑫",
                }
                _hs_ref_d = datetime.date.fromisoformat(transits["date_iso"]) if transits.get("date_iso") else datetime.date.today()
                _hm, _ha, _hp = find_current_dasha(chart.dashas, _hs_ref_d)
                _hs_dasha_tags = {}
                if _hm:
                    _hs_dasha_tags.setdefault(_hm.planet, []).append("M")
                if _ha and " / " in _ha.planet:
                    _hs_dasha_tags.setdefault(_ha.planet.split(" / ")[1], []).append("A")
                if _hp and " / " in _hp.planet:
                    _hs_dasha_tags.setdefault(_hp.planet.split(" / ")[2], []).append("P")

                def _hs_cell_html(hg_list, ref_house: int, label: str, sub_lord: str, natal_set=None, prev_set=None) -> str:
                    if not hg_list:
                        return '<td class="hs-num"><div class="hs-raw">—</div></td>'
                    ordered = sorted(hg_list, key=_kp_priority_key)
                    raw_spans = []
                    rot_spans = []
                    for hn, _ in ordered:
                        if natal_set is not None and hn in natal_set:
                            cls = "n-hit"
                        elif prev_set is not None and hn not in prev_set:
                            cls = "n-new"
                        else:
                            cls = "n-base"
                        raw_spans.append(f'<span class="{cls}">{hn}</span>')
                        if ref_house > 1:
                            rot_spans.append(f'<span class="{cls}">{_hs_rel(ref_house, hn)}</span>')
                    detail = ", ".join(f"{hn}({gr})" for hn, gr in ordered)
                    tip = _hs_html.escape(f"{label} · {sub_lord} | A–D: {detail}")
                    rot_line = f'<div class="hs-rot">({" ".join(rot_spans)})</div>' if ref_house > 1 else ""
                    return (
                        f'<td class="hs-num" title="{tip}">'
                        f'<div class="hs-raw">{" ".join(raw_spans)}</div>'
                        f'{rot_line}'
                        f'</td>'
                    )

                _hs_trs = []
                for h in range(1, 13):
                    c_obj = chart.get_cusp(h)
                    sub_lord = c_obj.sub_lord if c_obj else ""
                    natal_hg = natal_ps.get(sub_lord, {}).get("houses_signified", [])
                    transit_hg = transit_ps.get(sub_lord, {}).get("houses_signified", [])
                    future_hg = future_ps.get(sub_lord, {}).get("houses_signified", [])
                    n_set = {hn for hn, _ in natal_hg}
                    t_set = {hn for hn, _ in transit_hg}
                    sign_sym = SIGN_SYMBOLS.get(c_obj.sign, "") if c_obj else ""
                    sign_txt = f"{sign_sym} {c_obj.sign} · {c_obj.dms}".strip() if c_obj else "—"
                    h_tag = " · Asc" if h == 1 else ""
                    d_tags = _hs_dasha_tags.get(sub_lord, [])
                    d_badge = (
                        f'<span class="hs-dtag">{"/".join(d_tags)}</span>' if d_tags else ""
                    )
                    _hs_trs.append(
                        f'<tr onclick="this.classList.toggle(\'selected\')">'
                        f'<td class="hs-hcell">'
                        f'<div class="hs-htop"><span class="hs-hnum">{_hs_circled[h]}</span> House {h}{h_tag}</div>'
                        f'<div class="hs-hsub">{_hs_html.escape(sign_txt)}</div>'
                        f'</td>'
                        f'<td class="hs-slcell"><span class="hs-sl">{_hs_html.escape(sub_lord or "—")}</span>{d_badge}</td>'
                        f'{_hs_cell_html(natal_hg, h, "Natal", sub_lord)}'
                        f'{_hs_cell_html(transit_hg, h, "Transit", sub_lord, natal_set=n_set)}'
                        f'{_hs_cell_html(future_hg, h, future_col_label, sub_lord, natal_set=n_set, prev_set=t_set)}'
                        f'</tr>'
                    )

                _hs_html_doc = f"""<!DOCTYPE html>
<html>
<head>
<style>
    body {{
        margin: 0; padding: 0; background: transparent;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        color: #E8E0FF;
    }}
    .hs-bar {{
        display: flex; justify-content: space-between; align-items: center;
        flex-wrap: wrap; gap: 6px;
        margin-bottom: 6px; font-size: 11.5px; color: #9EA4C8;
    }}
    .hs-legend {{ display: flex; gap: 10px; align-items: center; }}
    .lg-hit {{ color: #7EE7A8; font-weight: 600; }}
    .lg-new {{ color: #80DEEA; font-weight: 600; }}
    .hs-clear {{
        background: #2D2D44; color: #C8B6FF; border: 1px solid #7C4DFF77;
        border-radius: 6px; padding: 3px 10px; font-size: 11.5px; cursor: pointer;
    }}
    .hs-clear:hover {{ background: #3D3D5C; }}
    .hs-wrap {{
        border: 1px solid #3A3A5A; border-radius: 10px;
        background: #0E1117; overflow: hidden;
    }}
    table {{ border-collapse: collapse; width: 100%; table-layout: fixed; }}
    thead th {{
        background: #25253B; color: #D8CCFF; text-align: left;
        padding: 10px 10px; border-bottom: 2px solid #4A4A70;
        font-weight: 700; font-size: 12.5px;
    }}
    thead th.col-h {{ width: 23%; }}
    thead th.col-sl {{ width: 14%; }}
    thead th.col-n {{ width: 21%; border-top: 3px solid #7C4DFF; }}
    thead th.col-t {{ width: 21%; border-top: 3px solid #26C6DA; }}
    thead th.col-f {{ width: 21%; border-top: 3px solid #FFB300; }}
    .th-sub {{
        display: block; font-size: 10px; font-weight: 500;
        color: #9FA8DA; margin-top: 1px;
    }}
    tbody tr {{ cursor: pointer; transition: background 0.12s ease; }}
    tbody tr:nth-child(even) {{ background: #121521; }}
    tbody tr:hover {{
        background: #27214A !important;
        box-shadow: inset 3px 0 0 #9575CD;
    }}
    tbody tr.selected {{
        background: #3B2F12 !important;
        box-shadow: inset 4px 0 0 #FFB300;
    }}
    tbody tr.selected:hover {{ background: #4A3B17 !important; }}
    tbody tr.selected .hs-raw span {{ color: #FFF3C4 !important; }}
    tbody tr.selected .hs-rot span {{ color: #FFD54F !important; }}
    td {{
        padding: 8px 10px; border-bottom: 1px solid #1F2335;
        vertical-align: middle;
    }}
    td.hs-hcell {{ border-right: 1px solid #1A1E30; }}
    .hs-htop {{ font-size: 13px; font-weight: 700; color: #F0EAFF; display: flex; align-items: center; gap: 5px; }}
    .hs-hnum {{ font-size: 16px; color: #C8B6FF; }}
    .hs-hsub {{ font-size: 11px; color: #9098BE; margin-top: 2px; }}
    td.hs-slcell {{ border-right: 1px solid #1A1E30; }}
    .hs-sl {{ font-size: 13px; font-weight: 700; color: #E2DCFF; }}
    .hs-dtag {{
        display: inline-block; margin-left: 5px; padding: 1px 5px;
        border-radius: 4px; font-size: 9.5px; font-weight: 700;
        background: #FFB3002E; color: #FFD54F; border: 1px solid #FFB30066;
        vertical-align: middle;
    }}
    td.hs-num {{ border-right: 1px solid #1A1E30; }}
    td.hs-num:last-child {{ border-right: none; }}
    .hs-raw {{
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-size: 13px; font-weight: 600; letter-spacing: 0.3px; line-height: 1.35;
    }}
    .hs-rot {{
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-size: 11.5px; color: #B8A9E8; margin-top: 2px; letter-spacing: 0.25px; line-height: 1.3;
    }}
    .hs-raw .n-base {{ color: #EEF1FF; }}
    .hs-raw .n-hit {{ color: #7EE7A8; }}
    .hs-raw .n-new {{ color: #80DEEA; }}
    .hs-rot .n-base {{ color: #B8A9E8; }}
    .hs-rot .n-hit {{ color: #66BB8A; }}
    .hs-rot .n-new {{ color: #5BBAD0; }}
</style>
</head>
<body>
    <div class="hs-bar">
        <div class="hs-legend">
            <span>Hover row / cell for <b>A–D grades</b> · <b>Click row</b> to pin</span>
            <span class="lg-hit">● Matches Natal</span>
            <span class="lg-new">● New in Future</span>
        </div>
        <button class="hs-clear" onclick="document.querySelectorAll('tbody tr.selected').forEach(r => r.classList.remove('selected'))">Clear Highlights</button>
    </div>
    <div class="hs-wrap">
        <table>
            <thead>
                <tr>
                    <th class="col-h">House<span class="th-sub">Sign · Degree</span></th>
                    <th class="col-sl">Sub Lord<span class="th-sub">M/A/P = Dasha</span></th>
                    <th class="col-n">Natal<span class="th-sub">H top · (R) below</span></th>
                    <th class="col-t">Transit<span class="th-sub">Live / Selected Gochar</span></th>
                    <th class="col-f">{_hs_html.escape(future_col_label)}<span class="th-sub">12:00 UTC</span></th>
                </tr>
            </thead>
            <tbody>{''.join(_hs_trs)}</tbody>
        </table>
    </div>
</body>
</html>"""
                _hs_comp.html(_hs_html_doc, height=790, scrolling=True)

            with sub_4level:
                st.markdown("#### 🧬 4-Level KP Significator Chain (House-by-House)")
                c4_src, c4_role, c4_fcol = st.columns([1.15, 1.15, 0.95])
                with c4_src:
                    chain_source = st.radio(
                        "Source Chart:",
                        ["Natal", "Transit", "Future"],
                        horizontal=True,
                        key="chain_4l_source",
                    )
                with c4_role:
                    cusp_role = st.radio(
                        "Level 1 (Cusp Planet):",
                        ["Sub Lord", "Star Lord", "Sign Lord"],
                        horizontal=True,
                        key="chain_4l_role",
                    )
                with c4_fcol:
                    if chain_source == "Future":
                        c4_future_date = st.date_input(
                            "🔮 Future Date (12:00 UTC):",
                            value=future_date,
                            format="DD/MM/YYYY",
                            key="chain_4l_future_date",
                        )
                    else:
                        c4_future_date = future_date

                if chain_source == "Natal":
                    _c4_chart = chart
                    _c4_ps = natal_ps
                    _c4_src_label = f"Natal ({chart.name})"
                elif chain_source == "Transit":
                    _c4_chart = transit_chart
                    _c4_ps = transit_ps
                    _c4_src_label = f"Transit ({transits['timestamp_utc']})"
                else:
                    if c4_future_date == future_date:
                        _c4_chart = future_chart
                        _c4_ps = future_ps
                    else:
                        _c4_fdt = datetime.datetime(
                            c4_future_date.year, c4_future_date.month, c4_future_date.day,
                            12, 0, tzinfo=datetime.timezone.utc,
                        )
                        _c4_ft = calculate_current_transits(chart, target_dt_utc=_c4_fdt)
                        _c4_chart = build_transit_in_natal_chart(chart, _c4_ft)
                        _c4_ps = calculate_kp_significators(_c4_chart)["planet_significators"]
                    _c4_src_label = f"Future ({c4_future_date.strftime('%d/%m/%Y')} 12:00 UTC)"

                st.caption(
                    f"**{_c4_src_label}** · For each natal house **①–⑫**: "
                    f"**Level 1** = Cusp **{cusp_role}** (`P`) → "
                    "**Level 2** = `P`'s **Star Lord** → "
                    "**Level 3** = `P`'s **Sub Lord** → "
                    "**Level 4** = Level 3's **Star Lord**.  \n"
                    "Top line = KP-priority signified houses (**A → B → C → D**). "
                    "Bottom line in parentheses = **`(R)`** rotated relative to that row's House (`R = ((H − House) mod 12) + 1`, omitted on ① where `R = H`). "
                    "Hover any cell for its A/B/C/D grades."
                )

                _circled_nums = {
                    1: "①", 2: "②", 3: "③", 4: "④", 5: "⑤", 6: "⑥",
                    7: "⑦", 8: "⑧", 9: "⑨", 10: "⑩", 11: "⑪", 12: "⑫",
                }
                _short_pname = {
                    "Sun": "Sun", "Moon": "Moon", "Mars": "Mars",
                    "Mercury": "Merc", "Jupiter": "Jup", "Venus": "Ven",
                    "Saturn": "Sat", "Rahu": "Rahu", "Ketu": "Ket",
                }

                def _get_cusp_role_planet(c_obj, role: str) -> str:
                    if not c_obj:
                        return ""
                    if role == "Sign Lord":
                        return c_obj.sign_lord
                    if role == "Star Lord":
                        return c_obj.star_lord
                    return c_obj.sub_lord

                def _cell_html_4l(pname: str, ref_house: int, lvl_cls: str) -> str:
                    if not pname:
                        return f'<td class="c4-cell {lvl_cls}"><div class="c4-p">—</div></td>'
                    pdata = _c4_ps.get(pname, {})
                    hg_list = pdata.get("houses_signified", [])
                    ordered = sorted(hg_list, key=_kp_priority_key)
                    raw_str = " ".join(str(hn) for hn, _ in ordered) if ordered else "—"
                    rot_str = " ".join(str(_hs_rel(ref_house, hn)) for hn, _ in ordered) if ordered else ""
                    grade_detail = ", ".join(f"{hn}({gr})" for hn, gr in ordered) if ordered else "none"
                    occ_h = pdata.get("house_occupied", "—")
                    p_obj = _c4_chart.get_planet(pname)
                    sl_info = f" · Star: {p_obj.star_lord} · Sub: {p_obj.sub_lord}" if p_obj else ""
                    tip = _hs_html.escape(f"{pname} (H{occ_h}{sl_info}) | A–D: {grade_detail}")
                    disp = _hs_html.escape(_short_pname.get(pname, pname))
                    rot_div = f'<div class="c4-rot">({_hs_html.escape(rot_str)})</div>' if (ref_house > 1 and rot_str) else ""
                    return (
                        f'<td class="c4-cell {lvl_cls}" title="{tip}">'
                        f'<div class="c4-p">{disp}</div>'
                        f'<div class="c4-raw">{_hs_html.escape(raw_str)}</div>'
                        f'{rot_div}'
                        f'</td>'
                    )

                _c4_trs = []
                for h in range(1, 13):
                    c_obj = chart.get_cusp(h)
                    l1 = _get_cusp_role_planet(c_obj, cusp_role)
                    l1_obj = _c4_chart.get_planet(l1) if l1 else None
                    l2 = l1_obj.star_lord if l1_obj else ""
                    l3 = l1_obj.sub_lord if l1_obj else ""
                    l3_obj = _c4_chart.get_planet(l3) if l3 else None
                    l4 = l3_obj.star_lord if l3_obj else ""
                    h_badge = _circled_nums.get(h, str(h))
                    h_sub = '<div class="c4-hsub">Asc</div>' if h == 1 else f'<div class="c4-hsub">H{h}</div>'
                    _c4_trs.append(
                        f'<tr onclick="this.classList.toggle(\'selected\')">'
                        f'<td class="c4-hcell"><div class="c4-hnum">{h_badge}</div>{h_sub}</td>'
                        f'{_cell_html_4l(l1, h, "lvl1")}'
                        f'{_cell_html_4l(l2, h, "lvl2")}'
                        f'{_cell_html_4l(l3, h, "lvl3")}'
                        f'{_cell_html_4l(l4, h, "lvl4")}'
                        f'</tr>'
                    )

                _c4_role_short = f"Cusp {cusp_role}"
                _c4_html_doc = f"""<!DOCTYPE html>
<html>
<head>
<style>
    body {{
        margin: 0; padding: 0; background: transparent;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        color: #E8E0FF;
    }}
    .c4-bar {{
        display: flex; justify-content: space-between; align-items: center;
        margin-bottom: 6px; font-size: 12px; color: #9EA4C8;
    }}
    .c4-clear {{
        background: #2D2D44; color: #C8B6FF; border: 1px solid #7C4DFF77;
        border-radius: 6px; padding: 3px 10px; font-size: 11.5px; cursor: pointer;
    }}
    .c4-clear:hover {{ background: #3D3D5C; }}
    .c4-wrap {{
        overflow-x: auto; border: 1px solid #3A3A5A; border-radius: 10px;
        background: #0E1117;
    }}
    table {{ border-collapse: collapse; width: 100%; table-layout: fixed; }}
    thead th {{
        background: #25253B; color: #D8CCFF; text-align: left;
        padding: 10px 12px; border-bottom: 2px solid #4A4A70;
        font-weight: 700; font-size: 13px;
    }}
    thead th.h-col {{ width: 68px; text-align: center; }}
    .th-sub {{
        display: block; font-size: 10.5px; font-weight: 500;
        color: #9FA8DA; margin-top: 2px;
    }}
    thead th.th-l1 {{ border-top: 3px solid #7C4DFF; }}
    thead th.th-l2 {{ border-top: 3px solid #26C6DA; }}
    thead th.th-l3 {{ border-top: 3px solid #FFB300; }}
    thead th.th-l4 {{ border-top: 3px solid #66BB6A; }}
    tbody tr {{ cursor: pointer; transition: background 0.12s ease; }}
    tbody tr:nth-child(even) {{ background: #121521; }}
    tbody tr:hover {{
        background: #27214A !important;
        box-shadow: inset 3px 0 0 #9575CD;
    }}
    tbody tr.selected {{
        background: #3B2F12 !important;
        box-shadow: inset 4px 0 0 #FFB300;
    }}
    tbody tr.selected:hover {{ background: #4A3B17 !important; }}
    tbody tr.selected .c4-raw {{ color: #FFF3C4; }}
    tbody tr.selected .c4-rot {{ color: #FFD54F; }}
    td.c4-hcell {{
        text-align: center; padding: 8px 4px;
        border-bottom: 1px solid #1F2335; border-right: 1px solid #2A2E47;
        vertical-align: middle;
    }}
    .c4-hnum {{ font-size: 19px; color: #C8B6FF; line-height: 1.1; }}
    .c4-hsub {{ font-size: 10px; color: #8A90B8; margin-top: 2px; }}
    td.c4-cell {{
        padding: 8px 12px; border-bottom: 1px solid #1F2335;
        border-right: 1px solid #1A1E30; vertical-align: top;
    }}
    td.c4-cell:last-child {{ border-right: none; }}
    .c4-p {{ font-size: 13.5px; font-weight: 700; margin-bottom: 3px; letter-spacing: 0.2px; }}
    td.lvl1 .c4-p {{ color: #C8B6FF; }}
    td.lvl2 .c4-p {{ color: #80DEEA; }}
    td.lvl3 .c4-p {{ color: #FFD54F; }}
    td.lvl4 .c4-p {{ color: #A5D6A7; }}
    .c4-raw {{
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-size: 12.5px; color: #EEF1FF; font-weight: 600;
        letter-spacing: 0.4px; line-height: 1.35;
    }}
    .c4-rot {{
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-size: 11.5px; color: #B8A9E8; margin-top: 2px;
        letter-spacing: 0.35px; line-height: 1.3;
    }}
</style>
</head>
<body>
    <div class="c4-bar">
        <span>Hover any row to highlight · Hover a cell for <b>A–D grades</b> · <b>Click any row</b> to pin/compare</span>
        <button class="c4-clear" onclick="document.querySelectorAll('tbody tr.selected').forEach(r => r.classList.remove('selected'))">Clear Highlights</button>
    </div>
    <div class="c4-wrap">
        <table>
            <thead>
                <tr>
                    <th class="h-col">House</th>
                    <th class="th-l1">Level 1 →<span class="th-sub">{_hs_html.escape(_c4_role_short)} (P)</span></th>
                    <th class="th-l2">Level 2 →<span class="th-sub">P's Star Lord</span></th>
                    <th class="th-l3">Level 3 →<span class="th-sub">P's Sub Lord</span></th>
                    <th class="th-l4">Level 4<span class="th-sub">Level 3's Star Lord</span></th>
                </tr>
            </thead>
            <tbody>{''.join(_c4_trs)}</tbody>
        </table>
    </div>
</body>
</html>"""
                _hs_comp.html(_c4_html_doc, height=865, scrolling=True)

            with sub_beta:
                st.markdown("#### 🧪 Beta · Visual KP House Activation Board")
                st.caption(
                    f"Designed for instant scanning · Each card highlights a house cusp's **Sub Lord**, "
                    f"its **Natal vs Transit** signified houses graded **A–D**, and confirmed **overlap** ({transits['timestamp_utc']})."
                )

                _house_themes = {
                    1:  ("Ascendant · Self", "Vitality, identity, body"),
                    2:  ("Wealth · Family", "Savings, speech, assets"),
                    3:  ("Courage · Skills", "Siblings, communication, travel"),
                    4:  ("Home · Roots", "Property, mother, peace"),
                    5:  ("Joy · Creativity", "Romance, children, intellect"),
                    6:  ("Work · Service", "Job, health, competition"),
                    7:  ("Partnerships", "Marriage, business, contracts"),
                    8:  ("Transformation", "Longevity, sudden shifts, depth"),
                    9:  ("Fortune · Dharma", "Luck, higher learning, travel"),
                    10: ("Career · Status", "Profession, authority, fame"),
                    11: ("Gains · Network", "Income, fulfillment, friends"),
                    12: ("Foreign · Release", "Expenses, solitude, distant lands"),
                }
                _life_filters = {
                    "All 12 Houses": list(range(1, 13)),
                    "💼 Career (2,6,10,11)": [2, 6, 10, 11],
                    "💑 Love (2,5,7,11)": [2, 5, 7, 11],
                    "💰 Wealth (2,6,11)": [2, 6, 11],
                    "🏥 Health (1,6,8,12)": [1, 6, 8, 12],
                    "🏠 Home (4,11,12)": [4, 11, 12],
                }
                _grade_palette = {
                    "A": ("#FFB300", "#1F1600"),
                    "B": ("#8E6CEF", "#FFFFFF"),
                    "C": ("#26C6DA", "#062529"),
                    "D": ("#546E7A", "#ECEFF1"),
                }

                # Determine active Dasha roles per planet for sub-lord badges
                _b_ref = datetime.date.fromisoformat(transits["date_iso"]) if transits.get("date_iso") else datetime.date.today()
                _bm, _ba, _bp = find_current_dasha(chart.dashas, _b_ref)
                _dasha_roles = {}
                if _bm:
                    _dasha_roles.setdefault(_bm.planet, []).append("Maha")
                if _ba and " / " in _ba.planet:
                    _dasha_roles.setdefault(_ba.planet.split(" / ")[1], []).append("Antar")
                if _bp and " / " in _bp.planet:
                    _dasha_roles.setdefault(_bp.planet.split(" / ")[2], []).append("Prat")

                _sel_filter = st.radio(
                    "Filter by Life Area:",
                    list(_life_filters.keys()),
                    horizontal=True,
                    key="beta_house_filter",
                )
                _visible_houses = _life_filters[_sel_filter]

                # Compute summary stats for header KPI strip
                _high_houses = []
                _card_payloads = []
                for h in _visible_houses:
                    c_obj = chart.get_cusp(h)
                    sl = c_obj.sub_lord if c_obj else ""
                    nhg = sorted(natal_ps.get(sl, {}).get("houses_signified", []), key=lambda x: x[0])
                    thg = sorted(transit_ps.get(sl, {}).get("houses_signified", []), key=lambda x: x[0])
                    fhg = sorted(future_ps.get(sl, {}).get("houses_signified", []), key=lambda x: x[0])
                    n_set = {hn for hn, _ in nhg}
                    t_set = {hn for hn, _ in thg}
                    overlap = sorted(n_set & t_set)
                    is_dasha_sl = sl in _dasha_roles
                    if len(overlap) >= 3 or (overlap and is_dasha_sl):
                        _high_houses.append(h)
                        tier = ("🔥 HIGH", "#FF704333", "#FFAB91", "#FF7043")
                    elif overlap:
                        tier = ("⚡ ACTIVE", "#66BB6A2B", "#A5D6A7", "#66BB6A")
                    else:
                        tier = ("○ MILD", "#78909C22", "#B0BEC5", "#546E7A")
                    _card_payloads.append((h, c_obj, sl, nhg, thg, fhg, overlap, is_dasha_sl, tier))

                # Top summary KPI strip
                k1, k2, k3 = st.columns(3)
                k1.markdown(
                    f"<div class='metric-box'><div class='metric-label'>Houses Shown</div>"
                    f"<div class='metric-value'>{len(_visible_houses)}</div></div>",
                    unsafe_allow_html=True,
                )
                k2.markdown(
                    f"<div class='metric-box'><div class='metric-label'>🔥 High-Activation Houses</div>"
                    f"<div class='metric-value'>{', '.join(str(x) for x in _high_houses) if _high_houses else 'None'}</div></div>",
                    unsafe_allow_html=True,
                )
                _dt_txt = " / ".join(x for x in [
                    _bm.planet if _bm else "",
                    _ba.planet.split(" / ")[1] if (_ba and " / " in _ba.planet) else "",
                    _bp.planet.split(" / ")[2] if (_bp and " / " in _bp.planet) else "",
                ] if x)
                k3.markdown(
                    f"<div class='metric-box'><div class='metric-label'>Active Dasha Triad</div>"
                    f"<div class='metric-value' style='font-size:1.05rem;'>{_dt_txt or '—'}</div></div>",
                    unsafe_allow_html=True,
                )

                # Grade legend pills
                st.markdown(
                    "<div style='margin:0.75rem 0 0.65rem;display:flex;flex-wrap:wrap;gap:6px;align-items:center;'>"
                    "<span style='font-size:0.75rem;color:#9EA4C8;margin-right:4px;font-weight:600;'>KP STRENGTH:</span>"
                    "<span style='background:#FFB300;color:#1F1600;padding:2px 9px;border-radius:999px;font-size:0.72rem;font-weight:700;'>A · Star of Occ</span>"
                    "<span style='background:#8E6CEF;color:#FFFFFF;padding:2px 9px;border-radius:999px;font-size:0.72rem;font-weight:700;'>B · Occupant</span>"
                    "<span style='background:#26C6DA;color:#062529;padding:2px 9px;border-radius:999px;font-size:0.72rem;font-weight:700;'>C · Star of Lord</span>"
                    "<span style='background:#546E7A;color:#ECEFF1;padding:2px 9px;border-radius:999px;font-size:0.72rem;font-weight:700;'>D · Lord</span>"
                    "<span style='background:#102518;color:#A5D6A7;border:1.5px solid #4CAF50;padding:2px 9px;border-radius:999px;font-size:0.72rem;font-weight:700;'>✓ Ring = Natal ∩ Transit</span>"
                    "</div>",
                    unsafe_allow_html=True,
                )

                def _render_chips(hg_list, overlap_set):
                    if not hg_list:
                        return "<span style='color:#6E7499;font-size:0.78rem;'>—</span>"
                    chips = []
                    for hn, gr in hg_list:
                        top_g = gr[0] if gr else "D"
                        bg, fg = _grade_palette.get(top_g, ("#546E7A", "#ECEFF1"))
                        ring = "box-shadow:0 0 0 2px #4CAF50,0 0 8px #4CAF5055;" if hn in overlap_set else ""
                        title_attr = f"House {hn} · Grade {gr}" + (" · Confirmed in both Natal & Transit!" if hn in overlap_set else "")
                        chips.append(
                            f"<span title='{title_attr}' style='display:inline-flex;align-items:center;gap:3px;"
                            f"background:{bg};color:{fg};padding:2px 8px;border-radius:999px;"
                            f"font-size:0.75rem;font-weight:700;margin:2px 3px 2px 0;{ring}'>"
                            f"{hn}<span style='opacity:0.82;font-size:0.65rem;'>{gr}</span></span>"
                        )
                    return "".join(chips)

                # 2-column responsive glassmorphism card grid
                for i in range(0, len(_card_payloads), 2):
                    gcols = st.columns(2)
                    for gcol, item in zip(gcols, _card_payloads[i:i + 2]):
                        h, c_obj, sl, nhg, thg, fhg, overlap, is_dasha_sl, (t_txt, t_bg, t_fg, t_bd) = item
                        theme_title, theme_sub = _house_themes.get(h, (f"House {h}", ""))
                        sign_txt = f"{SIGN_SYMBOLS.get(c_obj.sign,'')} {c_obj.sign}" if c_obj else "—"
                        dms_txt = c_obj.dms if c_obj else "—"
                        sl_sym = PLANET_SYMBOLS.get(sl, "")
                        dasha_pill = ""
                        if is_dasha_sl:
                            roles_str = "/".join(_dasha_roles[sl])
                            dasha_pill = (
                                f"<span style='background:#7C4DFF33;border:1px solid #9575CD;"
                                f"color:#E1D5FF;padding:1px 7px;border-radius:999px;font-size:0.68rem;"
                                f"font-weight:700;margin-left:6px;'>★ {roles_str} Lord</span>"
                            )
                        ov_set = set(overlap)
                        n_chips = _render_chips(nhg, ov_set)
                        t_chips = _render_chips(thg, ov_set)
                        f_chips = _render_chips(fhg, ov_set)
                        ov_line = (
                            f"<span style='color:#81C784;font-weight:700;'>✨ Confirmed Overlap: {', '.join(str(x) for x in overlap)}</span>"
                            if overlap else "<span style='color:#7E85A8;'>No direct Natal ∩ Transit overlap</span>"
                        )
                        card_html = (
                            f"<div style='background:linear-gradient(145deg,#181A2E 0%,#121426 100%);"
                            f"border:1px solid {t_bd}55;border-radius:14px;padding:0.9rem 1.05rem;"
                            f"margin-bottom:0.85rem;box-shadow:0 4px 16px rgba(0,0,0,0.28);'>"
                            f"<div style='display:flex;justify-content:space-between;align-items:flex-start;gap:8px;margin-bottom:0.55rem;'>"
                            f"<div style='display:flex;align-items:center;gap:10px;'>"
                            f"<div style='background:linear-gradient(135deg,#6A4CFF,#9B59B6);color:#FFF;"
                            f"font-weight:800;font-size:0.95rem;width:36px;height:36px;border-radius:10px;"
                            f"display:flex;align-items:center;justify-content:center;flex-shrink:0;'>{h:02d}</div>"
                            f"<div><div style='color:#F0ECFF;font-weight:700;font-size:0.95rem;line-height:1.15;'>{theme_title}</div>"
                            f"<div style='color:#8E94B8;font-size:0.74rem;margin-top:2px;'>{sign_txt} · {dms_txt} · {theme_sub}</div></div></div>"
                            f"<span style='background:{t_bg};color:{t_fg};border:1px solid {t_bd};"
                            f"padding:2px 9px;border-radius:999px;font-size:0.68rem;font-weight:800;white-space:nowrap;'>{t_txt}</span></div>"
                            f"<div style='background:#0F1120;border:1px solid #2A2E4D;border-radius:9px;"
                            f"padding:6px 10px;margin-bottom:0.55rem;font-size:0.8rem;color:#D8D0FF;'>"
                            f"<span style='color:#8E94B8;font-weight:600;margin-right:4px;'>SUB LORD:</span>"
                            f"<b>{sl_sym} {sl or '—'}</b>{dasha_pill}</div>"
                            f"<div style='display:flex;align-items:flex-start;gap:8px;margin-bottom:5px;'>"
                            f"<div style='width:58px;flex-shrink:0;font-size:0.68rem;font-weight:700;color:#9EA4C8;padding-top:4px;letter-spacing:0.4px;'>NATAL</div>"
                            f"<div style='flex:1;'>{n_chips}</div></div>"
                            f"<div style='display:flex;align-items:flex-start;gap:8px;margin-bottom:5px;'>"
                            f"<div style='width:58px;flex-shrink:0;font-size:0.68rem;font-weight:700;color:#4DD0E1;padding-top:4px;letter-spacing:0.4px;'>TRANSIT</div>"
                            f"<div style='flex:1;'>{t_chips}</div></div>"
                            f"<div style='display:flex;align-items:flex-start;gap:8px;margin-bottom:8px;'>"
                            f"<div style='width:58px;flex-shrink:0;font-size:0.68rem;font-weight:700;color:#CE93D8;padding-top:4px;letter-spacing:0.4px;'>FUTURE</div>"
                            f"<div style='flex:1;'>{f_chips}</div></div>"
                            f"<div style='border-top:1px solid #232742;padding-top:6px;font-size:0.74rem;display:flex;justify-content:space-between;'>"
                            f"<div>{ov_line}</div>"
                            f"<div style='color:#7E85A8;'>{len(overlap)}/{len({hn for hn,_ in nhg}) or 1} match</div></div></div>"
                        )
                        gcol.markdown(card_html, unsafe_allow_html=True)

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
                            Active Dasha on <b>{datetime.date.fromisoformat(transits['date_iso']).strftime('%d/%m/%Y')}</b>:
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

                def _dist_h(ref_h: int, tgt_h: int) -> int:
                    return ((tgt_h - ref_h) % 12) + 1

                with st.expander("🧭 Transits Relative to Active Dasha Lords (Dasha Lord's House = 1)"):
                    m_obj = chart.get_planet(dt["maha"]) if dt["maha"] else None
                    a_obj = chart.get_planet(dt["antar"]) if dt["antar"] else None
                    p_obj = chart.get_planet(dt["prat"]) if dt["prat"] else None
                    st.caption(
                        f"Reference natal houses — "
                        f"**Maha ({dt['maha'] or '—'}):** {f'House {m_obj.house}' if m_obj else '—'} · "
                        f"**Antar ({dt['antar'] or '—'}):** {f'House {a_obj.house}' if a_obj else '—'} · "
                        f"**Prat ({dt['prat'] or '—'}):** {f'House {p_obj.house}' if p_obj else '—'}"
                    )
                    shifted_rows = []
                    for tp in transits["planets"]:
                        r_tag = " ℞" if tp.is_retrograde else ""
                        shifted_rows.append({
                            "Transit Planet": f"{PLANET_SYMBOLS.get(tp.name,'')} {tp.name}{r_tag}",
                            "Natal House": tp.house,
                            f"From Maha ({dt['maha'] or '—'})": _dist_h(m_obj.house, tp.house) if m_obj else "—",
                            f"From Antar ({dt['antar'] or '—'})": _dist_h(a_obj.house, tp.house) if a_obj else "—",
                            f"From Prat ({dt['prat'] or '—'})": _dist_h(p_obj.house, tp.house) if p_obj else "—",
                            "From Moon": transits["moon_houses"].get(tp.name, "—"),
                        })
                    st.dataframe(pd.DataFrame(shifted_rows), use_container_width=True, hide_index=True)

            with sub_matrix:
                import importlib
                import backend.western as _wmod
                if getattr(_wmod, "MATRIX_RENDER_VERSION", 0) < 4:
                    _wmod = importlib.reload(_wmod)

                col_wnodes, col_wouters, col_wdate = st.columns([1, 1, 1.3])
                with col_wnodes:
                    w_inc_nodes = st.checkbox("Include RAH / KET", value=False, key="ga_inc_nodes")
                with col_wouters:
                    w_inc_outers = st.checkbox("Include URA / NEP / PLU", value=True, key="ga_inc_outers")
                with col_wdate:
                    _default_asp_fdate = st.session_state.get(
                        "house_summary_future_date",
                        datetime.date.today() + datetime.timedelta(days=30),
                    )
                    asp_future_date = st.date_input(
                        "🔮 Future Transit Date (12:00 UTC):",
                        value=_default_asp_fdate,
                        format="DD/MM/YYYY",
                        key="aspect_future_date",
                    )
                asp_future_dt = datetime.datetime(
                    asp_future_date.year, asp_future_date.month, asp_future_date.day,
                    12, 0, tzinfo=datetime.timezone.utc,
                )
                aspect_transits = calculate_current_transits(chart, target_dt_utc=asp_future_dt)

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

                m_pp, m_pc, m_tc, m_tt = st.tabs([
                    "Planet ↔ Planet",
                    "Planet → Cusp",
                    "Transit → Cusp",
                    "Transit ↔ Transit",
                ])

                with m_pp:
                    st.caption("Natal Planets & ASC ↔ Natal Planets & ASC")
                    mat_pp = _wmod.compute_western_aspect_matrix(
                        chart, mode="planet_planet", transits=transits,
                        orbs=st.session_state.wa_orbs, include_nodes=w_inc_nodes, include_outers=w_inc_outers,
                    )
                    st.markdown(_wmod.render_aspect_matrix_html(mat_pp, corner_label="Planet"), unsafe_allow_html=True)

                with m_pc:
                    st.caption("Natal Planets → Natal Placidus Cusps (ASC..XII)")
                    mat_pc = _wmod.compute_western_aspect_matrix(
                        chart, mode="planet_cusp", transits=transits,
                        orbs=st.session_state.wa_orbs, include_nodes=w_inc_nodes, include_outers=w_inc_outers,
                    )
                    st.markdown(_wmod.render_aspect_matrix_html(mat_pc, corner_label="Planet"), unsafe_allow_html=True)

                with m_tc:
                    st.markdown(f"**🟢 Current Live Transit → Natal Cusps** (`{live_transits_now['timestamp_utc']}`)")
                    mat_tc_live = _wmod.compute_western_aspect_matrix(
                        chart, mode="transit_cusp", transits=live_transits_now,
                        orbs=st.session_state.wa_orbs, include_nodes=w_inc_nodes, include_outers=w_inc_outers,
                    )
                    st.markdown(_wmod.render_aspect_matrix_html(mat_tc_live, corner_label="Transit"), unsafe_allow_html=True)

                    st.markdown("")
                    st.markdown(f"**🔮 Future Transit → Natal Cusps** (`{aspect_transits['timestamp_utc']}`)")
                    mat_tc_fut = _wmod.compute_western_aspect_matrix(
                        chart, mode="transit_cusp", transits=aspect_transits,
                        orbs=st.session_state.wa_orbs, include_nodes=w_inc_nodes, include_outers=w_inc_outers,
                    )
                    st.markdown(_wmod.render_aspect_matrix_html(mat_tc_fut, corner_label="Future"), unsafe_allow_html=True)

                with m_tt:
                    st.markdown(f"**🟢 Current Live Transit ↔ Transit** (`{live_transits_now['timestamp_utc']}`)")
                    mat_tt_live = _wmod.compute_western_aspect_matrix(
                        chart, mode="transit_transit", transits=live_transits_now,
                        orbs=st.session_state.wa_orbs, include_nodes=w_inc_nodes, include_outers=w_inc_outers,
                    )
                    st.markdown(_wmod.render_aspect_matrix_html(mat_tt_live, corner_label="Transit"), unsafe_allow_html=True)

                    st.markdown("")
                    st.markdown(f"**🔮 Future Transit ↔ Transit** (`{aspect_transits['timestamp_utc']}`)")
                    mat_tt_fut = _wmod.compute_western_aspect_matrix(
                        chart, mode="transit_transit", transits=aspect_transits,
                        orbs=st.session_state.wa_orbs, include_nodes=w_inc_nodes, include_outers=w_inc_outers,
                    )
                    st.markdown(_wmod.render_aspect_matrix_html(mat_tt_fut, corner_label="Future"), unsafe_allow_html=True)

                st.markdown("")
                with st.expander("📋 Detailed Aspect Lists (Transit & Natal)"):
                    det_tc, det_tn, det_np, det_nc = st.tabs([
                        "Transit → Cusp",
                        "Transit → Natal",
                        "Natal P ↔ P (Kerykeion)",
                        "Natal P → Cusp",
                    ])
                    with det_tc:
                        t_cusps = aspect_transits["cusp_aspects"]
                        if t_cusps:
                            ac_rows = [
                                {
                                    "Transit Planet": f"{PLANET_SYMBOLS.get(a['transit_planet'],'')} {a['transit_planet']}{' ℞' if a['transit_retro'] else ''}",
                                    "Transit Pos": f"{SIGN_SYMBOLS.get(a['transit_sign'],'')} {a['transit_sign']} {a['transit_dms']}",
                                    "Aspect": f"{a['aspect_symbol']} {a['aspect_name']}",
                                    "Natal Cusp": f"House {a['house']} ({a['cusp_sign']} {a['cusp_dms']})",
                                    "Cusp Sub Lord": a["cusp_sub_lord"],
                                    "Orb": f"{a['orb']:.2f}°",
                                    "Nature": a["nature"],
                                }
                                for a in t_cusps
                            ]
                            st.dataframe(pd.DataFrame(ac_rows), use_container_width=True, hide_index=True)
                        else:
                            st.info("No major transit-to-cusp aspects within 3.0° orb on this date.")
                    with det_tn:
                        t_natal = aspect_transits["natal_aspects"]
                        if t_natal:
                            an_rows = [
                                {
                                    "Transit Planet": f"{PLANET_SYMBOLS.get(a['transit_planet'],'')} {a['transit_planet']}{' ℞' if a['transit_retro'] else ''}",
                                    "Transit Pos": f"{SIGN_SYMBOLS.get(a['transit_sign'],'')} {a['transit_sign']} {a['transit_dms']}",
                                    "Aspect": f"{a['aspect_symbol']} {a['aspect_name']}",
                                    "Natal Planet": f"{PLANET_SYMBOLS.get(a['natal_planet'],'')} {a['natal_planet']} (H{a['natal_house']})",
                                    "Natal Pos": f"{SIGN_SYMBOLS.get(a['natal_sign'],'')} {a['natal_sign']} {a['natal_dms']}",
                                    "Orb": f"{a['orb']:.2f}°",
                                    "Nature": a["nature"],
                                }
                                for a in t_natal
                            ]
                            st.dataframe(pd.DataFrame(an_rows), use_container_width=True, hide_index=True)
                        else:
                            st.info("No major transit-to-natal aspects within 3.5° orb on this date.")
                    with det_np:
                        aspects_list = calculate_aspects(chart, include_outers=True)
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
                    with det_nc:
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
        else:
            st.info("Enable **Gochar & Aspects (Transit + Matrix)** in the sidebar to view this hub.")

    # ── TAB 7: AI Predictions ─────────────────
    with tab_ai:
        import importlib
        import inspect
        import backend.llm_predictor as _llm_mod
        if (
            "future_date" not in inspect.signature(_llm_mod.build_kp_chart_prompt).parameters
            or getattr(_llm_mod, "DEFAULT_TEMPERATURE", None) != 0.0
        ):
            _llm_mod = importlib.reload(_llm_mod)
        stream_prediction = _llm_mod.stream_prediction
        get_question_answer = _llm_mod.get_question_answer
        build_kp_chart_prompt = _llm_mod.build_kp_chart_prompt
        get_model_options = _llm_mod.get_model_options
        get_model_description = _llm_mod.get_model_description
        DEFAULT_MODEL = _llm_mod.DEFAULT_MODEL
        _hs_future_dt = st.session_state.get("house_summary_future_date")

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
                            future_date=_hs_future_dt,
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
                            future_date=_hs_future_dt,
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
                st.code(build_kp_chart_prompt(chart, prediction_key, chain_of_thought=enable_cot, future_date=_hs_future_dt), language="text")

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
