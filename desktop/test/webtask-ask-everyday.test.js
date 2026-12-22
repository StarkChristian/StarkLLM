// "I don't have it with me", "not by heart", "later": everyday answers that give no value, in the ten languages (follow-up of
// #690: in Arabic the question came again, because such an answer was not read as a no). "No objection" and "no problem"
// have the same small words and are none of them. Arabic and Persian words are \u escapes (docs/RULES.md, R2).
const test = require('node:test');
const assert = require('node:assert');
const { lacks, declines, saysNo } = require('../webtask-checks');
const { createSources } = require('../webtask-sources');

const LACKS = {
  en: ["I don't have it with me.", "I don't have it on me right now", "I don't currently have the number", "I don't know it by heart.", 'Not off the top of my head', 'Not on me, sorry', 'I forgot it', 'I left it at home', "I can't remember it", 'Later', 'Maybe later.', "I'll give it later", 'Not right now, sorry.', "No problem, but I don't have it with me."],
  de: ['Die habe ich gerade nicht dabei.', 'Ich habe die Nummer nicht dabei', 'Hab ich nicht bei mir', 'Wei\u00df ich nicht auswendig.', 'Die kenne ich nicht auswendig', 'F\u00e4llt mir gerade nicht ein', 'Habe ich vergessen', 'Sp\u00e4ter', 'Sp\u00e4ter, bitte.', 'Das reiche ich sp\u00e4ter nach.', 'Reiche ich nach', 'Jetzt nicht', 'Nicht zur Hand', 'Kein Problem, aber ich habe sie nicht dabei.'],
  es: ['No lo tengo aqu\u00ed.', 'No la llevo encima', 'No lo tengo a mano', 'No me lo s\u00e9 de memoria', 'No me acuerdo', 'No lo recuerdo', 'Lo he olvidado', 'M\u00e1s tarde', 'Luego, gracias', 'Se lo doy m\u00e1s tarde.', 'Ahora no'],
  fr: ['Je ne l\u2019ai pas sur moi.', "Je l'ai pas l\u00e0", 'Pas sur moi', 'Je ne le connais pas par c\u0153ur.', 'Je ne m\u2019en souviens plus', "Je l'ai oubli\u00e9", 'Plus tard', 'Plus tard, s\u2019il vous pla\u00eet.', 'Pas maintenant'],
  it: ['Non ce l\u2019ho con me.', "Non l'ho qui", 'Non lo so a memoria', 'Non lo ricordo', 'Non mi ricordo', "L'ho dimenticato", 'Pi\u00f9 tardi', 'Dopo, grazie', 'Non adesso'],
  tr: ['Yan\u0131mda yok.', 'Yan\u0131mda de\u011fil', '\u015eu an elimde yok', 'Ezbere bilmiyorum', 'Ezberimde de\u011fil', 'Hat\u0131rlam\u0131yorum', 'Unuttum', 'Sonra', 'Daha sonra veririm', '\u015eimdi de\u011fil'],
  zh: ['我没带在身边', '现在不在手边', '手头没有', '我记不住', '不记得了', '背不出来', '忘了', '以后再说', '稍后提供', '晚点再告诉你', '现在不方便'],
  ja: ['今は手元にありません。', '持ってきていません', '覚えていません', '暗記していません', '忘れました', '後で', 'また後でお知らせします', '今は無理です'],
  ar: ['\u0644\u064a\u0633 \u0645\u0639\u064a \u0627\u0644\u0622\u0646', '\u0645\u0627 \u0645\u0639\u064a \u0627\u0644\u0631\u0642\u0645', '\u0644\u0627 \u0623\u062d\u0641\u0638\u0647', '\u0646\u0633\u064a\u062a\u0647', '\u0644\u0627\u062d\u0642\u0627', '\u0644\u0627\u062d\u0642\u064b\u0627 \u0645\u0646 \u0641\u0636\u0644\u0643', '\u0644\u064a\u0633 \u0627\u0644\u0622\u0646'],
  fa: ['\u0627\u0644\u0627\u0646 \u0647\u0645\u0631\u0627\u0647\u0645 \u0646\u06cc\u0633\u062a', '\u062d\u0641\u0638 \u0646\u06cc\u0633\u062a\u0645', '\u06cc\u0627\u062f\u0645 \u0646\u0645\u06cc\u200c\u0622\u06cc\u062f', '\u06cc\u0627\u062f\u0645 \u0631\u0641\u062a\u0647', '\u0628\u0639\u062f\u0627', '\u0628\u0639\u062f\u0627\u064b \u0645\u06cc\u200c\u06af\u0648\u06cc\u0645', '\u0627\u0644\u0627\u0646 \u0646\u0647'],
};
const NOT = {
  en: ['No problem.', 'I have no objection', "I don't have any objections", "I don't have any problem with that", "I don't mind", 'Later in the day, at 18:00 please', 'Yes, the number is A123456789', 'Tuesday at 10:00'],
  de: ['Kein Problem', 'Ich habe keine Einw\u00e4nde.', 'Ich habe nichts dagegen', 'Ich habe kein Problem damit', 'Keine Bedenken', 'Etwas sp\u00e4ter, um 18:00 Uhr', 'Ja, Dienstag passt'],
  es: ['No hay problema', 'No tengo ning\u00fan problema', 'No tengo inconveniente', 'No tengo objeciones', 'Sin problema', 'M\u00e1s tarde, a las 18:00', 'S\u00ed, el martes'],
  fr: ['Pas de probl\u00e8me', "Je n'ai pas d'objection", 'Aucun probl\u00e8me', 'Aucune objection.', 'Pas de souci', 'Plus tard, \u00e0 18h00', 'Oui, mardi'],
  it: ['Nessun problema', 'Non ho obiezioni', "Non c'\u00e8 problema", 'Non ho nessun problema', 'Pi\u00f9 tardi, alle 18:00', 'S\u00ec, marted\u00ec'],
  tr: ['Sorun yok', 'Sorun de\u011fil', '\u0130tiraz\u0131m yok', 'Benim i\u00e7in bir sak\u0131ncas\u0131 yok', 'Daha sonra, saat 18:00', 'Evet, sal\u0131'],
  zh: ['没有问题', '没问题', '我没有异议', '没有意见', '没关系', '不介意', '晚点，18:00', '好的，星期二'],
  ja: ['問題ありません', '問題ないです', '異論はありません', '大丈夫です', '構いません', 'はい、火曜日'],
  ar: ['\u0644\u064a\u0633 \u0644\u062f\u064a \u0645\u0627\u0646\u0639', '\u0644\u064a\u0633 \u0639\u0646\u062f\u064a \u0623\u064a \u0627\u0639\u062a\u0631\u0627\u0636', '\u0644\u0627 \u0645\u0634\u0643\u0644\u0629', '\u0645\u0627 \u0639\u0646\u062f\u064a \u0645\u0634\u0643\u0644\u0629', '\u0644\u0627 \u0628\u0623\u0633', '\u0646\u0639\u0645\u060c \u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621'],
  fa: ['\u0645\u0634\u06a9\u0644\u06cc \u0646\u062f\u0627\u0631\u0645', '\u0645\u0634\u06a9\u0644\u06cc \u0646\u06cc\u0633\u062a', '\u0627\u0639\u062a\u0631\u0627\u0636\u06cc \u0646\u062f\u0627\u0631\u0645', '\u0645\u0627\u0646\u0639\u06cc \u0646\u062f\u0627\u0631\u062f', '\u0628\u0644\u0647\u060c \u0633\u0647\u200c\u0634\u0646\u0628\u0647'],
};

for (const code of Object.keys(LACKS)) {
  test(`${code}: an everyday "I don't have it" or "later" gives no value; "no objection" is not a no`, () => {
    assert.deepStrictEqual(LACKS[code].filter((a) => !lacks(a) || !declines(a)), [], 'counts as "does not have it"');
    assert.deepStrictEqual(NOT[code].filter((a) => lacks(a) || declines(a)), [], 'does not');
  });
}

test('a plain no stays a no', () => {
  for (const a of ['No', 'No, thanks', 'Nein.', 'Nein, danke', 'Non merci', 'Hay\u0131r', '不用', 'いいえ', '\u0644\u0627', '\u0646\u0647']) {
    assert.strictEqual(saysNo(a), true, a);
    assert.strictEqual(declines(a), true, a);
  }
});

test('after "later" an invented number is not typed and an honest end is taken; after "no problem" the task goes on', () => {
  const flow = { fromUser: () => false };
  const field = { i: 1, role: 'textbox', label: 'Insurance number' };
  const a = createSources(flow);
  assert.strictEqual(a.asked('What is your insurance number?', { ok: true, text: 'Later' }), true);
  assert.strictEqual(a.gaveUp(0), true);
  assert.strictEqual(a.check(field, 'A1B2C3D4E5', { elements: [] }).ok, false);
  const b = createSources(flow);
  assert.strictEqual(b.asked('Is Tuesday fine too?', { ok: true, text: '没有问题' }), false);
  assert.strictEqual(b.gaveUp(0), false);
});
