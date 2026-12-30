import { LitElement, css, html, nothing } from "lit";
import { ref } from "lit/directives/ref.js";
import type { BackendStatus, DLRGCard, Hass, Profile } from "./types";
import "./cards.js";

const API = "dlrg_duelmen/workspace/";

/** Native HA panel. Requests use the logged-in HA connection, never the Rust token. */
export class WorkspacePanel extends LitElement {
  static properties = {
    _tab: { state: true }, _profiles: { state: true }, _status: { state: true },
    _error: { state: true }, _message: { state: true }, _busy: { state: true },
    _backendOpen: { state: true },
  };

  private _hass?: Hass;
  private _tab = "overview";
  private _profiles: Profile[] = [];
  private _status?: BackendStatus;
  private _error = "";
  private _message = "";
  private _busy = false;
  private _backendOpen = false;
  private _loading = false;
  private _loaded = false;
  private _timer?: ReturnType<typeof setInterval>;
  private _cardRefs = new Map<string, (element: Element | undefined) => void>();

  set hass(value: Hass) {
    const changed = this._hass?.user?.is_admin !== value.user?.is_admin;
    this._hass = value;
    if (!value.user?.is_admin && this._tab === "settings") this._tab = "overview";
    // HA assigns hass before connecting the element; Lit creates renderRoot
    // in connectedCallback. Card refs receive the saved hass on first render.
    for (const card of this.renderRoot?.querySelectorAll<DLRGCard>("dlrg-statistics-card,dlrg-next-event-card") ?? []) {
      card.hass = value;
    }
    if (!this._loaded || changed) void this.load();
    this.requestUpdate();
  }
  get hass(): Hass | undefined { return this._hass; }
  set narrow(_value: boolean) { /* CSS handles narrow panels. */ }
  set panel(_value: unknown) { /* HA panel contract. */ }

  connectedCallback(): void {
    super.connectedCallback();
    this._timer = setInterval(() => void this.load(), 15000);
    void this.load();
  }
  disconnectedCallback(): void {
    super.disconnectedCallback();
    clearInterval(this._timer);
  }

  private async load(): Promise<void> {
    const hass = this._hass;
    if (!hass?.callWS || hass.connected === false || this._loading) return;
    this._loading = true;
    try {
      const profiles = await hass.callWS<{ profiles: Profile[] }>({ type: API + "profiles" });
      // Do not replace active forms during the periodic refresh.
      if (this._tab !== "settings" || !this._loaded) this._profiles = profiles.profiles;
      this._loaded = true;
      this._error = "";
      const status = await hass.callWS<BackendStatus>({ type: "dlrg_duelmen/beta/status" });
      if (status.engine) this._status = status;
    } catch { this._error = "DLRG-Oberfläche derzeit nicht erreichbar."; }
    finally { this._loading = false; }
  }

  private card(profile: Profile) {
    let configure = this._cardRefs.get(profile.entity_id);
    if (!configure) {
      configure = (element: Element | undefined) => {
        if (!element || !this._hass) return;
        const card = element as DLRGCard;
        card.setConfig({ entity: profile.entity_id });
        card.hass = this._hass;
      };
      this._cardRefs.set(profile.entity_id, configure);
    }
    return profile.module === "statistics"
      ? html`<dlrg-statistics-card ${ref(configure)}></dlrg-statistics-card>`
      : html`<dlrg-next-event-card ${ref(configure)}></dlrg-next-event-card>`;
  }

  private profileForm(profile: Profile) {
    const settings = profile.settings ?? {};
    return html`<section class="box"><h2>${profile.name}</h2><form data-profile=${profile.entity_id}>
      <label class="check"><input type="checkbox" name="show_panel" .checked=${settings.show_panel !== false}>In der Seitenleiste anzeigen</label>
      ${profile.module === "statistics" ? html`
        <label class="check"><input type="checkbox" name="exclude_probes" .checked=${settings.exclude_probes !== false}>Probealarme ausschließen</label>
        <label>Probe-Stichwörter<textarea name="probe_terms" .value=${String(settings.probe_terms ?? "")}></textarea></label>
        <label>Kategorien<textarea name="category_rules" .value=${String(settings.category_rules ?? "")}></textarea></label>` : html`
        <label>Titelfilter<input name="title_filter" .value=${String(settings.title_filter ?? "JET")}></label>
        ${settings.source_type === "ical" ? html`<label>Neuer iCal-Link<input type="url" name="ics_url" autocomplete="off" placeholder=${profile.has_calendar_url ? "Vorhandener Link bleibt erhalten" : "https://…"}></label>`
          : html`<label>Kalender-Entität<input name="calendar_entity" .value=${String(settings.calendar_entity ?? "")}></label>`}`}
      <div class="actions"><button type="button" @click=${(event: Event) => void this.saveProfile(event, profile)} ?disabled=${this._busy}>Speichern</button>
        <button type="button" class="secondary" @click=${() => void this.refreshProfile(profile)}>Jetzt synchronisieren</button></div>
    </form></section>`;
  }

  private async saveProfile(event: Event, profile: Profile): Promise<void> {
    const form = (event.currentTarget as HTMLElement).closest("form");
    if (!form || !this._hass || !this._hass.user?.is_admin) return;
    const data = new FormData(form);
    const settings: Record<string, unknown> = { show_panel: data.has("show_panel") };
    if (profile.module === "statistics") {
      settings.exclude_probes = data.has("exclude_probes");
      settings.probe_terms = String(data.get("probe_terms") ?? "");
      settings.category_rules = String(data.get("category_rules") ?? "");
    } else {
      settings.title_filter = String(data.get("title_filter") ?? "");
      if (data.has("ics_url") && data.get("ics_url")) settings.ics_url = String(data.get("ics_url"));
      if (data.has("calendar_entity")) settings.calendar_entity = String(data.get("calendar_entity"));
    }
    this._busy = true;
    try {
      await this._hass.callWS({ type: API + "configure", entity_id: profile.entity_id, settings });
      this._message = "Gespeichert. Das Profil wird neu geladen.";
    } catch { this._message = "Speichern fehlgeschlagen. Angaben und Berechtigung prüfen."; }
    finally { this._busy = false; }
  }

  private async refreshProfile(profile: Profile): Promise<void> {
    try {
      const result = await this._hass?.callWS<{ success: boolean }>({ type: API + "refresh", entity_id: profile.entity_id });
      this._message = result?.success ? "Synchronisiert." : "Quelle derzeit nicht erreichbar.";
    } catch { this._message = "Synchronisieren fehlgeschlagen."; }
  }

  private async configureBackend(event: Event, enabled: boolean): Promise<void> {
    if (!this._hass?.user?.is_admin) return;
    const form = (event.currentTarget as HTMLElement).closest("form");
    const data = form ? new FormData(form) : undefined;
    const message: Record<string, unknown> = { type: "dlrg_duelmen/beta/configure", enabled };
    if (enabled && data) {
      message.url = String(data.get("backend_url") ?? "").trim();
      const token = String(data.get("backend_token") ?? "");
      if (token) message.token = token;
    }
    this._busy = true;
    try {
      this._status = await this._hass.callWS<BackendStatus>(message);
      const field = form?.querySelector<HTMLInputElement>("[name=backend_token]");
      if (field) field.value = "";
      this._message = enabled ? "Rust-Dienst verbunden. Profile wechseln bei ihrer nächsten Aktualisierung." : "Python-Betrieb aktiviert. Profile wechseln bei ihrer nächsten Aktualisierung.";
    } catch { this._message = "Verbindung fehlgeschlagen. Adresse, Schlüssel und gestartete Rust-App prüfen."; }
    finally { this._busy = false; }
  }

  private generateToken(event: Event): void {
    const input = (event.currentTarget as HTMLElement).closest("form")?.querySelector<HTMLInputElement>("[name=backend_token]");
    if (input) {
      input.value = Array.from(crypto.getRandomValues(new Uint8Array(32)), byte => byte.toString(16).padStart(2, "0")).join("");
      input.type = "text";
      this._message = "Diesen Schlüssel zuerst in der Rust-App unter Konfiguration → token eintragen und die App starten.";
    }
  }

  private backendForm() {
    return html`<section class="box beta"><h2>Rust-Dienst</h2>
      <p>Alarmverarbeitung und Statistik können in der Rust-App laufen. Die vorhandenen Anbieter- und Geräteanbindungen bleiben aktiv.</p>
      <form><label>Dienstadresse<input name="backend_url" type="url" .value=${this._status?.url || "http://local-dlrg-duelmen-beta:8099"} spellcheck="false"></label>
        <label>Schlüssel<input name="backend_token" type="password" autocomplete="new-password" placeholder=${this._status?.has_token ? "Leer lassen, um den gespeicherten Schlüssel zu behalten" : "Mindestens 32 Zeichen"}></label>
        <div class="actions"><button type="button" class="secondary" @click=${this.generateToken}>Schlüssel erzeugen</button>
          <button type="button" @click=${(event: Event) => void this.configureBackend(event, true)} ?disabled=${this._busy}>Rust verbinden</button>
          <button type="button" class="secondary" @click=${(event: Event) => void this.configureBackend(event, false)} ?disabled=${this._busy}>Python-Betrieb</button></div>
      </form><p class="muted">Bei Verbindungsfehlern übernimmt Python automatisch. Einstellungen und Statistikarchive bleiben im Format von 0.3.2. Für den Rückwechsel die Rust-App stoppen, 0.3.2 installieren und Home Assistant neu starten.</p>
    </section>`;
  }

  protected render() {
    const hass = this._hass;
    if (!hass) return nothing;
    const engine = this._status?.engine;
    const label = engine === "rust" ? "Rust verbunden" : engine === "python_fallback" ? "Python übernimmt · Rust nicht verbunden" : "Python-Betrieb";
    const profiles = this._profiles.filter(profile => this._tab === "overview" || this._tab === "settings" || (this._tab === "statistics" ? profile.module === "statistics" : profile.module === "jet"));
    return html`<main><header><img src="/dlrg_duelmen/workspace/logo.png" alt="DLRG Dülmen"><div><h1>DLRG Dülmen</h1><span>Beta 0.4</span></div></header>
      <div class="status" role="status"><span class=${engine === "rust" ? "dot rust" : "dot"}></span>${label}
        ${hass.user?.is_admin ? html`<button class="secondary compact" @click=${() => { this._backendOpen = !this._backendOpen; }}>Beta-Einstellungen</button>` : nothing}</div>
      ${hass.connected === false ? html`<p class="error">Verbindung zu Home Assistant unterbrochen. Anzeigen können veraltet sein.</p>` : nothing}
      ${this._error ? html`<p class="error">${this._error}</p>` : nothing}
      ${this._backendOpen && hass.user?.is_admin ? this.backendForm() : nothing}
      <nav aria-label="DLRG-Bereiche">${[["overview", "Übersicht"], ["statistics", "Statistik"], ["appointments", "Termine"], ...(hass.user?.is_admin ? [["settings", "Einstellungen"]] : [])].map(([key, text]) => html`<button aria-current=${this._tab === key ? "page" : "false"} @click=${() => { this._tab = key!; this._message = ""; }}>${text}</button>`)}</nav>
      ${this._message ? html`<p role="status" class="message">${this._message}</p>` : nothing}
      <div class="grid">${profiles.map(profile => this._tab === "settings" ? this.profileForm(profile) : this.card(profile))}</div>
      ${!profiles.length ? html`<p class="muted">Noch kein passendes Profil. Unter Einstellungen → Geräte & Dienste eine Alarmstatistik oder Terminanzeige hinzufügen.</p>` : nothing}
      <footer>Neue Beta-Oberfläche: TypeScript · Alarm- und Statistikdienst: Rust · Home-Assistant-Anbindung: Python</footer>
    </main>`;
  }

  static styles = css`
    :host{display:block;min-height:100%;background:var(--primary-background-color,#f4f6f8);color:var(--primary-text-color,#202731);font-family:Roboto,Arial,sans-serif}
    *{box-sizing:border-box}main{max-width:1280px;margin:auto;padding:28px}header{display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap}header img{width:270px;max-width:75vw;height:auto}h1{margin:0 0 6px;font-size:26px}h2{font-size:18px;margin:0 0 16px}header span,.muted,footer{color:var(--secondary-text-color,#657080);font-size:13px;line-height:1.6}
    .status{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:24px 0;padding:14px 18px;border:1px solid var(--divider-color,#dce1e6);border-radius:12px;background:var(--card-background-color,#fff)}.dot{width:9px;height:9px;border-radius:50%;background:#c38626}.dot.rust{background:#239168}.compact{margin-left:auto}
    nav,.actions{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr));gap:20px;align-items:start}.box{padding:22px;border:1px solid var(--divider-color,#dce1e6);border-radius:16px;background:var(--card-background-color,#fff)}.beta{margin:20px 0}p{line-height:1.5}label{display:grid;gap:7px;margin:16px 0;font-size:14px}.check{display:flex;align-items:center;gap:10px}
    input,textarea,button{font:inherit;color:inherit}input:not([type=checkbox]),textarea{width:100%;padding:11px;border:1px solid var(--divider-color,#cfd7df);border-radius:8px;background:var(--primary-background-color,#f5f7f9)}textarea{min-height:90px;resize:vertical}button{border:1px solid transparent;border-radius:9px;background:var(--primary-color,#1479bd);color:var(--text-primary-color,#fff);padding:10px 15px;cursor:pointer}button:disabled{opacity:.55;cursor:wait}.secondary,nav button{background:var(--card-background-color,#fff);color:var(--primary-text-color,#202731);border-color:var(--divider-color,#dce1e6)}nav button[aria-current=page]{background:var(--primary-color,#1479bd);color:var(--text-primary-color,#fff)}.error{padding:12px;background:var(--error-color,#b00020);color:#fff;border-radius:8px}.message{padding:12px;border:1px solid var(--divider-color,#dce1e6);border-radius:8px}footer{margin-top:30px}@media(max-width:600px){main{padding:16px}.compact{margin-left:0}header h1{font-size:22px}}`;
}

if (!customElements.get("dlrg-workspace-panel")) customElements.define("dlrg-workspace-panel", WorkspacePanel);
