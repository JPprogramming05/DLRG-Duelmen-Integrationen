/* DLRG Dülmen · annual statistics, calendar cards and the optional workspace. */
(() => {
  const API='dlrg_duelmen/workspace/', STATS='dlrg-statistics-card', NEXT='dlrg-next-event-card';
  const node=(tag,cls,text)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=text;return el;};
  const num=value=>Number.isFinite(Number(value))?Number(value):0;
  const fire=(el,name,detail)=>el.dispatchEvent(new CustomEvent(name,{detail,bubbles:true,composed:true}));
  const ownState=(hass,id,flag)=>hass?.states?.[id]?.attributes?.[flag]===true;
  const suggest=(hass,flag)=>Object.values(hass?.states||{}).find(s=>s.attributes?.[flag]&&(flag!=='statistics'||s.attributes.metric==='year'))?.entity_id||Object.values(hass?.states||{}).find(s=>s.attributes?.[flag])?.entity_id||'';
  const button=(label,action,cls='')=>{const el=node('button',cls,label);el.type='button';el.addEventListener('click',action);return el;};
  const CSS=`:host{display:block;color:var(--primary-text-color,#202731);font-family:var(--paper-font-body1_-_font-family,Roboto,Arial,sans-serif)}*{box-sizing:border-box}ha-card{display:block;background:var(--ha-card-background,var(--card-background-color,#fff));border:1px solid var(--divider-color,#dce1e6);border-radius:var(--ha-card-border-radius,16px);overflow:hidden}.body{padding:22px;display:grid;gap:18px}.head,.row{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}h2,h3,p{margin:0}h2{font-size:20px;line-height:1.3;overflow-wrap:anywhere}h3{font-size:16px}.muted,.note{color:var(--secondary-text-color,#647080);font-size:12px;line-height:1.55}.note{padding:10px 12px;border-radius:8px;background:var(--secondary-background-color,#f3f5f7)}.warning{border-left:3px solid #d99a25}.metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.metric{border:1px solid var(--divider-color,#dce1e6);border-radius:10px;padding:13px 10px}.value{font-size:29px;font-weight:650;letter-spacing:-.03em}.label{font-size:12px;color:var(--secondary-text-color,#647080);margin-top:5px;overflow-wrap:anywhere}.chart{display:flex;align-items:stretch;gap:5px;height:135px}.column{display:flex;flex:1;min-width:0;flex-direction:column;justify-content:flex-end;align-items:stretch;gap:5px}.bar{height:var(--height);min-height:2px;background:var(--primary-color,#d4112e);border-radius:4px 4px 0 0}.axis{font-size:10px;overflow:hidden;text-align:center;color:var(--secondary-text-color,#647080)}.count{font-size:10px;text-align:center}.categories{display:grid;gap:9px}.category{display:grid;grid-template-columns:minmax(0,1fr) 40px;gap:10px;align-items:center;font-size:13px}.category span{overflow-wrap:anywhere}select,input,textarea,button{font:inherit;color:var(--primary-text-color,#202731);background:var(--ha-card-background,var(--card-background-color,#fff));border:1px solid var(--divider-color,#cdd5de);border-radius:7px;padding:9px;min-width:0}button{cursor:pointer;font-size:13px}button:hover{background:var(--secondary-background-color,#f3f5f7)}button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid var(--primary-color,#d4112e);outline-offset:2px}button[disabled]{opacity:.5;cursor:default}.empty{padding:16px 0;font-size:18px}.event-title{font-size:27px;font-weight:650;line-height:1.2;overflow-wrap:anywhere}.date{font-size:17px;font-weight:500}.countdown{font-size:12px;padding:5px 9px;border-radius:6px;background:var(--secondary-background-color,#f3f5f7)}.location{font-size:14px;overflow-wrap:anywhere}.description{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.5;font-size:14px}details>summary{cursor:pointer;font-size:13px}details .description{margin-top:10px}.error{color:var(--error-color,#c42237);font-size:13px;overflow-wrap:anywhere}.form{display:grid;gap:16px}label.field{display:grid;gap:6px;font-size:13px}textarea{width:100%;min-height:80px;resize:vertical}.check{display:flex;align-items:center;gap:10px;font-size:14px}.check input{width:18px;height:18px}.category-row{display:grid;grid-template-columns:1fr 1.5fr auto;gap:6px;margin-top:8px}.editor-note{font-size:13px;line-height:1.5;color:var(--secondary-text-color,#647080)}a{color:var(--primary-color,#b3112a)}@media(max-width:420px){.body{padding:16px;gap:15px}.value{font-size:25px}.metric{padding:11px 8px}.chart{gap:3px}.axis{font-size:9px}.event-title{font-size:25px}.category-row{grid-template-columns:1fr}.category-row button{justify-self:end}}`;

  class StatisticsCard extends HTMLElement {
    constructor(){super();this.attachShadow({mode:'open'});this._year=null;this._request=0;}
    static getConfigElement(){return document.createElement('dlrg-workspace-card-editor');}
    static getStubConfig(hass){return {entity:suggest(hass,'statistics'),chart:'months'};}
    setConfig(config){if(!config.entity)throw new Error('Bitte einen DLRG-Statistiksensor auswählen.');const changed=this._config?.entity!==config.entity;this._config={...config};if(changed){this._report=null;this._year=null;}this._render();this._load();}
    set hass(hass){const current=hass.states?.[this._config?.entity],changed=this._lastState!==current||this._connected!==hass.connected;this._lastState=current;this._connected=hass.connected;this._hass=hass;if(changed){this._render();this._load();}}
    getCardSize(){return 6;}
    getGridOptions(){return {columns:12,rows:6,min_columns:6,min_rows:4};}
    async _load(){
      if(!this._hass||!this._config||!ownState(this._hass,this._config.entity,'statistics'))return;
      const attrs=this._hass.states[this._config.entity].attributes;
      if(this._year===null)this._year=attrs.year;
      if(this._hass.connected===false)return;
      if(!this._hass.callWS){this._report=attrs;this._render();return;}
      const request=++this._request;
      try{const data=await this._hass.callWS({type:API+'report',entity_id:this._config.entity,year:this._year});if(request!==this._request)return;this._report=data;this._error='';}
      catch{if(request!==this._request)return;this._error='Archiv derzeit nicht erreichbar. Angezeigte Werte können veraltet sein.';}
      this._render();
    }
    _render(){
      if(!this._config||!this._hass)return;
      const state=this._hass.states?.[this._config.entity],attrs=state?.attributes||{},data=this._report||attrs;
      this.shadowRoot.innerHTML=`<style>${CSS}</style>`;
      const card=node('ha-card'),body=node('div','body'),head=node('div','head');
      head.append(node('h2','',this._config.title||'Alarmstatistik'));
      const years=node('select');years.setAttribute('aria-label','Kalenderjahr');
      for(const value of data.years||[data.year||new Date().getFullYear()]){const opt=node('option','',String(value));opt.value=value;years.append(opt);}years.value=String(this._year??data.year??new Date().getFullYear());
      years.addEventListener('change',()=>{this._year=Number(years.value);this._report=null;this._error='';this._render();this._load();});head.append(years);body.append(head);
      if(!attrs.statistics){body.append(node('p','empty','Statistikprofil nicht verfügbar.'));card.append(body);this.shadowRoot.append(card);return;}
      if(this._year!==null&&Number(data.year)!==this._year){body.append(node('p','note',this._error||`Statistik für ${this._year} wird geladen …`));card.append(body);this.shadowRoot.append(card);return;}
      if(this._hass.connected===false||state.state==='unavailable')body.append(node('div','note warning','Verbindung unterbrochen. Die angezeigte Statistik kann veraltet sein.'));
      const metrics=node('div','metrics');for(const [label,value] of [['Alarmierungen',data.total],['GroupAlarm',data.providers?.groupalarm],['DIVERA',data.providers?.divera]]){const metric=node('div','metric');metric.append(node('div','value',String(num(value))),node('div','label',label));metrics.append(metric);}body.append(metrics);
      const toolbar=node('div','row'),charts=node('select');charts.setAttribute('aria-label','Auswertung');
      for(const [key,label] of [['months','Monate'],['weekdays','Wochentage'],['hours','Uhrzeiten'],['categories','Kategorien']]){const opt=node('option','',label);opt.value=key;charts.append(opt);}charts.value=this._chart||this._config.chart||'months';charts.addEventListener('change',()=>{this._chart=charts.value;this._render();});toolbar.append(charts,button('CSV exportieren',()=>this._export()));body.append(toolbar);
      const kind=charts.value;
      if(kind==='categories'){
        const list=node('div','categories');for(const [label,value] of Object.entries(data.categories||{}).sort((a,b)=>b[1]-a[1])){const row=node('div','category');row.append(node('span','',label),node('strong','',String(value)));list.append(row);}if(!list.children.length)list.append(node('span','muted','Keine gezählten Alarmierungen.'));body.append(list);
      }else{
        const values=data[kind]||[],labels=kind==='months'?['Jan','Feb','Mär','Apr','Mai','Jun','Jul','Aug','Sep','Okt','Nov','Dez']:kind==='weekdays'?['Mo','Di','Mi','Do','Fr','Sa','So']:Array.from({length:24},(_,i)=>String(i));
        const chart=node('div','chart');chart.setAttribute('role','img');chart.setAttribute('aria-label',`${kind==='months'?'Monate':kind==='hours'?'Stunden':'Wochentage'}: ${values.join(', ')}`);const max=Math.max(1,...values.map(num));
        values.forEach((value,i)=>{const column=node('div','column'),bar=node('div','bar');bar.style.setProperty('--height',`${Math.max(1,num(value)/max*95)}px`);column.title=`${labels[i]}: ${num(value)}`;column.append(node('span','count',num(value)?String(value):''),bar,node('span','axis',labels[i]));chart.append(column);});body.append(chart);
      }
      body.append(node('div','muted',`01.01.–31.12.${data.year||this._year||''} · ${data.exclude_probes?'Probealarme ausgeschlossen':'Probealarme enthalten'}${data.excluded_probes?' · '+data.excluded_probes+' ausgeblendet':''}`));
      const note=data.earliest_available?`Ältester verfügbarer Alarm dieses Jahres: ${data.earliest_available}. Der API-Datenbestand kann unvollständig sein.`:'Bisher keine Alarmdaten für dieses Kalenderjahr. Ein vollständiger historischer Datenbestand ist nicht bestätigt.';body.append(node('div','note',note));
      if(Object.values(data.source_status||{}).some(s=>!s.available))body.append(node('div','note warning','Mindestens eine Alarmquelle ist nicht erreichbar. Archivwerte bleiben erhalten; neue Alarmierungen können fehlen.'));
      if(this._error)body.append(node('div','error',this._error));card.append(body);this.shadowRoot.append(card);
    }
    async _export(){try{const data=await this._hass.callWS({type:API+'export',entity_id:this._config.entity,year:this._year??this._report?.year??this._hass.states[this._config.entity].attributes.year});const url=URL.createObjectURL(new Blob(['\ufeff'+data.content],{type:'text/csv;charset=utf-8'})),link=node('a');link.href=url;link.download=data.filename;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch{this._error='Export konnte nicht erstellt werden.';this._render();}}
  }

  class NextEventCard extends HTMLElement {
    constructor(){super();this.attachShadow({mode:'open'});}
    static getConfigElement(){return document.createElement('dlrg-workspace-card-editor');}
    static getStubConfig(hass){return {entity:suggest(hass,'appointment_tracker'),show_description:false};}
    connectedCallback(){this._timer=setInterval(()=>this._render(),30000);}
    disconnectedCallback(){clearInterval(this._timer);}
    setConfig(config){if(!config.entity)throw new Error('Bitte einen DLRG-Terminsensor auswählen.');this._config={...config};this._render();}
    set hass(hass){const current=hass.states?.[this._config?.entity],changed=this._lastState!==current||this._connected!==hass.connected;this._lastState=current;this._connected=hass.connected;this._hass=hass;if(changed)this._render();}
    getCardSize(){return 3;}
    getGridOptions(){return {columns:12,rows:3,min_columns:6,min_rows:2};}
    _render(){
      if(!this._config||!this._hass)return;
      const state=this._hass.states?.[this._config.entity],attrs=state?.attributes||{},offline=this._hass.connected===false||!attrs.source_available||!state||state.state==='unavailable';
      const zone=this._hass.config?.time_zone||'Europe/Berlin';
      const event=attrs.next_event,start=event?new Date(event.start):null,end=event?new Date(event.end):null,now=new Date(),valid=event&&Number.isFinite(start.valueOf())&&Number.isFinite(end.valueOf())&&end>now;
      this.shadowRoot.innerHTML=`<style>${CSS}</style>`;const card=node('ha-card'),body=node('div','body'),head=node('div','head');head.append(node('h2','',this._config.title||'Nächster JET-Termin'));
      if(valid){const localDay=d=>{const parts=new Intl.DateTimeFormat('en-CA',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(d),get=type=>Number(parts.find(p=>p.type===type).value);return Date.UTC(get('year'),get('month')-1,get('day'));},days=Math.round((localDay(start)-localDay(now))/86400000);head.append(node('span','countdown',start<=now?'Läuft gerade':days===0?'Heute':days===1?'Morgen':`In ${days} Tagen`));}
      body.append(head);
      if(!attrs.appointment_tracker)body.append(node('div','empty','Terminprofil nicht verfügbar.'));
      else if(valid){body.append(node('div','event-title',event.title));const date=start.toLocaleDateString('de-DE',{timeZone:zone,weekday:'long',day:'2-digit',month:'2-digit',year:'numeric'});body.append(node('div','date',event.all_day?date+' · ganztägig':date+' · '+start.toLocaleTimeString('de-DE',{timeZone:zone,hour:'2-digit',minute:'2-digit'})+'–'+end.toLocaleTimeString('de-DE',{timeZone:zone,hour:'2-digit',minute:'2-digit'})+' Uhr'));if(event.location)body.append(node('div','location',event.location));if(this._config.show_description&&event.description){const details=node('details');details.append(node('summary','','Beschreibung'),node('div','description',event.description));body.append(details);}}
      else body.append(node('div','empty',offline?'Terminstatus unklar':'Kein passender Termin in den nächsten 365 Tagen.'));
      if(offline)body.append(node('div','note warning','Kalender derzeit nicht erreichbar. Angezeigte Termindaten können veraltet sein.'));
      card.append(body);this.shadowRoot.append(card);
    }
  }

  class CardEditor extends HTMLElement {
    constructor(){super();this.attachShadow({mode:'open'});}
    setConfig(config){this._config={...config};this._render();}
    set hass(hass){this._hass=hass;if(!this.shadowRoot.querySelector('.form'))this._render();}
    _render(){if(!this._config||!this._hass)return;this.shadowRoot.innerHTML=`<style>${CSS}</style>`;const form=node('div','form'),stats=this._config.type?.includes('statistics'),select=node('select');select.setAttribute('aria-label','Profil');select.append(node('option','','Profil auswählen'));
      for(const state of Object.values(this._hass.states||{})){if(!state.attributes?.[stats?'statistics':'appointment_tracker'])continue;if(stats&&state.attributes.metric!=='year')continue;const opt=node('option','',state.attributes.friendly_name||state.entity_id);opt.value=state.entity_id;select.append(opt);}if(this._config.entity&&![...select.options].some(o=>o.value===this._config.entity)){const opt=node('option','',this._config.entity+' (nicht verfügbar)');opt.value=this._config.entity;select.append(opt);}select.value=this._config.entity||'';select.addEventListener('change',()=>this._change('entity',select.value));form.append(select);
      const title=node('label','field','Überschrift'),input=node('input');input.value=this._config.title||'';input.addEventListener('change',()=>this._change('title',input.value));title.append(input);form.append(title);
      if(stats){const chart=node('select');chart.setAttribute('aria-label','Standard-Auswertung');for(const [value,label] of [['months','Monate'],['weekdays','Wochentage'],['hours','Uhrzeiten'],['categories','Kategorien']]){const opt=node('option','',label);opt.value=value;chart.append(opt);}chart.value=this._config.chart||'months';chart.addEventListener('change',()=>this._change('chart',chart.value));form.append(chart);}else{const label=node('label','check'),check=node('input');check.type='checkbox';check.checked=!!this._config.show_description;check.addEventListener('change',()=>this._change('show_description',check.checked));label.append(check,node('span','','Beschreibung aufklappbar anzeigen'));form.append(label);}
      form.append(node('p','editor-note','Das Profil wird unter Geräte & Dienste → DLRG Dülmen Integration eingerichtet.'));this.shadowRoot.append(form);
    }
    _change(key,value){this._config={...this._config,[key]:value};fire(this,'config-changed',{config:this._config});}
  }

  class WorkspacePanel extends HTMLElement {
    constructor(){super();this.attachShadow({mode:'open'});this._tab='overview';this._profiles=[];}
    connectedCallback(){this._timer=setInterval(()=>{if(this._hass?.connected!==false)this._load();},30000);this._load();}
    disconnectedCallback(){clearInterval(this._timer);}
    set hass(hass){this._hass=hass;if(!this._loaded)this._load();else for(const card of this.shadowRoot.querySelectorAll(STATS+','+NEXT))card.hass=hass;}
    set narrow(value){this._narrow=value;}
    set panel(value){this._panel=value;}
    async _load(){if(!this._hass?.callWS||this._loading||this._hass.connected===false)return;this._loading=true;try{const result=await this._hass.callWS({type:API+'profiles'});this._profiles=result.profiles;this._loaded=true;this._error='';if(this._tab!=='settings')this._render();}catch{this._error='DLRG-Oberfläche derzeit nicht erreichbar.';this._render();}finally{this._loading=false;}}
    _render(){
      if(!this._hass)return;
      this.shadowRoot.innerHTML=`<style>${CSS}:host{height:100%;background:var(--primary-background-color,#f4f6f8);overflow:auto}.shell{max-width:1280px;margin:auto;padding:28px}.brand{display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap}.brand img{width:270px;max-width:75vw;height:auto}.brand h1{font-size:25px;margin:12px 0 0;letter-spacing:-.03em}.nav{display:flex;gap:7px;flex-wrap:wrap;margin:26px 0}.nav button[aria-current=page]{background:var(--primary-color,#d4112e);color:var(--text-primary-color,#fff);border-color:transparent}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:20px;align-items:start}.settings-card{padding:22px;display:grid;gap:18px}.settings-card h3{margin:0}.intro{margin-bottom:20px}.actions{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.form-message{font-size:13px;min-height:20px}.links{display:flex;gap:20px;flex-wrap:wrap;margin-top:24px}@media(max-width:600px){.shell{padding:16px}.brand img{width:230px}}</style>`;
      const shell=node('div','shell'),brand=node('header','brand'),identity=node('div'),logo=node('img');logo.src='/dlrg_duelmen/workspace/logo.png';logo.alt='DLRG Dülmen e.V.';identity.append(logo,node('h1','','DLRG Dülmen'));brand.append(identity,button('Menü',()=>fire(this,'hass-toggle-menu',{})));shell.append(brand);
      const nav=node('nav','nav');for(const [key,label] of [['overview','Übersicht'],['statistics','Statistik'],...(this._hass.user?.is_admin?[['settings','Einstellungen']]:[])]){const tab=button(label,()=>{this._tab=key;this._render();});tab.setAttribute('aria-current',key===this._tab?'page':'false');nav.append(tab);}shell.append(nav);
      if(this._error)shell.append(node('p','error',this._error));
      const grid=node('div','grid');
      if(this._tab==='settings'){
        shell.append(node('p','note intro','Hier änderst du Filter und Anzeigeoptionen. Neue Funktionen und Zugangsdaten richtest du über Geräte & Dienste ein.'));
        for(const profile of this._profiles)grid.append(this._settings(profile));
      }else{
        const visible=this._profiles.filter(p=>this._tab==='overview'||p.module==='statistics');
        for(const profile of visible){const card=node(profile.module==='statistics'?STATS:NEXT);card.setConfig({type:'custom:'+(profile.module==='statistics'?STATS:NEXT),entity:profile.entity_id,title:profile.name});card.hass=this._hass;grid.append(card);}
        if(!visible.length)grid.append(node('p','note','Noch kein passendes Profil eingerichtet. Unter Geräte & Dienste kannst du eine Alarmstatistik oder Terminanzeige hinzufügen.'));
      }
      shell.append(grid);const links=node('div','links'),settings=node('a','','Funktionen unter Geräte & Dienste einrichten');settings.href='/config/integrations/integration/dlrg_duelmen';links.append(settings);shell.append(links);this.shadowRoot.append(shell);
    }
    _settings(profile){
      const card=node('ha-card','settings-card');card.append(node('h3','',profile.name));const values=profile.settings||{},form=node('div','form');
      const field=(key,label,value,multiline=false,secret=false)=>{const wrap=node('label','field',label),input=node(multiline?'textarea':'input');input.name=key;input.value=secret?'':value||'';if(secret){input.type='password';input.autocomplete='off';input.placeholder='Nur für eine Änderung einfügen';}wrap.append(input);form.append(wrap);return input;};
      const checkbox=(key,label,value)=>{const wrap=node('label','check'),input=node('input');input.type='checkbox';input.name=key;input.checked=!!value;wrap.append(input,node('span','',label));form.append(wrap);return input;};
      checkbox('show_panel','Seitenleiste für dieses Profil aktivieren',values.show_panel!==false);
      let rules;
      if(profile.module==='statistics'){
        checkbox('exclude_probes','Probealarme ausschließen',values.exclude_probes!==false);field('probe_terms','Probealarm-Stichwörter',values.probe_terms,true);
        const group=node('details');group.append(node('summary','','Kategorien bearbeiten'));rules=node('div');const addRow=(name='',keywords='')=>{const row=node('div','category-row'),label=node('input'),terms=node('input');label.placeholder='Kategorie';label.value=name;label.setAttribute('aria-label','Kategorie');terms.placeholder='Stichwörter, mit Komma getrennt';terms.value=keywords;terms.setAttribute('aria-label','Stichwörter');row.append(label,terms,button('Entfernen',()=>row.remove()));rules.append(row);};
        for(const line of (values.category_rules||'').split('\n')){const i=line.indexOf('=');if(i>0)addRow(line.slice(0,i).trim(),line.slice(i+1).trim());}group.append(rules,button('Kategorie hinzufügen',()=>addRow()));form.append(group);
      }else{
        field('title_filter','Titelfilter (leer = alle Termine)',values.title_filter);
        if(values.source_type==='ical')field('ics_url','iCal-Kalenderlink ändern','',false,true);else{const label=node('label','field','Kalender'),select=node('select');select.name='calendar_entity';for(const state of Object.values(this._hass.states||{}).filter(s=>s.entity_id.startsWith('calendar.'))){const option=node('option','',state.attributes?.friendly_name||state.entity_id);option.value=state.entity_id;select.append(option);}select.value=values.calendar_entity||'';label.append(select);form.append(label);}
      }
      const message=node('div','form-message'),actions=node('div','actions'),save=button('Speichern',async()=>{const settings={};for(const input of form.querySelectorAll('[name]'))settings[input.name]=input.type==='checkbox'?input.checked:input.value;if(rules)settings.category_rules=[...rules.querySelectorAll('.category-row')].map(row=>{const inputs=row.querySelectorAll('input');return inputs[0].value.trim()+' = '+inputs[1].value.trim();}).join('\n');save.disabled=true;message.textContent='Wird gespeichert …';try{await this._hass.callWS({type:API+'configure',entity_id:profile.entity_id,settings});message.textContent='Gespeichert. Das Profil wird neu geladen.';await this._load();}catch{message.textContent='Speichern fehlgeschlagen. Angaben und Berechtigung prüfen.';}finally{save.disabled=false;}});
      actions.append(save,button('Jetzt synchronisieren',async()=>{try{const result=await this._hass.callWS({type:API+'refresh',entity_id:profile.entity_id});message.textContent=result.success?'Synchronisiert.':'Quelle derzeit nicht erreichbar.';}catch{message.textContent='Synchronisieren fehlgeschlagen.';}}));form.append(actions,message);card.append(form);return card;
    }
  }
  for(const [tag,cls] of [[STATS,StatisticsCard],[NEXT,NextEventCard],['dlrg-workspace-card-editor',CardEditor],['dlrg-workspace-panel',WorkspacePanel]])if(!customElements.get(tag))customElements.define(tag,cls);
  const registry=window.customCards=window.customCards||[];
  for(const [type,flag,name,description] of [[STATS,'statistics','DLRG Alarmstatistik','Dauerhafte Jahresauswertung mit Probenfilter und CSV-Export.'],[NEXT,'appointment_tracker','DLRG Nächster Termin','Nächster passender Termin aus deinem bestehenden Kalender.']]){
    const entry={type,name,description,preview:true,getEntitySuggestion:(hass,id)=>ownState(hass,id,flag)?{config:{type:'custom:'+type,entity:id}}:null};const existing=registry.find(card=>card.type===type);if(existing)Object.assign(existing,entry);else registry.push(entry);
  }
})();
