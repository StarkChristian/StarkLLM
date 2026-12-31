// Settings > Phone: the phone link's own problem is part of its status (enabled + error), and turning the link off
// clears it, so the page does not keep saying the link could not start (phonelink.js setEnabled, PhoneSettings.jsx).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createPhoneLink } = require('../phonelink');
const { createGuard } = require('../netguard');

function link(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'phone-problem-'));
  const guard = createGuard({ dir: null });
  const l = createPhoneLink({ dir, guard, getApi: () => ({ url: 'http://127.0.0.1:9', token: 'x' }), version: '2.10.0', pcName: 'GEEKOM',
    interfaces: () => ({}), firstPort: 0, listenHost: '127.0.0.1', createHome: null });
  t.after(() => { l.stop(); fs.rmSync(dir, { recursive: true, force: true }); });
  return { l, guard };
}

test('a phone link that cannot start says so in its status, and stays a status the page can show', async (t) => {
  const { l, guard } = link(t);
  guard.setOffline(true);
  const st = await l.setEnabled(true);
  assert.equal(st.enabled, true);
  assert.equal(st.listening, false);
  assert.equal(st.error, 'offline');
  assert.equal(typeof st.enabled, 'boolean');          // what the page checks (frontend/src/utils/phoneStatus.js)
});

test('turning the phone link off clears an earlier start problem', async (t) => {
  const { l, guard } = link(t);
  guard.setOffline(true);
  await l.setEnabled(true);
  guard.setOffline(false);
  const off = await l.setEnabled(false);
  assert.equal(off.enabled, false);
  assert.equal(off.error, null);
  const on = await l.setEnabled(true);                  // and on again: it starts
  assert.equal(on.listening, true);
  assert.equal(on.error, null);
});
