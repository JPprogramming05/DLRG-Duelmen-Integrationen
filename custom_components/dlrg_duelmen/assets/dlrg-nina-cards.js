/* DLRG Dülmen: NINA dashboard cards. Native Web Components, no runtime dependencies. */
(() => {
  const TYPES = [
    ['dlrg-nina-ampel-horizontal', 'NINA · Ampel waagerecht', 'horizontal'],
    ['dlrg-nina-ampel-vertical', 'NINA · Ampel senkrecht', 'vertical'],
    ['dlrg-nina-ampel-details', 'NINA · Ampel mit Details', 'details'],
  ];
  const LEVELS = {Minor: 1, Moderate: 2, Severe: 3, Extreme: 4};
  const LABELS = {Minor: 'Geringe Warnung', Moderate: 'Mäßige Warnung', Severe: 'Schwere Warnung', Extreme: 'Extreme Warnung'};
  const escape = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[char]));
  const isNinaSource = state => Boolean(state?.entity_id?.startsWith('binary_sensor.') && typeof state.attributes.region_code === 'string' && Array.isArray(state.attributes.warnings));
  const sources = hass => Object.values(hass?.states || {}).filter(isNinaSource);
  const sourceFor = (hass, entityId) => {
    if (isNinaSource(hass?.states?.[entityId])) return entityId;
    const device = hass?.entities?.[entityId]?.device_id;
    if (!device) return null;
    return sources(hass).find(state => hass.entities[state.entity_id]?.device_id === device)?.entity_id || null;
  };
  const text = value => {
    const template = document.createElement('template');
    template.innerHTML = String(value || '').replace(/<br\s*\/?>|<\/p>/gi, ' ');
    template.content.querySelectorAll('script,style,iframe,object,embed').forEach(element => element.remove());
    return (template.content.textContent || '').replace(/\s+/g, ' ').trim();
  };
  const CSS = `
    :host{display:block;container-type:inline-size;height:100%;color:var(--primary-text-color,#202124);font-family:var(--paper-font-body1_-_font-family,Roboto,Arial,sans-serif)}
    ha-card{display:block;box-sizing:border-box;height:100%;padding:18px;border:1px solid var(--ha-card-border-color,var(--divider-color,#dce0e5));border-radius:var(--ha-card-border-radius,16px);background:var(--ha-card-background,var(--card-background-color,#fff));box-shadow:var(--ha-card-box-shadow,none);overflow:hidden}
    ha-card[role=button]{cursor:pointer}ha-card:focus-visible{outline:2px solid var(--primary-color,#1976d2);outline-offset:3px}
    .heading{font-size:15px;font-weight:600;line-height:1.35;overflow-wrap:anywhere;letter-spacing:.01em}.dot{color:var(--secondary-text-color,#6b7280);margin:0 6px}.simple{text-align:center}.simple .heading{margin-bottom:14px}
    .light{--lamp-size:clamp(24px,12cqi,42px);display:flex;gap:10px;padding:12px;background:#20252b;border:1px solid #ffffff0f;border-radius:32px;box-shadow:inset 0 1px 2px #ffffff0a;flex:none;width:max-content;margin:auto}
    .light.vertical{flex-direction:column}.simple .light.vertical{--lamp-size:clamp(30px,26cqi,42px)}.lamp{display:block;box-sizing:border-box;width:var(--lamp-size);height:var(--lamp-size);border-radius:50%;border:1px solid #ffffff0c;background:#ffffff0b;box-shadow:inset 0 2px 3px #0004}
    .lamp.green{background:#35c67a13}.lamp.yellow{background:#f4c54213}.lamp.red{background:#f45d6513}
    .lamp.active.green{background:#35c67a;box-shadow:0 0 15px #35c67a30,inset 0 1px 2px #fff3}.lamp.active.yellow{background:#f4c542;box-shadow:0 0 15px #f4c54230,inset 0 1px 2px #fff3}.lamp.active.red{background:#f45d65;box-shadow:0 0 15px #f45d6530,inset 0 1px 2px #fff3}
    .state{margin-top:12px;font-size:13px;font-weight:500;line-height:1.4;color:var(--secondary-text-color,#6b7280)}
    .details-layout{display:flex;gap:18px;align-items:center;height:100%;min-height:120px}.details-layout .light{--lamp-size:30px;gap:7px;padding:9px;margin:0}.copy{flex:1;min-width:0}.copy .heading{font-size:17px;margin-bottom:9px}.summary{font-size:14px;line-height:1.5;overflow-wrap:anywhere;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}.copy .state{font-size:12px;margin-top:8px}.unknown .state{color:var(--secondary-text-color,#6b7280)}
    @container (max-width:230px){ha-card{padding:12px}.details-layout{gap:12px}.copy .heading{font-size:15px}.summary{font-size:13px}.light{gap:7px;padding:9px}}
  `;

  class NinaCard extends HTMLElement {
    constructor() { super(); this.attachShadow({mode: 'open'}); }
    static getConfigElement() { return document.createElement('dlrg-nina-card-editor'); }
    static getStubConfig(hass) { return {entity: sources(hass)[0]?.entity_id || ''}; }
    setConfig(config) {
      if (config.entity && (typeof config.entity !== 'string' || !config.entity.startsWith('binary_sensor.'))) throw new Error('Bitte den NINA-Warn-Binärsensor auswählen.');
      this._config = {...config}; this._render();
    }
    set hass(hass) {
      const state = hass.states?.[this._config?.entity];
      const connected = hass.connected !== false && hass.connection?.connected !== false;
      const changed = !this._hass || state !== this._state || connected !== this._connected;
      this._hass = hass; this._state = state; this._connected = connected;
      if (changed) this._render();
    }
    getCardSize() { return this.constructor.variant === 'vertical' ? 5 : 3; }
    getGridOptions() {
      const variant = this.constructor.variant;
      return {columns: variant === 'vertical' ? 3 : variant === 'horizontal' ? 6 : 12, rows: this.getCardSize(), min_columns: variant === 'details' ? 6 : 3, min_rows: this.getCardSize()};
    }
    _model() {
      const state = this._hass?.states?.[this._config.entity];
      const location = String(this._config.name || state?.attributes.location || 'Warngebiet');
      const unknown = message => ({location, color: 'unknown', label: message, summary: message, count: 0});
      if (!this._config.entity) return unknown('NINA-Warngebiet auswählen');
      if (!state || this._connected === false || !['on', 'off'].includes(state.state)) return unknown('Daten nicht verfügbar');
      const warnings = state.attributes.warnings;
      if (!Array.isArray(warnings) || typeof state.attributes.region_code !== 'string') return unknown('Kein NINA-Warnsensor');
      if (state.state === 'off' && warnings.length === 0) return {location, color: 'green', label: 'Keine Warnung vorhanden', summary: 'Keine Warnung vorhanden', count: 0};
      if (state.state !== 'on' || warnings.length === 0) return unknown('Warnungsdaten unvollständig');
      if (warnings.some(warning => !warning || !Object.hasOwn(LEVELS, warning.severity))) return unknown('Warnstufe unbekannt');
      const sorted = [...warnings].sort((a, b) => LEVELS[b.severity] - LEVELS[a.severity] || String(b.sent || '').localeCompare(String(a.sent || '')));
      const highest = sorted[0];
      const headline = text(highest.headline) || 'Amtliche Warnung';
      const description = text(highest.description);
      return {location, color: LEVELS[highest.severity] >= 3 ? 'red' : 'yellow', label: LABELS[highest.severity], summary: description && description !== headline ? `${headline}. ${description}` : headline, count: warnings.length};
    }
    _render() {
      if (!this._config) return;
      const model = this._model();
      const variant = this.constructor.variant;
      const horizontal = variant === 'horizontal';
      const lamps = (horizontal ? ['green', 'yellow', 'red'] : ['red', 'yellow', 'green']).map(color => `<span class="lamp ${color} ${model.color === color ? 'active' : ''}" data-color="${color}"></span>`).join('');
      const light = `<div class="light ${horizontal ? 'horizontal' : 'vertical'}" role="img" aria-label="${escape(model.label)}">${lamps}</div>`;
      const heading = `NINA<span class="dot" aria-hidden="true">•</span>${escape(model.location)}`;
      const label = model.count > 1 ? `${model.label} · ${model.count} Warnungen` : model.label;
      const knownEntity = Boolean(this._config.entity && this._hass?.states?.[this._config.entity]);
      this.shadowRoot.innerHTML = `<style>${CSS}</style><ha-card class="${model.color}" ${knownEntity ? 'role="button" tabindex="0"' : 'role="group"'} aria-label="${escape(`NINA ${model.location}: ${label}`)}">
        ${variant === 'details' ? `<div class="details-layout">${light}<div class="copy"><div class="heading">${heading}</div><div class="summary" aria-live="polite">${escape(model.summary)}</div>${model.summary === label ? '' : `<div class="state">${escape(label)}</div>`}</div></div>` : `<div class="simple"><div class="heading">${heading}</div>${light}<div class="state" aria-live="polite">${escape(label)}</div></div>`}
      </ha-card>`;
      const card = this.shadowRoot.querySelector('ha-card');
      const moreInfo = () => { if (knownEntity) this.dispatchEvent(new CustomEvent('hass-more-info', {detail: {entityId: this._config.entity}, bubbles: true, composed: true})); };
      card.addEventListener('click', moreInfo);
      card.addEventListener('keydown', event => { if (['Enter', ' '].includes(event.key)) {event.preventDefault(); moreInfo();} });
    }
  }

  class NinaEditor extends HTMLElement {
    constructor() { super(); this.attachShadow({mode: 'open'}); }
    setConfig(config) {this._config = {...config}; this._render();}
    set hass(hass) {
      this._hass = hass;
      const signature = JSON.stringify(sources(hass).map(state => [state.entity_id, state.attributes.location]));
      if (signature !== this._signature) {this._signature = signature; this._render();}
    }
    _render() {
      if (!this._config) return;
      const states = sources(this._hass);
      const selected = this._config.entity || '';
      const entries = states.map(state => `<option value="${escape(state.entity_id)}">${escape(state.attributes.location || state.entity_id)}</option>`).join('');
      const missing = selected && !states.some(state => state.entity_id === selected) ? `<option value="${escape(selected)}">${escape(selected)} (nicht verfügbar)</option>` : '';
      this.shadowRoot.innerHTML = `<style>:host{display:block;font:inherit;color:var(--primary-text-color)}label{display:grid;gap:8px;margin:16px 0;font-size:14px}select,input{font:inherit;padding:12px;border:1px solid var(--divider-color,#aaa);border-radius:8px;color:var(--primary-text-color,#222);background:var(--card-background-color,#fff);box-sizing:border-box;width:100%}p{font-size:13px;line-height:1.5;color:var(--secondary-text-color,#777)}</style><label>Warngebiet<select id="entity"><option value="">Warngebiet auswählen …</option>${missing}${entries}</select></label><label>Ortsname auf der Karte (optional)<input id="name" placeholder="Name aus der Integration"></label><p>Das Warngebiet zuerst unter Geräte & Dienste → DLRG Dülmen Integration → Amtliche Warnungen (NINA) einrichten. Die Karte berücksichtigt dessen Filter. Anklicken öffnet die Warnungsdetails.</p>`;
      this.shadowRoot.getElementById('entity').value = selected;
      this.shadowRoot.getElementById('name').value = this._config.name || '';
      for (const key of ['entity', 'name']) this.shadowRoot.getElementById(key).addEventListener('change', event => {
        this._config = {...this._config, [key]: event.target.value};
        this.dispatchEvent(new CustomEvent('config-changed', {detail: {config: this._config}, bubbles: true, composed: true}));
      });
    }
  }
  if (!customElements.get('dlrg-nina-card-editor')) customElements.define('dlrg-nina-card-editor', NinaEditor);
  window.customCards = window.customCards || [];
  // HA retains a reference to this array. Remove only our retired card in place.
  for (let index = window.customCards.length - 1; index >= 0; index--) {
    if (window.customCards[index].type === 'dlrg-announcement-card') window.customCards.splice(index, 1);
  }
  for (const [type, name, variant] of TYPES) {
    class VariantCard extends NinaCard {static variant = variant;}
    if (!customElements.get(type)) customElements.define(type, VariantCard);
    const entry = {
      type, name, description: 'Amtliche Warnungen für ein eingerichtetes NINA-Warngebiet.', preview: true,
      documentationURL: 'https://github.com/JPprogramming05/DLRG-Duelmen-Integrationen#nina-ampelkarten',
      getEntitySuggestion: (hass, entityId) => {
        const entity = sourceFor(hass, entityId);
        return entity ? {config: {type: 'custom:' + type, entity}} : null;
      },
    };
    const existing = window.customCards.find(card => card.type === type);
    if (existing) Object.assign(existing, entry); else window.customCards.push(entry);
  }
})();
