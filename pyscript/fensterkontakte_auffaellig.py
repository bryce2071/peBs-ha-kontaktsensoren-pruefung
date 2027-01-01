"""Kontaktsensoren überwachen: Protokoll aller Öffnungen und Schließungen, Auffälligkeiten melden (Pyscript).

Gewünscht am 28.12.2026: alle Tür- und Fensterkontakte mitschreiben und mit einer orangen Notiz melden, wenn etwas nicht
stimmt (Magnet verrutscht, Wackelkontakt, viel zu viele Öffnungen), damit der Nutzer es prüfen kann.

Woher die Daten kommen: pyscript/fensterkontakte_pruefen.py meldet jede echte Nachricht der Aqara-Kontakte als Ereignis
„pebs_kontakt“ (entity_id, art: bewegung | lebenszeichen | von_hand, offen). Bewusst nicht aus dem Zustand in Home
Assistant: Rund um Neustarts springt die Anzeige kurz auf „offen“, ohne dass sich ein Fenster bewegt. Der Nuki-Türsensor
kommt aus seinem Zustand, „nicht verfügbar“ zählt nicht.

Regeln (GRENZEN, je Kontakt; nur, was nach dem letzten „erledigt“ passiert ist):
  widerspruch  meldet im Lebenszeichen weiter „offen“, obwohl er mit dem Knopf auf zu gestellt wurde → Magnet zu weit weg
  hand         Knopf „nicht geöffnet“ mindestens 2-mal in 30 Tagen gebraucht
  flattern     viele Wechsel innerhalb von 5 Sekunden (8 in 24 Stunden oder 20 in 7 Tagen; einmal Nachprellen beim
               Schließen sind 2 und normal)
  unruhig      6 Öffnungen in 10 Minuten
  viele        in 24 Stunden mehr Öffnungen als max(10 Fenster / 20 Tür, 3-mal so viele wie üblich, höchstens 40)
  verpasst     2-mal in 7 Tagen kam eine Meldung nicht an (ohne Neustart dazwischen) → Funk oder Batterie
  verriegelt   Haustür: meldet „offen“, während das Schloss verriegelt ist (3-mal in 24 Stunden)
Ein Hinweis bleibt stehen, bis er beantwortet ist (offen[…]["bis"] = später), auch wenn es sich beruhigt hat.
Nicht erreichbare Kontakte melden schon die Karten „Batterie austauschen“, hier zählen sie nicht noch einmal.

Anzeige: sensor.fensterkontakte_auffaellig (Zahl offener Hinweise), Karte custom:pebs-kontakt-pruefung
(www/peBs-kontakt-pruefung/, dort auch die CLAUDE.md). Dienste: pyscript.fensterkontakte_protokoll (alles für die Karte),
pyscript.fensterkontakte_antwort (erledigt, nichts_zu_tun, spaeter, offen, zurueck).
Gespeichert in .storage/pebs_fensterkontakte_protokoll: Protokoll 90 Tage, höchstens 60 Einträge je Kontakt und Tag
(darüber nur gezählt – der Nuki-Türsensor kam auf 16.000 Wechsel am Tag), Zähler je Stunde 30 Tage.
"""


@pyscript_compile
def _bauen(hass):
    """Legt Speicher und Zuhörer an; mehrfacher Aufruf ist erlaubt."""
    import os
    import json
    from datetime import datetime
    from homeassistant.core import callback
    from homeassistant.helpers.event import async_track_state_change_event
    from homeassistant.helpers.storage import Store
    from homeassistant.util import dt as dt_util

    SENSOR = "sensor.fensterkontakte_auffaellig"
    QUELLE = "sensor.fensterkontakte_pruefung"
    NUKI = "binary_sensor.haustur_schloss_nuki_pro5_door_sensor"
    SCHLOSS = "lock.haustur_schloss_nuki_pro5"
    TAG = 86400
    GRENZEN = {"kurz_s": 5, "kurz_tag": 8, "kurz_woche": 20, "unruhig": 6, "unruhig_s": 600, "fenster": 10, "tuer": 20,
               "hoechstens": 40, "verpasst": 2, "hand": 2, "verriegelt": 3, "log_tag": 60}
    TITEL = {
        "widerspruch": "Meldet „offen“, obwohl zu ist", "hand": "Musste schon öfter von Hand auf zu gestellt werden",
        "flattern": "Springt ständig zwischen offen und zu", "unruhig": "Viele Öffnungen in wenigen Minuten",
        "viele": "Ungewöhnlich viele Öffnungen", "verpasst": "Meldungen gehen verloren",
        "verriegelt": "Meldet „offen“ bei verriegelter Tür",
    }
    MAGNET = ("Abstand zwischen Sensor und Magnet prüfen: geschlossen höchstens etwa 1 bis 2 cm, die Markierungen "
              "gegenüber, beide fest angeklebt. ")
    TUN = {
        "widerspruch": MAGNET + "Danach einmal öffnen und schließen – dann muss „zu“ kommen.",
        "hand": MAGNET + "Danach einmal öffnen und schließen.",
        "flattern": MAGNET + "Bleibt es dabei, den Sensor tauschen oder neu anlernen.",
        "unruhig": "War das jemand von euch, wähle „nichts zu tun“. Sonst: " + MAGNET,
        "viele": "War das jemand von euch, wähle „nichts zu tun“. Sonst: " + MAGNET,
        "verpasst": "Batterie prüfen (CR1632) und den Funkweg: Steht ein Zigbee-Gerät mit Stecker in der Nähe?",
        "verriegelt": "Türsensor in der Nuki-App neu kalibrieren und den Abstand des Magneten prüfen.",
    }

    neu = "pebs_kontaktprotokoll" not in hass.data
    lager = hass.data.setdefault("pebs_kontaktprotokoll", {"bereit": False, "warten": [], "ab": []})
    if neu:
        lager["speicher"] = Store(hass, 1, "pebs_fensterkontakte_protokoll")
        lager["d"] = {}
    for ab in lager["ab"]:
        ab()
    lager["ab"] = []

    def jetzt():
        return dt_util.now().timestamp()

    def std(ts):
        return datetime.fromtimestamp(ts, dt_util.now().tzinfo).strftime("%Y-%m-%dT%H")

    def iso(ts):
        return datetime.fromtimestamp(ts, dt_util.now().tzinfo).isoformat(timespec="seconds") if ts else None

    def teil(name):
        return lager["d"].setdefault(name, {})

    def speichern():
        lager["zu_sichern"] = False
        lager["gesichert"] = jetzt()
        lager["speicher"].async_delay_save(lambda: lager["d"], 1)

    def sichern():
        # Geschrieben wird höchstens alle 10 Minuten (auswerten), nach einer Antwort und beim Beenden sofort
        lager["zu_sichern"] = True

    def quelle():
        st = hass.states.get(QUELLE)
        return {x["entity_id"]: x for x in ((st.attributes.get("kontakte") if st else None) or [])}

    def kontakte():
        aus = {e: x["name"] for e, x in quelle().items()}
        teil("namen").update(aus)
        aus = dict(teil("namen"))
        if hass.states.get(NUKI) is not None:
            aus[NUKI] = "Haustür (Nuki-Türsensor)"
        return aus

    def halt(eid):
        """Seit wann von Hand auf zu gestellt (Zeitstempel) oder None"""
        x = (quelle().get(eid) or {}).get("von_hand_seit")
        return datetime.fromisoformat(x).timestamp() if x else None

    def zaehle(eid, ts, feld):
        z = teil("stunden").setdefault(eid, {}).setdefault(std(ts), [0, 0, 0])
        z[feld] += 1

    def notieren(eid, ts, offen, art):
        log = teil("log").setdefault(eid, [])
        grenze = ts - TAG
        if sum(1 for x in log[-GRENZEN["log_tag"]:] if x[0] > grenze) < GRENZEN["log_tag"]:
            log.append([round(ts, 1), 1 if offen else 0, art])

    def start_dazwischen(a, b):
        return any(a <= s <= b for s in lager["d"].get("starts", []))

    def verarbeiten(eid, art, offen, ts):
        letzt = teil("letzt").get(eid)  # [Zeit der letzten Änderung, offen] – so, wie der Kontakt selbst es gemeldet hat
        if art == "von_hand":
            teil("hand").setdefault(eid, []).append(round(ts))
            notieren(eid, ts, False, "h")
        elif art == "lebenszeichen":
            teil("zeichen")[eid] = round(ts)
            if offen and halt(eid):
                teil("widerspruch")[eid] = round(ts)
            if letzt and bool(letzt[1]) != offen:
                if not halt(eid) and not start_dazwischen(letzt[0], ts):
                    teil("verpasst").setdefault(eid, []).append(round(ts))
                notieren(eid, ts, offen, "l")
                teil("letzt")[eid] = [round(ts, 1), offen]
            elif not letzt:
                teil("letzt")[eid] = [round(ts, 1), offen]
        else:
            teil("zeichen")[eid] = round(ts)
            if letzt and bool(letzt[1]) == offen:
                if not halt(eid) and not start_dazwischen(letzt[0], ts):
                    teil("verpasst").setdefault(eid, []).append(round(ts))
            elif letzt and ts - letzt[0] <= GRENZEN["kurz_s"]:
                zaehle(eid, ts, 1)
            if offen:
                zaehle(eid, ts, 0)
                if eid == NUKI:
                    s = hass.states.get(SCHLOSS)
                    if s is not None and s.state == "locked" and ts - s.last_changed.timestamp() > 30:
                        zaehle(eid, ts, 2)
            notieren(eid, ts, offen, "b")
            teil("letzt")[eid] = [round(ts, 1), offen]
        sichern()

    def summe(eid, feld, seit):
        """Zähler ab einem Zeitpunkt; angefangene Stunden davor zählen nicht"""
        ab = std(seit + 3599)
        return sum(z[feld] for k, z in teil("stunden").get(eid, {}).items() if k >= ab)

    def je_tag(eid):
        aus = {}
        for k, z in teil("stunden").get(eid, {}).items():
            aus[k[:10]] = aus.get(k[:10], 0) + z[0]
        return aus

    def ueblich(eid):
        """Mittlere Öffnungen je Tag der letzten 14 Tage ohne heute und gestern (Median), None = noch zu wenig Tage"""
        t = jetzt()
        log = teil("log").get(eid)
        beginn = log[0][0] if log else t
        tage = je_tag(eid)
        werte = [tage.get(iso(t - i * TAG)[:10], 0) for i in range(2, 16) if t - i * TAG > beginn]
        if len(werte) < 4:
            return None
        werte.sort()
        return werte[len(werte) // 2]

    def ist_tuer(name):
        return "tür" in name.lower()

    def pruefen(eid, name):
        """Gibt {regel: Text} zurück – was gerade auffällt"""
        t = jetzt()
        ab = teil("ab").get(eid, 0)
        seit = max(ab, t - TAG)
        aus = {}
        h, w = halt(eid), teil("widerspruch").get(eid, 0)
        if h and w > max(h, ab):
            aus["widerspruch"] = ("Du hast ihn auf „geschlossen“ gestellt, der Sensor meldet aber weiter „offen“ "
                                  "(zuletzt " + iso(w)[11:16] + " Uhr). Sehr wahrscheinlich ist der Magnet zu weit weg oder verrutscht. "
                                  "Ein echtes Öffnen bemerkt der Sensor so nicht.")
        hand = [x for x in teil("hand").get(eid, []) if x > max(ab, t - 30 * TAG)]
        if len(hand) >= GRENZEN["hand"]:
            aus["hand"] = str(len(hand)) + "-mal in den letzten 30 Tagen musstest du den Sensor von Hand auf „geschlossen“ stellen."
        auf, kurz = summe(eid, 0, seit), summe(eid, 1, seit)
        kurz7 = summe(eid, 1, max(ab, t - 7 * TAG))
        if kurz >= GRENZEN["kurz_tag"] or kurz7 >= GRENZEN["kurz_woche"]:
            n, wann = (kurz, "24 Stunden") if kurz >= GRENZEN["kurz_tag"] else (kurz7, "7 Tagen")
            aus["flattern"] = (f"{n:,}".replace(",", ".") + "-mal in " + wann + " wechselte er innerhalb von 5 Sekunden zwischen "
                               "offen und zu. So schnell bewegt niemand ein Fenster oder eine Tür: Der Magnet sitzt am Rand "
                               "der Reichweite, oder der Sensor ist defekt.")
        zeiten = [x[0] for x in teil("log").get(eid, []) if x[1] and x[2] == "b" and x[0] > seit]
        n = GRENZEN["unruhig"]
        for i in range(len(zeiten) - n + 1):
            if zeiten[i + n - 1] - zeiten[i] <= GRENZEN["unruhig_s"]:
                if "flattern" not in aus:
                    aus["unruhig"] = str(n) + " Öffnungen in 10 Minuten (" + iso(zeiten[i])[11:16] + " Uhr)."
                break
        u = ueblich(eid)
        grenze = min(GRENZEN["hoechstens"], max(GRENZEN["tuer" if ist_tuer(name) else "fenster"], 3 * (u or 0)))
        if auf >= grenze:
            aus["viele"] = (f"{auf:,}".replace(",", ".") + " Öffnungen in 24 Stunden"
                            + (", üblich sind etwa " + str(u) + " am Tag." if u else "."))
        weg = [x for x in teil("verpasst").get(eid, []) if x > max(ab, t - 7 * TAG)]
        if len(weg) >= GRENZEN["verpasst"]:
            aus["verpasst"] = (str(len(weg)) + "-mal in 7 Tagen kam ein Öffnen oder Schließen nicht in Home Assistant an. "
                               "Das liegt eher an Batterie oder Funk als am Magneten.")
        if eid == NUKI and summe(eid, 2, seit) >= GRENZEN["verriegelt"]:
            aus["verriegelt"] = (f"{summe(eid, 2, seit):,}".replace(",", ".") + "-mal in 24 Stunden „offen“ gemeldet, während die Tür "
                                 "verriegelt war – das kann nicht stimmen.")
        ruhe = teil("ruhe").get(eid, [])
        return {k: v for k, v in aus.items() if k not in ruhe}

    def auswerten():
        if not lager["bereit"]:
            return
        t = jetzt()
        offen = teil("offen")
        namen = kontakte()
        vorher = [(e, sorted(x["gruende"]), x.get("bis")) for e, x in offen.items()]
        for eid, name in namen.items():
            gruende = pruefen(eid, name)
            if gruende:
                x = offen.setdefault(eid, {"seit": round(t), "gruende": {}})
                for k, text in gruende.items():
                    x["gruende"][k] = {"text": text, "zuletzt": round(t)}
        for eid, x in offen.items():
            if x.get("bis") and x["bis"] <= t:
                x.pop("bis")
        if [(e, sorted(x["gruende"]), x.get("bis")) for e, x in offen.items()] != vorher:
            speichern()
        elif lager.get("zu_sichern") and t - lager.get("gesichert", 0) > 600:
            speichern()
        zu_pruefen = [e for e, x in offen.items() if not x.get("bis")]
        liste = [{"entity_id": e, "name": namen.get(e, e), "seit": iso(offen[e]["seit"]),
                  "grund": " · ".join(TITEL[k] for k in offen[e]["gruende"])} for e in zu_pruefen]
        liste.sort(key=lambda x: x["name"])
        hass.states.async_set(SENSOR, str(len(liste)), {
            "friendly_name": "Fensterkontakte auffällig", "icon": "mdi:magnet-on", "hinweise": liste,
            "zurueckgestellt": len(offen) - len(liste)})

    def aufraeumen():
        t = jetzt()
        for log in teil("log").values():
            log[:] = [x for x in log if x[0] > t - 90 * TAG]
        alt = std(t - 30 * TAG)
        for z in teil("stunden").values():
            for k in [k for k in z if k < alt]:
                z.pop(k)
        for name in ("hand", "verpasst"):
            for li in teil(name).values():
                li[:] = [x for x in li if x > t - 60 * TAG]
        lager["d"]["starts"] = lager["d"].get("starts", [])[-100:]
        sichern()

    def anfang(eintraege):
        """Einmalig: echte Bewegungen der letzten 10 Tage aus dem Verlauf (ohne Fehler rund um Neustarts)"""
        if lager["d"].get("anfang") or not eintraege:
            return
        for eid, a, z in eintraege:
            log = teil("log").setdefault(eid, [])
            log.append([a, 1, "r"])
            zaehle(eid, a, 0)
            if z:
                log.append([z, 0, "r"])
                if z - a <= GRENZEN["kurz_s"]:
                    zaehle(eid, z, 1)
        lager["d"]["beginn"] = min(x[1] for x in eintraege)
        lager["d"]["anfang"] = True

    def antwort(eid, status, tage):
        offen = teil("offen")
        alles = {n: teil(n).get(eid) for n in ("offen", "ab", "ruhe")}
        if status == "zurueck":
            alt = teil("vorher").pop(eid, None)
            if alt is None:
                return {"ok": False, "text": "Es gibt nichts rückgängig zu machen."}
            for n, w in alt.items():
                if w is None:
                    teil(n).pop(eid, None)
                else:
                    teil(n)[eid] = w
        elif status == "offen":
            if eid in offen:
                offen[eid].pop("bis", None)
        elif eid not in offen:
            return {"ok": False, "text": "Dieser Hinweis ist schon beantwortet."}
        elif status in ("erledigt", "nichts_zu_tun", "spaeter"):
            teil("vorher")[eid] = json.loads(json.dumps(alles))
            if status == "spaeter":
                offen[eid]["bis"] = round(jetzt() + max(1, float(tage or 1)) * TAG)
            else:
                if status == "nichts_zu_tun":
                    teil("ruhe")[eid] = sorted(set(teil("ruhe").get(eid, [])) | set(offen[eid]["gruende"]))
                offen.pop(eid)
                teil("ab")[eid] = round(jetzt())
        else:
            return {"ok": False, "text": "Unbekannte Antwort: " + str(status)}
        auswerten()
        speichern()
        return {"ok": True}

    def protokoll():
        t = jetzt()
        q = quelle()
        offen = teil("offen")
        aus = []
        for eid, name in kontakte().items():
            st = hass.states.get(eid)
            zustand = {"on": "offen", "off": "zu"}.get(st.state if st else "", "nicht erreichbar")
            tage = je_tag(eid)
            x = offen.get(eid)
            h = halt(eid)
            aus.append({
                "entity_id": eid, "name": name, "zustand": zustand, "von_hand_seit": iso(h),
                "wartet": bool(h and teil("widerspruch").get(eid, 0) <= h),
                "auf_24h": summe(eid, 0, t - TAG), "kurz_24h": summe(eid, 1, t - TAG), "ueblich": ueblich(eid),
                "tage": [[iso(t - i * TAG)[:10], tage.get(iso(t - i * TAG)[:10], 0)] for i in range(13, -1, -1)],
                "zeichen": iso(teil("zeichen").get(eid)) or (q.get(eid) or {}).get("bestaetigt_um"),
                "log": [[iso(e[0]), e[1], e[2]] for e in reversed(teil("log").get(eid, []))],
                "ruhe": [TITEL[k] for k in teil("ruhe").get(eid, [])],
                "hinweis": None if not x else {
                    "seit": iso(x["seit"]), "bis": iso(x.get("bis")),
                    "gruende": [{"titel": TITEL[k], "text": g["text"], "tun": TUN[k], "zuletzt": iso(g["zuletzt"]),
                                 "besteht": t - g["zuletzt"] < 300} for k, g in x["gruende"].items()]},
            })
        aus.sort(key=lambda x: (x["entity_id"] == NUKI, len(x["name"].split(" ")[0]), x["name"]))
        return {"kontakte": aus, "beginn": iso(lager["d"].get("beginn")), "stand": iso(t)}

    @callback
    def ereignis(e):
        d = (e.data["entity_id"], e.data["art"], bool(e.data["offen"]), e.time_fired.timestamp())
        if lager["bereit"]:
            verarbeiten(*d)
        else:
            lager["warten"].append(d)

    @callback
    def nuki(e):
        a, n = e.data["old_state"], e.data["new_state"]
        if not a or not n or a.state == n.state or n.state not in ("on", "off"):
            return
        ts = n.last_changed.timestamp()
        if a.state not in ("on", "off"):  # nach „nicht verfügbar“: nur merken, wie er steht
            if lager["bereit"]:
                teil("letzt")[NUKI] = [ts, n.state == "on"]
        elif lager["bereit"]:
            verarbeiten(NUKI, "bewegung", n.state == "on", ts)

    lager["ab"] = [hass.bus.async_listen("pebs_kontakt", ereignis),
                   async_track_state_change_event(hass, [NUKI], nuki)]
    lager.update({"auswerten": auswerten, "aufraeumen": aufraeumen, "antwort": antwort, "protokoll": protokoll, "speichern": speichern})

    if neu:
        pfad = hass.config.path("pyscript/fensterkontakte_anfang.json")

        def datei():
            if not os.path.exists(pfad):
                return []
            with open(pfad, encoding="utf-8") as f:
                return json.load(f)

        async def laden():
            lager["d"] = (await lager["speicher"].async_load()) or {}
            if not lager["d"].get("anfang"):
                anfang(await hass.async_add_executor_job(datei))
            lager["d"].setdefault("beginn", jetzt())
            lager["d"].setdefault("starts", []).append(round(jetzt()))
            lager["bereit"] = True
            for d in lager["warten"]:
                verarbeiten(*d)
            lager["warten"] = []
            aufraeumen()
            auswerten()

        hass.async_create_task(laden())


@pyscript_compile
def _rufen(hass, was, *werte):
    lager = hass.data.get("pebs_kontaktprotokoll") or {}
    if not lager.get("bereit"):
        return {"ok": False, "text": "Die Kontakt-Prüfung startet gerade noch, bitte gleich noch einmal."}
    return lager[was](*werte)


@pyscript_compile
def _abmelden(hass):
    lager = hass.data.get("pebs_kontaktprotokoll") or {}
    for ab in lager.get("ab", []):
        ab()
    lager["ab"] = []
    if lager.get("bereit"):
        lager["speichern"]()


@time_trigger("startup")
def kontaktprotokoll_start():
    _bauen(hass)


@time_trigger("shutdown")
def kontaktprotokoll_ende():
    _abmelden(hass)


@time_trigger("cron(* * * * *)")
def kontaktprotokoll_auswerten():
    _rufen(hass, "auswerten")


@time_trigger("cron(17 3 * * *)")
def kontaktprotokoll_aufraeumen():
    _rufen(hass, "aufraeumen")


@service(supports_response="only")
def fensterkontakte_protokoll():
    """yaml
name: Fensterkontakte – Protokoll
description: Alle Öffnungen und Schließungen je Kontakt mit Auswertung und Hinweisen (für die Karte).
"""
    return _rufen(hass, "protokoll")


@service(supports_response="optional")
def fensterkontakte_antwort(entity_id=None, status=None, tage=1):
    """yaml
name: Fensterkontakte – Hinweis beantworten
description: Beantwortet den Hinweis zu einem Kontakt.
fields:
  entity_id:
    name: Kontakt
    description: Kontakt, zu dem der Hinweis gehört.
    required: true
    selector:
      entity:
        domain: binary_sensor
  status:
    name: Antwort
    description: erledigt, nichts_zu_tun, spaeter, offen oder zurueck (rückgängig)
    required: true
    selector:
      select:
        options: [erledigt, nichts_zu_tun, spaeter, offen, zurueck]
  tage:
    name: Tage
    description: Nur bei spaeter – nach so vielen Tagen wieder zeigen.
    selector:
      number:
        min: 1
        max: 60
"""
    return _rufen(hass, "antwort", str(entity_id), str(status), tage)
