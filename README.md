# peBs Kontaktsensoren-Prüfung

Tür- und Fensterkontakte in Home Assistant, die nach einem Neustart oder wegen eines Funkfehlers falsch stehen:

- **Prüfen und berichtigen:** liest das regelmäßige Lebenszeichen der Aqara-Kontakte (ZHA) und stellt einen falsch
  stehenden Kontakt richtig. „Das Fenster ist nicht geöffnet“ stellt einen Kontakt von Hand auf „zu“.
- **Überwachen:** schreibt alle Öffnungen und Schließungen mit und meldet auffällige Kontakte (flattern, viel zu
  viele Wechsel, nicht erreichbar) – Karte mit Hinweisen zum Abhaken und Protokoll je Kontakt.

Dies ist eine **Sicherung** der Dateien aus Home Assistant (Stand 01.01.2027, Karte 1.0.0). Keine Integration und noch nicht
für den Marketplace eingerichtet. Braucht Pyscript (Marketplace).

## Inhalt

| Datei | Inhalt |
| --- | --- |
| `pyscript/fensterkontakte_pruefen.py` | Lebenszeichen lesen, Kontakt berichtigen, Dienst `pyscript.fenster_ist_zu`; die Technik steht im Kopf der Datei |
| `pyscript/fensterkontakte_auffaellig.py` | Protokoll und Regeln für auffällige Kontakte (`sensor.fensterkontakte_auffaellig`) |
| `pyscript/kontakte_nach_neustart.py` | alter Weg „nach Neustart alle auf zu“ – in Home Assistant ausgeschaltet, nicht wieder einschalten |
| `www/peBs-kontakt-pruefung/peBs-kontakt-pruefung.js` | Karte `custom:pebs-kontakt-pruefung` |
| `www/peBs-kontakt-pruefung/CLAUDE.md` | Entwicklungsnotiz |
| `dashboards/karte-kontakt-pruefung.json` | Einstellungen der Karte im Dashboard |

Die Automationen und Helfer der einzelnen Fenster (Öffnungszeiten, Zähler, „Geöffnet seit“) tragen die Namen der Räume
und liegen deshalb nicht hier, sondern im privaten Sammel-Repo.

## Zurückspielen

Erster Weg ist immer die tägliche Sicherung von Home Assistant. Dieses Repo hilft, wenn nur ein Teil fehlt oder ein
älterer Stand gebraucht wird.

- **Dateien** (`www/`, `packages/`, `pyscript/`, `custom_templates/`, `themes/`): an dieselbe Stelle unter `/config/`
  kopieren. Karten aus `www/` danach mit „Cache leeren“ neu laden, Pyscript lädt geänderte Dateien selbst neu,
  ein neues Paket braucht einen Neustart von Home Assistant.
- **Automationen und Skripte:** den Eintrag in `automations.yaml` bzw. `scripts.yaml` einfügen (gleiche `id` bzw.
  gleicher Schlüssel ersetzt den alten), dann neu laden.
- **Helfer:** in der Oberfläche mit den Werten aus `helfer/` anlegen.
- **Dashboard:** Dashboard → Bearbeiten → Rohkonfigurationseditor → Inhalt der JSON-Datei einfügen.

## Haftungsausschluss

Privates Hobbyprojekt, kostenlos und ohne Gewähr. Die Nutzung erfolgt auf eigene Gefahr; für Schäden oder Ausfälle
wird keine Haftung übernommen.

*Private hobby project, provided free of charge and without warranty. Use at your own risk.*
