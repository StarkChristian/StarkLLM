// Web tasks: an answer of the user that gives nothing (moved here from webtask-checks.js, 19 Dec 2026). No Electron here.
//  * doesNotKnow: "I don't know", "any of them": the same question is not asked again;
//  * lacks: the user does not have or know the value, or gives it later ("not on me", "not by heart", "later"): nothing is
//    made up for it, and an honest end is taken as it is (webtask-sources.js, MSI round 12, W14);
//  * saysNo, declines: a plain "No", or one of these.
// "No objection" and "no problem" are none of them, though they have the same small words.
const { fold } = require('./webtask-words');

const word = (list) => new RegExp(`(?<![\\p{L}\\p{N}])(?:${list.join('|')})(?![\\p{L}\\p{N}])`, 'u');

// ── "I don't know" ──
const UNKNOWN = word([
  "i don'?t know", 'i do not know', 'no idea', 'not sure', 'unknown', "don'?t know", 'dunno', 'weiß (?:ich )?nicht', 'weiss (?:ich )?nicht', 'keine ahnung', 'unbekannt', 'nicht bekannt',
  'no (?:lo )?s[ée]', 'ni idea', 'desconocido', 'je ne sais pas', 'aucune id[ée]e', 'inconnu', 'non (?:lo )?so', 'boh', 'sconosciut[oa]', 'bilmiyorum', 'bilmem', 'fikrim yok', 'bilinmiyor',
  'no more information', 'i have no more information', 'no other information', 'no preference', "doesn'?t matter", 'does not matter', 'any of them', 'egal', 'keine weiteren (?:infos|informationen|angaben)', 'keine pr[\u00e4a]ferenz', 'beliebig', 'no tengo m[\u00e1a]s informaci[\u00f3o]n', 'da igual', 'cualquiera', 'peu importe', "n'importe lequel", 'non ho altre informazioni', 'qualsiasi', 'fark etmez', 'farketmez', '\u0644\u0627 \u064a\u0647\u0645', '\u0641\u0631\u0642\u06cc \u0646\u0645\u06cc \u06a9\u0646\u062f', '\u0641\u0631\u0642\u06cc \u0646\u0645\u06cc\u06a9\u0646\u062f',
  '\u0644\u0627 \u0627\u0639\u0631\u0641', '\u0644\u0627 \u0623\u0639\u0631\u0641', '\u063a\u064a\u0631 \u0645\u0639\u0631\u0648\u0641', '\u0646\u0645\u064a \u062f\u0627\u0646\u0645', '\u0646\u0645\u064a\u062f\u0627\u0646\u0645', '\u0646\u0627\u0645\u0639\u0644\u0648\u0645', // ar, fa
].map((x) => fold(x)));
const UNKNOWN_CJK = /不知道|不清楚|わかりません|分かりません|知りません|不明|没有更多信息|没有其他信息|没有更多|都可以|随便|无所谓|どちらでも|特にありません|情報はありません/;
const doesNotKnow = (text) => { const s = String(text || '').trim(); return Boolean(s) && s.length <= 80 && (UNKNOWN.test(fold(s)) || UNKNOWN_CJK.test(s)); };

// ── "no objection", "no problem" ──
// It has the small words of a no or of not having ("no", "I have no", "\u0644\u064a\u0633 \u0644\u062f\u064a", "没有") and says the opposite. The part of the
// answer that says it is left out; what is left is judged ("No problem, but I don't have it with me" lacks the value).
const NO_OBJECTION = new RegExp([
  "(?<![\\p{l}])(?:no|any|zero|not an?|isn't an?) (?:[^ ]+ )?(?:problems?|objections?|issues?|concerns?)(?![\\p{l}])", "no worries", "(?:don't|do not|dont) mind", "(?:doesn't|does not) bother me",
  "(?<![\\p{l}])kein(?:e|en|erlei)? (?:[^ ]+ )?(?:probleme?|einw[aä]nde?|bedenken|einspruch|thema)", "einw[aä]nde habe ich (?:keine|nicht)", "nichts dagegen", "macht (?:mir )?nichts", "nicht schlimm",
  "(?:ning[uú]n|no hay|no tengo|no veo|no es) (?:ning[uú]n[oa]? |un )?(?:problemas?|inconvenientes?|objeci[oó]n(?:es)?|reparos?)", "sin problemas?", "no me (?:importa|molesta)",
  "(?:pas|aucune?) (?:de |d'|un )?(?:[^ ]+ )?(?:probl[eè]mes?|objections?|soucis?|inconv[eé]nients?)", "sans (?:probl[eè]me|souci)", "ne me d[eé]range pas",
  "(?:nessun[ao']?|non ho|non c'?[eè]|non ci sono|non vedo) ?(?:alcun[ao]? |nessun[ao]? |un )?(?:problem[ai]|obiezion[ei]|inconvenient[ei])", "senza problemi", "non mi (?:dispiace|disturba)",
  "(?:sorun|problem|itiraz|sakinca|mahzur)[^ ]* (?:[^ ]+ )?(?:yok|değil|olmaz)",
  "\u0645\u0627\u0646\u0639", "\u0627\u0639\u062a\u0631\u0627\u0636", "\u0645\u0634\u0643\u0644", "\u0645\u062e\u0627\u0644\u0641\u062a", "\u0644\u0627 \u0628\u0627\u0633", "\u0627\u0634\u0643\u0627\u0644",
  "(?:没有?|沒有?|無|无)(?:任何|什么|什麼|啥)?(?:问题|問題|意见|意見|异议|異議|关系|關係)", "不介意", "不反对", "不反對", "不要[紧緊]", "没事",
  "(?:問題|異論|異議|反対)(?:は|も)?(?:あり|ござい|ない|無|なし|なく)", "構いません", "かまいません", "大丈夫",
].map((x) => fold(x).replace(/\\p\{l\}/g, '\\p{L}')).join('|'), 'u');
const PARTS = /[,.;:!?\n\u060c\u061b\u061f、。，；！？]|(?<![\p{L}])(?:but|however|aber|doch|pero|mais|ma|però|ama|fakat|\u0644\u0643\u0646|\u0648\u0644\u0643\u0646|\u0648\u0644\u06cc|\u0627\u0645\u0627)(?![\p{L}])|但是|不过|不過|でも|ですが/u;
const withoutObjection = (text) => (NO_OBJECTION.test(fold(text)) ? String(text).split(PARTS).filter((x) => x.trim() && !NO_OBJECTION.test(fold(x))).join(', ').trim() : String(text || '').trim());

// An answer that says no ("Nein", "No, thanks", "Hayır")
const NO = word(['no', 'nope', 'nein', 'non', 'nee', 'hay[ıi]r', 'yok', '\u0644\u0627', '\u0646\u0647', '\u062e\u064a\u0631'].map((x) => fold(x)));
const saysNo = (text) => { const s = withoutObjection(text); return NO.test(fold(s).split(/[,.!;]/)[0]) || /^(?:不|いいえ|いや)/.test(s); };

// An answer that declines to give what was asked: "I don't know", a "No", or "I don't have it at hand right now." / "I have
// no further information." (MSI round 12, W14: neither was taken as a decline, and the model typed an invented number)
const DONT_HAVE = word([
  "(?:i )?(?:don'?t|do not|didn'?t|haven'?t|have not|can'?t|cannot) (?:have|got|find|give|provide|remember|recall)", 'not (?:at|on|to) hand', 'no (?:further|more|other) (?:info|information|details|data)',
  'nothing (?:more|else|further)', "(?:hab|habe) (?:ich )?(?:sie |ihn |es |die |den |das )?(?:leider |gerade |grad |jetzt |im moment )*(?:nicht|keine?n?)", 'nicht (?:zur|bei der) hand', 'keine (?:weiteren |anderen )?(?:informationen|angaben|daten)',
  'kann ich nicht (?:sagen|angeben|geben)', 'no (?:la |lo |le )?tengo', 'no (?:la |lo )?s[ée]', "je ne l'?ai pas", "je n'?ai pas", 'pas sous la main', "non (?:ce l'?ho|l'?ho|ho)", "non (?:lo )?so",
  '(?:elimde|bende) (?:[^ ]+ )?yok', 'n[ãa]o (?:o |a )?(?:tenho|sei)', '\u0443 \u043c\u0435\u043d\u044f (?:\u0435\u0433\u043e |\u0435\u0451 |\u0435\u0435 )?\u043d\u0435\u0442', '\u043d\u0435 \u0437\u043d\u0430\u044e',
  '\u0644\u064a\u0633 \u0644\u062f\u064a', '\u0644\u0627 (?:\u0623|\u0627)\u0645\u0644\u0643', '\u0645\u0627 \u0639\u0646\u062f\u064a', // ar
  // "I don't have it with me now", "I don't know it", "I don't remember it" (MSI 18 Dec 2026, ar W14: asked again after the first)
  '(?:\u0644\u064a\u0633|\u0644\u064a\u0633\u062a|\u0645\u0627|\u0644\u0627 \u064a\u0648\u062c\u062f) (?:\u0647\u0648 |\u0627\u0644\u0631\u0642\u0645 )?(?:\u0645\u0639\u064a|\u0639\u0646\u062f\u064a|\u0644\u062f\u064a|\u0628\u062d\u0648\u0632\u062a\u064a)', '\u0644\u0627 (?:\u0623\u0639\u0631\u0641|\u0623\u062a\u0630\u0643\u0631|\u0623\u0630\u0643\u0631)(?:\u0647|\u0647\u0627)?',
  '\u0646\u062f\u0627\u0631\u0645', '\u0646\u0645\u06cc \u062f\u0627\u0646\u0645', '\u0647\u0645\u0631\u0627\u0647\u0645 \u0646\u06cc\u0633\u062a', '\u06cc\u0627\u062f\u0645 \u0646\u06cc\u0633\u062a', // fa
  '\u092e\u0947\u0930\u0947 \u092a\u093e\u0938 (?:\u092f\u0939 |\u0935\u0939 )?\u0928\u0939\u0940\u0902', '\u092a\u0924\u093e \u0928\u0939\u0940\u0902', // hi
  // everyday ways to say it, MSI 18 Dec 2026 follow-up: not on me, not by heart, forgotten, left at home
  "(?:don'?t|do not|haven'?t|have not) (?:currently |actually |really |even |yet )(?:have|got|know)", "not (?:with|on) me", "(?:not|n't) (?:[^ ]+ ){0,3}(?:by heart|off the top of my head|from memory)", "i(?:'ve| have)? forgot(?:ten)?", "no clue", "left it at (?:home|work)", "it(?:'s| is) at (?:home|work)", "(?:have|need) to look (?:it|that) up",
  "nicht (?:dabei|auswendig|parat|griffbereit|bei mir|im kopf)", "(?:hab|habe) (?:ich )?(?:[^ ]+ ){0,4}(?:vergessen|zu hause|zuhause)", "wei(?:ß|ss) ich (?:[^ ]+ ){0,2}nicht", "muss ich (?:erst )?nach(?:schauen|sehen|gucken)", "(?:f[aä]llt|f[aä]llt es|f[aä]llt sie) mir (?:gerade |jetzt )?nicht ein", "(?:kenne|wei[sß]s?) (?:ich )?(?:sie |ihn |es |die |den |das )(?:[^ ]+ ){0,2}nicht",
  "no (?:la |lo |me la |me lo )?(?:llevo|traigo|recuerdo|conozco|acuerdo)", "no me (?:la |lo )?(?:s[eé]|acuerdo)", "no (?:[^ ]+ ){0,4}(?:de memoria|encima|a mano|conmigo)", "(?:me |se me |lo |la )(?:la |lo )?(?:he olvidado|olvid[eéoó])",
  "(?:je )?(?:ne )?(?:l'|la |le |les )?(?:ai|connais|sais|retrouve) (?:[^ ]+ )?(?:pas|plus)", "pas (?:[^ ]+ )?(?:sur moi|avec moi|en t[eê]te|par c(?:oe|œ)ur)", "(?:m'en|me) (?:souviens|rappelle) (?:plus|pas)", "(?:l'ai|j'ai) oubli[eé]e?s?",
  "non (?:lo |la |li |le |me lo |me la |mi )?(?:ricordo|conosco|trovo)", "non (?:ce )?l'?ho", "non (?:[^ ]+ ){0,4}(?:con me|a memoria|a portata di mano|sottomano)", "non (?:la |lo )(?:so)", "(?:lo |la )?devo cercar(?:e|lo|la)", "(?:l'ho|ho) dimenticat[oa]",
  "(?:yanimda|elimde|bende|ezberimde|aklimda) (?:[^ ]+ )?(?:yok|değil)", "hatirlam[ıi]yorum", "bakmam (?:laz[ıi]m|gerek)", "(?:unuttum|hatirlayam[ıi]yorum)",
  "(?:\u0645\u0627|\u0645\u0634|\u0645\u0648|\u0644\u064a\u0633|\u0644\u064a\u0633\u062a) (?:[^ ]+ )?(?:\u0645\u0639\u064a|\u0628\u062d\u0648\u0632\u062a\u064a|\u0639\u0646\u062f\u064a|\u0644\u062f\u064a)", "\u0644\u0627 (?:\u0623\u062d\u0641\u0638\u0647|\u0623\u062d\u0641\u0638\u0647\u0627|\u0623\u062d\u0641\u0638)", "\u0646\u0633\u064a\u062a(?:\u0647|\u0647\u0627)?", "\u0644\u0627 \u0623\u0639\u0631\u0641(?:\u0647|\u0647\u0627)? \u0639\u0646 \u0638\u0647\u0631 \u0642\u0644\u0628",
  "(?:\u062d\u0641\u0638|\u062f\u0645 \u062f\u0633\u062a\u0645|\u067e\u06cc\u0634\u0645|\u062f\u0633\u062a\u0645) (?:\u0646\u06cc\u0633\u062a\u0645|\u0646\u06cc\u0633\u062a)", "\u06cc\u0627\u062f\u0645 (?:\u0646\u0645\u06cc ?\u0622\u06cc\u062f|\u0646\u0645\u06cc\u0627\u062f|\u0646\u0645\u06cc \u0622\u062f|\u0631\u0641\u062a\u0647)", "\u0627\u0632 \u062d\u0641\u0638 \u0646\u0645\u06cc ?\u062f\u0627\u0646\u0645", "\u0646\u062f\u0627\u0631\u0645\u0634", "\u0647\u0645\u0631\u0627\u0647 \u0646\u062f\u0627\u0631\u0645",
].map((x) => fold(x)));
const DONT_HAVE_CJK = /没有|沒有|没带|沒帶|持っていません|持ってない|手元にない|手元にありません|わかりません|分かりません|不在(?:身边|身邊|手边|手邊|我这|我這)|(?:身上|手边|手邊|手头|手頭)没|[记記]不(?:住|得|清|起来)|不[记記]得|背不(?:出|下)|忘[了记記]|想不起|覚えて(?:い)?(?:ません|ない)|忘れ(?:ました|た)|暗記して(?:い)?(?:ません|ない)|手元に(?:は)?(?:ありません|ない|ございません)|持って(?:きて)?(?:い)?(?:ません|ない)|持ち合わせて|家に(?:置い|忘れ|あり)|わからない|分からない|思い出せ/;
// "Later", "I'll give it later", "not now": only as the whole answer ("Later in the day, at 18:00" is a choice)
const POLITE = word(['please', 'sorry', 'thanks', 'thank you', 'ok(?:ay)?', 'bitte', 'danke', 'leider', 'por favor', 'gracias', 'lo siento', 'perd[oó]n', "s'il (?:vous|te) pla[iî]t", 'merci', 'd[eé]sol[eé]e?', 'per favore', 'grazie', 'scusi', 'mi dispiace',
  'l[uü]tfen', 'teşekk[uü]rler', 'maalesef', '\u0645\u0646 \u0641\u0636\u0644\u0643', '\u0634\u0643\u0631\u0627', '\u0622\u0633\u0641', '\u0639\u0630\u0631\u0627', '\u0644\u0637\u0641\u0627', '\u0645\u0645\u0646\u0648\u0646', '\u0628\u0628\u062e\u0634\u06cc\u062f'].map((x) => fold(x)));
const LATER = new RegExp(`^(?:${[
  "(?:(?:maybe|perhaps|i'?ll|i will|i can|can i|let me|do|give|send|add|enter|provide|tell|fill|look|check|get|it|that|this|you|them|in|up|to|the number) ?)*(?:later(?: on)?|another time|some other time)", "not (?:(?:right )?now|at the moment)",
  "(?:(?:vielleicht|erst|lieber|das|es|sie|ich|mache?|gebe?|reiche?|trage?|sage?|schicke?|liefere?|ihnen|dir|die nummer) ?)*sp[aä]ter(?: nach| ein| an| dann)?", "(?:(?:das|es|sie|ich|die nummer) ?)*(?:reiche?|liefere?|trage?) (?:ich )?(?:(?:das|es|sie|die nummer) )?(?:sp[aä]ter )?nach", "(?:jetzt (?:gerade )?nicht|(?:gerade|im moment) nicht|nicht jetzt|ein andermal)",
  "(?:(?:quiz[aá]s?|tal vez|mejor|se|te|lo|la|doy|dar[eé]|digo|dir[eé]|env[ií]o|enviar[eé]) ?)*(?:m[aá]s tarde|luego|despu[eé]s|en otro momento)", "ahora (?:mismo )?no",
  "(?:(?:peut-[eê]tre|je|vous|te|le|la|l'|donnerai|dirai|enverrai|ferai) ?)*(?:plus tard|une autre fois)", "pas (?:maintenant|tout de suite)",
  "(?:(?:forse|magari|glielo|gliela|te|lo|la|do|dar[oò]|dico|dir[oò]|mando|invio) ?)*(?:pi[uù] tardi|dopo|in seguito|un'altra volta)", "(?:non (?:adesso|ora)|adesso no|ora no)",
  "(?:belki )?(?:daha )?sonra(?: (?:veririm|s[oö]ylerim|g[oö]nderirim|girerim|yazar[ıi]m|bakar[ıi]m|verece[gğ]im))?", "[sş]imdi (?:de[gğ]il|olmaz)",
  "(?:(?:我|再|等|会|會|可以|那就|还是|還是|先) ?)*(?:以后|以後|之后|之後|稍后|稍後|晚点|晚點|晚些时候|待会儿?|等会儿?|等一下|回头|改天|过后)(?:再|我|来|來|告诉|告訴|给|給|你|您|说|說|填|补|補|提供|发|發|吧)*", "(?:现在|現在)(?:不行|不方便|没空)",
  "(?:また)?(?:後|あと|のち|後ほど|のちほど)(?:で|ほど)?(?:に(?:します|して))?(?:お知らせします|連絡します|伝えます|入力します|教えます|します|お願いします|ね)?", "今は(?:無理|できません|ちょっと|結構)(?:です)?", "また今度",
  "(?:(?:\u0631\u0628\u0645\u0627|\u0633\u0648\u0641|\u0633\u0623\u0639\u0637\u064a\u0643|\u0633\u0623\u0631\u0633\u0644\u0647|\u0633\u0623\u0639\u0637\u064a\u0647|\u0623\u0639\u0637\u064a\u0643|\u0625\u064a\u0627\u0647|\u0644\u0643) ?)*(?:\u0644\u0627\u062d\u0642\u0627|\u0641\u064a\u0645\u0627 \u0628\u0639\u062f|\u0641\u064a \u0648\u0642\u062a \u0644\u0627\u062d\u0642|\u0628\u0639\u062f\u064a\u0646)", "\u0644\u064a\u0633 \u0627\u0644\u0622\u0646",
  "(?:(?:\u0634\u0627\u06cc\u062f|\u0622\u0646 \u0631\u0627|\u0627\u0648\u0646 \u0631\u0648|\u0627\u06cc\u0646 \u0631\u0627) ?)*\u0628\u0639\u062f\u0627(?: (?:\u0645\u06cc ?\u06af\u0648\u06cc\u0645|\u0645\u06cc\u06af\u0645|\u0645\u06cc ?\u062f\u0647\u0645|\u0645\u06cc\u062f\u0645|\u0645\u06cc ?\u0641\u0631\u0633\u062a\u0645|\u0648\u0627\u0631\u062f \u0645\u06cc ?\u06a9\u0646\u0645))?", "\u0627\u0644\u0627\u0646 \u0646\u0647",
].map((x) => fold(x)).join('|')})$`, 'u');
const saysLater = (text) => LATER.test(fold(fold(text).replace(new RegExp(POLITE, 'gu'), ' ').replace(/[,.;:!?\u060c\u061b\u061f、。，！？…]+/gu, ' ')));
// lacks: the user does not have or know the value, or gives it later; declines: that, or a plain "No"
const lacks = (text) => {
  const s = withoutObjection(text);
  return Boolean(s) && s.length <= 160 && (doesNotKnow(s) || DONT_HAVE.test(fold(s)) || DONT_HAVE_CJK.test(s) || saysLater(s));
};
const declines = (text) => lacks(text) || saysNo(text);

module.exports = { doesNotKnow, saysNo, lacks, declines };
