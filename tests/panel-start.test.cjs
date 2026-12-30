const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');
const source = fs.readFileSync(path.join(__dirname, '../custom_components/dlrg_duelmen/assets/dlrg-workspace.js'), 'utf8');
const tick = () => new Promise(resolve => setTimeout(resolve, 0));

test('panel accepts HA properties before connection and renders after connection', async () => {
  const { window } = new JSDOM('<body></body>', { runScripts: 'outside-only', url: 'https://ha.test' });
  try {
    window.eval(source);
    const calls = [];
    const entity = 'sensor.jet_next';
    const eventState = title => ({
      entity_id: entity, state: '2099-01-07T16:30:00Z',
      attributes: {
        appointment_tracker: true, source_available: true,
        next_event: {
          title, start: '2099-01-07T17:30:00+01:00',
          end: '2099-01-07T19:30:00+01:00', all_day: false,
        },
      },
    });
    const hass = {
      connected: true, user: { is_admin: true },
      states: { [entity]: eventState('JET Sprechfunk') },
      callWS: async message => {
        calls.push(message.type);
        return message.type.endsWith('/profiles')
          ? { profiles: [{ entity_id: entity, name: 'JET', module: 'jet' }] }
          : { engine: 'python' };
      },
    };
    const panel = window.document.createElement('dlrg-workspace-panel');
    // Match ha-panel-custom: set properties, then appendChild.
    assert.doesNotThrow(() => { panel.panel = {}; panel.hass = hass; panel.narrow = false; });
    window.document.body.append(panel);
    await tick();
    await panel.updateComplete;
    assert.match(panel.shadowRoot.textContent, /Beta 0.4/);
    assert.ok(calls.includes('dlrg_duelmen/workspace/profiles'));
    const card = panel.shadowRoot.querySelector('dlrg-next-event-card');
    assert.ok(card);
    assert.match(card.shadowRoot.textContent, /JET Sprechfunk/);
    const updatedHass = { ...hass, states: { [entity]: eventState('JET Bootskunde') } };
    assert.doesNotThrow(() => { panel.hass = updatedHass; });
    await panel.updateComplete;
    assert.match(card.shadowRoot.textContent, /JET Bootskunde/);
    panel.remove();
    window.document.body.append(panel);
    await panel.updateComplete;
    assert.match(panel.shadowRoot.textContent, /Beta 0.4/);
    assert.match(panel.shadowRoot.querySelector('dlrg-next-event-card').shadowRoot.textContent, /JET Bootskunde/);
  } finally { window.close(); }
});
