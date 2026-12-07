# -*- coding: utf-8 -*-
"""
Gestaltung der App im Stil des TransFairTarif-Logos: Navy, blaugraue
Linien und Haltestellen-Striche wie auf einem Liniennetzplan.

- inject_css()   Farben, Hintergrund mit blassem Liniennetz, Karten
- hero()         Logo als Banner
- stepper()      Fortschritt als Linie mit Haltestellen
- section()      Überschrift mit Haltestellen-Marke
- card()         weiße Karte (Container) für einen Abschnitt
"""

import base64
from pathlib import Path
from urllib.parse import quote

import streamlit as st

NAVY = "#121A2E"
LINIE = "#2F4470"       # kräftige Linie
LINIE_HELL = "#4E6085"  # Linie im Logo
HALT = "#8E9AB8"        # Haltestellen-Striche
BLASS = "#C9D0DD"

# Farben für mehrere Szenarien in Diagrammen: Logo-Blau zuerst, dann
# gedämpfte, gut unterscheidbare Töne
PALETTE = [
    "#2F4470", "#D0703C", "#3E8E7E", "#8E9AB8", "#C04F5E",
    "#E2A93B", "#6B5CA5", "#5B8DB8", "#7D8B3A", "#A0677E",
]

_LOGO = Path(__file__).parent.parent / "Logo.jpg"


@st.cache_resource(show_spinner=False)
def _logo_data_uri():
    return "data:image/jpeg;base64," + base64.b64encode(_LOGO.read_bytes()).decode()


# Kachel für den Hintergrund: Linien mit runden Kurven und Haltestellen
_NETZ = f"""
<svg xmlns='http://www.w3.org/2000/svg' width='720' height='520' viewBox='0 0 720 520'>
<g fill='none' stroke='{LINIE}' stroke-linecap='round' opacity='0.07'>
  <path d='M0 90 H180 Q220 90 220 130 V300 Q220 340 260 340 H720' stroke-width='7'/>
  <path d='M120 0 V160 Q120 210 160 240 L330 400 Q360 430 400 430 H720' stroke-width='4'/>
  <path d='M470 0 V200 Q470 240 510 240 H720' stroke-width='5'/>
  <path d='M0 470 L150 330 Q180 300 220 300' stroke-width='3'/>
  <path d='M600 520 V380 Q600 340 640 310 L720 250' stroke-width='3'/>
</g>
<g stroke='{LINIE}' stroke-linecap='round' stroke-width='9' opacity='0.10'>
  <path d='M60 72 V108'/><path d='M202 200 H238'/><path d='M100 120 H140'/>
  <path d='M380 322 V358'/><path d='M452 150 H488'/>
  <path d='M560 412 V448'/><path d='M640 222 V258'/>
</g>
</svg>
"""
_NETZ_URI = "data:image/svg+xml;utf8," + quote(" ".join(_NETZ.split()))


def inject_css():
    st.markdown(f"""
<style>
/* Hintergrund: helles Grau mit blassem Liniennetz */
.stApp {{
    background-color: #F3F5F9;
    background-image: url("{_NETZ_URI}");
    background-repeat: repeat;
    background-attachment: fixed;
}}
header[data-testid="stHeader"] {{ background: transparent; }}

.block-container {{
    padding-top: 1.2rem;
    max-width: 1200px;
}}

/* Logo-Banner */
.tft-hero {{
    background-color: {NAVY};
    background-size: cover;
    background-position: center;
    border-radius: 18px;
    box-shadow: 0 6px 20px rgba(18, 26, 46, 0.25);
    margin-bottom: 1.2rem;
}}

/* Karten für Abschnitte (Container mit key "card_...") */
[class*="st-key-card_"] {{
    background: #FFFFFF;
    border: 1px solid #E1E6EF;
    border-radius: 16px;
    box-shadow: 0 4px 14px rgba(18, 26, 46, 0.06);
    padding: 1.4rem 1.6rem 1.2rem 1.6rem;
    margin-bottom: 0.6rem;
}}

/* Überschrift mit Haltestellen-Marke */
.tft-section {{
    display: flex;
    align-items: center;
    gap: 0.9rem;
    margin: 0.2rem 0 0.4rem 0;
}}
.tft-section .stop {{
    position: relative;
    flex: 0 0 30px;
    margin-right: 0.2rem;
    height: 6px;
    border-radius: 3px;
    background: {LINIE_HELL};
}}
.tft-section .stop::after {{
    content: "";
    position: absolute;
    right: -2px;
    top: -9px;
    width: 8px;
    height: 24px;
    border-radius: 4px;
    background: {HALT};
}}
.tft-section .h2, .tft-section .h3 {{
    margin: 0;
    padding: 0;
    color: {NAVY};
    font-weight: 700;
    line-height: 1.3;
}}
.tft-section .h2 {{ font-size: 1.75rem; }}
.tft-section .h3 {{ font-size: 1.3rem; }}

/* Fortschritt: Linie mit Haltestellen */
.tft-steps {{
    display: flex;
    align-items: flex-start;
    margin: 0 0 1.2rem 0;
}}
.tft-steps .step {{
    flex: 1;
    position: relative;
    text-align: center;
    font-size: 0.9rem;
    color: #7A869E;
}}
.tft-steps .step::before {{
    content: "";
    position: absolute;
    top: 9px;
    left: -50%;
    width: 100%;
    height: 6px;
    background: {BLASS};
    z-index: 0;
}}
.tft-steps .step:first-child::before {{ display: none; }}
.tft-steps .step.done::before,
.tft-steps .step.active::before {{ background: {LINIE_HELL}; }}
.tft-steps .dot {{
    position: relative;
    z-index: 1;
    width: 24px;
    height: 24px;
    margin: 0 auto 0.35rem auto;
    border-radius: 50%;
    background: #FFFFFF;
    border: 4px solid {BLASS};
    box-sizing: border-box;
}}
.tft-steps .step.done .dot {{ border-color: {LINIE_HELL}; background: {LINIE_HELL}; }}
.tft-steps .step.active .dot {{ border-color: {LINIE}; }}
.tft-steps .step.active {{ color: {NAVY}; font-weight: 700; }}
.tft-steps .step.done {{ color: {LINIE_HELL}; }}

.stButton button {{ border-radius: 10px; }}
</style>
""", unsafe_allow_html=True)


def hero(height=210):
    st.markdown(
        f'<div class="tft-hero" role="img" aria-label="TransFairTarif" '
        f'style="height:{height}px;background-image:url(\'{_logo_data_uri()}\')">'
        f'</div>',
        unsafe_allow_html=True
    )


STEPS = ["Dateien auswählen", "Zuordnen und laden", "Analyse"]


def stepper(active):
    """active: Index der aktuellen Station (0, 1 oder 2)."""
    html = []
    for i, label in enumerate(STEPS):
        state = "done" if i < active else "active" if i == active else ""
        html.append(f'<div class="step {state}"><div class="dot"></div>{label}</div>')
    st.markdown(f'<div class="tft-steps">{"".join(html)}</div>', unsafe_allow_html=True)


def section(title, level=3):
    # div mit Überschriften-Rolle statt <h2>/<h3>: Streamlit hängt an echte
    # Überschriften sonst ein Link-Symbol an
    size = "h2" if level == 2 else "h3"
    st.markdown(
        f'<div class="tft-section"><span class="stop"></span>'
        f'<div class="{size}" role="heading" aria-level="{level}">{title}</div></div>',
        unsafe_allow_html=True
    )


def card(name):
    """Weiße Karte für einen Abschnitt: with ui.card("upload"): ..."""
    return st.container(key=f"card_{name}")
