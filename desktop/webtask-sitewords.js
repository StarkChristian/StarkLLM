// Web tasks: the words on a button that mean "this cannot simply be undone" (the user decides), and the kinds of sites
// with extra rules. Moved out of webtask-core.js (its line budget) without a change. No Electron here.
const { fold, riskyWord } = require('./webtask-words');
const { plainHost } = require('./webtask-rules');

// Words on a button or link that mean "this cannot simply be undone": the user decides (the first six app languages;
// Arabic, Persian, Chinese and Japanese are in webtask-words.js).
// Whole words only ("Facebook" is not "book"), also for letters outside A-Z.
const RISKY_WORDS = [
  // en
  'buy', 'purchase', 'order', 'checkout', 'check out', 'pay', 'pay now', 'book', 'book now', 'reserve', 'confirm', 'submit', 'send', 'post', 'publish',
  'delete', 'remove', 'cancel order', 'cancel booking', 'cancel subscription', 'sign up', 'register', 'subscribe', 'place order', 'apply', 'transfer',
  'payment', 'donate', 'donation', 'place bid', 'bid', 'upgrade', 'renew', 'renewal', 'deposit', 'withdraw', 'top up', 'add funds', 'send money', 'wire', 'sign', 'finalize', 'finalise', 'start trial', 'start free trial', 'start subscription',
  'join now', 'become a member', 'rent', 'hire', 'create account', 'terminate', 'ordering', 'reserve now', 'preorder', 'buying',
  // de
  'kaufen', 'bestellen', 'bestellung', 'zahlen', 'bezahlen', 'zahlungspflichtig', 'buchen', 'reservieren', 'bestätigen', 'absenden', 'senden',
  'veröffentlichen', 'löschen', 'entfernen', 'registrieren', 'abonnieren', 'kündigen', 'überweisen', 'beantragen',
  'kauf abschließen', 'kauf bestätigen', 'kauf', 'kaufe', 'gekauft', 'bestelle', 'bestellvorgang', 'kostenpflichtig', 'zahle', 'zahlung', 'zur zahlung', 'bezahlung', 'bezahlvorgang', 'buchung', 'buchung abschließen', 'reservierung', 'spenden', 'spende', 'verlängern',
  'upgraden', 'abschicken', 'abgeben', 'mieten', 'mitglied werden', 'konto erstellen', 'konto anlegen', 'abo abschließen', 'vertrag abschließen', 'unterschreiben', 'unterzeichnen', 'auszahlen', 'einzahlen', 'aufladen', 'bieten', 'gebot abgeben', 'stornieren', 'widerrufen',
  // es
  'comprar', 'pagar', 'reservar', 'confirmar', 'enviar', 'publicar', 'eliminar', 'borrar', 'registrarse', 'suscribirse', 'pedido', 'solicitar',
  'compra', 'compre', 'comprar ahora', 'pago', 'pague', 'paga', 'realizar pedido', 'hacer pedido', 'pedir', 'tramitar', 'contratar', 'contrate', 'reserva', 'reserve', 'confirme', 'envíe', 'suscríbete', 'suscríbase', 'suscripción', 'donar', 'done', 'transferir', 'renovar', 'firmar', 'alquilar', 'crear cuenta', 'recargar', 'retirar', 'ingresar dinero', 'cancelar pedido', 'cancelar reserva', 'pujar', 'registrar', 'apuntarse',
  // fr
  'acheter', 'commander', 'payer', 'réserver', 'confirmer', 'envoyer', 'publier', 'supprimer', "s'inscrire", "s’inscrire", 's\'abonner', 'valider',
  'achat', 'achetez', 'commande', 'commandez', 'payez', 'paiement', 'régler', 'règlement', 'réservation', 'réservez', 'confirmez', 'envoyez', 'publiez', 'souscrire', 'souscrivez', 'abonnement', 'abonnez-vous', 'finaliser', 'faire un don', 'virement', 'virer', 'renouveler', 'signer', 'louer', 'créer un compte', 'recharger', 'retirer', 'résilier', 'annuler la commande', 'enchérir', 'inscription', 'adhérer',
  // it
  'acquista', 'compra', 'ordina', 'paga', 'prenota', 'conferma', 'invia', 'pubblica', 'elimina', 'cancella', 'registrati', 'iscriviti', 'abbonati',
  'acquisto', 'acquistare', 'acquisti', 'comprare', 'ordine', 'ordinare', 'pagare', 'pagamento', 'prenotare', 'prenotazione', 'confermare', 'inviare', 'pubblicare', 'sottoscrivi', 'sottoscrivere', 'abbonamento', 'completa ordine', 'concludi', 'dona', 'donare', 'bonifico', 'trasferisci', 'rinnova', 'firma', 'firmare', 'noleggia', 'affitta', 'crea account', 'ricarica', 'preleva', 'disdici', 'registrarsi', 'richiedi',
  // making an account, in the first six languages (fa, ar: webtask-risky/)
  'create an account', 'create my account', 'konto erstellen', 'konto anlegen', 'crear cuenta', 'créer un compte', 'créer mon compte', 'crea account', 'crea un account',
  // tr
  'satın al', 'sipariş', 'siparişi tamamla', 'öde', 'ödeme', 'rezervasyon', 'onayla', 'gönder', 'yayınla', 'sil', 'kaydol', 'abone ol', 'başvur', 'hesap oluştur',
  // fa, ar: making an account (the words are in webtask-risky/)
  ...require('./webtask-risky/fa.json'), ...require('./webtask-risky/ar.json'),
  // pt (the words are in webtask-risky/)
  ...require('./webtask-risky/pt.json'),
  // hi: all its words (buying, paying, booking, sending, deleting, signing up), as whole words like the others
  ...require('./webtask-risky/hi.json'),
  // id: all its words too. "pesan" is also "message" and "daftar" also "list", so they stand in phrases there
  ...require('./webtask-risky/id.json'),
];
// Turkish adds endings to its words: these beginnings ask with any ending ("siparişi onayla", "ödemeyi tamamla").
const RISKY_TR = /(?<![\p{L}\p{N}])(sipariş|ödeme|ödeyin|ödey|öde(?![\p{L}])|rezerv|satın ?al|onayl|gönder|yayınl|yayiml|abone|başvur|kaydol|kayıt ol|üye ol|bağış|havale|aktar|yatır|para çek|bakiye yükle|yenile|yükselt|kirala|imzala|hesap oluştur|iptal et|silin|silme|teklif ver|alışverişi tamamla|satin ?al)/u;
const RISKY_TR_FOLDED = new RegExp(fold(RISKY_TR.source.replace(/\\p\{L\}/g, '@L').replace(/\\p\{N\}/g, '@N')).replace(/@l/g, '\\p{L}').replace(/@n/g, '\\p{N}'), 'u');
// Indonesian: "Daftar" (sign up) and "Pesan" (order) as the whole label of a button; inside a longer label they are
// "list" and "message" ("Daftar harga", "Pesan masuk") and do not ask.
const RISKY_ID_ALONE = new Set(['daftar', 'pesan']);
// "Kirim" (send) is looked for before the letters are folded: folded, the Turkish "Kırım" (Crimea) would be the same word
const RISKY_ID_SEND = /(?<![\p{L}\p{N}])kirim(?:kan)?(?![\p{L}\p{N}])/iu;
const RISKY = new RegExp(
  '(?<![\\p{L}\\p{N}])(' + RISKY_WORDS.map((w) => fold(w).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|') + ')(?![\\p{L}\\p{N}])',
  'iu'
);

// Kinds of sites with extra rules (docs/web-tasks.md, "Site rules"): judged from the host name on this PC, no lookup
// online. "finance", "health" and "government": StarkLLM asks before it works there; "adult": blocked. The user's own
// rules ("always allow" / "never") come first.
const SITE_KINDS = [
  ['adult', /(^|[.-])(porn|xxx|xvideos|xhamster|pornhub|onlyfans|redtube|youporn|chaturbate)([.-]|$)/],
  ['finance', /(^|[.-])(bank|banking|banca|banque|banco|bankasi|sparkasse|volksbank|raiffeisen|postbank|commerzbank|deutsche-bank|comdirect|consorsbank|dkb|ing|n26|revolut|paypal|klarna|wise|stripe|santander|bbva|caixabank|unicredit|intesasanpaolo|bnpparibas|creditagricole|societegenerale|ziraat|garanti|akbank|isbank|yapikredi|coinbase|binance|kraken|alipay|wechatpay|icbc|abchina|cmbchina|bankofchina|unionpay|mizuhobank|mufg|rakuten-bank|japannetbank|paypay-bank|bankmellat|samanbank|shaparak|alrajhibank|alahli|emiratesnbd|trade|broker|depot|finanzen|onlinebanking|ebanking|netbanking)([.-]|$)/],
  ['finance', /(^|[.-])(banking|bank|banco|banca|banque|sparkasse|volksbank)[a-z0-9-]*\./],
  ['finance', /[a-z0-9](bank|banking|bankasi)\./], // "ziraatbank.com.tr" (a "foodbank" is asked about too: only a question)
  ['health', /(^|[.-])(health|gesundheit|krankenkasse|aok|tk|barmer|dak|ikk|klinik|clinic|hospital|krankenhaus|arzt|doctor|doctolib|jameda|apotheke|pharmacy|tamin|haodf|guahao|farmacia|pharmacie|eczane|salud|sante|sanita|saglik)([.-]|$)/],
  ['government', /(^|\.)(go\.jp|lg\.jp|e-tax\.nta\.go\.jp|my\.gov\.ir|tax\.gov\.ir|ssaa\.ir|absher\.sa|moi\.gov|uaepass\.ae|chinatax|12306)(\.|$)/],
  ['government', /(^|\.)(gov|gouv|gob|gv|bund|elster|arbeitsagentur|finanzamt|bundesagentur|service-bw|amt|e-devlet|turkiye\.gov|agenziaentrate|inps|impots|ameli|seg-social|agenciatributaria|hmrc|irs|ssa)(\.|$)/],
];

function siteKind(host) {
  const h = plainHost(host).replace(/^www\./, '');
  for (const [kind, re] of SITE_KINDS) if (re.test(h)) return kind;
  return '';
}

function isRisky(label) {
  if (/^apply (the )?filters?$/.test(fold(label))) return false; // "apply" alone is an application
  // a label that starts with "search" or "filter" has no exemption of its own: "Search and book" books
  return RISKY.test(fold(label)) || RISKY_TR_FOLDED.test(fold(label)) || riskyWord(label) || RISKY_ID_ALONE.has(fold(label).replace(/^[^\p{L}]+|[^\p{L}]+$/gu, '')) || RISKY_ID_SEND.test(String(label || '').normalize('NFKC'));
}

module.exports = { isRisky, siteKind };
