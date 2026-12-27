# Sonnensuche

Beantwortet eine Frage: Wo ist die nächste Sonne? Karte mit Sonnenfläche, Distanz und Richtung, Prognose für 5 Tage.
Adresse: https://renewieser-alt.github.io/Sonnensuche/

Die App besteht aus `index.html` und `vendor/leaflet/`.

## spots.json nicht löschen

Die App selbst zeigt keine Pumptracks und Bikeparks mehr. `spots.json` bleibt trotzdem hier, weil die Pumptrack-Seite
im Repo Bikeparks (`pumptrack/`) ihre Standorte daraus lädt und die Warnmail (`tools/waechter.gs`) ihr Alter prüft.
Dazu gehören `.github/workflows/spots.yml` (wöchentlich), `.github/scripts/spots.py` und `pumptracks_extra.json`.
