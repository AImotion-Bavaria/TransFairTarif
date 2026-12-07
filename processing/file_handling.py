# -*- coding: utf-8 -*-
"""
Einlesen der Szenario-Dateien (CSV oder Excel).

@author: vonschkopp
"""
import csv
import io

import numpy as np
import pandas as pd

# Spalten, die jede Szenario-Datei (jedes Mobilitätsangebot) braucht:
# Distanz und Fahrpreis für alle Kennzahlen, die Startkoordinaten als
# Kennung der Starthaltestelle für die Origin-Fairness
REQUIRED_COLUMNS = [
    "Distanz",
    "Fahrpreis",
    "von_latitude",
    "von_longitude"
]


# Außerdem braucht jede Datei eine Fahrgastspalte. Ihr Name ist frei, er
# muss nur "Fahrg" oder "Passeng" enthalten (z. B. 'Fahrgäste_skaliert',
# 'Passengers'). Mit ihr werden alle Kennzahlen nach Fahrgästen gewichtet.
PASSENGER_LABEL = "Fahrgastspalte (Name enthält „Fahrg“ oder „Passeng“)"


def missing_columns(df):
    """Fehlende Pflichtspalten einer Datei (leer, wenn alles da ist)."""
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if passenger_column(df) is None:
        missing.append(PASSENGER_LABEL)
    return missing


def _is_passenger_column(col):
    # Abgeleitete Spalten wie 'Fahrpreis_km_Fahrgäste' sind keine Fahrgastzahlen
    name = str(col).lower()
    return ("fahrg" in name or "passeng" in name) and "preis" not in name and "fare" not in name


def passenger_column(df):
    """Name der Fahrgastspalte (z. B. 'Fahrgäste_skaliert') oder None."""
    return next((c for c in df.columns if _is_passenger_column(c)), None)


def passenger_weights(df):
    """
    Fahrgastzahlen je Relation als Gewichte. Ohne Fahrgastspalte (oder
    wenn sie nur Nullen enthält) zählt jede Relation 1, d. h. ungewichtet.
    """
    col = passenger_column(df)
    if col is not None:
        w = pd.to_numeric(df[col], errors="coerce").fillna(0).clip(lower=0).to_numpy(dtype=float)
        if w.sum() > 0:
            return w
    return np.ones(len(df))


def _excel_engine():
    """
    'calamine' liest große Excel-Dateien um ein Vielfaches schneller als
    openpyxl. Wird genutzt, wenn installiert (pip install python-calamine).
    """
    try:
        import python_calamine  # noqa: F401
        return "calamine"
    except ImportError:
        return None


EXCEL_ENGINE = _excel_engine()


def read_table_bytes(name, data, usecols=None):
    """
    Liest eine CSV- oder Excel-Datei aus Bytes.

    - CSV: Trennzeichen (Komma, Semikolon, Tab) wird erkannt; bei Semikolon
      wird ein Dezimalkomma angenommen.
    - Excel: erstes Blatt, schneller Leser 'calamine', wenn installiert.
    - usecols: optional Liste von Spalten; nur diese werden gelesen
      (fehlende werden ignoriert, damit die Prüfung sie meldet).
      Eine Fahrgastspalte (z. B. 'Fahrgäste_skaliert') wird zusätzlich
      gelesen, damit die Kennzahlen nach Fahrgästen gewichtet werden.
    """
    def keep(c):
        return c in usecols or _is_passenger_column(c)

    cols = None if usecols is None else keep

    if name.lower().endswith(".csv"):
        sample = data[:20000].decode("utf-8-sig", errors="replace")
        try:
            sep = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
        except csv.Error:
            sep = ","
        return pd.read_csv(
            io.BytesIO(data), sep=sep, usecols=cols,
            decimal="," if sep == ";" else ".", encoding="utf-8-sig"
        )

    return pd.read_excel(io.BytesIO(data), usecols=cols, engine=EXCEL_ENGINE)
