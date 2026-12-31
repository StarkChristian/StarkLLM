import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { detectLanguage, textLanguage, speechLanguage, pickVoice, localVoice, pageVoice, listVoices, speechParts, spokenText, systemVoicePlace, UNKNOWN } from '../src/utils/speech.js';
import { partsOf, playParts, sameAnswer } from '../src/utils/playParts.js';

const VOICES = [
  { id: 'en_US-mike-medium', language: 'en' },
  { id: 'de_DE-thorsten-medium', language: 'de' },
  { id: 'fr_FR-siwis-medium', language: 'fr' },
];

test('the language of a text is found by its words and letters', () => {
  assert.equal(detectLanguage('Wie viel muss ich ans Finanzamt nachzahlen und bis wann?'), 'de');
  assert.equal(detectLanguage('Ihre Rechnung über 98,50 EUR ist fällig.'), 'de');
  assert.equal(detectLanguage('When is my appointment and what do I have to bring with me?'), 'en');
  assert.equal(detectLanguage('Quand dois-je payer la facture et combien ?'), 'fr');
  assert.equal(detectLanguage('¿Cuándo tengo que pagar la factura y cuánto es?'), 'es');
  assert.equal(detectLanguage('Quando devo pagare la fattura e quanto è?'), 'it');
  assert.equal(detectLanguage('Fatura için son ödeme tarihi ne zaman ve ne kadar?'), 'tr');
});

test('a text that is not clearly in one language has none', () => {
  assert.equal(detectLanguage(''), null);
  assert.equal(detectLanguage('   '), null);
  assert.equal(detectLanguage('12345'), null);
  assert.equal(detectLanguage('IBAN DE41 6005 0000 0001 2345 67'), null);
  assert.equal(detectLanguage('ok'), null);
});

test('the voice is the installed one of the text language, else none (null)', () => {
  assert.equal(pickVoice(VOICES, 'Bitte überweisen Sie den Betrag bis zum Fünfzehnten.'), 'de_DE-thorsten-medium');
  assert.equal(pickVoice(VOICES, 'Please pay the amount by the fifteenth of December.'), 'en_US-mike-medium');
  assert.equal(pickVoice(VOICES, 'Veuillez régler le montant avant le quinze décembre, merci.'), 'fr_FR-siwis-medium');
  assert.equal(pickVoice(VOICES, 'Lütfen tutarı on beş aralığa kadar ödeyiniz ve bilgi veriniz.'), null); // no Turkish voice installed
  assert.equal(pickVoice(VOICES, '12345', 'de'), 'de_DE-thorsten-medium'); // unclear: the interface language
  assert.equal(pickVoice([], 'Hallo, wie geht es Ihnen?'), null);
  assert.equal(pickVoice(undefined, 'Hallo'), null);
});

test('the browser speech language is a full tag', () => {
  assert.equal(speechLanguage('Wie geht es Ihnen heute und was machen Sie?'), 'de-DE');
  assert.equal(speechLanguage('Quand dois-je payer la facture ?'), 'fr-FR');
  assert.equal(speechLanguage('12345', 'tr'), 'tr-TR');
  assert.equal(speechLanguage('12345'), 'en-US');
});

test('offline, the podcast is read by a voice of this PC only, never by one that works over the internet', () => {
  const online = { name: 'Google Deutsch', lang: 'de-DE', localService: false, default: true };
  const local = { name: 'Stefan', lang: 'de-DE', localService: true };
  const english = { name: 'Zira', lang: 'en_US', localService: true, default: true };
  assert.equal(localVoice([online, english, local], 'de-DE'), local);
  assert.equal(localVoice([online, english], 'en-GB'), english, 'the language counts, not the region');
  assert.equal(localVoice([online, local, english], 'fr-FR'), null, 'no French voice here: not read by another one');
  assert.equal(localVoice([online], 'de-DE'), null, 'better silent than online');
  assert.equal(localVoice([{ name: 'unknown', lang: 'de-DE' }], 'de-DE'), null, 'a voice that does not say where it works is not used');
  assert.equal(localVoice(undefined, 'de-DE'), null);
  // the privacy switch decides: Offline and Confidential use only this PC's voices, Connected also the browser's of that language
  assert.equal(pageVoice([online, local], 'de-DE', true), local);
  assert.equal(pageVoice([online], 'de-DE', true), null);
  assert.equal(pageVoice([online], 'de-DE', false), online);
  assert.equal(pageVoice([online, local], 'de-DE', false), local);
  assert.equal(pageVoice([online, english], 'fa-IR', false), null, 'never a voice of another language');
});

test('a browser that lists its voices a moment later is waited for, but not for ever', async () => {
  const listeners = new Set();
  let voices = [];
  const synth = { getVoices: () => voices, addEventListener: (n, f) => listeners.add(f), removeEventListener: (n, f) => listeners.delete(f) };
  const later = listVoices(synth, 1000);
  voices = [{ lang: 'de-DE' }];
  listeners.forEach((f) => f());
  assert.equal((await later).length, 1);
  assert.equal(listeners.size, 0);
  voices = [];
  assert.deepEqual(await listVoices(synth, 10), []);
  assert.deepEqual(await listVoices(undefined), []);
});

test('Studio gets the switch from App and asks for the voice at every turn', () => {
  const studio = fs.readFileSync(new URL('../src/components/StudioModal.jsx', import.meta.url), 'utf8');
  assert.match(studio, /pageVoice\(voices, utterance\.lang, offlineRef\.current\)/);
  assert.match(studio, /if \(voice === null\) \{\s*setIsPlaying\(false\);/);
  assert.doesNotMatch(studio, /setIsPlaying\(true\);\s*speakTurn\(/, 'playing always goes through playFrom, which lists the voices first');
  const app = fs.readFileSync(new URL('../src/App.jsx', import.meta.url), 'utf8');
  const at = app.indexOf('<StudioModal');
  assert.match(app.slice(at, app.indexOf('/>', at)), /offline=\{offline\}/);
  const msg = 'There is no voice on this computer that can read this aloud. Voices that work over the internet are not used.';
  for (const code of ['zh', 'es', 'ar', 'fr', 'de', 'ja', 'tr', 'fa', 'it']) {
    const dict = JSON.parse(fs.readFileSync(new URL(`../src/i18n/${code}.json`, import.meta.url), 'utf8'));
    assert.ok(dict[msg] && dict[msg] !== msg, code);
  }
});

// the everyday paragraph of each language the voices are measured with (backend/tools/voice_samples)
const sample = (code) => fs.readFileSync(new URL(`../../backend/tools/voice_samples/${code}.txt`, import.meta.url), 'utf8');
const APP = ['en', 'zh', 'es', 'ar', 'fr', 'tr', 'de', 'ja', 'fa', 'it'];

test('all ten languages of the app are recognised, as a paragraph and sentence by sentence', () => {
  for (const code of APP) {
    assert.equal(detectLanguage(sample(code)), code);
    for (const ui of APP) assert.equal(textLanguage(sample(code), ui), code, `${code} in ${ui}`);
    for (const sentence of sample(code).split(/(?<=[.\u3002])\s*/).filter((s) => s.length > 25)) {
      assert.equal(textLanguage(sentence, code), code, sentence);
    }
  }
});

test('Persian and Arabic are told apart sentence by sentence, whatever the interface language', () => {
  for (const code of ['fa', 'ar']) {
    for (const sentence of sample(code).split(/(?<=\.)\s+/).filter((s) => s.length > 25)) {
      assert.equal(textLanguage(sentence, 'de'), code, sentence);
    }
  }
  // Persian typed with the Arabic kaf and yeh
  const typed = sample('fa').replace(/\u06a9/g, '\u0643').replace(/\u06cc/g, '\u064a');
  assert.equal(detectLanguage(typed), 'fa');
  // one word both languages have: the interface language decides, else nobody reads it
  const peace = '\u0633\u0644\u0627\u0645\u062a';
  assert.equal(textLanguage(peace, 'fa'), 'fa');
  assert.equal(textLanguage(peace, 'ar'), 'ar');
  assert.equal(textLanguage(peace, 'de'), UNKNOWN);
});

test('names of files and programs in an answer do not change its language', () => {
  assert.equal(textLanguage(`${sample('fa')} StarkLLM, Microsoft Word, rechnung.pdf`, 'en'), 'fa');
  assert.equal(textLanguage(`${sample('zh')} StarkLLM, Microsoft Word, invoice.pdf`, 'en'), 'zh');
  assert.equal(textLanguage('Das Wort \u0633\u0644\u0627\u0645 ist ein Gruß und steht in dem Brief.', 'fa'), 'de');
  assert.equal(textLanguage('\u8acb\u6c42\u66f8', 'ja'), 'ja');
  assert.equal(textLanguage('\u8acb\u6c42\u66f8', 'de'), 'zh');
});

test('on a Mac the natural voice is taken before the ones that sound like a machine', () => {
  const mac = ['Eddy (French (France))', 'Thomas'].map((name) => ({ name, lang: 'fr-FR', localService: true }));
  assert.equal(localVoice(mac, 'fr').name, 'Thomas');
  assert.equal(localVoice(mac.slice(0, 1), 'fr').name, mac[0].name);
});

test('a German list of terms is still read in German', () => {
  assert.equal(textLanguage('Kundennummer, Zählernummer, Verbrauchszeitraum, Fälligkeitsdatum, Gesamtbetrag, Abschlagszahlung, Stromlieferung, Grundpreis, Netzentgelt', 'de'), 'de');
});

test('a language without a voice is not read by the voice of another one', () => {
  const russian = '\u0421\u0435\u0433\u043e\u0434\u043d\u044f \u0445\u043e\u0440\u043e\u0448\u0430\u044f \u043f\u043e\u0433\u043e\u0434\u0430.';
  const texts = [russian, sample('fa'), sample('ar'), sample('zh'), sample('ja'), sample('tr'), sample('it'), sample('es'),
    'Você não precisa pagar a fatura até o fim do mês, muito obrigado.',
    'Je moet de rekening niet voor het einde van de week betalen.',
    'Proszę nie zapomnieć o zapłaceniu rachunku za prąd przed końcem tygodnia.',
    'Hyvää huomenta, tänään paistaa aurinko ja haluaisin mennä torille ostamaan kalaa. Muistathan maksaa sähkölaskun ennen viikonloppua, sillä vakuutusyhtiön kirje odottaa keittiön pöydällä.'];
  for (const text of texts) {
    for (const ui of ['en', 'de', 'fr']) assert.equal(pickVoice(VOICES, text, ui), null, `${ui}: ${text}`);
  }
});

test('what is spoken has no marks of the formatting', () => {
  assert.equal(spokenText('## Title\n\n- **Pay** the [bill](https://x.y) by *Friday*\n```js\nx()\n```'), 'Title.\n\nPay the bill by Friday.');
  assert.equal(spokenText('| a | b |\n|---|---|\n| 1 | 2 |').includes('---'), false);
  assert.equal(spokenText('2 * 3 = 6 and file_name_x'), '2 * 3 = 6 and file_name_x');
});

test('the button is there for every answer, also right-to-left, and a missing voice leads to the offer', () => {
  const read = (p) => fs.readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
  const chat = read('components/ChatArea.jsx');
  assert.doesNotMatch(chat, /!isRTL\(/);
  assert.match(chat, /<VoiceOffer offer=\{voiceOffer\}/);
  const hook = read('hooks/useReadAloud.js');
  assert.match(hook, /if \(!voice \|\| by === 'system'\)/);
  assert.ok(hook.indexOf('setVoiceOffer({ index') < hook.indexOf('await speakParts('), 'nothing is spoken before a voice of the language is found');
  assert.match(read('components/languageParts.js'), /voices: VoicePackages/);
});

test('the note about the voice of the computer fits the system: Windows has no Persian voice, the Mac has one', () => {
  const [windows, mac, linux] = [{ platform: 'Win32' }, { platform: 'MacIntel' }, { platform: 'Linux x86_64' }];
  assert.equal(systemVoicePlace('fa', windows), 'windows-none');
  assert.equal(systemVoicePlace('fa', mac), 'mac');
  assert.equal(systemVoicePlace('ja', windows), 'windows');
  assert.equal(systemVoicePlace('ja', { userAgentData: { platform: 'macOS' } }), 'mac');
  assert.equal(systemVoicePlace('fa', linux), '');
});

test('a long answer is cut where a sentence ends, the first part is short and nothing is lost', () => {
  const text = `${'Das ist ein Satz mit genug Worten, z. B. f\u00fcr Dr. Meier am 3. Mai. '.repeat(20)}Ende!`;
  const parts = speechParts(text);
  assert.ok(parts.length > 3 && parts[0].length < 160 && parts.every((p) => p.length < 480));
  assert.equal(parts.join(' '), text);
  assert.ok(parts.slice(0, -1).every((p) => p.endsWith('Mai.')), 'not after "z. B.", "Dr." or "3."');
  assert.equal(speechParts('\u4eca\u5929\u5929\u6c14\u5f88\u597d\u3002'.repeat(30)).length, 2);
  assert.deepEqual(speechParts('***\n \n'), []);
  assert.deepEqual(speechParts('Ja'), ['Ja']);
});

const list = (...parts) => async (n) => parts[n];

test('the next part is made while one is heard, and a stop ends both at once', async () => {
  const made = [], heard = [];
  const make = async (p) => { made.push(p); return p; };
  const stop = new AbortController();
  assert.equal(await playParts(list('a', 'b', 'c'), make, async (p) => { await new Promise((r) => setTimeout(r, 2)); heard.push([p, made.length]); }, stop.signal), true);
  assert.deepEqual(heard, [['a', 2], ['b', 3], ['c', 3]]);
  made.length = 0;
  const ended = playParts(list('a', 'b', 'c'), make, (p, signal) => new Promise((done) => signal.addEventListener('abort', done)), stop.signal);
  await new Promise((r) => setTimeout(r, 5));
  stop.abort();
  assert.equal(await ended, false);
  assert.deepEqual(made, ['a', 'b']);
});

test('an error is told, but not after a stop', async () => {
  const fail = async () => { throw new Error('500'); };
  await assert.rejects(playParts(list('a'), fail, async () => {}, new AbortController().signal), /500/);
  const stop = new AbortController();
  stop.abort();
  assert.equal(await playParts(list('a'), fail, async () => {}, stop.signal), false);
});

test('an answer that is still being written is read along to its end', async () => {
  const sentence = (n) => `Dies ist der Satz Nummer ${n} der Antwort, die gerade geschrieben wird. `;
  let content = 'Dies', writing = true, n = 1;
  const timer = setInterval(() => { if (n <= 12) content = [...Array(n++).keys()].map(sentence).join(''); else writing = false; }, 4);
  const heard = [];
  const signal = new AbortController().signal;
  assert.equal(await playParts(partsOf(() => ({ content, writing }), signal, 1), async (p) => p, async (p) => { heard.push(p); }, signal), true);
  clearInterval(timer);
  assert.equal(heard.join(' '), content.trim());
  assert.ok(heard.length > 2);
});

test('a reading belongs to its answer, also while that grows', () => {
  assert.equal(sameAnswer('Guten Tag, hier ist', 'Guten'), true);
  assert.equal(sameAnswer('Another answer', 'Guten Tag'), false);
  assert.equal(sameAnswer(undefined, 'Guten Tag'), false);
});

test('reading aloud ends with another chat, a new version of the answer or a second click', () => {
  const hook = fs.readFileSync(new URL('../src/hooks/useReadAloud.js', import.meta.url), 'utf8');
  assert.match(hook, /useEffect\(\(\) => \{ stop\(\);.*\}, \[chatId\]\)/);
  assert.match(hook, /!sameAnswer\(messages/);
  assert.doesNotMatch(hook, /active\.current !== index/, 'a click is told by its own object: two clicks have the same index');
});

test('Russian is known by its letters; other Cyrillic languages are not read with the Russian voice', () => {
  // "Your letter has been read. The deadline is 14 December."
  assert.equal(detectLanguage('\u0412\u0430\u0448\u0435 \u043f\u0438\u0441\u044c\u043c\u043e \u043f\u0440\u043e\u0447\u0438\u0442\u0430\u043d\u043e. \u0421\u0440\u043e\u043a \u2014 14 \u0434\u0435\u043a\u0430\u0431\u0440\u044f.'), 'ru');
  assert.equal(detectLanguage('\u0414\u0430'), 'ru');
  // Ukrainian ("This is your letter, it is read"): the letters \u0456 and \u0454
  assert.equal(detectLanguage('\u0426\u0435 \u0432\u0430\u0448 \u043b\u0438\u0441\u0442, \u0439\u043e\u0433\u043e \u043f\u0440\u043e\u0447\u0438\u0442\u0430\u043d\u043e \u0456 \u0437\u0431\u0435\u0440\u0435\u0436\u0435\u043d\u043e \u0454'), UNKNOWN);
  // Bulgarian: a longer text without the Russian letters \u044b and \u044d
  assert.equal(detectLanguage('\u0422\u043e\u0432\u0430 \u0435 \u0432\u0430\u0448\u0435\u0442\u043e \u043f\u0438\u0441\u043c\u043e \u0438 \u0442\u043e \u0435 \u043f\u0440\u043e\u0447\u0435\u0442\u0435\u043d\u043e \u043e\u0442 \u043f\u0440\u043e\u0433\u0440\u0430\u043c\u0430\u0442\u0430 \u0434\u043d\u0435\u0441'), UNKNOWN);
  assert.equal(speechLanguage('\u041f\u0440\u0438\u0432\u0435\u0442, \u044d\u0442\u043e \u0432\u044b?'), 'ru-RU');
});

test('Hindi is known by its script and frequent words; Marathi and Nepali are not read with the Hindi voice', () => {
  // "Your letter has been read. The last date is 14 December."
  assert.equal(detectLanguage('\u0906\u092a\u0915\u093e \u092a\u0924\u094d\u0930 \u092a\u0922\u093c \u0932\u093f\u092f\u093e \u0917\u092f\u093e \u0939\u0948\u0964 \u0905\u0902\u0924\u093f\u092e \u0924\u093e\u0930\u0940\u0916\u093c 14 \u0926\u093f\u0938\u0902\u092c\u0930 \u0939\u0948\u0964'), 'hi');
  assert.equal(detectLanguage('\u0928\u092e\u0938\u094d\u0924\u0947'), 'hi'); // a short text counts as Hindi
  // Marathi ("This is your letter and it has not been read"): aahe, aani, naahi
  assert.equal(detectLanguage('\u0939\u0947 \u0924\u0941\u092e\u091a\u0947 \u092a\u0924\u094d\u0930 \u0906\u0939\u0947 \u0906\u0923\u093f \u0924\u0947 \u0935\u093e\u091a\u0932\u0947 \u0928\u093e\u0939\u0940'), UNKNOWN);
  // Marathi by its letter lla ("school")
  assert.equal(detectLanguage('\u0936\u093e\u0933\u093e'), UNKNOWN);
  // Nepali ("This is your letter and it is read"): ho, ra, chha
  assert.equal(detectLanguage('\u092f\u094b \u0924\u092a\u093e\u0908\u0902\u0915\u094b \u092a\u0924\u094d\u0930 \u0939\u094b \u0930 \u092f\u094b \u092a\u0922\u093f\u090f\u0915\u094b \u091b'), UNKNOWN);
  assert.equal(speechLanguage('\u0928\u092e\u0938\u094d\u0924\u0947, \u0906\u092a \u0915\u0948\u0938\u0947 \u0939\u0948\u0902?'), 'hi-IN');
});

test('Indonesian is known by its frequent words and is read with the Indonesian voice', () => {
  assert.equal(detectLanguage('Surat Anda sudah dibaca. Tagihan listrik harus dibayar paling lambat tanggal 20 Desember.'), 'id');
  assert.equal(detectLanguage('Bagaimana cara mencadangkan data saya dengan aman?'), 'id');
  assert.equal(speechLanguage('Terima kasih, dokumen ini sudah disimpan dan tidak akan dikirim.'), 'id-ID');
  // the other languages read as before
  assert.equal(detectLanguage('Der Brief ist gelesen und die Rechnung ist noch nicht bezahlt.'), 'de');
  assert.equal(detectLanguage('La lettera \u00e8 stata letta e la fattura non \u00e8 ancora pagata.'), 'it');
  assert.equal(detectLanguage('Mektubunuz okundu ve fatura i\u00e7in son \u00f6deme tarihi bu ay.'), 'tr');
});
