<p align="center">
  <img src="Logo.jpg" alt="TransFairTarif" width="220">
</p>

# TransFairTarif

TransFairTarif ist ein prototypisches Tool zum Vergleich von Tarifszenarien im öffentlichen
Verkehr. Es bewertet jedes Szenario nach **Einfachheit** und **Fairness** und
zeigt, welche Szenarien **Pareto-effizient** sind. Bei diesen Szenarien ist kein
anderes in beiden Kriterien zugleich besser.

Das Tool ist mit [Streamlit](https://streamlit.io) gebaut und läuft lokal im Browser.

## Funktionen

- **Tarifszenarien hochladen:** CSV- oder Excel-Dateien, eine Datei je
  Mobilitätsangebot und Tarifszenario.
- **Automatische Zuordnung** über den Dateinamen, zum Beispiel `Lin_1.csv`
  (Angebot „Lin“, Szenario „1“). Per Drag and Drop lässt sich die Zuordnung
  korrigieren.
- **Bewertung** jedes Mobilitätsangebots mit einem Einfachheits- und einem
  Fairness-Score (beide 0–1, höher ist besser), gewichtet nach Fahrgästen.
- **Tarifart erkennen:** Einheitstarif, Distanz- oder Zonentarif, mit
  Tarifstufen.
- **Pareto-Analyse:** Die Mobilitätsangebote werden mit einstellbaren Gewichten
  zusammengefasst. Danach werden die Pareto-effizienten Szenarien als Diagramm
  und Tabelle gezeigt.

## Installation

Voraussetzung ist Python 3.10 oder neuer.

```bash
git clone https://github.com/AImotion-Bavaria/TransFairTarif.git
cd TransFairTarif
python -m venv .venv
```

Umgebung aktivieren:

```bash
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

Pakete installieren:

```bash
pip install -r requirements.txt
```

## Start

```bash
streamlit run app_TFT.py
```

Das Tool öffnet sich unter <http://localhost:8501>.

## Eingabedaten

Jede Datei beschreibt ein Mobilitätsangebot in einem Tarifszenario. Jede Zeile
ist eine Fahrtbeziehung (von → nach).

| Spalte | Inhalt |
|---|---|
| `Distanz` | Fahrtdistanz in km |
| `Fahrpreis` | Preis der Fahrt in € |
| `von_latitude`, `von_longitude` | Breiten- und Längengrad der Starthaltestelle (Dezimalgrad) |
| Fahrgastspalte | Fahrgäste der Relation. Der Name muss „Fahrg“ oder „Passeng“ enthalten, z. B. `Fahrgäste` oder `Passengers` (Groß- und Kleinschreibung egal), aber nicht „Preis“ oder „Fare“. |

Die übrigen Spaltennamen müssen genau so geschrieben sein. Weitere Spalten
stören nicht.

- **Formate:** `.csv` (Komma, Semikolon oder Tab; bei Semikolon gilt das
  Dezimalkomma) und `.xlsx` (erstes Tabellenblatt).
- **Dateinamen:** `<Mobilitätsangebot>_<Tarifszenario>`, zum Beispiel
  `Lin_1.csv` und `Ond_1.xlsx`. Getrennt wird am ersten Unterstrich.

## Bewertung

Beide Kennzahlen werden je Mobilitätsangebot berechnet und liegen zwischen 0
und 1. Höher ist besser. Jede Relation zählt so viel wie ihre Fahrgäste.

### Einfachheit

Ein Tarif ist einfach, wenn man den Preis leicht aus der Strecke ablesen kann:
wenige Preise, keine Sprünge, längere Fahrten nie billiger.

$$
\text{Einfachheit} = w_1 \cdot \text{M1} + w_2 \cdot \text{M2} + \dots + w_5 \cdot \text{M5}
$$

| | Was wird gemessen? | Berechnung |
|---|---|---|
| **M1** Preissprünge | Wie oft springt der Preis um mehr als 1 € zwischen Relationen, die nach Distanz benachbart sind? | e<sup>−30 · Anteil der Sprünge</sup> |
| **M2** Tarifform | Wie einfach ist die Grundform des Tarifs? | Einheitspreis = 1 · Preis steigt mit der Distanz (fällt nie) = 0,5 · sonst = 0,25 |
| **M3** Folgerichtigkeit | Wird es nie billiger, wenn die Strecke länger wird? | 1 − Anteil der Schritte zur nächstlängeren Relation, bei denen der Preis sinkt |
| **M4** Preisvielfalt | Konzentrieren sich die Fahrgäste auf wenige Preise? | 1 − normierte Entropie der Verteilung der Fahrgäste auf die Preise |
| **M5** Nähe zur Geraden | Wie gut erklärt eine Gerade „Grundpreis + Preis je km“ den Fahrpreis? | 1 / (1 + mittlere quadratische Abweichung von der Regressionsgeraden in €) |

<sub>Die Relationen werden nach Distanz sortiert. M1 und M3 vergleichen jeweils
eine Relation mit der nächstlängeren. Die Gewichte wurden auf die Ergebnisse
einer Kundenbefragung zur Tarifwahrnehmung kalibriert: w1 = 0,096,
w2 = 0,125, w3 = 0,510, w4 = 0,086, w5 = 0,182. Code:
[`processing/simplicity_score.py`](processing/simplicity_score.py).</sub>

### Fairness

Ein Tarif ist fair, wenn jeder Kilometer ähnlich viel kostet und die Preise ab
einer Haltestelle nicht stark schwanken.

$$
\text{Fairness} = \alpha \cdot (1 - \text{Gini}) + (1 - \alpha) \cdot \text{Origin-Fairness}^{\gamma}
$$

| | Was wird gemessen? | Berechnung |
|---|---|---|
| **Gini** des km-Preises | Zahlen alle Fahrgäste ungefähr gleich viel je km? (0 = alle gleich, 1 = sehr ungleich) | Gini-Koeffizient des Preises je km, gewichtet mit Personen-km. Distanzen unter 0,75 km zählen als 0,75 km. |
| **Origin-Fairness** | Schwanken die Preise ab einer Starthaltestelle stark? | 1 − Mittel der Variationskoeffizienten (Standardabweichung / Mittelwert der Preise) je Starthaltestelle, gewichtet mit Fahrgästen |

<sub>Starthaltestellen werden an den Koordinaten `von_latitude` und
`von_longitude` erkannt. Ein großes γ bestraft schwankende Preise stark. Die
Parameter wurden auf die Ergebnisse einer Kundenbefragung zur
Tarifwahrnehmung kalibriert: α = 0,817, γ = 4. Code:
[`processing/fairness_score.py`](processing/fairness_score.py).</sub>

### Pareto-Analyse

Die Mobilitätsangebote eines Szenarios werden mit einstellbaren Gewichten
zusammengefasst. Pareto-effizient ist ein Szenario, wenn kein anderes in
Einfachheit und Fairness zugleich besser ist. Das Vorgehen folgt von Schkopp,
Baur, Steinhardt, *Designing Integrated Fare Systems*
([`processing/selection.py`](processing/selection.py)).

## Projektstruktur

```
app_TFT.py      Start der App
processing/     Berechnung: Einlesen, Einfachheit, Fairness, Tarifart, Pareto
ui/             Oberfläche: Layout, Zuordnungsraster, Erklärtexte
```

## Autor

vonschkopp

## Lizenz

GNU General Public License v3.0, siehe [LICENSE](LICENSE).
