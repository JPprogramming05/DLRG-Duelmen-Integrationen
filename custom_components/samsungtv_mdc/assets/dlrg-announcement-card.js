/* DLRG announcement card: native Web Component, no runtime CDN dependencies. */
const PREFIX = "dlrg_duelmen/announcements/";
const ASSETS = "/dlrg_duelmen/assets";
const GONGS = [["none", "Kein Eingangston"], ["doppelgong", "Doppelgong"], ["dreiklang", "Dreiklang"], ["wachgong", "Tiefer Wachgong"], ["hinweis", "Kurzer Hinweis"], ["aufruf", "Sanfter Aufruf"]];
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[c]));
const options = (values, selected) => values.map(([id, name]) => `<option value="${esc(id)}" ${Array.isArray(selected) ? (selected.includes(id) ? "selected" : "") : (id === selected ? "selected" : "")}>${esc(name)}</option>`).join("");
const CSS = `
:host{display:block;color:var(--primary-text-color);font-family:var(--paper-font-body1_-_font-family,Roboto,sans-serif)}
ha-card{padding:18px;border-radius:var(--ha-card-border-radius,14px)}
header{display:flex;align-items:center;gap:12px;margin-bottom:16px}header strong{font-size:19px;flex:1}header img{width:128px;height:auto;max-height:28px;object-fit:contain}
label{display:grid;gap:6px;margin:12px 0;font-size:14px}input,select,textarea,button{font:inherit;box-sizing:border-box}
input,select,textarea{width:100%;border:1px solid var(--divider-color,#8886);border-radius:8px;background:var(--card-background-color,#fff);color:var(--primary-text-color,#222);padding:11px}
textarea{min-height:100px;resize:vertical}select[multiple]{min-height:105px}button{border:0;border-radius:20px;padding:10px 16px;cursor:pointer;background:var(--secondary-background-color,#ddd);color:var(--primary-text-color,#222)}
button.primary{background:var(--primary-color,#d90017);color:var(--text-primary-color,#fff)}button:disabled{opacity:.5;cursor:default}button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:2px solid var(--primary-color,#d90017);outline-offset:2px}
.row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.row>label{flex:1;min-width:160px}.actions{display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap;margin-top:14px}.check{display:flex;align-items:center;gap:9px}.check input{width:auto}.muted{color:var(--secondary-text-color,#777);font-size:13px;line-height:1.5}.status{margin-top:12px;font-size:13px}.error{color:var(--error-color,#c62828);white-space:pre-wrap}
dialog{box-sizing:border-box;background:var(--card-background-color,#fff);color:var(--primary-text-color,#222);border:1px solid var(--divider-color,#aaa);border-radius:16px;max-width:680px;width:calc(100vw - 32px);max-height:90vh;padding:22px;overflow:auto}dialog::backdrop{background:#0008}dialog header{position:sticky;top:-22px;background:var(--card-background-color,#fff);padding:12px 0;z-index:1}dialog header button{margin-left:auto}dialog h3{margin:0;font-size:19px}details{margin-top:18px;border-top:1px solid var(--divider-color,#aaa5);padding-top:12px}summary{cursor:pointer;font-weight:600}audio{width:100%;height:36px;margin-top:8px}.danger{color:var(--error-color,#b00020)}.note{padding:12px;background:var(--secondary-background-color,#eee);border-radius:8px;line-height:1.5}
`;

class DlrgAnnouncementCard extends HTMLElement {
  constructor() {
    super(); this.attachShadow({mode:"open"}); this._data = {profiles:[], status:{state:"idle"}}; this._message = ""; this._selected = ""; this._pending = false;
  }
  static getConfigElement() { return document.createElement("dlrg-announcement-card-editor"); }
  static getStubConfig() { return {type:"custom:dlrg-announcement-card", title:"DLRG Durchsagen"}; }
  setConfig(config) { this._config = {...config}; this._selected = config.profile_id || this._selected; this._render(); }
  getCardSize() { return 5; }
  getGridOptions() { return {columns:12, rows:5, min_columns:6, min_rows:4}; }
  set hass(hass) {
    const changed = this._hass?.connection !== hass.connection;
    this._hass = hass;
    if (changed) { this._unsubscribe?.(); this._unsubscribe=null; this._subscription=null; this._epoch=(this._epoch || 0)+1; }
    if (changed || !this._subscription) this._subscribe();
  }
  connectedCallback() { if (this._hass) this._subscribe(); }
  disconnectedCallback() { this._unsubscribe?.(); this._unsubscribe = null; this._subscription = null; this._epoch = (this._epoch || 0) + 1; }
  async _subscribe() {
    if (!this._hass || !this.isConnected || this._subscription) return;
    const epoch = this._epoch = (this._epoch || 0) + 1;
    this._subscription = true;
    try {
      const unsubscribe = await this._hass.connection.subscribeMessage(data => {
        if (epoch !== this._epoch) return;
        const changed=JSON.stringify(this._data.profiles)!==JSON.stringify(data.profiles) || this._data.enabled!==data.enabled;
        this._data = data;
        if(this._previewData && this._profile()?.revision!==this._previewRevision)this._invalidatePreview();
        if(changed)this._render();else this._updateStatus();
      }, {type:PREFIX+"subscribe"});
      if (epoch !== this._epoch || !this.isConnected) unsubscribe(); else this._unsubscribe = unsubscribe;
    } catch (error) { this._subscription = null; this._notice = "Durchsagen noch nicht verfügbar. Integration aktualisieren und Home Assistant neu starten."; this._render(); }
  }
  _profile() { return this._selected ? this._data.profiles.find(p => p.id === this._selected) : this._data.profiles[0]; }
  _render() {
    if (!this._config || this.shadowRoot.querySelector("dialog[open]")) { this._updateStatus(); return; }
    const profile = this._profile();
    if (profile) this._selected = profile.id;
    this.shadowRoot.innerHTML = `<style>${CSS}</style><ha-card>
      <header><img src="${ASSETS}/dlrg-duelmen-logo.png" alt="DLRG Dülmen"><strong>${esc(this._config.title || "Durchsagen")}</strong></header>
      ${this._data.enabled ? "" : '<p class="note">Einmalig unter <b>Einstellungen → Geräte & Dienste → Integration hinzufügen → DLRG Dülmen Integration → Durchsagen</b> aktivieren.</p>'}
      <label>Ansageprofil<select id="profile"><option value="">Profil auswählen …</option>${options(this._data.profiles.map(p => [p.id,p.name]), this._selected)}</select></label>
      <label>Ansagetext<textarea id="message" maxlength="1500" placeholder="${esc(profile?.text || "Ansageprofil einrichten …")}"></textarea></label>
      ${profile?.groupalarm_entity ? '<label class="check"><input type="checkbox" id="groupalarm">GroupAlarm-Quelle und Platzhalter verwenden</label>' : ""}
      <div class="muted" id="targets">${profile ? esc(profile.speakers.map(id=>this._hass?.states[id]?.attributes.friendly_name || id).join(", ")) : "Noch kein Profil eingerichtet."}</div>
      <div class="actions">${this._hass?.user?.is_admin ? '<button id="settings">Einrichten</button>' : ""}<button id="test" ${!profile || !this._data.enabled || this._pending ? "disabled" : ""}>Testdurchsage</button><button id="preview" ${!profile || !this._data.enabled || this._pending ? "disabled" : ""}>${this._previewBusy ? "Vorhören wird vorbereitet …" : "Vorhören"}</button><button class="primary" id="send" ${!profile || !this._data.enabled || this._pending ? "disabled" : ""}>${this._previewData ? "Vorhörfassung senden" : "Durchsage senden"}</button></div>
      <div id="fullPreview"></div>
      <div class="status" role="status" aria-live="polite"></div><div class="error" role="alert">${esc(this._notice || "")}</div>
    </ha-card>`;
    this.shadowRoot.getElementById("profile").value=profile?.id || "";
    const message = this.shadowRoot.getElementById("message"); message.value = this._message;
    message.addEventListener("input", event => { this._message = event.target.value; this._invalidatePreview(); });
    this.shadowRoot.getElementById("profile").addEventListener("change", event => { this._selected=event.target.value; this._useGroup = undefined; this._invalidatePreview(); this._render(); });
    const group = this.shadowRoot.getElementById("groupalarm");
    if (group) { group.checked = this._useGroup ?? true; group.addEventListener("change", event => {this._useGroup=event.target.checked;this._invalidatePreview();}); }
    this.shadowRoot.getElementById("settings")?.addEventListener("click", () => this._openSettings());
    this.shadowRoot.getElementById("send").addEventListener("click", () => this._send(false));
    this.shadowRoot.getElementById("test").addEventListener("click", () => this._send(true));
    this.shadowRoot.getElementById("preview").addEventListener("click", () => this._preview());
    if(this._previewData && this._previewAudio){
      const area=this.shadowRoot.getElementById("fullPreview");
      const hint=document.createElement("p");hint.className="muted";hint.textContent="Vorhörfassung – nur in diesem Browser. Senden verwendet genau diese Audiodatei. Gültig für fünf Minuten.";
      const text=document.createElement("p");text.className="muted";text.textContent=this._previewData.text;
      area.append(hint,this._previewAudio,text);
    }
    this._updateStatus();
  }
  _invalidatePreview(){
    this._previewAudio?.pause();this._previewAudio=null;this._previewData=null;this._previewRevision=null;
    this.shadowRoot.getElementById("fullPreview")?.replaceChildren();
    const send=this.shadowRoot.getElementById("send");if(send)send.textContent="Durchsage senden";
  }
  _request(profile){
    const request={profile_id:profile.id,use_groupalarm:Boolean(profile.groupalarm_entity) && (this._useGroup ?? true)};
    if(this._message.trim())request.message=this._message.trim();
    return request;
  }
  async _preview(){
    const profile=this._profile();if(!profile || this.preview || this._pending)return;
    this._pending=true;this._previewBusy=true;this._notice="";this._invalidatePreview();this._render();
    try{
      const request=this._request(profile);
      const result=await this._hass.callWS({type:PREFIX+"preview",...request});
      if(this._profile()?.revision!==profile.revision || JSON.stringify(this._request(this._profile() || {}))!==JSON.stringify(request))throw new Error("Profil oder Text wurde geändert. Bitte erneut vorhören.");
      this._previewData=result;this._previewRevision=profile.revision;
      this._previewAudio=document.createElement("audio");this._previewAudio.controls=true;
      this._previewAudio.setAttribute("aria-label","Vollständige Durchsage vorhören");
      this._previewAudio.src=this._hass.hassUrl ? this._hass.hassUrl(result.url) : result.url;
    }catch(error){this._notice=error.message || "Vorhören konnte nicht vorbereitet werden.";}
    finally{this._pending=false;this._previewBusy=false;this._render();}
    if(this._previewAudio){try{await this._previewAudio.play();}catch{this._notice="Vorhörfassung bereit. Zum Anhören die Wiedergabe starten.";this._render();}}
  }
  _updateStatus() {
    const target=this.shadowRoot.querySelector(".status"); if (!target) return;
    const s=this._data.status || {};
    const states={idle:"Bereit", preparing:"Sprachausgabe wird vorbereitet …", playing:"Audio an Lautsprecher übergeben · Wiedergabezeit läuft", error:"Ausgabe fehlgeschlagen"};
    target.textContent=[states[s.state] || "Verbindung wird hergestellt …", s.profile, this._data.queued ? `${this._data.queued} in Warteschlange` : "", s.error].filter(Boolean).join(" · ");
    target.classList.toggle("error",s.state==="error");
  }
  async _send(test) {
    const profile=this._profile(); if (!profile || this.preview || this._pending) return;
    this._previewAudio?.pause();
    this._pending=true; this._notice=""; this._render();
    try {
      const request={type:PREFIX+"send",...this._request(profile)};
      if(test){request.message="Dies ist eine Testdurchsage der DLRG Dülmen.";request.use_groupalarm=false;}
      else if(this._previewData)request.preview_id=this._previewData.preview_id;
      await this._hass.callWS(request);
    } catch(error) { this._notice=error.message || "Die Durchsage konnte nicht eingereiht werden."; }
    finally { this._pending=false; this._render(); }
  }
  async _openSettings(newProfile=false) {
    this._previewAudio?.pause();
    if (!this._hass?.user?.is_admin) return;
    try { this._data=await this._hass.callWS({type:PREFIX+"get"}); }
    catch(error) { this._notice=error.message; this._render(); return; }
    this.shadowRoot.querySelector("dialog")?.remove();
    const dialog=document.createElement("dialog");
    const existing=newProfile ? null : this._profile();
    this._editing=existing || null;
    const profile=existing || {name:"Durchsage", speakers:[], tts_entity:"", text:"Achtung, eine Durchsage.", gong:"doppelgong", volume:.45, playback_mode:"announce", language:"", audio_base_url:"", groupalarm_entity:"", message_attribute:"", trigger_attribute:"", automatic:false, cooldown:15};
    dialog.innerHTML=`<header><h3>Durchsagen einrichten</h3><button id="close" aria-label="Schließen">✕</button></header>
      <label>Gespeichertes Profil<select id="editProfile"><option value="">Neues Profil</option>${options(this._data.profiles.map(p=>[p.id,p.name]), existing?.id || "")}</select></label>
      <label>Profilname<input id="name" maxlength="80"></label>
      <label>Lautsprecher<select id="speakers" multiple aria-describedby="speakersHint"></select></label><div class="muted" id="speakersHint">Mehrere Ziele mit Strg/Cmd auswählen. Eine vorhandene Lautsprechergruppe als einzelnes Ziel wählen.</div>
      <label>TTS-Stimme<select id="tts_entity"></select></label><div class="muted">Fehlt eine Stimme, zuerst z. B. Piper oder Home Assistant Cloud TTS einrichten.</div>
      <label>Standardtext<textarea id="text" maxlength="1500"></textarea></label>
      <div class="row"><label>Eingangston<select id="gong">${options(GONGS,profile.gong)}</select></label><label>Ansagelautstärke (%)<input id="volume" type="number" min="0" max="100" step="1"></label></div>
      <audio id="gongPreview" controls preload="none" aria-label="Eingangston im Browser anhören"></audio><div class="muted">Die Vorschau spielt nur in diesem Browser.</div>
      <label>Wiedergabe<select id="playback_mode">${options([["announce","Overlay-Ansage, z. B. Sonos"],["normal","Normale Medienwiedergabe"]],profile.playback_mode)}</select></label><div class="muted">Overlay erhält die Musik bei unterstützten Geräten. Normale Wiedergabe unterbricht Medien und stellt anschließend nur die Lautstärke wieder her.</div>
      <details id="gaDetails"><summary>GroupAlarm / vorhandene HA-Quelle</summary>
      <label>Quellentität<select id="groupalarm_entity"></select></label>
      <label>Meldungsattribut (leer = Zustand)<input id="message_attribute" list="attributes"><datalist id="attributes"></datalist></label>
      <label>Auslöseattribut (optional, z. B. eine Alarm-ID)<input id="trigger_attribute" list="attributes"></label>
      <div class="muted">Ohne Auslöseattribut startet eine Änderung der Meldung eine Ansage. Mit Alarm-ID können auch getrennte Einsätze mit gleichem Meldungstext ausgelöst werden.</div>
      <div class="muted">Im Text nutzbar: {meldung}, {zustand}, {quelle} und Attributnamen, z. B. {stichwort}. Keine Jinja-Vorlagen. Bei leerem Attribut wird der Zustand vorgelesen.</div>
      <label class="check"><input type="checkbox" id="automatic">Neue Meldungen automatisch vorlesen</label>
      <label>Mindestabstand automatischer Ansagen (Sekunden)<input id="cooldown" type="number" min="0" max="3600" step="1"></label>
      <div class="muted">Automatik ist bei neuen Profilen ausgeschaltet. Gleiche Meldungen, leere/inaktive Zustände und das Wiederherstellen der Entität nach einem Neustart lösen keine Ansage aus. Änderungen innerhalb des Mindestabstands werden übersprungen.</div></details>
      <details><summary>Erweiterte Verbindungseinstellungen</summary>${existing ? `<label>Profil-ID für Automationen<input readonly value="${esc(existing.id)}"></label>` : ""}<label>Sprache (leer = Standard der TTS-Stimme)<input id="language" placeholder="Standard verwenden"></label><label>Home-Assistant-Audio-Adresse (optional)<input id="audio_base_url" type="url" placeholder="http://homeassistant.local:8123"></label><div class="muted">Diese HA-Adresse müssen die Lautsprecher erreichen können. Ohne Angabe verwendet die Integration die von Home Assistant ermittelte Adresse.</div></details>
      <p class="error" id="formError" role="alert"></p><div class="actions"><button class="danger" id="delete">Profil löschen</button><button class="primary" id="save">Speichern</button></div>`;
    this.shadowRoot.append(dialog);
    const fields=["name","tts_entity","text","gong","playback_mode","language","audio_base_url","groupalarm_entity","message_attribute","trigger_attribute","cooldown"];
    const entities=domain=>Object.values(this._hass.states).filter(s=>!domain || s.entity_id.startsWith(domain+".")).sort((a,b)=>(a.attributes.friendly_name || a.entity_id).localeCompare(b.attributes.friendly_name || b.entity_id)).map(s=>[s.entity_id,`${s.attributes.friendly_name || s.entity_id} (${s.entity_id})`]);
    dialog.querySelector("#speakers").innerHTML=options(entities("media_player"),profile.speakers);
    dialog.querySelector("#tts_entity").innerHTML='<option value="">Stimme auswählen …</option>'+options(entities("tts"),profile.tts_entity);
    dialog.querySelector("#groupalarm_entity").innerHTML='<option value="">Keine GroupAlarm-Quelle</option>'+options(entities(),profile.groupalarm_entity);
    for (const field of fields) dialog.querySelector("#"+field).value=profile[field] ?? "";
    dialog.querySelector("#volume").value=Math.round(profile.volume*100);
    dialog.querySelector("#automatic").checked=profile.automatic;
    const updateAttributes=()=>{
      const source=dialog.querySelector("#groupalarm_entity").value;
      dialog.querySelector("#attributes").innerHTML=options(Object.keys(this._hass.states[source]?.attributes || {}).map(v=>[v,v]),"");
    };
    updateAttributes();
    dialog.querySelector("#gaDetails").open=Boolean(profile.groupalarm_entity);
    const updateGong=()=>{ const gong=dialog.querySelector("#gong").value; const audio=dialog.querySelector("#gongPreview"); audio.pause(); if(gong==="none")audio.removeAttribute("src");else audio.src=`${ASSETS}/gongs/${gong}.wav`; };
    updateGong();
    dialog.querySelector("#gong").addEventListener("change",updateGong);
    dialog.querySelector("#groupalarm_entity").addEventListener("change",updateAttributes);
    dialog.querySelector("#close").addEventListener("click",()=>dialog.close());
    dialog.addEventListener("close",()=>{dialog.querySelector("audio").pause();dialog.remove();this._render();});
    dialog.querySelector("#editProfile").addEventListener("change",event=>{
      const id=event.target.value;
      if (!id) { dialog.close(); this._openSettings(true); }
      else { this._selected=id; dialog.close(); this._openSettings(); }
    });
    dialog.querySelector("#delete").disabled=!existing;
    dialog.querySelector("#delete").addEventListener("click",async()=>{
      if(!existing || !window.confirm(`Profil „${existing.name}“ löschen?`))return;
      try{await this._hass.callWS({type:PREFIX+"delete",profile_id:existing.id,expected_revision:existing.revision});this._selected="";dialog.close();}
      catch(error){dialog.querySelector("#formError").textContent=error.message;}
    });
    dialog.querySelector("#save").addEventListener("click",async()=>{
      const data={}; for(const field of fields)data[field]=dialog.querySelector("#"+field).value;
      data.speakers=Array.from(dialog.querySelector("#speakers").selectedOptions).map(o=>o.value);
      data.volume=Number(dialog.querySelector("#volume").value)/100;
      data.cooldown=Number(data.cooldown);data.automatic=dialog.querySelector("#automatic").checked;
      const request={type:PREFIX+"save",profile:data};
      if(existing){request.profile_id=existing.id;request.expected_revision=existing.revision;}
      const button=dialog.querySelector("#save");button.disabled=true;
      try{const saved=await this._hass.callWS(request);this._selected=saved.id;this._data=await this._hass.callWS({type:PREFIX+"get"});dialog.close();}
      catch(error){dialog.querySelector("#formError").textContent=error.message || "Speichern fehlgeschlagen.";}
      finally{button.disabled=false;}
    });
    dialog.showModal();
  }
}

class DlrgAnnouncementCardEditor extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});}
  setConfig(config){this._config={...config};this._render();}
  set hass(hass){this._hass=hass;if(!this._loading){this._loading=true;hass.callWS({type:PREFIX+"get"}).then(data=>{this._data=data;this._render();}).catch(()=>{});}}
  _render(){
    if(!this._config)return;
    this.shadowRoot.innerHTML=`<style>${CSS}</style><label>Kartentitel<input id="title"></label><label>Standardprofil<select id="profile"><option value="">Erstes verfügbares Profil</option>${options((this._data?.profiles || []).map(p=>[p.id,p.name]),this._config.profile_id || "")}</select></label><p class="muted">Lautsprecher, Texte, Eingangstöne und GroupAlarm werden über „Einrichten“ auf der Karte gespeichert. Kein zusätzlicher Seitenleisten-Tab.</p>`;
    this.shadowRoot.getElementById("title").value=this._config.title || "DLRG Durchsagen";
    for(const [id,key]of [["title","title"],["profile","profile_id"]])this.shadowRoot.getElementById(id).addEventListener("change",event=>{this._config={...this._config,[key]:event.target.value};this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:this._config},bubbles:true,composed:true}));});
  }
}
if(!customElements.get("dlrg-announcement-card"))customElements.define("dlrg-announcement-card",DlrgAnnouncementCard);
if(!customElements.get("dlrg-announcement-card-editor"))customElements.define("dlrg-announcement-card-editor",DlrgAnnouncementCardEditor);
window.customCards=window.customCards || [];
if(!window.customCards.some(card=>card.type==="dlrg-announcement-card"))window.customCards.push({type:"dlrg-announcement-card",name:"DLRG Durchsagen",description:"Ansageprofile mit Lautsprecherwahl, fünf Eingangstönen und optionaler GroupAlarm-Automatik.",preview:true});
