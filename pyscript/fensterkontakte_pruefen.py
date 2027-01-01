"""Tür- und Fensterkontakte prüfen und berichtigen (Pyscript).

Problem: Die Aqara-Kontakte (lumi.sensor_magnet.aq2 an ZHA) melden Öffnen und Schließen nur einmal.
Startet Home Assistant in diesem Moment neu, geht die Meldung verloren und der alte Zustand bleibt
stehen. Abfragen lassen sich die Kontakte nicht, sie schlafen fast immer.

Lösung: Etwa alle 50 Minuten schickt jeder Kontakt von selbst ein Lebenszeichen (Attribut 0xFF01).
Darin steht neben der Batteriespannung auch, ob er gerade offen oder zu ist (Feld 100: 1 = offen,
0 = zu). ZHA wertet dieses Feld nicht aus. Dieses Skript liest es mit und berichtigt den Kontakt in
ZHA, falls er falsch steht. Dadurch stimmen auch alle Anzeigen, Automationen und ThermoSmart.

Nach einem Neustart gilt: Der letzte bekannte Zustand bleibt stehen (offen bleibt offen), bis der
Kontakt ihn mit der nächsten Meldung bestätigt oder berichtigt.

Von Hand auf zu (seit 28.12.2026): Der Dienst pyscript.fenster_ist_zu gehört zum Knopf „Das Fenster ist
nicht geöffnet“ auf den Karten „… bitte schließen“. Er stellt den Kontakt in ZHA auf zu und merkt sich das
(lager["von_hand"], gespeichert in .storage/pebs_fensterkontakte, gilt auch nach einem Neustart). Meldet der
Kontakt im Lebenszeichen weiter „offen“, bleibt er trotzdem zu. Das endet, sobald der Kontakt selbst „zu“
meldet oder eine echte Bewegung (Attribut 0x0000) kommt. Grenze: Hängt der Kontakt auf „offen“ fest, meldet
er ein echtes Öffnen nicht, bis er einmal „zu“ erkannt hat.

Anzeige: sensor.fensterkontakte_pruefung (Zustand je Kontakt, zuletzt bestätigt, Berichtigungen).
Benutzt Interna von ZHA. Ändern sie sich nach einem Update, steht im Sensor „nicht aktiv“ bzw. eine
Warnung im Protokoll; die Kontakte arbeiten dann wie ohne dieses Skript.
Gewünscht am 25.12.2026, ersetzt die Automation „nach Neustart auf geschlossen setzen“.
"""


@pyscript_compile
def _verbinden(hass):
    """Hört bei allen Kontakten mit. Mehrfacher Aufruf ist erlaubt (z. B. nach ZHA-Neuladen)."""
    import logging
    from homeassistant.helpers import device_registry as dr, entity_registry as er
    from homeassistant.util import dt as dt_util

    protokoll = logging.getLogger("custom_components.pyscript.fensterkontakte_pruefen")
    MODELL = "lumi.sensor_magnet.aq2"
    SENSOR = "sensor.fensterkontakte_pruefung"
    lager = hass.data.setdefault("pebs_fensterkontakte", {"kontakte": {}, "korrekturen": []})
    kontakte = lager["kontakte"]
    if "von_hand" not in lager:
        from homeassistant.helpers.storage import Store
        lager["von_hand"] = {}
        lager["speicher"] = Store(hass, 1, "pebs_fensterkontakte")

        async def laden():
            for ieee, um in ((await lager["speicher"].async_load()) or {}).items():
                lager["von_hand"].setdefault(ieee, um)
            anzeigen()

        hass.async_create_task(laden())
    von_hand = lager["von_hand"]

    def setzen(on_off, wert):
        # Eigene Änderung, zählt nicht als Bewegung des Kontakts
        lager["eigene"] = True
        try:
            on_off.update_attribute(0x0000, wert)
        finally:
            lager["eigene"] = False

    def merken(ieee, um):
        vorher = von_hand.pop(ieee, None)
        if um:
            von_hand[ieee] = um
        if vorher != um:
            lager["speicher"].async_delay_save(lambda: dict(von_hand), 1)

    def melden(ieee, art, offen):
        # Für pyscript/fensterkontakte_auffaellig.py: was der Kontakt selbst meldet, unabhängig von der Anzeige
        eid = entitaet(ieee)
        if eid:
            hass.bus.async_fire("pebs_kontakt", {"entity_id": eid, "art": art, "offen": bool(offen)})

    def auf_zu(ieee):
        melden(ieee, "von_hand", False)
        setzen(kontakte[ieee]["cluster"], False)
        merken(ieee, dt_util.now().isoformat(timespec="seconds"))
        bestaetigt(ieee, "von Hand")

    def entitaet(ieee):
        # Kennungen gelten nur je Eintrag (seit HA 2026.8), deshalb den ZHA-Eintrag mitgeben
        verzeichnis = dr.async_get(hass)
        geraet = None
        for eintrag in hass.config_entries.async_entries("zha"):
            geraet = verzeichnis.async_get_device_by_identifier(("zha", ieee), eintrag.entry_id)
            if geraet is not None:
                break
        if geraet is None:
            return None
        for e in er.async_entries_for_device(er.async_get(hass), geraet.id):
            if e.domain == "binary_sensor" and e.platform == "zha" and "opening" in (
                    e.device_class, e.original_device_class):
                return e.entity_id
        return None

    def anzeigen():
        liste = []
        for ieee, k in kontakte.items():
            eid = entitaet(ieee)
            st = hass.states.get(eid) if eid else None
            if st is None:
                continue
            name = st.name
            for ende in (" Fensterstatus", " Opening", " Öffnung"):
                name = name.removesuffix(ende)
            liste.append({
                "name": name, "entity_id": eid,
                "zustand": {"on": "offen", "off": "zu"}.get(st.state, "nicht erreichbar"),
                "bestaetigt_um": k["um"], "durch": k["durch"], "von_hand_seit": von_hand.get(ieee),
            })
        liste.sort(key=lambda x: (len(x["name"].split(" ")[0]), x["name"]))
        wartet = [x for x in liste if x["bestaetigt_um"] is None and x["zustand"] != "nicht erreichbar"]
        if not liste:
            text = "nicht aktiv"
        elif wartet:
            text = str(len(wartet)) + " noch unbestätigt"
        else:
            text = "alle bestätigt"
        hass.states.async_set(SENSOR, text, {
            "friendly_name": "Fensterkontakte Prüfung", "icon": "mdi:window-closed-check",
            "kontakte": liste, "korrekturen": list(lager["korrekturen"]),
        })

    def bestaetigt(ieee, durch):
        kontakte[ieee]["um"] = dt_util.now().isoformat(timespec="seconds")
        kontakte[ieee]["durch"] = durch
        # Erst anzeigen, wenn ZHA den neuen Zustand übernommen hat
        hass.loop.call_later(1, anzeigen)

    def lebenszeichen(ieee, basis, on_off):
        def empfangen(ereignis):
            if ereignis.attribute_id != 0xFF01:
                return
            wert = basis._parse_aqara_attributes(ereignis.value).get("0xff01-100")
            if wert not in (0, 1):
                return
            melden(ieee, "lebenszeichen", wert)
            durch = "Lebenszeichen"
            if wert == 0:
                merken(ieee, None)
            elif ieee in von_hand:
                wert, durch = 0, "von Hand"
            alt = on_off.get("on_off")
            if alt is None or bool(alt) != bool(wert):
                setzen(on_off, bool(wert))
                eintrag = {"entity_id": entitaet(ieee), "um": dt_util.now().isoformat(timespec="seconds"),
                           "auf": "offen" if wert else "zu"}
                lager["korrekturen"] = ([eintrag] + lager["korrekturen"])[:10]
                protokoll.info("Berichtigt: %s ist %s", eintrag["entity_id"], eintrag["auf"])
            bestaetigt(ieee, durch)
        return empfangen

    def bewegung(ieee):
        def empfangen(ereignis):
            if ereignis.attribute_id == 0x0000 and not lager.get("eigene"):
                melden(ieee, "bewegung", ereignis.value)
                merken(ieee, None)
                bestaetigt(ieee, "Bewegung")
        return empfangen

    lager["auf_zu"] = auf_zu
    lager["entitaet"] = entitaet
    proxy = getattr(hass.data.get("zha"), "gateway_proxy", None)
    if proxy is None:
        return 0
    neu = 0
    for geraet in list(proxy.gateway.application_controller.devices.values()):
        if geraet.model != MODELL:
            continue
        ep = geraet.endpoints.get(1)
        if ep is None or 6 not in ep.out_clusters:
            continue
        on_off = ep.out_clusters[6]
        ieee = str(geraet.ieee)
        vorher = kontakte.get(ieee)
        if vorher and vorher["cluster"] is on_off and vorher["ab"]:
            continue
        if vorher:
            for ab in vorher["ab"]:
                ab()
        ab = []
        for basis in (ep.in_clusters.get(0), ep.out_clusters.get(0)):
            if basis is None or not hasattr(basis, "_parse_aqara_attributes"):
                continue
            ab.append(basis.on_event("attribute_report", lebenszeichen(ieee, basis, on_off)))
        ab.append(on_off.on_event("attribute_report", bewegung(ieee)))
        kontakte[ieee] = {"cluster": on_off, "ab": ab,
                          "um": vorher["um"] if vorher else None,
                          "durch": vorher["durch"] if vorher else None}
        neu += 1
    anzeigen()
    return neu


@pyscript_compile
def _kontakt_auf_zu(hass, entity_id):
    """Stellt einen Aqara-Kontakt in ZHA auf zu. False, wenn es keiner der angebundenen Kontakte ist."""
    lager = hass.data.get("pebs_fensterkontakte") or {}
    if "auf_zu" not in lager:
        return False
    for ieee in list(lager["kontakte"]):
        if lager["entitaet"](ieee) == entity_id:
            lager["auf_zu"](ieee)
            return True
    return False


@service
def fenster_ist_zu(entity_id=None):
    """yaml
name: Fenster ist zu
description: >-
  Stellt einen Tür- oder Fensterkontakt auf zu, wenn er fälschlich offen zeigt. Bleibt so, bis der Kontakt
  selbst zu meldet oder wieder bewegt wird.
fields:
  entity_id:
    name: Kontakt
    description: Kontakt, der fälschlich offen zeigt.
    required: true
    selector:
      entity:
        domain: binary_sensor
"""
    eid = str(entity_id or "")
    if not eid.startswith("binary_sensor."):
        log.warning("Fenster ist zu: kein Kontakt angegeben")
        return
    if state.get(eid) != "on":
        return
    if _kontakt_auf_zu(hass, eid):
        log.info("Von Hand auf zu gestellt: " + eid)
    else:
        # Kein Aqara-Kontakt (Haustür): nur der angezeigte Zustand, bis zur nächsten Meldung
        state.set(eid, "off", new_attributes=state.getattr(eid))
        log.info("Von Hand auf zu gestellt (nur Anzeige): " + eid)


@pyscript_compile
def _trennen(hass):
    for k in (hass.data.get("pebs_fensterkontakte") or {}).get("kontakte", {}).values():
        for ab in k["ab"]:
            ab()
        k["ab"] = []


@time_trigger("startup", "cron(*/2 * * * *)")
def fensterkontakte_verbinden():
    """Beim Start und danach alle 2 Minuten: neue oder neu geladene Kontakte anbinden."""
    neu = _verbinden(hass)
    if neu:
        log.info("Fensterkontakte: " + str(neu) + " Kontakte angebunden")


@time_trigger("shutdown")
def fensterkontakte_trennen():
    _trennen(hass)
