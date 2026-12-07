# -*- coding: utf-8 -*-
"""
TransFairTarif: Tarifszenarien hochladen, nach Einfachheit und Fairness
bewerten und die Pareto-effizienten Szenarien zeigen.

Start: streamlit run app_TFT.py

@author: vonschkopp
"""

import hashlib
from pathlib import Path

import streamlit as st
import pandas as pd
import plotly.express as px

from processing.simplicity_score import compute_simplicity_scores
from processing.fairness_score import compute_fairness_scores
from processing.file_handling import (
    PASSENGER_LABEL, REQUIRED_COLUMNS, missing_columns, passenger_column, read_table_bytes
)
from processing import bulk_assign as bulk
from processing import file_handling
from processing import selection as sel
from processing import tariff_type
from ui.scenario_grid import scenario_grid
from ui import style as ui
from ui import score_info


st.set_page_config(
    page_title="TransFairTarif",
    page_icon="Logo.jpg",
    layout="wide"
)

ui.inject_css()

# ----------------------------
# Seitenstatus
# ----------------------------
if "page" not in st.session_state:
    st.session_state.page = "upload"


# ----------------------------
# Dateien einlesen und prüfen
# ----------------------------
# Fingerabdruck des Einlese-Codes: Ändert sich file_handling.py, werden
# gecachte Dateien neu eingelesen (sonst blieben alte Ergebnisse im Cache)
_READER_KEY = hashlib.md5(Path(file_handling.__file__).read_bytes()).hexdigest()


@st.cache_data(show_spinner=False, max_entries=500)
def read_uploaded(name, data, reader_key):
    """
    Liest eine hochgeladene Datei (nur die benötigten Spalten).
    Gecacht: Dieselbe Datei wird nicht erneut eingelesen, auch nicht nach
    "Zurück" oder beim erneuten Laden mit weiteren Szenarien.
    """
    return read_table_bytes(name, data, usecols=REQUIRED_COLUMNS)


def validate_file(df, filename, group_name, scenario_name):

    missing = missing_columns(df)

    if missing:

        return (
            False,
            f"""
❌ Tarifszenario: {scenario_name}

Mobilitätsangebot: {group_name}

Datei: {filename}

Fehlende Spalten:
{', '.join(missing)}

Erwartete Spalten:
{', '.join(REQUIRED_COLUMNS + [PASSENGER_LABEL])}
"""
        )

    return True, ""


# =========================
# SEITE 1: UPLOAD
# =========================

if st.session_state.page == "upload":

    ui.hero()

    has_files = bool(st.session_state.get("bulk_files")) or bool(
        st.session_state.get("bulk_store")
    )
    ui.stepper(1 if has_files else 0)

    # =================================================
    # Tarifszenarien hochladen
    # =================================================

    scenarios = []
    by_name = None

    with ui.card("upload"):

        ui.section("Tarifszenarien", level=2)

        st.caption(
            "Wählen Sie im Dateidialog alle Dateien auf einmal aus, z. B. mit "
            "Strg+A in einem Ordner. Die App ordnet sie automatisch einer Tabelle "
            "zu: **Zeilen = Tarifszenarien, Spalten = Mobilitätsangebote.** "
            "Erkannt wird das über den Dateinamen **Mobilitätsangebot_Szenario**: "
            "„Lin_1.xlsx“ und „Ond_1.xlsx“ werden zum Szenario „1“ mit den "
            "Angeboten „Lin“ und „Ond“. Dateien ohne Unterstrich landen unter "
            "„Nicht zugeordnet“."
        )

        st.markdown(
            "**Benötigte Spalten in jeder Datei:** "
            + " · ".join(f"`{c}`" for c in REQUIRED_COLUMNS)
            + " · eine Fahrgastspalte, deren Name „Fahrg“ oder „Passeng“ enthält, z. B. `Fahrgäste` oder `Passengers`"
        )
        with st.expander("Was bedeuten die Spalten?"):
            st.markdown(
                "Jede Zeile ist eine Fahrtbeziehung (von → nach).\n\n"
                "| Spalte | Inhalt |\n"
                "|---|---|\n"
                "| `Distanz` | Fahrtdistanz in km |\n"
                "| `Fahrpreis` | Preis der Fahrt in € |\n"
                "| `von_latitude`, `von_longitude` | Start: Breiten- und Längengrad (Dezimalgrad, z. B. 48.7665). Kennzeichnen die Starthaltestelle für die Origin-Fairness. |\n"
                "| Fahrgastspalte | Fahrgäste der Relation. Der Name ist frei, er muss nur „Fahrg“ oder „Passeng“ enthalten, z. B. `Fahrgäste` oder `Passengers` (Groß- und Kleinschreibung egal), aber nicht „Preis“ oder „Fare“. Jede Relation zählt in Einfachheit, Fairness und Tarifart so viel wie ihre Fahrgäste. |\n\n"
                "Die übrigen Namen müssen genau so geschrieben sein (Groß- und "
                "Kleinschreibung beachten). Weitere Spalten stören nicht.\n\n"
                "Dateiformat: Excel (.xlsx, erstes Blatt) oder CSV mit Komma, "
                "Semikolon oder Tab als Trennzeichen. Bei Semikolon wird ein "
                "Dezimalkomma erwartet."
            )

        bulk_files = st.file_uploader(
            "Alle Szenario-Dateien",
            type=["csv", "xlsx"],
            accept_multiple_files=True,
            key="bulk_files"
        )

        if bulk_files:

            by_name = {}
            for f in bulk_files:
                by_name.setdefault(f.name, f)
            if len(by_name) < len(bulk_files):
                st.warning(
                    "Einige Dateinamen kommen mehrfach vor. Verwendet wird "
                    "jeweils die erste Datei."
                )
            # Merken, damit die Auswahl nach "Zurück" erhalten bleibt
            # (Streamlit leert das Upload-Feld beim Seitenwechsel)
            st.session_state.bulk_store = by_name

        elif st.session_state.get("bulk_store"):

            by_name = st.session_state.bulk_store
            c_info, c_btn = st.columns([4, 1])
            c_info.info(
                f"{len(by_name)} Dateien aus der letzten Auswahl. Eine neue "
                "Auswahl oben ersetzt sie."
            )
            if c_btn.button("Auswahl verwerfen"):
                for k in ["bulk_store", "grid_layout", "grid_version"]:
                    st.session_state.pop(k, None)
                st.rerun()

    # =================================================
    # Zuordnung und Laden
    # =================================================

    if by_name:

        with ui.card("zuordnung"):

            filenames = sorted(by_name)

            # Version: ändert sich bei anderen Dateien oder beim Zurücksetzen.
            # Dann wird die automatische Zuordnung neu aufgebaut.
            version = (
                str(abs(hash(tuple(filenames))))
                + "-" + str(st.session_state.get("grid_reset", 0))
            )
            if st.session_state.get("grid_version") != version:
                st.session_state.grid_layout = bulk.initial_layout(filenames)
                st.session_state.grid_version = version

            ui.section("Zuordnung")
            st.caption(
                "Dateien per Drag and Drop verschieben. Auf eine belegte Zelle "
                "gezogen, tauschen zwei Dateien die Plätze. Zeilen- und "
                "Spaltennamen anklicken, um sie umzubenennen. Mit ✕ löschen, mit "
                "„+ Spalte“ und „+ Tarifszenario“ ergänzen. Das Häkchen schließt "
                "ein Szenario aus."
            )

            layout = scenario_grid(
                st.session_state.grid_layout, version, key="scenario_grid"
            )
            # Aktuellen Stand merken (z. B. für "Zurück")
            st.session_state.grid_layout = layout

            if st.button("↺ Automatische Zuordnung wiederherstellen"):
                st.session_state.grid_reset = st.session_state.get("grid_reset", 0) + 1
                st.rerun()

            group_names, ok, incomplete, errors = bulk.check_layout(layout)

            n_use = sum(1 for r in layout.get("rows", []) if r.get("use", True))
            st.markdown(
                f"**{len(ok)} von {n_use} übernommenen Tarifszenarien "
                f"vollständig** · Mobilitätsangebote: {', '.join(group_names) or '–'}"
            )

            for msg in errors:
                st.error(msg)
            if incomplete:
                st.warning(
                    "Unvollständig, werden nicht geladen: " + "; ".join(
                        f"{n} (fehlt: {', '.join(m)})" for n, m in incomplete
                    )
                )

            scenarios = [] if errors else [
                {
                    "name": s["name"],
                    "files": {g: by_name[n] for g, n in s["files"].items()},
                }
                for s in ok
            ]

            # -------------------------------------------------
            # Dateien laden
            # -------------------------------------------------

            if st.button("Dateien laden", type="primary"):

                valid_scenarios = scenarios

                if len(valid_scenarios) == 0:

                    st.error(
                        "Mindestens ein vollständiges Tarifszenario erforderlich."
                    )

                    st.stop()

                names = [s["name"].strip() for s in valid_scenarios]
                doppelt = sorted({n for n in names if names.count(n) > 1})

                if doppelt:

                    # Szenarionamen dienen als Schlüssel in der Analyse
                    st.error(
                        "Jeder Szenarioname darf nur einmal vorkommen. "
                        f"Mehrfach vergeben: {', '.join(doppelt)}"
                    )

                    st.stop()

                loaded_scenarios = []
                errors = []

                total_files = sum(len(s["files"]) for s in valid_scenarios)
                progress = st.progress(0.0, text="Lade Dateien …")
                counter = 0

                for scenario in valid_scenarios:

                    scenario_dict = {
                        "name": scenario["name"].strip(),
                        "groups": {}
                    }
                    scenario_ok = True

                    for group_name, file in scenario["files"].items():

                        counter += 1
                        progress.progress(
                            counter / total_files,
                            text=f"Lade {counter} von {total_files}: {file.name}"
                        )

                        if not scenario_ok:
                            continue

                        try:

                            df = read_uploaded(file.name, file.getvalue(), _READER_KEY)

                            valid, msg = validate_file(
                                df=df,
                                filename=file.name,
                                group_name=group_name,
                                scenario_name=scenario["name"]
                            )

                            if not valid:
                                errors.append(msg)
                                scenario_ok = False
                                continue

                            scenario_dict["groups"][group_name] = df

                        except Exception as e:

                            errors.append(
                                f"❌ {scenario['name']} / {group_name} "
                                f"({file.name}): {e}"
                            )
                            scenario_ok = False

                    if scenario_ok:
                        loaded_scenarios.append(scenario_dict)

                progress.empty()

                for msg in errors:
                    st.error(msg)

                if not loaded_scenarios:
                    st.stop()

                st.session_state.scenarios = loaded_scenarios
                st.session_state.loaded = True
                # Alte Bewertung verwerfen, sie gehört zu den vorherigen Dateien
                st.session_state.pop("combined_results", None)

                st.success(
                    f"{len(loaded_scenarios)} Tarifszenarien geladen."
                    + (f" {len(valid_scenarios) - len(loaded_scenarios)} wegen "
                       "Fehlern übersprungen (siehe oben)." if errors else "")
                )

    # =================================================
    # Geladene Szenarien
    # =================================================

    if st.session_state.get("loaded", False):

        with ui.card("geladen"):

            ui.section(f"Geladene Szenarien ({len(st.session_state.scenarios)})")

            # Kompakte Übersicht statt einer Vorschau je Datei, damit die
            # Seite auch bei vielen Szenarien schnell bleibt
            summary = pd.DataFrame([
                {"Tarifszenario": s["name"],
                 **{f"Zeilen {g}": len(df) for g, df in s["groups"].items()}}
                for s in st.session_state.scenarios
            ])
            st.dataframe(summary, width="stretch", hide_index=True)

            if st.button("Analyse starten  →", type="primary"):

                st.session_state.page = "results"
                st.rerun()


# =========================
# SEITE 2: ANALYSE
# =========================

elif st.session_state.page == "results":

    ui.hero(height=120)
    ui.stepper(2)
    ui.section("Analyse: Einfachheit vs. Fairness", level=2)

    # -------------------------------------------------
    # Ergebnisse aller Szenarien sammeln
    # -------------------------------------------------

    # Nur einmal rechnen: Der Schieberegler weiter unten löst bei jeder
    # Eingabe einen Neulauf der Seite aus.
    if (
        "combined_results" not in st.session_state
        or "Origin_Fairness" not in st.session_state.combined_results.columns
    ):

        all_results = []

        for scenario in st.session_state.scenarios:

            scenario_name = scenario["name"].strip()

            data_dict = scenario["groups"]

            metrics = compute_simplicity_scores(data_dict)

            fairness = compute_fairness_scores(data_dict)

            # Scores und Teilkennzahlen (M1-M5, Gini, Origin-Fairness);
            # die Teilkennzahlen lassen sich in der Tabelle einblenden
            results = metrics[["System", "SimplicityScore", "M1", "M2", "M3", "M4", "M5"]].merge(
                fairness[["System", "FairnessScore", "Gini", "Origin_Fairness"]],
                on="System",
                how="left"
            )

            # Tarifstufen und Tarifart (Einheitstarif, Distanz, Zone)
            tariffs = []
            for group, df in data_dict.items():
                info = tariff_type.classify(df)
                tariffs.append({
                    "System": group,
                    "Tarifstufen": info["Tarifstufen"],
                    "Tarifart": (
                        f"{info['Tarifart']} ({info['Grenzen']})"
                        if info["Grenzen"] else info["Tarifart"]
                    ),
                    "Preise": info["Preise"],
                    "Tarifinfo": tariff_type.label(info),
                    "Gewichtet nach": passenger_column(df) or "–"
                })
            results = results.merge(pd.DataFrame(tariffs), on="System", how="left")

            results["Tarifszenario"] = scenario_name

            all_results.append(results)

        st.session_state.combined_results = pd.concat(
            all_results,
            ignore_index=True
        )

    combined_results = st.session_state.combined_results

    score_format = {"Einfachheit": "{:.3f}", "Fairness": "{:.3f}"}

    # -------------------------------------------------
    # Tabelle und Scatterplot
    # -------------------------------------------------

    with ui.card("ergebnisse"):

        ui.section("Ergebnisse")
        st.caption(
            "Einfachheit und Fairness liegen beide zwischen 0 und 1. Höher ist "
            "besser. Tarifstufen und Tarifart werden aus den Fahrpreisen "
            "erkannt: **Distanz**, wenn sich die Stufe aus der Distanz ablesen "
            "lässt (mit Stufengrenzen in km), **Zone**, wenn sie vom Ort abhängt. "
            "„Gewichtet nach“ nennt die Fahrgastspalte, mit der die Relationen "
            "gewichtet wurden."
        )

        show_details = st.toggle(
            "Teilkennzahlen anzeigen",
            help="Blendet M1–M5 (Einfachheit) sowie Gini und "
                 "Origin-Fairness (Fairness) ein."
        )
        details = list(score_info.DETAIL_COLUMNS) if show_details else []

        display_results = combined_results[
            ["Tarifszenario", "System", "SimplicityScore", "FairnessScore",
             *details, "Tarifstufen", "Tarifart", "Preise", "Gewichtet nach"]
        ].rename(columns={
            "System": "Mobilitätsangebot",
            "SimplicityScore": "Einfachheit",
            "FairnessScore": "Fairness",
            **score_info.DETAIL_COLUMNS
        })

        st.dataframe(
            display_results.style.format({
                **score_format,
                **{score_info.DETAIL_COLUMNS[c]: "{:.3f}" for c in details}
            }),
            width="stretch",
            hide_index=True
        )

        score_info.explain()

    with ui.card("streuung"):

        ui.section("Einfachheit vs. Fairness")

        fig = px.scatter(
            combined_results,
            x="SimplicityScore",
            y="FairnessScore",
            color="Tarifszenario",
            symbol="System",
            text="System",
            hover_data=[
                "Tarifszenario",
                "Tarifinfo"
            ],
            labels={
                "SimplicityScore": "Einfachheit (0–1, höher = einfacher)",
                "FairnessScore": "Fairness (0–1, höher = fairer)",
                "System": "Mobilitätsangebot",
                "Tarifinfo": "Tarif"
            },
            color_discrete_sequence=ui.PALETTE
        )

        fig.update_traces(
            marker=dict(size=13, line=dict(width=1.5, color="white")),
            textposition="top center",
            textfont=dict(size=10, color="#4E6085")
        )
        sel.style_figure(fig)

        st.plotly_chart(
            fig,
            width="stretch"
        )

    # =================================================
    # PARETO-EFFIZIENTE TARIFSZENARIEN
    # =================================================

    with ui.card("pareto"):

        ui.section("Pareto-effiziente Tarifszenarien")

        st.markdown(
            "Die Mobilitätsangebote werden gewichtet zusammengefasst. Danach "
            "werden die **Pareto-effizienten** Szenarien bestimmt: Bei ihnen "
            "ist kein anderes Szenario in Einfachheit und Fairness gleichzeitig "
            "besser. Welches davon gewählt wird, ist eine Abwägung zwischen "
            "Einfachheit und Fairness."
        )

        groups = list(combined_results["System"].unique())

        # -------------------------------------------------
        # Gewichtung
        # -------------------------------------------------

        st.markdown("**Gewichtung der Mobilitätsangebote**")
        st.caption(
            "Wie stark zählt jedes Angebot in der gemeinsamen Bewertung? Die "
            "Gewichte ergeben immer zusammen 100 %."
        )

        # Standard: 80 % für die Linie, Rest gleich verteilt
        linie = next((g for g in groups if "lin" in g.lower()), None)

        raw_weights = {}
        remaining = 100

        if len(groups) == 1:
            raw_weights = {groups[0]: 100}
        elif len(groups) == 2:
            first, second = groups
            default = 80 if first == linie else 20 if second == linie else 50
            share = st.slider(
                f"Gewicht {first}  ·  Rest: {second}",
                min_value=0, max_value=100, value=default, step=5,
                format="%d %%", key="alpha_slider"
            )
            raw_weights = {first: share, second: 100 - share}
        else:
            for i, group in enumerate(groups[:-1]):
                default = min(remaining, 80 if group == linie else round(100 / len(groups)))
                raw_weights[group] = st.slider(
                    f"Gewicht {group}",
                    min_value=0, max_value=remaining, value=default, step=5,
                    format="%d %%", key=f"alpha_slider_{i}"
                ) if remaining > 0 else 0
                remaining -= raw_weights[group]
            raw_weights[groups[-1]] = remaining

        st.markdown(
            "**Gewichtung:** " + "  ·  ".join(
                f"{g} {w} %" for g, w in raw_weights.items()
            )
        )

        if sum(raw_weights.values()) <= 0:
            st.error("Mindestens ein Gewicht muss größer als 0 sein.")
            st.stop()

        plane, excluded = sel.plane_scores(combined_results, raw_weights)

        if excluded:
            st.warning(
                "Nicht bewertbar, weil ein Score fehlt: " + ", ".join(excluded)
            )

        if plane.empty:
            st.error("Kein Szenario ist vollständig bewertet.")
            st.stop()

        # Tarifstufen und Tarifart je Szenario und Angebot
        tarif = combined_results.pivot_table(
            index="Tarifszenario", columns="System",
            values="Tarifinfo", aggfunc="first"
        ).reindex(columns=groups)

        hover_info = {
            name: "<br>".join(f"{g}: {tarif.loc[name, g]}" for g in groups)
            for name in tarif.index
        }

        # -------------------------------------------------
        # Pareto-Diagramm und Liste
        # -------------------------------------------------

        st.plotly_chart(
            sel.plane_figure(plane, hover_info),
            width="stretch"
        )
        st.caption(
            "Die Pareto-Front ist als Linie gezeichnet: vom "
            "einfachsten zum fairsten Szenario. Blasse Punkte sind dominiert "
            "(ein anderes Szenario ist einfacher und fairer). Besser ist oben "
            "rechts. Mit der Maus über einem Punkt stehen Tarifstufen und "
            "Tarifart."
        )

        front = (
            plane[plane["Pareto"]]
            .sort_values("Einfachheit", ascending=False)
            .drop(columns="Pareto")
            .merge(tarif, left_on="Tarifszenario", right_index=True, how="left")
        )
        front.columns = [
            c if c in ("Tarifszenario", "Einfachheit", "Fairness") else f"Tarif {c}"
            for c in front.columns
        ]

        st.markdown(
            f"**{len(front)} von {len(plane)} Szenarien sind Pareto-effizient**, "
            "vom einfachsten zum fairsten:"
        )
        st.dataframe(
            front.style.format(score_format),
            width="stretch",
            hide_index=True
        )

    # -------------------------------------------------
    # Zurück
    # -------------------------------------------------

    if st.button("←  Zurück"):

        st.session_state.page = "upload"
        st.rerun()
