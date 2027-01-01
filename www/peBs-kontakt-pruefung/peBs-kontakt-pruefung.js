/* peBs Kontakt-Prüfung 1.0.0 – überwacht alle Tür- und Fensterkontakte
 * custom:pebs-kontakt-pruefung  – Karte: Hinweise (orange), alle Kontakte, Protokoll aller Öffnungen und Schließungen
 * custom:pebs-kontakt-hinweise  – Zeile für die Entitäten-Karte der Startseite: offene Hinweise kurz, mit Sprung zur Karte
 *   ziel: /dashboard-hausanalyse/batterien-fenster
 * Daten: pyscript/fensterkontakte_auffaellig.py (Dienst fensterkontakte_protokoll), Beschreibung in CLAUDE.md daneben.
 */
const VERSION = "1.0.0";
const SENSOR = "sensor.fensterkontakte_auffaellig";
const PORTION = 15;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const zwei = (n) => String(n).padStart(2, "0");
const tagText = (iso) => { const d = new Date(iso); return `${["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"][d.getDay()]} ${zwei(d.getDate())}.${zwei(d.getMonth() + 1)}.`; };
const zeitText = (iso, sek) => { const d = new Date(iso); return `${zwei(d.getHours())}:${zwei(d.getMinutes())}${sek ? ":" + zwei(d.getSeconds()) : ""}`; };
const wannText = (iso) => (iso ? `${tagText(iso)} ${zeitText(iso)} Uhr` : "–");
const zahlText = (n) => Number(n || 0).toLocaleString("de-DE");
const dauerText = (ms) => { const s = Math.round(ms / 1000); if (s < 1) return "unter 1 Sek."; if (s < 90) return `${s} Sek.`; const m = Math.round(s / 60); return m < 90 ? `${m} Min.` : `${Math.floor(m / 60)} Std. ${m % 60} Min.`; };
const QUELLE = { b: "", r: "", l: "beim Lebenszeichen bemerkt", h: "von dir auf zu gestellt" };

const STIL = `
  :host { display:block; }
  ha-card { padding:16px; user-select:text; -webkit-user-select:text; }
  h2 { margin:0 0 4px; font-size:20px; font-weight:500; display:flex; align-items:center; gap:10px; }
  .stand, .grau { color:var(--secondary-text-color); font-size:13px; }
  .g-zahl { display:inline-flex; align-items:center; justify-content:center; box-sizing:border-box; min-width:20px; height:20px; padding:0 6px; border-radius:10px;
    background:var(--accent-color,#ff9800); color:var(--text-accent-color,#fff); font-size:12px; font-weight:600; }
  .bereich { border-radius:12px; padding:12px; margin-top:14px; background:color-mix(in srgb,var(--secondary-text-color) 7%,transparent); }
  .bereich.offen { background:color-mix(in srgb,var(--accent-color,#ff9800) 13%,transparent); border-left:4px solid var(--accent-color,#ff9800); }
  .kopf { display:flex; align-items:center; gap:8px; font-weight:500; font-size:16px; }
  .hinweis { background:var(--card-background-color); border-radius:10px; padding:12px; margin-top:10px; }
  .hkopf { display:flex; align-items:center; gap:10px; font-weight:500; font-size:16px; }
  .haken { width:26px; height:26px; flex:none; border-radius:50%; border:2px solid var(--accent-color,#ff9800); background:none; cursor:pointer; padding:0; }
  .grund { margin:10px 0 0 36px; }
  .grund b { display:block; }
  .tun { margin-top:4px; display:flex; gap:6px; } .tun ha-icon { --mdc-icon-size:18px; color:var(--accent-color,#ff9800); flex:none; }
  .fuss { margin:12px 0 0 36px; display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
  select, button.text { font:inherit; font-size:14px; min-height:40px; padding:8px 10px; border-radius:8px; border:1px solid var(--divider-color); color:var(--primary-text-color); background:var(--secondary-background-color); cursor:pointer; }
  option { color:var(--primary-text-color); background:var(--card-background-color); }
  .meldung { margin-top:12px; padding:8px 12px; border-radius:8px; background:color-mix(in srgb,var(--success-color,#43a047) 18%,transparent); display:flex; flex-wrap:wrap; gap:10px; align-items:center; }
  .meldung.fehler { background:color-mix(in srgb,var(--error-color,#db4437) 18%,transparent); }
  .laeuft { animation:puls 1s ease-in-out infinite alternate; } @keyframes puls { to { opacity:.4; } }
  details { margin-top:4px; } summary { cursor:pointer; padding:8px 0; }
  .kontakt { border-top:1px solid var(--divider-color); } .kontakt:first-of-type { border-top:none; }
  .kontakt > summary { display:grid; grid-template-columns:14px 1fr auto; gap:10px; align-items:center; list-style:none; } .kontakt > summary::-webkit-details-marker { display:none; }
  .punkt { width:12px; height:12px; border-radius:50%; background:var(--success-color,#43a047); }
  .punkt.auf { background:var(--accent-color,#ff9800); } .punkt.weg { background:var(--disabled-text-color,#9e9e9e); }
  .balken { display:flex; align-items:flex-end; gap:2px; height:28px; } .balken i { width:6px; min-height:2px; border-radius:2px 2px 0 0; background:var(--primary-color); opacity:.7; } .balken i.null { background:var(--divider-color); }
  .log { margin:4px 0 8px 24px; font-size:14px; } .log .tag { font-weight:500; margin-top:10px; }
  .log .z { display:flex; gap:10px; padding:3px 0; } .log .z span:first-child { font-variant-numeric:tabular-nums; min-width:64px; }
  .kurz { color:var(--accent-color,#ff9800); }
  .hilfe { margin-top:14px; font-size:14px; } .hilfe ul { margin:4px 0 8px; padding-left:20px; } .hilfe li { margin:4px 0; }`;

const WAHL = `<option value="">Stand: offen</option><option value="erledigt">erledigt – behoben</option><option value="nichts_zu_tun">nichts zu tun – ist normal so</option>
  <option value="spaeter:1">später – morgen</option><option value="spaeter:7">später – in 1 Woche</option><option value="spaeter:30">später – in 30 Tagen</option>`;
const GESAGT = { erledigt: "erledigt, ab jetzt wird neu geprüft", nichts_zu_tun: "nichts zu tun, wird dafür nicht mehr gemeldet", spaeter: "zurückgestellt" };

class PebsKontaktPruefung extends HTMLElement {
  static getStubConfig() { return {}; }
  setConfig(c) { this._config = c; this._auf = this._auf || new Set(); this._mehr = this._mehr || {}; }
  getCardSize() { return 6; }
  getGridOptions() { return { columns: "full", rows: "auto" }; }
  connectedCallback() { this._uhr = setInterval(() => this._holen(), 60000); if (this._hass) this._holen(); }
  disconnectedCallback() { clearInterval(this._uhr); }
  set hass(h) {
    const s = h.states[SENSOR], stand = s ? s.state + s.last_updated : "";
    this._hass = h;
    if (stand !== this._stand) { this._stand = stand; this._holen(); }
  }
  async _holen() {
    if (this._laedt || !this._hass || !this.isConnected) return;
    this._laedt = true;
    try {
      const r = (await this._hass.callWS({ type: "call_service", domain: "pyscript", service: "fensterkontakte_protokoll", service_data: {}, return_response: true }))?.response;
      if (r?.kontakte) { this._d = r; this._fehler = ""; } else this._fehler = r?.text || "Keine Antwort";
    } catch (e) { this._fehler = `Konnte nicht geladen werden: ${e?.message || e}`; }
    this._laedt = false;
    this._zeichnen();
  }
  _hinweis(k) {
    const h = k.hinweis;
    return `<div class="hinweis" data-eid="${esc(k.entity_id)}"><div class="hkopf"><button class="haken" title="Erledigt" aria-label="Erledigt: ${esc(k.name)}" data-tun="erledigt"></button><span>${esc(k.name)}</span></div>
      ${h.gruende.map((g) => `<div class="grund"><b>${esc(g.titel)}</b>${esc(g.text)}${g.besteht ? "" : ` <span class="grau">(zuletzt aufgefallen ${esc(wannText(g.zuletzt))})</span>`}
        <div class="tun"><ha-icon icon="mdi:wrench-outline"></ha-icon><span>${esc(g.tun)}</span></div></div>`).join("")}
      <div class="fuss"><select aria-label="Stand">${WAHL}</select><span class="grau">${h.bis ? `zurückgestellt bis ${esc(wannText(h.bis))}` : `seit ${esc(wannText(h.seit))}`}</span>
      ${h.bis ? '<button class="text" data-tun="offen">Wieder zeigen</button>' : ""}</div></div>`;
  }
  _log(k) {
    const n = this._mehr[k.entity_id] || PORTION, teile = [];
    let tag = "";
    k.log.slice(0, n).forEach(([zeit, offen, art], i) => {
      const t = tagText(zeit);
      if (t !== tag) { tag = t; teile.push(`<div class="tag">${esc(t)}</div>`); }
      const davor = k.log[i + 1], ms = davor ? new Date(zeit) - new Date(davor[0]) : null;
      const war = !offen && davor?.[1] ? ` <span class="${ms <= 5000 ? "kurz" : "grau"}">war ${dauerText(ms)} offen</span>` : "";
      teile.push(`<div class="z"><span>${zeitText(zeit, true)}</span><span>${offen ? "🔵 geöffnet" : "⚪ geschlossen"}${war}${QUELLE[art] ? ` <span class="grau">(${QUELLE[art]})</span>` : ""}</span></div>`);
    });
    return `<div class="log">${teile.join("") || '<span class="grau">Noch keine Bewegung aufgeschrieben.</span>'}
      ${k.log.length > n ? `<button class="text" data-pebs-weiter data-mehr="${esc(k.entity_id)}">Weitere zeigen (${k.log.length - n})</button>` : ""}</div>`;
  }
  _kontakt(k) {
    const max = Math.max(4, ...k.tage.map((t) => t[1])), auf = k.hinweis && !k.hinweis.bis;
    const heute = k.tage[k.tage.length - 1][1];
    const text = [k.zustand, `heute ${zahlText(heute)}-mal geöffnet`, k.ueblich === null ? "" : `üblich ${k.ueblich}`, k.wartet ? "von Hand auf zu – wartet auf die nächste Meldung des Sensors" : ""].filter(Boolean).join(" · ");
    return `<details class="kontakt" data-auf="${esc(k.entity_id)}"${this._auf.has(k.entity_id) ? " open" : ""}><summary><span class="punkt ${k.zustand === "nicht erreichbar" ? "weg" : auf ? "auf" : ""}"></span>
      <span>${esc(k.name)}<br><span class="grau">${esc(text)}</span></span>
      <span class="balken" title="Öffnungen je Tag, letzte 14 Tage">${k.tage.map(([t, n]) => `<i class="${n ? "" : "null"}" style="height:${Math.max(2, Math.round((28 * n) / max))}px" title="${esc(tagText(t + "T12:00:00"))}: ${zahlText(n)}"></i>`).join("")}</span></summary>
      <div class="log grau">Letztes Zeichen: ${esc(wannText(k.zeichen))}${k.kurz_24h ? ` · ${zahlText(k.kurz_24h)} sehr schnelle Wechsel in 24 Stunden` : ""}${k.ruhe.length ? ` · wird nicht mehr gemeldet: ${esc(k.ruhe.join(", "))}` : ""}</div>
      ${this._log(k)}</details>`;
  }
  _zeichnen() {
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (e) => this._klick(e));
      this.shadowRoot.addEventListener("change", (e) => { const s = e.target.closest("select"); if (s?.value) { const [st, t] = s.value.split(":"); this._antwort(s.closest(".hinweis").dataset.eid, st, Number(t) || 1); } });
      this.shadowRoot.addEventListener("toggle", (e) => { const a = e.target.dataset?.auf; if (a) this._auf[e.target.open ? "add" : "delete"](a); }, true);
    }
    const r = this.shadowRoot, d = this._d;
    if (r.activeElement?.tagName === "SELECT" && !this._muss) return; // nicht unter einer offenen Auswahl neu zeichnen
    this._muss = false;
    const offen = (d?.kontakte || []).filter((k) => k.hinweis && !k.hinweis.bis), spaeter = (d?.kontakte || []).filter((k) => k.hinweis?.bis);
    const det = (key, titel, inhalt, klasse = "") => `<details class="${klasse}" data-auf="${key}"${this._auf.has(key) ? " open" : ""}><summary>${titel}</summary>${inhalt}</details>`;
    const m = this._meldung;
    this.style.minHeight = `${this.offsetHeight}px`; // Höhe halten, bis ha-card gezeichnet ist – sonst springt die Seite nach oben
    requestAnimationFrame(() => requestAnimationFrame(() => { this.style.minHeight = ""; }));
    r.innerHTML = `<style>${STIL}</style><ha-card><h2><ha-icon icon="mdi:magnet-on"></ha-icon>Kontakt-Überwachung</h2>
      <div class="stand">${d ? `Zuletzt aktualisiert: ${new Date(d.stand).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" })} Uhr` : "Wird geladen …"}</div>
      ${this._fehler ? `<div class="meldung fehler">${esc(this._fehler)}</div>` : ""}
      ${m ? `<div class="meldung ${m.art || ""}"><span>${esc(m.text)}</span>${m.eid ? '<button class="text" data-tun="zurueck">Rückgängig</button>' : ""}</div>` : ""}
      ${!d ? "" : `${offen.length ? `<div class="bereich offen" data-anker="offen"><div class="kopf">Bitte prüfen <span class="g-zahl">${offen.length}</span></div>${offen.map((k) => this._hinweis(k)).join("")}</div>`
        : '<div class="bereich">✅ Kein Kontakt ist auffällig.</div>'}
      ${spaeter.length ? det("spaeter", `Zurückgestellt (${spaeter.length})`, spaeter.map((k) => this._hinweis(k)).join(""), "bereich") : ""}
      <div class="bereich"><div class="kopf">Alle Kontakte und Protokoll</div><div class="grau">Antippen zeigt alle Öffnungen und Schließungen. Balken: Öffnungen je Tag, letzte 14 Tage.</div>${d.kontakte.map((k) => this._kontakt(k)).join("")}</div>
      ${det("hilfe", "ℹ️ So funktioniert die Kontakt-Überwachung", `<ul>
        <li><b>Protokoll:</b> Jede echte Meldung der Kontakte wird aufgeschrieben und 90 Tage aufgehoben, höchstens 60 je Kontakt und Tag, darüber wird nur gezählt. Kurze falsche „offen“-Anzeigen rund um einen Neustart von Home Assistant zählen nicht.</li>
        <li><b>Orange gemeldet wird,</b> wenn ein Kontakt „offen“ meldet, obwohl du ihn auf zu gestellt hast; wenn er in 24 Stunden 8-mal (in 7 Tagen 20-mal) innerhalb von 5 Sekunden wechselt; bei 6 Öffnungen in 10 Minuten; bei ungewöhnlich vielen Öffnungen am Tag (ab 10 am Fenster, ab 20 an der Tür und deutlich mehr als üblich); wenn Meldungen verloren gehen; und wenn die Haustür „offen“ meldet, obwohl sie verriegelt ist.</li>
        <li><b>Normal ist,</b> dass ein Fenster beim Schließen einmal kurz nachprellt.</li>
        <li><b>Antworten:</b> „erledigt“ – du hast es behoben, ab jetzt wird neu geprüft und bei Bedarf wieder gemeldet. „nichts zu tun“ – ist so normal, dieser Grund wird bei diesem Kontakt nicht mehr gemeldet. „später“ – kommt von selbst wieder.</li>
        <li><b>Zahl:</b> Die orange Zahl steht auch links am Menüpunkt „Haus“ und am Tab, dazu kommt eine Karte auf der Startseite.</li>
        <li><b>Nicht erreichbare Kontakte</b> (grauer Punkt) melden die Karten „Batterie austauschen“, sie zählen hier nicht noch einmal.</li>
        <li><b>Grenze:</b> Die Prüfung kann nur vermuten. Bewegt sich ein Fenster wirklich nicht und der Sensor bleibt still, fällt nichts auf.</li></ul>`, "hilfe")}`}
    </ha-card>`;
  }
  _klick(e) {
    const mehr = e.target.closest("[data-mehr]")?.dataset.mehr, tun = e.target.closest("[data-tun]")?.dataset.tun;
    if (mehr) { this._mehr[mehr] = (this._mehr[mehr] || PORTION) + 30; this._zeichnen(); }
    if (tun === "zurueck") this._antwort(this._meldung.eid, "zurueck", 1);
    else if (tun) this._antwort(e.target.closest(".hinweis").dataset.eid, tun, 1);
  }
  async _antwort(eid, status, tage) {
    const name = this._d?.kontakte.find((k) => k.entity_id === eid)?.name || eid;
    this._meldung = { text: "Wird gespeichert …", art: "laeuft" }; this._muss = true; this._zeichnen();
    try {
      const r = (await this._hass.callWS({ type: "call_service", domain: "pyscript", service: "fensterkontakte_antwort", service_data: { entity_id: eid, status, tage }, return_response: true }))?.response;
      if (!r?.ok) throw new Error(r?.text || "keine Antwort");
      this._meldung = GESAGT[status] ? { text: `${name}: ${GESAGT[status]}.`, eid } : { text: status === "zurueck" ? "Rückgängig gemacht." : `${name}: wird wieder gezeigt.` };
    } catch (f) { this._meldung = { text: `Nicht gespeichert: ${f?.message || f}`, art: "fehler" }; }
    this._muss = true;
    await this._holen();
  }
}

class PebsKontaktHinweise extends HTMLElement {
  setConfig(c) { this._config = { ziel: "/dashboard-hausanalyse/batterien-fenster", ...c }; }
  set hass(h) {
    const l = h.states[SENSOR]?.attributes?.hinweise || [], stand = JSON.stringify(l);
    if (stand === this._stand) return;
    this._stand = stand;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (e) => {
        if (!e.target.closest("button")) return;
        history.pushState(null, "", this._config.ziel);
        window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
      });
    }
    this.shadowRoot.innerHTML = `<style>:host{display:block;user-select:text;-webkit-user-select:text}.h{display:flex;gap:16px;padding:8px 0}ha-icon{color:var(--accent-color,#ff9800);width:40px;flex:none;text-align:center}
      b{display:block;font-weight:500}.g{color:var(--secondary-text-color);font-size:14px}button{font:inherit;font-size:14px;width:100%;min-height:44px;margin-top:8px;border:none;border-radius:22px;cursor:pointer;background:var(--accent-color,#ff9800);color:var(--text-accent-color,#fff);font-weight:500}</style>
      ${l.map((x) => `<div class="h"><ha-icon icon="mdi:magnet-on"></ha-icon><div><b>${esc(x.name)}</b><span class="g">${esc(x.grund)}</span></div></div>`).join("")}<button>Ansehen und beantworten</button>`;
  }
}
if (!customElements.get("pebs-kontakt-pruefung")) customElements.define("pebs-kontakt-pruefung", PebsKontaktPruefung);
if (!customElements.get("pebs-kontakt-hinweise")) customElements.define("pebs-kontakt-hinweise", PebsKontaktHinweise);
window.customCards = window.customCards || [];
window.customCards.push({ type: "pebs-kontakt-pruefung", name: "peBs Kontakt-Prüfung", description: "Überwacht alle Tür- und Fensterkontakte, mit Protokoll und Hinweisen" });
console.info(`peBs Kontakt-Prüfung ${VERSION}`);
