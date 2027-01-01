# peBs Kontakt-Prüfung – Entwicklungsnotiz

Kein GitHub-Repo; Dateien liegen in der Home-Assistant-Konfiguration. Gewünscht am 28.12.2026: alle Kontaktsensoren
überwachen, jede Öffnung und Schließung aufschreiben und mit einer orangen Notiz melden, wenn etwas nicht stimmt
(Fehlstellung, Fehlfunktion, viel zu viele Öffnungen).

## Aufbau

| Teil | Datei |
|---|---|
| Echte Meldungen der Aqara-Kontakte → Ereignis `pebs_kontakt` (`entity_id`, `art`, `offen`) | `pyscript/fensterkontakte_pruefen.py` (`melden`) |
| Protokoll, Regeln, Hinweise, Dienste | `pyscript/fensterkontakte_auffaellig.py` (Regeln und Grenzen im Dateikopf und in `GRENZEN`) |
| Anfangsbestand 18.–28.12.2026 aus dem Verlauf, ohne Fehler rund um Neustarts (wird nur einmal gelesen) | `pyscript/fensterkontakte_anfang.json` |
| Karte `custom:pebs-kontakt-pruefung`, Zeile `custom:pebs-kontakt-hinweise` | `www/peBs-kontakt-pruefung/peBs-kontakt-pruefung.js` (bei Änderungen `VERSION` und `?v=` der Ressource erhöhen) |
| Bild der Startkarte | `www/peBs-hinweisbilder/kontaktsensor-pruefen.svg` |
| Orange Zahl am Menü „Haus“ und am Tab | `www/peBs-menue-zahlen/peBs-menue-zahlen.js` (KARTEN, Unterpunkt `auffaellig`, ab 2.8.0) |

- Anzeige: Dashboard „Haus“ (`dashboard-hausanalyse`), Tab „Batterien & Fenster“, Bereich „Fenster & Türen“; auf der
  Startseite (`lovelace`, erster Abschnitt) die Karte „Kontaktsensor prüfen“ nach „Raumsensor meldet sich nicht“, sichtbar,
  wenn `sensor.fensterkontakte_auffaellig` über 0 ist. Ausblenden: `input_datetime.ausgeblendet_bis_kontaktsensoren`,
  beendet von der Automation „Haus-Hinweise ausblenden – zurücksetzen“, sobald nichts mehr offen ist.
- Dienste: `pyscript.fensterkontakte_protokoll` (alles für die Karte), `pyscript.fensterkontakte_antwort`.
- Speicher: `.storage/pebs_fensterkontakte_protokoll`. Das Protokoll nie nach `www/` legen – das ist ohne Anmeldung lesbar.

## Regeln

- Nie den Zustand der ZHA-Kontakte auswerten, nur `pebs_kontakt`: Rund um Neustarts springt der Zustand für 20 bis 60
  Sekunden falsch auf „offen“ (18.–28.12.2026 rund 70-mal, oft an mehreren Kontakten in derselben Sekunde).
- Ein Hinweis je Kontakt mit einem oder mehreren Gründen; er bleibt, bis er beantwortet ist.
- Nicht erreichbare Kontakte zählen hier nicht (dafür gibt es „Batterie austauschen“).
- „Niemand zu Hause“ ist keine Regel: Für drei der vier Personen kennt Home Assistant den Aufenthaltsort nicht.
- Beim Einbau aufgefallen: Der Nuki-Türsensor der Haustür wechselte rund 16.000-mal in 24 Stunden.
- Die Erklärung für den Nutzer steht zugeklappt in der Karte („So funktioniert die Kontakt-Überwachung“) – mitpflegen.
