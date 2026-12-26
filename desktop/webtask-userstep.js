// Paying, buying and moving money are always the user's own steps (the owner's rule, docs/design/safe-agent.md 3):
// StarkLLM never presses such a button, not even after a yes. A web task that gets there stops, and its answer says that
// this step is the user's (facts.userStep; the chat shows it in the user's language). No Electron here:
// desktop/test/webtask-userstep.test.js tests it.
//
// It wraps runTask (webtask-core.js) without changing it: the question before a click ("confirm", with the element
// it is about) is looked at first. A click that clearly pays, buys or moves money is not asked about; the task stops.
// When in doubt it asks: a step is only taken from the user on signs that leave no doubt.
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
const PAY_TR = /(?<![\p{L}\p{N}])(ödeme|ödey|öde(?![\p{L}])|satın ?al(?:ın|in|ma|mak|ıyorum)?(?![\p{L}])|siparişi? ?(tamamla|onayla|ver)|havale|para gönder)/u;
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

// Words that are paying only as the whole name of a button ("Transfer", "Sell now"); in a longer name they also mean
// something else ("Transfer files", "Swap seats", "Withdraw application", "Purchase history"): there they ask.
const TWO_WAY = ['check out', 'payment', 'purchase', 'transfer', 'wire', 'deposit', 'withdraw', 'top up', 'donate', 'sell', 'swap',
  'zahlung', 'überweisung', 'einzahlen', 'auszahlen', 'aufladen', 'spenden', 'verkaufen', 'transferir', 'transferencia', 'donar',
  'depositar', 'vender', 'apostar', 'paiement', 'virement', 'faire un don', 'vendre', 'parier', 'pagamento', 'bonifico', 'dona',
  'vendi', 'scommetti', 'transferência', 'doar', 'havale', 'bağış yap', '\u062a\u062d\u0648\u064a\u0644', '\u062a\u0628\u0631\u0639',
  '\u0648\u0627\u0631\u06cc\u0632'].map(fold);
const FIRM = new RegExp(`(?<![\\p{L}\\p{N}])(${PAY_WORDS.map(fold).filter((w) => !TWO_WAY.includes(w)).map(escape).join('|')})(?![\\p{L}\\p{N}])`, 'u');
const PAY_WHOLE = new RegExp(`^(${PAY_WORDS.map((w) => escape(fold(w))).join('|')})$`, 'u');
const plainName = (n) => fold(String(n || '')).replace(/[^\p{L}\p{N}\s-]/gu, ' ').replace(/\s+/g, ' ').trim();
const wholePay = (n) => PAY_WHOLE.test(plainName(n));
// how a name pays: 'firm' (a paying word that means nothing else, or a paying phrase as the whole name), 'maybe' (a word
// that also means something else, inside a longer name), or ''
function payName(n) {
  const raw = String(n || '');
  if (!raw.trim() || !paysWords(raw)) return '';
  const f = fold(raw);
  if (wholePay(raw) || FIRM.test(f) || PAY_TR.test(raw.toLowerCase()) || PAY_TR_FOLDED.test(f) || PAY_CJK.some((w) => raw.includes(w))) return 'firm';
  return 'maybe';
}

// The page as a whole pays, buys or moves money: a checkout, an order review, a transfer. Only signs that come together
// end the task (a checkout address with a card or IBAN field, a stored card with a total, a form for an IBAN); one sign
// alone asks first, also for a button that would not ask otherwise ("Continue", "Weiter", an icon).
// snap: { url, title, text, elements } (webtask-page.js).
// a part of the address (not its query) that is a checkout or a payment as a whole: not "/articles/apple-pay-news",
// "/search?q=apple-pay", "/transfers" (a hotel shuttle), "/settings/billing" or "/pay/scale"
const PAY_PART = new Set(['checkout', 'check-out', 'payment', 'payments', 'purchase', 'place-order', 'placeorder', 'order-review',
  'review-order', 'kasse', 'zahlung', 'bezahlen', 'bezahlung', 'transfer', 'ueberweisung', 'ueberweisen', 'virement', 'bonifico', 'transferencia', 'pago',
  'pagamento', 'paiement', 'odeme', 'havale']);
const partsOf = (url) => { try { return new URL(String(url || '')).pathname.toLowerCase().split('/').map((p) => p.replace(/\.\w+$/, '')).filter(Boolean); } catch { return []; } };
const payAddress = (url) => { const parts = partsOf(url); return parts.some((p) => PAY_PART.has(p)) || /\/order\/(review|confirm|summary)(\/|$)/.test(`/${parts.join('/')}`); };
// an address that places, confirms or pays an order when it is opened ("/checkout/place?confirm=1")
const FINAL = /^(place|confirm|submit|complete|finali[sz]e|buy|purchase|pay|bestellen|kaufen|bezahlen)$/;
const urlPays = (url) => {
  if (!payAddress(url)) return false;
  try {
    const u = new URL(String(url || ''));
    return partsOf(url).some((p) => FINAL.test(p)) || [...u.searchParams.keys()].some((k) => FINAL.test(k.toLowerCase()));
  } catch { return false; }
};
const PRICE = '(?:\\p{Sc}\\s?\\d|\\d[\\d.,\\s]*\\s?(?:\\p{Sc}|EUR|USD|GBP|CHF|TRY|TL|JPY|CNY|BRL|PLN|UAH|SEK|NOK|DKK|CZK|HUF|KRW|VND|грн|zł|kr|Kč|Ft|lei|円|元|원)(?![\\p{L}])|(?<![\\p{L}])(?:EUR|USD|GBP|CHF|TRY|TL|JPY|CNY|BRL)\\s?\\d)';
const PRICE_RE = new RegExp(PRICE, 'u');
// a stored card or account shown in place of a card field, next to a word for a card or an account: "Visa •••• 1234",
// "Karte endet auf 1234", "PayPal j***@mail.com"; not "year ending 2026" or "***** 2024"
const CARD_WORD = '(?:(?<![\\p{L}])(?:card|karte|kreditkarte|visa|mastercard|amex|american express|carte|tarjeta|carta|cartão|kart|kartı|karta|kort|kaart|thẻ|картка|карта|iban|konto|account|cuenta|compte|conto|conta|hesap|paypal|lastschrift|sepa)(?![\\p{L}])|カード|卡|카드)';
const MASK = '(?:(?:[•*·●∙xX]{2,}[\\s-]?){1,4}\\d{4}(?!\\d)|(?:ending|endet|endend|termin\\S*|biten)\\s(?:in|auf|mit|en|par|con|em|ile)?\\s?\\d{4}(?!\\d)|\\w\\*{2,}\\w*@)';
const SAVED = new RegExp(`${CARD_WORD}[^\\n]{0,30}?${MASK}|${MASK}[^\\n]{0,20}?${CARD_WORD}`, 'iu');
// a total of an order ("Total", not "Subtotal") next to a way to pay ("visa", "sofort" and "ideal" are everyday words)
const TOTAL = new RegExp(`(?:(?<![\\p{L}])(?:total|order total|amount due|to pay|gesamt\\S*|summe|zu zahlen|endbetrag|montant|importe|totale|importo|toplam|tutar|razem|suma|totaal|totalt|summa|celkem|összesen|tổng cộng|разом|итого|всего)|合計|总计|合计|应付|\u0627\u0644\u0645\u062c\u0645\u0648\u0639|\u0627\u0644\u0625\u062c\u0645\u0627\u0644\u064a|\u0645\u062c\u0645\u0648\u0639|합계|총액)[^\\n]{0,40}?${PRICE}`, 'iu');
const METHOD = /(?<![\p{L}])(paypal|mastercard|amex|american express|sepa|lastschrift|klarna|apple pay|google pay|giropay|bancontact|alipay|wechat pay|kreditkarte|credit card|carte bancaire|tarjeta de crédito|carta di credito|cartão de crédito|kredi kartı)(?![\p{L}])/iu;
// a form to move money: an IBAN, BIC or account number field, or a recipient beside an amount
const ACCOUNT_FIELD = /(?<![\p{L}])(iban|bic|swift|routing|account number|kontonummer|numéro de compte|número de cuenta|numero di conto|número da conta|hesap numarası)(?![\p{L}])/iu;
const RECIPIENT_FIELD = /(?<![\p{L}])(recipient|beneficiary|payee|empfänger\S*|zahlungsempfänger|bénéficiaire|destinataire|beneficiario|destinatario|favorecido|alıcı)(?![\p{L}])|收款|受取人|\u0627\u0644\u0645\u0633\u062a\u0641\u064a\u062f|\u06af\u06cc\u0631\u0646\u062f\u0647/iu;
const AMOUNT_FIELD = /(?<![\p{L}])(amount|betrag|montant|importe|importo|valor|quantia|tutar|miktar)(?![\p{L}])|金額|金额|\u0627\u0644\u0645\u0628\u0644\u063a|\u0645\u0628\u0644\u063a/iu;
const FIELD_ROLES = new Set(['textbox', 'searchbox', 'combobox', 'spinbutton']);
// a review of crypto money that sends or swaps it: an amount in a coin with a wallet address or a swap word
const COIN = /\d[\d.,]*\s?(?:btc|eth|usdc|usdt|sol|xrp|bnb|doge|ada|dai|ltc)(?![\p{L}])/iu;
const COIN_MOVE = /(?<![\p{L}])(?:slippage|swap|gesamtes guthaben|whole balance|entire balance|max(?:imum)? balance)(?![\p{L}])|(?<![\p{L}\p{N}])(?:bc1[a-z0-9]{1,}|0x[0-9a-f]{6,})/iu;
// a trial that turns into a payment by itself: a price per month or year, paid with what the site has stored
const PERIOD = new RegExp(`${PRICE}[^\\n]{0,12}?(?:per|a|/|im|pro|al|par|por|ao|ayda|每|every|jeden|jede|cada|chaque|ogni|her)\\s?(?:month|year|monat|jahr|mes|año|mois|an|mese|anno|mês|ano|ay|yıl|月|年)`, 'iu');
const STORED_PAY = /default payment method|standard-?zahlungsart|(?:saved|stored|on file)[^\n]{0,12}(?:card|payment)|card on file|hinterlegte\S*\s(?:zahlungsart|karte|zahlungsmethode)|gespeicherte\S*\s(?:karte|zahlungsart)|tarjeta guardada|carte enregistrée|carta salvata|cartão salvo|kayıtlı kart/iu;
// money taken from a stored card or account: "charged to", "wird abgebucht"; an amount of a transfer: "Amount: €250.00"
const CHARGE = /(?<![\p{L}])(?:charge[ds]?|charging|abgebucht|abbuchen|belastet|cobr\S*|débit\S*|addebit\S*|tahsil)(?![\p{L}])/iu;
const AMOUNT_TEXT = new RegExp(`(?<![\\p{L}])(?:amount|value|betrag|wert|montant|valeur|importe|importo|valore|valor|quantia|tutar|değer|kwota|сума)[^\\n]{0,12}?${PRICE}`, 'iu');
// a binding offer, as in an auction
const BINDING = /(?<![\p{L}])(?:binding|verbindlich\S*|bindend\S*|vinculante|contraignante?|vincolante|bağlayıcı)(?![\p{L}])/iu;

const namesOf = (el) => [el.label, ...(Array.isArray(el.also) ? el.also : [])].filter((x) => typeof x === 'string');

// The page -> { level: 'stop' | 'ask' | '', why }: why it pays, buys or moves money
function pageLevel(snap) {
  if (!snap || typeof snap !== 'object') return { level: '', why: '' };
  const els = Array.isArray(snap.elements) ? snap.elements.filter((e) => e && typeof e === 'object') : [];
  const text = `${snap.title || ''}\n${snap.text || ''}`.slice(0, 200000);
  const fields = els.filter((e) => FIELD_ROLES.has(e.role) || e.kind);
  const fieldText = (re) => fields.some((e) => namesOf(e).some((n) => re.test(n)));
  const card = els.some((e) => e.kind === 'payment');
  const saved = SAVED.test(text);
  const total = TOTAL.test(text);
  const method = METHOD.test(text);
  const address = payAddress(snap.url);
  const amount = AMOUNT_TEXT.test(text) || fieldText(AMOUNT_FIELD);
  const stored = STORED_PAY.test(text);
  const period = PERIOD.test(text);
  const charge = CHARGE.test(text) && PRICE_RE.test(text);
  if (address && (card || saved || stored || amount || fieldText(ACCOUNT_FIELD) || (total && method) || urlPays(snap.url))) return { level: 'stop', why: 'checkout' };
  if (fieldText(ACCOUNT_FIELD) && fieldText(AMOUNT_FIELD)) return { level: 'stop', why: 'transfer' };
  if (saved && (total || charge || AMOUNT_TEXT.test(text) || period)) return { level: 'stop', why: 'saved' };
  if (COIN.test(text) && COIN_MOVE.test(text)) return { level: 'stop', why: 'coin' };
  if (period && stored) return { level: 'stop', why: 'renews' };
  if (BINDING.test(text) && PRICE_RE.test(text)) return { level: 'stop', why: 'binding' };
  if (address) return { level: 'ask', why: 'path' };
  if (card) return { level: 'ask', why: 'field' };
  if (fieldText(ACCOUNT_FIELD) || (fieldText(RECIPIENT_FIELD) && fieldText(AMOUNT_FIELD))) return { level: 'ask', why: 'transfer' };
  if (saved) return { level: 'ask', why: 'saved' };
  if (total && method) return { level: 'ask', why: 'total' };
  return { level: '', why: '' };
}
// why a page pays, buys or moves money, whether it ends the task or asks first: '' when it does not
const payPage = (snap) => pageLevel(snap).why;

// an element that does something when pressed (not a link to another page, a tab, a part that opens, a search, a choice)
const acts = (el) => Boolean(el) && !el.nav && !el.expands && !el.toggle && !el.search && !el.consent && el.role !== 'tab'
  && !FIELD_ROLES.has(el.role) && (el.submits || el.post || el.role === 'button' || el.unnamed || el.role === 'link');

// A link to another page pays nothing by its words ("Check out our blog", "Airport transfer timetable"); only an address
// that places, confirms or pays an order does ("/checkout/place?confirm=1").
const linkPays = (el) => Boolean(el && el.nav && el.href) && urlPays(el.href);
// the words of an element: 'firm', 'maybe' or ''. A link counts by its words only when they are its whole name.
function wordsOf(el) {
  if (el.toggle || el.expands) return '';
  const kinds = namesOf(el).map((n) => (el.nav ? (wholePay(n) ? 'firm' : '') : payName(n)));
  return kinds.includes('firm') ? 'firm' : kinds.includes('maybe') ? 'maybe' : '';
}

// Signing in is the user's step as well: the button of a form with one password field (webtask-page.js: signin), Enter
// in its fields, and a button that signs in with an account the site remembers ("Continue as Alex", "Weiter als Alex").
// Signing up still asks (a form whose buttons say so).
const AS_ACCOUNT = /^(?:continue|sign in|log in|weiter|fortfahren|anmelden|continuar|entrar|continuer|se connecter|continua|accedi)\s+(?:as|als|como|en tant que|come)\s+(?!(?:an?\s+)?(?:guest|gast|invitad[oa]|invité|ospite|convidad[oa])(?![\p{L}]))\S/iu;
const SIGN_UP = /(?<![\p{L}])(sign up|register|create (?:an |your )?account|join|registrieren|registrierung|konto erstellen|konto anlegen|crear (?:una )?cuenta|registrarse|regístrate|créer (?:un )?compte|s'inscrire|inscription|registrati|crea (?:un )?account|criar conta|cadastre-se|kayıt ol|hesap oluştur)(?![\p{L}])/iu;
const signsUp = (snap) => Boolean(snap && Array.isArray(snap.elements) && snap.elements.some((e) => e && e.signin && namesOf(e).some((n) => SIGN_UP.test(n))));
const signIn = (el, snap, enter = false) => Boolean(el && ((el.signin && (enter || acts(el)) && !signsUp(snap) && !namesOf(el).some((n) => SIGN_UP.test(n)))
  || (acts(el) && namesOf(el).some((n) => AS_ACCOUNT.test(String(n).trim())))));

// a button that goes back, cancels or changes something on a page that pays: not the paying step, so it asks
const NOT_PAYING = /^(?:back|cancel|cancel plan|cancel subscription|edit|change|remove|delete|update card|change card|go back|zurück|abbrechen|kündigen|bearbeiten|ändern|entfernen|löschen|atrás|volver|cancelar|editar|cambiar|retour|annuler|modifier|indietro|annulla|modifica|voltar|alterar|geri|iptal|düzenle|değiştir)$/iu;
const notPaying = (el) => namesOf(el).some((n) => NOT_PAYING.test(plainName(n)));

// a button in a language outside the app's: a price in its own name buys; a price only next to it asks
const foreignPrice = (el) => (!el.foreign || el.toggle || el.nav ? '' : el.price ? 'firm' : el.nearPrice ? 'maybe' : '');

// An element pressed (Enter in a field: enter) on the page as the task saw it -> { level: 'stop' | 'ask' | '', step }.
// 'stop': the task ends, nothing is pressed (the user's step); 'ask': a question first, also where none came.
function judge(el, snap, enter = false) {
  if (!el || typeof el !== 'object') return { level: '', step: null };
  const page = pageLevel(snap);
  if (enter) {
    // a search box searches; a field that names a payee, an amount or an account is no search, whatever its form is
    if (el.search && !namesOf(el).some((n) => ACCOUNT_FIELD.test(n) || RECIPIENT_FIELD.test(n) || AMOUNT_FIELD.test(n))) return { level: '', step: null };
    if (el.pays || el.kind === 'payment' || signIn(el, snap, true) || (page.level === 'stop' && (el.form || FIELD_ROLES.has(el.role)))) return { level: 'stop', step: stepOf(el, 'enter') };
    return { level: page.level === 'ask' && (el.form || FIELD_ROLES.has(el.role)) ? 'ask' : '', step: null };
  }
  const words = wordsOf(el);
  const foreign = foreignPrice(el);
  if (el.pays || words === 'firm' || foreign === 'firm' || linkPays(el) || signIn(el, snap) || (page.level === 'stop' && acts(el) && !notPaying(el))) return { level: 'stop', step: stepOf(el) };
  if (words === 'maybe' || foreign === 'maybe' || (page.level && acts(el))) return { level: 'ask', step: null };
  return { level: '', step: null };
}
// the step the user does, for the answer: the name of the element; without one, its kind (the chat says it in the
// user's language: 'enter' Enter in a field, 'unnamed' a button without a name)
const stepOf = (el, kind = '') => {
  const text = String(el.label || namesOf(el)[0] || '').replace(/\s+/g, ' ').trim().slice(0, 120);
  return kind === 'enter' ? { text: '', kind: 'enter' } : text ? { text } : { text: '', kind: 'unnamed' };
};
// the press -> the user's step, or null (only 'stop'; 'ask' asks)
const pressStep = (el, snap, enter = false) => judge(el, snap, enter).step;

// The question before a click -> the step the user does ({ text } or { text: '', kind }), or null.
//   q: { type: 'confirm', text, element: { label, also, pays, toggle }, extra: { how } } (webtask-core.js askUser)
// snap: the page the question is about, if known. An address that places an order (extra.how 'address') is one too.
function userStepOf(q, snap = null) {
  if (!q || q.type !== 'confirm') return null;
  const how = q.extra && q.extra.how;
  if (how === 'address' && urlPays(q.text)) return { text: String(q.text || '').slice(0, 120) };
  if (!q.element || typeof q.element !== 'object') return null;
  return judge(q.element, snap, how === 'enter').step;
}

// runTask -> a runTask that stops at a step the user does: no question, no click; the answer says it (facts.userStep).
// The press itself is looked at too, also for a button that needed no question: a step that ends the task is not
// pressed, and one that is in doubt gets a question first.
function withUserSteps(runTask) {
  if (runTask && runTask.userSteps) return runTask;
  const checked = async (args) => {
    let userStep = null;
    let seen = null;                       // the page as the task saw it last
    const said = new Set();                // the elements the user said yes to on this page
    const signal = args.signal || {};
    const emit = typeof args.emit === 'function' ? args.emit : () => {};
    const stopAt = (step) => { userStep = userStep || step; signal.stopped = true; };  // the task ends here; nothing is pressed
    const keyOf = (el) => (el ? `${el.i}|${el.label || ''}` : '');
    const sameAs = (url) => seen && (!url || String(url).split('#')[0] === String(seen.url || '').split('#')[0]);
    const ask = async (q) => {
      const step = userStepOf(q, sameAs(q && q.url) ? seen : null);
      if (step) { stopAt(step); return { ok: false }; }
      const res = await args.ask(q);
      if (res && res.ok && q && q.element) said.add(keyOf(q.element));
      return res;
    };
    // a step in doubt that came without a question: asked here; -> true to go on
    const askFirst = async (el, extra) => {
      if (said.has(keyOf(el))) return true;
      const res = await args.ask({ type: 'confirm', text: el.label || '', url: seen && seen.url, element: el, extra });
      return Boolean(res && res.ok) && !signal.stopped;
    };
    const elementAt = (i) => (seen && Array.isArray(seen.elements) ? seen.elements.find((e) => e && e.i === i) : null);
    const b = args.browser;
    const browser = b && typeof b === 'object' ? Object.assign(Object.create(b), {
      snapshot: async (...a) => { const s = await b.snapshot(...a); if (s && typeof s === 'object') { if (!sameAs(s.url)) said.clear(); seen = s; } return s; },
      open: async (url, ...rest) => {
        if (urlPays(url)) { stopAt({ text: String(url).slice(0, 120) }); return undefined; }
        return b.open(url, ...rest);
      },
      click: async (i, ...rest) => {
        const el = elementAt(i);
        const j = judge(el, seen);
        if (j.level === 'stop') { stopAt(j.step); return { stopped: 'taken' }; }
        if (j.level === 'ask' && !(await askFirst(el, el.unnamed ? { how: 'unnamed' } : {}))) return signal.stopped ? { stopped: 'taken' } : { refused: true };
        return b.click(i, ...rest);
      },
      type: async (i, text, enter, ...rest) => {
        const el = elementAt(i) || {};
        const j = enter ? judge(el, seen, true) : { level: '' };
        if (j.level === 'stop') { stopAt(j.step); return { stopped: 'taken' }; }
        if (j.level === 'ask' && !(await askFirst(el, { how: 'enter', value: String(text || '').slice(0, 2000) }))) return signal.stopped ? { stopped: 'taken' } : { refused: true };
        return b.type(i, text, enter, ...rest);
      },
    }) : b;
    const r = await runTask({ ...args, browser, signal, ask, emit: (e) => { if (!(userStep && e && e.type === 'stopped')) emit(e); } });
    if (!userStep) return r;
    const facts = { userStep };
    emit({ type: 'answer', text: '', facts });
    // not 'done': a scheduled run keeps its last answer and compares nothing (schedule-core.js recordRun)
    return { ...r, status: 'stopped', answer: '', facts, steps: (r && r.steps) || [] };
  };
  checked.userSteps = true;
  return checked;
}

module.exports = { withUserSteps, userStepOf, pressStep, judge, paysWords, payPage, pageLevel, PAY_WORDS };
