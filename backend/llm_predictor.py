"""
llm_predictor.py — Gemini-powered KP Astrology AI predictions.

Builds a detailed KP chart context prompt and streams predictions
from Google's Gemini model via the new google-genai SDK.
"""

import datetime
from typing import Generator, List, Tuple, Optional, Callable, Any
from google import genai
from google.genai import types

from backend.models import KPChart
from backend.constants import PLANET_SYMBOLS, SIGN_SYMBOLS
from backend.kp_calculator import (
    find_current_dasha, calculate_kp_significators,
    calculate_current_transits, calculate_transit_significators,
    build_transit_in_natal_chart,
)
from backend.western import calculate_planet_to_cusp_aspects


# ─────────────────────────────────────────────
# Curated model catalogue
# (discovered via client.models.list() on this API key)
# Format: (model_id, display_label, description)
# ─────────────────────────────────────────────
MODEL_CATALOGUE: List[Tuple[str, str, str]] = [
    # ── Gemini 4 Generation (Newest Frontier Models) ──
    ("models/gemini-4-helium",          "🌟 Gemini 4 Helium  (✨ NEW · Fast Flagship)",  "Latest Gemini 4 high-efficiency flagship · Fast reasoning · 1M ctx"),
    ("models/gemini-4-neon",            "⚡ Gemini 4 Neon  (✨ NEW · Frontier)",         "Gemini 4 frontier intelligence · Balanced speed & depth · 1M ctx"),
    ("models/gemini-4-carbon",          "🧠 Gemini 4 Carbon  (✨ NEW · Deep Reasoning)", "Deep deliberate reasoning & verification · 1M ctx"),
    ("models/gemini-4-hydrogen",        "💧 Gemini 4 Hydrogen  (✨ NEW · Everyday)",     "Fast general-purpose Gemini 4 baseline · 1M ctx"),
    ("models/gemini-helium",            "🌐 Gemini Helium  (Latest alias)",              "Automatically points to latest Gemini Helium · 1M ctx"),
    # ── Gemini 3.x Series (Verified Stable Workhorses) ──
    ("models/gemini-3.8-flash",         "🚀 Gemini 3.8 Flash  (Stable Workhorse)",       "Rock-solid GA workhorse · 1M ctx · Fast & reliable"),
    ("models/gemini-3.1-flash-lite",    "⚡ Gemini 3.1 Flash Lite  (Ultra-Fast)",        "Low-latency lightweight engine · Quick responses"),
    ("models/gemini-3.6-flash",         "⭐ Gemini 3.6 Flash  (Verified Stable)",        "Instant streaming · 1M ctx · Reliable"),
    ("models/gemini-flash-latest",      "🌐 Gemini Flash  (Latest alias)",               "Fast workhorse · Automatically points to latest Flash"),
    ("models/gemini-flash-lite-latest", "🌐 Gemini Flash Lite  (Latest alias)",          "Automatically points to latest Flash-Lite model"),
    ("models/gemini-3.7-flash",         "✨ Gemini 3.7 Flash",                           "Hybrid reasoning model · 1M ctx"),
    ("models/gemini-3.5-flash",         "🔷 Gemini 3.5 Flash",                           "Reliable backup · 1M ctx"),
    ("models/gemini-3.5-flash-lite",    "🔹 Gemini 3.5 Flash Lite",                      "Ultra lightweight · 1M ctx · Fast"),
    ("models/gemini-pro-latest",        "🌐 Gemini Pro  (Latest alias)",                 "Always points to latest Pro production model"),
    ("models/gemini-3.1-pro-preview",   "🔬 Gemini 3.1 Pro Preview",                     "Experimental reasoning · 1M ctx"),
    ("models/gemini-3-flash-preview",   "🔬 Gemini 3 Flash Preview",                     "Experimental 3 Flash preview · 1M ctx"),
    # ── Open-Weight Gemma 4 ──
    ("models/gemma-4-31b-it",           "🦙 Gemma 4 31B",                                "Open-weight state of the art · 256k ctx"),
    ("models/gemma-4-26b-a4b-it",       "🦙 Gemma 4 26B A4B",                            "Efficient open-weight instruction-tuned model"),
]

DEFAULT_MODEL = "models/gemini-3.8-flash"


def get_model_options() -> List[Tuple[str, str]]:
    """Return (display_label, model_id) pairs for the UI dropdown."""
    return [(label, mid) for mid, label, _ in MODEL_CATALOGUE]


def get_model_description(model_id: str) -> str:
    for mid, _, desc in MODEL_CATALOGUE:
        if mid == model_id:
            return desc
    return ""


def _get_client(api_key: str) -> genai.Client:
    """Create a configured Gemini client."""
    return genai.Client(api_key=api_key)


def _base_config(
    temperature: float = 0.85,
    max_tokens: Optional[int] = None,
) -> types.GenerateContentConfig:
    """Return a standard GenerateContentConfig with AFC disabled and no artificial output token/character limit."""
    config_kwargs = {
        "temperature": temperature,
        "top_p": 0.95,
        "automatic_function_calling": types.AutomaticFunctionCallingConfig(disable=True),
    }
    if max_tokens is not None:
        config_kwargs["max_output_tokens"] = max_tokens
    return types.GenerateContentConfig(**config_kwargs)


# Models to try in order if the primary is overloaded (503)
FALLBACK_CHAIN = [
    "models/gemini-3.8-flash",
    "models/gemini-4-helium",
    "models/gemini-4-hydrogen",
    "models/gemini-3.6-flash",
    "models/gemini-3.1-flash-lite",
    "models/gemini-flash-latest",
    "models/gemini-3.5-flash",
    "models/gemini-3.7-flash",
]


def _stream_with_retry(
    client: genai.Client,
    model: str,
    contents: str,
    config: types.GenerateContentConfig,
    max_retries: int = 3,
    on_pacing_wait: Optional[Callable[[str, float, str], None]] = None,
) -> Generator[str, None, None]:
    """
    Stream from Gemini with RPM-aware scheduling, pacing wait times,
    automatic retry on 503, and intelligent failover on 429 quota exhaustion.

    Strategy:
      1. Models to try = [requested_model] + FALLBACK_CHAIN (excluding duplicates).
      2. For each model:
         a. Check if model is in 429 cooldown. If yes and other non-cooldown models exist,
            skip to avoid blocking the user.
         b. Acquire rate limit slot (enforces 60s window capacity and inter-call pacing wait).
         c. Stream response.
         d. If 503 (Overload): backoff and retry up to max_retries, then fallback to next model.
         e. If 429 (Resource Exhausted): record cooldown with Google's retryDelay,
            and instantly cascade to next available model in the chain!
    """
    import time
    from backend.rate_limiter import scheduler

    models_to_try = [model] + [m for m in FALLBACK_CHAIN if m != model]

    for attempt_model in models_to_try:
        # Check if model is in cooldown and if an alternate is available
        in_cd, rem_cd, cd_reason = scheduler.is_in_cooldown(attempt_model)
        if in_cd and rem_cd > 3.0:
            # Look ahead: is there another model not in cooldown?
            other_available = any(
                not scheduler.is_in_cooldown(m)[0]
                for m in models_to_try if m != attempt_model
            )
            if other_available:
                continue

        delay = 2.0
        for attempt in range(max_retries):
            try:
                # Enforce RPM pacing wait / sleep
                def _notify_wait(sec: float, rsn: str):
                    if on_pacing_wait:
                        on_pacing_wait(attempt_model, sec, rsn)

                scheduler.acquire_slot(attempt_model, on_wait=_notify_wait, max_wait=35.0)

                response = client.models.generate_content_stream(
                    model=attempt_model,
                    contents=contents,
                    config=config,
                )
                yield f"\x00MODEL:{attempt_model}\x00"
                for chunk in response:
                    if chunk.text:
                        yield chunk.text
                return  # Success — stop trying

            except Exception as e:
                err_str = str(e)
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "quota" in err_str.lower():
                    # Record cooldown with Google's exact retryDelay
                    scheduler.record_429(attempt_model, err_str)
                    # If other models are available in fallback chain, cascade immediately
                    break

                elif "503" in err_str or "UNAVAILABLE" in err_str or "high demand" in err_str.lower():
                    if attempt < max_retries - 1:
                        time.sleep(delay)
                        delay *= 2
                    # else: falls through to try next model

                elif (
                    "nodename nor servname" in err_str.lower()
                    or "temporary failure in name resolution" in err_str.lower()
                    or "nameresolutionerror" in err_str.lower()
                    or "connecterror" in err_str.lower()
                    or "errno 8" in err_str.lower()
                ):
                    # Transient DNS / network hiccup — retry once briefly, then give a clear error
                    if attempt < 1:
                        time.sleep(2.0)
                        continue
                    raise ConnectionError(
                        "Cannot resolve or connect to Google's Gemini API "
                        "(generativelanguage.googleapis.com): [Errno 8] nodename nor servname provided. "
                        "Check your internet/DNS/VPN connection, or restart the Streamlit server."
                    ) from e

                else:
                    raise  # Non-rate-limit, non-503 error — re-raise immediately

    raise RuntimeError("All Gemini models are currently rate-limited or unavailable. Please wait a moment and try again.")



# ─────────────────────────────────────────────
# Prompt builder
# ─────────────────────────────────────────────

def build_kp_chart_prompt(
    chart: KPChart,
    prediction_type: str = "full",
    chain_of_thought: bool = False,
) -> str:
    """
    Build a comprehensive KP astrology context prompt for Gemini.
    
    Includes:
    - Birth details
    - All planetary positions (sign, nakshatra, star lord, sub lord, house)
    - All 12 house cusps with sub lords
    - Current Mahadasha / Antardasha
    - Specific prediction area requested
    - Optional Chain of Thought reasoning framework
    """
    today = datetime.date.today().strftime("%d %B %Y")
    maha, antar, prat = find_current_dasha(chart.dashas)

    # ── Section 1: Birth & basic data ──
    lagna_cusp = chart.get_cusp(1)
    moon = chart.get_planet("Moon")
    sun = chart.get_planet("Sun")

    birth_section = f"""
=== BIRTH DETAILS ===
Name          : {chart.name}
Date of Birth : {chart.birth_date}
Time of Birth : {chart.birth_time}
Place of Birth: {chart.birth_place}
Latitude      : {chart.latitude:.4f}°  |  Longitude: {chart.longitude_place:.4f}°
Timezone Offset: UTC {chart.timezone_offset:+.1f}h
Julian Day    : {chart.julian_day:.4f}
KP Ayanamsa   : {chart.ayanamsa:.6f}°
House System  : Placidus (Unequal)
"""

    # ── Section 2: Lagna & key angles ──
    angles_rows = []
    for h, label in [(1,"Ascendant/Lagna"),(4,"IC/4th Cusp"),(7,"Descendant/7th"),(10,"MC/10th Cusp")]:
        c = chart.get_cusp(h)
        if c:
            angles_rows.append(
                f"  House {h:2d} ({label:18s}): {c.sign:14s} {c.dms}  |  Nak: {c.nakshatra:22s}  SL: {c.star_lord:8s}  Sub: {c.sub_lord}"
            )
    angles_section = "=== KEY ANGLES ===\n" + "\n".join(angles_rows)

    # ── Section 3: All planetary positions ──
    planet_rows = []
    for p in chart.planets:
        retro = " (Retrograde)" if p.is_retrograde else ""
        planet_rows.append(
            f"  {p.name:9s} | H{p.house:02d} | {p.sign:14s} {p.dms:12s} | "
            f"Nak: {p.nakshatra:22s} | SL: {p.star_lord:8s} | Sub: {p.sub_lord:8s} | SignLord: {p.sign_lord}{retro}"
        )
    planets_section = "=== PLANETARY POSITIONS (Sidereal / KP Ayanamsa) ===\n" + "\n".join(planet_rows)

    # ── Section 4: All 12 house cusps ──
    cusp_rows = []
    for c in chart.cusps:
        cusp_rows.append(
            f"  H{c.house:02d} | {c.sign:14s} {c.dms:12s} | "
            f"Nak: {c.nakshatra:22s} | SL: {c.star_lord:8s} | Sub: {c.sub_lord:8s} | SignLord: {c.sign_lord}"
        )
    cusps_section = "=== HOUSE CUSPS (Placidus) ===\n" + "\n".join(cusp_rows)

    # ── Section 5: Dasha timeline & Active Pratyantardasha ──
    maha_list = [d for d in chart.dashas if d.level == 1][:5]
    antar_list = [d for d in chart.dashas if d.level == 2]

    today_date = datetime.date.today()
    relevant_antars = []
    for d in antar_list:
        end = datetime.datetime.strptime(d.end_date, "%d-%m-%Y").date()
        if end >= today_date:
            relevant_antars.append(d)
        if len(relevant_antars) >= 12:
            break

    maha_str = "\n".join(
        f"  {'→ CURRENT' if (maha and d.planet == maha.planet) else '          '} "
        f"{d.planet:10s}  {d.start_date} → {d.end_date}"
        for d in maha_list
    )
    antar_str = "\n".join(
        f"  {'→ NOW' if (antar and d.planet == antar.planet) else '     '} "
        f"{d.planet:25s}  {d.start_date} → {d.end_date}"
        for d in relevant_antars
    )
    prat_info = f"Current Pratyantardasha (Sub-Sub): {prat.planet} ({prat.start_date} → {prat.end_date})" if prat else "N/A"

    dasha_section = f"""=== VIMSHOTTARI DASHA TIMING ===
Today's Date: {today}
CURRENT ACTIVE DASHA TRIAD:
  • Mahadasha      : {maha.planet if maha else 'N/A'}
  • Antardasha     : {antar.planet if antar else 'N/A'}
  • Pratyantardasha: {prat.planet if prat else 'N/A'}
  ({prat_info})

Mahadasha (Major Periods — next 5):
{maha_str}

Antardasha (Sub-Periods — current & upcoming):
{antar_str}
"""

    # ── Section 6: Formal 4-Tier KP Significators (Levels A, B, C, D) ──
    signif_data = calculate_kp_significators(chart)
    h_signif = signif_data["house_significators"]
    signif_rows = []
    for h in range(1, 13):
        info = h_signif[h]
        a_str = ", ".join(info["A"]) if info["A"] else "—"
        b_str = ", ".join(info["B"]) if info["B"] else "—"
        c_str = ", ".join(info["C"]) if info["C"] else "—"
        d_str = ", ".join(info["D"]) if info["D"] else "—"
        c_obj = chart.get_cusp(h)
        sub_str = f"Sub: {c_obj.sub_lord}" if c_obj else ""
        signif_rows.append(
            f"  House {h:02d} ({sub_str:14s}) | A (Star of Occ): [{a_str}] | B (Occ): [{b_str}] | C (Star of Lord): [{c_str}] | D (Lord): [{d_str}]"
        )
    signif_section = f"""=== 4-FOLD KP HOUSE SIGNIFICATORS (Levels A, B, C, D) ===
(KP Rule: Level A is strongest, followed by B, then C, then D. Cusp Sub-Lord confirms the final outcome.)
""" + "\n".join(signif_rows)

    # ── Section 7: Planet-to-House Cusp Aspects ──
    cusp_aspects = calculate_planet_to_cusp_aspects(chart, include_outers=True, orb_limit=3.5)
    if cusp_aspects:
        asp_lines = [
            f"  • {a['planet']} ({a['planet_dms']}) {a['aspect_symbol']} {a['aspect_name']} -> {a['house_label']} (Cusp {a['cusp_dms']}) [orb: {a['orb']}°, {a['nature']}]"
            for a in cusp_aspects[:10]
        ]
        cusp_aspect_section = "=== PLANET-TO-HOUSE CUSP ASPECTS ===\n" + "\n".join(asp_lines)
    else:
        cusp_aspect_section = "=== PLANET-TO-HOUSE CUSP ASPECTS ===\n  None within 3.5° orb."

    # ── Section 8: Current Planetary Transits (Gochar) & Transit Significators ──
    transits = calculate_current_transits(chart)
    t_signif = calculate_transit_significators(chart, transits)
    transit_kundali = build_transit_in_natal_chart(chart, transits)
    tk_all_sig = calculate_kp_significators(transit_kundali)
    tk_planet_sig = tk_all_sig["planet_significators"]
    tk_house_sig = tk_all_sig["house_significators"]
    tk_sig_lines = []
    for tp in transit_kundali.planets:
        hg = ", ".join(f"H{h}({gr})" for h, gr in tk_planet_sig.get(tp.name, {}).get("houses_signified", [])) or "—"
        tk_sig_lines.append(
            f"  {tp.name:9s} (Transit in Natal H{tp.house:02d}, SL:{tp.star_lord:7s}, Sub:{tp.sub_lord:7s}) -> {hg}"
        )
    tk_house_lines = []
    for h in range(1, 13):
        info = tk_house_sig[h]
        c_obj = chart.get_cusp(h)
        sub_lbl = f"Sub:{c_obj.sub_lord}" if c_obj else ""
        tk_house_lines.append(
            f"  H{h:02d} ({sub_lbl:11s}) | "
            f"A(Star of T.Occ): [{','.join(info['A']) or '—'}] | "
            f"B(T.Occ): [{','.join(info['B']) or '—'}] | "
            f"C(Star of Lord): [{','.join(info['C']) or '—'}] | "
            f"D(Natal Lord): [{','.join(info['D']) or '—'}]"
        )
    t_rows = []
    for tp in transits["planets"]:
        retro = " (R)" if tp.is_retrograde else ""
        mh = transits["moon_houses"].get(tp.name, "—")
        t_rows.append(
            f"  {tp.name:9s} | Natal H{tp.house:02d} | Moon H{mh!s:>2s} | {tp.sign:12s} {tp.dms:12s} | "
            f"Nak: {tp.nakshatra:20s} | SL: {tp.star_lord:8s} | Sub: {tp.sub_lord:8s}{retro}"
        )
    ts_lines = []
    for row in t_signif["by_planet"]:
        sl_h = ",".join(f"H{h}" for h in row["star_lord_houses"]) or "—"
        sub_h = ",".join(f"H{h}" for h in row["sub_lord_houses"]) or "—"
        sgn_h = ",".join(f"H{h}" for h in row["sign_lord_houses"]) or "—"
        match_h = ",".join(f"H{h}" for h in row["dasha_match_houses"]) or "—"
        ts_lines.append(
            f"  {row['planet']:9s} (in H{row['natal_house']:02d}) | "
            f"SignLord {row['sign_lord']}: [{sgn_h}] | "
            f"StarLord {row['star_lord']}: [{sl_h}] | "
            f"SubLord {row['sub_lord']}: [{sub_h}] | "
            f"DashaMatch: [{match_h}] {row['agreement']}"
        )
    ts_house_lines = []
    for h in range(1, 13):
        hd = t_signif["by_house"][h]
        d_flag = "★DASHA" if hd["dasha_active"] else "      "
        ts_house_lines.append(
            f"  H{h:02d} {d_flag} | Occ: [{','.join(hd['occupying']) or '—'}] | "
            f"Via SL: [{','.join(hd['via_star_lord']) or '—'}] | "
            f"Via Sub: [{','.join(hd['via_sub_lord']) or '—'}]"
        )
    dtriad = t_signif["dasha_triad"]
    t_asp_lines = [
        f"  • Transit {a['transit_planet']} ({a['transit_sign']} {a['transit_dms']}) "
        f"{a['aspect_symbol']} {a['aspect_name']} -> Natal {a['natal_planet']} (H{a['natal_house']:02d} {a['natal_dms']}) [orb: {a['orb']}°]"
        for a in transits["natal_aspects"][:10]
    ]
    t_cusp_lines = [
        f"  • Transit {a['transit_planet']} ({a['transit_sign']} {a['transit_dms']}) "
        f"{a['aspect_symbol']} {a['aspect_name']} -> Natal House {a['house']:02d} Cusp ({a['cusp_dms']}, Sub: {a['cusp_sub_lord']}) [orb: {a['orb']}°]"
        for a in transits["cusp_aspects"][:8]
    ]
    transits_section = (
        f"=== CURRENT PLANETARY TRANSITS / GOCHAR ({transits['timestamp_utc']}) ===\n"
        + "\n".join(t_rows)
        + "\n\n=== TRANSIT-IN-NATAL-CUSPS KUNDALI: 4-FOLD PLANETARY SIGNIFICATORS (A/B/C/D) ===\n"
        + "(Natal Lagna & Placidus cusps fixed; transiting planets placed inside natal houses.)\n"
        + "\n".join(tk_sig_lines)
        + "\n\n=== TRANSIT-IN-NATAL-CUSPS KUNDALI: 4-FOLD HOUSE SIGNIFICATORS (H1–H12) ===\n"
        + "\n".join(tk_house_lines)
        + "\n\n=== KP TRANSIT SIGNIFICATORS (Transit Sign/Star/Sub Lords -> Natal Houses) ===\n"
        + f"(Rule: Dasha [{dtriad['maha']}/{dtriad['antar']}/{dtriad['prat']}] shared core houses (2+ lords): {dtriad['core_houses']}; "
        + f"3/3 peak houses: {dtriad['peak_houses']}. Events manifest when Transit Star Lord delivers & Transit Sub Lord confirms these converged houses.)\n"
        + "\n".join(ts_lines)
        + "\n\n=== HOUSE-BY-HOUSE TRANSIT ACTIVATION SUMMARY (H1–H12) ===\n"
        + "\n".join(ts_house_lines)
        + ("\n\nTight Transit → Natal Planet Aspects (≤ 3.5°):\n" + "\n".join(t_asp_lines) if t_asp_lines else "")
        + ("\n\nTight Transit → Natal House Cusp Aspects (≤ 3.0°):\n" + "\n".join(t_cusp_lines) if t_cusp_lines else "")
    )

    # ── Prediction instructions ──
    prediction_instructions = {
        "full": """
Please provide a COMPREHENSIVE KP Astrology reading covering ALL of the following:

1. 🌟 PERSONALITY & LIFE THEME
   - Core personality traits from Lagna, Lagna lord, and Moon sign
   - Strengths and challenges indicated by planetary positions
   - Life's primary purpose/dharma

2. 💼 CAREER & FINANCES
   - Career aptitude from 10th house cusp sub lord and planets in/aspecting 10th
   - Financial prospects from 2nd and 11th house analysis
   - Most favorable career fields

3. 💑 RELATIONSHIPS & MARRIAGE
   - Relationship style from 7th house cusp sub lord
   - Venus placement and its implications
   - Marriage timing indicators from dasha sequence

4. 🏥 HEALTH & VITALITY
   - Constitution from Lagna lord
   - Health vulnerabilities from 6th and 8th house sub lords
   - Areas requiring attention

5. 🌀 CURRENT DASHA & TRANSIT SIGNIFICATORS (most important!)
   - Detailed interpretation of the active Mahadasha / Antardasha / Pratyantardasha triad
   - Cross-check **KP Transit Significators** (each transiting planet's Sign, Star, and Sub Lords mapped to natal houses)
   - Analyze the **Transit-in-Natal-Cusps Kundali 4-fold significators (A, B, C, D)** — specifically slow transits (Jupiter, Saturn, Rahu, Ketu)
   - Highlight houses where **Dasha × Transit** hit Core (2+ lords) or Peak (3/3 lords) agreement right now

6. 🔮 NEAR-FUTURE OUTLOOK (next 1–2 years)
   - Key opportunities coming up based on upcoming antardashas
   - Important transits, transit significators, and transit-to-cusp aspects
   - Auspicious periods for major decisions

7. 🎯 SPECIFIC KP INSIGHTS
   - Any special yogas or combinations in this chart
   - The most powerful natal and transiting significators for this native
   - Overall life prediction summary
""",
        "personality": """
Focus ONLY on the person's PERSONALITY, CHARACTER, and LIFE THEME.
Analyze Lagna, Lagna lord, Moon sign/nakshatra, Sun position, and 1st house sub lord.
Give specific character traits, natural talents, and life purpose.
""",
        "career": """
Focus ONLY on CAREER and FINANCES.
Deep dive into: 10th house cusp sub lord, 2nd house, 6th house, 11th house, planets in 10th,
the active dasha triad's career significations, AND current **Transit Significators** /
**Transit-in-Natal-Cusps Kundali (A/B/C/D)** activating H2, H6, H10, H11 right now.
Give specific career field recommendations, current timing triggers, and financial outlook.
""",
        "love": """
Focus ONLY on LOVE, RELATIONSHIPS, and MARRIAGE.
Analyze: 7th house cusp sub lord, Venus, 2nd/5th/11th houses, active dasha implications, AND
current **Transit Significators** / **Transit-in-Natal-Cusps Kundali (A/B/C/D)** activating H2, H5, H7, H11 right now.
Provide insights on relationship patterns, ideal partner qualities, and marriage/relationship timing.
""",
        "health": """
Focus ONLY on HEALTH and VITALITY.
Analyze: Lagna lord strength, 6th house, 8th house, 12th house, Moon condition, Saturn position, AND
current **Transit Significators** / **Transit-in-Natal-Cusps Kundali (A/B/C/D)** activating H1, H6, H8, H12 right now.
Give specific health areas to watch, current transit stress periods, and protective measures.
""",
        "dasha": """
Focus ONLY on the CURRENT DASHA PERIOD × TRANSIT SIGNIFICATORS and what it means for this person RIGHT NOW.
Explicitly cite the active Mahadasha / Antardasha / Pratyantardasha triad, the Transit-in-Natal-Cusps Kundali
4-fold significators (A, B, C, D), and every transiting planet whose Star Lord & Sub Lord converge with the
Core (2+) or Peak (3/3) Dasha houses. Give a specific, grounded timing breakdown.
""",
    }

    instruction = prediction_instructions.get(prediction_type, prediction_instructions["full"])

    # ── Chain of Thought reasoning framework ──
    if chain_of_thought:
        cot_prompt_block = f"""
═══════════════════════════════════════════════════════════════
🧠 CHAIN OF THOUGHT — STEP-BY-STEP REASONING PROTOCOL
═══════════════════════════════════════════════════════════════
Before writing the final prediction, YOU MUST EXPLICITLY WORK THROUGH
the following 5 diagnostic steps of Krishnamurti Paddhati (KP) astrology.
Format each step with a clear heading (e.g. "### 🧠 Step 1: House Identification")
so the native can see the exact astrological logic before your final conclusions:

### 🧠 Step 1: House Identification & Significations
- Identify which houses govern this topic ({prediction_type}) under KP rules.
- State why each house is crucial for this analysis.

### 🧠 Step 2: Cusp Sub-Lord Analysis (The KP Decision Maker)
- For the primary house cusps, state their Sub-Lords.
- Detail which houses each Sub-Lord occupies and rules.
- Note the Sub-Lord's Star Lord and whether it favors or obstructs the matter.

### 🧠 Step 3: Planetary Occupants & Aspects
- Which planets occupy the relevant houses?
- Analyze their functional nature, nakshatras, and any key aspects affecting the cusps.

### 🧠 Step 4: Vimshottari Dasha & Transit Significator Activation
- Examine the running Mahadasha ({maha.planet if maha else 'N/A'}), Antardasha ({antar.planet.split(' / ')[1] if antar else 'N/A'}), and Pratyantardasha ({prat.planet.split(' / ')[2] if prat else 'N/A'}).
- Cross-check **KP Transit Significators**: which transiting planets (especially Jupiter, Saturn, Rahu, Ketu, and fast triggers) have **Star Lords (delivery)** and **Sub Lords (confirmation)** signifying the same houses as the Dasha Core (2+ lords) or Peak (3/3 lords)?
- Check the **Transit-in-Natal-Cusps Kundali 4-fold significators (A, B, C, D)** to verify which natal houses are actively triggered right now.
- Identify upcoming antardashas and slow-transit shifts that trigger significant changes.

### 🧠 Step 5: KP Synthesis & Confidence
- Synthesize Steps 1–4 into a definitive analytical deduction.
- Resolve any conflicting planetary indicators and state your astrological confidence.

═══════════════════════════════════════════════════════════════
✨ FINAL ASTROLOGICAL PREDICTION
═══════════════════════════════════════════════════════════════
Now deliver the complete, beautifully formatted prediction based on your reasoning above:

{instruction}
"""
    else:
        cot_prompt_block = f"""
─────────────────────────────────────────────────────────────
YOUR TASK:
─────────────────────────────────────────────────────────────
{instruction}
"""

    full_prompt = f"""You are an expert KP (Krishnamurti Paddhati) Astrologer with 30+ years of experience.
You have deep knowledge of Vedic stellar astrology, Vimsottari Dasha system, and the KP sub-lord technique.

You are given a complete KP birth chart. Analyze it deeply and provide detailed, specific predictions.
Write in an engaging, confident, mystical yet grounded tone. Be specific — use actual planet names,
house numbers, nakshatra names from the chart. Do NOT be generic.

─────────────────────────────────────────────────────────────
KP BIRTH CHART DATA
─────────────────────────────────────────────────────────────
{birth_section}
{angles_section}

{planets_section}

{cusps_section}

{dasha_section}
{signif_section}

{cusp_aspect_section}

{transits_section}
{cot_prompt_block}

Important rules:
- Provide an EXHAUSTIVE, deeply detailed, and comprehensive reading — DO NOT summarize, condense, or truncate your response.
- There are NO character, word, or token limits; thoroughly elaborate on every single astrological factor, planetary placement, nakshatra, sub-lord, and dasha implication.
- Reference specific planets, houses, nakshatras, and sub lords from the chart above
- Apply the full KP timing rule: **Natal promises → Dasha (Maha/Antar/Prat) proposes → Transit Star Lord delivers → Transit Sub Lord confirms**
- Always cross-reference the **Transit-in-Natal-Cusps Kundali 4-fold significators (A/B/C/D)** and the **Dasha × Transit Core/Peak overlap** for present-day timing
- Use KP terminology throughout (sub lord, star lord, significator, transit significator, cusp, dasha, antardasha, pratyantardasha, gochar)
- Be confident and specific — this is a stakeholder demo of KP AI capabilities
- Use emojis for readability
- Format with clear headings and bullet points
- End with an inspiring overall summary
"""
    return full_prompt


# ─────────────────────────────────────────────
# Gemini API calls — new google-genai SDK
# ─────────────────────────────────────────────

def stream_prediction(
    chart: KPChart,
    api_key: str,
    prediction_type: str = "full",
    model: str = None,
    chain_of_thought: bool = False,
) -> Generator[str, None, None]:
    """
    Stream a KP astrology prediction from Gemini with auto-retry + fallback.
    Yields text chunks. First chunk may be '\x00MODEL:...\x00' metadata (filtered in app).
    No token or character limits applied.
    """
    selected_model = model or DEFAULT_MODEL
    client = _get_client(api_key)
    prompt = build_kp_chart_prompt(chart, prediction_type, chain_of_thought=chain_of_thought)
    yield from _stream_with_retry(
        client, selected_model, prompt,
        _base_config(temperature=0.85),
    )


def get_prediction(
    chart: KPChart,
    api_key: str,
    prediction_type: str = "full",
    model: str = None,
    chain_of_thought: bool = False,
) -> str:
    """
    Get a complete (non-streaming) KP prediction from Gemini with automatic rate pacing & fallback.
    Returns the full text response. No token or character limits applied.
    """
    selected_model = model or DEFAULT_MODEL
    client = _get_client(api_key)
    prompt = build_kp_chart_prompt(chart, prediction_type, chain_of_thought=chain_of_thought)

    chunks = []
    for chunk in _stream_with_retry(
        client, selected_model, prompt,
        _base_config(temperature=0.85),
    ):
        if not chunk.startswith("\x00"):
            chunks.append(chunk)
    return "".join(chunks)


def get_question_answer(
    chart: KPChart,
    api_key: str,
    user_question: str,
    model: str = None,
    chain_of_thought: bool = False,
) -> Generator[str, None, None]:
    """
    Answer a specific astrology question about this chart using Gemini.
    Streams the response with auto-retry + fallback on 503 overload errors.
    No token or character limits applied.
    """
    selected_model = model or DEFAULT_MODEL
    client = _get_client(api_key)
    base_prompt = build_kp_chart_prompt(chart, "full", chain_of_thought=False)

    if chain_of_thought:
        cot_qa_instructions = """
Before providing your final answer, you MUST explicitly provide your step-by-step astrological reasoning:

### 🧠 Step 1: House & Planet Mapping
Identify which houses and planets govern the theme of this question.

### 🧠 Step 2: Cusp Sub-Lord Promise
Analyze what the relevant Cusp Sub-Lord(s) promise for this specific outcome.

### 🧠 Step 3: Dasha & Transit Significator Activation
Check how the running Mahadasha / Antardasha / Pratyantardasha triad AND the current **Transit Significators** (Transit Sign/Star/Sub Lords + **Transit-in-Natal-Cusps Kundali A/B/C/D** + Dasha Core/Peak overlap) activate or deny this query right now.

### 🧠 Step 4: Synthesis & Timeline
Combine the factors into a clear astrological deduction.

═══════════════════════════════════════════════════════════════
✨ DEFINITIVE ANSWER & TIMING:
Deliver your final, direct, insightful answer to the native:
"""
    else:
        cot_qa_instructions = ""

    qa_prompt = f"""{base_prompt}

─────────────────────────────────────────────────────────────
SPECIFIC QUESTION FROM THE NATIVE:
"{user_question}"

Answer this question thoroughly, exhaustively, and completely using the KP chart data above.
{cot_qa_instructions}
- Provide an unconstrained, deeply comprehensive answer — there are NO character or token limits
- Reference the specific planets, houses, nakshatras, star lords, and sub lords relevant to the question
- Analyse the active Mahadasha / Antardasha / Pratyantardasha triad alongside **KP Transit Significators** (Transit Star Lord delivery, Sub Lord confirmation, and Transit-in-Natal-Cusps Kundali A/B/C/D significators)
- Give timing indicators where applicable (Dasha × Transit Core/Peak overlap, tight transit-to-cusp aspects, upcoming antardashas)
- Be confident, specific, and insightful — not generic
- Use clear headings and bullet points
- Use emojis for readability
- Do NOT cut the answer short — give a completely thorough, satisfying response
"""
    yield from _stream_with_retry(
        client, selected_model, qa_prompt,
        _base_config(temperature=0.82),
    )
