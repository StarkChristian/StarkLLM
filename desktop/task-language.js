// The language of a web task or terminal task, for its questions and its final answer (2.7.0 rc4 §53: after an
// Arabic question the terminal and the web task answered in English). The task runner talks to the model itself, not
// through the backend, so this is a small copy of backend/app/services/language_detect.py: a task written mostly in
// another script is named by its script (Arabic, Persian, Japanese by its kana, Chinese, ...), a Latin one by its
// common words; null when unclear (then the interface language is used, as before).
// The reminder in the language itself (NATIVE) is what small models follow best (backend: NATIVE_REMINDERS).

const SCRIPTS = {
  Latin: [/[A-Za-zÀ-ɏ]/g, 1],
  Arabic: [/[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-﻿]/g, 1],
  Hebrew: [/[֐-׿]/g, 1],
  Cyrillic: [/[Ѐ-ӿ]/g, 1],
  Greek: [/[Ͱ-Ͽ]/g, 1],
  Han: [/[㐀-䶿一-鿿豈-﫿]/g, 2],
  Kana: [/[぀-ヿㇰ-ㇿ]/g, 2],
  Hangul: [/[가-힯ᄀ-ᇿ㄰-㆏]/g, 2],
  Thai: [/[฀-๿]/g, 1],
  Devanagari: [/[ऀ-ॿ]/g, 1],
};
// kana proper: the middle dot (U+30FB) and the long-vowel mark (U+30FC) are also used in Chinese text
const KANA = /[ぁ-ゖゝゞァ-ヺヽヾㇰ-ㇿ]/;
const PERSIAN = /[\u067e\u0686\u0698\u06af\u06a9\u06cc]/g;
const ARABIC = /[\u0629\u0643\u064a\u0649]|(?<![\p{L}\p{N}_])\u0627\u0644/gu;
const URDU = /[\u0679\u0688\u0691\u06ba\u06d2\u06be]/g;

const word = (list) => new RegExp(`(?<![\\p{L}\\p{N}_])(?:${list})(?![\\p{L}\\p{N}_])`, 'gu');
const HINTS = {
  German: [word('ich|du|wer|hallo|und|der|die|das|ist|nicht|mein\\p{L}*|wie|was|wann|bis|kann|muss|habe|bitte|für|mir|mich|ein\\p{L}*|im|von|mit|zu|echt|bezahlen|welch\\p{L}*|dem|den|sind|gibt|liegt|liegen|auf|oder|noch|auch|zum|zur|warum|wo|dies\\p{L}*|finde|suche'), /[äöüß]/g],
  English: [word('i|the|and|is|my|what|when|how|can|do|does|have|please|you|to|of|by|which|until|are|it|will|find|search'), null],
  Turkish: [word('ve|bir|bu|ne|nedir|zaman|mı|mi|mu|mü|için|ile|benim|olur|nasıl|kadar|gerekiyor|edebilirim|var|yok|geç|hangi|neler|nerede|içinde'), /[çğışöü]/g],
  French: [word('je|j|le|les|est|et|mon|ma|mes|quand|comment|pourquoi|que|qu|une|des|pour|du|dois|puis|peux|elle|au|aux|jusqu|où|quel|quelle|cette|avec|ici'), /[êâîûœë]|ç[aou]|(?<![\p{L}])à(?![\p{L}])/gu],
  Spanish: [word('yo|el|los|las|es|y|mi|cuándo|cómo|qué|una|para|tengo|puedo|del|hasta|cuánto|cuál|dónde|por|con|está|debo|año'), /[ñ¿¡]/g],
  Italian: [word('io|il|lo|gli|è|e|mio|mia|quando|come|che|una|per|ho|posso|del|della|dello|delle|sono|entro|cosa|devo|non|questo|questa|quale|perché'), /(?<![\p{L}])è(?![\p{L}])|\p{L}[àìò](?![\p{L}])/gu],
};

const count = (re, text) => (text.match(re) || []).length;

function scriptWeights(text) {
  const out = {};
  for (const [name, [re, weight]] of Object.entries(SCRIPTS)) {
    const n = count(re, text);
    if (n) out[name] = n * weight;
  }
  return out;
}

function scriptLanguage(text) {
  // any kana makes it Japanese: a Japanese question is often mostly kanji, which Chinese shares (§53, ja-02)
  if (KANA.test(text)) return 'Japanese';
  const weights = scriptWeights(text);
  const total = Object.values(weights).reduce((a, b) => a + b, 0);
  if (!total) return null;
  const other = Object.entries(weights).filter(([k]) => k !== 'Latin');
  const otherTotal = other.reduce((a, [, v]) => a + v, 0);
  if (!other.length || otherTotal < total / 3) return null;
  const script = other.sort((a, b) => b[1] - a[1])[0][0];
  if (script === 'Arabic') {
    const persian = count(PERSIAN, text);
    const arabic = count(ARABIC, text);
    const urdu = count(URDU, text);
    if (urdu >= 2 && urdu > Math.max(persian, arabic) / 2) return 'Urdu';
    return persian > arabic ? 'Persian' : 'Arabic';
  }
  return { Han: 'Chinese', Hangul: 'Korean', Hebrew: 'Hebrew', Greek: 'Greek', Thai: 'Thai', Devanagari: 'Hindi',
    Cyrillic: 'Russian' }[script] || null;
}

// The language of the task ("Arabic"), or null when it cannot be told
function taskLanguage(task) {
  const text = String(task || '');
  const byScript = scriptLanguage(text);
  if (byScript) return byScript;
  const lower = text.toLowerCase();
  const scores = [];
  for (const [lang, [words, letters]] of Object.entries(HINTS)) {
    const score = count(words, lower) + (letters ? 2 * count(letters, lower) : 0);
    if (score) scores.push([lang, score]);
  }
  if (!scores.length) return null;
  scores.sort((a, b) => b[1] - a[1]);
  if (scores.length > 1 && scores[0][1] < scores[1][1] * 1.5) return null;
  return scores[0][0];
}

// The common words of each Latin-script language in a text, as counts (webtask-replies.js: an answer in English to a
// task in another language, MSI round 8)
// withLetters false: the common words alone (names like "Köln" or "Müller" say nothing about the prose around them)
function wordScores(text, withLetters = true) {
  const lower = String(text || '').toLowerCase();
  const out = {};
  for (const [lang, [words, letters]] of Object.entries(HINTS)) out[lang] = count(words, lower) + (letters && withLetters ? 2 * count(letters, lower) : 0);
  return out;
}

// "Write your answer in Arabic", in Arabic (backend: NATIVE_REMINDERS and the reminders of api/chat.py)
const NATIVE = {
  German: 'Antworten Sie auf Deutsch.',
  Spanish: 'Responda en español.',
  French: 'Répondez en français.',
  Italian: 'Rispondere in italiano.',
  Turkish: 'Türkçe yanıt verin.',
  Arabic: '\u0623\u062c\u0628 \u0628\u0627\u0644\u0644\u063a\u0629 \u0627\u0644\u0639\u0631\u0628\u064a\u0629\u060c \u0644\u0627 \u0628\u0627\u0644\u0625\u0646\u062c\u0644\u064a\u0632\u064a\u0629.',
  Persian: '\u0644\u0637\u0641\u0627\u064b \u0628\u0647 \u0641\u0627\u0631\u0633\u06cc \u067e\u0627\u0633\u062e \u062f\u0647\u06cc\u062f\u060c \u0646\u0647 \u0628\u0647 \u0627\u0646\u06af\u0644\u06cc\u0633\u06cc.',
  Chinese: '请用中文回答，不要用英文回答。',
  Japanese: '日本語で回答してください。中国語や英語では回答しないでください。',
  Korean: '한국어로 답변해 주세요. 영어로 답변하지 마세요.',
  Russian: 'Ответьте по-русски.',
  Hindi: 'कृपया हिंदी में उत्तर दें।',
};
const nativeReminder = (language) => NATIVE[language] || '';

module.exports = { taskLanguage, nativeReminder, scriptLanguage, wordScores };
