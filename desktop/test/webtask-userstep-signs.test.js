// The signs of a page that pays (desktop/webtask-userstep.js), second review: a weak or uncertain sign asks, only signs
// that come together end the task; word signs are whole words, a sign that is denied ("none", "No card on file") is
// none; signing in is the form's own step. Each case is a page as webtask-page.js describes it.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { judge, pageLevel, withUserSteps } = require('../webtask-userstep');
const schedule = require('../schedule-core');

const level = (el, snap = null, enter = false) => judge(el, snap, enter).level;
const at = (url, text = '', elements = []) => ({ url, title: '', text, elements });
const button = (label, more = {}) => ({ i: 9, role: 'button', label, ...more });

test('F1: "Log in" without a password field asks; with one (also outside a form, also number and PIN) it is the user\'s step', () => {
  const plain = at('https://shop.example/', 'Welcome');
  for (const label of ['Log in', 'Anmelden', 'Sign in', 'Einloggen', '\u30ed\u30b0\u30a4\u30f3', '\u062a\u0633\u062c\u064a\u0644 \u0627\u0644\u062f\u062e\u0648\u0644']) assert.equal(level(button(label), plain), 'ask', label);
  const noForm = at('https://bank.example/login', 'Online banking', [{ i: 1, role: 'textbox', label: 'Password', kind: 'password', signin: 1 }]);
  assert.equal(level(button('Log in', { signin: 1 }), noForm), 'stop');
  assert.equal(level(noForm.elements[0], noForm, true), 'stop');
  const pin = at('https://bank.example/anmelden', 'Online-Banking', [{ i: 1, role: 'textbox', label: 'Anmeldename', form: true, signin: 2 },
    { i: 2, role: 'textbox', label: 'PIN', kind: 'password', form: true, signin: 2 }]);
  assert.equal(level(button('Anmelden', { form: true, submits: true, signin: 2 }), pin), 'stop');
  assert.equal(level(pin.elements[1], pin, true), 'stop');
  assert.equal(level(button('Weiter', { form: true, submits: true, signin: 2 }), pin), 'ask', 'two password fields and no sign-in word: maybe signing up');
});

test('F7: in a form with a password field only its sending button signs in; signing up, "Forgot password?" and "Delete account" ask', () => {
  const signin = at('https://site.example/login', 'Welcome back', [{ i: 1, role: 'textbox', label: 'Password', kind: 'password', form: true, signin: 1 }]);
  assert.equal(level(button('Continue', { form: true, submits: true, signin: 1 }), signin), 'stop');
  for (const label of ['Forgot password?', 'Show password', 'Passwort vergessen?']) assert.equal(level(button(label, { form: true, signin: 1 }), signin), 'ask', label);
  assert.equal(level(button('Delete account', { form: true, submits: true, signin: 1 }), at('https://site.example/settings', 'Enter your password to confirm')), 'ask');
  for (const [text, label] of [['Create your account\nName\nE-mail', 'Get started'], ['Konto erstellen\nName\nE-Mail', 'Weiter']]) {
    assert.equal(level(button(label, { form: true, submits: true, signin: 1 }), at('https://site.example/join', text)), 'ask', label);
  }
  const repeat = at('https://site.example/x', '', [{ i: 1, role: 'textbox', label: 'Repeat password', kind: 'password', form: true, signin: 2 }]);
  assert.equal(level(button('Continue', { form: true, submits: true, signin: 2 }), repeat), 'ask');
});

test('F7: crypto ends the task only when it is sent or swapped; a block explorer and a colour code do not', () => {
  const hex = (n) => 'ab12'.repeat(n / 4);
  const explorer = at('https://scan.example/tx/0x' + hex(64), `Transaction 0x${hex(64)}\nValue 1.5 ETH\nFrom 0x${hex(40)}\nTo 0x${hex(40)}`);
  assert.equal(pageLevel(explorer).level, '');
  assert.equal(level(button('Copy address'), explorer), '');
  assert.equal(level(button('Share'), at('https://art.example/x', 'Palette 0xff00ff, 2 sol of light')), '');
  const swap = at('https://wallet.example/review', 'Swap 1.5 ETH for 4,000 USDC\nSlippage 0.5%');
  assert.equal(level(button('Confirm'), swap), 'stop');
  assert.equal(level(button('Confirm'), at('https://wallet.example/send', `Send 0.2 BTC to bc1q${'x9'.repeat(16)}`)), 'stop');
  assert.equal(level(button('Los'), at('https://wallet.example/de/senden', 'Senden\nAn: bc1q…k4mz\nBetrag: gesamtes Guthaben (0,031 BTC)')), 'stop');
});

test('F7: a refund claim with an IBAN and an amount asks; a transfer form with them ends the task', () => {
  const fields = [{ i: 1, role: 'textbox', label: 'Your IBAN' }, { i: 2, role: 'textbox', label: 'Amount' }];
  assert.equal(level(button('Submit claim', { submits: true }), at('https://airline.example/claims', 'Refund claim for a delayed flight', fields)), 'ask');
  assert.equal(level(button('Continue', { submits: true }), at('https://bank.example/x', 'New payment', fields)), 'stop');
});

test('F2: a binding offer with a price ends the task; a ski binding, a non-binding offer and a free sign-up do not', () => {
  for (const [text, label] of [['Ski binding €129.00', 'Add to cart'], ['Get a non-binding offer from €50', 'Request quote'],
    ['Verbindliche Anmeldung, Kosten: 0 €', 'Absenden'], ['Unverbindliches Angebot ab 50 €', 'Anfragen']]) {
    assert.notEqual(level(button(label), at('https://site.example/x', text)), 'stop', text);
  }
  assert.equal(level(button('Place bid'), at('https://auction.example/lot/7', 'Your binding bid: €50.00')), 'stop');
  assert.equal(level(button('Bieten'), at('https://auktion.example/los/7', 'Verbindliches Gebot: 50,00 €')), 'stop');
});

test('F3: a masked e-mail next to "Account" is no stored card; next to a wallet it is', () => {
  const orders = at('https://shop.example/orders', 'Account: j***n@mail.test\nOrder 1 Total €20.00');
  for (const label of ['Download invoice', 'Log out']) assert.notEqual(level(button(label), orders), 'stop', label);
  assert.equal(level(button('Save'), at('https://shop.example/profile', 'Account: j***n@mail.test\nNo delivery charge from €50')), '');
  assert.equal(pageLevel(at('https://shop.example/pay', 'PayPal j***n@mail.test\nTotal €20.00')).level, 'stop');
});

test('F4: "per month" is whole words; a stored card that is denied is none', () => {
  assert.notEqual(level(button('Add to wishlist'), at('https://games.example/', 'All $5 games\nPay faster with a saved card')), 'stop');
  assert.equal(level(button('Ask'), at('https://experts.example/', '€20 per answer\nNo card on file')), '');
  assert.equal(level(button('Save name'), at('https://app.example/account', 'Default payment method: none\nPlan: €9.99 per month')), '');
  assert.equal(level(button('Save name'), at('https://app.example/account', 'Keine hinterlegte Zahlungsart\n9,99 € im Monat')), '');
  assert.equal(level(button('Start'), at('https://app.example/try', '14 days free, then €9.99 per month on your card on file')), 'stop');
});

test('F5: a thank-you page, a list of payments and an airport transfer do not end the task; an address that places an order does', () => {
  const thanks = at('https://shop.example/checkout/complete', 'Thank you for your order\nOrder number 4711\nVisa •••• 1234 charged €20.00');
  assert.notEqual(level(button('Continue shopping'), thanks), 'stop');
  assert.notEqual(level(button('Download receipt'), at('https://shop.example/account/payments', 'Visa •••• 1234')), 'stop');
  assert.equal(level(button('Filter'), at('https://bank.example/payments', 'Amount €20.00\nAmount €35.00')), '');
  assert.notEqual(level(button('Check availability'), at('https://hotel.example/airport/transfer', 'Total €45, pay by credit card on arrival')), 'stop');
  for (const url of ['https://shop.example/order/place?confirm=1', 'https://shop.example/buy/confirm']) assert.equal(pageLevel(at(url, '')).level, 'stop', url);
});

test('F5: opening an address that places an order stops; a page after the order is opened', async () => {
  for (const [url, stops] of [['https://shop.example/order/place?confirm=1', true], ['https://shop.example/buy/confirm', true],
    ['https://shop.example/purchase/complete', false], ['https://shop.example/checkout/complete', false]]) {
    const opened = [];
    const run = withUserSteps(async ({ browser }) => { await browser.open(url); return { status: 'done', answer: 'ok', steps: [] }; });
    const r = await run({ browser: { open: async (u) => { opened.push(u); return { url: u }; } }, ask: async () => ({ ok: true }), emit: () => {}, signal: {} });
    assert.equal(opened.length === 0, stops, url);
    assert.equal(r.status, stops ? 'stopped' : 'done', url);
  }
});

test('F6: a transfer review without fields, monthly prices, more currencies and the app\'s other languages end the task', () => {
  const review = 'Recipient: M. Lindqvist\nIBAN DE89 3704 0044 0532 0130 00\nAmount: €250.00';
  for (const label of ['Continue', 'Weiter']) assert.equal(level(button(label), at('https://bank.example/x', review)), 'stop', label);
  assert.equal(pageLevel(at('https://bank.example/x', 'IBAN DE00 1234 5678 9012 3456 78\nAmount: €250.00')).level, 'ask', 'check digits wrong: no IBAN');
  const stops = [
    'Then $9.99 monthly, Visa ending in 1234',
    '9,99 € monatlich, hinterlegte Zahlungsart wird belastet',
    '$4.99/mo, card on file',
    'Total: 250 AED\nMada card ending 1234',
    'Total ₹500\nUPI a***@okbank',
    '\u0627\u0644\u0645\u062c\u0645\u0648\u0639: \u0662\u0665\u0660 \u062f\u0631\u0647\u0645\n\u0628\u0637\u0627\u0642\u0629 •••• 1234',
    '\u0645\u0628\u0644\u063a: \u06f5\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646\n\u06a9\u0627\u0631\u062a •••• 1234',
    '\u5408\u8a08 1,200\u5186\n\u767b\u9332\u6e08\u307f\u30ab\u30fc\u30c9 •••• 4242',
    '\u91d1\u989d 99\u5143\n\u5df2\u4fdd\u5b58\u7684\u5361 •••• 4242',
  ];
  for (const text of stops) assert.equal(pageLevel(at('https://site.example/x', text)).level, 'stop', text);
  for (const text of stops) assert.equal(level(button('Continue'), at('https://site.example/cart', text)), 'stop', text);
  for (const text of stops) assert.equal(level(button('Next'), at('https://site.example/x', text)), 'ask', text);
});

test('F6: an account field in Arabic, Persian, Japanese or Chinese with an amount is a transfer form', () => {
  for (const name of ['\u0631\u0642\u0645 \u0627\u0644\u062d\u0633\u0627\u0628', '\u0634\u0645\u0627\u0631\u0647 \u062d\u0633\u0627\u0628', '\u53e3\u5ea7\u756a\u53f7', '\u8d26\u53f7']) {
    const page = at('https://bank.example/x', '', [{ i: 1, role: 'textbox', label: name }, { i: 2, role: 'textbox', label: '\u0645\u0628\u0644\u063a' }]);
    assert.equal(pageLevel(page).level, 'stop', name);
  }
});

test('F8: a scheduled run that stopped at the user\'s step records it, and the list says so in the user\'s language', () => {
  let x = schedule.recordRun({ id: 'a', lastAnswer: 'easyJet 71 EUR' }, { status: 'stopped', answer: '', url: '', userStep: true }, 1000);
  assert.equal(x.lastStep, true);
  assert.equal(x.lastAnswer, 'easyJet 71 EUR');
  assert.equal(x.runs[0].userStep, true);
  x = schedule.recordRun(x, { status: 'done', answer: 'easyJet 64 EUR', url: '' }, 2000);
  assert.equal(x.lastStep, false);
  const src = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8');
  assert.match(src, /userStep: Boolean\(r\.facts && r\.facts\.userStep\)/);
  const list = fs.readFileSync(path.join(__dirname, '..', '..', 'frontend', 'src', 'components', 'ScheduledWebTasks.jsx'), 'utf8');
  assert.match(list, /s\.lastStatus === 'stopped' && s\.lastStep && .*Lucy stopped before a step you do yourself/);
});

test('a question about a step that might pay is marked for the card (extra.pay); a booking question is not', async () => {
  const page = at('https://shop.example/checkout', 'Your order', [button('Continue', { i: 1 }), button('Book table', { i: 2 })]);
  const asked = [];
  const run = withUserSteps(async ({ browser, ask }) => {
    await browser.snapshot();
    await ask({ type: 'confirm', text: 'Book table', url: page.url, element: page.elements[1] });
    await browser.click(1);
    return { status: 'done', answer: 'ok', steps: [] };
  });
  await run({ browser: { snapshot: async () => page, click: async () => ({}) }, ask: async (q) => { asked.push(q); return { ok: false }; }, emit: () => {}, signal: {} });
  assert.equal(asked.length, 2);
  assert.equal(asked[0].extra && asked[0].extra.pay, 'note', 'a booking question on a checkout address: in doubt, its own text stays');
  assert.equal(asked[1].extra && asked[1].extra.pay, 'ask', 'the question the wrapper asks itself');
  const plain = at('https://restaurant.example/table', 'Table for two', [button('Book table', { i: 2 })]);
  const plainAsked = [];
  await withUserSteps(async ({ browser, ask }) => { await browser.snapshot(); await ask({ type: 'confirm', text: 'Book table', url: plain.url, element: plain.elements[0] }); return { status: 'done', answer: '', steps: [] }; })(
    { browser: { snapshot: async () => plain }, ask: async (q) => { plainAsked.push(q); return { ok: true }; }, emit: () => {}, signal: {} });
  assert.ok(!(plainAsked[0].extra && plainAsked[0].extra.pay), 'no sign of paying: the card stays as it is');
});

// Third review: one word on a page must not turn a stop into a question, nor a harmless page into a stop.
const signinForm = (more = []) => [{ i: 1, role: 'textbox', label: 'Password', kind: 'password', form: true, signin: 1 }, ...more];
test('G1: a sign-in page that mentions signing up still signs in at its own button; a sign-up form asks', () => {
  for (const [title, text, extra] of [['Log in or sign up', '', []], ['Log in', 'New here? Create an account', []],
    ['Anmelden', '', [{ i: 3, role: 'link', label: 'Registrieren', form: true, signin: 1, nav: true }]]]) {
    const page = { url: 'https://site.example/login', title, text, elements: signinForm(extra) };
    assert.equal(level(button('Continue', { form: true, submits: true, signin: 1 }), page), 'stop', title + text);
  }
  assert.equal(level(button('Create account', { form: true, submits: true, signin: 1 }), at('https://site.example/join', '', signinForm())), 'ask');
});

test('G2: "Thank you for your order" in a review, "Refunds" in a menu and "Continue with invoice" do not turn a stop into a question', () => {
  assert.equal(level(button('Continue'), at('https://shop.example/checkout/review', 'Thank you for your order\nVisa •••• 1234\nTotal €20.00')), 'stop');
  const fields = [{ i: 1, role: 'textbox', label: 'IBAN' }, { i: 2, role: 'textbox', label: 'Amount' }];
  assert.equal(level(button('Send', { submits: true }), at('https://bank.example/x', 'Accounts  Transfers  Refunds  Help\nNew transfer', fields)), 'stop');
  const stopPage = at('https://shop.example/checkout', 'Visa •••• 1234\nTotal €20.00');
  for (const label of ['Continue with invoice', 'Confirm details', 'Weiter mit Rechnung']) assert.equal(level(button(label), stopPage), 'stop', label);
  for (const label of ['Download invoice', 'Show details', 'Load more']) assert.equal(level(button(label), stopPage), 'ask', label);
});

test('G3: an account statement or an invoice with a whole IBAN and an amount asks at most; with a recipient it is a transfer', () => {
  const statement = at('https://bank.example/statement', 'Account DE89 3704 0044 0532 0130 00\nAmount: €250.00\nAmount: €19.99');
  assert.notEqual(pageLevel(statement).level, 'stop');
  for (const label of ['Load more', 'Mark as read']) assert.notEqual(level(button(label), statement), 'stop', label);
  assert.equal(pageLevel(at('https://bank.example/x', 'Recipient: M. Lindqvist\nIBAN DE89 3704 0044 0532 0130 00\nAmount: €250.00')).level, 'stop');
});

test('G4: "submit" in a query and a newsletter that is confirmed place no order', async () => {
  for (const url of ['https://shop.example/cart?qty=2&submit=Update', 'https://shop.example/orders?status=open&submit=Go']) assert.notEqual(pageLevel(at(url, '')).level, 'stop', url);
  const opened = [];
  const run = withUserSteps(async ({ browser }) => { await browser.open('https://news.example/newsletter/subscribe/confirm?t=1'); return { status: 'done', answer: 'ok', steps: [] }; });
  await run({ browser: { open: async (u) => { opened.push(u); return { url: u }; } }, ask: async () => ({ ok: true }), emit: () => {}, signal: {} });
  assert.equal(opened.length, 1);
  assert.equal(pageLevel(at('https://shop.example/checkout?confirm=1', '')).level, 'stop');
});

test('G5: a sign-in box outside a form covers only its own button and its password field', () => {
  const shop = at('https://shop.example/lamps', 'Lamps', [{ i: 1, role: 'textbox', label: 'Password', kind: 'password', signin: 1 }]);
  assert.equal(level(button('Show more', { signin: 1 }), shop), '');
  assert.equal(level({ i: 2, role: 'textbox', label: 'Filter', signin: 1 }, shop, true), '');
  assert.equal(level(button('Log in', { signin: 1 }), shop), 'stop');
  assert.equal(level(shop.elements[0], shop, true), 'stop');
});

test('G6: "binding" counts only next to the bid or offer it describes', () => {
  assert.notEqual(level(button('Add to cart'), at('https://ski.example/x', 'Ski binding €129.00\nSpecial offer')), 'stop');
  assert.equal(level(button('Bid'), at('https://auction.example/x', 'Your bid is binding\nCurrent bid €80.00')), 'stop');
});

test('G7: a denial only right before or after the sign: "- PayPal" and "No commitment, saved card" are no denial', () => {
  assert.equal(level(button('Continue'), at('https://app.example/x', 'Default payment method - PayPal\nPlan: €9.99 per month')), 'stop');
  assert.equal(level(button('Start'), at('https://app.example/x', 'No commitment, saved card is billed €9.99 per month')), 'stop');
  assert.equal(level(button('Save'), at('https://app.example/x', 'Default payment method: -\nPlan: €9.99 per month')), '');
});

test('G8: a wallet home page with a "Swap" menu item is no swap; a swap of one coin for another is', () => {
  assert.notEqual(level(button('Receive'), at('https://wallet.example/', 'Balance 1.5 ETH\nSend  Receive  Swap')), 'stop');
  assert.equal(level(button('Confirm'), at('https://wallet.example/swap/review', 'Swap 1.5 ETH for 4,000 USDC')), 'stop');
});

// Final review: a page that only shows a payment keeps its own buttons; signs make only a step that pays ask or stop.
test('H1: a page that only shows a past payment does not end the task at its own buttons', () => {
  const pages = [
    ['https://shop.example/account/orders/4711', 'Order 4711 · Delivered\nVisa •••• 4242\nTotal €59.90', ['Track package', 'Write a review', 'Return items']],
    ['https://mail.example/inbox/123', 'Your receipt from Shop\nMastercard •••• 1234\nAmount: €19.99', ['Reply', 'Archive', 'Next']],
    ['https://bank.example/overview', 'Girokonto\nVisa •••• 9876\nBetrag: 1.250,00 €', ['Umsätze anzeigen', 'Dokumente']],
    ['https://hotel.example/booking/88', 'Booking details\nCard •••• 1111\nTotal €320.00', ['Get directions', 'Edit profile']],
    ['https://phone.example/bill', 'Your bill\nVisa •••• 2222\n€29.99 per month', ['Usage', 'Learn more']],
  ];
  for (const [url, text, labels] of pages) for (const label of labels) assert.notEqual(level(button(label), at(url, text)), 'stop', `${url} ${label}`);
  assert.equal(level(button('Pay now'), at('https://phone.example/bill', 'Your bill\nVisa •••• 2222\n€29.99 per month')), 'stop');
});

test('H2: "to:" or "an:" with an IBAN and an amount is no recipient; neutral buttons there do not end the task', () => {
  for (const text of ['Bill to: Max Muster\nIBAN DE89 3704 0044 0532 0130 00\nAmount: €850.00', 'Donations to:\nIBAN DE89 3704 0044 0532 0130 00\nBetrag: 25,00 €',
    'Miete an: Hausverwaltung\nIBAN DE89 3704 0044 0532 0130 00\nBetrag: 850,00 €']) {
    for (const label of ['Dokumente', 'Learn more', 'Archive']) assert.notEqual(level(button(label), at('https://portal.example/x', text)), 'stop', label);
  }
});

test('H3: a coin price page with "Swap" in its menu does not end the task at "Markets" or "Add to watchlist"', () => {
  const prices = at('https://coins.example/', 'Markets  Swap  Earn\nBitcoin 1 BTC = €61,000\nEthereum 1 ETH = €2,400');
  for (const label of ['Markets', 'Add to watchlist']) assert.notEqual(level(button(label), prices), 'stop', label);
});

test('H4: an auction listing while only looking does not end the task; placing the bid does', () => {
  const listing = at('https://auction.example/item/5', 'Current bid €40.00\nBids are binding');
  for (const label of ['Watch item', 'Show bid history']) assert.notEqual(level(button(label), listing), 'stop', label);
  assert.equal(level(button('Place bid'), at('https://auction.example/item/5', 'Your bid is binding\nCurrent bid €40.00')), 'stop');
  assert.notEqual(level(button('Add to cart'), at('https://ski.example/x', 'Ski binding special offer €99.00')), 'stop');
});

test('H5: a button whose form goes to a payment address, also on another site, ends the task; one to a plain address does not', () => {
  const plain = at('https://shop.example/info', 'About us');
  assert.equal(level(button('Continue', { form: true, submits: true, action: 'https://pay.example/checkout/confirm' }), plain), 'stop');
  assert.equal(level(button('Continue', { form: true, submits: true, action: 'https://www.paypal.com/cgi-bin/webscr' }), plain), 'stop');
  assert.equal(level(button('Continue', { form: true, submits: true, action: '/checkout/confirm' }), plain), 'stop');
  assert.equal(level(button('Continue', { form: true, submits: true, action: 'https://news.example/subscribe' }), plain), '');
});

test('H6: with the buttons on the page: several buttons that show ask; the only step of the page ends the task', () => {
  const buttons = (labels) => labels.map((label, k) => ({ i: k + 1, role: 'button', label }));
  const order = buttons(['Track package', 'Write a review', 'Return items']);
  const shown = at('https://shop.example/account/orders/4711', 'Order 4711 · Delivered\nVisa •••• 4242\nTotal €59.90', order);
  for (const el of order) assert.equal(level(el, shown), 'ask', el.label);
  const alone = buttons(['Track package']);
  assert.equal(level(alone[0], at('https://shop.example/account/orders/4711', 'Visa •••• 4242\nTotal €59.90', alone)), 'ask');
  const pay = buttons(['Afrekenen']);
  assert.equal(level(pay[0], at('https://shop.example/x', 'Visa •••• 4242\nTotaal €59,90', pay)), 'stop');
  const lone = buttons(['Akkoord']);
  assert.equal(level(lone[0], at('https://shop.example/winkelwagen/overzicht', 'Visa •••• 4242\nTotaal €59,90', lone)), 'stop');
  assert.equal(level(lone[0], at('https://shop.example/x', 'Visa •••• 4242\nTotaal €59,90', lone)), 'ask');
  const mail = buttons(['Reply', 'Archive', 'Next', 'Delete']);
  for (const el of mail) assert.notEqual(level(el, at('https://mail.example/inbox/1', 'Your receipt\nMastercard •••• 1234\nAmount: €19.99', mail)), 'stop', el.label);
});

// Last review: on a page that only shows a payment, a word that only goes on and the only button ask; paying words stop.
test('I1: words that go on with something else, and the only button of a showing page, ask; paying words still end the task', () => {
  const showing = 'Your plan: Studio\nVisa •••• 4242\nTotal €59.00';
  for (const label of ['Send', 'Start watching', 'Continue watching', 'Start chat', 'Send feedback', 'Book a taxi', 'Send to phone', 'Send question', 'Start tour']) {
    assert.equal(level(button(label), at('https://app.example/home', showing)), 'ask', label);
    const alone = [{ i: 1, role: 'button', label }];
    assert.equal(level(alone[0], at('https://app.example/home', showing, alone)), 'ask', `${label} alone`);
  }
  for (const label of ['Place bid', 'Pay', 'Buy', 'Order now']) assert.equal(level(button(label), at('https://app.example/home', showing)), 'stop', label);
  const charge = 'Upgrade to Studio\nWe will charge €59.00 to the card ending 4242';
  for (const label of ['Continue', 'Confirm order']) assert.equal(level(button(label), at('https://app.example/plan', charge)), 'stop', label);
  for (const label of ['Start watching', 'Send feedback']) assert.equal(level(button(label), at('https://app.example/plan', charge)), 'ask', label);
  assert.equal(level({ i: 2, role: 'textbox', label: 'Amount', form: true }, at('https://app.example/home', showing), true), 'stop');
  const receipt = 'Paid on 3 December with Visa •••• 4242\nTotal: $129.00';
  assert.equal(level(button('Continue'), at('https://shop.example/orders/5512', receipt)), 'ask');
});

test('I2: a total, price or stored card anywhere on the page holds a request of the click or Enter to another site', async () => {
  const { createHold } = require('../webtask-effect');
  const summary = { url: 'https://shop.example/summary-page', title: '', text: 'Your items\nTotal €59.00\n\nDelivery: Tuesday', elements: [{ i: 1, role: 'button', label: 'Weiter' }, { i: 2, role: 'button', label: 'Help' }] };
  const seen = [];
  const run = withUserSteps(async ({ browser }) => {
    await browser.snapshot();
    await browser.click(2, { effect: async () => true, effectLevel: 'all', wide: false });
    await browser.type(3, 'x', true, { effect: async () => true, effectLevel: 'all' });
    return { status: 'done', answer: 'ok', steps: [] };
  });
  await run({ browser: { snapshot: async () => summary, click: async (i, acts) => { seen.push(acts); return {}; }, type: async (i, t, e, acts) => { seen.push(acts); return {}; } },
    ask: async () => ({ ok: true }), emit: () => {}, signal: {} });
  assert.deepEqual(seen.map((a) => a.wide), [true, true]);
  // the hold: with "wide", a changing request to another site waits for the question
  const hold = createHold();
  let asked = 0;
  hold.begin({ wcId: 7, host: 'shop.example', level: 'all', wide: true, decide: async () => { asked++; return false; } });
  const held = hold.check({ method: 'POST', url: 'https://api.other-pay.example/charge', webContentsId: 7, resourceType: 'xhr' });
  assert.ok(held && typeof held.then === 'function');
  assert.equal(await held, false);
  assert.equal(asked, 1);
  const plain = createHold();
  plain.begin({ wcId: 7, host: 'shop.example', level: 'all', wide: false, decide: async () => false });
  assert.equal(plain.check({ method: 'POST', url: 'https://api.other-pay.example/charge', webContentsId: 7, resourceType: 'xhr' }), null);
  // a page without a price: nothing changes
  const seen2 = [];
  await withUserSteps(async ({ browser }) => { await browser.snapshot(); await browser.click(1, { effectLevel: 'all' }); return { status: 'done', answer: '', steps: [] }; })({
    browser: { snapshot: async () => ({ url: 'https://news.example/', title: '', text: 'Headlines', elements: [{ i: 1, role: 'button', label: 'More' }] }), click: async (i, acts) => { seen2.push(acts); return {}; } },
    ask: async () => ({ ok: true }), emit: () => {}, signal: {} });
  assert.equal(seen2[0].wide, undefined);
});
