const { test, afterEach } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { JSDOM } = require('jsdom');
const source = fs.readFileSync(require('node:path').join(__dirname, '../custom_components/dlrg_duelmen/assets/dlrg-workspace.js'), 'utf8');
const windows = new Set();
afterEach(() => { for (const window of windows) window.close(); windows.clear(); });
const tick = () => new Promise(resolve => setTimeout(resolve, 0));

async function setup(admin = true, engine = 'python') {
  const { window } = new JSDOM('<!doctype html><body></body>', { runScripts: 'outside-only', url: 'https://ha.test' });
  windows.add(window);
  window.eval(source);
  const calls = [];
  const status = { label: 'Beta 0.4', enabled: engine !== 'python', connected: engine === 'rust', engine, fallback_count: 0, last_error: null, protocol: 1, url: 'http://local-dlrg-duelmen-beta:8099', has_token: true };
  const hass = { connected: true, user: { is_admin: admin }, states: {}, callWS: async message => {
    calls.push(message);
    if (message.type.endsWith('/profiles')) return { profiles: [] };
    if (message.type.endsWith('/configure')) return { ...status, enabled: message.enabled, engine: message.enabled ? 'rust' : 'python' };
    return status;
  }};
  const panel = window.document.createElement('dlrg-workspace-panel');
  window.document.body.append(panel);
  panel.hass = hass;
  await tick();
  return { window, panel, hass, calls };
}

test('beta shows version and fallback explicitly', async () => {
  const { panel } = await setup(true, 'python_fallback');
  assert.match(panel.shadowRoot.textContent, /Beta 0.4/);
  assert.match(panel.shadowRoot.textContent, /Python übernimmt/);
});

test('read-only accounts cannot see backend controls or a key input', async () => {
  const { panel } = await setup(false);
  assert.doesNotMatch(panel.shadowRoot.textContent, /Beta-Einstellungen|Rust verbinden/);
  assert.equal(panel.shadowRoot.querySelector('[name=backend_token]'), null);
});

test('admin can disable Rust without sending a stored token', async () => {
  const { panel, calls } = await setup(true, 'rust');
  [...panel.shadowRoot.querySelectorAll('button')].find(button => button.textContent === 'Beta-Einstellungen').click();
  await tick();
  const token = panel.shadowRoot.querySelector('[name=backend_token]');
  assert.equal(token.value, '');
  [...panel.shadowRoot.querySelectorAll('button')].find(button => button.textContent === 'Python-Betrieb').click();
  await tick();
  const call = calls.find(message => message.type === 'dlrg_duelmen/beta/configure');
  assert.deepEqual({ ...call }, { type: 'dlrg_duelmen/beta/configure', enabled: false });
  assert.match(panel.shadowRoot.textContent, /Python-Betrieb aktiviert/);
});

test('failed connection leaves the previous mode visible and explains the error', async () => {
  const { panel, hass } = await setup(true);
  [...panel.shadowRoot.querySelectorAll('button')].find(button => button.textContent === 'Beta-Einstellungen').click();
  await tick();
  hass.callWS = async () => { throw new Error('test'); };
  [...panel.shadowRoot.querySelectorAll('button')].find(button => button.textContent === 'Rust verbinden').click();
  await tick();
  assert.match(panel.shadowRoot.textContent, /Verbindung fehlgeschlagen/);
  assert.match(panel.shadowRoot.querySelector('.status').textContent, /Python-Betrieb/);
});
