import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from processing.file_handling import passenger_weights

# Gewichte der Metriken M1-M5 im Einfachheits-Score, kalibriert auf die
# Ergebnisse einer Kundenbefragung zur Tarifwahrnehmung (Summe = 1)
WEIGHTS = {
    'M1': 0.0961,
    'M2': 0.1252,
    'M3': 0.5099,
    'M4': 0.0864,
    'M5': 0.1824
}

# M1: Preissprung ab dieser Höhe in €, und wie stark Sprünge bestraft werden
BIG_JUMP_THRESHOLD = 1.0
ALPHA_M1 = 30


def _wmean(values, weights):
    """Gewichteter Mittelwert (bei Gewicht 1 der normale Mittelwert)."""
    return float(np.sum(np.asarray(values, dtype=float) * weights) / np.sum(weights))


# ----------------------------
# Hilfsfunktion Tariftyp
# ----------------------------
def detect_tariff_type_fast(dist, price):
    dist = np.asarray(dist, dtype=float)
    price = np.asarray(price, dtype=float)

    # Einheitspreis
    if np.allclose(price, price[0], atol=1e-12):
        return 1

    # sortieren
    order = np.argsort(dist)
    d_sorted = dist[order]
    p_sorted = price[order]

    dd = np.diff(d_sorted)
    dp = np.diff(p_sorted)

    mask = dd > 0

    if mask.sum() > 0 and np.all(dp[mask] >= -1e-12):
        return 2

    return 4


# ----------------------------
# HAUPTFUNKTION
# ----------------------------
def compute_simplicity_scores(
    data_dict,
    weights=None,
    big_jump_threshold=BIG_JUMP_THRESHOLD,
    alpha_M1=ALPHA_M1
):
    """
    Berechnet Metriken M1–M5 + Simplicity Score

    Parameters
    ----------
    data_dict : dict
        {name: DataFrame}
        DataFrames müssen Spalten "Distanz" & "Fahrpreis" enthalten.
        Hat ein DataFrame eine Fahrgastspalte, werden M1, M3, M4 und M5
        nach Fahrgästen gewichtet, sonst zählt jede Relation gleich.

    weights : dict
        Gewichte der Metriken M1-M5 im Score (optional)

    Returns
    -------
    pd.DataFrame
    """

    # Standardgewichte
    if weights is None:
        weights = WEIGHTS

    rows = []

    for name, df in data_dict.items():

        # ---------------------------
        # Daten vorbereiten
        # ---------------------------
        # Gewicht je Relation: Fahrgäste, falls eine Fahrgastspalte da
        # ist, sonst 1 (dann identisch mit der ungewichteten Rechnung)
        dp = df[["Distanz", "Fahrpreis"]].copy()
        dp["w"] = passenger_weights(df)
        dp = dp.dropna()
        dp = dp[(dp["Distanz"] > 0) & (dp["Fahrpreis"] >= 0)]
        dp = dp.sort_values("Distanz").reset_index(drop=True)

        dist = dp["Distanz"].values.astype(float)
        price = dp["Fahrpreis"].values.astype(float)
        w = dp["w"].values.astype(float)

        if len(dist) < 2 or w.sum() <= 0:
            continue  # zu wenig Daten

        # Gewicht eines Paars benachbarter Relationen (für M1 und M3)
        w_pair = (w[:-1] + w[1:]) / 2

        # ---------------------------
        # Lineare Regression
        # ---------------------------
        reg = LinearRegression().fit(dist.reshape(-1, 1), price, sample_weight=w)
        yhat = reg.predict(dist.reshape(-1, 1))

        # ---------------------------
        # M1
        # ---------------------------
        dy = np.diff(price)
        big_mask = np.abs(dy) > big_jump_threshold
        M1_raw = _wmean(big_mask, w_pair)
        M1 = float(np.exp(-alpha_M1 * M1_raw))

        # ---------------------------
        # M2
        # ---------------------------
        M2_internal = detect_tariff_type_fast(dist, price)
        M2 = float(1.0 / M2_internal) if M2_internal != 0 else 0.0

        # ---------------------------
        # M3
        # ---------------------------
        dd = np.diff(dist)
        dp_local = np.diff(price)

        mask_rising = dd > 0
        violations = (dp_local[mask_rising] < 0)

        M3 = (
            1 - _wmean(violations, w_pair[mask_rising])
            if mask_rising.sum() > 0 and w_pair[mask_rising].sum() > 0 else 0.0
        )

        # ---------------------------
        # M4
        # ---------------------------
        # Anteil der Fahrgäste je Preis (ungewichtet: Anteil der Relationen)
        vals, inverse = np.unique(price, return_inverse=True)
        counts = np.bincount(inverse, weights=w)
        counts = counts[counts > 0]
        N = len(counts)

        if N <= 1:
            M4 = 1.0
        else:
            p_dist = counts / counts.sum()
            H = -np.sum(p_dist * np.log(p_dist + 1e-12))
            H_max = np.log(N)
            M4 = 1.0 - (H / H_max)

        M4 = float(np.clip(M4, 0, 1))

        # ---------------------------
        # M5
        # ---------------------------
        M5_raw = np.sqrt(_wmean((price - yhat) ** 2, w))
        M5 = float(1.0 / (1.0 + M5_raw))

        rows.append({
            "System": name,
            "M1": M1,
            "M2": M2,
            "M3": M3,
            "M4": M4,
            "M5": M5
        })

    metrics = pd.DataFrame(rows)

    # ---------------------------
    # Simplicity Score
    # ---------------------------
    metrics["SimplicityScore"] = (
        metrics["M1"] * weights["M1"] +
        metrics["M2"] * weights["M2"] +
        metrics["M3"] * weights["M3"] +
        metrics["M4"] * weights["M4"] +
        metrics["M5"] * weights["M5"]
    )

    return metrics