// "Open starkllm.com" in the chat: the address and the wish are recognised by code in ten languages, letters and file
// names are not, the buttons do nothing before a click, and Offline and Confidential refuse
// (docs/open-website-from-chat.md).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { siteWish, siteOf, spokenAddress, searchAddress, searchProblem, openAddress } from '../src/utils/openSite.js';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8');
const kind = (text) => { const w = siteWish(text); return w && `${w.kind} ${w.host}`; };

test('a wish to open a page, in ten languages, also without https and spoken', () => {
  for (const text of [
    'Kannst du bitte die Webseite StarkLLM.com mal aufmachen?', 'mach die Seite stark llm punkt com auf', '\u00d6ffne www.starkllm.com.',
    'open starkllm.com', 'Can you open the website StarkLLM.com?', 'open stark llm dot com please', 'https://starkllm.com', 'starkllm.com',
    'Ouvre le site starkllm.com', 'ouvrez stark llm point com', 'Abre starkllm.com, por favor', 'abre la p\u00e1gina stark llm punto com',
    'Apri il sito starkllm.com', 'starkllm.com sitesini a\u00e7', 'starkllm nokta com adresini a\u00e7',
    '\u6253\u5f00starkllm.com', '\u8bf7\u6253\u5f00 starkllm \u70b9 com', 'starkllm.com\u3092\u958b\u3044\u3066\u304f\u3060\u3055\u3044', 'starkllm \u30c9\u30c3\u30c8\u30b3\u30e0 \u3092\u958b\u3044\u3066',
    '\u0627\u0641\u062a\u062d \u0645\u0648\u0642\u0639 starkllm.com', '\u0627\u0641\u062a\u062d stark llm \u0646\u0642\u0637\u0629 \u0643\u0648\u0645',
    '\u0633\u0627\u06cc\u062a starkllm.com \u0631\u0648 \u0628\u0627\u0632 \u06a9\u0646', '\u0633\u0627\u06cc\u062a stark llm \u0646\u0642\u0637\u0647 \u06a9\u0627\u0645 \u0631\u0627 \u0628\u0627\u0632 \u06a9\u0646',
  ]) assert.equal(kind(text), 'open starkllm.com', text);
});

test('a question about what a page says, in ten languages', () => {
  for (const text of [
    'was steht auf starkllm.com?', 'Fasse https://starkllm.com/ zusammen.', 'What does starkllm.com say?', 'summarize starkllm.com',
    'Que dit le site starkllm.com ?', '\u00bfQu\u00e9 dice starkllm.com?', 'cosa dice starkllm.com', 'starkllm.com sitesinde ne yaz\u0131yor?',
    'starkllm.com\u4e0a\u5199\u4e86\u4ec0\u4e48\uff1f', 'starkllm.com \u306b\u4f55\u304c\u66f8\u3044\u3066\u3042\u308a\u307e\u3059\u304b\uff1f',
    '\u0645\u0627\u0630\u0627 \u064a\u0642\u0648\u0644 \u0645\u0648\u0642\u0639 starkllm.com\u061f', '\u062f\u0631 starkllm.com \u0686\u0647 \u0646\u0648\u0634\u062a\u0647 \u0634\u062f\u0647\u061f',
  ]) assert.equal(kind(text), 'read starkllm.com', text);
  assert.equal(siteWish('What does https://example.com/a?b=1 say?').url, 'https://example.com/a?b=1');
});

test('no offer for e-mail addresses, file names, letters, warnings and ordinary questions', () => {
  for (const text of [
    'open report.pdf', '\u00f6ffne rechnung.docx', 'open node.js docs', 'open the mail from info@starkllm.com', 'schreibe an info@starkllm.com',
    'Is starkllm.com safe to open?', '\u00d6ffne nicht boese.com', "don't open evil.com", 'N\u2019ouvre pas lemonde.fr', 'evil.com \u0631\u0627 \u0628\u0627\u0632 \u0646\u06a9\u0646',
    'Ihr Paket wartet. \u00d6ffnen Sie dhl-zoll.com und zahlen Sie 2,99 \u20ac', 'Open your-bank-login.com to keep your account',
    'Visit prize-desk.com now! You won 500 $', 'Compare starkllm.com with others', 'Der Punkt com ist wichtig', 'the point is to open org files',
    'Wie \u00f6ffne ich eine Datei?', 'open a-site.com and b-site.com', 'open https://google.com@evil.com', 'open 192.168.1.1', '\u00f6ffne fritz.local', 'open http://localhost:8000', '',
    `Dear customer,\nplease visit our page\nand open example.com`, `open example.com ${'and more words '.repeat(30)}`,
  ]) assert.equal(siteWish(text), null, text);
});

test('an address shows the host it leads to', () => {
  assert.deepEqual(siteOf('www.Example.com/x'), { url: 'https://www.example.com/x', host: 'example.com' });
  for (const bad of ['https://a@b.com', 'https://nohost', 'https://x.local/', 'javascript:alert(1)', 'https://10.0.0.1/', '']) assert.equal(siteOf(bad), null, bad);
  assert.equal(spokenAddress('geh auf stark l l m punkt com'), 'geh auf starkllm.com');
});

test('the button opens the own window, or the browser of the system where the own one is off', async () => {
  const asked = [];
  assert.deepEqual(await openAddress('https://example.com/', { openBrowser: async (u) => { asked.push(u); return { ok: true }; } }), { where: 'own' });
  assert.deepEqual(asked, ['https://example.com/']);
  assert.deepEqual(await openAddress('https://example.com/', { openBrowser: async () => ({ error: 'offline' }) }), { error: 'offline' });
  const opened = [];
  globalThis.window = { open: (...a) => opened.push(a) };
  try { assert.deepEqual(await openAddress('https://example.com/', null), { where: 'system' }); } finally { delete globalThis.window; }
  assert.deepEqual(opened, [['https://example.com/', '_blank', 'noopener,noreferrer']]);
  assert.deepEqual(await openAddress('file:///c:/x', null), { error: 'address' });
});

test('a web search without results offers the browser; the reason may be missing', () => {
  const h = (o) => ({ get: (k) => (k in o ? o[k] : null) });
  assert.equal(searchProblem(h({ 'X-Web-Failed': 'blocked_by_check' }), true), 'blocked_by_check');
  assert.equal(searchProblem(h({ 'X-Web-Failed': 'something new' }), true), 'unreachable');
  assert.equal(searchProblem(h({ 'X-Web-Failed': '' }), true), '');
  assert.equal(searchProblem(h({ 'X-Web-Failed': 'no_results' }), false), '');
  assert.equal(searchProblem(h({}), true), '');
  assert.equal(searchProblem(h({ 'X-Answer-Kind': 'rule' }), true), 'no_results');
  assert.equal(searchAddress('  Was ist\n heute los? '), 'https://duckduckgo.com/?q=Was%20ist%20heute%20los%3F');
});

test('the chat asks the engine before it offers, and only the buttons open, read or send', () => {
  const hook = read('../src/hooks/useSiteOffers.js');
  assert.match(hook, /if \(offline\) verdict = \{ code: privacyLevel === 'confidential' \? 'confidential' : 'offline' \};\s+else \{/);
  assert.match(hook, /post\('check'/);
  const offer = hook.slice(hook.indexOf('const offer = async'), hook.indexOf('const actions = {'));
  assert.doesNotMatch(offer, /openAddress|post\('read'|send\(/);
  const buttons = read('../src/components/SiteOffer.jsx');
  assert.doesNotMatch(buttons, /useEffect/);
  for (const call of ['actions.usePage(question)', 'actions.read(offer)']) assert.ok(buttons.includes(`onClick={() => answerFrom(() => ${call})}`), call);
  const app = read('../src/App.jsx');
  assert.match(app, /if \(!page && !busy && await sites\.offer\(text\)\) return;/);
  assert.ok(app.indexOf('asksForWebTask(text)) {') < app.indexOf('sites.offer(text)'), 'a job on a site is a web task first');
});

test('Offline and Confidential win at the three places of the web: the buttons, the own key, the web search', () => {
  const hook = read('../src/hooks/useSiteOffers.js');
  assert.match(hook, /const refused = offline \? \{ error: privacyLevel === 'confidential' \? 'confidential' : 'offline' \} : null;/);
  for (const start of ['open: (url) => (refused ?', 'read: async (o) => {\n      if (refused) return refused;', 'usePage: async (question) => {\n      if (refused) return refused;']) {
    assert.ok(hook.replaceAll('\r\n', '\n').includes(start), start);
  }
  const app = read('../src/App.jsx');
  assert.match(app, /if \(useWebSearch && !offline && !page\) await deliverSearchKey\(token\);/); // a page was read: no search, no key
  assert.match(app, /use_web_search: useWebSearch && !offline, page/);
});

test('the search card under an answer holds the button and its note only: the reason is the answer\'s own line', () => {
  // owner, 28 Dec 2026: an English question got the engine's English line on the human check, then the same advice
  // again in the interface language (German) from this card. The engine's line, in the language of the question, says
  // why; the card keeps only what belongs to the button, in the interface language.
  const card = read('../src/components/SiteOffer.jsx');
  const notes = [...card.matchAll(/\{search && <p className=\{styles\.(\w+)\}>\{t\('([^']+)'\)\}<\/p>\}/g)].map((m) => m[2]);
  assert.deepEqual(notes, ['The button opens DuckDuckGo with your question.']);
  assert.doesNotMatch(card, /search in the browser yourself|whether you are a human/);
});
