# -*- coding: utf-8 -*-
"""
Erklärung der beiden Kennzahlen Einfachheit und Fairness in der App.

Die Gewichte und Parameter kommen direkt aus den Rechenmodulen, damit
Erklärung und Berechnung nicht auseinanderlaufen.
"""

import streamlit as st

from processing import simplicity_score as simp
from processing import fairness_score as fair

# Spalten der Teilkennzahlen (intern -> Anzeige), in der Reihenfolge der Tabelle
DETAIL_COLUMNS = {
    "M1": "M1 Preissprünge",
    "M2": "M2 Tarifform",
    "M3": "M3 Folgerichtigkeit",
    "M4": "M4 Preisvielfalt",
    "M5": "M5 Nähe zur Geraden",
    "Gini": "Gini km-Preis",
    "Origin_Fairness": "Origin-Fairness",
}


def _num(x):
    return f"{x:.3f}".replace(".", ",")


def _de(x):
    """Zahl mit Dezimalkomma, ohne überflüssige Nullen (1.0 -> 1, 0.75 -> 0,75)."""
    return f"{x:g}".replace(".", ",")


def explain():
    """Aufklappbare Erklärung mit je einem Reiter für beide Kennzahlen."""
    w = simp.WEIGHTS
    metrics = ["M1", "M2", "M3", "M4", "M5"]

    with st.expander("Wie werden Einfachheit und Fairness berechnet?"):

        st.markdown(
            "Beide Kennzahlen werden **je Mobilitätsangebot** berechnet und "
            "liegen zwischen 0 und 1. Höher ist besser. Jede Relation zählt "
            "so viel wie ihre Fahrgäste."
        )

        tab_simp, tab_fair = st.tabs(["Einfachheit", "Fairness"])

        with tab_simp:
            st.markdown(
                "**Idee:** Ein Tarif ist einfach, wenn man den Preis leicht aus "
                "der Strecke ablesen kann: wenige Preise, keine Sprünge, "
                "längere Fahrten nie billiger."
            )
            st.latex(
                r"\text{Einfachheit} = w_1 \cdot \text{M1} + w_2 \cdot \text{M2}"
                r" + \dots + w_5 \cdot \text{M5}"
            )
            st.markdown(
                "| | Was wird gemessen? | Berechnung |\n"
                "|---|---|---|\n"
                "| **M1** Preissprünge | Wie oft springt der Preis um mehr als "
                f"{_de(simp.BIG_JUMP_THRESHOLD)} € zwischen Relationen, die nach "
                "Distanz benachbart sind? | "
                f"e^(−{_de(simp.ALPHA_M1)} · Anteil der Sprünge) |\n"
                "| **M2** Tarifform | Wie einfach ist die Grundform des Tarifs? "
                "| Einheitspreis = 1 · Preis steigt mit der Distanz (fällt nie) "
                "= 0,5 · sonst = 0,25 |\n"
                "| **M3** Folgerichtigkeit | Wird es nie billiger, wenn die "
                "Strecke länger wird? | 1 − Anteil der Schritte zur "
                "nächstlängeren Relation, bei denen der Preis sinkt |\n"
                "| **M4** Preisvielfalt | Konzentrieren sich die Fahrgäste auf "
                "wenige Preise? | 1 − normierte Entropie der Verteilung der "
                "Fahrgäste auf die Preise |\n"
                "| **M5** Nähe zur Geraden | Wie gut erklärt eine Gerade "
                "„Grundpreis + Preis je km“ den Fahrpreis? | 1 / (1 + mittlere "
                "quadratische Abweichung von der Regressionsgeraden in €) |"
            )
            st.caption(
                "Die Relationen werden nach Distanz sortiert. M1 und M3 "
                "vergleichen jeweils eine Relation mit der nächstlängeren. "
                "Die Gewichte wurden auf die Ergebnisse einer Kundenbefragung "
                "zur Tarifwahrnehmung kalibriert: "
                + ", ".join(f"w{i} = {_num(w[m])}" for i, m in enumerate(metrics, 1))
                + "."
            )

        with tab_fair:
            st.markdown(
                "**Idee:** Ein Tarif ist fair, wenn jeder Kilometer ähnlich viel "
                "kostet und die Preise ab einer Haltestelle nicht stark "
                "schwanken."
            )
            st.latex(
                r"\text{Fairness} = \alpha \cdot (1 - \text{Gini})"
                r" + (1 - \alpha) \cdot \text{Origin-Fairness}^{\gamma}"
            )
            st.markdown(
                "| | Was wird gemessen? | Berechnung |\n"
                "|---|---|---|\n"
                "| **Gini** des km-Preises | Zahlen alle Fahrgäste ungefähr "
                "gleich viel je km? (0 = alle gleich, 1 = sehr ungleich) | "
                "Gini-Koeffizient des Preises je km, gewichtet mit Personen-km. "
                f"Distanzen unter {_de(fair.D_MIN)} km zählen als "
                f"{_de(fair.D_MIN)} km. |\n"
                "| **Origin-Fairness** | Schwanken die Preise ab einer "
                "Starthaltestelle stark? | 1 − Mittel der "
                "Variationskoeffizienten (Standardabweichung / Mittelwert der "
                "Preise) je Starthaltestelle, gewichtet mit Fahrgästen |"
            )
            st.caption(
                "Starthaltestellen werden an den Koordinaten `von_latitude` "
                "und `von_longitude` erkannt. Ein großes γ bestraft schwankende "
                "Preise stark. Die Parameter wurden auf die Ergebnisse einer "
                "Kundenbefragung zur Tarifwahrnehmung kalibriert: "
                f"α = {_num(fair.ALPHA)}, γ = {_de(fair.GAMMA)}."
            )
