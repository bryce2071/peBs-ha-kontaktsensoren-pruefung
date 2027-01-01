"""Tür- und Fensterkontakte nach einem Neustart auf „zu“ setzen (Pyscript).

Die Aqara-Kontakte (ZHA) melden sich nur, wenn sich etwas ändert, und lassen sich nicht abfragen.
Wird eine Tür oder ein Fenster geschlossen, während Home Assistant neu startet, geht die Meldung
verloren, und HA stellt danach den alten Zustand „offen“ wieder her. Dann heizt ThermoSmart im Raum
nicht mehr (Fenstererkennung), bis sich der Sensor wieder meldet.

Gewünscht am 30.11.2026: Nach jedem Neustart gelten die Kontakte als geschlossen. Die Automation
„Fenster & Türen: nach Neustart auf geschlossen setzen“ ruft dazu kurz nach dem Start diesen Dienst
mit allen ZHA-Kontakten auf, die HA dann noch mit dem alten Zustand „offen“ führt.
Geändert wird nur der in HA angezeigte Zustand; die nächste echte Meldung des Sensors (Öffnen oder
Schließen) überschreibt ihn. Ein Fenster, das beim Neustart wirklich offen ist, gilt deshalb als zu,
bis es das nächste Mal bewegt wird.
"""


@service
def kontakte_auf_zu_setzen(entity_ids=None):
    """yaml
name: Kontakte auf zu setzen
description: >-
  Setzt die angegebenen Tür- und Fensterkontakte in Home Assistant auf „zu“, wenn sie gerade
  „offen“ zeigen. Geändert wird nur der angezeigte Zustand; die nächste echte Meldung des Sensors
  überschreibt ihn. Gedacht für die Zeit direkt nach einem Neustart.
fields:
  entity_ids:
    name: Kontakte
    description: Kontaktsensoren, die auf „zu“ gesetzt werden sollen.
    required: true
    selector:
      entity:
        domain: binary_sensor
        multiple: true
"""
    ids = entity_ids or []
    if isinstance(ids, str):
        ids = [x.strip() for x in ids.split(",") if x.strip()]
    gesetzt = []
    for eid in ids:
        eid = str(eid)
        if not eid.startswith("binary_sensor."):
            log.warning("Kontakte auf zu: " + eid + " ist kein binary_sensor, übersprungen")
            continue
        try:
            if state.get(eid) != "on":
                continue
            state.set(eid, "off", new_attributes=state.getattr(eid))
            gesetzt.append(eid)
        except NameError:
            log.warning("Kontakte auf zu: " + eid + " gibt es nicht")
    if gesetzt:
        log.info("Kontakte nach Neustart auf zu gesetzt: " + ", ".join(gesetzt))
