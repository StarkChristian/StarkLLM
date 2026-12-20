// Settings > Look and language > Languages: one page for the language of the app, understanding speech and reading
// aloud. The last two are features of their own: their components stand here as soon as they exist, and until then
// nothing speaks of them.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { SETTINGS, settingsHere } from '../src/utils/settingsRegister.js';

const url = (f) => new URL(`../src/${f}`, import.meta.url);
const read = (f) => readFileSync(url(f), 'utf8');
const parts = read('utils/languageParts.js');
const page = read('components/SettingsLanguages.jsx');
const COMPONENTS = { speech: 'DictationLanguages', voices: 'VoicePackages' };
const SETTINGS_OF = { speech: ['spoken-languages', 'speech-model'], voices: ['voices'] };

test('each part is the component of its feature, or null as long as the feature is not in this version', () => {
  assert.deepEqual([...parts.matchAll(/^ {2}(\w+): \w+,$/gm)].map((m) => m[1]), Object.keys(COMPONENTS));
  for (const [id, name] of Object.entries(COMPONENTS)) {
    const there = existsSync(url(`components/${name}.jsx`));
    assert.match(parts, new RegExp(`^ {2}${id}: ${there ? name : 'null'},$`, 'm'), `${name}.jsx ${there ? 'belongs' : 'is not there, so null stands'} in utils/languageParts.js`);
    assert.equal(parts.includes(`import ${name} from '../components/${name}';`), there, name);
  }
});

test('the parts stand on this page only, in this order: app, understanding speech, reading aloud', () => {
  assert.ok(page.indexOf('<LanguageRow />') < page.indexOf('<CalendarRow />') && page.indexOf('<CalendarRow />') < page.indexOf('Object.entries(parts)'));
  for (const f of readdirSync(url('components/')).filter((x) => x.endsWith('.jsx'))) {
    for (const name of Object.values(COMPONENTS)) assert.equal(read(`components/${f}`).includes(`<${name} `), false, `${f} draws ${name} a second time`);
  }
});

test('the search knows the settings of a part only when the part is there', () => {
  const ids = (have) => settingsHere(have).map((s) => s.id);
  for (const [part, settings] of Object.entries(SETTINGS_OF)) {
    for (const id of settings) {
      assert.equal(ids({}).includes(id), false, id);
      assert.ok(ids({ [part]: true }).includes(id), id);
    }
    assert.deepEqual(SETTINGS.filter((s) => s.needs === part).map((s) => s.id), settings);
  }
  assert.ok(ids({}).includes('language') && ids({}).includes('calendar'));
  assert.match(read('components/Settings.jsx'), /admin: isAdmin !== false, \.\.\.languagePartsHere\(\)/);
});
