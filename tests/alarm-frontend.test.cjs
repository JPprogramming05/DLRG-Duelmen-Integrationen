const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {JSDOM}=require('jsdom');
const source=fs.readFileSync(path.join(__dirname,'../custom_components/dlrg_duelmen/assets/dlrg-alarmdisplay-card.js'),'utf8');
const ENTITY='sensor.eingang_quellenstatus';
const alarm=(id='dv:1')=>({id,source:'DIVERA 24/7',keyword:'Wasserrettung',message:'ÜBUNG – Testmeldung',address:'Testweg 1',stale:false});
function setup(alarms=[],healthy=true){
 const dom=new JSDOM('<!doctype html><body></body>',{runScripts:'outside-only'}),w=dom.window;w.eval(source);
 const attrs={alarm_display:true,incidents:alarms,all_available:healthy,source_status:{a:{provider:'divera',available:healthy}}};
 const hass={connected:true,states:{[ENTITY]:{entity_id:ENTITY,state:healthy?(alarms.length?'active':'idle'):'partial',attributes:attrs}}};
 const card=w.document.createElement('dlrg-alarmdisplay-card');card.setConfig({type:'custom:dlrg-alarmdisplay-card',entity:ENTITY});w.document.body.append(card);card.hass=hass;
 return {dom,w,card,hass};
}
test('current entity-first picker suggests the correct card, registry stays stable',()=>{
 const s=setup();const registry=s.w.customCards;s.w.eval(source);assert.equal(s.w.customCards,registry);assert.equal(registry.length,1);
 assert.equal(registry[0].getEntitySuggestion(s.hass,ENTITY).config.entity,ENTITY);assert.equal(registry[0].getEntitySuggestion(s.hass,'sensor.other'),null);
 assert.equal(s.w.customElements.get('dlrg-alarmdisplay-card').getStubConfig(s.hass).entity,ENTITY);s.dom.window.close();
});
test('actual DIVERA keyword, message and address render',()=>{
 const s=setup([alarm()]);assert.equal(s.card.shadowRoot.querySelector('h2').textContent,'Wasserrettung');assert.match(s.card.shadowRoot.textContent,/ÜBUNG – Testmeldung/);assert.match(s.card.shadowRoot.textContent,/Testweg 1/);s.dom.window.close();
});
test('multiple open alarms can be browsed with accessible controls',()=>{
 const s=setup([alarm(),{...alarm('ga:2'),keyword:'Technische Hilfe',source:'GroupAlarm'}]);assert.match(s.card.shadowRoot.querySelector('.counter').textContent,/1 \/ 2/);
 s.card.shadowRoot.querySelector('[aria-label="Nächster Alarm"]').click();assert.equal(s.card.shadowRoot.querySelector('h2').textContent,'Technische Hilfe');s.dom.window.close();
});
test('an offline source without alarms never displays no alarm',()=>{
 const s=setup([],false);assert.equal(s.card.shadowRoot.querySelector('h2').textContent,'Alarmstatus unklar');assert.match(s.card.shadowRoot.querySelector('.notice').textContent,/keine Entwarnung/);s.dom.window.close();
});
test('known alarms stay visible and marked when data is stale',()=>{
 const s=setup([{...alarm(),stale:true}],false);assert.equal(s.card.shadowRoot.querySelector('h2').textContent,'Wasserrettung');assert.match(s.card.shadowRoot.querySelector('.notice').textContent,/veraltet/);s.dom.window.close();
});
test('browser disconnection overrides reassuring source flags',()=>{
 const s=setup();s.card.hass={...s.hass,connected:false};assert.match(s.card.shadowRoot.querySelector('.status').textContent,/unterbrochen/);assert.equal(s.card.shadowRoot.querySelector('h2').textContent,'Alarmstatus unklar');s.dom.window.close();
});
test('alarm HTML is rendered as text and cannot inject elements',()=>{
 const s=setup([{...alarm(),keyword:'<img src=x onerror=alert(1)>',message:'<script>window.pwned=1</script>'}]);assert.equal(s.card.shadowRoot.querySelector('img'),null);assert.equal(s.card.shadowRoot.querySelector('script'),null);assert.equal(s.w.pwned,undefined);s.dom.window.close();
});
test('editor emits complete updated configuration',()=>{
 const s=setup();const editor=s.w.document.createElement('dlrg-alarmdisplay-card-editor');editor.setConfig({type:'custom:dlrg-alarmdisplay-card',entity:ENTITY});editor.hass=s.hass;let config;
 editor.addEventListener('config-changed',e=>config=e.detail.config);const input=editor.shadowRoot.querySelector('input');input.value='Eingang';input.dispatchEvent(new s.w.Event('change'));assert.equal(config.title,'Eingang');assert.equal(config.type,'custom:dlrg-alarmdisplay-card');assert.equal(config.entity,ENTITY);s.dom.window.close();
});
