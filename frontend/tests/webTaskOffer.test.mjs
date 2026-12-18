// D1 (owner demo 17 Dec): a chat question that is a job on a named site is offered as a web task in one click,
// instead of the chat model's "I can't connect to external sites".
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { asksForWebTask } from '../src/utils/webTask.js';

test('a job on a named site in every language is offered as a web task', () => {
  for (const text of [
    'Buche mir bei der Praxis Dr. Weber (http://127.0.0.1:8602) einen Termin am Dienstag um 14:30.',
    'Please book a table for two at www.trattoria-roma.de tonight.',
    'Look the price up on idealo.de for the Sony WH-1000XM5.',
    'Reserva una mesa en restaurante.es para el viernes.',
    'R\u00e9serve-moi une chambre sur hotel.fr pour samedi.',
    'Prenota un tavolo su ristorante.it per domani.',
    'kitapyurdu.com sitesinden bu kitab\u0131 sat\u0131n al.',
    '\u5728 ctrip.com \u9884\u8ba2\u660e\u5929\u7684\u9152\u5e97\u3002',
    'hotel.jp \u3067\u660e\u65e5\u306e\u90e8\u5c4b\u3092\u4e88\u7d04\u3057\u3066\u3002',
    '\u0627\u062d\u062c\u0632 \u0644\u064a \u0645\u0648\u0639\u062f\u064b\u0627 \u0639\u0644\u0649 clinic.com',
    '\u0627\u0632 \u0633\u0627\u06cc\u062a digikala.com \u06cc\u06a9 \u06af\u0648\u0634\u06cc \u0628\u062e\u0631',
    'Bitte f\u00fcll das Formular auf http://localhost:8603/anmeldung aus.',
  ]) assert.equal(asksForWebTask(text), true, text);
});

test('a question without a site, or a site without a job, stays in the chat', () => {
  for (const text of [
    'Wie buche ich am besten einen Flug?',
    'What is example.com used for?',
    'Fasse https://de.wikipedia.org/wiki/Berlin zusammen.',
    'Explain the order of operations in maths.',
    '',
  ]) assert.equal(asksForWebTask(text), false, text);
});

test('the chat shows the offer with one button; it starts the web task with the model of the chat', () => {
  const app = fs.readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /if \(webTaskBridge\(\) && !offline && asksForWebTask\(text\)\) \{/);
  assert.match(app, /webTaskOffer: text/);
  assert.match(app, /onRunAsTask: busy \|\| offline \? null : \(text\) => handleWebTask\(text, \{ model: currentModel \}\)/);
  const chat = fs.readFileSync(new URL('../src/components/ChatArea.jsx', import.meta.url), 'utf8');
  assert.match(chat, /webTaskActions\.onRunAsTask\(msg\.webTaskOffer\)\}>\{t\('Run as a web task'\)\}/);
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja']) {
    const d = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${lang}.json`, import.meta.url), 'utf8'));
    assert.ok(d['Run as a web task'] && d['This is a job for a web task: StarkLLM opens the page itself, does the steps you can watch, and asks you before anything is sent.'], lang);
  }
  assert.equal(JSON.parse(fs.readFileSync(new URL('../src/i18n/de.json', import.meta.url), 'utf8'))['Run as a web task'], 'Als Web-Aufgabe ausf\u00fchren');
});
