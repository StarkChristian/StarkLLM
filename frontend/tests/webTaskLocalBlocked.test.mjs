// 2.8: a web task that wanted an address of this PC which is not allowed ends with a text that asks for no yes: it says
// where the user allows a tool (Settings > Privacy and permissions > "Local tools on this computer"), and the card offers that page.
// That section stands above the connection list, which can be very long.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const T = "const t = (x, v = {}) => x.replace(/[{](.+?)[}]/g, (m, k) => v[k]);";
const read = (rel) => readFileSync(new URL(`../src/${rel}`, import.meta.url), 'utf8');
let src = read('utils/webTaskText.js');
for (const [from, to] of [["import { t } from '../i18n';", T], ["import { list } from './locale';", "const list = (a) => a.join(', ');"]]) { assert.ok(src.includes(from), from); src = src.replace(from, to); }
const { webTaskErrorText, isLocalBlocked } = await import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));

const dict = (code) => JSON.parse(read(`i18n/${code}.json`));
const CODES = ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja'];
const ENDED = 'The address http://127.0.0.1:5678 of this computer is blocked and was not opened.';
const KEY = 'The address {address} is blocked: Lucy by StarkLLM does not open addresses of this computer, and an answer in the chat cannot allow it. You can allow a tool on this computer under Settings › {page} › “{section}”. Then start the task again and name the address.';

test('the end of the task says where a tool is allowed and asks for no yes', () => {
  assert.ok(isLocalBlocked(ENDED));
  assert.ok(!isLocalBlocked('example.org was not opened because you did not allow it.'));
  const text = webTaskErrorText(ENDED);
  assert.match(text, /^The address http:\/\/127\.0\.0\.1:5678 is blocked/);
  assert.match(text, /Settings › Privacy and permissions › “Local tools on this computer”/);
  assert.match(text, /an answer in the chat cannot allow it/);
  assert.ok(!text.includes('?'), 'no question');
  // the core writes exactly the sentence the page knows
  const core = readFileSync(new URL('../../desktop/webtask-core.js', import.meta.url), 'utf8');
  assert.ok(core.includes('`The address ${ownPc} of this computer is blocked and was not opened.`'));
});

test('the text is in every language, with the address and the names of the page and the section', () => {
  for (const code of CODES) {
    const d = dict(code);
    const text = d[KEY];
    assert.ok(text && text !== KEY, code);
    for (const part of ['{address}', '{page}', '{section}']) assert.ok(text.includes(part), `${code} ${part}`);
    assert.ok(!/[?\u061F\uFF1F]/.test(text), `${code}: no question`);
    assert.ok(d['Privacy and permissions'] && d['Local tools on this computer'] && d['Open Settings'], code);
  }
});

test('the card only opens the settings page; the section stands above the connection list and is scrolled to', () => {
  const card = read('components/WebTaskCard.jsx');
  const button = card.slice(card.indexOf('isLocalBlocked(task.error) && ('), card.indexOf("{task.status === 'done' && onSavePage"));
  assert.ok(button.includes('onClick={onOpenLocalTools}') && button.includes("t('Open Settings')"));
  assert.ok(!/onReply|localTools|\.add\(/.test(button), 'nothing is allowed from the chat');
  const app = read('App.jsx');
  const open = app.slice(app.indexOf('onOpenLocalTools: () => {'), app.indexOf('onSchedule: async'));
  assert.ok(open.includes("setSettingsSection('privacy')") && open.includes("'starkllm_privacy_focus', 'local-tools'"));
  assert.ok(!/webTaskBridge|localTools/.test(open), 'it opens a page of the settings and calls nothing of the browser');
  const panel = read('components/PrivacyPanel.jsx');
  const at = (s) => { const i = panel.indexOf(s); assert.ok(i > 0, s); return i; };
  const log = at("{t('Connections')}</h3>");
  assert.ok(at("{isolateLatinNames(t('Lucy by StarkLLM (browser for web tasks)'))}") < log);
  assert.ok(at("ref={showIfAsked}>{t('Local tools on this computer')}") < log);
  assert.ok(at('<ScheduledWebTasks />') < log);
  assert.ok(at("{t('What each mode blocks')}") < at("{isolateLatinNames(t('Lucy by StarkLLM (browser for web tasks)'))}"), 'the modes stay first');
});
