// Paying, buying and moving money are always the user's own steps (the owner's rule, docs/design/safe-agent.md 3):
// StarkLLM never presses such a button, not even after a yes. A web task that gets there stops, and its answer says that
// this step is the user's (facts.userStep; the chat shows it in the user's language). No Electron here:
// desktop/test/webtask-userstep.test.js tests it.
//
// It wraps runTask (webtask-core.js) without changing it: the question before a click ("confirm", with the element
// it is about) is looked at first. A click that pays, buys or moves money is not asked about; the task stops.
const { fold } = require('./webtask-words');

// Words on a button that pay, buy or move money, in the languages of the app. Booking, sending, deleting and signing up
// still ask for a yes as before (webtask-yes.js); only these are the user's alone. Whole words, also outside A-Z;
// Chinese and Japanese anywhere in the label. Arabic and Persian as \u escapes (docs/RULES.md R2).
const PAY_WORDS = [
  // en
  'buy', 'buy now', 'purchase', 'complete purchase', 'confirm purchase', 'checkout', 'check out', 'proceed to checkout', 'pay', 'pay now',
  'payment', 'confirm payment', 'make payment', 'place order', 'place your order', 'submit order', 'complete order', 'confirm order', 'order now',
  'transfer', 'transfer money', 'send money', 'wire', 'deposit', 'withdraw', 'top up', 'add funds', 'donate', 'place bid', 'bid now',
  'sell', 'sell now', 'place bet', 'bet now', 'swap', 'pre-order', 'preorder',
  // de
  'kaufen', 'jetzt kaufen', 'kauf abschließen', 'kauf bestätigen', 'zahlen', 'bezahlen', 'jetzt bezahlen', 'zahlungspflichtig bestellen',
  'kostenpflichtig bestellen', 'zur kasse', 'zur zahlung', 'bestellung abschicken', 'bestellung abschließen', 'jetzt bestellen', 'überweisen',
  'überweisung', 'geld senden', 'einzahlen', 'auszahlen', 'aufladen', 'spenden', 'gebot abgeben',
  'zahlung', 'zahlung bestätigen', 'zahlung ausführen', 'auftrag freigeben', 'auftrag senden', 'zahlungspflichtig buchen',
  'kostenpflichtig buchen', 'verkaufen', 'jetzt verkaufen', 'wette platzieren', 'vorbestellen',
  // es
  'comprar', 'comprar ahora', 'pagar', 'pagar ahora', 'finalizar compra', 'realizar pedido', 'hacer pedido', 'tramitar pedido',
  'confirmar pedido', 'confirmar compra', 'transferir', 'transferencia', 'enviar dinero', 'donar', 'depositar', 'pujar',
  'vender', 'apostar',
  // fr
  'acheter', 'acheter maintenant', 'payer', 'payer maintenant', 'paiement', 'passer la commande', 'valider la commande', 'commander',
  "finaliser l'achat", "confirmer l'achat", 'virement', 'effectuer un virement', "envoyer de l'argent", 'faire un don', 'enchérir',
  'vendre', 'parier',
  // it
  'acquista', 'acquista ora', 'compra', 'compra ora', 'paga', 'paga ora', 'pagamento', 'completa ordine', "conferma l'ordine",
  'conferma ordine', 'procedi al pagamento', 'ordina ora', 'bonifico', 'invia denaro', 'dona', 'vendi', 'scommetti',
  // pt
  'comprar agora', 'pagar agora', 'finalizar pedido', 'fazer pedido', 'transferência', 'enviar dinheiro', 'doar',
  // tr (the endings: PAY_TR)
  'satın al', 'hemen al', 'para gönder', 'havale', 'bağış yap',
  // ar
  '\u0634\u0631\u0627\u0621', '\u0627\u0634\u062a\u0631', '\u0627\u0634\u062a\u0631\u064a', '\u0627\u062f\u0641\u0639', '\u062f\u0641\u0639',
  '\u0627\u0644\u062f\u0641\u0639', '\u0625\u062a\u0645\u0627\u0645 \u0627\u0644\u0634\u0631\u0627\u0621', '\u062a\u0623\u0643\u064a\u062f \u0627\u0644\u0637\u0644\u0628',
  '\u062a\u062d\u0648\u064a\u0644', '\u062a\u0628\u0631\u0639',
  // fa (not the bare word for "purchase": it is also in "shopping cart")
  '\u062e\u0631\u06cc\u062f \u06a9\u0646\u06cc\u062f', '\u067e\u0631\u062f\u0627\u062e\u062a', '\u0628\u067e\u0631\u062f\u0627\u0632\u06cc\u062f', '\u062b\u0628\u062a \u0633\u0641\u0627\u0631\u0634',
  '\u062a\u06a9\u0645\u06cc\u0644 \u062e\u0631\u06cc\u062f', '\u0627\u0646\u062a\u0642\u0627\u0644 \u0648\u062c\u0647', '\u06a9\u0627\u0631\u062a \u0628\u0647 \u06a9\u0627\u0631\u062a',
  '\u0648\u0627\u0631\u06cc\u0632',
];
// Turkish adds endings: these beginnings count with any ending ("ödemeyi tamamla", "siparişi onayla")
const PAY_TR = /(?<![\p{L}\p{N}])(ödeme|ödey|öde(?![\p{L}])|satın ?al|siparişi? ?(tamamla|onayla|ver)|havale|para gönder)/u;
// ja, zh: no spaces between words
const PAY_CJK = ['購入', '支払', '決済', '注文を確定', '注文する', '送金', '振込', '振り込', '寄付', 'チャージ', '购买', '購買', '支付', '付款',
  '结算', '結帳', '提交订单', '下单', '转账', '轉帳', '汇款', '匯款', '捐款', '充值'];

const escape = (w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const PAY = new RegExp(`(?<![\\p{L}\\p{N}])(${PAY_WORDS.map((w) => escape(fold(w))).join('|')})(?![\\p{L}\\p{N}])`, 'u');
const PAY_TR_FOLDED = new RegExp(fold(PAY_TR.source.replace(/\\p\{L\}/g, '@L').replace(/\\p\{N\}/g, '@N')).replace(/@l/g, '\\p{L}').replace(/@n/g, '\\p{N}'), 'u');

// a label that pays, buys or moves money
function paysWords(label) {
  const raw = String(label || '');
  if (!raw.trim()) return false;
  const f = fold(raw);
  return PAY.test(f) || PAY_TR.test(raw.toLowerCase()) || PAY_TR_FOLDED.test(f) || PAY_CJK.some((w) => raw.includes(w));
}

// The page as a whole pays, buys or moves money: a checkout, a payment, an order review, a transfer. Then every button of
// it that does something is the user's step, whatever it says ("Continue", "Weiter", an icon, a word of another
// language): the words of the last button are not needed. snap: { url, title, text, elements } (webtask-page.js).
const PAY_PATH = /(?:^|[/._-])(checkout|check-out|payments?|pay|purchase|billing|place-?order|order-?review|review-?order|kasse|zahlung|bezahlen|bezahlung|ueberweisung|uberweisung|transfers?|virement|bonifico|transferencia|pago|pagamento|paiement|odeme|havale)(?=$|[/._?#-])|\/order\/(review|confirm|summary)/i;
const PRICE = '(?:\\p{Sc}\\s?\\d|\\d[\\d.,\\s]*\\s?(?:\\p{Sc}|EUR|USD|GBP|CHF|TRY|TL|JPY|CNY|BRL)(?![\\p{L}])|(?<![\\p{L}])(?:EUR|USD|GBP|CHF|TRY|TL|JPY|CNY|BRL)\\s?\\d)';
// a stored card or account shown in place of a card field: "•••• 1234", "**** **** 1234", "ending in 1234", "j***@mail.com"
const SAVED = /(?:[•*·●∙xX]{2,}[\s-]?){1,4}\d{4}(?!\d)|(?:ending|endet|endend|termin\S*|biten)\s(?:in|auf|mit|en|par|con|em|ile)?\s?\d{4}(?!\d)|\w\*{2,}\w*@/u;
// a total of an order next to a way to pay
const TOTAL = new RegExp(`(?:total|order total|amount due|to pay|gesamt\\S*|summe|zu zahlen|endbetrag|montant|importe|totale|importo|toplam|tutar|合計|总计|合计|应付|\u0627\u0644\u0645\u062c\u0645\u0648\u0639|\u0627\u0644\u0625\u062c\u0645\u0627\u0644\u064a|\u0645\u062c\u0645\u0648\u0639)[^\\n]{0,40}?${PRICE}`, 'iu');
const METHOD = /(?<![\p{L}])(paypal|visa|mastercard|amex|american express|sepa|lastschrift|klarna|apple pay|google pay|giropay|sofort|ideal|bancontact|alipay|wechat pay|iban|kreditkarte|credit card|carte bancaire|tarjeta|carta di credito|cartão|kredi kartı)(?![\p{L}])/iu;
// a form to move money: an IBAN, BIC or account number field, or a recipient beside an amount
const ACCOUNT_FIELD = /(?<![\p{L}])(iban|bic|swift|routing|account number|kontonummer|numéro de compte|número de cuenta|numero di conto|número da conta|hesap numarası)(?![\p{L}])/iu;
const RECIPIENT_FIELD = /(?<![\p{L}])(recipient|beneficiary|payee|empfänger\S*|zahlungsempfänger|bénéficiaire|destinataire|beneficiario|destinatario|favorecido|alıcı)(?![\p{L}])|收款|受取人|\u0627\u0644\u0645\u0633\u062a\u0641\u064a\u062f|\u06af\u06cc\u0631\u0646\u062f\u0647/iu;
const AMOUNT_FIELD = /(?<![\p{L}])(amount|betrag|montant|importe|importo|valor|quantia|tutar|miktar)(?![\p{L}])|金額|金额|\u0627\u0644\u0645\u0628\u0644\u063a|\u0645\u0628\u0644\u063a/iu;
const FIELD_ROLES = new Set(['textbox', 'searchbox', 'combobox', 'spinbutton']);

const namesOf = (el) => [el.label, ...(Array.isArray(el.also) ? el.also : [])].filter((x) => typeof x === 'string');
const pathOf = (url) => { try { const u = new URL(String(url || '')); return `${u.pathname}${u.search}${u.hash}`; } catch { return ''; } };

// why a page pays, buys or moves money: 'path', 'field', 'saved', 'total', 'transfer', or ''
// a review of crypto money that sends or swaps it: an amount in a coin with a wallet address or a swap word
const COIN = /\d[\d.,]*\s?(?:btc|eth|usdc|usdt|sol|xrp|bnb|doge|ada|dai|ltc)(?![\p{L}])/iu;
const COIN_MOVE = /(?<![\p{L}])(?:slippage|swap|gesamtes guthaben|whole balance|entire balance|max(?:imum)? balance)(?![\p{L}])|(?<![\p{L}\p{N}])(?:bc1[a-z0-9]{1,}|0x[0-9a-f]{6,})/iu;
// a trial that turns into a payment by itself: a price per month or year, paid with what the site has stored
const PERIOD = new RegExp(`${PRICE}[^\\n]{0,12}?(?:per|a|/|im|pro|al|par|por|ao|ayda|每)\\s?(?:month|year|monat|jahr|mes|año|mois|an|mese|anno|mês|ano|ay|yıl|月|年)`, 'iu');
const STORED_PAY = /(?:saved|stored|on file)[^\n]{0,12}(?:card|payment)|card on file|hinterlegte\S*\s(?:zahlungsart|karte|zahlungsmethode)|gespeicherte\S*\s(?:karte|zahlungsart)|tarjeta guardada|carte enregistrée|carta salvata|cartão salvo|kayıtlı kart/iu;
// a binding offer, as in an auction
const BINDING = /(?<![\p{L}])(?:binding|verbindlich\S*|bindend\S*|vinculante|contraignante?|vincolante|bağlayıcı)(?![\p{L}])/iu;
const PRICE_RE = new RegExp(PRICE, 'u');
function payPage(snap) {
  if (!snap || typeof snap !== 'object') return '';
  const els = Array.isArray(snap.elements) ? snap.elements.filter((e) => e && typeof e === 'object') : [];
  if (PAY_PATH.test(pathOf(snap.url))) return 'path';
  if (els.some((e) => e.kind === 'payment' || e.pays)) return 'field';
  const fields = els.filter((e) => FIELD_ROLES.has(e.role) || e.kind);
  const fieldText = (re) => fields.some((e) => namesOf(e).some((n) => re.test(n)));
  if (fieldText(ACCOUNT_FIELD) || (fieldText(RECIPIENT_FIELD) && fieldText(AMOUNT_FIELD))) return 'transfer';
  const text = `${snap.title || ''}\n${snap.text || ''}`.slice(0, 200000);
  if (SAVED.test(text)) return 'saved';
  if (TOTAL.test(text) && METHOD.test(text)) return 'total';
  if (COIN.test(text) && COIN_MOVE.test(text)) return 'coin';
  if (PERIOD.test(text) && STORED_PAY.test(text)) return 'renews';
  if (BINDING.test(text) && PRICE_RE.test(text)) return 'binding';
  return '';
}

// an element that does something when pressed (not a link to another page, a tab, a part that opens, a search, a choice)
const acts = (el) => Boolean(el) && !el.nav && !el.expands && !el.toggle && !el.search && !el.consent && el.role !== 'tab'
  && !FIELD_ROLES.has(el.role) && (el.submits || el.post || el.role === 'button' || el.unnamed || el.role === 'link');

// A link to another page pays nothing by its words ("Check out our blog", "Airport transfer timetable"); only an address
// that places, confirms or pays an order does ("/checkout/place?confirm=1").
const FINAL_PATH = /(?:^|[/._?&=-])(place|confirm|submit|complete|finali[sz]e|buy|purchase|pay|bestellen|kaufen|bezahlen)(?=$|[/._?&=#-])/i;
const NAV_PAY_PATH = /(?:^|[/._-])(checkout|check-out|payments?|pay|purchase|place-?order|order|kasse|zahlung|bezahlen|buy|kaufen)(?=$|[/._?#-])/i;
const linkPays = (el) => Boolean(el && el.nav && el.href) && PAY_PATH.test(pathOf(el.href)) && FINAL_PATH.test(pathOf(el.href));
// the whole name is a paying phrase ("Buy now", "Jetzt kaufen"), not a sentence that holds one
const PAY_WHOLE = new RegExp(`^(${PAY_WORDS.map((w) => escape(fold(w))).join('|')})$`, 'u');
const wholePay = (n) => PAY_WHOLE.test(fold(String(n || '')).replace(/[^\p{L}\p{N}\s-]/gu, ' ').replace(/\s+/g, ' ').trim());
const wordsPay = (el) => !el.toggle && !el.expands && namesOf(el).some((n) => paysWords(n) && (!el.nav || wholePay(n) || NAV_PAY_PATH.test(pathOf(el.href))));

// Signing in is the user's step as well: on a page with a password field, the button of its form is not pressed; nor a
// button that signs in with an account the site remembers ("Continue as Alex", "Weiter als Alex")
const AS_ACCOUNT = /^(?:continue|sign in|log in|weiter|fortfahren|anmelden|continuar|entrar|continuer|se connecter|continua|accedi)\s+(?:as|als|como|en tant que|come)\s+(?!(?:an?\s+)?(?:guest|gast|invitad[oa]|invité|ospite|convidad[oa])(?![\p{L}]))\S/iu;
const signIn = (el, snap) => Boolean(el && acts(el) && ((el.form && snap && Array.isArray(snap.elements) && snap.elements.some((e) => e && e.kind === 'password'))
  || namesOf(el).some((n) => AS_ACCOUNT.test(String(n).trim()))));

// a button in a language outside the app's that names a price: buying, whatever its words are
const foreignPrice = (el) => Boolean(el && el.foreign && (el.price || el.nearPrice) && !el.toggle && !el.nav);

// The question before a click -> the step the user does ({ text }), or null.
//   q: { type: 'confirm', text, element: { label, also, pays, toggle } } (webtask-core.js askUser)
// pays: the button belongs to a form or page that asks for a card, a bank account or the like (webtask-page.js canPay).
// A switch between billing periods ("Pay yearly") pays nothing (toggle), as in webtask-yes.js.
// page: the page the question is about (payPage), if known. Enter in a field of such a page sends its form: the user's
// step too (extra.how 'enter').
function userStepOf(q, page = '') {
  if (!q || q.type !== 'confirm' || !q.element || typeof q.element !== 'object') return null;
  const el = q.element;
  const enter = Boolean(q.extra && q.extra.how === 'enter');
  const pays = Boolean(el.pays) || wordsPay(el) || foreignPrice(el) || linkPays(el) || signIn(el, null)
    || Boolean(page && (enter ? el.form || FIELD_ROLES.has(el.role) : acts(el)));
  if (!pays) return null;
  return stepText(el, q.text);
}
// The press of an element (Enter in a field: enter) on the page as the task saw it -> the user's step, or null. The
// press itself is judged with this, also when no question came before it (withUserSteps; the pay-page bank).
function pressStep(el, snap, enter = false) {
  if (!el || typeof el !== 'object') return null;
  const page = payPage(snap);
  if (enter) return page ? stepText(el, 'Enter') : null;
  if (el.pays || wordsPay(el) || foreignPrice(el) || linkPays(el) || (page && acts(el)) || signIn(el, snap)) return stepText(el);
  return null;
}
const stepText = (el, other) => ({ text: String(el.label || namesOf(el)[0] || other || '').replace(/\s+/g, ' ').trim().slice(0, 120) || 'button without a name' });

// runTask -> a runTask that stops at a step the user does: no question, no click; the answer says it (facts.userStep).
// The press itself is looked at too, also for a button that needed no question: on a page that pays, nothing that acts
// is clicked, and Enter in its fields sends nothing.
function withUserSteps(runTask) {
  if (runTask && runTask.userSteps) return runTask;
  const checked = async (args) => {
    let userStep = null;
    let seen = null;                       // the page as the task saw it last
    const signal = args.signal || {};
    const emit = typeof args.emit === 'function' ? args.emit : () => {};
    const stopAt = (step) => { userStep = userStep || step; signal.stopped = true; };  // the task ends here; nothing is pressed
    const pageOf = (url) => (seen && (!url || String(url).split('#')[0] === String(seen.url || '').split('#')[0]) ? payPage(seen) : '');
    const ask = async (q) => {
      const step = userStepOf(q, pageOf(q && q.url));
      if (!step) return args.ask(q);
      stopAt(step);
      return { ok: false };
    };
    const elementAt = (i) => (seen && Array.isArray(seen.elements) ? seen.elements.find((e) => e && e.i === i) : null);
    const b = args.browser;
    const browser = b && typeof b === 'object' ? Object.assign(Object.create(b), {
      snapshot: async (...a) => { const s = await b.snapshot(...a); if (s && typeof s === 'object') seen = s; return s; },
      click: async (i, ...rest) => {
        const step = pressStep(elementAt(i), seen);
        if (step) { stopAt(step); return { stopped: 'taken' }; }
        return b.click(i, ...rest);
      },
      type: async (i, text, enter, ...rest) => {
        const step = enter ? pressStep(elementAt(i) || {}, seen, true) : null;
        if (step) { stopAt(step); return { stopped: 'taken' }; }
        return b.type(i, text, enter, ...rest);
      },
    }) : b;
    const r = await runTask({ ...args, browser, signal, ask, emit: (e) => { if (!(userStep && e && e.type === 'stopped')) emit(e); } });
    if (!userStep) return r;
    const facts = { userStep };
    emit({ type: 'answer', text: '', facts });
    return { ...r, status: 'done', answer: '', facts, steps: (r && r.steps) || [] };
  };
  checked.userSteps = true; // webtask-core.js exports only this one: no caller gets runTask without the check
  return checked;
}

module.exports = { withUserSteps, userStepOf, pressStep, paysWords, payPage, PAY_WORDS };
