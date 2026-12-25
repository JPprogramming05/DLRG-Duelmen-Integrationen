/* DLRG Dülmen · Shared GroupAlarm / DIVERA alarm display. */
(() => {
  const TYPE='dlrg-alarmdisplay-card';
  const isAlarmEntity=state=>state?.attributes?.alarm_display===true;
  const pickEntity=(hass,entities=[])=>[...new Set([...entities,...Object.keys(hass?.states||{})])].find(id=>id.startsWith('sensor.')&&isAlarmEntity(hass?.states?.[id]));
  const node=(tag,cls,text)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=text;return el;};
  const time=value=>{if(!value)return '';const date=new Date(typeof value==='number'?value*1000:value);return Number.isNaN(date.valueOf())?'':date.toLocaleString('de-DE',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'});};
  class AlarmDisplay extends HTMLElement {
    constructor(){super();this.attachShadow({mode:'open'});this._index=0;}
    static getConfigElement(){return document.createElement(`${TYPE}-editor`);}
    static getStubConfig(hass,entities=[]){return {entity:pickEntity(hass,entities)||'',title:'Alarmdisplay'};}
    setConfig(config){if(!config.entity||typeof config.entity!=='string')throw new Error('Bitte die Quellenstatus-Entität eines DLRG-Alarmdisplays auswählen.');this._config={...config};this._render();}
    set hass(hass){const previous=this._hass,id=this._config?.entity;this._hass=hass;if(previous&&previous.states?.[id]===hass.states?.[id]&&previous.connected===hass.connected)return;this._render();}
    getCardSize(){return 5;}
    getGridOptions(){return {columns:12,rows:5,min_columns:6,min_rows:3};}
    _render(){
      if(!this._config||!this._hass)return;
      const state=this._hass.states?.[this._config.entity],valid=isAlarmEntity(state),attrs=valid?state.attributes:{};
      const connected=this._hass.connected!==false&&!!state&&state.state!=='unavailable'&&state.state!=='unknown';
      const alarms=Array.isArray(attrs.incidents)?attrs.incidents:[];
      this._index=Math.max(0,Math.min(this._index,alarms.length-1));
      const alarm=alarms[this._index],healthy=connected&&valid&&attrs.all_available===true;
      const sources=Object.values(attrs.source_status||{}),degraded=!healthy||alarm?.stale===true;
      this.shadowRoot.innerHTML=`<style>
      :host{display:block;height:100%;--alarm-red:#dc313d;--alarm-muted:var(--secondary-text-color,#9ba5b4)}*{box-sizing:border-box}
      ha-card{display:block;height:100%;overflow:hidden;background:var(--ha-card-background,var(--card-background-color,#1c2330));color:var(--primary-text-color,#f3f5f8);border:1px solid var(--divider-color,#344052);border-radius:var(--ha-card-border-radius,16px)}
      .content{padding:24px;min-height:240px;display:flex;flex-direction:column;gap:18px;border-top:4px solid var(--divider-color,#4e596a)}.content.active{border-top-color:var(--alarm-red)}.content.degraded{border-top-color:#e4ac4d}
      .head,.foot,.pager{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.head{justify-content:space-between}.title{text-transform:uppercase;letter-spacing:.1em;font-size:12px;font-weight:650;color:var(--alarm-muted)}
      .status{font-size:12px;padding:5px 9px;border-radius:6px;background:var(--secondary-background-color,#293344)}.active .status{color:#ffb6bc;background:#8b19272e}.degraded .status{color:var(--primary-text-color);background:#bd84292e}
      h2{margin:0;font-size:clamp(24px,3vw,42px);line-height:1.13;font-weight:700;overflow-wrap:anywhere;letter-spacing:-.03em}.message{margin:0;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.5;font-size:16px;max-height:22em;overflow:auto}
      .time{font-size:12px;color:var(--alarm-muted)}.location{display:flex;gap:8px;align-items:flex-start;font-size:15px;overflow-wrap:anywhere}.location ha-icon{--mdc-icon-size:19px;flex-shrink:0;color:var(--alarm-muted)}.notice{font-size:13px;line-height:1.45;color:var(--alarm-muted);padding:10px 12px;border-radius:8px;background:var(--secondary-background-color,#293344)}
      .foot{margin-top:auto;justify-content:space-between;color:var(--alarm-muted);font-size:12px}.sources{display:flex;gap:6px;flex-wrap:wrap;max-width:100%}.source{max-width:100%;overflow-wrap:anywhere;padding:4px 7px;border:1px solid var(--divider-color,#344052);border-radius:5px}.source.offline{border-style:dashed}
      button{font:inherit;color:var(--primary-text-color);background:var(--secondary-background-color,#293344);border:1px solid var(--divider-color,#344052);border-radius:8px;width:36px;height:36px;cursor:pointer}button:focus-visible{outline:2px solid var(--primary-color,#46a4f5);outline-offset:2px}.pager{gap:10px}.counter{white-space:nowrap}
      @media(max-width:420px){.content{padding:18px;gap:15px}.head{gap:8px}h2{font-size:28px}.foot{align-items:flex-start;gap:14px}}
      </style>`;
      const card=node('ha-card'),body=node('div',`content${alarms.length?' active':''}${degraded?' degraded':''}`),head=node('div','head');
      head.append(node('span','title',this._config.title||'Alarmdisplay'),node('span','status',!connected?'Verbindung unterbrochen':degraded?'Quellen prüfen':alarms.length?'Alarm aktiv':'Kein offener Alarm'));
      body.append(head,node('h2','keyword',alarm?(alarm.keyword||'Alarm ohne Stichwort'):healthy?'Keine Alarmierung':valid?'Alarmstatus unklar':'Alarmdisplay auswählen'));
      if(alarm&&time(alarm.started_at))body.append(node('span','time',time(alarm.started_at)));
      if(alarm?.message)body.append(node('p','message',alarm.message));
      if(alarm?.address){const location=node('div','location'),icon=node('ha-icon');icon.setAttribute('icon','mdi:map-marker-outline');location.append(icon,node('span','',alarm.address));body.append(location);}
      if(degraded)body.append(node('div','notice',!valid?'Die gewählte Entität gehört zu keinem DLRG-Alarmdisplay.':!connected?'Keine aktuelle Verbindung zu Home Assistant. Angezeigte Daten können veraltet sein.':alarm?'Mindestens eine Quelle ist nicht erreichbar. Bekannte Alarmdaten bleiben sichtbar und können veraltet sein.':'Mindestens eine Quelle ist nicht erreichbar. Es kann keine Entwarnung angezeigt werden.'));
      const foot=node('div','foot'),sourceList=node('div','sources');
      for(const source of sources)sourceList.append(node('span',`source${source.available?'':' offline'}`,`${source.provider==='groupalarm'?'GroupAlarm':source.provider==='divera'?'DIVERA':'Quelle'}${source.available?'':' · offline'}`));
      if(alarm)sourceList.append(node('span','source current-source',`${alarm.source}${alarm.unit?' · '+alarm.unit:''}`));foot.append(sourceList);
      if(alarms.length>1){const pager=node('div','pager');for(const [label,delta,symbol] of [['Vorheriger Alarm',-1,'‹'],['Nächster Alarm',1,'›']]){const button=node('button','',symbol);button.setAttribute('aria-label',label);button.addEventListener('click',()=>{this._index=(this._index+delta+alarms.length)%alarms.length;this._render();});pager.append(button);if(delta===-1)pager.append(node('span','counter',`${this._index+1} / ${alarms.length}`));}foot.append(pager);}
      body.append(foot);card.append(body);this.shadowRoot.append(card);
    }
  }
  class AlarmEditor extends HTMLElement {
    constructor(){super();this.attachShadow({mode:'open'});}
    setConfig(config){this._config={...config};this._render();}
    set hass(hass){this._hass=hass;const selector=this.shadowRoot.querySelector('ha-selector');if(selector)selector.hass=hass;else this._render();}
    _render(){if(!this._config||!this._hass)return;
      this.shadowRoot.innerHTML='<style>.form{display:grid;gap:16px;padding:12px 0}label{display:grid;gap:6px}input{font:inherit;padding:12px;background:var(--secondary-background-color);color:var(--primary-text-color);border:1px solid var(--divider-color);border-radius:6px}p{color:var(--secondary-text-color);line-height:1.5}</style>';
      const form=node('div','form'),selector=node('ha-selector');selector.hass=this._hass;selector.selector={entity:{filter:{integration:'dlrg_duelmen',domain:['sensor','binary_sensor']}}};selector.label='Quellenstatus des Alarmdisplays';selector.value=this._config.entity||'';
      selector.addEventListener('value-changed',event=>{event.stopPropagation();if(event.detail.value)this._change('entity',event.detail.value);});
      const label=node('label','','Überschrift'),input=node('input');input.value=this._config.title||'Alarmdisplay';input.addEventListener('change',()=>this._change('title',input.value));label.append(input);
      form.append(selector,label,node('p','','Zuerst unter Geräte & Dienste → DLRG Dülmen → Alarmdisplay die Alarmquellen auswählen. Die Karte zeigt alle offenen Alarme dieses Profils.'));this.shadowRoot.append(form);
    }
    _change(key,value){this._config={...this._config,[key]:value};this.dispatchEvent(new CustomEvent('config-changed',{detail:{config:this._config},bubbles:true,composed:true}));}
  }
  if(!customElements.get(TYPE))customElements.define(TYPE,AlarmDisplay);if(!customElements.get(`${TYPE}-editor`))customElements.define(`${TYPE}-editor`,AlarmEditor);
  const cards=window.customCards=window.customCards||[];
  if(!cards.some(card=>card.type===TYPE))cards.push({type:TYPE,name:'DLRG Alarmdisplay',description:'GroupAlarm und DIVERA mit Stichwort, Meldung, Einsatzort und Quellenstatus.',preview:true,getEntitySuggestion:(hass,entityId)=>isAlarmEntity(hass?.states?.[entityId])?{config:{type:'custom:'+TYPE,entity:entityId}}:null});
})();
