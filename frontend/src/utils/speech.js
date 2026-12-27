// Speech: which language a text is in (to pick a voice and the browser's speech language), and which installed voice
// speaks it. Plain word lists and letters, no library. A text is never read by the voice of another language: that
// would only spell out letters. A short text that shows no language (a number, a name) counts as the interface language.
// To teach it another language add an entry to WORDS (and LETTERS); the voices come from the backend (/voice/voices).

const WORDS = {
  de: 'ich du er sie es wir ihr mein dein sein unser der die das den dem des ein eine einen einem einer eines ist sind war waren wird werden wurde wurden haben hat hatte kann können muss müssen soll sollen und nicht oder aber auch wenn dann dass weil mit von zu auf bei nach seit für hier dort bitte danke dank vielen ja nein doch hallo heute immer jetzt schon sehr guten morgen tag abend wie was wer wo warum',
  en: 'the of to and a in is it you that he was for on are as with his they i at be this have from or one had by word but not what all were we when your can said there use an each which she do how their if would about who get go me my them youre theyre please thanks hello good morning',
  fr: 'je tu il elle nous vous ils le la les un une des du de et ou mais ne pas est sont était ont que qui quoi quand comment pourquoi où dans sur avec pour par au aux ce cette ces mon ma mes votre vos bonjour bonsoir merci oui non très veuillez avant après montant',
  es: 'yo tú él ella usted nosotros el la los las un una unos unas y o pero no es son fue han que qué quién cuándo cómo por dónde cuánto en con para del al este esta mi mis su sus hola buenos buenas días gracias sí muy',
  it: 'io tu lui lei noi voi loro il lo la gli le un uno una dei delle della di da e ma non è sono era hanno che chi cosa quando come perché dove quanto nel nella con per tra questo questa mio mia ciao buongiorno buonasera grazie sì molto',
  tr: 've bir bu şu için ile ama veya de da ki mi mı mu mü ne nasıl neden nerede kaç hangi kim ben sen biz siz onlar benim senin bizim sizin çok daha gibi kadar merhaba teşekkürler evet hayır',
  pt: 'não você vocês uma são também isso seu sua pelo pela muito com ao os em obrigado então fazer até quando',
  id: 'yang dan tidak dengan untuk ini itu saya anda kami kita adalah akan sudah belum bisa dapat karena juga atau dari pada dalam oleh kepada telah harus terima kasih silakan mohon bagaimana apakah mengapa kapan tanggal surat pembayaran tagihan sebelum paling lambat jika atas tersebut bapak ibu',
  // not languages of the app: only so that such a text is not taken for Spanish, German or Turkish
  nl: 'het een niet van ik jij zijn wordt met voor ook maar deze dat naar bij heeft hebben kunt u uw moet',
  pl: 'nie jest się to na że jak ale czy dla przez proszę oraz tylko już być które może',
};
// letters that point to a language (each hit counts double)
const LETTERS = {
  de: /[äöüß]/g,
  fr: /[éèêàâçùûîôœ]/g,
  es: /[ñ¿¡áéíóú]/g,
  it: /[àèìòù]/g,
  tr: /[çğışöü]/g,
  pt: /[ãõ]/g,
  pl: /[ąęłńśźż]/g,
};
// a word only one of the languages uses says twice as much as one they share ("la", "de", "que")
const SHARED = new Map();
for (const list of Object.values(WORDS)) for (const w of new Set(list.split(' '))) SHARED.set(w, (SHARED.get(w) || 0) + 1);
const SETS = Object.fromEntries(Object.entries(WORDS).map(([code, list]) => [code, new Set(list.split(' '))]));

// A text in another script is named by its letters. Persian and Arabic share most of theirs: peh, tcheh, zheh, gaf and
// the Persian kaf and yeh are Persian only; teh marbuta, the Arabic kaf and yeh, alef maksura and the article are Arabic.
export const UNKNOWN = 'und';      // a language StarkLLM has no name for here: it is not read aloud
const ARABIC_LETTER = /[\u0620-\u064a\u066e-\u06d3]/g;
const PERSIAN = /[\u067e\u0686\u0698\u06af]/g;
const PERSIAN_FORMS = /[\u06a9\u06cc]/g;
const PERSIAN_WORDS = /(?<!\p{L})(?:\u0627\u0633\u062a|\u0631\u0627|\u06a9\u0647|\u0627\u06cc\u0646|\u0627\u0632|\u062f\u0631|\u0628\u0631\u0627[\u06cc\u064a]|\u0645[\u06cc\u064a]|\u0634\u0645\u0627|\u0628\u0647|\u0633\u0644\u0627\u0645)(?!\p{L})/gu;
const ARABIC = /[\u0629]|(?<!\p{L})\u0627\u0644(?=\p{L}{2})/gu;
const ARABIC_FORMS = /[\u0643\u064a\u0649]/g;
const ARABIC_WORDS = /(?<!\p{L})(?:\u0641\u064a|\u0645\u0646|\u0639\u0644\u0649|\u0623\u0646|\u0625\u0644\u0649|\u0647\u0630\u0627|\u0647\u0630\u0647|\u0644\u0627|\u0645\u0627)(?!\p{L})/gu;
const URDU = /[\u0679\u0688\u0691\u06ba\u06d2\u06be]/g;
const CYRILLIC = /\p{Script=Cyrillic}/gu;
const NOT_RUSSIAN = /[\u0400\u0402-\u040f\u0450\u0452-\u045f\u0460-\u052f]/g; // Cyrillic letters Russian does not use
const RUSSIAN_ONLY = /[\u044b\u044d\u042b\u042d]/g;
const DEVANAGARI = /\p{Script=Devanagari}/gu;
const DEV_WORD = (list) => new RegExp(`(?<![\\p{L}\\p{M}])(?:${list})(?![\\p{L}\\p{M}])`, 'gu');
// hai, hain, ka, ki, ke, mein, aur, nahin, ko, se, yah, aap
const HINDI_WORDS = DEV_WORD('\u0939\u0948|\u0939\u0948\u0902|\u0915\u093e|\u0915\u0940|\u0915\u0947|\u092e\u0947\u0902|\u0914\u0930|\u0928\u0939\u0940\u0902|\u0915\u094b|\u0938\u0947|\u092f\u0939|\u0906\u092a');
// Marathi: aahe, aahet, aani, naahi, cha/chi/che, mala; Nepali: chha, chhan, ho, ra, laai, garnu, tapaain, bhayo
const NOT_HINDI_WORDS = DEV_WORD('\u0906\u0939\u0947|\u0906\u0939\u0947\u0924|\u0906\u0923\u093f|\u0928\u093e\u0939\u0940|\u091a\u093e|\u091a\u0940|\u091a\u0947|\u092e\u0932\u093e|\u091b|\u091b\u0928\u094d|\u0939\u094b|\u0930|\u0932\u093e\u0908|\u0917\u0930\u094d\u0928\u0941|\u0924\u092a\u093e\u0908\u0902|\u092d\u092f\u094b');
const MARATHI_LETTER = /\u0933/g; // lla: Marathi writes it, Hindi does not
const KANA = /[\u3041-\u3096\u309d\u309e\u30a1-\u30fa\u31f0-\u31ff]/g;
const HAN = /\p{Script=Han}/gu;
const count = (text, re) => (text.match(re) || []).length;

/** The language of a text that is at least a third in another script than Latin, or null. */
function scriptLanguage(text) {
  const letters = count(text, /\p{L}/gu);
  const latin = count(text, /\p{Script=Latin}/gu);
  const other = letters - latin;
  if (!other) return null;
  const kana = count(text, KANA);
  const han = count(text, HAN);
  // one Chinese or Japanese character carries about as much as half a Latin word
  if ((other + kana + han) * 2 < latin) return null;
  if (kana + han > other / 2) return kana * 10 >= han ? 'ja' : 'zh';
  const cyrillic = count(text, CYRILLIC);
  if (cyrillic > other / 2) {
    // Russian only: a letter of Ukrainian, Belarusian, Serbian, Kazakh ..., or a longer text without "y" (\u044b) and "e" (\u044d)
    // (Bulgarian), is another language and is not read with the Russian voice
    if (count(text, NOT_RUSSIAN) || (cyrillic >= 40 && !count(text, RUSSIAN_ONLY))) return UNKNOWN;
    return 'ru';
  }
  if (count(text, DEVANAGARI) > other / 2) {
    // Hindi shares its script with Marathi, Nepali and Sanskrit. They are told apart only by a few frequent words and
    // the Marathi letter lla: a short text without any of them counts as Hindi.
    const hindi = count(text, HINDI_WORDS);
    if (count(text, MARATHI_LETTER) || count(text, NOT_HINDI_WORDS) > hindi) return UNKNOWN;
    return 'hi';
  }
  const arabic = count(text, ARABIC_LETTER);
  if (arabic <= other / 2) return UNKNOWN;
  if (count(text, URDU) * 20 > arabic) return UNKNOWN;
  const fa = 3 * count(text, PERSIAN) + count(text, PERSIAN_FORMS) + 2 * count(text, PERSIAN_WORDS);
  const ar = 2 * count(text, ARABIC) + count(text, ARABIC_FORMS) + 2 * count(text, ARABIC_WORDS);
  if (fa === ar) return UNKNOWN;
  return fa > ar ? 'fa' : 'ar';
}

/** The language code of a text ("de"), or null when it is not clear (short text, a mix, none of the known languages). */
export function detectLanguage(text) {
  const byScript = scriptLanguage(String(text || ''));
  if (byScript) return byScript;
  const lower = String(text || '').toLowerCase();
  const tokens = lower.replace(/[^\p{L}\s]/gu, ' ').split(/\s+/).filter(Boolean);
  if (!tokens.length) return null;
  const scores = {};
  for (const [code, set] of Object.entries(SETS)) {
    let score = tokens.reduce((sum, tok) => sum + (set.has(tok) ? (SHARED.get(tok) === 1 ? 2 : 1) : 0), 0);
    if (LETTERS[code]) score += 2 * (lower.match(LETTERS[code]) || []).length;
    if (score) scores[code] = score;
  }
  const ranked = Object.entries(scores).sort((a, b) => b[1] - a[1]);
  if (!ranked.length) return null;
  const [best, second] = ranked;
  if (second && best[1] < second[1] * 1.5) return null;
  // the share of words that belong to the language must be real, else it is a name or a code in a foreign sentence
  const hits = tokens.filter((tok) => SETS[best[0]].has(tok)).length;
  // letters alone speak for a short text only: a long one with hardly a common word is another language (Finnish)
  const letters = (lower.match(LETTERS[best[0]]) || []).length;
  return best[1] >= 2 && (hits / tokens.length >= 0.2 || (letters && (tokens.length < 8 || hits / tokens.length >= 0.1))) ? best[0] : null;
}

/**
 * The language a text is read aloud in: its own, else the fallback (the interface language) for a short text that
 * shows none, else UNKNOWN. A long text with hardly a common word of the fallback language is not in that language.
 */
export function textLanguage(text, fallback = 'en') {
  const found = detectLanguage(text);
  const value = String(text || '');
  if (found === UNKNOWN && (fallback === 'fa' || fallback === 'ar') && count(value, ARABIC_LETTER) && !count(value, URDU)) return fallback;
  if (found === 'zh' && fallback === 'ja' && count(value, HAN) < 15) return 'ja';   // a title in kanji only
  if (found) return found;
  const tokens = value.toLowerCase().replace(/[^\p{L}\s]/gu, ' ').split(/\s+/).filter((tok) => tok.length > 1);
  // a list of names and terms has few common words: then the letters of the language count
  const own = LETTERS[fallback] && count(value.toLowerCase(), LETTERS[fallback]);
  if (tokens.length < (own ? 20 : 8)) return fallback;
  const known = SETS[fallback] ? tokens.filter((tok) => SETS[fallback].has(tok)).length : 0;
  return known / tokens.length >= 0.1 ? fallback : UNKNOWN;
}

const REGIONS = { en: 'en-US', de: 'de-DE', fr: 'fr-FR', es: 'es-ES', it: 'it-IT', tr: 'tr-TR', pt: 'pt-PT', ru: 'ru-RU', hi: 'hi-IN', id: 'id-ID', nl: 'nl-NL', pl: 'pl-PL', fa: 'fa-IR', ar: 'ar-SA', zh: 'zh-CN', ja: 'ja-JP' };

/** The language tag for the browser's speech (utterance.lang): the text's language, else the fallback. */
export function speechLanguage(text, fallback = 'en') {
  const code = textLanguage(text, fallback);
  return REGIONS[code] || code;
}

/** The id of the installed voice for a text ("de_DE-thorsten-medium"), or null when its language has none. */
export function pickVoice(voices, text, fallback = 'en') {
  const code = textLanguage(text, fallback);
  return (voices || []).find((v) => v.language === code)?.id || null;
}

// voices of macOS that sound like a machine on purpose: only when there is no other one
const ROBOT = /^(?:Eddy|Flo|Grandma|Grandpa|Reed|Rocko|Sandy|Shelley)\b/;
const voiceTag = (v) => String(v.lang || '').replace('_', '-').toLowerCase();
function voiceOf(voices, tag) {
  const want = String(tag || '').toLowerCase();
  return voices.find((v) => voiceTag(v) === want) || voices.find((v) => voiceTag(v).split('-')[0] === want.split('-')[0]) || null;
}

/**
 * A voice of this PC that speaks the language, or null: never the voice of another language, and never one that works
 * over the internet (localService false, as some browsers offer).
 */
export function localVoice(voices, tag) {
  const own = (voices || []).filter((v) => v && v.localService === true);
  return voiceOf(own.filter((v) => !ROBOT.test(v.name || '')), tag) || voiceOf(own, tag);
}

/**
 * The voice for reading a text aloud in the page: one of this PC that speaks the language. Only while the privacy
 * switch is on Connected may it also be one of the browser's that works over the internet. Null when there is none.
 */
export function pageVoice(voices, tag, offline) {
  return localVoice(voices, tag) || (offline ? null : voiceOf((voices || []).filter(Boolean), tag));
}

/** What is spoken of an answer: its words, without the marks of the formatting, program code and web addresses. */
export function spokenText(markdown) {
  return String(markdown || '')
    .replace(/```[\s\S]*?(?:```|$)/g, '\n')
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/https?:\/\/\S+/g, ' ')
    .replace(/^\s*\|?[\s:|-]*-{3,}[\s:|-]*$/gm, '')
    .replace(/^[ \t]*(?:#{1,6}|>|[-*+])[ \t]+/gm, '')
    .replace(/\*\*|__|`/g, '')
    .replace(/(?<![\p{L}\p{N}*])\*(?=\S)|(?<=\S)\*(?![\p{L}\p{N}*])/gu, '')
    .replace(/\s*\|\s*/g, ', ')
    .replace(/\n{3,}/g, '\n\n').trim();
}

/** The text in parts that are fetched one after the other: the first is short, so that it is heard soon, the second half as long as
 *  the others, which take longer to make. Parts end where a sentence or a line ends. */
export function speechParts(text, first = 60, others = 320) {
  const parts = [];
  let now = '';
  // not after "z. B.", "Dr." or "3.": one or two letters or digits before the point
  for (const piece of String(text || '').split(/(?<=[^\s.]{3}[.]["'\u00bb\u201d)]?\s)|(?<=[!?\u061f]["'\u00bb\u201d)]?\s)|(?<=[\u3002\uff01\uff1f])|(?<=\n)/u)) {
    now += piece;
    if (now.length >= ([first, others / 2][parts.length] || others) && /[\p{L}\p{N}]/u.test(now)) {
      parts.push(now.trim());
      now = '';
    }
  }
  if (/[\p{L}\p{N}]/u.test(now)) parts.push(now.trim());
  return parts;
}

/** The voices of the page's speech output; a browser may need a moment to list them (at most wait ms). */
export function listVoices(synth, wait = 1500) {
  const now = synth && synth.getVoices ? synth.getVoices() : [];
  if (now.length || !synth || !synth.addEventListener) return Promise.resolve(now);
  return new Promise((resolve) => {
    let timer = null;
    const done = () => {
      clearTimeout(timer);
      synth.removeEventListener('voiceschanged', done);
      resolve(synth.getVoices());
    };
    timer = setTimeout(done, wait);
    synth.addEventListener('voiceschanged', done);
  });
}

// The languages the system itself can speak, some after adding the voice in its settings. Windows: Microsoft's page
// "Supported languages and voices"; macOS: Apple's list of voices to download (Persian: "Dariush").
const WINDOWS_SPEAKS = 'ar bg ca cs da de el en es fi fr he hi hr hu id it ja ko ms nb nl no pl pt ro ru sk sl sv ta th tr vi zh'.split(' ');
const MAC_SPEAKS = `${WINDOWS_SPEAKS.join(' ')} fa kk uk`.split(' ');

/** Where the voice of the system for a language is to be had: 'mac', 'windows', 'windows-none' or '' (another system, or not known). */
export function systemVoicePlace(language, nav = globalThis.navigator) {
  const system = (nav && (nav.userAgentData?.platform || nav.platform)) || '';
  if (/^mac/i.test(system)) return MAC_SPEAKS.includes(language) ? 'mac' : '';
  if (/^win/i.test(system)) return WINDOWS_SPEAKS.includes(language) ? 'windows' : 'windows-none';
  return '';
}
