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
  // de
  'kaufen', 'jetzt kaufen', 'kauf abschließen', 'kauf bestätigen', 'zahlen', 'bezahlen', 'jetzt bezahlen', 'zahlungspflichtig bestellen',
  'kostenpflichtig bestellen', 'zur kasse', 'zur zahlung', 'bestellung abschicken', 'bestellung abschließen', 'jetzt bestellen', 'überweisen',
  'überweisung', 'geld senden', 'einzahlen', 'auszahlen', 'aufladen', 'spenden', 'gebot abgeben',
  // es
  'comprar', 'comprar ahora', 'pagar', 'pagar ahora', 'finalizar compra', 'realizar pedido', 'hacer pedido', 'tramitar pedido',
  'confirmar pedido', 'confirmar compra', 'transferir', 'transferencia', 'enviar dinero', 'donar', 'depositar', 'pujar',
  // fr
  'acheter', 'acheter maintenant', 'payer', 'payer maintenant', 'paiement', 'passer la commande', 'valider la commande', 'commander',
  "finaliser l'achat", "confirmer l'achat", 'virement', 'effectuer un virement', "envoyer de l'argent", 'faire un don', 'enchérir',
  // it
  'acquista', 'acquista ora', 'compra', 'compra ora', 'paga', 'paga ora', 'pagamento', 'completa ordine', "conferma l'ordine",
  'conferma ordine', 'procedi al pagamento', 'ordina ora', 'bonifico', 'invia denaro', 'dona',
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

// The question before a click -> the step the user does ({ text }), or null.
//   q: { type: 'confirm', text, element: { label, also, pays, toggle } } (webtask-core.js askUser)
// pays: the button belongs to a form or page that asks for a card, a bank account or the like (webtask-page.js canPay).
// A switch between billing periods ("Pay yearly") pays nothing (toggle), as in webtask-yes.js.
function userStepOf(q) {
  if (!q || q.type !== 'confirm' || !q.element || typeof q.element !== 'object') return null;
  const el = q.element;
  const names = [el.label, ...(Array.isArray(el.also) ? el.also : [])].filter((x) => typeof x === 'string');
  const pays = Boolean(el.pays) || (!el.toggle && names.some(paysWords));
  if (!pays) return null;
  return { text: String(el.label || names[0] || q.text || '').replace(/\s+/g, ' ').trim().slice(0, 120) };
}

// runTask -> a runTask that stops at a step the user does: no question, no click; the answer says it (facts.userStep).
function withUserSteps(runTask) {
  return async (args) => {
    let userStep = null;
    const signal = args.signal || {};
    const emit = typeof args.emit === 'function' ? args.emit : () => {};
    const ask = async (q) => {
      const step = userStepOf(q);
      if (!step) return args.ask(q);
      userStep = userStep || step;
      signal.stopped = true;               // the task ends here; nothing is pressed
      return { ok: false };
    };
    const r = await runTask({ ...args, signal, ask, emit: (e) => { if (!(userStep && e && e.type === 'stopped')) emit(e); } });
    if (!userStep) return r;
    const facts = { userStep };
    emit({ type: 'answer', text: '', facts });
    return { ...r, status: 'done', answer: '', facts, steps: (r && r.steps) || [] };
  };
}

module.exports = { withUserSteps, userStepOf, paysWords, PAY_WORDS };
