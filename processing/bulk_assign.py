# -*- coding: utf-8 -*-
"""
Ordnet hochgeladene Dateien automatisch Tarifszenarien und
Mobilitätsangeboten zu, anhand des Dateinamens.

Regel: Dateiname = <Mobilitätsangebot>_<Tarifszenario>
    Lin_1.xlsx   -> Mobilitätsangebot "Lin", Tarifszenario "1"
    Ond_1.xlsx   -> Mobilitätsangebot "Ond", Tarifszenario "1"

Getrennt wird am ersten Unterstrich. Dateien ohne Unterstrich, und eine
zweite Datei für dieselbe Zelle, landen unter "Nicht zugeordnet" und
können per Drag and Drop verschoben werden.
"""

import re

# ----------------------------
# Raster für die Drag-and-Drop-Zuordnung
# ----------------------------
# Aufbau (JSON-fähig, wird zwischen Python und dem Browser ausgetauscht):
# {
#   "columns": [{"id": "c0", "name": "Lin"}, ...],              Mobilitätsangebote
#   "rows":    [{"id": "r0", "name": "1", "use": True}, ...],   Tarifszenarien
#   "cells":   {"r0": {"c0": "Lin_1.xlsx", "c1": "Ond_1.xlsx"}, ...},
#   "pool":    ["Datei.xlsx", ...]                              nicht zugeordnet
# }


def split_name(filename):
    """
    'Lin_1.xlsx' -> ('Lin', '1'). Ohne Unterstrich: (None, None).
    """
    stem = filename.rsplit(".", 1)[0]
    if "_" not in stem:
        return None, None
    group, scenario = stem.split("_", 1)
    group, scenario = group.strip(), scenario.strip()
    if not group or not scenario:
        return None, None
    return group, scenario


def _natural(name):
    """Sortierschlüssel, damit 2 vor 10 kommt."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def initial_layout(filenames):
    """Automatische Zuordnung als Raster."""
    cells_by_name = {}   # (Szenario, Angebot) -> Datei
    pool = []

    for f in sorted(filenames, key=_natural):
        group, scenario = split_name(f)
        if group is None or (scenario, group) in cells_by_name:
            pool.append(f)
        else:
            cells_by_name[(scenario, group)] = f

    groups = sorted({g for _, g in cells_by_name}, key=_natural)
    scenarios = sorted({s for s, _ in cells_by_name}, key=_natural)

    columns = [{"id": f"c{i}", "name": g} for i, g in enumerate(groups)]
    col_id = {c["name"]: c["id"] for c in columns}

    rows, cells = [], {}
    for i, s in enumerate(scenarios):
        rid = f"r{i}"
        rows.append({"id": rid, "name": s, "use": True})
        cells[rid] = {
            col_id[g]: f for (sc, g), f in cells_by_name.items() if sc == s
        }

    return {"columns": columns, "rows": rows, "cells": cells, "pool": pool}


def check_layout(layout):
    """
    Prüft das (ggf. per Drag and Drop geänderte) Raster.

    Rückgabe:
    groups     : Namen der Mobilitätsangebote (Spalten)
    scenarios  : vollständige, übernommene Szenarien
                 [{'name', 'files': {Angebot: Dateiname}}]
    incomplete : [(Name, fehlende Angebote)] übernommener, unvollständiger Zeilen
    errors     : Fehler, die das Laden verhindern
    """
    columns = layout.get("columns", [])
    rows = layout.get("rows", [])
    cells = layout.get("cells", {})

    errors = []
    groups = [str(c.get("name", "")).strip() for c in columns]

    if not columns:
        errors.append("Es gibt keine Spalte (Mobilitätsangebot).")
    if any(not g for g in groups):
        errors.append("Jede Spalte (Mobilitätsangebot) braucht einen Namen.")
    dup_groups = sorted({g for g in groups if g and groups.count(g) > 1})
    if dup_groups:
        errors.append("Spaltenname mehrfach vergeben: " + ", ".join(dup_groups))

    scenarios, incomplete = [], []
    for r in rows:
        if not r.get("use", True):
            continue
        name = str(r.get("name", "")).strip()
        row_cells = cells.get(r["id"], {})
        if not name:
            if row_cells:
                errors.append("Ein Tarifszenario hat keinen Namen.")
            continue
        files = {
            g: row_cells[c["id"]]
            for g, c in zip(groups, columns)
            if row_cells.get(c["id"])
        }
        missing = [g for g in groups if g not in files]
        if missing:
            incomplete.append((name, missing))
        else:
            scenarios.append({"name": name, "files": files})

    names = [r.get("name", "").strip() for r in rows if r.get("use", True) and r.get("name", "").strip()]
    dup_names = sorted({n for n in names if names.count(n) > 1})
    if dup_names:
        errors.append("Szenarioname mehrfach vergeben: " + ", ".join(dup_names))

    return groups, scenarios, incomplete, errors
