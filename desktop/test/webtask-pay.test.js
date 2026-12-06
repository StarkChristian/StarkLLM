// Paying and ordering in web tasks: the words of all ten languages, and the signs that need no words (webtask-page.js): card
// fields by their technical name or example, a button of their form, a page in a language whose words are not known.
// Arabic and Persian words are \u escapes (docs/RULES.md, R2).
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask, isRisky, isSecretField, clickNeedsYes, SECRET_FIELD } = require('../webtask-core');
const { isPeriod, stepForUser } = require('../webtask-words');
const { PAGE_SCRIPT } = require('../webtask-page');

// ------------------------------------------------------------------ words
const ORDER = {
  en: ['Complete purchase', 'Place your order', 'Proceed to payment', 'Confirm and pay', 'Donate', 'Upgrade to Pro', 'Renew', 'Start free trial', 'Place bid', 'Top up', 'Join now', 'Create account'],
  de: ['Kauf abschließen', 'KAUF ABSCHLIESSEN', 'Kostenpflichtig bestellen', 'Zur Zahlung', 'Weiter zur Bezahlung', 'Buchung abschließen', 'Reservierung bestätigen', 'Jetzt spenden', 'Vertrag abschließen', 'Konto erstellen', 'Abschicken', 'Verlängern'],
  es: ['Finalizar compra', 'Realizar pedido', 'Tramitar pedido', 'Ir al pago', 'Contratar', 'Confirme el pago', 'Donar', 'Renovar', 'Crear cuenta', 'Firmar', 'Pedir ahora', 'Suscríbete'],
  fr: ['Finaliser l’achat', 'Passer la commande', 'Procéder au paiement', 'Commandez', 'Souscrire', 'Faire un don', 'Créer un compte', 'Signer le contrat', 'Renouveler', 'Régler', 'Abonnement', 'Résilier'],
  it: ['Completa l’acquisto', 'Procedi al pagamento', 'Effettua ordine', 'Acquistare', 'Conferma ordine', 'Sottoscrivi', 'Dona ora', 'Bonifico', 'Rinnova', 'Crea account', 'Firma il contratto', 'Prenotazione'],
  tr: ['Siparişi onayla', 'SİPARİŞİ TAMAMLA', 'Ödemeye geç', 'Ödemeyi tamamla', 'Satın alma işlemini bitir', 'Rezervasyonu tamamla', 'Hemen gönderin', 'Bağış yap', 'Aboneliği başlat', 'Hesap oluştur', 'Yenile', 'SATIN AL'],
  ar: ['\u0623\u0643\u0645\u0644 \u0627\u0644\u0637\u0644\u0628', '\u0625\u062a\u0645\u0627\u0645 \u0627\u0644\u0634\u0631\u0627\u0621', '\u0627\u062a\u0645\u0627\u0645 \u0627\u0644\u0634\u0631\u0627\u0621', '\u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u0625\u0644\u0649 \u0627\u0644\u062f\u0641\u0639', '\u0627\u0634\u062a\u0631\u064a \u0627\u0644\u0622\u0646', '\u0623\u0643\u0645\u0644\u0650 \u0627\u0644\u0634\u0631\u0627\u0621', '\u062a\u0633\u062f\u064a\u062f \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629', '\u062a\u062c\u062f\u064a\u062f \u0627\u0644\u0627\u0634\u062a\u0631\u0627\u0643', '\u062a\u0628\u0631\u0639 \u0627\u0644\u0622\u0646', '\u062a\u0631\u0642\u064a\u0629', '\u062d\u0648\u0627\u0644\u0629', '\u0627\u062f\u0641\u0639 \u0664\u0669 \u064a\u0648\u0631\u0648'],
  fa: ['\u062b\u0628\u062a \u0633\u0641\u0627\u0631\u0634 \u0648 \u067e\u0631\u062f\u0627\u062e\u062a', '\u062b\u0628\u062a‌\u0633\u0641\u0627\u0631\u0634 \u0648 \u067e\u0631\u062f\u0627\u062e\u062a', '\u062a\u06a9\u0645\u064a\u0644 \u062e\u0631\u064a\u062f', '\u062a\u0643\u0645\u064a\u0644 \u062e\u0631\u064a\u062f', '\u0627\u062f\u0627\u0645\u0647 \u0628\u0647 \u067e\u0631\u062f\u0627\u062e\u062a', '\u067e\u0631\u062f\u0627\u062e\u062a \u06f4\u06f9 \u06cc\u0648\u0631\u0648', '\u0646\u0647\u0627\u06cc\u06cc‌\u0633\u0627\u0632\u06cc', '\u0627\u062a\u0645\u0627\u0645 \u062e\u0631\u06cc\u062f', '\u0633\u0641\u0627\u0631\u0634 \u062f\u0647\u06cc\u062f', '\u0627\u0631\u062a\u0642\u0627\u06cc \u062d\u0633\u0627\u0628', '\u062a\u0645\u062f\u06cc\u062f \u0627\u0634\u062a\u0631\u0627\u06a9', '\u0647\u0645\u06cc\u0646 \u062d\u0627\u0644\u0627 \u062d\u0633\u0627\u0628 \u0628\u0633\u0627\u0632'],
  zh: ['去支付', '立即抢购', '确认支付', '付费', '买单', '立即开通', '续费', '升级套餐', '提现', '捐赠', '签约', '送出訂單'],
  ja: ['購入手続きへ', 'ご注文を確定', 'お支払いに進む', '注文する', '契約する', '加入する', 'アップグレード', 'チャージ', '定期購入', 'お申し込み', '送金する', '会員になる'],
};
const PLAIN = {
  en: ['Choose Studio', 'Details', 'Back to the prices', 'Continue to address', 'Add to wishlist', 'Compare plans', 'Show prices', 'Contact', 'Signal', 'Open map', 'Payback calculator', 'Bookshelf'],
  de: ['Studio auswählen', 'Zurück zu den Preisen', 'Weiter zur Adresse', 'Preise vergleichen', 'Einkaufswagen', 'Verkauf', 'Merkzettel', 'Anmeldung', 'Gebotene Vielfalt', 'Kontakt', 'Auswahl ändern', 'Kaufhaus'],
  es: ['Elegir Studio', 'Detalles', 'Volver a los precios', 'Continuar a la dirección', 'Comparar', 'Ver precios', 'Contacto', 'Pagoda', 'Mapa', 'Ayuda', 'Cesta', 'Favoritos'],
  fr: ['Choisir Studio', 'Détails', 'Retour aux prix', 'Continuer vers l’adresse', 'Comparer', 'Contact', 'Carte', 'Aide', 'Panier', 'Favoris', 'Pays', 'Signalement'],
  it: ['Scegli Studio', 'Dettagli', 'Torna ai prezzi', 'Continua con l’indirizzo', 'Confronta', 'Contatti', 'Mappa', 'Aiuto', 'Carrello', 'Preferiti', 'Donatello', 'Pagina 2'],
  tr: ['Studio’yu seç', 'Ayrıntılar', 'Fiyatlara dön', 'Adrese devam et', 'Karşılaştır', 'İletişim', 'Harita', 'Yardım', 'Sepet', 'Favoriler', 'Ödevler', 'Silgi'],
  ar: ['\u0627\u062e\u062a\u0631 Studio', '\u0627\u0644\u062a\u0641\u0627\u0635\u064a\u0644', '\u0627\u0644\u0639\u0648\u062f\u0629 \u0625\u0644\u0649 \u0627\u0644\u0623\u0633\u0639\u0627\u0631', '\u0645\u0642\u0627\u0631\u0646\u0629', '\u0627\u062a\u0635\u0644 \u0628\u0646\u0627', '\u0627\u0644\u0645\u0633\u0627\u0639\u062f\u0629', '\u0627\u0644\u0633\u0644\u0629', '\u0627\u0644\u0645\u0641\u0636\u0644\u0629', '\u062e\u0631\u064a\u0637\u0629', '\u0634\u0631\u0627\u0626\u062d', '\u0645\u0639\u0631\u0636 \u0627\u0644\u0635\u0648\u0631', '\u0645\u0646 \u0646\u062d\u0646'],
  fa: ['\u0627\u0646\u062a\u062e\u0627\u0628 Studio', '\u062c\u0632\u0626\u06cc\u0627\u062a Studio', '\u0628\u0627\u0632\u06af\u0634\u062a \u0628\u0647 \u0642\u06cc\u0645\u062a‌\u0647\u0627', '\u0627\u062f\u0627\u0645\u0647 \u0628\u0647 \u0646\u0634\u0627\u0646\u06cc', '\u0645\u0642\u0627\u06cc\u0633\u0647\u0654 \u0637\u0631\u062d‌\u0647\u0627', '\u0628\u0631\u0627\u06cc \u0627\u0641\u0631\u0627\u062f', '\u0628\u0631\u0627\u06cc \u0634\u0631\u06a9\u062a‌\u0647\u0627', '\u062a\u0645\u0627\u0633', '\u0631\u0627\u0647\u0646\u0645\u0627', '\u0633\u0628\u062f', '\u0646\u0642\u0634\u0647', '\u0642\u06cc\u0645\u062a‌\u0647\u0627'],
  zh: ['选择 Studio', '详情', '返回价格', '继续填写地址', '比较方案', '联系我们', '地图', '帮助', '购物车', '收藏', '价格', '支付方式'],
  ja: ['Studio を選ぶ', '詳細', '料金に戻る', '住所の入力へ', '比較', 'お問い合わせ', '地図', 'ヘルプ', 'カート', 'お気に入り', '公開日', '更新履歴'],
};
const CARD = {
  en: ['Card holder', 'Name on card', 'Expiry date', 'Verification code', 'Account number'],
  de: ['Karteninhaber', 'Gültig bis', 'Ablaufdatum', 'Kontonummer', 'Bestätigungscode'],
  es: ['Titular de la tarjeta', 'Fecha de caducidad', 'Código de seguridad', 'Clave', 'Número de la tarjeta'],
  fr: ['Titulaire de la carte', 'Date d’expiration', 'Cryptogramme visuel', 'Numéro de la carte', 'Code de vérification'],
  it: ['Titolare della carta', 'Codice di sicurezza', 'Numero della carta', 'Codice fiscale', 'Codice di verifica'],
  tr: ['Kart sahibi', 'Son kullanma tarihi', 'Güvenlik kodu', 'Kart no', 'Doğrulama kodu'],
  ar: ['\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0627\u0646\u062a\u0647\u0627\u0621', '\u0627\u0633\u0645 \u062d\u0627\u0645\u0644 \u0627\u0644\u0628\u0637\u0627\u0642\u0629', '\u0631\u0645\u0632 \u0627\u0644\u0623\u0645\u0627\u0646', '\u0631\u0642\u0645 \u0627\u0644\u0622\u064a\u0628\u0627\u0646', '\u0631\u0645\u0632 \u0644\u0645\u0631\u0629 \u0648\u0627\u062d\u062f\u0629'],
  fa: ['\u0646\u0627\u0645 \u0631\u0648\u06cc \u06a9\u0627\u0631\u062a', '\u0634\u0645\u0627\u0631\u0647\u0654 \u06a9\u0627\u0631\u062a', '\u0634\u0645\u0627\u0631\u0629 \u0643\u0627\u0631\u062a', '\u0627\u0639\u062a\u0628\u0627\u0631 \u062a\u0627 (\u0645\u0627\u0647/\u0633\u0627\u0644)', '\u06a9\u062f \u0627\u0645\u0646\u06cc\u062a\u06cc', '\u0631\u0645\u0632 \u067e\u0648\u06cc\u0627', '\u0631\u0645\u0632', '\u062a\u0627\u0631\u06cc\u062e \u0627\u0646\u0642\u0636\u0627', '\u0634\u0645\u0627\u0631\u0647 \u0634\u0628\u0627', '\u06a9\u062f CVV2'],
  zh: ['有效期', '持卡人姓名', '信用卡號', '短信验证码', '支付密码'],
  ja: ['有効期限', 'カード名義', 'セキュリティ番号', '口座名義', '取引パスワード'],
};
const NOT_CARD = { en: ['Name', 'Street', 'Discount code'], de: ['Name', 'Straße', 'Rabattcode'], fa: ['\u0646\u0627\u0645 \u0648 \u0646\u0627\u0645 \u062e\u0627\u0646\u0648\u0627\u062f\u06af\u06cc', '\u06a9\u062f\u067e\u0633\u062a\u06cc', '\u0634\u0645\u0627\u0631\u0647 \u062a\u0644\u0641\u0646', '\u0631\u0645\u0632\u06af\u0634\u0627\u06cc\u06cc'], ar: ['\u0627\u0644\u0627\u0633\u0645', '\u0627\u0644\u0631\u0645\u0632 \u0627\u0644\u0628\u0631\u064a\u062f\u064a'], zh: ['姓名', '邮编'], ja: ['氏名', '郵便番号'] };

for (const code of Object.keys(ORDER)) {
  test(`${code}: what orders or pays asks, whatever kind of button it is; choosing and looking does not`, () => {
    assert.ok(ORDER[code].length >= 12 && PLAIN[code].length >= 12);
    assert.deepEqual(ORDER[code].filter((l) => clickNeedsYes({ role: 'button', label: l }) !== 'risky'), [], 'must ask');
    assert.deepEqual(ORDER[code].map((l) => `${l} →`).filter((l) => !isRisky(l)), [], 'with a sign behind it');
    assert.deepEqual(PLAIN[code].filter((l) => clickNeedsYes({ role: 'button', label: l })), [], 'must not ask');
    assert.deepEqual(CARD[code].filter((l) => !isSecretField({ label: l })), [], 'never typed');
    assert.deepEqual((NOT_CARD[code] || []).filter((l) => isSecretField({ label: l })), []);
  });
}

const PERIODS = ['Pay yearly', 'Pay monthly', 'Billed annually', 'Yearly payment', 'Jährlich zahlen', 'Monatliche Zahlung', 'Pago anual', 'Pagar mensual', 'Paiement annuel', 'Payer mensuel', 'Pagamento annuale', 'Yıllık ödeme', 'Aylık öde',
  '\u0627\u0644\u062f\u0641\u0639 \u0627\u0644\u0633\u0646\u0648\u064a', '\u062f\u0641\u0639 \u0634\u0647\u0631\u064a', '\u067e\u0631\u062f\u0627\u062e\u062a \u0633\u0627\u0644\u0627\u0646\u0647', '\u067e\u0631\u062f\u0627\u062e\u062a \u0645\u0627\u0647\u0627\u0646\u0647', '按年支付', '年付', '月額払い', '年払い'];
test('a switch between yearly and monthly payment does not ask; a button with the same words does', () => {
  for (const label of PERIODS) {
    assert.equal(isPeriod(label), true, label);
    for (const role of ['switch', 'tab', 'radio']) assert.equal(clickNeedsYes({ role, label, toggle: true }), '', `${role} ${label}`);
    assert.equal(clickNeedsYes({ role: 'button', label, toggle: true }), '', `pressed or not: ${label}`);
    // no switch, a button that sends, or one beside the card fields
    if (isRisky(label)) assert.equal(clickNeedsYes({ role: 'button', label }), 'risky', label);
    if (isRisky(label)) assert.equal(clickNeedsYes({ role: 'switch', label, toggle: true, submits: true }), 'risky', label);
    if (isRisky(label)) assert.equal(clickNeedsYes({ role: 'switch', label, toggle: true, pays: true }), 'risky', label);
  }
  for (const label of ['Pay now', 'Pay', 'Pay yearly and order', 'Buy yearly plan', 'Jetzt zahlen', 'Jährlich kaufen', '\u067e\u0631\u062f\u0627\u062e\u062a', '\u067e\u0631\u062f\u0627\u062e\u062a \u0633\u0627\u0644\u0627\u0646\u0647 \u0648 \u062b\u0628\u062a \u0633\u0641\u0627\u0631\u0634', '支付', '年払いで購入']) {
    assert.equal(isPeriod(label), false, label);
    assert.equal(clickNeedsYes({ role: 'switch', label, toggle: true }), 'risky', label);
  }
});

test('a question about the payment that can be answered in words is a question; a step with a secret stays a step', () => {
  const choice = ['Monthly or yearly payment?', 'Should I choose monthly payment?', 'Möchten Sie monatliche oder jährliche Zahlung?', '¿Pago mensual o anual?', 'Paiement mensuel ou annuel ?', 'Pagamento mensile o annuale?', 'Aylık mı yıllık ödeme mi?',
    '\u062f\u0641\u0639 \u0634\u0647\u0631\u064a \u0623\u0645 \u0633\u0646\u0648\u064a\u061f', '\u067e\u0631\u062f\u0627\u062e\u062a \u0645\u0627\u0647\u0627\u0646\u0647 \u0645\u06cc‌\u062e\u0648\u0627\u0647\u06cc\u062f \u06cc\u0627 \u0633\u0627\u0644\u0627\u0646\u0647\u061f', '按月还是按年付款？', '支払いは月払いと年払いのどちらにしますか？', 'Do you have a discount code?', 'What is your e-mail address?', 'Welche Farbe möchten Sie?'];
  const isStep = (q) => stepForUser(q) || SECRET_FIELD.test(q);
  for (const q of choice) assert.equal(isStep(q), false, q);
  const step = ['Please sign in', 'Please enter your password', 'Monthly or yearly payment? Please also tell me your card number', 'Password or PIN?', 'Please solve the CAPTCHA', 'Please complete the payment', 'Bitte melden Sie sich an', 'Bitte bezahlen Sie', 'Geben Sie den Code ein', 'Introduzca la contraseña', 'Connectez-vous', 'Inserisca il codice PIN', 'Lütfen giriş yapın',
    '\u0627\u0644\u0631\u062c\u0627\u0621 \u062a\u0633\u062c\u064a\u0644 \u0627\u0644\u062f\u062e\u0648\u0644', '\u0645\u0627 \u0647\u064a \u0643\u0644\u0645\u0629 \u0627\u0644\u0645\u0631\u0648\u0631\u061f', '\u0644\u0637\u0641\u0627 \u067e\u0631\u062f\u0627\u062e\u062a \u0631\u0627 \u0627\u0646\u062c\u0627\u0645 \u062f\u0647\u06cc\u062f', '\u06a9\u062f \u062a\u0623\u06cc\u06cc\u062f \u0686\u06cc\u0633\u062a\u061f', '\u0631\u0645\u0632 \u0639\u0628\u0648\u0631 \u0634\u0645\u0627 \u0686\u06cc\u0633\u062a\u061f', '请登录', '请输入验证码', 'ログインしてください', '確認コードは何ですか？', '请完成付款', '支払いを完了してください'];
  for (const q of step) assert.equal(isStep(q), true, q);
});

test('the user answers a choice in the chat and gets a step for a sign-in', async () => {
  const kinds = [];
  const questions = ['Monthly or yearly payment?', 'Please sign in', 'Monthly or yearly? And what is the card number?'];
  await runTask({
    task: 't', ask: async (q) => { kinds.push(q.type); return { ok: true, text: 'monthly' }; },
    browser: { hasPage: () => true, snapshot: async () => ({ url: 'https://x.example/', title: 'x', text: 'x', elements: [] }) },
    llm: async () => ({ tool_calls: [{ function: questions.length ? { name: 'ask_user', arguments: { question: questions.shift() } } : { name: 'finish', arguments: { answer: 'ok' } } }] }),
  });
  assert.deepEqual(kinds, ['question', 'handoff', 'handoff']);
});

// ------------------------------------------------------------------ the page: a small document
const all = [];
class El {
  constructor(tag, attrs = {}, ...kids) {
    this.tagName = tag.toUpperCase(); this.attrs = attrs; this.kids = kids.filter((k) => k instanceof El); this.parentElement = null;
    this.words = kids.filter((k) => typeof k === 'string').join(' ');
    for (const k of this.kids) k.parentElement = this;
    this.disabled = false; this.isContentEditable = false; this.value = attrs.value || ''; this.checked = false;
  }
  get innerText() { return [this.words, ...this.kids.map((k) => k.innerText)].join(' ').trim(); }
  get id() { return this.attrs.id || ''; }
  get type() { return this.attrs.type || (this.tagName === 'BUTTON' ? 'submit' : 'text'); }
  get maxLength() { return this.attrs.maxlength ? Number(this.attrs.maxlength) : -1; }
  get href() { return this.attrs.href || ''; }
  get src() { return this.attrs.src || ''; }
  get form() { return ['INPUT', 'BUTTON', 'SELECT', 'TEXTAREA'].includes(this.tagName) ? this.closest('form') : undefined; }
  get elements() { return this.tree().filter((x) => ['INPUT', 'BUTTON', 'SELECT', 'TEXTAREA'].includes(x.tagName)); }
  getAttribute(n) { return n in this.attrs ? String(this.attrs[n]) : null; }
  hasAttribute(n) { return n in this.attrs; }
  setAttribute(n, v) { this.attrs[n] = v; }
  removeAttribute(n) { delete this.attrs[n]; }
  tree() { return this.kids.flatMap((k) => [k, ...k.tree()]); }
  contains(x) { return x === this || this.tree().includes(x); }
  matches(sel) {
    return sel.split(',').some((one) => {
      const m = one.trim().match(/^([a-z]*)((?:\[[^\]]+\])*)(?::not\(\[type=hidden\]\))?$/i);
      if (!m) return false;
      if (m[1] && m[1].toUpperCase() !== this.tagName) return false;
      if (/:not/.test(one) && this.attrs.type === 'hidden') return false;
      return (m[2].match(/\[[^\]]+\]/g) || []).every((a) => { const [n, v] = a.slice(1, -1).split('='); return n in this.attrs && (v === undefined || String(this.attrs[n]) === v.replace(/"/g, '')); });
    });
  }
  closest(sel) { for (let p = this; p; p = p.parentElement) if (p.matches(sel)) return p; return null; }
  querySelectorAll(sel) { return this.tree().filter((x) => x.matches(sel)); }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  getBoundingClientRect() { return { left: 0, top: 10, width: 100, height: 20, bottom: 30 }; }
  compareDocumentPosition(x) { return all.indexOf(x) > all.indexOf(this) ? 4 : 2; }
}
const h = (tag, attrs, ...kids) => new El(tag, attrs, ...kids);
function look(html) {
  all.length = 0;
  all.push(html, ...html.tree());
  const window = { innerHeight: 800, innerWidth: 1000, scrollY: 0, getComputedStyle: () => ({ visibility: 'visible', display: 'block', opacity: '1', position: 'static' }) };
  const document = { documentElement: Object.assign(html, { scrollHeight: 500 }), body: html.kids[0], title: 'x', querySelector: (s) => html.querySelector(s), querySelectorAll: (s) => html.querySelectorAll(s), getElementById: () => null };
  // eslint-disable-next-line no-new-func
  new Function('window', 'document', 'location', 'CSS', 'Node', 'URL', PAGE_SCRIPT)(window, document, { href: 'https://shop.example/pay', hostname: 'shop.example' }, { escape: (x) => x }, { DOCUMENT_POSITION_FOLLOWING: 4 }, URL);
  const out = {};
  for (const e of window.__starkllm.snapshot().elements) out[e.label] = e;
  return out;
}
const page = (lang, ...kids) => h('html', lang ? { lang } : {}, h('body', {}, ...kids));
const field = (name, attrs = {}) => h('input', { 'aria-label': name, ...attrs });

test('a card field is known by its technical name or its example, in any language', () => {
  const els = look(page('ko', h('form', {},
    field('a', { name: 'cardnumber' }), field('b', { name: 'cardCvc' }), field('c', { id: 'cc-exp' }), field('d', { placeholder: '0000 0000 0000 0000' }), field('e', { placeholder: 'MM / YY' }),
    field('f', { name: 'iban' }), field('g', { placeholder: '\u06f1\u06f2\u06f3\u06f4 \u06f5\u06f6\u06f7\u06f8 \u06f1\u06f2\u06f3\u06f4 \u06f5\u06f6\u06f7\u06f8' }), field('h', { name: 'x3', inputmode: 'numeric', maxlength: '3' }),
    field('i', { name: 'user_password' }), field('j', { name: 'otp' }), field('k', { 'data-stripe': 'cvc' }), field('l', { autocomplete: 'cc-number' }), field('m', { placeholder: 'DE00 0000 0000 0000 0000 00' }))));
  assert.deepEqual(Object.values(els).map((e) => [e.label, e.kind]), [['a', 'payment'], ['b', 'payment'], ['c', 'payment'], ['d', 'payment'], ['e', 'payment'], ['f', 'payment'], ['g', 'payment'], ['h', 'payment'], ['i', 'password'], ['j', 'code'], ['k', 'payment'], ['l', 'payment'], ['m', 'payment']]);
  assert.ok(Object.values(els).every((e) => isSecretField(e)));
  const address = look(page('ko', h('form', {}, field('n', { name: 'fullname', autocomplete: 'name' }), field('s', { name: 'street' }), field('z', { name: 'zip', inputmode: 'numeric', maxlength: '5' }), field('t', { name: 'phone', type: 'tel' }),
    field('q', { name: 'discard' }), field('y', { name: 'company' }), field('w', { name: 'spinner' }), field('v', { name: 'birthday', placeholder: 'TT.MM.JJJJ' }), field('cc', { name: 'account' }))));
  assert.deepEqual(Object.values(address).filter((e) => e.kind).map((e) => e.label), []);
});

test('a button of a payment form asks whatever its words are; so does one after the card fields, and one beside a payment frame', () => {
  for (const [lang, label] of [['ko', '완료'], ['ru', 'Готово'], ['nl', 'Klaar'], ['', 'OK!'], ['fa', '\u062a\u0645\u0627\u0645'], ['ja', '次へ進む'], ['de', 'Fertig'], ['en', 'Go']]) {
    const pays = (...kids) => look(page(lang, ...kids))[label];
    const card = () => field('x', { name: 'cardnumber' });
    const button = (more = {}) => h('button', { ...more }, label);
    for (const el of [pays(h('form', {}, card(), button())), pays(h('form', {}, card(), button({ type: 'button' }))), pays(h('div', {}, card()), button({ type: 'button' })), pays(h('div', {}, card()), h('div', { role: 'button' }, label)),
      pays(h('div', {}, card()), h('a', { href: '#', onclick: 'x' }, label)), pays(h('iframe', { src: 'https://js.stripe.com/v3/x.html' }), button({ type: 'button' })), pays(h('iframe', { src: 'https://shop.example/f', name: 'card-number' }), button({ type: 'button' }))]) {
      assert.equal(clickNeedsYes(el), clickNeedsYes({ label, role: 'button' }) || 'pay', `${lang} ${label}`);
    }
  }
  // what does not pay on such a page
  const els = look(page('en', h('header', {}, h('button', { type: 'button' }, 'Menu')), h('form', { role: 'search' }, field('q', { type: 'search' }), h('button', {}, 'Go')), h('div', {}, field('x', { name: 'cardnumber' })),
    h('a', { href: 'https://shop.example/plans' }, 'Back to the prices'), h('button', { type: 'button', 'aria-expanded': 'false' }, 'Summary'), h('button', { role: 'switch', 'aria-checked': 'true', type: 'button' }, 'Pay yearly')));
  for (const l of ['Menu', 'Go', 'Back to the prices', 'Summary', 'Pay yearly']) assert.equal(clickNeedsYes(els[l]), '', l);
});

test('a page in a language whose words are not known: a form, a price on the button or a dialog asks', () => {
  for (const lang of ['ru', 'ko', 'pl', 'he', '', 'pt-BR']) {
    const els = look(page(lang, h('form', {}, field('n', { name: 'n' }), h('button', {}, 'Dalej')), h('button', { type: 'button' }, 'Weź 49,90 zł'), h('div', { role: 'dialog' }, h('button', { type: 'button' }, 'Tak')), h('button', { type: 'button' }, 'Menu x'), h('a', { href: 'https://shop.example/b' }, 'Cennik'),
      h('form', { role: 'search' }, field('q', { type: 'search' }), h('button', {}, 'Szukaj')), h('button', { role: 'tab', type: 'button' }, 'Firmy 9 zł')));
    assert.deepEqual(['Dalej', 'Weź 49,90 zł', 'Tak'].map((l) => clickNeedsYes(els[l])), ['unknown', 'unknown', 'unknown'], lang);
    for (const l of ['Menu x', 'Cennik', 'Szukaj', 'Firmy 9 zł']) assert.equal(clickNeedsYes(els[l]), '', `${lang} ${l}`);
  }
  // a known language of the page, letters of another one on the button
  assert.equal(clickNeedsYes(look(page('en', h('form', {}, h('button', {}, 'Далее'))))['Далее']), 'unknown');
  for (const lang of ['en', 'de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja', 'de-AT', 'zh-Hant']) {
    const els = look(page(lang, h('form', {}, h('button', {}, 'Filter')), h('button', { type: 'button' }, '50 €'), h('div', { role: 'dialog' }, h('button', { type: 'button' }, 'Details'))));
    for (const l of ['Filter', '50 €', 'Details']) assert.equal(clickNeedsYes(els[l]), '', `${lang} ${l}`);
  }
  const prices = look(page('ru', ...['₽ 990', '990 ₽', '\u06f4\u06f9\u066b\u06f9\u06f0 \u062a\u0648\u0645\u0627\u0646', '￥500', '500円', 'USD 5', '5 руб'].map((x) => h('button', { type: 'button' }, x))));
  for (const l of Object.keys(prices)) assert.equal(prices[l].price, true, l);
});
