# -*- coding: utf-8 -*-
"""
Pareto-Analyse der Tarifszenarien.

Überträgt die Pareto-Analyse aus von Schkopp, Baur, Steinhardt
("Designing Integrated Fare Systems") auf die Bewertung dieser App. Die
Bewertung selbst bleibt unverändert: Jedes Mobilitätsangebot eines
Szenarios hat einen SimplicityScore und einen FairnessScore, beide
zwischen 0 und 1, beide "höher = besser".

Ablauf:
1. Scores der Mobilitätsangebote gewichtet zusammenfassen (alpha im Paper).
2. Pareto-effiziente Szenarien bestimmen: Kein anderes Szenario ist in
   Einfachheit und Fairness gleichzeitig mindestens gleich gut und in einem
   Kriterium besser.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go


# Farben des Logos (wie ui/style.py)
NAVY = "#121A2E"
LINIE = "#2F4470"
LINIE_HELL = "#4E6085"
BLASS = "#C9D0DD"


# ----------------------------
# 1. Gewichtete Scores
# ----------------------------
def plane_scores(results, weights):
    """
    Fasst die Scores der Mobilitätsangebote je Tarifszenario zusammen.

    Parameter
    ----------
    results : pandas.DataFrame
        Spalten 'Tarifszenario', 'System', 'SimplicityScore', 'FairnessScore'.
    weights : dict
        {Mobilitätsangebot: Gewicht}. Gewichte >= 0, werden auf Summe 1
        normiert. Angebote mit Gewicht 0 werden ignoriert.

    Rückgabe
    --------
    plane : DataFrame je Szenario mit 'Einfachheit', 'Fairness' (0-1), 'Pareto'
    excluded : Szenarien, für die ein gewichteter Score fehlt
    """
    w = pd.Series(weights, dtype=float)
    w = w[w > 0]

    if w.sum() <= 0:
        raise ValueError("Mindestens ein Gewicht muss größer als 0 sein.")

    w = w / w.sum()

    rows = []
    excluded = []

    for name, grp in results.groupby("Tarifszenario", sort=False):

        g = grp.set_index("System")
        simp = g["SimplicityScore"].reindex(w.index)
        fair = g["FairnessScore"].reindex(w.index)

        if simp.isna().any() or fair.isna().any():
            excluded.append(name)
            continue

        rows.append({
            "Tarifszenario": name,
            "Einfachheit": float((w * simp).sum()),
            "Fairness": float((w * fair).sum())
        })

    plane = pd.DataFrame(rows, columns=["Tarifszenario", "Einfachheit", "Fairness"])
    plane["Pareto"] = pareto_mask(plane["Einfachheit"], plane["Fairness"])

    return plane, excluded


# ----------------------------
# 2. Pareto-Effizienz
# ----------------------------
def pareto_mask(simplicity, fairness):
    """
    True für Szenarien, die von keinem anderen dominiert werden, d. h. kein
    anderes ist in beiden Kriterien mindestens gleich gut und in einem besser.
    """
    s = np.asarray(simplicity, dtype=float)
    f = np.asarray(fairness, dtype=float)

    mask = np.ones(len(s), dtype=bool)

    for i in range(len(s)):
        dominated_by = (s >= s[i]) & (f >= f[i]) & ((s > s[i]) | (f > f[i]))
        if dominated_by.any():
            mask[i] = False

    return mask


# ----------------------------
# Diagramm
# ----------------------------
def _axis_range(values):
    """Achsenbereich um die Daten mit Rand, damit Beschriftungen passen."""
    lo, hi = float(values.min()), float(values.max())
    pad = max((hi - lo) * 0.15, 0.04)
    return max(lo - pad, -0.08), min(hi + pad, 1.08)


def style_figure(fig, height=None):
    """Einheitlicher Diagrammstil in den Farben des Logos."""
    axis = dict(
        gridcolor="#E9EDF3",
        zeroline=False,
        linecolor="#C9D0DD",
        tickfont=dict(color="#4E6085"),
        title_font=dict(color=NAVY, size=13),
    )
    fig.update_layout(
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=NAVY),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=LINIE, font=dict(color=NAVY)),
        legend=dict(font=dict(color=NAVY)),
        margin=dict(t=30),
    )
    fig.update_xaxes(**axis)
    fig.update_yaxes(**axis)
    if height:
        fig.update_layout(height=height)
    return fig


def plane_figure(plane, info=None):
    """
    Pareto-Diagramm (vgl. Abb. 6 im Paper). Oben rechts ist besser.
    Die Pareto-Front ist wie eine Linie im Liniennetzplan gezeichnet,
    die effizienten Szenarien sind ihre Haltestellen.

    info : optional {Tarifszenario: Text}, z. B. Tarifstufen und Tarifart,
           wird beim Darüberfahren angezeigt.
    """
    fig = go.Figure()

    dominated = plane[~plane["Pareto"]]
    front = plane[plane["Pareto"]].sort_values("Einfachheit")

    x_lo, x_hi = _axis_range(plane["Einfachheit"])
    y_lo, y_hi = _axis_range(plane["Fairness"])

    info = info or {}
    hover = (
        "<b>%{text}</b><br>Einfachheit %{x:.3f}<br>Fairness %{y:.3f}"
        "<br>%{customdata}<extra></extra>"
    )

    def extra(df):
        return [info.get(n, "") for n in df["Tarifszenario"]]

    fig.add_trace(go.Scatter(
        x=dominated["Einfachheit"],
        y=dominated["Fairness"],
        mode="markers+text",
        text=dominated["Tarifszenario"],
        customdata=extra(dominated),
        textposition="top center",
        textfont=dict(color="#9AA5B8", size=10),
        marker=dict(size=10, color=BLASS),
        name="Dominiert",
        hovertemplate=hover
    ))

    # Linie mit Haltestellen
    fig.add_trace(go.Scatter(
        x=front["Einfachheit"],
        y=front["Fairness"],
        mode="lines+markers+text",
        text=front["Tarifszenario"],
        customdata=extra(front),
        textposition="top center",
        textfont=dict(color=NAVY, size=12),
        line=dict(color=LINIE_HELL, width=7, shape="linear"),
        marker=dict(size=18, color="#FFFFFF", line=dict(width=4, color=LINIE)),
        name="Pareto-effizient",
        hovertemplate=hover
    ))

    fig.update_layout(
        xaxis=dict(title="Einfachheit (0–1, höher = einfacher)", range=[x_lo, x_hi]),
        yaxis=dict(title="Fairness (0–1, höher = fairer)", range=[y_lo, y_hi]),
        legend=dict(orientation="h", yanchor="top", y=-0.18),
    )
    return style_figure(fig, height=580)
