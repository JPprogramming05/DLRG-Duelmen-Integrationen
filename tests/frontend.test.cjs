const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {JSDOM} = require('jsdom');
const source = fs.readFileSync(path.join(__dirname, '../custom_components/samsungtv_mdc/assets/dlrg-announcement-card.js'), 'utf8');
const tick = () => new Promise(resolve => setImmediate(resolve));
const profile = {id:'p1',revision:1,name:'Schulungsraum',speakers:['media_player.sonos'],tts_entity:'tts.piper',text:'Achtung: {meldung}',gong:'doppelgong',volume:.45,playback_mode:'announce',language:'',audio_base_url:'',groupalarm_entity:'sensor.groupalarm_einsatz',message_attribute:'meldung',automatic:false,cooldown:15};
async function setup(admin=true) {
  const dom=new JSDOM('<!doctype html><body></body>',{runScripts:'outside-only',url:'http://ha.test'});
  const w=dom.window;
  w.HTMLDialogElement.prototype.showModal=function(){this.setAttribute('open','');};
  w.HTMLDialogElement.prototype.close=function(){this.removeAttribute('open');this.dispatchEvent(new w.Event('close'));};
  w.HTMLMediaElement.prototype.pause=function(){};
  w.HTMLMediaElement.prototype.play=function(){this.dataset.played="true";return Promise.resolve();};
  w.confirm=()=>true;
  w.eval(source);
  const calls=[];
  let data={enabled:true,profiles:[structuredClone(profile)],queued:0,status:{state:'idle'}};
  let subscribed;
  const hass={user:{is_admin:admin},states:{'media_player.sonos':{entity_id:'media_player.sonos',state:'idle',attributes:{friendly_name:'Sonos Schulung'}},'tts.piper':{entity_id:'tts.piper',state:'unknown',attributes:{friendly_name:'Piper Deutsch'}},'sensor.groupalarm_einsatz':{entity_id:'sensor.groupalarm_einsatz',state:'Einsatz',attributes:{meldung:'Testmeldung',stichwort:'Übung'}}},
    connection:{subscribeMessage:async callback=>{subscribed=callback;callback(data);return()=>{};}},
    callWS:async request=>{calls.push(structuredClone(request));if(request.type.endsWith('/get'))return structuredClone(data);if(request.type.endsWith('/save')){const saved={...request.profile,id:request.profile_id || 'new1',revision:2};data.profiles=[...data.profiles.filter(p=>p.id!==saved.id),saved];subscribed(data);return saved;}if(request.type.endsWith('/preview'))return{preview_id:'preview1',url:'/api/dlrg_duelmen/announcement/preview1.wav',text:'Fertige Durchsage',duration:3};if(request.type.endsWith('/send'))return{job_id:'j1'};if(request.type.endsWith('/delete')){data.profiles=data.profiles.filter(p=>p.id!==request.profile_id);subscribed(data);return{};}}
  };
  const card=w.document.createElement('dlrg-announcement-card');card.setConfig({type:'custom:dlrg-announcement-card'});w.document.body.append(card);card.hass=hass;await tick();
  return{dom,w,card,calls,hass,push:change=>{data={...data,...change};subscribed(data);}};
}

test('card registers in picker without creating a sidebar panel', async()=>{
  const s=await setup();assert.equal(s.w.customCards[0].name,'DLRG Durchsagen');assert.ok(s.card.shadowRoot.querySelector('ha-card'));assert.equal(s.card.shadowRoot.querySelector('iframe'),null);s.dom.window.close();
});
test('manual announcement goes to the selected persistent profile',async()=>{
  const s=await setup();const text=s.card.shadowRoot.querySelector('#message');text.value='Test für die Wachbesatzung.';text.dispatchEvent(new s.w.Event('input'));s.card.shadowRoot.querySelector('#groupalarm').click();s.card.shadowRoot.querySelector('#send').click();await tick();const request=s.calls.find(c=>c.type.endsWith('/send'));assert.equal(request.profile_id,'p1');assert.equal(request.message,'Test für die Wachbesatzung.');assert.equal(request.use_groupalarm,false);s.dom.window.close();
});
test('test announcement never reads GroupAlarm',async()=>{
 const s=await setup();s.card.shadowRoot.querySelector('#test').click();await tick();const request=s.calls.find(c=>c.type.endsWith('/send'));assert.equal(request.use_groupalarm,false);assert.match(request.message,/Testdurchsage/);s.dom.window.close();
});
test('settings dialog has voice, speakers, five gongs and opt-in automation',async()=>{
 const s=await setup();s.card.shadowRoot.querySelector('#settings').click();await tick();const d=s.card.shadowRoot.querySelector('dialog');assert.ok(d.open);assert.equal(d.querySelector('#gong').options.length,6);assert.equal(d.querySelector('#tts_entity').value,'tts.piper');assert.equal(d.querySelector('#automatic').checked,false);assert.match(d.querySelector('audio').src,/doppelgong\.wav$/);s.dom.window.close();
});
test('existing profile edits use optimistic revision checking',async()=>{
 const s=await setup();s.card.shadowRoot.querySelector('#settings').click();await tick();const d=s.card.shadowRoot.querySelector('dialog');d.querySelector('#name').value='Halle';d.querySelector('#save').click();await tick();await tick();const r=s.calls.find(c=>c.type.endsWith('/save'));assert.equal(r.profile_id,'p1');assert.equal(r.expected_revision,1);assert.equal(r.profile.name,'Halle');assert.equal(r.profile.volume,.45);s.dom.window.close();
});
test('new profile dialog does not overwrite the selected existing profile',async()=>{
 const s=await setup();s.card.shadowRoot.querySelector('#settings').click();await tick();let d=s.card.shadowRoot.querySelector('dialog');d.querySelector('#editProfile').value='';d.querySelector('#editProfile').dispatchEvent(new s.w.Event('change'));await tick();d=s.card.shadowRoot.querySelector('dialog');d.querySelector('#name').value='Fahrzeughalle';d.querySelector('#speakers').options[0].selected=true;d.querySelector('#tts_entity').value='tts.piper';d.querySelector('#save').click();await tick();const r=s.calls.find(c=>c.type.endsWith('/save'));assert.equal(r.profile_id,undefined);assert.equal(r.profile.name,'Fahrzeughalle');assert.equal(r.profile.automatic,false);s.dom.window.close();
});
test('non-admin users get playback controls but no configuration editor',async()=>{
 const s=await setup(false);assert.equal(s.card.shadowRoot.querySelector('#settings'),null);assert.ok(s.card.shadowRoot.querySelector('#send'));s.dom.window.close();
});
test('profile text and card title cannot inject HTML',async()=>{
 const s=await setup();s.card.setConfig({type:'custom:dlrg-announcement-card',title:'<img src=x onerror=alert(1)>'});assert.equal(s.card.shadowRoot.querySelectorAll('img').length,1);assert.match(s.card.shadowRoot.querySelector('header strong').textContent,/<img/);s.dom.window.close();
});
test('editor preview cannot dispatch audio',async()=>{
 const s=await setup();s.card.preview=true;s.card.shadowRoot.querySelector('#send').click();await tick();assert.equal(s.calls.filter(c=>c.type.endsWith('/send')).length,0);s.dom.window.close();
});

test('a removed configured profile never silently switches to another speaker target',async()=>{
 const s=await setup();s.card.setConfig({type:'custom:dlrg-announcement-card',profile_id:'deleted'});assert.equal(s.card.shadowRoot.querySelector('#send').disabled,true);assert.equal(s.card.shadowRoot.querySelector('#profile').value,'');s.card.shadowRoot.querySelector('#send').click();await tick();assert.equal(s.calls.filter(c=>c.type.endsWith('/send')).length,0);s.dom.window.close();
});

test('full announcement preview uses browser audio and never sends to speakers',async()=>{
 const s=await setup();s.card.shadowRoot.querySelector('#preview').click();await tick();await tick();const audio=s.card.shadowRoot.querySelector('#fullPreview audio');assert.ok(audio);assert.match(audio.src,/\/api\/dlrg_duelmen\/announcement\/preview1\.wav$/);assert.equal(audio.dataset.played,'true');assert.equal(s.calls.filter(c=>c.type.endsWith('/send')).length,0);assert.equal(s.calls.filter(c=>c.type.endsWith('/preview')).length,1);s.dom.window.close();
});
test('sending after preview selects the exact prepared audio',async()=>{
 const s=await setup();s.card.shadowRoot.querySelector('#preview').click();await tick();await tick();assert.equal(s.card.shadowRoot.querySelector('#send').textContent,'Vorhörfassung senden');s.card.shadowRoot.querySelector('#send').click();await tick();const request=s.calls.find(c=>c.type.endsWith('/send'));assert.equal(request.preview_id,'preview1');s.dom.window.close();
});
test('editing the message invalidates the previous audio preview',async()=>{
 const s=await setup();s.card.shadowRoot.querySelector('#preview').click();await tick();await tick();const text=s.card.shadowRoot.querySelector('#message');text.value='Anderer Text';text.dispatchEvent(new s.w.Event('input'));assert.equal(s.card.shadowRoot.querySelector('#fullPreview audio'),null);s.card.shadowRoot.querySelector('#send').click();await tick();assert.equal(s.calls.find(c=>c.type.endsWith('/send')).preview_id,undefined);s.dom.window.close();
});
