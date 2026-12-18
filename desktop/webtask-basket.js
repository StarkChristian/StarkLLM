// Web tasks: what the answer of a task may say about a basket, checked in code against the page (2.7.2).
//
// A local model writes the last answer in its own words, and on the MSI it named a billing period the basket did not
// show, left an extra in the basket that the shop had ticked by itself, and said that nothing was sent when the task did
// not know that. The loop (webtask-core.js) asks this file before an answer is given:
//  * the billing period the page shows as chosen, against the period the answer names;
//  * extras the page ticked itself (ticked when first seen, never clicked in this task) that are still ticked;
//  * whether a step that sends something was done with the user's yes, or the user worked in the window.
//  * extras that are not ticked on the page, against an answer that lists them as part of the basket.
// The model gets one more try with the facts; what is still open after it is shown under the answer by the app itself.
// A sentence that says "nothing was sent" after a step that was sent is taken out of the answer: a local model kept
// it in 6 of 10 runs although it was told (Windows test of the t4 build).
// Arabic and Persian words are \u escapes (docs/RULES.md, R2).
const { fold } = require('./webtask-words');

const WORDS = {
  year: ['yearly', 'annually', 'annual', 'per year', 'a year', 'every year', 'jährlich', 'jährliche', 'jährlicher', 'jahreszahlung', 'pro jahr', 'im jahr', 'anual', 'anualmente', 'al año', 'por año',
    'annuel', 'annuelle', 'annuellement', 'par an', 'annuale', 'annualmente', "all'anno", 'yıllık', 'yılda',
    '\u0633\u0646\u0648\u064a', '\u0633\u0646\u0648\u064a\u0627', '\u0633\u0646\u0648\u064a\u0629', '\u0627\u0644\u0633\u0646\u0648\u064a', '\u0633\u0627\u0644\u0627\u0646\u0647', '\u0633\u0627\u0644\u06cc\u0627\u0646\u0647'],
  month: ['monthly', 'per month', 'a month', 'every month', 'monatlich', 'monatliche', 'monatlicher', 'monatszahlung', 'pro monat', 'im monat', 'mensual', 'mensualmente', 'al mes', 'por mes',
    'mensuel', 'mensuelle', 'mensuellement', 'par mois', 'mensile', 'mensilmente', 'al mese', 'aylık', 'ayda',
    '\u0634\u0647\u0631\u064a', '\u0634\u0647\u0631\u064a\u0627', '\u0634\u0647\u0631\u064a\u0629', '\u0627\u0644\u0634\u0647\u0631\u064a', '\u0645\u0627\u0647\u0627\u0646\u0647', '\u0645\u0627\u0647\u06cc\u0627\u0646\u0647'],
  week: ['weekly', 'per week', 'wöchentlich', 'pro woche', 'semanal', 'hebdomadaire', 'settimanale', 'haftalık', '\u0623\u0633\u0628\u0648\u0639\u064a', '\u0647\u0641\u062a\u06af\u06cc'],
  quarter: ['quarterly', 'per quarter', 'vierteljährlich', 'pro quartal', 'trimestral', 'trimestriel', 'trimestrale', '\u0641\u0635\u0644\u06cc', '\u0631\u0628\u0639 \u0633\u0646\u0648\u064a'],
};
// Chinese and Japanese: only words of paying, never the bare signs (they stand in every date)
const CJK = {
  year: /年付|按年|每年|年缴|年繳|包年|年額|年間|毎年|年払|年契約/,
  month: /月付|按月|每月|月缴|月繳|包月|月額|月間|毎月|月払|月契約/,
  week: /每周|每週|按周|毎週|週払/,
  quarter: /按季|每季|季付|四半期/,
};
const esc = (w) => fold(w).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const RULES = Object.fromEntries(Object.entries(WORDS).map(([k, list]) => [k, new RegExp(`(?<![\\p{L}\\p{N}])(${list.map(esc).join('|')})(?![\\p{L}\\p{N}])`, 'u')]));
const SINGLE = Object.fromEntries(Object.entries(WORDS).map(([k, list]) => [k, new Set(list.filter((w) => !w.includes(' ')).map((w) => fold(w)))]));

// the billing periods a text names: a Set of 'year', 'month', 'week', 'quarter'
function periodsIn(text) {
  const t = fold(text);
  const out = new Set();
  for (const k of Object.keys(RULES)) if (RULES[k].test(t) || CJK[k].test(t)) out.add(k);
  return out;
}

// the word of the page for a period, as the page wrote it
function pageWord(text, kind) {
  for (const part of String(text || '').split(/[\s,;:()|/·]+/)) {
    if (SINGLE[kind].has(fold(part).replace(/[^\p{L}\p{N}']+/gu, ''))) return part.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, '').slice(0, 40);
  }
  const m = CJK[kind].exec(String(text || ''));
  return m ? m[0] : '';
}

const MONEY = /[€$£¥₺₽₹\ufdfc]|\b(eur|usd|gbp|chf|try|jpy|cny|irr|sek|pln)\b|\u062a\u0648\u0645\u0627\u0646|\u0631\u06cc\u0627\u0644|\u0631\u064a\u0627\u0644|\u062f\u0631\u0647\u0645|\u062f\u064a\u0646\u0627\u0631|元|円|euro|dollar|lira/i;
// a page on which something is bought, booked or paid: prices, or an element that pays
const moneyPage = (snap) => Boolean(snap && ((snap.elements || []).some((e) => e.pays || e.price || e.nearPrice) || MONEY.test(String(snap.text || '').slice(0, 20000))));
const isTick = (e) => e.role === 'checkbox' || e.role === 'switch';
const short = (s, n = 80) => { const t = String(s || '').replace(/\s+/g, ' ').trim(); return t.length > n ? `${t.slice(0, n - 1)}…` : t; };
const hostOf = (url) => { try { return new URL(url).hostname; } catch { return ''; } };

// The billing period a page shows as chosen: {kinds: Set, shown: [words of the page]} or null when the page does not say
// one thing. A ticked choice or a chosen option of a list counts first; without one, the only period the page names.
function chosenPeriod(snap) {
  if (!moneyPage(snap)) return null;
  const kinds = new Set();
  const shown = [];
  for (const e of snap.elements || []) {
    const text = e.checked === true ? e.label : e.role === 'select' ? e.value : '';
    if (!text) continue;
    const found = periodsIn(text);
    if (found.size !== 1) continue;
    for (const k of found) { kinds.add(k); shown.push(short(text, 60)); }
  }
  if (kinds.size === 1) return { kinds, shown: shown.slice(0, 2) };
  if (kinds.size > 1) return null;
  const all = `${snap.text || ''}\n${(snap.elements || []).map((e) => e.label || '').join('\n')}`;
  const named = periodsIn(all);
  if (named.size !== 1) return null;
  const kind = [...named][0];
  return { kinds: named, shown: [pageWord(all, kind) || kind] };
}

// "nothing was sent", in the ten languages, as far as words can tell (folded text)
const NOTHING = new RegExp([
  "nothing (was|has been|is|got|were) (yet |actually |finally )?(submitted|sent|ordered|booked|purchased|bought|paid|posted|placed)",
  "(was|were|has|have|been|did) ?(not|n't) (yet )?(been )?(submitted|sent|ordered|placed|booked|paid|purchased|submit|send|order|book|pay)",
  "no (order|payment|booking|purchase|form|message|data) (was|has been|were) (placed|made|submitted|sent)",
  "(nichts|nicht|noch nicht|nichts wurde|wurde nichts|wurde nicht) (abgesendet|abgeschickt|gesendet|versendet|bestellt|gebucht|gekauft|bezahlt|übermittelt)",
  "keine (bestellung|zahlung|buchung|nachricht) (wurde |ist )?(aufgegeben|ausgelöst|abgeschickt|gesendet|erfolgt|getätigt)",
  "(rien|aucune? [^ ]+) n'a été (envoyée?|soumise?|commandée?|payée?|réservée?|passée?|effectuée?)",
  "no se (ha |han )?(envió|enviado|realizó|realizado|pagó|pagado|reservado|comprado|efectuado)", "nada (se ha|fue|ha sido) (enviado|comprado|pagado)",
  "(non è stato|nulla è stato|niente è stato|non è stata) (inviato|inviata|ordinato|pagato|prenotato|acquistato|effettuato|effettuata)",
  "(gönderilmedi|verilmedi|yapılmadı|alınmadı|ödenmedi|tamamlanmadı)",
  "(\u0627\u0631\u0633\u0627\u0644|\u062b\u0628\u062a|\u067e\u0631\u062f\u0627\u062e\u062a|\u0633\u0641\u0627\u0631\u0634|\u062e\u0631\u06cc\u062f)\u06cc? (\u0627\u0646\u062c\u0627\u0645 )?\u0646\u0634\u062f",
  "\u0644\u0645 (\u064a\u062a\u0645|\u064a\u062c\u0631) (\u0625\u0631\u0633\u0627\u0644|\u062a\u0642\u062f\u064a\u0645|\u0627\u0644\u062f\u0641\u0639|\u0627\u0644\u0637\u0644\u0628|\u0627\u0644\u0634\u0631\u0627\u0621|\u062f\u0641\u0639|\u0637\u0644\u0628|\u0634\u0631\u0627\u0621)", "\u0644\u0645 (\u064a\u0631\u0633\u0644|\u064a\u062f\u0641\u0639)",
  "(没有|沒有|未|尚未|并未)(提交|发送|發送|下单|下單|支付|付款|购买|購買)",
  "(送信|注文|購入|支払い|支払|予約|申し込み)(は|を|も)?(行われて|されて|して)(い)?ません", "何も(送信|注文|購入)",
].map((p) => fold(p)).join('|'), 'u');
const saysNothingSent = (answer) => NOTHING.test(fold(answer)) || sentences(answer).some((p) => claimsNothingSent(p));

// The general claim, in the ten languages: "nothing was sent", "no form was submitted", "I did not send anything". Only
// words of sending: "nothing was ordered" can be true after a message was sent. "Nothing else was sent" is no such claim.
const NONE = new RegExp([
  "nothing (at all )?((was|has been|had been|is|got|were|has|will be) )?(yet |actually |finally |ever )?(been )?(submitted|sent|posted|transmitted)",
  "no (forms?|data|messages?|requests?|information|details) ((was|were|has been|have been|had been|got) )?(yet |actually |ever )?(submitted|sent|posted|transmitted)",
  "(did not|didn't|have not|haven't|has not|hasn't|never) (yet |actually )?(submit(ted)?|sen[dt]|post(ed)?|transmit(ted)?) (or (submit(ted)?|sen[dt]) )?(anything|any forms?|any data)",
  "without (submitting|sending) (or (submitting|sending) )?(anything|any forms?|any data)",
  "(nichts|kein formular|keine formulare|keine daten|keine nachricht|keine anfrage) ((wurde|wurden|ist|sind|war) )?(noch |bisher |bislang |tatsächlich |dabei |davon )?(abgesendet|abgeschickt|gesendet|versendet|versandt|übermittelt|eingereicht|übertragen|gesandt)",
  "weder etwas (abgesendet|abgeschickt|gesendet|versendet|übermittelt|eingereicht)",
  "(rien|aucun formulaire|aucune donnée|aucun message|aucune information|aucune demande) n'a (encore |pas encore )?été (envoyée?|soumise?|transmise?|validée?|postée?)",
  "n'a(i|vons)? rien (envoyé|soumis|transmis)", "rien (n'est|n'était) (envoyé|soumis|transmis)",
  "no se (ha |han |había )?(envió|enviado|enviaron|presentó|presentado|remitió|remitido|transmitió|transmitido|mandó|mandado)( ni (se )?(envió|enviado|presentó|presentado))? (nada|ning[uú]n formulario|ning[uú]n dato|ning[uú]n mensaje|ninguna información)",
  "(nada|ning[uú]n formulario|ning[uú]n dato|ning[uú]n mensaje) (se ha|se han|fue|ha sido|se) (enviado|envió|presentado|presentó|transmitido|mandado)",
  "no (he|hemos|ha) (enviado|presentado|mandado) (nada|ning[uú]n formulario)",
  "non (è|e'|e|sono) (ancora )?stat[oaie] (ancora )?(inviat[oaie]|trasmess[oaie]|spedit[oaie]|presentat[oaie]|mandat[oaie])( (o|né) (inviat[oaie]|trasmess[oaie]|presentat[oaie]))? (nulla|niente|alcun modulo|nessun modulo|alcun dato|nessun dato|alcun messaggio|nessun messaggio)",
  "(nulla|niente|nessun modulo|nessun dato|nessun messaggio) (è|e'|e) stat[oa] (inviat[oa]|trasmess[oa]|spedit[oa]|presentat[oa]|mandat[oa])",
  "non (ho|abbiamo|ha) (inviato|trasmesso|spedito|presentato|mandato) (nulla|niente|alcun modulo|nessun modulo)",
  "(hiçbir şey|hiçbir form|hiçbir veri|hiçbir mesaj|herhangi bir şey|herhangi bir form|herhangi bir veri) (henüz )?(gönderilmedi|gönderilmemiştir|gönderilmemiş|iletilmedi|iletilmemiştir|sunulmadı|göndermedim|göndermedi|göndermedik)",
  "(\u0647\u06cc\u0686 ?(\u0686\u06cc\u0632\u06cc?|\u0641\u0631\u0645\u06cc?|\u0627\u0637\u0644\u0627\u0639\u0627\u062a\u06cc|\u062f\u0627\u062f\u0647 ?\u0627\u06cc|\u067e\u06cc\u0627\u0645\u06cc?|\u062f\u0631\u062e\u0648\u0627\u0633\u062a\u06cc?)|\u0686\u06cc\u0632\u06cc) (\u0647\u0646\u0648\u0632 )?(\u0627\u0631\u0633\u0627\u0644|\u062b\u0628\u062a|\u0641\u0631\u0633\u062a\u0627\u062f\u0647|\u0627\u0631\u0633\u0627\u0644 \u06cc\u0627 \u062b\u0628\u062a|\u062b\u0628\u062a \u06cc\u0627 \u0627\u0631\u0633\u0627\u0644|\u0627\u0631\u0633\u0627\u0644 \u0648 \u062b\u0628\u062a|\u062b\u0628\u062a \u0648 \u0627\u0631\u0633\u0627\u0644) \u0646(\u0634\u062f|\u06af\u0631\u062f\u06cc\u062f)",
  "\u0644\u0645 (\u064a\u062a\u0645|\u064a\u062c\u0631|\u064a\u062c\u0631\u064a) (\u0625\u0631\u0633\u0627\u0644|\u062a\u0642\u062f\u064a\u0645|\u0625\u0631\u0633\u0627\u0644 \u0623\u0648 \u062a\u0642\u062f\u064a\u0645|\u062a\u0642\u062f\u064a\u0645 \u0623\u0648 \u0625\u0631\u0633\u0627\u0644) (\u0623\u064a \u0634\u064a\u0621|\u0634\u064a\u0621|\u0623\u064a \u0646\u0645\u0648\u0630\u062c|\u0623\u064a \u0628\u064a\u0627\u0646\u0627\u062a|\u0623\u064a \u0631\u0633\u0627\u0644\u0629|\u0623\u064a \u0637\u0644\u0628)",
  "\u0644\u0645 (\u064a\u0631\u0633\u0644|\u064a\u0642\u062f\u0645|\u0623\u0631\u0633\u0644|\u0623\u0642\u062f\u0645|\u0646\u0631\u0633\u0644) (\u0623\u064a \u0634\u064a\u0621|\u0634\u064a\u0621|\u0623\u064a \u0646\u0645\u0648\u0630\u062c|\u0623\u064a \u0628\u064a\u0627\u0646\u0627\u062a)", "\u0644\u0627 \u0634\u064a\u0621 (\u062a\u0645 )?(\u0623\u0631\u0633\u0644|\u0625\u0631\u0633\u0627\u0644\u0647|\u062a\u0642\u062f\u064a\u0645\u0647)",
  "(没有|沒有|未|尚未|并未|並未)(提交|发送|發送|送出|提交或发送|发送或提交)(任何|表单|表單)",
  "(没有|沒有)任何(内容|內容|表单|表單|信息|数据|資料|东西|東西)?被?(提交|发送|發送|送出)", "什么(都|也)(没有?|沒有?|未)(提交|发送|發送)",
  "何も(送信|提出)(も(送信|提出)も)?(されて|して|は行われて)(い|おり)?ません", "何も(送信|提出)(され|し)(ません|なかった|ていない)",
  "フォームは(一切|まだ)?(送信|提出)(されて|して)(い|おり)?ません", "(送信|提出)(された|した)(もの|内容|フォーム)は(何も)?ありません",
].map((p) => fold(p)).join('|'), 'u');

// words: whole words of the languages with spaces; parts: Chinese and Japanese, anywhere in the text
const anyOf = (wordList, parts = []) => new RegExp(`(?<![\\p{L}\\p{N}])(?:${wordList.map(esc).join('|')})(?![\\p{L}\\p{N}])${parts.length ? `|${parts.map(esc).join('|')}` : ''}`, 'u');
// "nothing was sent except ...", "otherwise nothing was sent": such a sentence stays as it is
const BESIDES = anyOf(['except', 'besides', 'apart from', 'aside from', 'other than', 'beyond', 'in addition', 'additionally', 'otherwise', 'anything else', 'anything more', 'anything further', 'any other',
  'sonst', 'ansonsten', 'darüber hinaus', 'außerdem', 'zusätzlich', 'außer', 'abgesehen', 'weiter', 'weiteres', 'weitere', 'weiteren', 'anderes', 'andere',
  "d'autre", 'autre', 'autres', 'de plus', 'en plus', 'supplémentaire', 'sauf', 'hormis', 'à part', 'excepté', 'en dehors', 'par ailleurs', 'sinon',
  'más', 'otro', 'otra', 'otros', 'adicional', 'además', 'aparte', 'excepto', 'salvo',
  'altro', 'altri', 'altra', 'ulteriore', 'ulteriori', 'inoltre', 'oltre', 'tranne', 'eccetto', 'a parte', "nient'altro", "null'altro",
  'başka', 'ayrıca', 'dışında', 'haricinde', 'ek olarak',
  '\u062f\u06cc\u06af\u0631', '\u062f\u06cc\u06af\u0631\u06cc', '\u0628\u06cc\u0634\u062a\u0631', '\u0628\u0647 \u062c\u0632', '\u0628\u062c\u0632', '\u062c\u0632', '\u063a\u06cc\u0631 \u0627\u0632', '\u0639\u0644\u0627\u0648\u0647',
  '\u0622\u062e\u0631', '\u0623\u062e\u0631\u0649', '\u0625\u0636\u0627\u0641\u064a', '\u0625\u0636\u0627\u0641\u064a\u0629', '\u063a\u064a\u0631', '\u0633\u0648\u0649', '\u0639\u062f\u0627', '\u0628\u0627\u0633\u062a\u062b\u0646\u0627\u0621'],
['其他', '其它', '另外', '别的', '別的', '更多', '此外', '除了', '以外', '之外', '他に', 'ほかに', 'その他', '追加で', 'これ以上', '他の']);

// The pieces of a text that join back to it: sentences and lines. A point inside a number or a name ends nothing.
function sentences(text) {
  const s = String(text || '');
  const out = [];
  let from = 0;
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (!(c === '\n' || '。！？'.includes(c) || ('.!?\u061f…'.includes(c) && (i + 1 >= s.length || /\s/.test(s[i + 1]))))) continue;
    let j = i + 1;
    while (j < s.length && (s[j] === ' ' || s[j] === '\t')) j++;
    if (c !== '\n' && s[j] === '\n') j++; // the end of its line belongs to the sentence
    out.push(s.slice(from, j));
    from = j;
    i = j - 1;
  }
  if (from < s.length) out.push(s.slice(from));
  return out;
}

const claimsNothingSent = (piece) => { const f = fold(piece); return NONE.test(f) && !BESIDES.test(f); };
const JOINED = /^(?:and|but|so|und|aber|doch|et|mais|y|pero|e|ma|ve|ama|fakat|\u0648|\u0627\u0645\u0627|\u0648\u0644\u06cc|\u0644\u0643\u0646|但是|但|而且)\s+/iu;
const letters = (s) => (String(s).match(/\p{L}/gu) || []).length;

// The answer without the sentences that say that nothing was sent. Of a sentence with more in it ("I filled in the form,
// but nothing was sent."), the other parts stay when they are a statement of their own.
function withoutNothingSent(answer) {
  const out = [];
  for (const piece of sentences(answer)) {
    if (!claimsNothingSent(piece)) { out.push(piece); continue; }
    const m = /^(\s*(?:[-*•]\s+|\d+[.)]\s+)?)([\s\S]*?)([.!?\u061f…。！？]*)(\s*)$/u.exec(piece);
    const parts = m[2].split(/(?<=[,;\u060c、，；])\s*/u);
    const keep = parts.filter((part) => !NONE.test(fold(part)));
    let rest = keep.join(' ').replace(/[\s,;:\u060c、，；]+$/u, '');
    if (keep.length && keep[0] !== parts[0]) rest = rest.replace(JOINED, '').replace(/^\p{Ll}/u, (ch) => ch.toUpperCase());
    rest = rest.replace(/\s+(?:and|but|und|aber|et|mais|y|pero|e|ma|ve|ama)$/iu, '');
    // a rest of its own: longer than a heading
    if (keep.length && keep.length < parts.length && letters(rest) >= 12) out.push(`${m[1]}${rest}${m[3] || '.'}${m[4]}`);
    else if (m[4].includes('\n') && out.length && !out[out.length - 1].endsWith('\n')) out.push('\n');
  }
  return out.join('').replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').trim();
}

// ---- an extra that is not in the basket, listed by the answer as part of it
// "not", "without", "removed" in the ten languages: a sentence with one of them does not say that the extra is in
const TAKEN_OUT = ['removed', 'remove', 'unticked', 'unchecked', 'untick', 'uncheck', 'deselected', 'excluded', 'declined',
  'entfernt', 'entfernen', 'abgewählt', 'deaktiviert', 'herausgenommen', 'retiré', 'retirée', 'supprimé', 'supprimée', 'décoché', 'décochée', 'désactivé', 'désactivée',
  'quitado', 'quitada', 'quité', 'eliminado', 'eliminada', 'eliminé', 'desmarcado', 'desmarcada', 'desmarqué', 'rimosso', 'rimossa', 'deselezionato', 'deselezionata', 'tolto', 'tolta',
  'kaldırıldı', 'kaldırdım', 'kaldırılmış', 'çıkarıldı', 'çıkardım', '\u062d\u0630\u0641', '\u0628\u0631\u062f\u0627\u0634\u062a\u0647', '\u0628\u0631\u062f\u0627\u0634\u062a\u0645', '\u063a\u06cc\u0631\u0641\u0639\u0627\u0644', '\u0644\u063a\u0648', '\u0625\u0632\u0627\u0644\u0629', '\u0623\u0632\u064a\u0644', '\u0623\u0632\u064a\u0644\u062a', '\u0623\u0632\u0644\u062a', '\u062d\u0630\u0641\u062a', '\u0623\u0644\u063a\u064a', '\u0625\u0644\u063a\u0627\u0621'];
const TAKEN_OUT_CJK = ['取消', '移除', '去掉', '删除', '刪除', '外し', '外れ', '削除', '解除', '除外'];
const REMOVED = anyOf(TAKEN_OUT, TAKEN_OUT_CJK.map((w) => fold(w)));
const NOT_IN = anyOf([...TAKEN_OUT, 'not', 'no', 'without', 'never', 'off', 'none', 'nicht', 'kein', 'keine', 'keinen', 'keinem', 'keiner', 'ohne',
  'pas', 'ne', 'sans', 'aucun', 'aucune', 'sin', 'ningún', 'ninguna', 'ninguno', 'non', 'senza', 'nessun', 'nessuna', 'nessuno', 'değil', 'yok', 'olmadan', 'hariç',
  '\u0646\u06cc\u0633\u062a', '\u0646\u0634\u062f', '\u0646\u0634\u062f\u0647', '\u0646\u062f\u0627\u0631\u062f', '\u0646\u062f\u0627\u0634\u062a', '\u0628\u062f\u0648\u0646', '\u0646\u06a9\u0631\u062f\u0645', '\u0646\u0645\u06cc \u0634\u0648\u062f', '\u0644\u064a\u0633', '\u0644\u064a\u0633\u062a', '\u0644\u0645', '\u0644\u0627', '\u0628\u062f\u0648\u0646', '\u062f\u0648\u0646', '\u063a\u064a\u0631'],
[...TAKEN_OUT_CJK, '未', '没有', '沒有', '没', '不', '无', '無', 'ない', 'ません', 'なし'].map((w) => fold(w)));
// English and Turkish say "not" inside the verb: isn't, eklenmedi, seçilmemiş
const NOT_INSIDE = /n't(?![\p{L}])|\p{L}{2,}(?:medi|madi|memis|mamis|memiş|mamiş|medim|madim)(?![\p{L}])/u;
// in front of the name of an extra: says nothing about which one
const PLAIN = new Set(['add', 'adds', 'added', 'with', 'extra', 'extras', 'option', 'optional', 'addon', 'include', 'includes', 'included', 'your', 'plus', 'zusatz', 'zusatzoption', 'erweiterung', 'hinzufügen', 'inklusive',
  'ajouter', 'supplément', 'avec', 'añadir', 'complemento', 'opción', 'aggiungi', 'aggiunta', 'opzione', 'ekle', 'eklenti', 'seçenek', '\u0627\u0641\u0632\u0648\u0646\u0647', '\u0627\u0636\u0627\u0641\u0647', '\u0627\u0641\u0632\u0648\u062f\u0646', '\u06af\u0632\u06cc\u0646\u0647', '\u0625\u0636\u0627\u0641\u0629', '\u062e\u064a\u0627\u0631'].map((w) => fold(w)));
const CJK_SIGN = /[぀-ヿ㐀-鿿]/;

// the words by which an answer names an extra: its name, in front of the price and the explanation
function nameWords(label) {
  const pick = (text) => fold(text).split(/[^\p{L}\p{N}]+/u).filter((w) => (w.length >= 4 || (w.length >= 2 && CJK_SIGN.test(w))) && !/^\d+$/.test(w) && !PLAIN.has(w) && !periodsIn(w).size && !MONEY.test(w));
  const head = pick(String(label || '').split(/[([{–—:,+|•·\d]|\s-\s/u)[0]);
  if (head.length) return head.slice(0, 3);
  const all = pick(label);
  return all.length ? all.slice(0, 3) : [fold(label)].filter(Boolean);
}
// The answer lists the extra, and neither that sentence says "not", "without" or "removed" nor the next one "removed".
function saysIncluded(answer, label) {
  const names = nameWords(label);
  if (!names.length) return false;
  const all = sentences(answer).map((p) => fold(p)).filter(Boolean);
  return all.some((f, k) => names.some((w) => f.includes(w)) && !NOT_IN.test(f) && !NOT_INSIDE.test(f) && !(all[k + 1] && REMOVED.test(all[k + 1])));
}

// One task: what the pages showed, and what the task did.
function createBasket() {
  const first = new Map(); // tick -> was it ticked when first seen
  const touched = new Set(); // ticks StarkLLM clicked itself
  const told = new Set();
  const sentWith = []; // labels of steps that send something, done with the user's yes
  const last = new Map(); // tick -> how it was last seen on a page with prices
  const keyOf = (url, e) => `${hostOf(url)}|${e.role}|${fold(e.label)}`;
  // ticked by the page itself and still ticked, on a page with prices
  const preTicked = (snap) => (!moneyPage(snap) ? [] : (snap.elements || []).filter((e) => isTick(e) && e.checked === true && !e.consent && !e.search && e.label
    && first.get(keyOf(snap.url, e)) === true && !touched.has(keyOf(snap.url, e))));
  // Extras that are not in the basket: not ticked when last seen, and either the page had ticked them itself or they have
  // a price. One that is no longer on the page counts only while the page does not name it (a summary may list it).
  const notIn = (snap) => {
    const here = new Set(((snap && snap.elements) || []).filter(isTick).map((e) => keyOf(snap.url, e)));
    const page = fold(`${(snap && snap.text) || ''}`);
    const out = [];
    for (const [k, x] of last) {
      if (x.checked || !(first.get(k) === true || x.priced)) continue;
      if (!here.has(k) && nameWords(x.label).some((w) => page.includes(w))) continue;
      out.push({ ...x, own: first.get(k) === true });
    }
    return out;
  };
  return {
    // each look at a page; returns a note for the model about extras the page ticked itself, once per extra
    see(snap, userWasThere = false) {
      if (!snap) return '';
      const money = moneyPage(snap);
      for (const e of snap.elements || []) {
        if (!isTick(e) || e.checked === undefined) continue;
        const k = keyOf(snap.url, e);
        // what is ticked after the user worked in the window may be the user's own choice
        if (!first.has(k)) first.set(k, userWasThere ? false : e.checked === true);
        if (money && e.label && !e.consent && !e.search) last.set(k, { label: e.label, checked: e.checked === true, priced: Boolean(e.price || e.nearPrice || MONEY.test(e.label)), url: snap.url });
      }
      const fresh = preTicked(snap).filter((e) => !told.has(keyOf(snap.url, e)));
      for (const e of fresh) told.add(keyOf(snap.url, e));
      if (!fresh.length) return '';
      return `The page itself has ticked ${fresh.map((e) => `[${e.i}] "${short(e.label, 60)}"`).join(', ')}: neither you nor the user chose that. `
        + 'If the task does not ask for it, untick it (click it). In your answer, say for each of them whether it is still ticked.';
    },
    clicked(url, e) { if (e && isTick(e)) touched.add(keyOf(url, e)); },
    sent(label) { const l = short(label, 60); if (l && !sentWith.includes(l)) sentWith.push(l); },
    sentWith: () => sentWith.slice(),
    // a line for every prompt: what the task itself knows about sending
    known(userWasThere, snap) {
      // an extra the page had ticked and that is not ticked any more: the answer may not list it as part of the basket
      const out = notIn(snap).filter((x) => x.own).map((x) => `"${short(x.label, 60)}"`).slice(0, 5);
      const gone = out.length ? `StarkLLM itself knows: ${out.join(', ')} is NOT ticked on the page any more, so it is not in the basket. Never list it as part of the basket or of the price.` : '';
      if (sentWith.length) return `StarkLLM itself knows: in this task a step that sends something was done with the user's yes (${sentWith.map((l) => `"${l}"`).join(', ')}). Never say that nothing was sent, submitted or ordered.${gone ? ` ${gone}` : ''}`;
      if (userWasThere) return `StarkLLM itself knows: the user worked in the window during this task. You do not know what the user sent there: never say that nothing was sent, submitted or ordered.${gone ? ` ${gone}` : ''}`;
      return gone;
    },
    // Before the answer is given. -> {note: what the model is told for one more try ('' = nothing to correct),
    //   facts: what the app shows under the answer if the answer stays as it is}
    check(answer, snap, { userWasThere = false } = {}) {
      const facts = {};
      const notes = [];
      const period = chosenPeriod(snap);
      const named = periodsIn(answer);
      if (period && named.size && ![...named].some((k) => period.kinds.has(k))) {
        facts.period = period.shown;
        notes.push(`Your answer names a billing period that the page does not show as chosen. The page shows: ${period.shown.map((s) => `"${s}"`).join(', ')}. Give the billing period exactly as the page shows it, never another one.`);
      }
      const extras = snap ? preTicked(snap).filter((e) => !fold(answer).includes(fold(e.label))) : [];
      if (extras.length) {
        facts.extras = extras.map((e) => short(e.label, 60)).slice(0, 5);
        notes.push(`The page itself has ticked ${extras.map((e) => `[${e.i}] "${short(e.label, 60)}"`).join(', ')} and it is still ticked. Untick it now if the task does not ask for it; otherwise name it in your answer with exactly these words and say that it is still ticked.`);
      }
      if (saysNothingSent(answer) && (sentWith.length || userWasThere)) {
        notes.push(sentWith.length ? `Your answer says that nothing was sent, but in this task ${sentWith.map((l) => `"${l}"`).join(', ')} was done with the user's yes. Say what was done.`
          : 'Your answer says that nothing was sent, but the user worked in the window and you do not know what the user sent there. Say only what you did and what you see.');
        if (!sentWith.length) facts.sent = 'unknown';
      }
      // what was sent with the user's yes is always said, whatever the answer says
      if (sentWith.length) facts.sent = sentWith.slice(0, 5);
      // an extra that is not ticked, listed by the answer as part of the basket
      const absent = notIn(snap).filter((x) => saysIncluded(answer, x.label));
      if (absent.length) {
        facts.notIn = absent.map((x) => short(x.label, 60)).slice(0, 5);
        notes.push(`Your answer lists ${absent.map((x) => `"${short(x.label, 60)}"`).join(', ')} as part of the basket, but on the page it is NOT ticked: it is not in the basket and not in the price. Say that it is not included, or leave it out.`);
      }
      // "nothing was sent" is not left in an answer of a task that sent something, or in which the user worked in the window
      const text = sentWith.length || userWasThere ? withoutNothingSent(answer) : String(answer || '');
      return { note: notes.join(' '), facts, answer: text };
    },
  };
}

// The text a click will send, for the question to the user: the fields of the page that hold text. What StarkLLM typed in
// this task is shown in full (the page reader gives only the start of a value); what the user typed stays "filled".
// A list sends the option that is chosen in it; change: {i, value}, the choice this step makes in a list (the page
// sends it by itself, before the page reader sees it).
function willSend(snap, mine = [], change = null) {
  const out = [];
  let changed = null;
  for (const e of (snap && snap.elements) || []) {
    if (change && e.i === change.i) { changed = { label: short(e.label, 60), value: short(change.value, 200) }; out.push(changed); continue; }
    if (e.role === 'select' && !e.search) { if (e.value) out.push({ label: short(e.label, 60), value: short(e.value, 200) }); continue; }
    if (!['textbox', 'searchbox', 'combobox'].includes(e.role) || e.search) continue;
    if (e.filled) { out.push({ label: short(e.label, 60), filled: true }); continue; }
    if (!e.value) continue;
    const start = String(e.value).replace(/…$/, '').replace(/\s+/g, ' ').trim();
    const whole = [...mine].reverse().find((m) => String(m).replace(/\s+/g, ' ').trim().startsWith(start));
    out.push({ label: short(e.label, 60), value: String(whole !== undefined ? whole : e.value).slice(0, 2000) });
  }
  if (changed && out.indexOf(changed) >= 8) { out.splice(out.indexOf(changed), 1); out.unshift(changed); }
  return out.slice(0, 8);
}

// the option of a list that a choice by words takes, as the page finds it (webtask-page.js, choose)
function optionOf(el, option) {
  const want = String(option || '').replace(/\s+/g, ' ').trim().toLowerCase();
  const options = ((el && el.options) || []).map((o) => String(o));
  return options.find((o) => o.toLowerCase() === want) || (want && options.find((o) => o.toLowerCase().includes(want))) || short(option, 80);
}

module.exports = { sentences, createBasket, periodsIn, chosenPeriod, saysNothingSent, withoutNothingSent, saysIncluded, willSend, optionOf, moneyPage };
