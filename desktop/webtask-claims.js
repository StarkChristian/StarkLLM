// Web tasks: what the answer says about a site must have been on a page (MSI 18 Dec 2026, zh W17: the search had stayed a
// round trip without a return date, and the answer said that flights for that date were not open yet). Three claims:
//  * notopen: "not open for booking yet", "not on sale yet";
//  * soldout: "sold out", "fully booked";
//  * none: "there are no flights". "I found no flights" is about the search, not about the site, and is fine.
// judge: such a claim that no page made goes back to the model once; honest: what stays is taken out, and a line of the app
// says why. In any of the ten languages: a German page backs a Chinese answer. No Electron here.
const { fold } = require('./webtask-words');
const { sentences } = require('./webtask-basket');
const { unseenClaimText } = require('./webtask-texts');

// folded text (webtask-words.js); no capital letters in a pattern (fold), so "[^ ]+" and not "\S+"
const any = (list) => new RegExp(list.map((x) => fold(x)).join('|'), 'u');

const NOT_YET = any([
  "(?:not|n't) yet (?:been |be )?(?:open|bookable|available|released|on sale|published|loaded)", "(?:not|n't) (?:been |be )?(?:open(?:ed)?|bookable|available|released|on sale|published|loaded)(?: for (?:booking|sale|reservations?))? yet", "yet to (?:open|be released|go on sale)", "too far (?:in (?:the )?(?:future|advance)|ahead)",
  "noch nicht (?:[^ ]+ ){0,3}?(?:ge[oö]ffnet|offen|buchbar|verf[uü]gbar|frei(?:gegeben|geschaltet)|ver[oö]ffentlicht|erh[aä]ltlich|im verkauf|er[oö]ffnet|gestartet)", "zu weit in der zukunft",
  "(?:todav[ií]a|a[uú]n) no (?:[^ ]+ ){0,3}?(?:abiert|abre|disponib|publicad|a la venta|puede)", "no (?:[^ ]+ ){0,3}?(?:abiert|disponib|publicad|a la venta)[^ ]* (?:todav[ií]a|a[uú]n)",
  "pas encore (?:[^ ]+ ){0,3}?(?:ouvert|disponib|publi|r[eé]servab|en vente)", "(?:non (?:[^ ]+ ){0,2}?ancora|ancora non) (?:[^ ]+ ){0,3}?(?:apert|disponibil|pubblicat|prenotabil|in vendita)",
  "hen[uü]z (?:[^ ]+ ){0,4}?(?:a[cç]ilma|sati[sş]a|sati[sş]ta de|yay[iı]nlanma|mevcut de|m[uü]sait de)",
  "(?:尚未|还未|還未|还没|還沒|暂未|暫未)(?:有)?(?:正式|全面|开始|開始)?(?:开放|開放|开售|開售|发售|發售|发布|發布|公布|放出|上线|上線|销售|銷售|预订|預訂)", "まだ[^。]{0,14}(?:開始|公開|販売|発売|予約|受付|発表)[^。]{0,12}(?:いません|いない|ません|ない|前)", "(?:販売|発売|予約|受付)開始前",
  "(?:\u0644\u0645|\u0644\u0627|\u063a\u064a\u0631|\u0644\u064a\u0633\u062a?) [^.]{0,40}(?:\u062a\u0641\u062a\u062d|\u064a\u0641\u062a\u062d|\u0641\u062a\u062d|\u0645\u0641\u062a\u0648\u062d|\u0645\u062a\u0627\u062d|\u062a\u062a\u0648\u0641\u0631|\u0645\u062a\u0648\u0641\u0631|\u062a\u0637\u0631\u062d|\u0637\u0631\u062d|\u062a\u0635\u062f\u0631|\u0646\u0634\u0631)[^.]{0,20}\u0628\u0639\u062f(?![\u0627-\u064a])", "\u0647\u0646\u0648\u0632 [^.]{0,40}(?:\u0628\u0627\u0632|\u0639\u0631\u0636\u0647|\u0645\u0646\u062a\u0634\u0631|\u0634\u0631\u0648\u0639|\u0641\u0639\u0627\u0644|\u0645\u0648\u062c\u0648\u062f|\u0642\u0627\u0628\u0644 \u0631\u0632\u0631\u0648)[^.]{0,12}(?:\u0646\u0634\u062f\u0647|\u0646\u06cc\u0633\u062a|\u0646\u0645\u06cc)",
]);
// "the shop is not open yet (opens at 10)" follows from opening hours: only what is booked or sold counts
const BOOKED = any(['flight', 'fare', 'ticket', 'seat', 'booking', 'bookable', 'reserv', 'sale', 'schedule', 'date', 'flug', 'fl[uü]ge', 'buch', 'verkauf', 'termin', 'datum', 'vuelo', 'billete', 'venta', 'fecha', '(?:^|[^a-z])vols?(?![a-z])', 'billet', 'vente', 'prenot', 'bigliett', 'vol[oi](?![a-z])', 'vendita',
  'u[cç]u[sş]', 'bilet', 'rezervasyon', 'sati[sş]', 'tarih', '航班', '机票', '機票', '票', '售', '预订', '預訂', '日期', '航空券', '便', '予約', '販売', '\u0631\u062d\u0644', '\u062a\u0630\u0627\u0643\u0631', '\u062a\u0630\u0643\u0631', '\u062d\u062c\u0632', '\u062a\u0627\u0631\u064a\u062e', '\u067e\u0631\u0648\u0627\u0632', '\u0628\u0644\u06cc\u062a', '\u0628\u0644\u06cc\u0637', '\u0631\u0632\u0631\u0648', '\u062a\u0627\u0631\u06cc\u062e']);
const SOLD_OUT = any(['sold[- ]out', 'fully booked', 'booked up', 'ausverkauft', 'ausgebucht', 'agotad', 'todo vendido', 'sin plazas', '(?:affich[^ ]*|est|sont) (?:d[eé]j[aà] |tous |toutes )?complets?', '[eé]puis[eé]', 'esaurit', 't[uü]kendi', 't[uü]kenmi[sş]', 'tamamen dolu', '售罄', '售完', '卖光', '賣光', '满座', '订满', '訂滿', '売り切れ', '完売', '満席', '満室',
  '\u0646\u0641\u062f', '\u0646\u0641\u0627\u062f', '\u0645\u062d\u062c\u0648\u0632(?:\u0647)? \u0628\u0627\u0644\u0643\u0627\u0645\u0644', '\u062a\u0645\u0627\u0645 \u0634\u062f\u0647', '\u0638\u0631\u0641\u06cc\u062a (?:[^ ]+ )?\u062a\u06a9\u0645\u06cc\u0644', '\u0641\u0631\u0648\u062e\u062a\u0647 \u0634\u062f\u0647']);
const NOT_SOLD = any(["(?:not|n't) (?:yet )?(?:[^ ]+ )?(?:sold|fully)", 'nicht (?:[^ ]+ )?aus(?:verkauft|gebucht)', 'no (?:est[aá]n? |[^ ]+ )?agotad', "pas (?:[^ ]+ )?(?:[eé]puis|complet)", 'non (?:[eè] |sono )?(?:[^ ]+ )?esaurit', '(?:没有?|沒有?|未)(?:售|卖|賣|订满|訂滿|满)', '(?:売り切れ|完売|満席)(?:では|じゃ)', '(?:\u0644\u0645|\u0644\u064a\u0633|\u063a\u064a\u0631) [^.]{0,10}(?:\u0646\u0641\u062f|\u062a\u0646\u0641\u062f|\u0645\u062d\u062c\u0648\u0632)']);
const NO_FLIGHTS = any([
  "(?<![a-z])no (?:available |bookable |scheduled |such )?(?:flights|connections|tickets|seats|fares)", "(?<![a-z])keine (?:verf[uü]gbaren |buchbaren )?(?:fl[uü]ge|flugverbindung|verbindungen|tickets|pl[aä]tze)", "no hay (?:disponibles )?(?:vuelos|billetes|plazas|conexiones)", "(?:pas de|aucun) (?:vols?|billets?|places?)(?![a-z])", "(?:non ci sono|nessun) (?:voli|volo|bigliett[io]|posti|posto)",
  "(?:u[cç]u[sş]|bilet|sefer)(?: [^ ]+)? (?:yok|bulunmuyor|mevcut de[gğ]il)", "(?:没有|沒有|暂无|暫無|无|無)(?:可用|可预订|任何|合适)?的?(?:航班|机票|機票)", "(?:便|航空券|フライト)(?:は|が)(?:ありません|ない|存在しません|運航していません)", "\u0644\u0627 (?:\u062a\u0648\u062c\u062f|\u064a\u0648\u062c\u062f)(?: \u0623\u064a)? (?:\u0631\u062d\u0644\u0627\u062a|\u0631\u062d\u0644\u0629|\u062a\u0630\u0627\u0643\u0631)", "(?:\u067e\u0631\u0648\u0627\u0632|\u0628\u0644\u06cc\u0637|\u0628\u0644\u06cc\u062a)[^ ]* (?:[^ ]+ ){0,4}?(?:\u0648\u062c\u0648\u062f \u0646\u062f\u0627\u0631\u062f|\u0645\u0648\u062c\u0648\u062f \u0646\u06cc\u0633\u062a)",
]);
// about the search itself, or narrower than "none at all" (no direct flights, none under 400): not judged
const OWN_SEARCH = any(['find|found|(?:i|we) (?:see|saw|could)|show(?:n|ed)?', 'gefunden|finden|gesehen|angezeigt', 'encontr|halla|mostr|visto', 'trouv|affich', 'trov|mostrat', 'bulam|bulunama|g[oö]r[uü]nm|g[oö]rmed', '找到|查到|搜到|搜索到|看到|显示|顯示', '見つ|表示', '\u0627\u062c\u062f|\u0627\u0644\u0639\u062b\u0648\u0631|\u064a\u0638\u0647\u0631|\u062a\u0638\u0647\u0631', '\u067e\u06cc\u062f\u0627|\u06cc\u0627\u0641\u062a|\u0646\u0645\u0627\u06cc\u0634|\u0646\u062f\u06cc\u062f\u0645',
  'direct|non-?stop|under|below|cheaper|less than', 'direkt|unter|billiger|g[uü]nstiger', 'directo|sin escalas|menos de|barat', 'sans escale|moins', 'dirett|senza scal|meno', 'do[gğ]rudan|aktarmas[iı]z|alt[iı]nda', '直飞|直飛|低于|以下|便宜', '直行|未満', '\u0645\u0628\u0627\u0634\u0631|\u0627\u0642\u0644 \u0645\u0646|\u0627\u0631\u062e\u0635', '\u0645\u0633\u062a\u0642\u06cc\u0645|\u06a9\u0645\u062a\u0631|\u0627\u0631\u0632\u0627\u0646']);
// what a page writes when nothing is there, or on a slot that is taken (a day whose slots are all taken is "fully booked")
const NOTHING_THERE = any([
  "(?<![a-z])(?:booked|taken|(?<!rights )reserved)(?![a-z])", "belegt|besetzt|vergeben|reserviert", "ocupad|(?<!derechos )reservad", "occupé|complet(?![a-z])|(?<!droits )r[eé]servé", "occupat|prenotat[oi]", "(?<![a-z])dolu(?![a-z])", "已约|已約|已预约|已預約|予約済", "\u0645\u062d\u062c\u0648\u0632|\u0631\u0632\u0631\u0648 \u0634\u062f\u0647|\u067e\u0631 \u0634\u062f\u0647",
  "(?<![a-z])no (?:[^ ]+ ){0,2}?(?:appointments|slots|times|tables|rooms)", "keine (?:[^ ]+ ){0,2}?(?:termine|tische|zeiten|zimmer)",
  "(?<![a-z])no (?:[^ ]+ ){0,3}?(?:flights|results?|matches|trips|options|offers|connections|tickets|seats|availability)", "(?<!\\d)0 (?:results|flights|ergebnisse|treffer|fl[uü]ge)", "not available|unavailable|no longer available|out of stock|none left",
  "(?<![a-z])keine (?:[^ ]+ ){0,2}?(?:fl[uü]ge|ergebnisse|treffer|verbindungen|angebote|tickets|pl[aä]tze|reisen)", "nichts gefunden|nicht (?:mehr )?(?:verf[uü]gbar|lieferbar|vorr[aä]tig|buchbar)", "(?:no hay|no se (?:han )?encontr[^ ]*|ning[uú]n) (?:[^ ]+ ){0,2}?(?:vuelos?|resultados?|billetes?|opciones|plazas)", "no disponible", "(?:aucun|pas de) (?:[^ ]+ )?(?:r[eé]sultat|vol|billet|offre)", "indisponible",
  "(?:nessun|non ci sono) ?(?:[^ ]+ )?(?:risultat|vol[oi]|bigliett|offert)", "non disponibil", "(?:sonu[cç]|u[cç]u[sş]|bilet)[^ ]* (?:yok|bulunamad|bulunmuyor)", "mevcut de[gğ]il|stokta yok", "(?:没有|沒有|暂无|暫無|无|無|未找到|找不到)[^。，]{0,8}(?:航班|结果|結果|机票|機票|选项)", "缺货|缺貨|无货|無貨|约满|已满|不可用", "(?:便|結果|フライト|航空券|空席)[^。]{0,8}(?:ありません|見つかりません)|在庫(?:なし|切れ)|空席なし",
  "\u0644\u0627 \u062a\u0648\u062c\u062f (?:[^ ]+ )?(?:\u0646\u062a\u0627\u0626\u062c|\u0631\u062d\u0644\u0627\u062a|\u062a\u0630\u0627\u0643\u0631)|\u0644\u0645 \u064a\u062a\u0645 \u0627\u0644\u0639\u062b\u0648\u0631|\u063a\u064a\u0631 (?:\u0645\u062a\u0648\u0641\u0631|\u0645\u062a\u0627\u062d)", "(?:\u0646\u062a\u06cc\u062c\u0647|\u067e\u0631\u0648\u0627\u0632|\u0628\u0644\u06cc\u062a|\u0628\u0644\u06cc\u0637)[^ ]* (?:\u06cc\u0627\u0641\u062a|\u067e\u06cc\u062f\u0627|\u0645\u0648\u062c\u0648\u062f) (?:\u0646\u0634\u062f|\u0646\u06cc\u0633\u062a)|\u0646\u0627\u0645\u0648\u062c\u0648\u062f|\u0645\u0648\u062c\u0648\u062f \u0646\u06cc\u0633\u062a",
]);

// the claims of a text as the kinds above; own: an answer (its own words about the search do not count), else a page
function claimsOf(text, own) {
  const t = fold(text);
  const kinds = [];
  if (NOT_YET.test(t) && (!own || BOOKED.test(t))) kinds.push('notopen');
  if (SOLD_OUT.test(t) && !(own && NOT_SOLD.test(t))) kinds.push('soldout');
  if (own ? NO_FLIGHTS.test(t) && !OWN_SEARCH.test(t) : NOTHING_THERE.test(t)) kinds.push('none');
  return kinds;
}

function createClaims() {
  const shown = new Set();
  let told = false;
  // "sold out" is also what a page means by "not available", and the other way round
  const backed = (kind) => shown.has(kind) || (kind !== 'notopen' && (shown.has('none') || shown.has('soldout')));
  const unseen = (answer) => sentences(answer).filter((s) => claimsOf(s, true).some((k) => !backed(k)));
  return {
    read(text) { for (const k of claimsOf(text, false)) shown.add(k); },
    judge(answer) {
      const [first] = told ? [] : unseen(answer);
      if (!first) return '';
      told = true;
      return `Your answer says: "${first.replace(/\s+/g, ' ').trim().slice(0, 160)}". No page of this task said that. Say about a site only what one of its pages said ("not open yet", "sold out", "no flights"). Look again if you can (is the form right: one way or round trip, the dates?), or call finish and say only that you did not get a result, and what the page showed. Never guess the reason.`;
    },
    honest(answer, language) {
      const bad = unseen(answer);
      if (!bad.length) return answer;
      // a row of a table stays: its other cells are facts; the line of the app stands above it
      const rest = sentences(answer).filter((s) => !bad.includes(s) || s.includes('|')).join('').replace(/\n{3,}/g, '\n\n').trim();
      return [unseenClaimText(language), rest].filter(Boolean).join('\n\n');
    },
  };
}

module.exports = { createClaims, claimsOf };
