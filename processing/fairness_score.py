import numpy as np
import pandas as pd

from processing.file_handling import passenger_weights

# Hat eine Datei eine Fahrgastspalte, werden Gini und Origin-Fairness nach
# Fahrgästen gewichtet. Ohne Fahrgastspalte zählt jede Relation 1, die
# Ergebnisse sind dann identisch mit der ungewichteten Rechnung.

# Fairness = ALPHA * (1 - Gini) + (1 - ALPHA) * Origin-Fairness ** GAMMA,
# kalibriert auf die Ergebnisse einer Kundenbefragung zur Tarifwahrnehmung
ALPHA = 0.8173469387755101
GAMMA = 4.0

# Kürzere Distanzen zählen im Gini als D_MIN km (sonst riesige km-Preise)
D_MIN = 0.75


# ----------------------------
# Gini Funktion (leicht angepasst)
# ----------------------------
def gini_kmpreis(df,
                 dist_col="Distanz",
                 price_col="Fahrpreis",
                 weighting="distance",
                 d_min=D_MIN):
    """
    Gini des Preises je km. Gewicht je Relation: Distanz x Fahrgäste
    (also Personen-km), ohne Fahrgastspalte nur die Distanz.
    """
    d = df[[dist_col, price_col]].copy()
    d["pax"] = passenger_weights(df)
    d = d.dropna()
    d = d[(d[price_col] > 0) & (d["pax"] > 0)]

    if d.empty:
        return np.nan

    dist = d[dist_col].to_numpy()
    price = d[price_col].to_numpy()
    pax = d["pax"].to_numpy()

    dist_eff = np.maximum(dist, d_min)
    c = price / dist_eff

    # Gewichte
    w = (dist_eff if weighting == "distance" else np.ones_like(c)) * pax

    # Sortieren
    order = np.argsort(c)
    c = c[order]
    w = w[order]

    W = w.sum()
    mu = (w * c).sum() / W

    cumw = np.cumsum(w)
    r = (cumw - 0.5 * w) / W

    G = 2 * np.sum(w * c * r) / (W * mu) - 1

    return float(np.clip(G, 0, 1))


# ----------------------------
# Origin Fairness
# ----------------------------
def origin_fairness(df,
                    lat_col="von_latitude",
                    lon_col="von_longitude",
                    price_col="Fahrpreis"):
    """
    Wie stark schwanken die Preise je Starthaltestelle? Je Haltestelle der
    Variationskoeffizient (Standardabweichung / Mittelwert) der Preise,
    gewichtet mit den Fahrgästen. Haltestellen mit mehr Fahrgästen zählen
    stärker (ohne Fahrgastspalte: mehr Relationen).
    """
    d = df[[lat_col, lon_col, price_col]].copy()
    d["w"] = passenger_weights(df)
    d = d.dropna()

    d["origin"] = (
        d[lat_col].round(5).astype(str) + "_" +
        d[lon_col].round(5).astype(str)
    )
    d["wx"] = d["w"] * d[price_col]
    d["ww"] = d["w"] ** 2

    stats = d.groupby("origin").agg(W=("w", "sum"), WX=("wx", "sum"), WW=("ww", "sum"))
    stats = stats[stats["W"] > 0]
    stats["mean"] = stats["WX"] / stats["W"]

    # Gewichtete Varianz mit Korrektur wie bei der Stichprobenvarianz
    # (bei Gewicht 1 genau pandas .std(), also Nenner n - 1)
    d = d.join(stats["mean"], on="origin")
    d["dev"] = d["w"] * (d[price_col] - d["mean"]) ** 2
    stats["SS"] = d.groupby("origin")["dev"].sum()
    denom = stats["W"] - stats["WW"] / stats["W"]
    stats["std"] = np.sqrt(stats["SS"] / denom.where(denom > 0))

    stats = stats[stats["mean"] > 0]

    stats["cv"] = stats["std"] / stats["mean"]
    weights = stats["W"] / stats["W"].sum()

    F2 = 1 - (weights * stats["cv"]).sum()

    return float(np.clip(F2, 0, 1))


# ----------------------------
# HAUPTFUNKTION FAIRNESS
# ----------------------------
def compute_fairness_scores(data_dict,
                            alpha=ALPHA,
                            gamma=GAMMA):

    rows = []

    for name, df in data_dict.items():

        try:
            gini = gini_kmpreis(df)
            origin = origin_fairness(df)

            # Skala 0-1 wie der SimplicityScore
            fairness = (
                alpha * (1 - gini) +
                (1 - alpha) * (origin ** gamma)
            )

        except Exception as e:
            print(f"\nFEHLER in {name}")
            print(e)

            gini = np.nan
            origin = np.nan
            fairness = np.nan

        rows.append({
            "System": name,
            "Gini": gini,
            "Origin_Fairness": origin,
            "FairnessScore": fairness
        })

    return pd.DataFrame(rows)
