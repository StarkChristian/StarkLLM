// A letter inside an answer of the chat ("Write me a letter to my landlord"): from its salutation to its closing and
// the name under it, without the question, the notes of the app and the sentences the model wrote before and after it.
// Found by rule, in the languages of the app, and only when both the salutation and the closing are there; an
// answer with no letter, or with more than one, gives null and keeps the ordinary export (chatExportActions.js).
// The words outside Latin letters are in escapes (docs/RULES.md, R2).

const SALUTATIONS = {
  en: /^(?:dear|to whom it may concern)\b/i,
  de: /^(?:sehr geehrte[rsn]?|liebe[rsn]?|guten (?:tag|morgen|abend)|hallo)\b/i,
  es: /^(?:estimad[oa]s?|querid[oa]s?|apreciad[oa]s?|muy se\u00f1or|hola|buenos d\u00edas|buenas tardes)\b/i,
  fr: /^(?:madame|monsieur|mesdames|ch\u00e8re?s?|bonjour)\b/i,
  it: /^(?:gentil[ei]|egregi[oi]|spettabile|car[oai]|buongiorno|salve)\b/i,
  pt: /^(?:(?:prezad[oa]s?|exm[oa]s?|excelent\u00edssim[oa]s?|car[oa]s?\s+(?:senhor|senhora|sr|sra|cliente)|bom dia|boa tarde)\b|ol\u00e1(?![a-z]))/i,
  ru: /^(?:\u0443\u0432\u0430\u0436\u0430\u0435\u043c[\u0430-\u044f\u0451]+|\u0437\u0434\u0440\u0430\u0432\u0441\u0442\u0432\u0443\u0439\u0442\u0435|\u0434\u043e\u0431\u0440\u044b\u0439 \u0434\u0435\u043d\u044c|\u0434\u043e\u0440\u043e\u0433(?:\u043e\u0439|\u0430\u044f|\u0438\u0435))(?![\u0430-\u044f\u0451])/i,
  hi: /^(?:\u0906\u0926\u0930\u0923\u0940\u092f|\u092e\u093e\u0928\u0928\u0940\u092f|\u092a\u094d\u0930\u093f\u092f|\u0938\u0947\u0935\u093e \u092e\u0947\u0902|\u092e\u0939\u094b\u0926\u092f|\u092e\u0939\u094b\u0926\u092f\u093e|\u0936\u094d\u0930\u0940\u092e\u093e\u0928|\u0936\u094d\u0930\u0940\u092e\u0924\u0940|\u0928\u092e\u0938\u094d\u0924\u0947|\u0928\u092e\u0938\u094d\u0915\u093e\u0930)(?![\u0900-\u0963\u0971-\u097f])/,
  tr: /^(?:say\u0131n|sevgili|de\u011ferli|merhaba|[\u0130i]lgili makama)/i,
  zh: /^(?:\u5c0a\u656c\u7684|\u4eb2\u7231\u7684|\u60a8\u597d|\u4f60\u597d|\u656c\u542f\u8005)/,
  ja: /^(?:\u62dd\u5553|\u524d\u7565|[^\s\u3001\u3002]{1,30}(?:\u69d8|\u5fa1\u4e2d|\u6bbf))[\u3001,:\uff1a]?$/,
  ar: /^(?:\u0627\u0644\u0633\u064a\u062f|\u0627\u0644\u0633\u064a\u062f\u0629|\u0627\u0644\u0633\u0627\u062f\u0629|\u062d\u0636\u0631\u0629|\u0639\u0632\u064a\u0632\u064a|\u0639\u0632\u064a\u0632\u062a\u064a|\u0627\u0644\u0623\u0633\u062a\u0627\u0630|\u0627\u0644\u0627\u0633\u062a\u0627\u0630|\u062a\u062d\u064a\u0629 \u0637\u064a\u0628\u0629|\u0625\u0644\u0649 \u0645\u0646 \u064a\u0647\u0645\u0647|\u0627\u0644\u0649 \u0645\u0646 \u064a\u0647\u0645\u0647|\u0627\u0644\u0633\u0644\u0627\u0645 \u0639\u0644\u064a\u0643\u0645)/,
  fa: /^(?:\u062c\u0646\u0627\u0628|\u0633\u0631\u06a9\u0627\u0631|\u0622\u0642\u0627\u06cc|\u062e\u0627\u0646\u0645|\u0645\u062d\u062a\u0631\u0645|\u0628\u0627 \u0633\u0644\u0627\u0645|\u0633\u0644\u0627\u0645|\u062f\u0648\u0633\u062a \u0639\u0632\u06cc\u0632|\u0639\u0632\u06cc\u0632|\u0627\u062d\u062a\u0631\u0627\u0645\u0627\u064b|\u0627\u062d\u062a\u0631\u0627\u0645\u0627)/,
};

const CLOSINGS = {
  en: /^(?:yours\s+(?:faithfully|sincerely|truly)|sincerely|(?:with\s+)?(?:kind|best|warm|warmest)\s+(?:regards|wishes)|regards|respectfully|cordially|many\s+thanks)\b/i,
  de: /^(?:mit\s+(?:freundlichen|besten|herzlichen)\s+gr|freundliche\s+gr|herzliche\s+gr|viele\s+gr|beste\s+gr|liebe\s+gr|hochachtungsvoll)/i,
  es: /^(?:atentamente|muy\s+atentamente|un\s+(?:cordial\s+)?saludo|saludos|cordialmente|cordiales\s+saludos|reciba\s+un\s+cordial|afectuosamente)\b/i,
  fr: /^(?:cordialement|bien\s+cordialement|je\s+vous\s+prie|veuillez\s+agr|salutations|sinc\u00e8res\s+salutations|amicalement|bien\s+\u00e0\s+vous|respectueusement)/i,
  it: /^(?:distinti\s+saluti|cordiali\s+saluti|cordialmente|in\s+fede|con\s+osservanza|un\s+caro\s+saluto|saluti|cordialit\u00e0)\b/i,
  pt: /^(?:atenciosamente|cordialmente|respeitosamente|(?:com\s+os\s+)?(?:melhores\s+)?cumprimentos|sauda\u00e7\u00f5es|um\s+abra\u00e7o|abra\u00e7os|obrigad[oa]\s+desde\s+j\u00e1)/i,
  ru: /^(?:\u0441\s+\u0443\u0432\u0430\u0436\u0435\u043d\u0438\u0435\u043c|\u0441\s+\u043d\u0430\u0438\u043b\u0443\u0447\u0448\u0438\u043c\u0438\s+\u043f\u043e\u0436\u0435\u043b\u0430\u043d\u0438\u044f\u043c\u0438|\u0432\u0441\u0435\u0433\u043e\s+(?:\u0434\u043e\u0431\u0440\u043e\u0433\u043e|\u043d\u0430\u0438\u043b\u0443\u0447\u0448\u0435\u0433\u043e)|\u0438\u0441\u043a\u0440\u0435\u043d\u043d\u0435\s+\u0432\u0430\u0448|\u0441\s+\u0431\u043b\u0430\u0433\u043e\u0434\u0430\u0440\u043d\u043e\u0441\u0442\u044c\u044e|\u0437\u0430\u0440\u0430\u043d\u0435\u0435\s+(?:\u0441\u043f\u0430\u0441\u0438\u0431\u043e|\u0431\u043b\u0430\u0433\u043e\u0434\u0430\u0440))/i,
  hi: /^(?:\u092d\u0935\u0926\u0940\u092f|\u092d\u0935\u0926\u0940\u092f\u093e|\u0906\u092a\u0915\u093e\s+(?:\u0935\u093f\u0936\u094d\u0935\u093e\u0938\u0940|\u0906\u092d\u093e\u0930\u0940|\u0936\u0941\u092d\u091a\u093f\u0902\u0924\u0915)|\u0906\u092a\u0915\u0940\s+(?:\u0935\u093f\u0936\u094d\u0935\u093e\u0938\u0940|\u0906\u092d\u093e\u0930\u0940|\u0936\u0941\u092d\u091a\u093f\u0902\u0924\u0915)|\u0938\u0927\u0928\u094d\u092f\u0935\u093e\u0926|\u0927\u0928\u094d\u092f\u0935\u093e\u0926\s+\u0938\u0939\u093f\u0924|\u0936\u0941\u092d\u0915\u093e\u092e\u0928\u093e\u0913\u0902\s+\u0938\u0939\u093f\u0924|(?:\u0938\u093e\u0926\u0930|\u0927\u0928\u094d\u092f\u0935\u093e\u0926)[,!\u0964]?$)/,
  tr: /^(?:sayg\u0131lar\u0131m(?:la|\u0131zla)|sayg\u0131lar|sevgilerimle|selamlar|iyi\s+g\u00fcnler|te\u015fekk\u00fcrler)/i,
  zh: /^(?:\u6b64\u81f4|\u656c\u793c|\u987a\u795d|\u795d\u597d|\u8c28\u4e0a|\u81f4\u793c|\u656c\u4e0a|\u8bda\u631a|\u795d\u60a8)/,
  ja: /^(?:\u656c\u5177|\u8349\u3005|\u304b\u3057\u3053|\u9813\u9996|\u656c\u767d|\u3088\u308d\u3057\u304f\u304a\u9858\u3044(?:\u3044\u305f\u3057)?\u307e\u3059|\u4f55\u5352\u3088\u308d\u3057\u304f)/,
  ar: /^(?:\u062a\u0641\u0636\u0644\u0648\u0627 \u0628\u0642\u0628\u0648\u0644|\u0648\u062a\u0641\u0636\u0644\u0648\u0627 \u0628\u0642\u0628\u0648\u0644|\u0648\u062a\u0642\u0628\u0644\u0648\u0627|\u0645\u0639 \u062e\u0627\u0644\u0635|\u0645\u0639 \u0623\u0637\u064a\u0628|\u0645\u0639 \u0627\u0637\u064a\u0628|\u0645\u0639 \u0648\u0627\u0641\u0631|\u0645\u0639 \u0627\u0644\u062a\u062d\u064a\u0629|\u0645\u0639 \u0627\u0644\u0634\u0643\u0631|\u0645\u0639 \u0627\u0644\u0627\u062d\u062a\u0631\u0627\u0645|\u0645\u0639 \u0627\u0644\u062a\u0642\u062f\u064a\u0631|\u0623\u0637\u064a\u0628 \u0627\u0644\u062a\u062d\u064a\u0627\u062a|\u0627\u0637\u064a\u0628 \u0627\u0644\u062a\u062d\u064a\u0627\u062a|\u062a\u062d\u064a\u0627\u062a\u064a|\u0628\u0643\u0644 \u0627\u062d\u062a\u0631\u0627\u0645|\u0648\u062a\u0641\u0636\u0644\u0648\u0627)/,
  fa: /^(?:\u0628\u0627 \u0627\u062d\u062a\u0631\u0627\u0645|\u0628\u0627 \u062a\u0634\u06a9\u0631|\u0628\u0627 \u0633\u067e\u0627\u0633|\u0627\u0631\u0627\u062f\u062a\u0645\u0646\u062f|\u0642\u062f\u0631\u062f\u0627\u0646|\u0628\u0627 \u0622\u0631\u0632\u0648\u06cc|\u0628\u0627 \u062a\u0642\u062f\u06cc\u0645|\u0628\u0627 \u0639\u0631\u0636|\u0633\u067e\u0627\u0633\u06af\u0632\u0627\u0631|\u0628\u0627 \u0628\u0647\u062a\u0631\u06cc\u0646|\u0645\u0648\u0641\u0642 \u0628\u0627\u0634\u06cc\u062f|\u0628\u0627 \u0627\u0631\u0627\u062f\u062a)/,
};

// the subject line above the salutation, and the title it gives the file
const SUBJECT = /^(?:betreff|subject|re|asunto|objet|oggetto|assunto|\u0442\u0435\u043c\u0430|\u0935\u093f\u0937\u092f|konu|\u4e3b\u9898|\u4ef6\u540d|\u0627\u0644\u0645\u0648\u0636\u0648\u0639|\u0645\u0648\u0636\u0648\u0639)\s*[:\uff1a]\s*(.+)$/i;
const SENTENCE_END = /[.!?\u3002\uff01\uff1f\u061f\u0964]$/;

const TO_HINDI = /^\u0938\u0947\u0935\u093e \u092e\u0947\u0902/;
const clean = (line) => String(line).replace(/^\s*>\s?/, '').replace(/\*\*|__/g, '').replace(/\s+$/, '');
const languageOf = (table, line) => Object.keys(table).find((code) => table[code].test(line));
// the first line under a closing is a name ("Max Mustermann", "[Your name]"), not a sentence of the model
const isName = (line, first) => {
  const words = line.trim().split(/\s+/).length;
  return line.trim().length <= (first ? 40 : 60) && words <= (first ? 5 : 9) && !SENTENCE_END.test(line.trim()) && !/^[(\-*#]/.test(line.trim());
};

/** The letter of an answer: { text, subject, lang } or null. */
export function letterInAnswer(answer) {
  const lines = String(answer || '').replace(/\r\n/g, '\n').split('\n').filter((l) => !/^\s*```/.test(l)).map(clean);
  const letters = [];
  let start = -1;
  let greet = -1;
  let lang = '';
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line) continue;
    const salutation = line.length <= 80 && /[,:\u060c\u061b\uff1a\u3001!\uff01]$|(?:\u69d8|\u5fa1\u4e2d|\u6bbf)$|^\u62dd\u5553|^(?:to whom|[\u0130i]lgili makama)|^\u0938\u0947\u0935\u093e \u092e\u0947\u0902/i.test(line) ? languageOf(SALUTATIONS, line) : undefined;
    // a Hindi letter opens with "\u0938\u0947\u0935\u093e \u092e\u0947\u0902" (to), the addressee and the subject, and greets
    // only then ("\u092e\u0939\u094b\u0926\u092f,"): the letter starts at the first line
    if (salutation && !(start >= 0 && i - start <= 15 && TO_HINDI.test(lines[start].trim()))) { start = i; greet = i; lang = salutation; continue; }
    if (salutation) { greet = i; continue; }
    const closing = start >= 0 && i - start <= 120 ? languageOf(CLOSINGS, line) : undefined;
    if (!closing) continue;
    let end = i;
    let j = i + 1;
    while (j < lines.length && !lines[j].trim() && j - i <= 4) j++;
    for (let k = 0; j < lines.length && lines[j].trim() && k < 3 && isName(lines[j], k === 0); j++, k++) end = j;
    let from = start;
    for (let b = start - 1, blanks = 0; b >= 0 && blanks < 2; b--) { // the subject line above the salutation
      if (!lines[b].trim()) { blanks++; continue; }
      if (!SUBJECT.test(lines[b].trim())) break;
      from = b;
      blanks = 0;
    }
    const text = lines.slice(from, end + 1).join('\n').replace(/\n{3,}/g, '\n\n').trim();
    const subject = (lines.slice(from, greet).map((l) => SUBJECT.exec(l.trim())).find(Boolean) || [])[1] || '';
    letters.push({ text, subject: subject.trim(), lang: lang || 'en' });
    start = -1;
    i = end;
  }
  return letters.length === 1 ? letters[0] : null;
}
