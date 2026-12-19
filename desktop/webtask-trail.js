// Web tasks: is the task still getting somewhere? (MSI 18 Dec 2026, W17 and W09, a local model.) No Electron here.
//  * dead ends: the same error page came back until all 30 steps were used, and nothing was delivered. The second time a
//    site shows an error page (or a page with nothing on it), StarkLLM leaves it: another site or a search. When that fails
//    too, the model has only "finish" left and says what it found and what not; if it does not, the app ends the task.
//    Six steps in a row that only bring back pages already seen count as such a failure.
//  * one way: the task asks for one way and the form is set to a round trip: told once, and the search waits twice.
//  * shops: a comparison over 3 shops goes on while shops and steps are left, and names each shop with its result.
//  * claims about a site that no page made: webtask-claims.js.
// Nothing here presses, sends or allows anything: it only holds steps back, so the rules of webtask-core.js stay as they are.
const { fold } = require('./webtask-words');
const { pageHash } = require('./webtask-small');
const { isNotFoundPage } = require('./webtask-prompt');
const { isConsentHost } = require('./webtask-yes');
const { plainHost } = require('./webtask-rules');
const { sitesNotOpened, keyOf, SEARCH_HOST, webUrl, short } = require('./webtask-replies');
const { createClaims } = require('./webtask-claims');

const hostOf = (url) => { try { return plainHost(new URL(url).hostname); } catch { return ''; } };
const any = (list) => new RegExp(list.map((x) => fold(x)).join('|'), 'u');

// ── error pages ──
const ERROR = any([
  "something went wrong", "an (?:unexpected |internal )?error (?:has )?occurred", "unexpected error", "access (?:to this page )?(?:has been |is )?denied", "(?:service|server|site|website|page)(?: is)? (?:temporarily |currently )?unavailable", "bad gateway", "gateway time-?out", "internal server error", "too many requests", "(?:request|you have been|you were) blocked", "403 forbidden", "(?:page|site) (?:isn't|is not|could not be|couldn't be|can't be) (?:available|working|loaded|displayed|reached)", "(?:failed|unable) to load", "(?<![a-z])oops", "error (?:code:? )?[45]\\d\\d",
  "etwas (?:ist )?schief ?gelaufen", "ein (?:unerwarteter |interner |technischer )?fehler (?:ist )?(?:aufgetreten|passiert)", "fehler (?:ist )?aufgetreten", "zugriff (?:wurde )?(?:verweigert|gesperrt|blockiert)", "(?:dienst|seite|website) (?:ist )?(?:derzeit |momentan |gerade |vor[uü]bergehend )?nicht (?:verf[uü]gbar|erreichbar)", "nicht geladen werden", "(?<![a-z])hoppla",
  "algo (?:ha salido|sali[oó]|ha ido|fue) mal", "(?:se (?:ha producido|produjo)|ha ocurrido|ocurri[oó]) un (?:error|problema)", "acceso denegado", "servicio (?:temporalmente )?no disponible", "no se (?:ha podido|pudo|puede) cargar",
  "(?:une erreur|un probl[eè]me) (?:s'est produite?|est survenue?)", "quelque chose s'est mal pass", "acc[eè]s refus", "service (?:temporairement |momentan[eé]ment )?indisponible", "n'a pas pu [eê]tre charg", "(?<![a-z])oups",
  "qualcosa [eè] andato storto", "si [eè] verificato un (?:errore|problema)", "accesso negato", "servizio (?:temporaneamente |momentaneamente )?non disponibile", "impossibile caricare",
  "bir [sş]eyler ters gitti", "bir (?:hata|sorun) olu[sş]tu", "eri[sş]im (?:engellendi|reddedildi)", "hizmet (?:[^ ]+ ){0,2}?kullan[iı]lam[iı]yor", "y[uü]klenemedi",
  "出(?:了点|了點|现|現|了)?(?:问题|問題|错|錯)", "(?:发生|發生)(?:了)?(?:错误|錯誤)", "(?:加载|載入|加載)(?:失败|失敗)", "(?:访问|存取)(?:被拒|受限|遭拒)|拒絕存取", "(?:服务|服務)(?:暂时|暫時)?不可用", "(?:无法|無法)(?:加载|載入|访问|显示|顯示)", "系统繁忙|系統繁忙",
  "(?:問題|エラー)が発生", "アクセスが(?:拒否|制限)", "読み込めません|読み込みに失敗|表示できません", "現在ご利用いただけません",
  "\u062d\u062f\u062b(?:\u062a)? (?:\u062e\u0637\u0623|\u0645\u0634\u0643\u0644\u0629)", "(?:\u062a\u0645 \u0631\u0641\u0636|\u0631\u0641\u0636) \u0627\u0644\u0648\u0635\u0648\u0644|\u0627\u0644\u0648\u0635\u0648\u0644 \u0645\u0631\u0641\u0648\u0636", "\u0627\u0644\u062e\u062f\u0645\u0629 \u063a\u064a\u0631 (?:\u0645\u062a\u0627\u062d\u0629|\u0645\u062a\u0648\u0641\u0631\u0629)", "\u062a\u0639\u0630\u0631 (?:\u062a\u062d\u0645\u064a\u0644|\u0627\u0644\u0648\u0635\u0648\u0644|\u0639\u0631\u0636)",
  "\u062e\u0637\u0627\u06cc\u06cc \u0631\u062e \u062f\u0627\u062f|\u0645\u0634\u06a9\u0644\u06cc \u067e\u06cc\u0634 \u0622\u0645\u062f|\u062e\u0637\u0627 \u062f\u0631 \u0628\u0627\u0631\u06af", "\u062f\u0633\u062a\u0631\u0633\u06cc (?:\u0634\u0645\u0627 )?(?:\u0645\u0633\u062f\u0648\u062f|\u063a\u06cc\u0631 ?\u0645\u062c\u0627\u0632|\u0631\u062f \u0634\u062f)", "\u0633\u0631\u0648\u06cc\u0633 (?:[^ ]+ )?\u062f\u0631 \u062f\u0633\u062a\u0631\u0633 \u0646\u06cc\u0633\u062a", "\u0628\u0627\u0631\u06af\u0630\u0627\u0631\u06cc \u0646\u0634\u062f",
]);
const RETRY = any(['^(?:reload|refresh|retry|try again|reload page|neu laden|aktualisieren|erneut versuchen|nochmal versuchen|seite neu laden|recargar|reintentar|volver a intentar|int[eé]ntalo de nuevo|recharger|r[eé]essayer|actualiser|ricarica|riprova|yenile|tekrar dene|yeniden y[uü]kle|重新加载|重新載入|刷新|重试|重試|再试一次|再読み込み|再試行|もう一度試す|\u0625\u0639\u0627\u062f\u0629 (?:\u0627\u0644\u062a\u062d\u0645\u064a\u0644|\u0627\u0644\u0645\u062d\u0627\u0648\u0644\u0629)|\u062d\u0627\u0648\u0644 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649|\u062a\u062d\u062f\u064a\u062b|\u062a\u0644\u0627\u0634 (?:\u0645\u062c\u062f\u062f|\u062f\u0648\u0628\u0627\u0631\u0647)|\u0628\u0627\u0631\u06af\u0630\u0627\u0631\u06cc (?:\u0645\u062c\u062f\u062f|\u062f\u0648\u0628\u0627\u0631\u0647)|\u062f\u0648\u0628\u0627\u0631\u0647 \u0627\u0645\u062a\u062d\u0627\u0646 \u06a9\u0646\u06cc\u062f)$']);
const FIELDS = new Set(['textbox', 'combobox', 'select', 'spinbutton', 'textarea']);

// ("currently unavailable" alone is a product that is out of stock, not a site that fails)
// -> what fails on this page ("flights.example error"), or '' for a page that works. A form that says what is wrong with it
// is no error page: without a "Reload" button, only a short page without fields counts; in a task that sends, never one
// with fields (the model corrects the form).
function failsAs(snap, sendTask) {
  const host = hostOf(snap.url);
  if (!host) return '';
  const elements = snap.elements || [];
  const text = fold(`${snap.title || ''} ${snap.text || ''}`);
  if (!elements.length && !fold(snap.text)) return `${host} empty`;
  const fields = elements.some((e) => FIELDS.has(e.role) && !e.search);
  if (fields && sendTask) return '';
  const brief = text.length < 1500 && !fields;
  if (ERROR.test(text) && (brief || elements.some((e) => RETRY.test(fold(e.label))))) return `${host} error`;
  if (brief && isNotFoundPage(snap)) return `${String(snap.url).split(/[?#]/)[0]} missing`;
  return '';
}

// ── one way or round trip ──
const ONE_WAY = any(['one[- ]?way', 'nur (?:den |der |einen )?hinflug', 'nur hin(?![a-z])', 'einfache[rnms]? (?:flug|strecke|fahrt)', '(?:solo|s[oó]lo|de) ida(?! y)', 'ida (?:solamente|sola)', 'aller simple', 'sol[oa] andata', 'tek y[oö]n', '单程|單程', '片道', '\u0630\u0647\u0627\u0628 \u0641\u0642\u0637', '\u0627\u062a\u062c\u0627\u0647 \u0648\u0627\u062d\u062f', '\u0630\u0647\u0627\u0628 (?:\u0628\u062f\u0648\u0646|\u062f\u0648\u0646) (?:\u0639\u0648\u062f\u0629|\u0627\u064a\u0627\u0628)', '\u06cc\u06a9 ?\u0637\u0631\u0641\u0647|\u06cc\u06a9 ?\u0633\u0648\u06cc\u0647', '\u0641\u0642\u0637 \u0631\u0641\u062a']);
const ROUND_TRIP = any(['round[- ]?trip', 'return trip', 'hin-? ?(?:und|&) ?(?:zur[uü]ck|r[uü]ck)', 'ida y vuelta', 'aller[- ]retour', 'andata e ritorno', 'gidi[sş][- ]?d[oö]n[uü][sş]', '往返|来回|來回', '往復', '\u0630\u0647\u0627\u0628 ?\u0648 ?(?:\u0639\u0648\u062f\u0629|\u0627\u064a\u0627\u0628|\u0627\u0644\u0639\u0648\u062f\u0629)', '\u0631\u0641\u062a ?\u0648 ?\u0628\u0631\u06af\u0634\u062a']);
const SEARCHES = any(['^(?:(?:done|fertig|listo|ok|termin[eé]|fine|bitti|完成|完了|\u062a\u0645|\u0627\u0646\u062c\u0627\u0645 \u0634\u062f)[. ]+)?(?:search|find|such(?:e|en)(?![a-z])|finde|buscar|encontrar|recherche|chercher|trouver|cerca|trova|ara(?:ma)?(?![a-z])|bul(?![a-z])|搜索|查询|查詢|搜尋|検索|\u0628\u062d\u062b|\u0627\u0628\u062d\u062b|\u062c\u0633\u062a\u062c\u0648)', '(?:fl[uü]ge|flug) suchen$']);
// The form is set to a round trip: what a list or its button shows, or a ticked choice. A page of buttons with both names
// does not say which one is set.
function roundTripSet(snap) {
  const els = snap.elements || [];
  const shown = (e) => fold(e.role === 'select' ? e.value : `${e.label || ''} ${e.value || ''}`);
  const both = els.some((e) => e.role === 'button' && ONE_WAY.test(shown(e)));
  return els.some((e) => {
    const s = shown(e);
    if (!ROUND_TRIP.test(s) || ONE_WAY.test(s)) return false;
    if (e.role === 'button') return SEARCHES.test(fold(e.label)) || e.checked === true || (s.length <= 40 && !both);
    return e.role === 'select' || e.role === 'combobox' || e.checked === true;
  });
}

// ── shops ──
const COUNT = [[2, 'two|zwei|dos|deux|due|iki|二|两|兩|2'], [3, 'three|drei|tres|trois|tre|[uü][cç]|三|3|\u062b\u0644\u0627\u062b\u0629|\u062b\u0644\u0627\u062b|\u0633\u0647'], [4, 'four|vier|cuatro|quatre|quattro|d[oö]rt|四|4|\u0627\u0631\u0628\u0639\u0629|\u0627\u0631\u0628\u0639|\u0686\u0647\u0627\u0631'], [5, 'five|f[uü]nf|cinco|cinq|cinque|be[sş]|五|5|\u062e\u0645\u0633\u0629|\u062e\u0645\u0633|\u067e\u0646\u062c'], [6, 'six|sechs|seis|sei|alti|六|6|\u0633\u062a\u0629|\u0633\u062a|\u0634\u0634']];
const SHOP = '(?:(?:online|web|internet)[- ]?)?(?:shops|stores|retailers|sellers|web ?sites|sites|h[aä]ndlern?|l[aä]den|anbietern?|webseiten|tiendas|sitios|vendedores|boutiques|magasins|marchands|negozi|siti|venditori|ma[gğ]aza(?:da|dan)?|site(?:de|den)?|sat[iı]c[iı](?:da|dan)?)(?![\\p{L}]|[-.][\\p{L}])';
const COUNTED = COUNT.map(([n, words]) => {
  const w = words.split('|').map((x) => fold(x)).join('|');
  return [n, new RegExp([
    `(?<![\\p{L}\\p{N}.,])(?:${w})\\s+(?:(?!(?:at|in|on|from|for|bei|auf|im|in|von|en|chez|de|da|di|su)(?![\\p{L}]))[\\p{L}-]+ ){0,2}?${SHOP}`,
    `(?<![\\p{N}.,])(?:${w})\\s*(?:家|个|個|间|間|つの)?\\s*(?:不同的?|网上|網上|在线)?(?:商店|网店|網店|店铺|店舖|商家|电商|網站|网站|平台|(?:オンライン)?ショップ|サイト|店舗)`,
    `(?<![\\p{L}\\p{N}])(?:${w})\\s+(?:${fold('\u0645\u062a\u0627\u062c\u0631|\u0645\u0648\u0627\u0642\u0639|\u0645\u062d\u0644\u0627\u062a|\u0641\u0631\u0648\u0634\u06af\u0627\u0647|\u0633\u0627\u06cc\u062a|\u0645\u063a\u0627\u0632\u0647')})`,
  ].join('|'), 'u')];
});
const TWO_AR = any(['\u0645\u062a\u062c\u0631\u064a\u0646|\u0645\u0648\u0642\u0639\u064a\u0646']);
const COMPARES = any(['price|compar|cheap', 'preis|vergleich|g[uü]nstig|billig|kostet', 'precio|barat', 'prix|moins cher', 'prezz|confront|economic', 'fiyat|kar[sş][iı]la[sş]t[iı]r|ucuz', '价|價|比较|比較|便宜', '値段|価格|最安', '\u0633\u0639\u0631|\u0627\u0633\u0639\u0627\u0631|\u0642\u0627\u0631\u0646|\u0627\u0631\u062e\u0635', '\u0642\u06cc\u0645\u062a|\u0645\u0642\u0627\u06cc\u0633\u0647|\u0627\u0631\u0632\u0627\u0646']);
// shops a task names, beside the sites webtask-replies.js knows
const MORE_SHOPS = ['saturn', 'otto', 'alternate', 'cyberport', 'galaxus', 'notebooksbilliger', 'fnac', 'darty', 'cdiscount', 'pccomponentes', 'unieuro', 'mediaworld', 'hepsiburada', 'trendyol', 'best buy', 'walmart', 'digikala'];
// one page of these shows the prices of several shops
const COMPARISON_SITE = /^(?:idealo|check24|geizhals|billiger|guenstiger|google|pricespy|kelkoo|akakce|cimri|trovaprezzi|ledenicheur|kakaku|torob|emalls|pricerunner)$/;
const PRICED = /\p{N}\s*(?:€|\$|£|¥|₺|eur|usd|gbp|chf|tl(?![\p{L}])|元|円|欧元|\u064a\u0648\u0631\u0648|\u062f\u0631\u0647\u0645|\u0631\u064a\u0627\u0644|\u062a\u0648\u0645\u0627\u0646|\u062f\u0648\u0644\u0627\u0631)|(?:€|\$|£|¥|₺|eur|usd|gbp|chf)\s*\p{N}/u;

// "www.amazon.de" -> "amazon", "shop.example.co.uk" -> "example"
function siteKey(host) {
  const parts = String(host || '').toLowerCase().split('.').filter(Boolean);
  if (parts.length < 2) return parts[0] || '';
  const at = parts.length > 2 && /^(?:co|com|net|org|gov|ac|ne|or)$/.test(parts[parts.length - 2]) ? 3 : 2;
  return parts[parts.length - at];
}
// -> { count, named: [site keys] } of a price task over several shops, or null
function shopsOf(task) {
  const t = fold(task);
  if (!COMPARES.test(t)) return null;
  const more = MORE_SHOPS.filter((x) => new RegExp(`(?<![\\p{L}])${x}(?![\\p{L}])`, 'u').test(t)).map((x) => x.replace(/\s+/g, ''));
  const addresses = [...t.matchAll(/(?<![\p{L}\p{N}@.-])(?:https?:\/\/)?((?:[a-z0-9-]+\.)+[a-z]{2,12})(?![\p{L}\p{N}-])/gu)].map((m) => siteKey(m[1]));
  const named = [...new Set([...addresses, ...sitesNotOpened(task, new Set()).map(keyOf), ...more])];
  const said = COUNTED.find(([, re]) => re.test(t));
  const count = Math.min(6, Math.max(said ? said[0] : TWO_AR.test(t) ? 2 : 0, named.length));
  return count >= 2 ? { count, named } : null;
}
const letters = (s) => fold(s).replace(/[^\p{L}\p{N}]+/gu, '');

const STALE = 6; // so many steps in a row that only brought back pages already seen
const IGNORED = 2; // so many other steps after "call finish now", then the app ends the task
const ON_PAGE = new Set(['click', 'type_text', 'select_option', 'scroll', 'read_page', 'read_section']);

// on: a task in the browser, not in a project folder or a local tool; before: the task before a follow-up; findings(): the notes of the model
function createTrail({ on = true, task = '', before: earlier = '', sendTask = false, maxSteps = 30, findings = () => [] }) {
  const claims = createClaims();
  const asked = fold(`${earlier} ${task}`); // a follow-up ("the 14th too") keeps one way; the shops are the task's own
  claims.read(asked);
  const asksOneWay = on && ONE_WAY.test(asked) && !ROUND_TRIP.test(asked);
  const shops = on && !sendTask ? shopsOf(task) : null;
  const limit = Math.max(2, shops ? shops.count : 0); // failures until the task is to end
  const came = new Map(); // what failed -> how often it came back
  const dead = new Set(); // hosts StarkLLM left
  const failed = new Set(); // every host that failed, for the texts
  const pages = new Set();
  const tried = new Map(); // site key -> host, of the sites opened or tried (no search engines, no cookie pages)
  let failing = ''; // what fails on the page shown now
  let failures = 0;
  let held = 0; // steps held back on a site that was left
  let ignored = 0;
  let stale = 0;
  let toldRound = 0;
  let shopAsks = 0;
  let triedThen = -1;
  let toldEach = false;
  let inField = false; // the last click went into a field or a choice of the page, it did not load it again

  const ending = () => failures >= limit;
  const endNote = () => `Call finish now; no other step is possible any more. ${[...failed].join(', ')} kept showing an error or the same page. Say plainly what you found (only what pages showed, and your notes), what you did not find, and which sites did not work. Never guess the reason, and never write a value no page showed.`;
  const leaveNote = (host) => {
    const next = sendTask ? 'Call finish and say plainly what was done and what was not.'
      : shops ? 'Go on with the next shop of the task, and say in the answer that this one did not work.'
        : `Use another site that can answer the task${SEARCH_HOST.test(host) ? '' : ', or search_web for one'}. If the task is only about this site, call finish and say that it did not work.`;
    return `${host} showed an error page again: it does not work for this task now. Do NOT reload it, open it again or click there. ${next}`;
  };
  const trySite = (host) => { if (host && !SEARCH_HOST.test(host) && !isConsentHost(host)) tried.set(siteKey(host), host); };
  const failedOn = (host) => { failures++; failed.add(host); return ending() ? endNote() : ''; };
  // did the failing page come (back) with the last step, or does the model only still look at it?
  const cameWith = (what, effect) => failing !== what || Boolean(effect && (['open_url', 'search_web', 'go_back'].includes(effect.action) || (effect.action === 'click' && !inField)));

  return {
    // the page after a step (effect: { action }, or null) -> the note for the model, with what is added to it
    look(snap, effect, note, n) {
      if (!on || !snap) return note;
      const host = hostOf(snap.url);
      trySite(host);
      claims.read([snap.title, snap.text, ...(snap.shortTexts || []), ...(snap.elements || []).map((e) => `${e.label} ${(e.also || []).join(' ')}`)].join(' . '));
      let more = '';
      const what = failsAs(snap, sendTask);
      if (!what) dead.delete(host);
      else if (cameWith(what, effect)) {
        came.set(what, (came.get(what) || 0) + 1);
        if (came.get(what) >= 2) { dead.add(host); more = failedOn(host) || leaveNote(host); }
      }
      failing = what;
      const hash = pageHash(snap);
      if (effect && effect.action !== 'scroll') stale = pages.has(hash) ? stale + 1 : 0;
      pages.add(hash);
      if (!more && !sendTask && stale >= STALE) {
        stale = 0;
        more = failedOn(host) || `The last ${STALE} steps only brought back pages you had already seen. Do something different: another site, other search words, or call finish and say what you found and what not.`;
      }
      if (!more && asksOneWay && !toldRound && roundTripSet(snap)) {
        toldRound = 1;
        more = 'The task asks for one way, but the form on this page is set to a round trip. Change that first (click it and choose "One way"); do not search before.';
      }
      if (!more && !sendTask && n === maxSteps - 2) more = 'Only 3 steps are left, this one included. Unless the next step surely completes the answer, call finish now: say what you found and what not.';
      return more ? (note ? `${note} ${more}` : more) : note;
    },
    // the text of a page the model read as a whole
    read(text) { if (on) claims.read(text); },
    // the user worked in the window or answered: every page may be right again; what the user said counts as known
    reset(said = '') {
      stale = failures = held = ignored = 0;
      failing = '';
      for (const x of [came, dead, failed, pages]) x.clear();
      claims.read(said);
    },
    // the tools of a step: only finish when the task is to end
    tools: (list) => (on && ending() ? list.filter((x) => x.function.name === 'finish') : list),
    // a step before it is done -> null (go on), { step, note } (held back) or { end } (the task ends)
    before(call, snap) {
      if (!on || call.name === 'finish') return null;
      const a = call.args || {};
      const el = snap && a.element != null ? (snap.elements || []).find((e) => e.i === Number(a.element)) : null;
      inField = call.name === 'click' && Boolean(el) && !['button', 'link'].includes(el.role);
      if (ending()) {
        if (++ignored < IGNORED) return { step: 'refused: the task is to end now', note: endNote() };
        const notes = findings();
        return { end: `The task was ended early, because ${[...failed].join(', ')} kept showing an error or the same page. No complete result was found.${notes.length ? ` Noted until then: ${notes.join('; ')}` : ''}` };
      }
      const to = call.name === 'open_url' ? hostOf(webUrl(a.url) || '') : '';
      const here = failing && snap ? hostOf(snap.url) : '';
      const away = el && el.href && hostOf(el.href) && hostOf(el.href) !== here; // a link to another site is a way out
      const host = to ? to : call.name === 'search_web' ? [...dead].find((h) => SEARCH_HOST.test(h)) || '' : ON_PAGE.has(call.name) && !away ? here : '';
      if (host && dead.has(host)) {
        if (++held < 3) return { step: `refused: ${host} does not work now`, note: leaveNote(host) };
        failures = limit;
        return { step: `refused: ${host} does not work now`, note: endNote() };
      }
      trySite(to);
      if (asksOneWay && toldRound < 3 && call.name === 'click' && el && SEARCHES.test(fold(el.label)) && roundTripSet(snap)) {
        toldRound++;
        return { step: `refused: "${short(el.label, 40)}" while the form is set to a round trip`, note: `"${short(el.label, 60)}" was NOT clicked: the task asks for one way, but the form is set to a round trip. Click the choice that says so, choose "One way", then search.` };
      }
      return null;
    },
    // the final answer -> { kind, note } when the model is to go on or to write it again, or null
    judge(answer, n, gaveUp) {
      if (!on || gaveUp) return null;
      if (shops && !ending()) {
        const rows = String(answer).split('\n').filter((x) => PRICED.test(fold(x))).length;
        const left = shops.named.filter((k) => !tried.has(k));
        const compared = [...tried.keys()].some((k) => COMPARISON_SITE.test(k)) && rows >= shops.count;
        if (!compared && tried.size < shops.count && n < maxSteps - 4 && shopAsks < shops.count && tried.size > triedThen) {
          shopAsks++;
          triedThen = tried.size;
          return { kind: 'shops', note: `Not finished: the task asks for ${shops.count} shops, and you opened ${tried.size} (${[...tried.values()].join(', ') || 'none'}). Open the next shop now${left.length ? `: ${left.join(', ')}` : ' (search_web finds one that sells it)'}. ${maxSteps - n} steps are left. Keep what you have: "${short(answer, 300)}". At the end name every shop with its price, or say why there is none.` };
        }
        const said = letters(answer);
        const missing = [...new Set([...shops.named, ...tried.keys()])].filter((k) => !said.includes(letters(k)) && !COMPARISON_SITE.test(k));
        if (!toldEach && missing.length && rows < shops.count) {
          toldEach = true;
          return { kind: 'each shop', note: `Your answer does not say what came out at: ${missing.map((k) => tried.get(k) || k).join(', ')}. Call finish again and name every shop of the task: the price its page showed, or in a few words why there is none (an error page, not opened, the product not found). Only what you saw.` };
        }
      }
      const told = claims.judge(answer);
      return told ? { kind: 'claim', note: told } : null;
    },
    // the answer as it goes out: without a claim about a site that no page made
    honest: (answer, language) => (on ? claims.honest(answer, language) : answer),
  };
}

module.exports = { createTrail, failsAs, roundTripSet, shopsOf, siteKey };
