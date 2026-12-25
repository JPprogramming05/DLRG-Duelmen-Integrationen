const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {JSDOM} = require('jsdom');
const source = fs.readFileSync(path.join(__dirname, '../custom_components/dlrg_duelmen/assets/dlrg-nina-cards.js'), 'utf8');
const ENTITY = 'binary_sensor.nina_duelmen';
function warning(severity, headline='Warnung', description='Details') {return {severity, headline, description, sent:'2026-12-25T10:00:00Z'};}
function setup(variant='details', warnings=[], state=warnings.length ? 'on' : 'off') {
  const dom = new JSDOM('<!doctype html><body></body>', {runScripts:'outside-only', url:'http://ha.test'});
  dom.window.eval(source);
  const w=dom.window;
  const hass={connected:true, states:{[ENTITY]:{entity_id:ENTITY, state, attributes:{region_code:'055580000000', location:'Dülmen', warnings}}}};
  const card=w.document.createElement('dlrg-nina-ampel-'+variant);
  card.setConfig({type:'custom:dlrg-nina-ampel-'+variant, entity:ENTITY});
  w.document.body.append(card);card.hass=hass;
  return {dom,w,card,hass};
}
function active(card) {return [...card.shadowRoot.querySelectorAll('.lamp.active')].map(e=>e.dataset.color);}

test('all three cards appear once in the picker, even if the script loads twice',()=>{
 const s=setup();s.w.eval(source);assert.equal(s.w.customCards.length,3);for(const card of s.w.customCards)assert.ok(s.w.customElements.get(card.type));s.dom.window.close();
});
test('horizontal lights run green, yellow, red from left to right',()=>{
 const s=setup('horizontal');assert.deepEqual([...s.card.shadowRoot.querySelectorAll('.lamp')].map(e=>e.dataset.color),['green','yellow','red']);assert.deepEqual(active(s.card),['green']);s.dom.window.close();
});
for(const variant of ['vertical','details'])test(variant+' lights run red, yellow, green from top to bottom',()=>{
 const s=setup(variant);assert.deepEqual([...s.card.shadowRoot.querySelectorAll('.lamp')].map(e=>e.dataset.color),['red','yellow','green']);s.dom.window.close();
});
for(const [severity,color] of [['Minor','yellow'],['Moderate','yellow'],['Severe','red'],['Extreme','red']])test(severity+' has the documented color',()=>{
 const s=setup('details',[warning(severity)]);assert.deepEqual(active(s.card),[color]);s.dom.window.close();
});
test('highest severity wins even if the integration is sorted newest first',()=>{
 const s=setup('details',[warning('Minor','Neuere Meldung'),warning('Extreme','Extremwarnung')]);assert.deepEqual(active(s.card),['red']);assert.match(s.card.shadowRoot.querySelector('.summary').textContent,/Extremwarnung/);s.dom.window.close();
});
for(const state of ['unavailable','unknown'])test(state+' is neutral and never green',()=>{
 const s=setup('details',[],state);assert.deepEqual(active(s.card),[]);assert.match(s.card.shadowRoot.textContent,/Daten nicht verfügbar/);s.dom.window.close();
});
test('disconnected browser does not keep a reassuring green light',()=>{
 const s=setup();s.card.hass={...s.hass,connected:false};assert.deepEqual(active(s.card),[]);s.dom.window.close();
});
test('unknown severity and contradictory attributes remain neutral',()=>{
 for(const [warnings,state]of [[[warning('Unknown')],'on'],[[],'on'],[[warning('Extreme')],'off']]){const s=setup('details',warnings,state);assert.deepEqual(active(s.card),[]);s.dom.window.close();}
});
test('details variant has the requested heading and no-warning message',()=>{
 const s=setup();assert.match(s.card.shadowRoot.querySelector('.heading').textContent,/NINA•Dülmen/);assert.equal(s.card.shadowRoot.querySelector('.summary').textContent,'Keine Warnung vorhanden');assert.ok(s.card.shadowRoot.querySelector('.details-layout > .light + .copy'));s.dom.window.close();
});
test('source HTML is reduced to readable text without rendering active markup',()=>{
 const s=setup('details',[warning('Severe','<img src=x onerror=alert(1)>Feuer','<script>alert(1)</script><p>Fenster &amp; Türen schließen.</p>')]);assert.equal(s.card.shadowRoot.querySelector('img,script,iframe'),null);assert.match(s.card.shadowRoot.querySelector('.summary').textContent,/Feuer. Fenster & Türen schließen/);assert.doesNotMatch(s.card.shadowRoot.querySelector('.summary').textContent,/alert/);s.dom.window.close();
});
test('selected missing source is not replaced by a different location',()=>{
 const s=setup();s.card.setConfig({entity:'binary_sensor.deleted'});assert.deepEqual(active(s.card),[]);assert.match(s.card.shadowRoot.textContent,/Daten nicht verfügbar/);s.dom.window.close();
});
test('keyboard and pointer open native more-info without executing an action',()=>{
 const s=setup();const events=[];s.card.addEventListener('hass-more-info',e=>events.push(e.detail));const card=s.card.shadowRoot.querySelector('ha-card');card.click();card.dispatchEvent(new s.w.KeyboardEvent('keydown',{key:'Enter'}));assert.equal(events.length,2);assert.equal(events[0].entityId,ENTITY);s.dom.window.close();
});
test('entity changes update the signal while unrelated state changes preserve the DOM',()=>{
 const s=setup();const before=s.card.shadowRoot.querySelector('ha-card');s.card.hass={...s.hass,states:{...s.hass.states,'light.other':{state:'on'}}};assert.equal(s.card.shadowRoot.querySelector('ha-card'),before);s.card.hass={...s.hass,states:{[ENTITY]:{...s.hass.states[ENTITY],state:'on',attributes:{...s.hass.states[ENTITY].attributes,warnings:[warning('Severe')]}}}};assert.deepEqual(active(s.card),['red']);s.dom.window.close();
});
test('visual editor selects a NINA source and preserves the card type',()=>{
 const s=setup();s.hass.states['binary_sensor.display']={entity_id:'binary_sensor.display',state:'on',attributes:{}};const editor=s.w.document.createElement('dlrg-nina-card-editor');editor.setConfig({type:'custom:dlrg-nina-ampel-horizontal'});editor.hass=s.hass;const select=editor.shadowRoot.querySelector('#entity');assert.equal(select.options.length,2);let config;editor.addEventListener('config-changed',e=>config=e.detail.config);select.value=ENTITY;select.dispatchEvent(new s.w.Event('change'));assert.equal(config.type,'custom:dlrg-nina-ampel-horizontal');assert.equal(config.entity,ENTITY);s.dom.window.close();
});

test('current entity-first picker receives all three NINA suggestions',()=>{
 const s=setup();const suggestions=s.w.customCards.map(card=>card.getEntitySuggestion(s.hass,ENTITY));
 assert.equal(suggestions.length,3);for(const suggestion of suggestions){assert.equal(suggestion.config.entity,ENTITY);assert.match(suggestion.config.type,/^custom:dlrg-nina-ampel-/);}
 assert.equal(s.w.customCards[0].getEntitySuggestion(s.hass,'light.unrelated'),null);s.dom.window.close();
});
test('related NINA sensors resolve to the warning source on the same device',()=>{
 const s=setup();s.hass.states['sensor.nina_severity']={entity_id:'sensor.nina_severity',state:'severe',attributes:{}};
 s.hass.entities={[ENTITY]:{device_id:'nina1'},'sensor.nina_severity':{device_id:'nina1'},'sensor.other':{device_id:'other'}};
 assert.equal(s.w.customCards[0].getEntitySuggestion(s.hass,'sensor.nina_severity').config.entity,ENTITY);
 assert.equal(s.w.customCards[0].getEntitySuggestion(s.hass,'sensor.other'),null);s.dom.window.close();
});
test('old announcement entry is removed in place without dropping third-party cards',()=>{
 const s=setup();const registry=s.w.customCards;registry.push({type:'dlrg-announcement-card'},{type:'third-party'});
 s.w.eval(source);assert.equal(s.w.customCards,registry);assert.equal(registry.some(card=>card.type==='dlrg-announcement-card'),false);assert.equal(registry.some(card=>card.type==='third-party'),true);assert.equal(registry.filter(card=>card.type.startsWith('dlrg-nina-')).length,3);s.dom.window.close();
});
