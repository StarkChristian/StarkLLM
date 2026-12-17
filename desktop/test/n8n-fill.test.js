// Topol film v3, 17 Dec 2026 (fresh sandbox, qwen3:14b): "Erstelle mir einen n8n-Workflow TEST-Morgennachrichten, der
// mir jeden Morgen um 7 Uhr die Schlagzeilen der Tagesschau zeigt, und führe ihn einmal aus." The model called
// create_workflow_simple with template schedule_rss_text and no time and no url ("NOT CREATED"), then sent a malformed
// retry. The app fills what the call left out from the user's message (n8n-fill.js); what it cannot is ONE question.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const fill = require('../n8n-fill');
const simple = require('../n8n-simple');
const core = require('../n8n-core');
const client = require('../mcp-client');
const { createFakeN8n } = require('../testdata/fake-n8n-mcp');

const DE = 'Erstelle mir einen n8n-Workflow TEST-Morgennachrichten, der mir jeden Morgen um 7 Uhr die Schlagzeilen der Tagesschau zeigt, und führe ihn einmal aus.';
const EN = 'Create an n8n workflow called TEST-MorningNews that shows me the BBC headlines every morning at 7am, and run it once.';
// "Make an n8n workflow named TEST-Morgennachrichten that shows me the BBC Persian headlines every day at 7 in the
// morning, and run it once." (Persian digits)
const FA = '\u06cc\u06a9 \u0648\u0631\u06a9\u200c\u0641\u0644\u0648 n8n \u0628\u0647 \u0627\u0633\u0645 TEST-Morgennachrichten \u0628\u0633\u0627\u0632 \u06a9\u0647 \u0647\u0631 \u0631\u0648\u0632 \u0633\u0627\u0639\u062a \u06f7 \u0635\u0628\u062d \u062a\u06cc\u062a\u0631\u0647\u0627\u06cc \u0628\u06cc\u200c\u0628\u06cc\u200c\u0633\u06cc \u0641\u0627\u0631\u0633\u06cc \u0631\u0627 \u0628\u0647 \u0645\u0646 \u0646\u0634\u0627\u0646 \u0628\u062f\u0647\u062f \u0648 \u06cc\u06a9 \u0628\u0627\u0631 \u0627\u062c\u0631\u0627\u06cc\u0634 \u06a9\u0646.';
// the call qwen3:14b sent (recorded): the template without its fields
const RECORDED = { name: 'TEST-Morgennachrichten', template: 'schedule_rss_text', fields: {} };

test('time, source and name from a message, only when unambiguous', () => {
  for (const [text, time, url, name] of [
    [DE, '07:00', 'https://www.tagesschau.de/xml/rss2/', 'TEST-Morgennachrichten'],
    [EN, '07:00', 'https://feeds.bbci.co.uk/news/rss.xml', 'TEST-MorningNews'],
    [FA, '07:00', 'https://feeds.bbci.co.uk/persian/rss.xml', 'TEST-Morgennachrichten'],
  ]) assert.deepStrictEqual([fill.timeIn(text), fill.sourceIn(text), fill.nameIn(text)], [time, url, name], text);
  for (const [text, time] of [['um 07:30 Uhr', '07:30'], ['at 6.45 pm', '18:45'], ['um 7 Uhr abends', '19:00'], ['tous les jours à 8h', '08:00'], ['a las 9', '09:00'], ['saat 7', '07:00'], ['每天早上7点', '07:00'], ['毎朝7時', '07:00'], ['\u0627\u0644\u0633\u0627\u0639\u0629 \u0668', '08:00'],
    ['um 7:30 und um 8 Uhr', null], ['am 17.12.2026', null], ['jeden Morgen', null], ['', null]]) assert.strictEqual(fill.timeIn(text), time, text);
  // two sources, or a common word only: nothing is chosen
  assert.strictEqual(fill.sourceIn('Tagesschau und BBC'), null);
  assert.strictEqual(fill.sourceIn('zur Zeit keine Nachrichten'), null);
  assert.strictEqual(fill.nameIn('Create a workflow that shows news'), null);
});

async function setup(t) {
  const fake = createFakeN8n();
  const base = await fake.listen();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-n8n-fill-'));
  const conn = new client.HttpConnection({ url: `${base}/mcp-server/http`, headers: { Authorization: `Bearer ${fake.token}` } });
  t.after(async () => { await fake.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  await client.connect(conn);
  return { fake, c: core.createConnector({ conn, backups: core.createBackups({ dir, keep: core.KEEP }), base, sleep: async () => {}, pollTries: 5 }) };
}
const made = (fake) => [...fake.workflows.values()].pop().wf;

test('the recorded call without time and url, with the film\'s sentence: created at 07:00 from the Tagesschau feed', async (t) => {
  const { fake, c } = await setup(t);
  const r = await c.run('create_workflow_simple', RECORDED, { asked: DE });
  assert.strictEqual(r.verified, true, r.text);
  assert.match(r.text, /^Created and read back from n8n/);
  assert.match(r.text, /StarkLLM filled in from the user's message \(the call left them out\): time "07:00", url https:\/\/www\.tagesschau\.de\/xml\/rss2\/\./);
  const wf = made(fake);
  assert.strictEqual(wf.name, 'TEST-Morgennachrichten');
  assert.deepStrictEqual(wf.nodes[0].parameters.rule.interval[0], { field: 'days', daysInterval: 1, triggerAtHour: 7, triggerAtMinute: 0 });
  assert.strictEqual(wf.nodes[1].parameters.url, 'https://www.tagesschau.de/xml/rss2/');
  assert.ok(!JSON.stringify(wf).includes('_asked'), 'the message is not stored in the workflow');
  // and it runs once: the headlines come back as text
  assert.match((await c.run('run_workflow', { workflowId: r.workflowId })).text, /Output of the last step "Headlines as text"/);
});

test('English and Persian: the same recorded call is created from the message', async (t) => {
  const { fake, c } = await setup(t);
  for (const [asked, url, name] of [[EN, 'https://feeds.bbci.co.uk/news/rss.xml', 'TEST-MorningNews'], [FA, 'https://feeds.bbci.co.uk/persian/rss.xml', 'TEST-Morgennachrichten']]) {
    const r = await c.run('create_workflow_simple', { template: 'schedule_rss_text' }, { asked });
    assert.strictEqual(r.verified, true, r.text);
    const wf = made(fake);
    assert.deepStrictEqual([wf.name, wf.nodes[0].parameters.rule.interval[0].triggerAtHour, wf.nodes[1].parameters.url], [name, 7, url]);
    assert.match(r.text, /filled in from the user's message.*name "/);
  }
});

test('a malformed call (nothing usable): the app builds the news template from the message, recorded as filled', async (t) => {
  const { fake, c } = await setup(t);
  const r = await c.run('create_workflow_simple', {}, { asked: DE });
  assert.strictEqual(r.verified, true, r.text);
  assert.match(r.text, /filled in from the user's message.*template "schedule_rss_text", time "07:00", url https:\/\/www\.tagesschau\.de\/xml\/rss2\/, name "TEST-Morgennachrichten"/);
  assert.strictEqual(made(fake).nodes.length, 4);
  assert.deepStrictEqual(r.filled.length, 4);
  // no source or no time, or a mail asked for: nothing is built by the app
  for (const asked of ['Zeig mir jeden Morgen die Tagesschau', 'um 7 Uhr die Nachrichten', 'Schick mir um 7 Uhr die Tagesschau per E-Mail']) {
    const n = fake.workflows.size;
    const x = await c.run('create_workflow_simple', {}, { asked });
    assert.strictEqual(x.verified, false, asked);
    assert.strictEqual(fake.workflows.size, n);
  }
});

test('still incomplete: ONE concrete question and the same tool with the call to repeat', async (t) => {
  const { fake, c } = await setup(t);
  const r = await c.run('create_workflow_simple', RECORDED, { asked: 'Erstelle einen Workflow, der mir jeden Morgen die Schlagzeilen der Tagesschau zeigt' });
  assert.strictEqual(r.verified, false);
  assert.match(r.text, /^NOT CREATED: template schedule_rss_text is missing time\. StarkLLM took url https:\/\/www\.tagesschau\.de\/xml\/rss2\/ from the user's message\. Ask the user exactly one question: "At what time of day should it run \(for example 07:00\)\?"/);
  const call = JSON.parse(r.text.split('\n')[0].slice(r.text.indexOf('{"template"')));
  assert.deepStrictEqual(call, { template: 'schedule_rss_text', fields: { url: 'https://www.tagesschau.de/xml/rss2/', time: '<time: the user\'s answer>' }, name: 'TEST-Morgennachrichten' });
  assert.ok(!/steps|create_workflow\b|schedule_rss_email/.test(r.text.split('\n')[0]), 'no other tool, no other template');
  assert.strictEqual(fake.workflows.size, 0);
  // the answer filled in: created
  call.fields.time = '07:00';
  assert.strictEqual((await c.run('create_workflow_simple', call, {})).verified, true);
  assert.ok(simple.TEMPLATES.schedule_rss_text);
});

test('run now, asked in the message: in the ten languages; never a schedule or an activation', () => {
  for (const text of [DE, 'führe es aus', 'run it once', 'show me the headlines now', 'exécute-le', 'ejecútalo una vez', 'eseguilo', 'bir kez çalıştır', '运行一次', '一度実行して',
    '\u06cc\u06a9 \u0628\u0627\u0631 \u0627\u062c\u0631\u0627\u06cc\u0634 \u06a9\u0646', '\u0634\u063a\u0644\u0647 \u0627\u0644\u0622\u0646']) assert.strictEqual(fill.runIntent(text), true, text);
  for (const text of ['Aktiviere ihn', 'und aktiviere ihn', 'jeden Morgen um 7', 'führe ihn jeden Morgen aus', 'der jeden Morgen um 7 Uhr ausgeführt wird', 'run it every morning', 'a workflow that runs daily', 'switch it on',
    '\u0647\u0631 \u0631\u0648\u0632 \u0627\u062c\u0631\u0627 \u0634\u0648\u062f', '']) assert.strictEqual(fill.runIntent(text), false, text);
});

// Topol, 17 Dec 2026: "fuehre ihn einmal aus" (no umlaut) did not run it, "führe" did
test('German without umlauts, and accents left out, read like the real spelling', () => {
  for (const text of ['fuehre ihn einmal aus', 'Fuehre ihn einmal aus.', 'FUEHRE IHN EINMAL AUS', 'fuhre ihn einmal aus', 'jetzt einmal ausfuehren', 'zeig mir jetzt die Schlagzeilen', 'ejecutalo una vez', 'execute-le', 'bir kez calistir']) assert.strictEqual(fill.runIntent(text), true, text);
  for (const text of ['fuehre ihn taeglich aus', 'fuhre ihn taglich um 7 aus', 'Aktiviere ihn']) assert.strictEqual(fill.runIntent(text), false, text);
  assert.strictEqual(fill.timeIn('um 7 Uhr frueh'), '07:00');
  assert.strictEqual(fill.timeIn('um 7 Uhr abends'), '19:00');
  assert.strictEqual(fill.sourceIn('die Schlagzeilen von El Pais'), 'https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/portada');
  assert.strictEqual(fill.sourceIn('die Schlagzeilen von El País'), 'https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/portada');
  const film = 'Erstelle mir einen n8n-Workflow TEST-Morgennachrichten, der mir jeden Morgen um 7 Uhr die Schlagzeilen der Tagesschau zeigt, und fuehre ihn einmal aus.';
  assert.deepStrictEqual([fill.runIntent(film), fill.timeIn(film), fill.sourceIn(film), fill.nameIn(film)], [true, '07:00', 'https://www.tagesschau.de/xml/rss2/', 'TEST-Morgennachrichten']);
});
