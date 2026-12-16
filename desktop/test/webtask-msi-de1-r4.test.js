// Web tasks: the MSI real-app run (16 Dec 2026, test copy). A1 an answer when no page was opened, and sites named as a
// source that the task never opened; A2 links that no page showed; A3 yesterday, tomorrow and tonight in the prompt.
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const dates = require('../webtask-dates');

const AT = Date.UTC(2026, 11, 16, 17, 5); // Wednesday 16 Dec 2026, 18:05 in Berlin
const ZONE = 'Europe/Berlin';
const TODAY = dates.dayIn(AT, ZONE);

function fakeSite(pages, start) {
  let at = start;
  const did = [];
  const values = {};
  return {
    did,
    hasPage: () => Boolean(at),
    address: () => at,
    async open(url) { at = url; },
    async snapshot() {
      const p = pages[at];
      return { url: at, title: p.title, text: p.text || '', shortTexts: [], more: false,
        elements: p.elements.map((e) => ({ ...e, ...(values[e.i] !== undefined ? { value: values[e.i] } : {}) })) };
    },
    async click(i, acts = {}) {
      const el = pages[at].elements.find((e) => e.i === i);
      const bad = acts.verify ? acts.verify({ ...el }) : null;
      if (bad) return { stopped: bad.stop, now: bad.now };
      did.push(`click ${i}`);
      if (el.go) at = el.go;
      return {};
    },
    async focusInfo(i) { const el = pages[at].elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label, ...(el.dateKind ? { dateKind: el.dateKind } : {}) }; },
    async type(i, text, enter, acts = {}) { did.push(`type ${i} ${text}${acts.fill ? ' (fill)' : ''}${enter ? ' ENTER' : ''}`); values[i] = text; return {}; },
    async select(i, option) { did.push(`select ${i} ${option}`); values[i] = option; return { chosen: option }; },
    async scroll() {},
    async back() {},
    async read() { return pages[at].text || ''; },
  };
}
function script(...calls) {
  const seen = [];
  const llm = async (messages) => {
    seen.push(messages);
    const c = calls.shift();
    if (!c) return { tool_calls: [{ function: { name: 'finish', arguments: { answer: 'Fertig.' } } }] };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}
const said = (messages) => messages.map((m) => String(m.content || '')).join('\n');
async function go(pages, start, calls, { task, answer = () => ({ ok: true }), language = 'German', ...more } = {}) {
  const browser = fakeSite(pages, start);
  const llm = script(...calls);
  const asked = [];
  const events = [];
  const r = await runTask({ task, language, browser, llm, now: () => AT, timeZone: ZONE, emit: (e) => events.push(e),
    ask: async (q) => { asked.push(q); return answer(q); }, ...more });
  return { r, did: browser.did, asked, events, llm, answer: events.find((e) => e.type === 'answer') };
}

const replies = require('../webtask-replies');
const { nothingReadText } = require('../webtask-texts');

const TABLE = 'Ich habe die Recherche abgeschlossen. Die Flüge, die ich auf Google Flights und Kayak gefunden habe:\n| LH 400 | 412 € |\n| UA 901 | 389 € |\nGesehen um 14:32 Uhr.';

test('A1: no page opened, a price table "from Google Flights and Kayak": one more try, then the answer is replaced', async () => {
  const t = await go({}, '', [['finish', { answer: TABLE }], ['finish', { answer: TABLE }]], { task: 'Finde die günstigsten Flüge von Berlin nach New York.' });
  assert.match(said(t.llm.seen[1]), /You did not open any page in this task/);
  assert.equal(t.answer.text, nothingReadText('German'));
  assert.match(t.answer.text, /^Es wurde nichts nachgeschlagen/);
  assert.deepEqual(t.answer.facts.unverified, ['400', '412', '901', '389', '14:32']);
  assert.notEqual(nothingReadText('Arabic'), nothingReadText('English'));
});

test('A1: sites named as the source but never opened: one more try, then listed', async () => {
  const K = 'https://www.kayak.de/flights';
  const pages = { [K]: { title: 'KAYAK', text: 'LH 400 Berlin – New York 412 €', elements: [] } };
  const claim = 'Laut Kayak und Google Flights kostet LH 400 412 €. Quelle: skyscanner.de';
  const t = await go(pages, K, [['finish', { answer: claim }], ['finish', { answer: claim }]], { task: 'Was kostet der Flug Berlin–New York?' });
  assert.match(said(t.llm.seen[1]), /names "skyscanner.de", "google flights", but no page of these sites was opened/);
  assert.deepEqual(t.answer.facts.unverified, ['skyscanner.de', 'google flights']);
  const ok = await go(pages, K, [['finish', { answer: 'Laut Kayak kostet LH 400 412 €.' }]], { task: 'Was kostet der Flug Berlin–New York?' });
  assert.equal(ok.answer.facts, undefined, 'the site that was opened may be named');
});

test('A2: a link no page showed is taken out of the answer and listed; a link a page showed stays', async () => {
  const A = 'https://www.amazon.de/s?k=wasserkocher';
  const pages = { [A]: { title: 'Amazon', text: 'Wasserkocher 29,99 €', elements: [{ i: 1, role: 'link', label: 'Philips Wasserkocher', href: 'https://www.amazon.de/dp/B0REAL1234' }] } };
  const answer = 'Der Philips kostet 29,99 €: [ansehen](https://www.amazon.de/dp/B0REAL1234). Günstiger: [hier](https://www.amazon.de/dp/B07Q4ZQZQZ).';
  const t = await go(pages, A, [['finish', { answer }]], { task: 'Finde einen Wasserkocher bei Amazon.' });
  assert.equal(t.answer.text, 'Der Philips kostet 29,99 €: [ansehen](https://www.amazon.de/dp/B0REAL1234). Günstiger: hier.');
  assert.deepEqual(t.answer.facts.unverified, ['https://www.amazon.de/dp/B07Q4ZQZQZ']);
  assert.deepEqual(replies.linksNotSeen('https://amazon.de/dp/B0REAL1234/', new Set(['amazon.de/dp/B0REAL1234'])), []);
});

test('A3: the prompt names yesterday, tomorrow and tonight with their dates', () => {
  const line = dates.todayLine('German', AT, ZONE);
  assert.match(line, /Yesterday was Dienstag, 15\.12\.2026 \(2026-12-15\); tomorrow is Donnerstag, 17\.12\.2026 \(2026-12-17\); tonight is the night from 2026-12-16 to 2026-12-17\./);
});
