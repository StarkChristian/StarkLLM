// Topol scenario bank S01-S17 on the v5 build, 18 Dec 2026: German 11/18, English 6/18. English prompts lost their
// values (a time "7:00", an address "httpbin.org/get"), a daily schedule got a stray "days", example.com the user wrote
// was refused, "every hour" became 60 minutes, a webhook with extra params was never built, and "mail me" became an
// HTTP call to an invented mail URL. Each case below is one of those.
const test = require('node:test');
const assert = require('node:assert');
const values = require('../n8n-values');
const fill = require('../n8n-fill');
const simple = require('../n8n-simple');

// complete() as create_workflow_simple runs it, then build()
const make = (args, asked) => {
  const r = fill.complete(simple.TEMPLATES, simple.normalize(args), asked);
  if (r.ask) return { ask: r.ask, filled: r.filled };
  return { ...simple.build(r.args), filled: r.filled };
};
const rule = (b) => b.nodes[0].parameters.rule.interval[0];
const urlOf = (b) => b.nodes.find((n) => n.key === 'http_request').parameters.url;

test('English times: "7 am", "7:00 AM", "at 7", "7 o\'clock", "every morning at 7" are all 07:00', () => {
  for (const t of ['7 am', '7:00 AM', 'at 7', "7 o'clock", 'every morning at 7', '07:00', 7, '7 Uhr', '07.00']) {
    assert.match(String(values.normTime(t)), /^0?7:00$/, String(t));
  }
  assert.strictEqual(values.normTime('every day at 7:30 pm'), '19:30');
  assert.strictEqual(values.normTime('morning'), 'morning'); // unreadable stays: the step says why
});

test('addresses without http: "httpbin.org/get" is https://httpbin.org/get; file names and mail addresses are not', () => {
  assert.strictEqual(values.normUrl('httpbin.org/get'), 'https://httpbin.org/get');
  assert.strictEqual(values.normUrl('<https://httpbin.org/get>'), 'https://httpbin.org/get');
  assert.strictEqual(values.normUrl('news.txt'), 'news.txt');
  assert.deepStrictEqual(values.urlsIn('Every 5 minutes call httpbin.org/get, save to news.txt and mail me@mail.de'), ['https://httpbin.org/get']);
  assert.strictEqual(values.urlIn('call httpbin.org/get and https://a.de/x'), null); // two: none chosen
});

test('S02-en: "every morning at 7:00 call httpbin.org/get" builds a daily call at 07:00, also from a wrong template', () => {
  const asked = 'Create an n8n workflow that calls httpbin.org/get every morning at 7:00.';
  for (const args of [{ template: 'daily_call_url', fields: {} }, { template: 'every_minutes_call_url', fields: { url: 'httpbin.org/get' } }, { template: 'daily_call_url', fields: { time: 'morning' } }, {}]) {
    const b = make(args, asked);
    assert.ok(!b.error && !b.ask, JSON.stringify(b).slice(0, 300));
    assert.deepStrictEqual([rule(b).field, rule(b).triggerAtHour, rule(b).triggerAtMinute], ['days', 7, 0]);
    assert.strictEqual(urlOf(b), 'https://httpbin.org/get');
  }
});

test('S16-en: the address in the message is not asked for again', () => {
  const b = make({ template: 'daily_call_url', fields: { time: '08:00' } }, 'Every day at 8 am, fetch httpbin.org/get.');
  assert.ok(!b.ask, b.ask);
  assert.strictEqual(urlOf(b), 'https://httpbin.org/get');
  assert.ok(b.filled.includes('url https://httpbin.org/get'));
});

test('S07-en: an empty (malformed) create is built from the message: every N minutes or a time with an address', () => {
  const b = make({}, 'Call https://httpbin.org/get every 15 minutes.');
  assert.deepStrictEqual([rule(b).field, rule(b).minutesInterval], ['minutes', 15]);
  const none = fill.complete(simple.TEMPLATES, {}, 'Call https://httpbin.org/get and mail me the result every 15 minutes.');
  assert.ok(!none.built); // mail asked: not guessed
});

test('S03: a "days" field on a daily schedule is left out; a number of days is every N days; weekdays are refused plainly', () => {
  const steps = (days) => ({ steps: [{ type: 'schedule_trigger', params: { every: 'day', at: '08:00', days } }, { type: 'http_request', params: { url: 'https://httpbin.org/get' } }] });
  for (const d of [1, '1', 'daily', 'every day', ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']]) {
    const b = simple.build(steps(d));
    assert.ok(!b.error, `${JSON.stringify(d)}: ${b.error}`);
    assert.strictEqual(rule(b).daysInterval, 1);
  }
  assert.strictEqual(rule(simple.build(steps('2'))).daysInterval, 2);
  assert.match(simple.build(steps(['Mon', 'Fri'])).error, /no weekdays/);
});

test('S04: example.com the user wrote is taken with a warning; one the model made up is still refused', () => {
  const args = { template: 'manual_http_if', fields: { url: 'https://example.com/api', field: 'status', value: 'ok' } };
  const own = simple.build({ ...args, _asked: 'Call https://example.com/api and check if status equals ok.' });
  assert.ok(!own.error, own.error);
  assert.match(own.warnings.join(' '), /example address.*user wrote it/);
  assert.ok(simple.build({ ...args, _asked: 'Check my shop API status.' }).error);
  assert.ok(simple.build(args).error);
});

test('S05: "every hour" as 60 minutes is hourly; "every hour" in the message fills the minutes', () => {
  const b = simple.build({ template: 'every_minutes_call_url', fields: { minutes: 60, url: 'https://httpbin.org/get' } });
  assert.ok(!b.error, b.error);
  assert.deepStrictEqual([rule(b).field, rule(b).hoursInterval], ['hours', 1]);
  assert.strictEqual(rule(simple.build({ template: 'every_minutes_call_url', fields: { minutes: 120, url: 'https://httpbin.org/get' } })).hoursInterval, 2);
  const m = make({ template: 'every_minutes_call_url', fields: { url: 'https://httpbin.org/get' } }, 'Call https://httpbin.org/get every hour.');
  assert.deepStrictEqual([rule(m).field, rule(m).hoursInterval], ['hours', 1]);
  assert.strictEqual(fill.minutesIn('alle 15 Minuten'), 15);
  assert.strictEqual(fill.minutesIn('every 5 minutes and every hour'), null);
});

test('S17: a webhook with params it does not take is built without them; steps that cannot be built -> the webhook template', () => {
  const b = simple.build({ steps: [{ type: 'webhook_trigger', params: { path: 'new-order', response: 'ok', storeData: true } }, { type: 'set_fields', params: { fields: { status: 'received' } } }, { type: 'respond_to_webhook', params: { responseBody: 'thanks' } }] });
  assert.ok(!b.error, b.error);
  assert.match(b.warnings.join(' '), /left out: .*response/);
  assert.strictEqual(b.nodes[2].parameters.responseBody, 'thanks');
  const f = simple.build({ steps: [{ type: 'webhook_trigger', params: { path: 'new-order' } }, { type: 'set_fields', params: { fields: 'not an object' } }, { type: 'respond_to_webhook' }] });
  assert.ok(!f.error, f.error);
  assert.deepStrictEqual(f.nodes.map((n) => n.key), ['webhook_trigger', 'set_fields', 'respond_to_webhook']);
  assert.strictEqual(f.nodes[0].parameters.path, 'new-order');
  assert.match(f.notes.join(' '), /webhook_set_respond/);
});

test('S15-en: "mail me" never becomes an HTTP call to an invented mail address; the answer is the SMTP account', () => {
  const b = simple.build({ template: 'every_minutes_call_url', fields: { minutes: 5, url: 'https://api.emailservice.com/send' }, _asked: 'Mail me the status of my server every 5 minutes.' });
  assert.match(b.error, /SMTP account in n8n/);
  // an address the user gave is theirs
  assert.ok(!simple.build({ template: 'every_minutes_call_url', fields: { minutes: 5, url: 'https://status.mycompany.de/send-email' }, _asked: 'Every 5 minutes call status.mycompany.de/send-email and mail me' }).error);
});

test('"every N minutes" in the ten languages; a number of minutes without "every" is no interval', () => {
  for (const s of ['every 15 minutes', 'alle 15 Minuten', 'toutes les 15 minutes', 'cada 15 minutos', 'ogni 15 minuti', '15 dakikada bir', 'her 15 dakikada',
    '每15分钟', '15分ごとに', '\u0647\u0631 \u06f1\u06f5 \u062f\u0642\u06cc\u0642\u0647', '\u0643\u0644 15 \u062f\u0642\u064a\u0642\u0629']) {
    assert.strictEqual(fill.minutesIn(s), 15, s);
    assert.strictEqual(fill.timeIn(s), null, s); // "alle 15 Minuten" was also 15:00
  }
  for (const s of ['stuendlich', '每小时', '\u0647\u0631 \u0633\u0627\u0639\u062a', '\u0643\u0644 \u0633\u0627\u0639\u0629']) assert.strictEqual(fill.minutesIn(s), 60, s);
  for (const s of ['wait 15 minutes', 'in 15 Minuten', '7時15分', '\u0647\u0631 \u0633\u0627\u0639\u062a \u06f7']) assert.strictEqual(fill.minutesIn(s), null, s);
  assert.strictEqual(fill.timeIn('毎朝7時15分に'), '07:15');
  const b = make({}, 'Rufe httpbin.org/get alle 15 Minuten auf.');
  assert.deepStrictEqual([rule(b).field, rule(b).minutesInterval], ['minutes', 15]);
  const d = make({ template: 'daily_call_url', fields: { time: '07:00' } }, 'Every morning call httpbin.org/get and give up after 5 minutes.');
  assert.strictEqual(rule(d).field, 'days');
});

test('the user\'s own site is no example address, but a key or a gap in its url is still refused', () => {
  const at = (url) => simple.build({ template: 'manual_http_if', fields: { url, field: 'status', value: 'ok' }, _asked: 'Call api.myshop.de and check the status.' });
  assert.ok(!at('https://api.myshop.de/v1').error);
  assert.match(at('https://api.myshop.de/v1?api_key=abc').error, /carries a key/);
  assert.match(at('https://api.myshop.de/YOUR_ID').error, /placeholder/);
});

test('the webhook template never replaces steps it does not have: a refused address stays refused', () => {
  const b = simple.build({ steps: [{ type: 'webhook_trigger', params: { path: 'x' } }, { type: 'http_request', params: { url: 'https://example.org/api' } }, { type: 'respond_to_webhook' }] });
  assert.match(b.error, /example address/);
});

test('weekdays next to an hourly or minute schedule are refused, not left out without a word', () => {
  const s = (params) => simple.build({ steps: [{ type: 'schedule_trigger', params: { days: ['Mon', 'Fri'], ...params } }, { type: 'http_request', params: { url: 'https://httpbin.org/get' } }] }).error;
  for (const p of [{ every: 'hours', hours: 2 }, { every: 'minutes', minutes: 10 }, { every: 'minutes', minutes: 60 }, { cron: '0 8 * * *' }]) assert.match(s(p) || '', /no weekdays/, JSON.stringify(p));
});

test('a bracket that belongs to an address stays, one around it goes', () => {
  assert.strictEqual(values.normUrl('https://en.wikipedia.org/wiki/Mercury_(planet)'), 'https://en.wikipedia.org/wiki/Mercury_(planet)');
  assert.deepStrictEqual(values.urlsIn('call it (https://httpbin.org/get).'), ['https://httpbin.org/get']);
});
