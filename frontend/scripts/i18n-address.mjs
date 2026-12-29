// One form of address in each language, for scripts/check-i18n.mjs: the app speaks politely to the user (Sie, vous,
// usted, Lei, siz, \u0634\u0645\u0627, \u60A8). Only words that cannot mean anything else are looked for, so that a correct text is never
// reported; short button texts without such a word (Aggiungi, Kaydet) are fine. Japanese and any new language have no
// rule yet: docs/adding-a-language.md says which form to use.

const word = (list) => new RegExp(`(?<![\\p{L}\\p{M}\\u200C])(?:${list})(?![\\p{L}\\p{M}\\u200C])`, 'iu');

const FAMILIAR = {
  de: word('du|dich|dir|dein|deine[mnrs]?'),
  fr: word('tu|toi|tes'), // not "ton" and "te": "un ton formel"
  es: word('t\u00FA|tus?|ti|contigo|tuy[oa]s?|puedes|quieres|tienes|debes'),
  it: word('tu|ti|te|tuo|tua|tuoi|tue|puoi|vuoi|hai|devi|voi|vostr[oaie]'), // not "sei", which is also "six"
  pt: word('tu|te|ti|contigo|teu|tua|teus|tuas|podes|queres|tens|deves'), // the app says "voc\u00EA" (no pronoun)
  ru: word('\u0442\u044B|\u0442\u0435\u0431\u044F|\u0442\u0435\u0431\u0435|\u0442\u043E\u0431\u043E\u0439|\u0442\u0432\u043E[\u0439\u044F\u0435\u0438\u044E]|\u0442\u0432\u043E(?:\u0435\u0433\u043E|\u0435\u0439|\u0438\u0445|\u0438\u043C|\u0435\u043C)'), // ty, tebya, tvoy ...: the app says "vy"
  uk: word('\u0442\u0438|\u0442\u0435\u0431\u0435|\u0442\u043E\u0431\u0456|\u0442\u043E\u0431\u043E\u044E|\u0442\u0432\u0456\u0439|\u0442\u0432\u043E(?:\u044F|\u0454|\u0457|\u0433\u043E|\u0454\u0457|\u0457\u043C|\u0457\u0445|\u0454\u043C\u0443|\u044E)'), // ty, tebe, tvii ...: the app says "vy"
  hi: word('\u0924\u0942|\u0924\u0941\u092E|\u0924\u0941\u091D\u0947|\u0924\u0941\u092E\u094D\u0939\u0947\u0902|\u0924\u0947\u0930[\u093E\u0947\u0940]|\u0924\u0941\u092E\u094D\u0939\u093E\u0930[\u093E\u0947\u0940]'), // tu, tum, tujhe, tumhen, tera, tumhara: the app says "aap"
  id: word('kamu|kau|engkau|dikau|lo|lu|elu|kalian|(?:milik|data|surat|dokumen|file|akun|nama|untuk|kepada|pada|dari|dengan|bagi)mu'), // the app says "Anda"; "-mu" is the familiar "your"
  tr: word('sen|seni|sana|senin|kendin'),
  // the app speaks to one person: no plural
  ar: word('\u0644\u0643\u0645|\u0623\u0646\u062A\u0645|\u064A\u0645\u0643\u0646\u0643\u0645|\u0627\u0637\u0644\u0628\u0648\u0627|\u0627\u062E\u062A\u0627\u0631\u0648\u0627|\u0627\u0641\u062A\u062D\u0648\u0627'),
  // "to", "khodat", and a button that ends in a familiar imperative (kon, nakon, bede, nade, bepors, bespar)
  fa: new RegExp(`${word('\u062A\u0648|\u062E\u0648\u062F\u062A').source}|(?<![\\p{L}\\p{M}\\u200C])(?:\u06A9\u0646|\u0646\u06A9\u0646|\u0628\u062F\u0647|\u0646\u062F\u0647|\u0628\u067E\u0631\u0633|\u0628\u0633\u067E\u0627\u0631)$`, 'u'),
  zh: /\u4F60/,
};

// What the user says to the assistant (example questions, a sample prompt): there the familiar form is right
const SPOKEN_BY_THE_USER = /^(?:Explain (?:my newest|the) document|Give me a short overview|List every deadline|Describe this image|You are a senior )/;


/** [{ key, word }] of the texts that address the user in another form than the rest of the app. */
export function wrongAddress(code, dict) {
  const familiar = FAMILIAR[code];
  if (!familiar) return [];
  const out = [];
  for (const [key, text] of Object.entries(dict)) {
    const hit = !SPOKEN_BY_THE_USER.test(key) && familiar.exec(text);
    if (hit) out.push({ key, word: hit[0] });
  }
  return out;
}
