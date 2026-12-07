# -*- coding: utf-8 -*-
"""
Erkennt aus einer Szenario-Datei die Tarifstufen und die Tarifart.

- Tarifstufen: verschiedene Fahrpreise (auf Cent gerundet).
- Tarifart:
    Einheitstarif  nur ein Preis
    Distanz        die Stufe lässt sich aus der Distanz ablesen
                   (mit Stufengrenzen in km)
    Zone           die Stufe hängt nicht (allein) von der Distanz ab,
                   sondern vom Ort, z. B. Zonen oder Relationspreise

Für "Distanz" müssen mindestens 85 % der Relationen (gewichtet mit
Fahrgästen, falls vorhanden) mit den gelernten Stufengrenzen übereinstimmen.
Hat ein Tarif sehr viele Preise, die mit der Distanz steigen, ist es ein
km-abhängiger Tarif ("Distanz (km-Preis)").
"""

import numpy as np
import pandas as pd

from processing.file_handling import passenger_weights

EINHEIT = "Einheitstarif"
DISTANZ = "Distanz"
ZONE = "Zone"

# Anteil der Relationen, den die Stufengrenzen mindestens erklären müssen
DISTANZ_SCHWELLE = 0.85

# km-Preis: mehr als so viele Preisstufen und Rangkorrelation Preis/Distanz
KM_TARIF_MIN_STUFEN = 12
KM_TARIF_KORRELATION = 0.95


# ----------------------------
# Hilfsfunktionen
# ----------------------------
def learn_thresholds(dist, steps, n_levels):
    """
    Stufengrenzen in km. Grenze k trennt Stufe < k von Stufe >= k.

    Die Grenze ist die kürzeste Distanz, ab der Stufe k vorkommt
    (robust: 0,1-%-Quantil, auf 0,1 km abgerundet). Ausnahmen nach unten,
    z. B. günstige innerörtliche Fahrten über längere Distanzen,
    verschieben die Grenze so nicht.
    """
    thresholds = []
    for k in range(1, n_levels):
        upper = dist[steps >= k]
        if len(upper) == 0:
            thresholds.append(np.inf)
            continue
        b = np.quantile(upper, 0.001)
        thresholds.append(np.floor(b * 10 + 1e-9) / 10)

    # Grenzen müssen aufsteigend sein
    return np.maximum.accumulate(np.array(thresholds, dtype=float))


def _fmt(x, digits=2):
    return f"{x:.{digits}f}".replace(".", ",")


def _km(x):
    text = f"{x:.1f}".rstrip("0").rstrip(".")
    return text.replace(".", ",")


# ----------------------------
# Hauptfunktionen
# ----------------------------
def classify(df, max_prices=6):
    """
    Rückgabe: dict mit
      'Tarifstufen'  Anzahl der Preisstufen
      'Tarifart'     Einheitstarif / Distanz / Zone
      'Grenzen'      Stufengrenzen in km oder "km-Preis" (Text, nur bei Distanz)
      'Preise'       Preisstufen in € (Text)
    """
    data = df.copy()
    for col in ["Distanz", "Fahrpreis"]:
        data[col] = pd.to_numeric(data[col], errors="coerce")
    data = data.dropna(subset=["Distanz", "Fahrpreis"])
    data = data[data["Fahrpreis"] >= 0].reset_index(drop=True)

    if data.empty:
        return {"Tarifstufen": 0, "Tarifart": "–", "Grenzen": "", "Preise": ""}

    # Preisstufen und Stufe jeder Relation
    fares = data["Fahrpreis"].round(2).to_numpy()
    levels = np.sort(np.unique(fares))
    steps = np.searchsorted(levels, fares)

    shown = [_fmt(p) for p in levels[:max_prices]]
    if len(levels) > max_prices:
        shown.append("…")
    preise = " / ".join(shown) + " €"

    if len(levels) == 1:
        return {"Tarifstufen": 1, "Tarifart": EINHEIT, "Grenzen": "", "Preise": preise}

    # Sehr viele Preise, die mit der Distanz steigen: km-abhängiger Tarif
    # (Grundpreis + Preis je km) statt fester Stufen
    if (
        len(levels) > KM_TARIF_MIN_STUFEN
        and data["Distanz"].corr(data["Fahrpreis"], method="spearman") >= KM_TARIF_KORRELATION
    ):
        return {"Tarifstufen": len(levels), "Tarifart": DISTANZ, "Grenzen": "km-Preis", "Preise": preise}

    # Stufentarif: Wie gut erklären Stufengrenzen in km die Stufen?
    dist = data["Distanz"].to_numpy(dtype=float)
    w = passenger_weights(data)
    thr = learn_thresholds(dist, steps, len(levels))
    hit = np.searchsorted(thr, dist, side="right") == steps
    explained = float((w * hit).sum() / w.sum())

    if explained >= DISTANZ_SCHWELLE:
        grenzen = " / ".join(_km(t) for t in thr if np.isfinite(t)) + " km"
        return {"Tarifstufen": len(levels), "Tarifart": DISTANZ, "Grenzen": grenzen, "Preise": preise}

    return {"Tarifstufen": len(levels), "Tarifart": ZONE, "Grenzen": "", "Preise": preise}


def label(info):
    """Kurztext, z. B. '3 Stufen · Distanz (5 / 10 km)'."""
    n = info["Tarifstufen"]
    if info["Grenzen"] == "km-Preis":
        return f"Distanz (km-Preis, {n} Preise)"
    stufen = "1 Stufe" if n == 1 else f"{n} Stufen"
    if info["Tarifart"] == DISTANZ and info["Grenzen"]:
        return f"{stufen} · Distanz ({info['Grenzen']})"
    return f"{stufen} · {info['Tarifart']}"
