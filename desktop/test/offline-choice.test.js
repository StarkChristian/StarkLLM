// First start: the user is asked once whether StarkLLM is fully offline. node --test test/
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createGuard } = require('../netguard');
const { askOfflineChoice, askBeforeOpening, question } = require('../offline-choice');
const i18n = require('../i18n');

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-ask-'));
const dialogAnswering = (response, seen = []) => ({ showMessageBox: async (parent, options) => { seen.push(options); return { response }; } });

test('the first start asks, and staying online is the default', async () => {
  const dir = tmp();
  const seen = [];
  const g = createGuard({ dir });
  assert.strictEqual(await askOfflineChoice({ dialog: dialogAnswering(0, seen), guard: g }), true);
  assert.strictEqual(seen.length, 1);
  assert.strictEqual(seen[0].defaultId, 0, 'the preselected button is "stay online"');
  assert.strictEqual(seen[0].cancelId, 0, 'closing the window means "stay online"');
  assert.match(seen[0].buttons[0], /online/i);
  assert.match(seen[0].buttons[1], /offline/i);
  assert.strictEqual(g.isOffline(), false);
  assert.strictEqual(g.hasAsked(), true);
});

test('going fully offline is saved and survives a restart', async () => {
  const dir = tmp();
  await askOfflineChoice({ dialog: dialogAnswering(1), guard: createGuard({ dir }) });
  const again = createGuard({ dir });
  assert.strictEqual(again.isOffline(), true);
  assert.strictEqual(again.hasAsked(), true);
});

test('it asks only once: not at the next start, not after the user changed the switch', async () => {
  const dir = tmp();
  await askOfflineChoice({ dialog: dialogAnswering(0), guard: createGuard({ dir }) });
  const seen = [];
  const next = createGuard({ dir });
  assert.strictEqual(await askOfflineChoice({ dialog: dialogAnswering(1, seen), guard: next }), false);
  assert.deepStrictEqual(seen, []);
  assert.strictEqual(next.isOffline(), false, 'a second answer is never applied');
  next.setOffline(true); // later, in Settings
  assert.strictEqual(createGuard({ dir }).hasAsked(), true, 'changing the switch keeps the "asked" mark');
  assert.strictEqual(createGuard({ dir }).isOffline(), true);
});

test('a user who turned the switch on before is not asked again after an update', async () => {
  const dir = tmp();
  fs.writeFileSync(path.join(dir, 'privacy.json'), JSON.stringify({ offline: true, asked: true }));
  const seen = [];
  assert.strictEqual(await askOfflineChoice({ dialog: dialogAnswering(0, seen), guard: createGuard({ dir }) }), false);
  assert.deepStrictEqual(seen, []);
});

test('the question is in every language of the interface', async () => {
  i18n.setLanguage('en');
  const en = question();
  try {
    for (const code of i18n.LANGUAGES) {
      i18n.setLanguage(code);
      const seen = [];
      await askOfflineChoice({ dialog: dialogAnswering(0, seen), guard: createGuard({ dir: null }) });
      const [q] = seen;
      assert.strictEqual(q.detail.split('\n\n').length, 3, `${code}: what it does, the first start, where to change it`);
      if (code === 'en') continue;
      assert.notStrictEqual(q.message, en.message, `${code}: the question is missing`);
      assert.notStrictEqual(q.buttons[0], en.online, `${code}: "stay online" is missing`);
      assert.notStrictEqual(q.buttons[1], en.offline, `${code}: "go offline" is missing`);
      q.detail.split('\n\n').forEach((part, i) => assert.notStrictEqual(part, en.detail.split('\n\n')[i], `${code}: part ${i + 1} of the explanation is missing`));
    }
    i18n.setLanguage('de');
    assert.match(question().detail, /Datenschutz & Netzwerk/);
  } finally {
    i18n.setLanguage('en');
  }
  // the question promises what the switch does: new connections are refused, and other programs are not covered
  assert.match(en.detail, /Privacy & network/);
  assert.match(en.detail, /refuses new connections/);
  assert.match(en.detail, /Other programs and the operating system are not controlled/);
  assert.doesNotMatch(en.detail, /no connection to the internet at all|nothing leaves/i);
});

test('STARKLLM_ASK_OFFLINE=0 skips the question (installer smoke test, administrators) and asks nothing later by itself', async () => {
  const dir = tmp();
  const seen = [];
  assert.strictEqual(await askOfflineChoice({ dialog: dialogAnswering(1, seen), guard: createGuard({ dir }), env: { STARKLLM_ASK_OFFLINE: '0' } }), false);
  assert.deepStrictEqual(seen, []);
  assert.strictEqual(createGuard({ dir }).isOffline(), false);
  assert.strictEqual(createGuard({ dir }).hasAsked(), false, 'the user is still asked once when the variable is not set');
});

test('the engine of the first start is started with the answer', () => {
  // main.js asks before it starts the engine; the engine gets STARKLLM_OFFLINE from the same switch
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.ok(main.indexOf('askOfflineChoice({') < main.indexOf('startAndLoad();', main.indexOf('askOfflineChoice({')));
  assert.match(fs.readFileSync(path.join(__dirname, '..', 'engine.js'), 'utf8'), /STARKLLM_OFFLINE: guard\.isOffline\(\) \? '1' : ''/);
});

test('opening from the tray asks, and only a clear yes opens; closing never asks', async () => {
  for (const code of i18n.LANGUAGES) {
    i18n.setLanguage(code);
    const seen = [];
    assert.strictEqual(await askBeforeOpening({ dialog: { showMessageBox: async (o) => { seen.push(o); return { response: 0 }; } } }), false);
    assert.strictEqual(seen[0].defaultId, 0, 'the focus is on "keep closed"');
    assert.strictEqual(seen[0].cancelId, 0, 'Escape keeps it closed');
    if (code !== 'en') assert.notStrictEqual(seen[0].message, 'Connect StarkLLM again?', code);
  }
  i18n.setLanguage('en');
  assert.strictEqual(await askBeforeOpening({ dialog: dialogAnswering(1), parent: {} }), true);
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.ok(main.includes('if (opens && !(await askBeforeOpening({ dialog, parent }))) return refreshTrayMenu();'));
  assert.ok(main.includes("const opens = LEVELS.indexOf(level) < LEVELS.indexOf(guard.level());"));
});
