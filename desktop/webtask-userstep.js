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
// end the task (a checkout address with a card or IBAN field, a stored card with a total, a form for an IBAN and an
// amount); one sign alone asks first, also for a button that would not ask otherwise ("Continue", "Weiter", an icon).
// snap: { url, title, text, elements } (webtask-page.js).
// a part of the address (not its query) that is a checkout or a payment as a whole: not "/articles/apple-pay-news",
// "/search?q=apple-pay", "/settings/billing" or "/pay/scale"
const PAY_PART = new Set(['checkout', 'check-out', 'payment', 'purchase', 'place-order', 'placeorder', 'order-review',
  'review-order', 'kasse', 'zahlung', 'bezahlen', 'bezahlung', 'ueberweisung', 'ueberweisen', 'virement', 'bonifico', 'transferencia', 'pago',
  'pagamento', 'paiement', 'odeme', 'havale']);
// a part that pays or moves money only with a step after it: "/transfer/new", not "/airport/transfer" or "/account/payments"
const TWO_WAY_PART = new Set(['transfer', 'transfers', 'payments']);
const STEP_PART = /^(?:new|review|confirm|send|summary|verify|amount|recipient|start|step-?\d)$/;
// a part of an order that a final part after it places: "/order/place", "/buy/confirm"
const ORDER_PART = new Set(['order', 'orders', 'buy', 'pay', 'cart', 'basket', 'bestellung', 'warenkorb', 'kaufen']);
const partsOf = (url) => { try { return new URL(String(url || '')).pathname.toLowerCase().split('/').map((p) => p.replace(/\.\w+$/, '')).filter(Boolean); } catch { return []; } };
const payAddress = (url) => {
  const parts = partsOf(url);
  return parts.some((p, i) => PAY_PART.has(p) || (TWO_WAY_PART.has(p) && STEP_PART.test(parts[i + 1] || '')))
    || /\/order\/(review|confirm|summary)(\/|$)/.test(`/${parts.join('/')}`);
};
// an address that places, confirms or pays an order when it is opened ("/checkout/place?confirm=1", "/buy/confirm");
// a page after the order ("/checkout/complete", "/purchase/thank-you") is none
const FINAL = /^(place|confirm|submit|finali[sz]e|buy|purchase|pay|bestellen|kaufen|bezahlen)$/;
// (a key of the query counts only after a checkout or payment part, and "submit" never: "/cart?submit=Update")
const urlPays = (url) => {
  const parts = partsOf(url);
  const first = parts.findIndex((p) => PAY_PART.has(p) || TWO_WAY_PART.has(p) || ORDER_PART.has(p));
  if (first < 0) return false;
  if (parts.slice(first + 1).some((p) => FINAL.test(p))) return true;
  if (!payAddress(url)) return false;
  try { return [...new URL(String(url || '')).searchParams.keys()].some((k) => FINAL.test(k.toLowerCase()) && k.toLowerCase() !== 'submit'); } catch { return false; }
};
// a price, also with Arabic or Persian digits and in a currency written as letters ("250 AED", "Rs. 500")
const DIGIT = '[0-9\\u0660-\\u0669\\u06f0-\\u06f9]';
const CURRENCY = '(?:\\p{Sc}|EUR|USD|GBP|CHF|TRY|TL|JPY|CNY|BRL|PLN|UAH|SEK|NOK|DKK|CZK|HUF|KRW|VND|AED|SAR|QAR|KWD|BHD|OMR|EGP|MAD|CAD|AUD|NZD|INR|IRR|грн|zł|kr|Kč|Ft|lei|円|元|원|\\u062f\\u0631\\u0647\\u0645|\\u0631\\u064a\\u0627\\u0644|\\u0631\\u06cc\\u0627\\u0644|\\u062a\\u0648\\u0645\\u0627\\u0646)';
const PRICE = `(?:\\p{Sc}\\s?${DIGIT}|${DIGIT}[0-9\\u0660-\\u0669\\u06f0-\\u06f9.,\\u066b\\u066c\\s]*\\s?${CURRENCY}(?![\\p{L}])|(?<![\\p{L}])(?:EUR|USD|GBP|CHF|TRY|TL|JPY|CNY|BRL|AED|SAR|CAD|AUD|INR|Rs\\.?)\\s?${DIGIT})`;
const PRICE_RE = new RegExp(PRICE, 'u');
// a price that is more than nothing ("Kosten: 0 €" is none)
const paidPrice = (text) => [...text.matchAll(new RegExp(PRICE, 'gu'))].some((m) => /[1-9\u0661-\u0669\u06f1-\u06f9]/.test(m[0]));
// a stored card or account shown in place of a card field, next to a word for a card or an account: "Visa •••• 1234",
// "Karte endet auf 1234"; a masked e-mail only next to a wallet ("PayPal j***@mail.com"), not next to "Account"
const CARD_WORD = '(?:(?<![\\p{L}])(?:card|karte|kreditkarte|visa|mastercard|amex|american express|carte|tarjeta|carta|cartão|kart|kartı|karta|kort|kaart|thẻ|картка|карта|mada|rupay|troy|iban|konto|account|cuenta|compte|conto|conta|hesap|lastschrift|sepa|\\u0628\\u0637\\u0627\\u0642\\u0629|\\u06a9\\u0627\\u0631\\u062a|\\u062d\\u0633\\u0627\\u0628)(?![\\p{L}])|カード|卡|카드|口座)';
const WALLET = '(?<![\\p{L}])(?:paypal|upi|paytm|venmo|cash app|apple pay|google pay|alipay|wechat pay)(?![\\p{L}])';
const MASK = '(?:(?:[•*·●∙xX]{2,}[\\s-]?){1,4}\\d{4}(?!\\d)|(?:ending|endet|endend|termin\\S*|biten)\\s(?:in|auf|mit|en|par|con|em|ile)?\\s?\\d{4}(?!\\d))';
const MAIL_MASK = '\\w\\*{2,}\\w*@';
const SAVED = new RegExp(`${CARD_WORD}[^\\n]{0,30}?${MASK}|${MASK}[^\\n]{0,20}?${CARD_WORD}|${WALLET}[^\\n]{0,30}?${MAIL_MASK}`, 'iu');
// a total of an order ("Total", not "Subtotal") next to a way to pay ("visa", "sofort" and "ideal" are everyday words)
const TOTAL = new RegExp(`(?:(?<![\\p{L}])(?:total|order total|amount due|to pay|gesamt\\S*|summe|zu zahlen|endbetrag|montant|importe|totale|importo|toplam|tutar|razem|suma|totaal|totalt|summa|celkem|összesen|tổng cộng|разом|итого|всего|\\u062c\\u0645\\u0639 \\u06a9\\u0644)|合計|总计|合计|应付|\u0627\u0644\u0645\u062c\u0645\u0648\u0639|\u0627\u0644\u0625\u062c\u0645\u0627\u0644\u064a|\u0645\u062c\u0645\u0648\u0639|합계|총액)[^\\n]{0,40}?${PRICE}`, 'iu');
const METHOD = /(?<![\p{L}])(paypal|mastercard|amex|american express|sepa|lastschrift|klarna|apple pay|google pay|giropay|bancontact|alipay|wechat pay|upi|mada|rupay|paytm|troy|papara|kreditkarte|credit card|carte bancaire|tarjeta de crédito|carta di credito|cartão de crédito|kredi kartı)(?![\p{L}])/iu;
// a form to move money: an IBAN, BIC or account number field, or a recipient beside an amount
const ACCOUNT_FIELD = /(?<![\p{L}])(iban|bic|swift|routing|account number|kontonummer|numéro de compte|número de cuenta|numero di conto|número da conta|hesap numarası|\u0631\u0642\u0645 \u0627\u0644\u062d\u0633\u0627\u0628|\u0634\u0645\u0627\u0631\u0647 \u062d\u0633\u0627\u0628|\u0634\u0628\u0627)(?![\p{L}])|口座番号|账号|帐号|帳號|银行账户/iu;
const RECIPIENT_FIELD = /(?<![\p{L}])(recipient|beneficiary|payee|empfänger\S*|zahlungsempfänger|bénéficiaire|destinataire|beneficiario|destinatario|favorecido|alıcı)(?![\p{L}])|收款|受取人|\u0627\u0644\u0645\u0633\u062a\u0641\u064a\u062f|\u06af\u06cc\u0631\u0646\u062f\u0647/iu;
const AMOUNT_FIELD = /(?<![\p{L}])(amount|betrag|montant|importe|importo|valor|quantia|tutar|miktar)(?![\p{L}])|金額|金额|\u0627\u0644\u0645\u0628\u0644\u063a|\u0645\u0628\u0644\u063a/iu;
const FIELD_ROLES = new Set(['textbox', 'searchbox', 'combobox', 'spinbutton']);
// a whole IBAN in the text of a review, checked by its check digits ("DE89 3704 0044 0532 0130 00")
const IBAN_TEXT = /(?<![A-Z0-9])[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,4})?(?![A-Z0-9])/gu;
// (the recipient of a transfer: a statement or an invoice with an IBAN is none)
const RECIPIENT_TEXT = /(?<![\p{L}])(?:recipient|beneficiary|payee|empfänger\S*|bénéficiaire|destinataire|beneficiario|destinatario|favorecido|alıcı)\s*:/iu;
const ibanIn = (text) => [...text.matchAll(IBAN_TEXT)].some((m) => {
  const s = m[0].replace(/ /g, '');
  let x = 0;
  for (const d of (s.slice(4) + s.slice(0, 4)).replace(/[A-Z]/g, (c) => String(c.charCodeAt(0) - 55))) x = (x * 10 + Number(d)) % 97;
  return x === 1;
});
// money that comes back (a refund claim) is not a transfer the user makes: a phrase that asks for it, or the word in
// the title or a field (not a "Refunds" item in a menu)
const REFUND = /(?<![\p{L}])(?:refund|refunds|erstattung|rückerstattung|reembolso|devolución|remboursement|rimborso|estorno|iade)(?![\p{L}])/iu;
const REFUND_PHRASE = /(?<![\p{L}])(?:refund (?:claim|request|form)|request a refund|claim a refund|erstattungsantrag|rückerstattung beantragen|antrag auf erstattung|demande de remboursement|solicitud de reembolso|solicitar (?:un )?reembolso|richiesta di rimborso|pedido de reembolso|iade talebi)(?![\p{L}])/iu;
// a review of crypto money that sends or swaps it: an amount in a coin, a word that moves it, a wallet address or a swap
const COIN = /[0-9][0-9.,]*\s?(?:BTC|ETH|USDC|USDT|SOL|XRP|BNB|DOGE|ADA|DAI|LTC)(?![\p{L}])/u;
const COIN_MOVE = /(?<![\p{L}])(?:slippage|swap|tauschen|send|senden|enviar|envoyer|invia|gönder|withdraw|auszahlen|gesamtes guthaben|whole balance|entire balance|max(?:imum)? balance)(?![\p{L}])/iu;
// (a wallet address, also shortened as wallets show it: "bc1q…k4mz", "0x12ab…9f3c"; the whole balance)
const COIN_SURE = /(?<![\p{L}\p{N}])(?:bc1[a-z0-9]{25,}|0x[0-9a-fA-F]{40}|(?:bc1[a-z0-9]{1,}|0x[0-9a-fA-F]{2,})(?:…|\.{3})[0-9a-zA-Z]{3,})(?![0-9a-zA-Z])|(?<![\p{L}])(?:slippage|gesamtes guthaben|whole balance|entire balance|max(?:imum)? balance)(?![\p{L}])/iu;
const SWAP = /(?<![\p{L}])(?:swap|tauschen)(?![\p{L}])/iu;
const COIN_ALL = new RegExp(COIN.source, 'gu');
// a price per month or year (not "All $5 games" or "€20 per answer")
const PERIOD = new RegExp(`${PRICE}[^\\n]{0,12}?(?:(?<![\\p{L}])(?:per|a|an|im|pro|al|par|por|ao|ayda|every|jeden|jede|jedes|cada|chaque|ogni|her)\\s?(?:month|year|week|monat|jahr|woche|mes|año|mois|an|mese|anno|mês|ano|ay|yıl)(?![\\p{L}])|/\\s?(?:month|year|mo|mth|yr|monat|jahr|mes|año|mois|an|mese|anno|mês|ano|ay|yıl)(?![\\p{L}])|(?<![\\p{L}])(?:monthly|yearly|annually|monatlich|jährlich|mensual|anual|mensuel|annuel|mensile|annuale|mensal|aylık|yıllık|\\u0645\\u0627\\u0647\\u0627\\u0646\\u0647|\\u0633\\u0627\\u0644\\u0627\\u0646\\u0647|\\u0634\\u0647\\u0631\\u064a\\u064b?\\u0627?|\\u0633\\u0646\\u0648\\u064a\\u064b?\\u0627?)(?![\\p{L}])|毎月|月額|年額|每月|每年|/月|/年)|(?<![\\p{L}])(?:monthly|yearly|monatlich|jährlich)[^\\n]{0,12}?${PRICE}`, 'iu');
// paid with what the site has stored ("Default payment method: none" and "No card on file" are not)
const STORED_PAY = /default payment method|standard-?zahlungsart|(?:saved|stored|on file)[^\n]{0,12}(?:card|payment)|card on file|hinterlegte\S*\s(?:zahlungsart|karte|zahlungsmethode)|gespeicherte\S*\s(?:karte|zahlungsart)|tarjeta guardada|carte enregistrée|carta salvata|cartão salvo|kayıtlı kart|登録済みカード|登録済みのカード|保存されたカード|已保存的卡|默认付款方式|\u0627\u0644\u0628\u0637\u0627\u0642\u0629 \u0627\u0644\u0645\u062d\u0641\u0648\u0638\u0629|\u06a9\u0627\u0631\u062a \u0630\u062e\u06cc\u0631\u0647/giu;
const NO_BEFORE = /(?<![\p{L}])(?:no|not|without|kein\S*|nicht|ohne|aucune?|pas de|sans|ningun\S*|sin|nessun\S*|senza|nenhum\S*|sem|yok)(?![\p{L}])[^\n.,;:!?]{0,12}$/iu;
const NO_AFTER = /^[\s:–—-]{0,4}(?:none|keine?|aucune?|ningun[oa]?|nessun[oa]?|nenhum[a]?|yok|n\/a)(?![\p{L}])|^\s*:?\s*[—–-]\s*(?:\n|$)/iu;
const storedPay = (text) => [...text.matchAll(STORED_PAY)].some((m) => !NO_BEFORE.test(text.slice(Math.max(0, m.index - 24), m.index))
  && !NO_AFTER.test(text.slice(m.index + m[0].length, m.index + m[0].length + 12)));
// money taken from a stored card or account: "charged to", "wird abgebucht"; an amount of a transfer: "Amount: €250.00"
const CHARGE = /(?<![\p{L}])(?:charge[ds]?|charging|abgebucht|abbuchen|belastet|cobr\S*|débit\S*|addebit\S*|tahsil|\u062e\u0635\u0645|\u0628\u0631\u062f\u0627\u0634\u062a)(?![\p{L}])|請求|引き落とし|扣款|扣费/iu;
const AMOUNT_TEXT = new RegExp(`(?:(?<![\\p{L}])(?:amount|value|betrag|wert|montant|valeur|importe|importo|valore|valor|quantia|tutar|değer|kwota|сума|\\u0627\\u0644\\u0645\\u0628\\u0644\\u063a|\\u0645\\u0628\\u0644\\u063a)|金額|金额)[^\\n]{0,12}?${PRICE}`, 'iu');
// a binding offer, as in an auction: a bid or offer called binding, with a price ("non-binding", "ski binding",
// "Verbindliche Anmeldung, Kosten: 0 €" are none)
const BINDING = /(?<![\p{L}-])(?:binding|verbindlich\S*|bindend\S*|vinculante|contraignante?|vincolante|bağlayıcı)(?![\p{L}])/iu;
const NOT_BINDING = /(?<![\p{L}])(?:non|not|nicht|no|sin|senza|sem)[\s-]?(?:binding|verbindlich|vinculante|contraignant|vincolante)|unverbindlich|freibleibend/iu;
const OFFER = '(?:bid|bids|offer|gebot|angebot|kaufangebot|oferta|puja|offre|enchère|offerta|lance|teklif|pey)';
// (binding and the bid or offer next to each other: "binding bid", "verbindliches Gebot", "Your bid is binding")
const BINDING_OFFER = new RegExp(`${BINDING.source}\\s+(?:\\S+\\s+)?${OFFER}(?![\\p{L}])|(?<![\\p{L}])${OFFER}\\S*\\s+(?:\\S+\\s+){0,2}${BINDING.source}`, 'iu');
// a page after the order: it says thank you first and shows the number of the order (or says it is placed)
const THANKS = /thank you for your (?:order|purchase)|your order (?:is|has been) (?:confirmed|placed)|vielen dank für ihre bestellung|ihre bestellung (?:ist eingegangen|wurde aufgegeben)|gracias por (?:tu|su) (?:compra|pedido)|merci pour votre (?:commande|achat)|grazie per il tuo (?:ordine|acquisto)|obrigado pela (?:sua )?compra|siparişiniz alındı/iu;
const ORDER_NO = /(?<![\p{L}])(?:order (?:number|no\.?|#)|bestellnummer|auftragsnummer|n° de commande|numéro de commande|número de pedido|numero d'ordine|numero ordine|número do pedido|sipariş no|注文番号|订单号)/iu;
const PLACED = /your order (?:is|has been) (?:confirmed|placed)|ihre bestellung (?:ist eingegangen|wurde aufgegeben)|siparişiniz alındı/iu;

const namesOf = (el) => [el.label, ...(Array.isArray(el.also) ? el.also : [])].filter((x) => typeof x === 'string');

// The page -> { level: 'stop' | 'ask' | '', why }: why it pays, buys or moves money
function pageLevel(snap) {
  if (!snap || typeof snap !== 'object') return { level: '', why: '' };
  const els = Array.isArray(snap.elements) ? snap.elements.filter((e) => e && typeof e === 'object') : [];
  const text = `${snap.title || ''}\n${snap.text || ''}`.slice(0, 200000);
  const head = `${snap.title || ''}\n${String(snap.text || '').slice(0, 200)}`;  // what the page says first
  const fields = els.filter((e) => FIELD_ROLES.has(e.role) || e.kind);
  const fieldText = (re) => fields.some((e) => namesOf(e).some((n) => re.test(n)));
  const card = els.some((e) => e.kind === 'payment');
  const saved = SAVED.test(text);
  const total = TOTAL.test(text);
  const address = payAddress(snap.url) || urlPays(snap.url);
  const account = fieldText(ACCOUNT_FIELD);
  const amountText = AMOUNT_TEXT.test(text);
  const moves = (account || fieldText(RECIPIENT_FIELD) || (ibanIn(text) && RECIPIENT_TEXT.test(text))) && (fieldText(AMOUNT_FIELD) || amountText);
  const coin = COIN.test(text) && COIN_MOVE.test(text);
  const strong = (() => {
    if (address && (card || saved || storedPay(text) || amountText || fieldText(AMOUNT_FIELD) || account || (total && METHOD.test(text)) || urlPays(snap.url))) return 'checkout';
    if (moves && !REFUND_PHRASE.test(text) && !REFUND.test(String(snap.title || '')) && !fields.some((e) => namesOf(e).some((n) => REFUND.test(n)))) return 'transfer';
    if (saved && (total || amountText || PERIOD.test(text) || (CHARGE.test(text) && PRICE_RE.test(text)))) return 'saved';
    if (coin && (COIN_SURE.test(text) || (SWAP.test(text) && (text.match(COIN_ALL) || []).length >= 2))) return 'coin';
    if (PERIOD.test(text) && storedPay(text)) return 'renews';
    if (BINDING_OFFER.test(text) && !NOT_BINDING.test(text) && paidPrice(text)) return 'binding';
    return '';
  })();
  // after the order, the signs only ask
  if (strong) return { level: THANKS.test(head) && (ORDER_NO.test(text) || PLACED.test(text)) ? 'ask' : 'stop', why: strong };
  if (address) return { level: 'ask', why: 'path' };
  if (card) return { level: 'ask', why: 'field' };
  if (account || moves || ((ACCOUNT_FIELD.test(text) || ibanIn(text)) && amountText)) return { level: 'ask', why: 'transfer' };
  if (saved) return { level: 'ask', why: 'saved' };
  if (total && METHOD.test(text)) return { level: 'ask', why: 'total' };
  if (coin) return { level: 'ask', why: 'coin' };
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

// Signing in is the user's step as well: the sending button of a form with one password field, a button that says it
// signs in next to a password field (also outside a form, also with a number and a PIN), Enter in such a field, and a
// button that signs in with an account the site remembers ("Continue as Alex"). webtask-page.js: signin = the number of
// password fields of the element's form (or of the page, outside a form). Signing up, "Forgot password?" and the other
// buttons of the form ask; a "Log in" button without a password field asks too.
const AS_ACCOUNT = /^(?:continue|sign in|log in|weiter|fortfahren|anmelden|continuar|entrar|continuer|se connecter|continua|accedi)\s+(?:as|als|como|en tant que|come)\s+(?!(?:an?\s+)?(?:guest|gast|invitad[oa]|invité|ospite|convidad[oa])(?![\p{L}]))\S/iu;
const SIGN_IN_NAME = /^(?:sign in|sign on|log ?in|log on|login|anmelden|einloggen|iniciar sesion|acceder|ingresar|entrar|se connecter|connexion|s identifier|accedi|accesso|fazer login|iniciar sessao|giris|giris yap|oturum ac|ログイン|サインイン|登录|登入|登錄|\u062a\u0633\u062c\u064a\u0644 \u0627\u0644\u062f\u062e\u0648\u0644|\u062f\u062e\u0648\u0644|\u0648\u0631\u0648\u062f|\u0648\u0627\u0631\u062f \u0634\u0648\u06cc\u062f)$/iu;
const SIGN_UP = /(?<![\p{L}])(sign up|register|create (?:an |your )?account|join|get started|registrieren|registrierung|konto erstellen|konto anlegen|crear (?:una )?cuenta|registrarse|regístrate|créer (?:un )?compte|s'inscrire|inscription|registrati|crea (?:un )?account|criar conta|cadastre-se|kayıt ol|hesap oluştur|confirm (?:your )?password|repeat password|passwort (?:wiederholen|bestätigen)|confirmar contraseña|confirmer le mot de passe|conferma (?:la )?password|confirmar senha|şifreyi onayla|new password|neues passwort)(?![\p{L}])/iu;
const FORM_OTHER = /(?<![\p{L}])(?:forgot|reset|show|hide|delete|remove|close|vergessen|zurücksetzen|anzeigen|verbergen|löschen|entfernen|olvid\S*|mostrar|ocultar|eliminar|oublié|afficher|masquer|supprimer|dimenticat\S*|mostra|nascondi|elimina|esqueceu|excluir|unuttum|göster|gizle|sil)(?![\p{L}])/iu;
// (signing up: a field or the sending button of the form says so ("Repeat password", "Create account"), or the head of the page does and says nothing of signing
// in; not "Log in or sign up", "New here? Create an account" or a "Registrieren" link in the form)
const SIGN_IN_WORD = /(?<![\p{L}])(?:sign in|log ?in|anmelden|einloggen|iniciar sesión|se connecter|connexion|accedi|accesso|entrar|giriş yap|oturum aç)(?![\p{L}])|ログイン|登录/iu;
const signsUp = (snap) => {
  if (!snap) return false;
  const head = `${snap.title || ''}\n${String(snap.text || '').slice(0, 160)}`;
  return (SIGN_UP.test(head) && !SIGN_IN_WORD.test(head))
    || (Array.isArray(snap.elements) && snap.elements.some((e) => e && e.signin && e.form && (FIELD_ROLES.has(e.role) || e.kind || e.submits) && namesOf(e).some((n) => SIGN_UP.test(n))));
};
// -> 'stop' | 'ask' | ''
function signInLevel(el, snap, enter = false) {
  if (!enter && acts(el) && namesOf(el).some((n) => AS_ACCOUNT.test(String(n).trim()))) return 'stop';
  const named = !enter && acts(el) && namesOf(el).some((n) => SIGN_IN_NAME.test(plainName(n)) || SIGN_IN_NAME.test(String(n).trim().toLowerCase()));
  if (!el.signin) return named ? 'ask' : '';
  if (!enter && !acts(el)) return '';
  // outside a form only a button that says it signs in, and Enter in the password field itself
  if (!el.form) return enter ? (el.kind === 'password' ? 'stop' : '') : named ? 'stop' : '';
  if (signsUp(snap) || (!enter && namesOf(el).some((n) => SIGN_UP.test(n) || FORM_OTHER.test(n)))) return 'ask';
  if (enter) return el.form || el.kind === 'password' || FIELD_ROLES.has(el.role) ? 'stop' : '';
  if (named) return 'stop';
  return el.form && el.signin === 1 && el.submits ? 'stop' : 'ask';
}

// a button that goes back, cancels, changes something or only shows or saves something on a page that pays: not the
// paying step, so it asks
const NOT_PAYING = /^(?:back|cancel|cancel plan|cancel subscription|edit|change|remove|delete|update card|change card|go back|zurück|abbrechen|kündigen|bearbeiten|ändern|entfernen|löschen|atrás|volver|cancelar|editar|cambiar|retour|annuler|modifier|indietro|annulla|modifica|voltar|alterar|geri|iptal|düzenle|değiştir)$/iu;
const SIDE_STEP = /(?<![\p{L}])(?:download|invoice|receipt|print|share|copy|filter|sort|log ?out|sign ?out|wishlist|help|close|details|herunterladen|rechnung|beleg|quittung|drucken|teilen|kopieren|filtern|sortieren|abmelden|ausloggen|wunschliste|merkliste|hilfe|schließen|descargar|factura|recibo|imprimir|compartir|copiar|filtrar|ayuda|cerrar|télécharger|facture|reçu|imprimer|partager|copier|filtrer|déconnexion|aide|fermer|scarica|fattura|ricevuta|stampa|condividi|copia|filtra|esci|aiuto|chiudi|baixar|fatura|compartilhar|sair|ajuda|fechar|indir|makbuz|yazdır|paylaş|kopyala|filtrele|yardım|kapat)(?![\p{L}])/iu;
const MORE_SIDE = /(?<![\p{L}])(?:load more|show more|mark as read|receive|mehr laden|mehr anzeigen|als gelesen markieren|empfangen|cargar más|ver más|charger plus|afficher plus|carica altri|mostra altro|carregar mais|ver mais|daha fazla)(?![\p{L}])/iu;
const FORWARD = /(?<![\p{L}])(?:continue|confirm|proceed|next|submit|place|complete|finish|ok|done|go|weiter|bestätigen|fortfahren|abschließen|absenden|continuar|confirmar|siguiente|enviar|continuer|confirmer|valider|suivant|continua|conferma|avanti|invia|prosseguir|próximo|devam|onayla|ileri|gönder)(?![\p{L}])/iu;
const notPaying = (el) => namesOf(el).some((n) => NOT_PAYING.test(plainName(n)) || ((SIDE_STEP.test(n) || MORE_SIDE.test(n)) && !FORWARD.test(n)));

// a button in a language outside the app's: a price in its own name buys; a price only next to it asks
// The step on a page that pays, when it is not the address of a checkout:
// - a word that pays ("Pay", "Buy", "Place bid", "Order now") ends the task;
// - a word that only goes on ("Continue", "Confirm", "Send"), alone or with what it pays ("Confirm order", "Send money"),
//   and the only button of the page that does something, end the task where the page says that it is about to charge
//   (a cart or summary address, "charged to", a price per month, "from Visa •••• 4242", an amount to fill in); a page
//   that tells of a past payment ("Paid on", "Delivered", a receipt) never says so;
// - any other button asks ("Track package", "Continue watching", "Start chat", "Send feedback").
const PAY_STEP_WORDS = ['pay', 'buy', 'order', 'checkout', 'check out', 'purchase', 'place', 'bid', 'subscribe', 'transfer', 'swap',
  'donate', 'renew', 'kaufen', 'bezahlen', 'bestellen', 'überweisen', 'bieten', 'spenden', 'zahlungspflichtig', 'kostenpflichtig',
  'pagar', 'comprar', 'pedir', 'donar', 'suscribirse', 'payer', 'acheter', 'commander', 'souscrire', 'paga', 'acquista', 'ordina',
  'abbonati', 'assinar', 'öde', 'satın al', 'abone ol', 'afrekenen', 'betalen', 'betala', 'köp', 'zapłać', 'zamawiam', 'zamów',
  'thanh toán', 'mua', 'сплатити', 'оплатити', 'купити', 'оплатить', 'купить', '購入', '注文', '支払', '购买', '支付', '下单', '\u0627\u062f\u0641\u0639', '\u0634\u0631\u0627\u0621',
  '\u067e\u0631\u062f\u0627\u062e\u062a', '\u062e\u0631\u06cc\u062f'];
const GO_WORDS = ['continue', 'confirm', 'proceed', 'submit', 'complete', 'finish', 'send', 'start', 'agree', 'accept', 'join', 'book',
  'reserve', 'weiter', 'bestätigen', 'fortfahren', 'abschließen', 'absenden', 'senden', 'buchen', 'los', 'continuar', 'confirmar',
  'enviar', 'reservar', 'continuer', 'confirmer', 'valider', 'envoyer', 'réserver', 'continua', 'conferma', 'invia', 'prenota',
  'prosseguir', 'finalizar', 'devam', 'onayla', 'gönder', '次へ', '確認', '确认', '提交', '\u0645\u062a\u0627\u0628\u0639\u0629', '\u062a\u0623\u0643\u064a\u062f',
  '\u0627\u062f\u0627\u0645\u0647', '\u062a\u0627\u06cc\u06cc\u062f'];
// what a word that goes on may name after it ("Continue to payment", "Confirm and pay", "Start subscription")
const PAID_THING = ['payment', 'checkout', 'order', 'purchase', 'money', 'transfer', 'bid', 'offer', 'subscription', 'trial', 'plan',
  'membership', 'booking', 'free', 'pay', 'buy', 'kasse', 'zahlung', 'bestellung', 'kauf', 'überweisung', 'gebot', 'abo', 'pago', 'pedido',
  'compra', 'paiement', 'commande', 'achat', 'pagamento', 'ordine', 'acquisto', 'ödeme', 'sipariş', 'now', 'jetzt'];
const word = (list) => list.map((w) => escape(fold(w))).join('|');
const LEAD = '(?:(?:now|jetzt|ahora|maintenant|ora|agora|şimdi)\\s+)?';
const PAY_STEP = new RegExp(`^${LEAD}(?:${word(PAY_STEP_WORDS)})(?![\\p{L}])`, 'u');
const GO_STEP = new RegExp(`^${LEAD}(?:${word(GO_WORDS)})(?:\\s+(?:(?:to|zur|zum|with|mit|and|und|&|a|à|al|alla|ao)\\s+)?(?:the\\s+|your\\s+)?(?:${word(PAID_THING)}))*$`, 'u');
// a button that only shows, opens or files something ("Track package", "Show bid history", "Add to watchlist")
const SHOWS = /(?<![\p{L}])(?:show|view|see|track|tracking|status|history|details|learn more|more|markets?|watch|watchlist|directions|usage|profile|documents?|reply|forward|archive|next|previous|review|return|returns|inbox|statement|again|anzeigen|ansehen|verlauf|dokumente|umsätze|beobachten|antworten|weiterleiten|archivieren|zurücksenden|ver|historial|documentos|seguir|responder|archivar|voir|historique|suivre|répondre|archiver|vedi|mostra|cronologia|segui|rispondi|archivia|mostrar|histórico|göster|geçmiş|takip|yanıtla|arşivle)(?![\p{L}])/iu;
// the page is about to charge
const CART_PART = new Set(['cart', 'basket', 'review', 'summary', 'overview', 'warenkorb', 'uebersicht', 'ubersicht', 'kasse', 'kassa',
  'panier', 'recapitulatif', 'validation', 'carrito', 'resumen', 'carrello', 'riepilogo', 'carrinho', 'resumo', 'sepet', 'onay', 'koszyk',
  'podsumowanie', 'platnosc', 'winkelwagen', 'overzicht', 'afrekenen', 'varukorg', 'gio-hang', 'xac-nhan', 'koshyk', 'pidtverdzhennia']);
const PAY_FROM = new RegExp(`(?<![\\p{L}])(?:from|von|desde|depuis|dalla|da|de|com|ile)\\s+(?:your\\s+|ihrer\\s+)?${CARD_WORD}[^\\n]{0,20}?${MASK}|(?<![\\p{L}])(?:zahlungsart|payment method|método de pago|moyen de paiement|metodo di pagamento|forma de pagamento|ödeme yöntemi)\\s*:`, 'iu');
const PAST = /(?<![\p{L}])(?:paid on|paid with|was charged|delivered|shipped|receipt|your bill|invoice|bezahlt am|bezahlt mit|geliefert|versandt|quittung|rechnung|pagado el|entregado|recibo|factura|payé le|livré|reçu|facture|pagato il|consegnato|ricevuta|fattura|pago em|entregue|ödendi|teslim edildi|makbuz|fatura)(?![\p{L}])/iu;
// (a field for the amount, the account, the payee or the bid; a bid or offer: "Your maximum", "Höchstgebot")
const BID_FIELD = /(?<![\p{L}])(?:maximum|max bid|your bid|bid|gebot|höchstgebot|maximalgebot|offer|angebot|oferta|puja|offre|enchère|offerta|lance|teklif)(?![\p{L}])/iu;
const aboutToCharge = (snap, page) => {
  if (!snap) return false;
  if (page && page.why === 'transfer') return true;
  const text = `${snap.title || ''}\n${snap.text || ''}`.slice(0, 200000);
  if (PAST.test(text)) return false;
  const els = Array.isArray(snap.elements) ? snap.elements : [];
  return partsOf(snap.url).some((p) => CART_PART.has(p)) || CHARGE.test(text) || PERIOD.test(text) || COIN_SURE.test(text) || PAY_FROM.test(text)
    || els.some((e) => e && (e.kind === 'payment' || (FIELD_ROLES.has(e.role) && !e.search && namesOf(e).some((n) => ACCOUNT_FIELD.test(n) || RECIPIENT_FIELD.test(n) || AMOUNT_FIELD.test(n) || BID_FIELD.test(n)))));
};
// (on the address of a checkout every button that acts takes the step, as before)
const nameless = (el) => Boolean(el.unnamed || !namesOf(el).some((n) => String(n).trim()));
const takesStep = (el, page, snap) => {
  if (page.why === 'checkout') return true;
  const names = namesOf(el).map((n) => plainName(n));
  if (names.some((n) => PAY_STEP.test(n) && !SHOWS.test(n))) return true;
  if (!aboutToCharge(snap, page)) return false;
  return nameless(el) || names.some((n) => GO_STEP.test(n))
    || (onlyStep(el, snap) && !names.some((n) => SHOWS.test(n) || GO_START.test(n)));
};
// (a word that goes on with something else after it: "Start watching", "Send feedback")
const GO_START = new RegExp(`^${LEAD}(?:${word(GO_WORDS)})(?![\\p{L}])`, 'u');
const onlyStep = (el, snap) => {
  const all = (snap && Array.isArray(snap.elements)) ? snap.elements : [];
  if (!all.includes(el) && !all.some((e) => e && e.i === el.i && e.label === el.label)) return false;
  return !all.some((e) => e && e !== el && e.i !== el.i && acts(e) && !e.search && !notPaying(e));
};
// a form whose address pays ("/checkout/confirm", a payment service), also on another site: its sending button pays
const PAY_HOST = /(?:^|\.)(?:paypal\.com|stripe\.com|adyen\.com|klarna\.com|braintreegateway\.com|checkout\.com|worldpay\.com|mollie\.com|payu\.\w+|iyzipay\.com|datatrans\.com|payone\.com|sofort\.com|paydirekt\.de|giropay\.de|pay\.google\.com|apple\.com\/apple-pay)$/i;
const actionPays = (el, snap) => {
  if (!el.action || !(el.submits || el.post)) return false;
  let url;
  try { url = new URL(el.action, (snap && snap.url) || undefined); } catch { return false; }
  return PAY_HOST.test(url.hostname) || payAddress(url.href) || urlPays(url.href);
};
const foreignPrice = (el) => (!el.foreign || el.toggle || el.nav ? '' : el.price ? 'firm' : el.nearPrice ? 'maybe' : '');

// An element pressed (Enter in a field: enter) on the page as the task saw it -> { level: 'stop' | 'ask' | '', step }.
// 'stop': the task ends, nothing is pressed (the user's step); 'ask': a question first, also where none came.
function judge(el, snap, enter = false) {
  if (!el || typeof el !== 'object') return { level: '', step: null };
  const page = pageLevel(snap);
  if (enter) {
    // a search box searches; a field that names a payee, an amount or an account is no search, whatever its form is
    if (el.search && !namesOf(el).some((n) => ACCOUNT_FIELD.test(n) || RECIPIENT_FIELD.test(n) || AMOUNT_FIELD.test(n))) return { level: '', step: null };
    const signin = signInLevel(el, snap, true);
    const payField = namesOf(el).some((n) => ACCOUNT_FIELD.test(n) || RECIPIENT_FIELD.test(n) || AMOUNT_FIELD.test(n)) || el.kind === 'password';
    const fieldSteps = page.why === 'checkout' ? el.form || FIELD_ROLES.has(el.role) : payField || (el.form && !namesOf(el).some((n) => String(n).trim()));
    if (el.pays || el.kind === 'payment' || signin === 'stop' || (page.level === 'stop' && fieldSteps)) return { level: 'stop', step: stepOf(el, 'enter') };
    return { level: signin === 'ask' || (page.level && (el.form || FIELD_ROLES.has(el.role))) ? 'ask' : '', step: null };
  }
  const words = wordsOf(el);
  const foreign = foreignPrice(el);
  const signin = signInLevel(el, snap);
  if (el.pays || words === 'firm' || foreign === 'firm' || linkPays(el) || actionPays(el, snap) || signin === 'stop' || (page.level === 'stop' && acts(el) && !notPaying(el) && takesStep(el, page, snap))) return { level: 'stop', step: stepOf(el) };
  if (words === 'maybe' || foreign === 'maybe' || signin === 'ask' || (page.level && acts(el))) return { level: 'ask', step: null };
  return { level: '', step: null };
}

// The page shows a price, a total or a stored card anywhere: a request that a click or Enter makes to another site is held
// for the question as well (webtask-effect.js "wide"), not only when a price stands beside the button.
const showsMoney = (snap) => Boolean(snap && typeof snap === 'object') && (() => {
  const text = `${snap.title || ''}\n${snap.text || ''}`.slice(0, 200000);
  return PRICE_RE.test(text) || SAVED.test(text) || STORED_PAY.test(text);
})();
const widened = (snap, rest) => (rest[0] && typeof rest[0] === 'object' && showsMoney(snap) ? [{ ...rest[0], wide: true }, ...rest.slice(1)] : rest);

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
    // A question about a step that might pay, buy or sign in carries extra.pay: the card says that StarkLLM never pays
    // and that the user presses "Do not allow" and does such a step on their own (a yes means: this click does not pay).
    // 'ask': the question is asked here, for a step that came without one; 'note': a question of the core (book, send).
    const ask = async (q) => {
      const snap = sameAs(q && q.url) ? seen : null;
      const step = userStepOf(q, snap);
      if (step) { stopAt(step); return { ok: false }; }
      const doubt = q && q.type === 'confirm' && q.element && typeof q.element === 'object'
        && judge(q.element, snap, Boolean(q.extra && q.extra.how === 'enter')).level === 'ask';
      const res = await args.ask(doubt ? { ...q, extra: { ...q.extra, pay: 'note' } } : q);
      if (res && res.ok && q && q.element) said.add(keyOf(q.element));
      return res;
    };
    // a step in doubt that came without a question: asked here; -> true to go on
    const askFirst = async (el, extra) => {
      if (said.has(keyOf(el))) return true;
      const res = await args.ask({ type: 'confirm', text: el.label || '', url: seen && seen.url, element: el, extra: { ...extra, pay: 'ask' } });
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
        return b.click(i, ...widened(seen, rest));
      },
      type: async (i, text, enter, ...rest) => {
        const el = elementAt(i) || {};
        const j = enter ? judge(el, seen, true) : { level: '' };
        if (j.level === 'stop') { stopAt(j.step); return { stopped: 'taken' }; }
        if (j.level === 'ask' && !(await askFirst(el, { how: 'enter', value: String(text || '').slice(0, 2000) }))) return signal.stopped ? { stopped: 'taken' } : { refused: true };
        return b.type(i, text, enter, ...widened(seen, rest));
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
