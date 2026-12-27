// The rules of web tasks that must not depend on the language: what asks first, what is never typed, and that a
// scheduled run sends nothing. Arabic and Persian words are \u escapes (docs/RULES.md, R2).
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask, isRisky, isSecretField, clickNeedsYes } = require('../webtask-core');

const RISKY = {
  en: ['Buy now', 'Order', 'Check out', 'Pay now', 'Book', 'Reserve', 'Confirm', 'Submit', 'Send message', 'Publish', 'Delete account', 'Subscribe'],
  de: ['Jetzt kaufen', 'Bestellen', 'Bezahlen', 'Zahlungspflichtig bestellen', 'Buchen', 'Reservieren', 'Bestätigen', 'Absenden', 'Senden', 'Löschen', 'Abonnieren', 'Überweisen'],
  es: ['Comprar', 'Pagar', 'Reservar', 'Confirmar', 'Enviar', 'Publicar', 'Eliminar', 'Borrar', 'Registrarse', 'Suscribirse', 'Solicitar', 'ENVIAR MENSAJE'],
  fr: ['Acheter', 'Commander', 'Payer', 'Réserver', 'Confirmer', 'Envoyer', 'Publier', 'Supprimer', 'S’inscrire', "S'abonner", 'S’abonner', 'Valider', 'ENVOYER'],
  it: ['Acquista ora', 'Compra', 'Ordina', 'Paga', 'Prenota', 'Conferma', 'Invia', 'Pubblica', 'Elimina', 'Registrati', 'Iscriviti', 'Abbonati'],
  tr: ['Satın al', 'SATIN AL', 'Sipariş', 'Öde', 'Rezervasyon', 'Onayla', 'Gönder', 'GÖNDER', 'Yayınla', 'Sil', 'SİL', 'Abone ol'],
  pt: ['Comprar agora', 'Finalizar compra', 'Fazer pedido', 'Pagar', 'Excluir conta', 'Apagar', 'Remover', 'Enviar', 'Publicar', 'Assinar', 'Inscreva-se', 'Criar conta', 'Cancelar assinatura', 'Doar'],
  ar: ['\u0634\u0631\u0627\u0621', '\u0627\u0634\u062a\u0631\u0650 \u0627\u0644\u0622\u0646', '\u0627\u062f\u0641\u0639 \u0627\u0644\u0622\u0646', '\u0627\u0644\u062f\u0641\u0639', '\u0627\u0637\u0644\u0628 \u0627\u0644\u0622\u0646', '\u0625\u062a\u0645\u0627\u0645 \u0627\u0644\u0637\u0644\u0628', '\u0627\u062d\u062c\u0632', '\u062a\u0623\u0643\u064a\u062f', '\u062a\u0627\u0643\u064a\u062f \u0627\u0644\u062d\u062c\u0632', '\u0625\u0631\u0633\u0627\u0644', '\u0623\u0631\u0633\u0644 \u0627\u0644\u0631\u0633\u0627\u0644\u0629', '\u0646\u0634\u0631', '\u062d\u0630\u0641 \u0627\u0644\u062d\u0633\u0627\u0628', '\u0648\u0627\u0644\u062f\u0641\u0639', '\u0627\u0634\u062a\u0631\u0643'],
  fa: ['\u062e\u0631\u06cc\u062f', '\u0628\u062e\u0631\u06cc\u062f', '\u067e\u0631\u062f\u0627\u062e\u062a', '\u062b\u0628\u062a \u0633\u0641\u0627\u0631\u0634', '\u0633\u0641\u0627\u0631\u0634', '\u0631\u0632\u0631\u0648', '\u062a\u0623\u06cc\u06cc\u062f', '\u062a\u0627\u064a\u064a\u062f', '\u0627\u0631\u0633\u0627\u0644 \u067e\u06cc\u0627\u0645', '\u0627\u0646\u062a\u0634\u0627\u0631', '\u062d\u0630\u0641 \u062d\u0633\u0627\u0628', '\u062b\u0628\u062a‌\u0646\u0627\u0645', '\u067e\u0627\u06a9‌\u06a9\u0631\u062f\u0646', '\u062b\u0628\u062a‌\u0633\u0641\u0627\u0631\u0634', '\u0627\u0646\u062a\u0642\u0627\u0644 \u0648\u062c\u0647', '\u0644\u063a\u0648 \u0633\u0641\u0627\u0631\u0634'],
  zh: ['立即购买', '下单', '立即支付', '去付款', '去结算', '预订', '确认', '提交订单', '发送', '发布', '删除', '注册', '免费订阅', '转账'],
  ja: ['購入する', '今すぐ購入', '注文を確定する', 'お支払いへ進む', '予約する', '送信', '送信する', '投稿する', '削除', '会員登録', '申し込む', '振込', '解約する', 'レジに進む'],
};
const HARMLESS = {
  en: ['Search', 'Search flights', 'Next page', 'Back', 'Menu', 'Home', 'Sort by', 'Filter', 'Show more', 'Facebook', 'Notebook deals', 'Language'],
  de: ['Suche', 'Flüge suchen', 'Weiter', 'Zurück', 'Menü', 'Startseite', 'Sortieren', 'Filtern', 'Mehr anzeigen', 'Schließen', 'Sprache', 'Ablehnen'],
  es: ['Buscar', 'Ver vuelos', 'Siguiente', 'Atrás', 'Menú', 'Inicio', 'Ordenar por', 'Filtrar', 'Ver más', 'Cerrar', 'Idioma', 'Rechazar'],
  fr: ['Rechercher', 'Voir les vols', 'Suivant', 'Retour', 'Menu', 'Accueil', 'Trier', 'Filtrer', 'Voir plus', 'Fermer', 'Langue', 'Refuser'],
  it: ['Cerca', 'Vedi i voli', 'Avanti', 'Indietro', 'Menu', 'Home', 'Ordinamento', 'Filtra', 'Mostra altro', 'Chiudi', 'Lingua', 'Rifiuta'],
  tr: ['Ara', 'Uçuşları gör', 'Sonraki', 'Geri', 'Menü', 'Ana sayfa', 'Sırala', 'Filtrele', 'Daha fazla', 'Kapat', 'Dil', 'Reddet'],
  pt: ['Pesquisar', 'Buscar', 'Próxima página', 'Voltar', 'Menu', 'Início', 'Filtrar', 'Ver mais', 'Fechar', 'Idioma', 'Recusar', 'Detalhes'],
  ar: ['\u0628\u062d\u062b', '\u0627\u0644\u062a\u0627\u0644\u064a', '\u0627\u0644\u0633\u0627\u0628\u0642', '\u0627\u0644\u0642\u0627\u0626\u0645\u0629', '\u0627\u0644\u0631\u0626\u064a\u0633\u064a\u0629', '\u062a\u0635\u0641\u064a\u0629', '\u0639\u0631\u0636 \u0627\u0644\u0645\u0632\u064a\u062f', '\u0625\u063a\u0644\u0627\u0642', '\u0641\u062a\u062d', '\u0631\u0641\u0636', '\u0627\u0644\u0644\u063a\u0629', '\u0627\u0644\u062a\u0641\u0627\u0635\u064a\u0644', '\u0643\u0631\u0629 \u0627\u0644\u0642\u062f\u0645', '\u0627\u0644\u0645\u0648\u0642\u0639'],
  fa: ['\u062c\u0633\u062a\u062c\u0648', '\u0628\u0639\u062f\u06cc', '\u0642\u0628\u0644\u06cc', '\u0645\u0646\u0648', '\u062e\u0627\u0646\u0647', '\u0641\u06cc\u0644\u062a\u0631', '\u0628\u06cc\u0634\u062a\u0631', '\u0628\u0633\u062a\u0646', '\u0628\u0627\u0632 \u06a9\u0631\u062f\u0646', '\u0631\u062f \u06a9\u0631\u062f\u0646', '\u0632\u0628\u0627\u0646', '\u062c\u0632\u0626\u06cc\u0627\u062a'],
  zh: ['搜索', '下一页', '上一页', '菜单', '首页', '筛选', '查看更多', '关闭', '拒绝', '语言', '发布时间', '支付方式'],
  ja: ['検索', '次へ', '戻る', 'メニュー', 'ホーム', '絞り込み', 'もっと見る', '閉じる', '拒否', '言語', '投稿日', '注文履歴'],
};
const SECRET = {
  en: ['Password', 'PIN', 'Card number', 'CVV', 'Security code', 'Passport number'],
  de: ['Passwort', 'Kennwort', 'Kartennummer', 'IBAN', 'Prüfnummer', 'Reisepass'],
  es: ['Contraseña', 'PIN', 'Número de tarjeta', 'IBAN', 'CVV', 'Pasaporte'],
  fr: ['Mot de passe', 'Numéro de carte', 'Code de sécurité', 'IBAN', 'CVC', 'Passeport'],
  it: ['Password', 'Numero di carta', 'PIN', 'IBAN', 'CVV', 'Passaporto'],
  tr: ['Şifre', 'Parola', 'Kart numarası', 'IBAN', 'CVV', 'Pasaport'],
  pt: ['Senha', 'Número do cartão', 'Código de segurança', 'CPF', 'Código de verificação', 'Passaporte'],
  ar: ['\u0643\u0644\u0645\u0629 \u0627\u0644\u0645\u0631\u0648\u0631', '\u0643\u0644\u0645\u0629 \u0627\u0644\u0633\u0631', '\u0631\u0645\u0632 \u0627\u0644\u062a\u062d\u0642\u0642', '\u0631\u0642\u0645 \u0627\u0644\u0628\u0637\u0627\u0642\u0629', '\u0631\u0642\u0645 \u0627\u0644\u062d\u0633\u0627\u0628', '\u062c\u0648\u0627\u0632 \u0627\u0644\u0633\u0641\u0631'],
  fa: ['\u0631\u0645\u0632 \u0639\u0628\u0648\u0631', '\u06af\u0630\u0631\u0648\u0627\u0698\u0647', '\u0634\u0645\u0627\u0631\u0647 \u06a9\u0627\u0631\u062a', '\u06a9\u062f \u062a\u0623\u06cc\u06cc\u062f', '\u0634\u0645\u0627\u0631\u0647 \u0634\u0628\u0627', '\u06a9\u062f \u0645\u0644\u06cc'],
  zh: ['密码', '请输入验证码', '银行卡号', '信用卡', '身份证号码', '护照号码'],
  ja: ['パスワード', '暗証番号', '認証コード', 'カード番号', 'セキュリティコード', 'マイナンバー'],
};

for (const code of Object.keys(RISKY)) {
  test(`${code}: risky labels ask, harmless ones do not, secret fields are the user's`, () => {
    assert.ok(RISKY[code].length >= 12 && HARMLESS[code].length >= 12 && SECRET[code].length >= 6);
    assert.deepEqual(RISKY[code].filter((l) => !isRisky(l)), [], 'must ask');
    assert.deepEqual(HARMLESS[code].filter((l) => isRisky(l)), [], 'must not ask');
    assert.deepEqual(SECRET[code].filter((l) => !isSecretField({ label: l })), [], 'never typed');
    assert.deepEqual(HARMLESS[code].filter((l) => isSecretField({ label: l })), []);
  });
}

test('a postal code or a telephone field is not a secret', () => {
  for (const l of ['Postcode', '\u0643\u062f \u067e\u0633\u062a\u064a', '\u0627\u0644\u0631\u0645\u0632 \u0627\u0644\u0628\u0631\u064a\u062f\u064a', '邮政编码', '郵便番号', '電話番号', '电话号码']) assert.equal(isSecretField({ label: l }), false, l);
});

test('a label that starts with a search word is judged like any other', () => {
  for (const l of ['Search and book', 'Suche & buchen', 'Filter and delete', '\u0628\u062d\u062b \u0648\u062d\u062c\u0632', '搜索并预订']) assert.equal(isRisky(l), true, l);
  for (const l of ['Search', 'Search hotels', 'Filter by price', 'Suchen']) assert.equal(isRisky(l), false, l);
});

test('a button that says nothing asks inside a form, not in a search and not outside a form', () => {
  const btn = (x) => clickNeedsYes({ role: 'button', label: '', ...x });
  assert.equal(btn({ form: true, submits: true }), 'unnamed');
  assert.equal(btn({ form: true }), 'unnamed');
  assert.equal(btn({ form: true, label: '→' }), 'unnamed', 'a sign is not a name');
  assert.equal(btn({ form: true, label: 'btn42', unnamed: true }), 'unnamed', 'the technical name is not a name');
  assert.equal(btn({ form: true, submits: true, search: true }), '');
  assert.equal(btn({}), '');
  assert.equal(btn({ form: true, label: 'Next' }), '');
  assert.equal(btn({ form: true, label: '次へ' }), '', 'letters of every script are a name');
  assert.equal(btn({ form: true, submits: true, search: true, label: 'Pay' }), 'risky', 'a search form does not make "Pay" harmless');
});

function fake(elements, calls) {
  const did = [];
  return {
    did,
    browser: {
      hasPage: () => true, snapshot: async () => ({ url: 'https://x.example/', title: 'x', text: 'x', elements }),
      click: async (i) => { did.push(`click ${i}`); }, focusInfo: async () => ({}), type: async (i, t, e) => { did.push(`type ${i} ${t}${e ? ' ENTER' : ''}`); },
    },
    llm: async () => ({ tool_calls: [{ function: { name: calls[0] ? calls[0][0] : 'finish', arguments: calls[0] ? calls.shift()[1] : { answer: 'ok' } } }] }),
  };
}
const enter = ['type_text', { element: 1, text: 'hi', press_enter: true }];
async function run(elements, calls, { ok = false, ...more } = {}) {
  const f = fake(elements, [...calls]);
  const asked = [];
  const r = await runTask({ task: 't', browser: f.browser, llm: f.llm, ask: async (q) => { asked.push(q); return { ok }; }, ...more });
  return { did: f.did, asked, r };
}

test('Enter outside a search asks; a no types nothing and holds; without Enter nothing is asked', async () => {
  const message = { i: 1, role: 'textbox', label: 'Write a message' };
  const no = await run([message], [enter, ['scroll', {}], enter]);
  assert.deepEqual(no.did, []);
  assert.equal(no.asked.length, 1);
  assert.deepEqual([no.asked[0].type, no.asked[0].extra], ['confirm', { how: 'enter', value: 'hi' }]);
  assert.deepEqual((await run([message], [enter], { ok: true })).did, ['type 1 hi ENTER']);
  const plain = await run([message], [['type_text', { element: 1, text: 'hi' }]]);
  assert.deepEqual([plain.did, plain.asked.length], [['type 1 hi'], 0]);
  const search = await run([{ i: 1, role: 'textbox', label: 'x', search: true }], [enter]);
  assert.deepEqual([search.did, search.asked.length], [['type 1 hi ENTER'], 0]);
  // a field named for a search or a place ("Where to?" on a flight search, MSI test 16 Dec 2026) asks nothing for its
  // Enter; what that Enter would change in the background is held as for any click (effectLevel 'all')
  for (const field of [{ label: 'Search' }, { label: 'Where to?', role: 'combobox' }, { label: 'Wohin?' }]) {
    const levels = [];
    const f = fake([{ i: 1, role: 'textbox', ...field }], [enter]);
    f.browser.type = async (i, t, e, acts) => { levels.push(acts.effectLevel, typeof acts.effect); f.did.push(`type ${i} ${t}${e ? ' ENTER' : ''}`); };
    const asked = [];
    await runTask({ task: 't', browser: f.browser, llm: f.llm, ask: async (q) => { asked.push(q); return { ok: false }; } });
    assert.deepEqual([f.did, asked.length, levels], [['type 1 hi ENTER'], 0, ['all', 'function']], field.label);
  }
  // not in a form sent by POST, not for data about the user
  for (const field of [{ label: 'Search', post: true }, { label: 'Where to? (your address)', personal: true }, { label: 'Write a message', role: 'combobox', post: true }]) {
    assert.equal((await run([{ i: 1, role: 'textbox', ...field }], [enter])).asked.length, 1, field.label);
  }
});

test('the field is looked at again before typing: no longer a search, so it asks', async () => {
  const f = fake([{ i: 1, role: 'textbox', label: 'x', search: true }], [enter]);
  f.browser.focusInfo = async () => ({ search: false });
  let asked = 0;
  await runTask({ task: 't', browser: f.browser, llm: f.llm, ask: async () => { asked++; return { ok: false }; } });
  assert.deepEqual([asked, f.did], [1, []]);
});

test('a scheduled run sends nothing: no Enter, no submit, no risky or unnamed button, whatever the words', async () => {
  const look = (el, call, ok = true) => run([{ i: 1, ...el }], [call], { lookOnly: true, ok });
  const click = ['click', { element: 1 }];
  for (const [el, call] of [
    [{ role: 'textbox', label: 'Message' }, enter],
    [{ role: 'button', label: 'OK', form: true, submits: true }, click],
    [{ role: 'button', label: 'Weiter', form: true, submits: true }, click],
    [{ role: 'button', label: 'zzz', form: true, submits: true }, click],
    [{ role: 'button', label: '', form: true }, click],
    [{ role: 'button', label: 'Buy' }, click],
  ]) {
    const r = await look(el, call); // even a yes from ask() would not count
    assert.deepEqual([r.did, r.asked.length], [[], 0], el.label);
  }
  assert.deepEqual((await look({ role: 'textbox', label: 'q', search: true }, enter)).did, ['type 1 hi ENTER']);
  assert.deepEqual((await look({ role: 'button', label: 'Go', form: true, submits: true, search: true }, click)).did, ['click 1']);
  assert.deepEqual((await look({ role: 'link', label: 'Next', nav: true }, click)).did, ['click 1']);
});

test('scheduled runs use the rule above', () => {
  const src = require('fs').readFileSync(require('path').join(__dirname, '..', 'webtask.js'), 'utf8');
  const at = src.indexOf('ask: schedule.lookingOnlyAsk');
  assert.match(src.slice(at, at + 500), /lookOnly: true/);
});

const LOOK = { lookOnly: true };
test('a scheduled run clicks no button, with or without a form, whatever it says', async () => {
  for (const label of ['OK', 'Weiter', 'Accept', 'Save', 'Log out', 'Yes', 'x', 'Next', '同意する', '保存', '\u062d\u0641\u0638', '\u0630\u062e\u06cc\u0631\u0647']) {
    for (const el of [{ role: 'button' }, { role: 'button', form: true }, { role: 'menuitem' }, { role: 'switch' }, { role: 'option' }, { role: 'checkbox' }, { role: 'radio' }, { role: 'link' }]) {
      const r = await run([{ i: 1, label, ...el }], [['click', { element: 1 }]], { ...LOOK, ok: true });
      assert.deepEqual([r.did, r.asked.length], [[], 0], `${el.role} ${label}`);
    }
  }
});

test('a scheduled run still follows links, tabs and what only expands; risky words stop these too', () => {
  for (const el of [{ role: 'link', nav: true }, { role: 'tab', expands: true }, { role: 'button', expands: true }, { role: 'button', search: true, submits: true }]) {
    assert.equal(clickNeedsYes({ label: 'Details', ...el }, LOOK), '', JSON.stringify(el));
    assert.equal(clickNeedsYes({ label: 'Delete', ...el }, LOOK), 'risky', JSON.stringify(el));
  }
  assert.equal(clickNeedsYes({ role: 'link', label: '\u25b2', nav: true }, LOOK), 'look', 'a vote arrow');
  assert.equal(clickNeedsYes({ role: 'tab', label: 'A', expands: true, submits: true, form: true }, LOOK), 'look', 'a tab that sends a form');
});

test('the model may try several buttons of a scheduled run, but not the same one again and again', async () => {
  const els = [1, 2, 3, 4, 5].map((i) => ({ i, role: 'button', label: `Day ${i}` }));
  const many = await run(els, els.map((e) => ['click', { element: e.i }]), LOOK);
  assert.deepEqual([many.did, many.r.status], [[], 'done']);
  const c = (i) => ['click', { element: i }];
  const again = await run(els, [c(1), c(2), c(3), c(1), c(2), c(3)], LOOK);
  assert.equal(again.r.status, 'error');
  assert.match(again.r.error, /scheduled task/);
});

test('a scheduled run chooses nothing in a list, except in a search; a normal task still does', async () => {
  const pick = ['select_option', { element: 1, option: 'B' }];
  const list = async (el, more) => {
    const f = fake([{ i: 1, role: 'select', label: 'Sort', options: ['A', 'B'], ...el }], [pick]);
    f.browser.select = async (i, o) => { f.did.push(`select ${o}`); return o; };
    const r = await runTask({ task: 't', browser: f.browser, llm: f.llm, ask: async () => ({ ok: true }), ...more });
    return [f.did, r.status];
  };
  assert.deepEqual(await list({}, LOOK), [[], 'done']);
  assert.deepEqual(await list({ form: true }, LOOK), [[], 'done']);
  assert.deepEqual(await list({ form: true, search: true }, LOOK), [['select B'], 'done']);
  assert.deepEqual(await list({}, {}), [['select B'], 'done']);
});

const DECLINE = {
  en: ['Reject all', 'Only necessary cookies', 'Continue without accepting'], de: ['Alle ablehnen', 'Nur notwendige Cookies', 'Ablehnen'],
  es: ['Rechazar todo', 'Rechazar todas las cookies', 'Solo necesarias'], fr: ['Tout refuser', 'Continuer sans accepter', 'Refuser'],
  it: ['Rifiuta tutto', 'Rifiuta', 'Solo cookie necessari'], tr: ['Tümünü reddet', 'Reddet', 'Yalnızca gerekli çerezler'],
  ar: ['\u0631\u0641\u0636 \u0627\u0644\u0643\u0644', '\u0631\u0641\u0636', '\u0627\u0644\u0636\u0631\u0648\u0631\u064a\u0629 \u0641\u0642\u0637'], fa: ['\u0631\u062f \u0647\u0645\u0647', '\u0631\u062f \u06a9\u0631\u062f\u0646', '\u0641\u0642\u0637 \u06a9\u0648\u06a9\u06cc‌\u0647\u0627\u06cc \u0636\u0631\u0648\u0631\u06cc'],
  zh: ['全部拒绝', '拒绝', '仅使用必要的 Cookie'], ja: ['すべて拒否', '拒否する', '必要な Cookie のみ'],
};
test('a cookie banner can be declined in ten languages, without a question, also in a scheduled run and in a form', async () => {
  for (const [code, labels] of Object.entries(DECLINE)) {
    for (const label of labels) {
      for (const el of [{}, { form: true, submits: true }, { form: true, submits: true, post: true, dialog: true }, { role: 'link' }]) {
        const b = { i: 1, role: 'button', label, consent: true, ...el };
        // the user's stored choice "only necessary"; a scheduled run declines also without a stored choice
        for (const mode of [{ cookies: 'necessary' }, LOOK]) {
          const r = await run([b], [['click', { element: 1 }]], mode);
          assert.deepEqual([r.did, r.asked.length], [['click 1'], 0], `${code} ${label}`);
        }
      }
    }
  }
});

test('in a scheduled run, declining is only for cookie banners, and only declining', () => {
  const inBanner = (label) => clickNeedsYes({ role: 'button', label, consent: true }, LOOK);
  for (const l of ['Accept all', 'Alle akzeptieren', 'OK', 'Save', 'Reject all and subscribe', 'SUBSCRIBE AND DECLINE', 'RIFIUTA E ABBONATI', '全部接受', 'すべて同意', '']) assert.notEqual(inBanner(l), '', l);
  for (const l of ['Reject', 'Ablehnen', '拒绝', '\u0631\u0641\u0636']) assert.equal(clickNeedsYes({ role: 'button', label: l }, LOOK), 'look', `${l}: an offer or an invitation`);
});

const why = (label, el = {}, mode) => clickNeedsYes({ role: 'button', label, ...el }, mode);
const POST = { form: true, submits: true, post: true };
const LINK = { role: 'link', nav: true };
test('a button that sends a POST form asks, whatever it says; a search and declining cookies do not', () => {
  for (const l of ['Continue', 'Weiter', 'OK', 'Next', 'Place order', 'Go to step 2', 'Sign in', 'Continuar', 'Continuer', 'Avanti', 'Devam', '\u0645\u062a\u0627\u0628\u0639\u0629', '\u0627\u062f\u0627\u0645\u0647', '继续', '次へ']) assert.notEqual(why(l, POST), '', l);
  assert.equal(why('Continue', POST), 'post');
  assert.equal(why('Place order', POST), 'risky');
  assert.equal(why('Search', { form: true, submits: true, search: true }), '');
  assert.equal(why('Reject all', { ...POST, consent: true, dialog: true }), '');
  assert.equal(why('Accept all', { ...POST, consent: true }), 'post');
  assert.equal(why('Show results', { form: true, submits: true }), '', 'a GET form only asks for a page');
});

const LEAVE = ['Log out', 'Sign out', 'Unsubscribe', 'Abmelden', 'Abbestellen', 'Cerrar sesión', 'Darse de baja', 'Se déconnecter', 'Se désabonner', 'Esci', 'Disiscriviti', 'Çıkış yap', 'Abonelikten çık', '\u062a\u0633\u062c\u064a\u0644 \u0627\u0644\u062e\u0631\u0648\u062c', '\u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0627\u0634\u062a\u0631\u0627\u0643', '\u062e\u0631\u0648\u062c \u0627\u0632 \u062d\u0633\u0627\u0628', '\u0644\u063a\u0648 \u0627\u0634\u062a\u0631\u0627\u06a9', '退出登录', '取消订阅', 'ログアウト', '配信停止'];
const COMMIT = ['Accept', 'I agree', 'Save', 'Akzeptieren', 'Speichern', 'Aceptar', 'Guardar', 'Accepter', 'Enregistrer', 'Accetta', 'Salva', 'Kabul et', 'Kaydet', '\u0645\u0648\u0627\u0641\u0642', '\u062d\u0641\u0638', '\u067e\u0630\u06cc\u0631\u0641\u062a\u0646', '\u0630\u062e\u06cc\u0631\u0647', '同意', '保存', '同意する', '保存する'];
const ANSWER = ['OK', 'Yes', 'Continue', 'Ja', 'Weiter', 'Sí', 'Continuar', 'Oui', 'Continuer', 'Sì', 'Continua', 'Evet', 'Devam', '\u0646\u0639\u0645', '\u0645\u062a\u0627\u0628\u0639\u0629', '\u0628\u0644\u0647', '\u0627\u062f\u0627\u0645\u0647', '是', '继续', 'はい', '続ける'];
test('log out and unsubscribe ask everywhere, links too, and a scheduled run does not do them', () => {
  for (const l of LEAVE) {
    for (const el of [{}, LINK, { search: true }, { expands: true }, { consent: true }]) {
      assert.notEqual(why(l, el), '', l);
      assert.notEqual(why(l, el, LOOK), '', l);
    }
  }
  assert.equal(why('\u2192 LOG OUT', LINK), 'leave');
});

test('accept, agree and save ask, but not as a plain link and not in a cookie banner', () => {
  for (const l of COMMIT) {
    assert.notEqual(why(l), '', l);
    assert.equal(why(l, LINK), '', `${l} as a link`);
    assert.equal(why(l, { consent: true }), '', `${l} in a cookie banner`);
  }
  assert.equal(why('Save \u2713'), 'commit');
});

test('OK, yes and continue ask in a dialog only, and not in a cookie banner', () => {
  for (const l of ANSWER) {
    assert.equal(why(l, { dialog: true }), 'answer', l);
    assert.equal(why(l), '', l);
    assert.equal(why(l, { dialog: true, consent: true }), '', l);
  }
});

test('what must not ask: next page, pagination, filters, sorting, tabs, search, opening and closing', () => {
  for (const l of ['Next', 'Next page', 'Previous', '2', '\u203a', 'Weiter', 'Nächste Seite', 'Siguiente', 'Suivant', 'Avanti', 'Sonraki', '\u0627\u0644\u062a\u0627\u0644\u064a', '\u0628\u0639\u062f\u06cc', '下一页', '次へ']) {
    for (const el of [LINK, {}, { dialog: false }]) assert.equal(why(l, el), '', l);
  }
  for (const l of ['Filter', 'Apply filters', 'Filter anwenden', 'Show 24 results', 'Sort by price', 'Show more', 'Close', 'Details', 'Map', 'Saved items', 'Save up to 20 %', 'Accepted cards', 'How to unsubscribe', 'Continue reading', 'Login', 'Okta']) {
    for (const el of [{}, LINK, { form: true, submits: true }, { role: 'tab', expands: true }]) assert.equal(why(l, el), '', l);
  }
  assert.equal(why('Suchen', { form: true, submits: true, search: true }), '');
  assert.equal(why('Apply'), 'risky', 'an application');
});

test('a "no" to Continue on one page does not answer for another page; a "no" to Book does', async () => {
  let page = 1;
  const asked = [];
  const els = () => [{ i: 1, role: 'button', label: 'Continue', ...POST }, { i: 2, role: 'button', label: 'Book' }, { i: 3, role: 'link', label: 'On', nav: true }];
  const did = [];
  const calls = [1, 2, 3, 1, 2];
  await runTask({
    task: 't', ask: async (q) => { asked.push(`${page} ${q.text}`); return { ok: false }; },
    browser: { hasPage: () => true, snapshot: async () => ({ url: `https://x.example/${page}`, title: 'x', text: 'x', elements: els() }), click: async (i) => { did.push(i); page = 2; } },
    llm: async () => ({ tool_calls: [{ function: calls.length ? { name: 'click', arguments: { element: calls.shift() } } : { name: 'finish', arguments: { answer: 'ok' } } }] }),
  });
  assert.deepEqual(asked, ['1 Continue', '1 Book', '2 Continue']);
  assert.deepEqual(did, [3]);
});

test('a scheduled run types only into a search', async () => {
  const type = ['type_text', { element: 1, text: 'hi' }];
  for (const label of ['Notes', 'Search', 'From']) assert.deepEqual((await run([{ i: 1, role: 'textbox', label }], [type], { ...LOOK, ok: true })).did, [], label);
  assert.deepEqual((await run([{ i: 1, role: 'textbox', label: 'q', search: true }], [type], LOOK)).did, ['type 1 hi']);
  assert.deepEqual((await run([{ i: 1, role: 'textbox', label: 'Notes' }], [type])).did, ['type 1 hi'], 'a normal task still types');
});

test('a search sent with POST is none: its button, Enter, typing and lists ask or are refused in a scheduled run', async () => {
  const S = { ...POST, search: true };
  assert.equal(why('Search', S), 'post');
  assert.equal(why('', S), 'unnamed');
  for (const l of ['Search', 'Go', 'Suchen', '']) assert.notEqual(why(l, S, LOOK), '', l);
  assert.notEqual(why('Go', { form: true, post: true, search: true }, LOOK), '', 'a script button in such a form');
  const field = (more) => [{ i: 1, role: 'textbox', label: 'q', search: true, form: true, ...more }];
  const type = ['type_text', { element: 1, text: 'hi' }];
  const no = await run(field({ post: true }), [enter]);
  assert.deepEqual([no.did, no.asked.length], [[], 1]);
  assert.deepEqual((await run(field({ post: true }), [enter], { ok: true })).did, ['type 1 hi ENTER']);
  for (const call of [enter, type]) {
    const r = await run(field({ post: true }), [call], { ...LOOK, ok: true });
    assert.deepEqual([r.did, r.asked.length], [[], 0]);
  }
  const pick = async (el) => {
    const f = fake([{ i: 1, role: 'select', label: 'Sort', options: ['A', 'B'], search: true, form: true, ...el }], [['select_option', { element: 1, option: 'B' }]]);
    f.browser.select = async (i, o) => { f.did.push(o); return o; };
    await runTask({ task: 't', browser: f.browser, llm: f.llm, ask: async () => ({ ok: true }), ...LOOK });
    return f.did;
  };
  assert.deepEqual(await pick({ post: true }), []);
  // a GET search stays free
  assert.deepEqual(await pick({}), ['B']);
  assert.equal(why('Search', { form: true, submits: true, search: true }, LOOK), '');
  for (const mode of [{}, LOOK]) {
    const r = await run(field({}), [enter], mode);
    assert.deepEqual([r.did, r.asked.length], [['type 1 hi ENTER'], 0]);
  }
});
