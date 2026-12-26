// Web tasks (docs/web-tasks.md): the script that runs inside the page of StarkLLM's browser window. It turns the page
// into what the AI model can read: the elements a person can use, numbered, and the visible text. It also finds an
// element again by its number for a click or for typing. It only reads the page; clicks and keys come
// from outside as real input events (webtask.js), like a person's. It runs in a world of its own there: the page sees
// neither this script nor which elements it numbered, and cannot replace them.
//
// The same source runs in the Electron window and in the Playwright test harness (tools/webtask-try.js), so both see
// the page alike. Plain browser JavaScript, no Node, no network.

function pageScript() {
  if (window.__starkllm) return;
  let numbered = new Map(); // number -> element, of the newest look at the page
  let sectionHeads = []; // the headings of the newest look at the page, in order: section n is sectionHeads[n - 1]
  const MAX_SECTIONS = 24;
  const typed = new WeakMap(); // field -> what StarkLLM typed into it
  const byUser = new WeakSet(); // fields somebody else typed into
  let typing = null; // the field StarkLLM types into now
  const deepTarget = (e) => (typeof e.composedPath === 'function' && e.composedPath()[0]) || e.target;
  if (typeof window.addEventListener === 'function') {
    window.addEventListener('input', (e) => { const el = deepTarget(e); if (e.isTrusted && el && el !== typing) byUser.add(el); }, true);
  }
  const get = (i) => {
    const el = numbered.get(Number(i));
    return el && el.isConnected !== false ? el : null;
  };
  const MAX_ELEMENTS = 160;
  const MAX_TEXT = 3500;
  const clean = (s, n = 120) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, n);

  const visible = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    const st = window.getComputedStyle(el);
    if (st.visibility === 'hidden' || st.display === 'none' || Number(st.opacity) === 0) return false;
    return true;
  };

  const roleOf = (el) => {
    const role = el.getAttribute('role');
    if (role) return role;
    const tag = el.tagName.toLowerCase();
    if (tag === 'a') return 'link';
    if (tag === 'button' || tag === 'summary') return 'button';
    if (tag === 'select') return 'select';
    if (tag === 'textarea') return 'textbox';
    if (tag === 'input') {
      const t = (el.getAttribute('type') || 'text').toLowerCase();
      if (['button', 'submit', 'reset', 'image'].includes(t)) return 'button';
      if (t === 'checkbox' || t === 'radio') return t;
      return 'textbox';
    }
    if (el.isContentEditable) return 'textbox';
    return 'button';
  };

  const cardNames = new WeakMap(); // a card that opens by a click (cardsOf) -> its heading
  const labelOf = (el) => {
    if (cardNames.has(el)) return cardNames.get(el);
    const byAria = el.getAttribute('aria-label');
    if (byAria) return clean(byAria);
    const ids = (el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean);
    if (ids.length) {
      const t = ids.map((id) => (document.getElementById(id) || {}).innerText || '').join(' ');
      if (clean(t)) return clean(t);
    }
    if (el.id) {
      const lab = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lab && clean(lab.innerText)) return clean(lab.innerText);
    }
    const wrap = el.closest('label');
    if (wrap && clean(wrap.innerText)) return clean(wrap.innerText);
    const tag = el.tagName.toLowerCase();
    if (tag === 'input' || tag === 'textarea') {
      const t = (el.getAttribute('type') || '').toLowerCase();
      if (['button', 'submit', 'reset'].includes(t) && el.value) return clean(el.value);
      return clean((t === 'image' && el.getAttribute('alt')) || el.getAttribute('placeholder') || el.getAttribute('title') || el.getAttribute('name') || '');
    }
    // what somebody wrote into it is not its name
    if (el.isContentEditable) return clean(el.getAttribute('aria-placeholder') || el.getAttribute('data-placeholder') || el.getAttribute('title') || '');
    const text = clean(el.innerText);
    // a day of a calendar that shows only its number: the whole date stands in its part's name (Google Flights: "10" on
    // the page, "Sunday, January 10, 2027" for a screen reader; MSI 18 Dec 2026, W17)
    if (/^\d{1,2}(?!\d)/.test(text) && el.closest('[role=gridcell]')) {
      const part = el.querySelector('[aria-label]');
      const date = part && clean(part.getAttribute('aria-label'));
      if (date && /\p{L}|\d{4}/u.test(date) && date.includes(text.match(/^\d+/)[0])) return clean(date + text.replace(/^\d+/, ''));
    }
    if (text) return text;
    const img = el.querySelector && el.querySelector('img[alt]');
    if (img) return clean(img.getAttribute('alt'));
    return clean(el.getAttribute('title') || el.getAttribute('name') || '');
  };

  // Every other name an element has: what is written on it, its value, its title, the description of its picture. What it
  // is called and what a person reads on it can be two things.
  const namesOf = (el, label) => {
    const tag = el.tagName.toLowerCase();
    if (el.isContentEditable || tag === 'textarea' || tag === 'select') return [];
    if (tag === 'input' && !['button', 'submit', 'reset', 'image'].includes((el.getAttribute('type') || '').toLowerCase())) return [];
    const img = el.querySelector && el.querySelector('img[alt]');
    const button = ['button', 'menuitem'].includes(roleOf(el)) && !(el.querySelector && el.querySelector(SELECTOR));
    const all = [el.getAttribute('aria-label'), el.innerText, tag === 'input' ? el.value : '', el.getAttribute('title'), el.getAttribute('alt'), img && img.getAttribute('alt')]
      .map((x) => clean(x, button ? 300 : 120)).filter(Boolean);
    return [...new Set(all)].filter((x) => x !== label && !label.toLowerCase().includes(x.toLowerCase())).slice(0, 4);
  };

  // What the safety rules of webtask-core.js need to know about a field: a password, a card number, a one-time code.
  const kindOf = (el) => {
    const tag = el.tagName.toLowerCase();
    const type = (el.getAttribute('type') || '').toLowerCase();
    const ac = (el.getAttribute('autocomplete') || '').toLowerCase();
    if (type === 'password' || /current-password|new-password/.test(ac)) return 'password';
    if (/^cc-|cc-number|cc-csc|cc-exp/.test(ac)) return 'payment';
    if (ac === 'one-time-code') return 'code';
    if (tag === 'input' && type === 'file') return 'file';
    if (tag !== 'input' || ['button', 'submit', 'reset', 'image', 'checkbox', 'radio', 'hidden', 'search'].includes(type)) return '';
    return ownKind(el) || (besidePayment(el) ? 'payment' : '') || (looksLikeCode(el) ? 'code' : '');
  };
  // A field for data about a person (an e-mail address, a name, a phone number, an address, a date of birth), by the
  // signs that do not depend on the language. webtask-core.js types there only what the user gave.
  const PERSONAL_AC = /(^| )(name|given-name|family-name|additional-name|nickname|email|tel|tel-[a-z-]+|street-address|address-line[123]|address-level[1-4]|postal-code|bday|bday-[a-z]+)( |$)/;
  const PERSONAL_NAME = /(^|[^a-z])(e-?mail|mail|phone|telephone|telefon|tel|mobile|mobil|handy|fname|lname|first-?name|last-?name|full-?name|sur-?name|given-?name|family-?name|vorname|nachname|prenom|nom|nombre|apellidos?|cognome|soyad|street|strasse|address|adresse|anschrift|direccion|indirizzo|adres|zip|plz|post-?code|postal-?code|postal|birth-?(day|date)?|dob|bday|geburts[a-z]*)([^a-z]|$)/;
  const personalOf = (el) => {
    if (el.tagName.toLowerCase() !== 'input' && el.tagName.toLowerCase() !== 'textarea') return false;
    const type = (el.getAttribute('type') || '').toLowerCase();
    if (['button', 'submit', 'reset', 'image', 'checkbox', 'radio', 'hidden', 'search', 'file', 'password'].includes(type)) return false;
    if (type === 'email' || type === 'tel') return true;
    if (PERSONAL_AC.test((el.getAttribute('autocomplete') || '').toLowerCase())) return true;
    const names = ['name', 'id'].map((a) => el.getAttribute(a) || '').join(' ').replace(/([a-z])([A-Z])/g, '$1-$2').toLowerCase().replace(/[_. ]+/g, '-');
    return PERSONAL_NAME.test(names);
  };
  const isDigits = (el) => ['numeric', 'decimal', 'tel'].includes((el.getAttribute('inputmode') || '').toLowerCase()) || ['tel', 'number'].includes((el.getAttribute('type') || '').toLowerCase()) || /\\d|0-9/.test(el.getAttribute('pattern') || '');
  // a code, by its shape: several boxes for one character each; or a short field for digits that stands alone or beside a
  // password (a postal code says so)
  const looksLikeCode = (el) => {
    const area = el.form || (el.closest && el.closest('fieldset,section,[role=dialog]'));
    if (!area) return false;
    const inputs = [...area.querySelectorAll('input')].filter((x) => !['hidden', 'button', 'submit', 'reset', 'image', 'checkbox', 'radio'].includes((x.getAttribute('type') || 'text').toLowerCase()));
    if (el.maxLength === 1) return inputs.filter((x) => x.maxLength === 1).length >= 4;
    if (!isDigits(el) || !(el.maxLength >= 4 && el.maxLength <= 8)) return false;
    const says = `${el.getAttribute('name') || ''} ${el.id || ''} ${el.getAttribute('autocomplete') || ''}`.toLowerCase();
    if (/zip|post|plz|year|month|day|date|birth|amount|qty|quant|seats|guests|price/.test(says)) return false;
    return inputs.length === 1 || inputs.some((x) => (x.getAttribute('type') || '').toLowerCase() === 'password');
  };

  // The signs of such a field that do not depend on the language: its technical name, and what it shows as an example.
  const NAMES = [
    ['payment', /(^|[^a-z])(cc|card|credit-?card|debit-?card|pan)[-_ .]?(no|nr|num|number|nummer|exp|expiry|expiration|date|month|year|mm|yy|name|holder|owner|csc|cvc|cvv|code)([^a-z]|$)|(card|cc)(number|num|no|expiry|exp|cvc|cvv|csc|name|holder)|cvc|cvv|cvn|(^|[^a-z])csc([^a-z]|$)|iban|(^|[^a-z])bic([^a-z]|$)|(^|[^a-z])swift([^a-z]|$)|sort-?code|routing-?n|account-?(no|num)|kontonummer|kartennummer|numero-?tarjeta|numcarte|(^|[^a-z])(sheba|shaba)([^a-z]|$)/],
    ['password', /passwo?r?d|passwd|(^|[^a-z])pwd([^a-z]|$)|kennwort/],
    ['code', /(^|[^a-z])(otp|totp|mfa|2fa|tan|pin)([^a-z]|$)|one-?time|verification-?code|sms-?code|auth-?code/],
  ];
  const DIGIT = '[\\d\\u0660-\\u0669\\u06f0-\\u06f9xX•*_#·–-]';
  const CARD_LIKE = new RegExp(`^${DIGIT}{4}[ -]?${DIGIT}{4}[ -]?${DIGIT}{4}[ -]?${DIGIT}{1,7}$`);
  const IBAN_LIKE = /^[A-Z]{2}[ ]?[\dXx•_]{2}([ ]?[A-Z\dXx•_]{4}){2,}/;
  const EXPIRY_LIKE = /^(MM|M M|ММ|\d\d|[\u0660-\u0669]{2}|[\u06f0-\u06f9]{2}|月|\u0645\u0627\u0647)\s?\/\s?(YY|YYYY|JJ|JJJJ|AA|AAAA|GG|\u0421\u0421|\d\d|[\u0660-\u0669]{2}|[\u06f0-\u06f9]{2}|年|\u0633\u0627\u0644)$/i;
  const ownKind = (el) => {
    const names = ['name', 'id', 'data-testid', 'data-stripe', 'data-cy', 'data-elements-stable-field-name'].map((a) => el.getAttribute(a) || '').join(' ').replace(/([a-z])([A-Z])/g, '$1-$2').toLowerCase().replace(/[_. ]+/g, '-');
    for (const [kind, re] of NAMES) if (re.test(names)) return kind;
    const shown = clean(el.getAttribute('placeholder'), 60);
    if (CARD_LIKE.test(shown) || IBAN_LIKE.test(shown) || EXPIRY_LIKE.test(shown) || /^(cvc|cvv|csc|cvv2|iban)$/i.test(shown)) return 'payment';
    return '';
  };
  const isCardField = (x) => x.tagName === 'INPUT' && x.getAttribute('type') !== 'hidden'
    && ((x.getAttribute('autocomplete') || '').toLowerCase().startsWith('cc-') || ownKind(x) === 'payment');
  // a short field for digits in the form of a card
  const besidePayment = (el) => {
    const short = el.maxLength > 0 && el.maxLength <= 7;
    if (!short || !isDigits(el)) return false;
    const area = el.form || el.closest('fieldset,section,[role=dialog]');
    return Boolean(area && [...area.querySelectorAll('input')].some((x) => x !== el && isCardField(x)));
  };
  // the field of a payment provider in a frame of its own: what is in it cannot be seen from here
  const PAY_FRAME = /(stripe|adyen|paypal|braintree|klarna|checkout|worldpay|square|mollie|payu|iyzipay|datatrans|payone|unzer|razorpay|alipay|zarinpal|shaparak|mercadopago|redsys)[a-z0-9-]*\./i;
  const payFrame = (f) => {
    let host = '';
    try { host = new URL(f.src, location.href).hostname; } catch { /* no address */ }
    return (host && host !== location.hostname && PAY_FRAME.test(host)) || /card|payment|cvc|iban/i.test(`${f.getAttribute('name') || ''} ${f.id}`);
  };
  // the card fields that can be seen, and frames of payment providers
  let payNow = null; // as long as one look at the page takes
  const payFields = () => payNow || [...document.querySelectorAll('input,iframe')].filter((x) => (x.tagName === 'IFRAME' ? payFrame(x) : isCardField(x)) && visible(x));
  // a button that can pay: of the form with such a field, or after such a field on a page where no form holds the two together
  const canPay = (el) => {
    const role = roleOf(el);
    if (!['button', 'link'].includes(role) || isToggle(el)) return false;
    const fields = payFields();
    if (!fields.length) return false;
    const form = el.form || el.closest('form');
    if (form && fields.some((x) => form.contains(x))) return role === 'button' && el.type !== 'reset' && !el.hasAttribute('aria-expanded');
    if (role === 'link') return !el.getAttribute('href') || /^(#|javascript:)/i.test(el.getAttribute('href'));
    if (form || el.closest('header,nav,footer,[role=navigation],[role=banner]') || el.hasAttribute('aria-expanded')) return false;
    return fields.some((x) => x.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING);
  };
  // a switch, a tab, one of several choices: shows what is chosen and sends nothing
  const isToggle = (el) => ['switch', 'tab', 'radio', 'checkbox', 'option', 'menuitemradio', 'menuitemcheckbox'].includes(roleOf(el))
    || ((el.hasAttribute('aria-pressed') || el.hasAttribute('aria-checked') || el.hasAttribute('aria-selected')) && !(el.form && el.type === 'submit'));
  const PRICE = new RegExp('(?:[\\p{Sc}]|(?<![\\p{L}])(?:EUR|USD|GBP|CHF|TRY|TL|JPY|CNY|RMB|IRR|SAR|AED|EGP|PLN|CZK|RUB|INR|KRW|SEK|NOK|DKK|BRL|Rs|kr|zł|Kč|Ft|lei|лв|руб)(?![\\p{L}])\\.?)\\s?[\\p{Nd}][\\p{Nd}.,\\u066b\\u066c ]*|[\\p{Nd}][\\p{Nd}.,\\u066b\\u066c ]*\\s?(?:[\\p{Sc}]|(?<![\\p{L}])(?:EUR|USD|GBP|CHF|TRY|TL|JPY|CNY|PLN|CZK|RUB|SEK|NOK|DKK|BRL|kr|zł|Kč|Ft|lei|лв|руб)(?![\\p{L}])|元|円|\\u062a\\u0648\\u0645\\u0627\\u0646|\\u0631\\u06cc\\u0627\\u0644|\\u0631\\u064a\\u0627\\u0644|\\u062f\\u0631\\u0647\\u0645|\\u062c\\u0646\\u064a\\u0647|\\u064a\\u0648\\u0631\\u0648|\\u06cc\\u0648\\u0631\\u0648)', 'u');
  // a price in the small area around a button
  const nearPrice = (el) => {
    let p = el.parentElement;
    for (let k = 0; p && k < 4; k++, p = p.parentElement) {
      const t = String(p.innerText || '');
      if (t.length > 400) return false;
      if (PRICE.test(t)) return true;
    }
    return false;
  };
  // the languages whose words webtask-words.js and webtask-core.js know
  const KNOWN = ['en', 'de', 'es', 'fr', 'it', 'tr', 'ar', 'fa', 'zh', 'ja'];
  const isForeign = (el, label) => {
    const at = el.closest('[lang]');
    const lang = ((at && at.getAttribute('lang')) || '').toLowerCase().split(/[-_]/)[0];
    return !KNOWN.includes(lang) || /[^\p{Script=Latin}\p{Script=Arabic}\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Common}\p{Script=Inherited}]/u.test(label.replace(/[^\p{L}]/gu, ''));
  };

  // A search is judged by the field's type and its form, never by a label: an area marked as a search, a search field,
  // or a GET form with nothing but search fields (type, or a usual name such as "q").
  const SEARCH_NAME = /^(q|s|k|p|wd|query|search|search[-_]?(query|term|text|words?|field)|searchterm|keywords?|field-keywords|suche|suchbegriff)$/i;
  const inSearchArea = (el) => Boolean(el.closest('[role=search],search'));
  const isGet = (form) => (form.getAttribute('method') || 'get').toLowerCase() === 'get';
  const isSearchField = (el) => {
    const tag = el.tagName.toLowerCase();
    if (el.isContentEditable || (tag !== 'input' && tag !== 'textarea') || kindOf(el)) return false;
    const type = tag === 'input' ? (el.getAttribute('type') || 'text').toLowerCase() : 'textarea';
    if (type === 'search') return true;
    if (type !== 'text' && type !== 'textarea') return false;
    if (el.getAttribute('role') === 'searchbox' || inSearchArea(el)) return true;
    return Boolean(el.form && onlySearch(el.form));
  };
  function onlySearch(form) {
    const fields = [...form.elements].filter((x) => x.isContentEditable || x.tagName === 'TEXTAREA'
      || (x.tagName === 'INPUT' && !['hidden', 'button', 'submit', 'reset', 'image', 'checkbox', 'radio'].includes((x.getAttribute('type') || 'text').toLowerCase())));
    return isGet(form) && fields.length > 0 && fields.every((x) => !kindOf(x) && !['email', 'tel'].includes(x.getAttribute('type'))
      && (x.getAttribute('type') === 'search' || inSearchArea(x) || SEARCH_NAME.test(x.getAttribute('name') || '')));
  }
  // A field that suggests entries (an airport, a place), one of several such fields or beside a date field: Enter chooses no
  // suggestion there, it sends the page off with the old value (MSI beta.3, W17). Not a search box, which Enter sends: by
  // its type, its role or its name ("q"), or the only field of its kind in its form, search area or page.
  const isSearchBox = (el) => el.getAttribute('type') === 'search' || el.getAttribute('role') === 'searchbox' || SEARCH_NAME.test(el.getAttribute('name') || '');
  const suggests = (el) => (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') && (el.getAttribute('role') === 'combobox' || /^(list|both)$/.test(el.getAttribute('aria-autocomplete') || '')
    || el.getAttribute('aria-haspopup') === 'listbox' || ['aria-controls', 'aria-owns'].some((a) => { const list = document.getElementById(el.getAttribute(a) || ''); return Boolean(list && list.getAttribute('role') === 'listbox'); }));
  const picks = (el) => suggests(el) && !isSearchBox(el) && [...(el.form || el.closest('form,[role=search],search') || document.body).querySelectorAll('input,textarea')]
    .some((x) => x !== el && !x.disabled && visible(x) && labelOf(x) !== labelOf(el) && (DATE_KINDS.includes(x.getAttribute('type')) || (suggests(x) && !isSearchBox(x))));
  // a cookie banner: a dialog, something fixed over the page or named like one, that speaks of cookies
  const COOKIE = /cookie|çerez|クッキー|\u0643\u0648\u0643\u064a\u0632|\u062a\u0639\u0631\u064a\u0641 \u0627\u0644\u0627\u0631\u062a\u0628\u0627\u0637|\u06a9\u0648\u06a9\u06cc/i;
  const inConsent = (el) => {
    for (let p = el.parentElement; p && p !== document.body && p !== document.documentElement; p = p.parentElement) {
      const named = /cookie|consent|gdpr|onetrust|didomi|usercentrics/i.test(`${p.id} ${p.getAttribute('class') || ''}`);
      const over = /^(alert)?dialog$/.test(p.getAttribute('role') || '') || p.tagName === 'DIALOG' || ['fixed', 'sticky'].includes(window.getComputedStyle(p).position);
      if ((named || over) && COOKIE.test(String(p.innerText || '').slice(0, 6000))) return true;
    }
    return false;
  };
  // OneTrust, Cookiebot, Didomi, CookieYes, Complianz, TrustArc, Osano, Iubenda, CookieScript, Cookie Consent, Usercentrics,
  // consentmanager, Klaro, Borlabs: the id, class or test id of their buttons
  const TOOL_DECLINE = /onetrust-reject-all-handler|ot-pc-refuse-all-handler|CybotCookiebotDialogBodyButtonDecline|CybotCookiebotDialogBodyLevelButtonLevelOptinDeclineAll|didomi-notice-disagree-button|didomi-continue-without-agreeing|cky-btn-reject|cmplz-deny|truste-consent-required|osano-cm-den(y|ied)|iubenda-cs-reject-btn|cookiescript_reject|cc-deny|uc-deny-all-button|cmpboxbtnno|cm-btn-decline|cn-decline|brlbs-btn-accept-only-essential|cookie-?(reject|decline|deny|refuse)/i;
  const TOOL_ACCEPT = /onetrust-accept-btn-handler|accept-recommended-btn-handler|CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll|CybotCookiebotDialogBodyButtonAccept|didomi-notice-agree-button|cky-btn-accept|cmplz-accept|truste-consent-button|osano-cm-accept|iubenda-cs-accept-btn|cookiescript_accept|cc-allow|uc-accept-all-button|cmpboxbtnyes|cm-btn-accept|cn-accept|brlbs-btn-accept-all|cookie-?accept/i;
  const toolButton = (el) => {
    const names = `${el.id || ''} ${el.getAttribute('class') || ''} ${el.getAttribute('data-testid') || ''}`;
    return TOOL_DECLINE.test(names) ? 'decline' : TOOL_ACCEPT.test(names) ? 'accept' : '';
  };
  // what the rules need to know about the form of an element: inside one, sends it, part of a search, says nothing
  const formOf = (el) => {
    const form = el.form || el.closest('form');
    const tag = el.tagName.toLowerCase();
    const field = tag === 'input' || tag === 'textarea' || el.isContentEditable;
    const sends = Boolean(el.form) && ((tag === 'button' && el.type === 'submit') || (tag === 'input' && (el.type === 'submit' || el.type === 'image')));
    const out = {};
    if (form) out.form = true; const pw = [...(form ? form.elements : document.querySelectorAll('input[type=password]'))].filter((x) => x.type === 'password').length; if (pw) out.signin = pw;
    if (sends) out.submits = true;
    // a button may have its own method; Enter in a field uses the method of the form or of one of its buttons
    const isPost = (x, name) => (x.getAttribute(name) || '').toLowerCase() === 'post';
    if (form && (sends && el.hasAttribute('formmethod') ? isPost(el, 'formmethod')
      : isPost(form, 'method') || (!sends && [...form.elements].some((x) => isPost(x, 'formmethod'))))) out.post = true;
    if (el.closest('dialog,[role=dialog],[role=alertdialog],[aria-modal=true]')) out.dialog = true;
    if (field && !sends ? isSearchField(el) : inSearchArea(el) || Boolean(form && onlySearch(form))) out.search = true;
    // a link that opens another page and nothing else that can be seen (a script of the page cannot be seen)
    const href = tag === 'a' ? el.getAttribute('href') : null;
    const scripted = ['onclick', 'data-method', 'data-turbo-method', 'data-remote', 'data-confirm', 'download'].some((x) => el.hasAttribute(x));
    if (href && /^https?:/i.test(el.href)) out.href = String(el.href).slice(0, 2000);
    if (sends && !out.post) out.action = String(el.getAttribute('formaction') || (el.form && el.form.getAttribute('action')) || '').slice(0, 500);
    if (href && roleOf(el) === 'link' && /^https?:/i.test(el.href) && el.href.split('#')[0] !== location.href.split('#')[0] && !scripted) out.nav = true;
    // only shows something: a tab, a summary, a button that says it opens or closes a part of the page
    if (!sends && tag !== 'a' && (roleOf(el) === 'tab' || tag === 'summary' || el.hasAttribute('aria-expanded'))) out.expands = true;
    if (inConsent(el)) out.consent = true;
    // a button of a usual consent tool, by the tool's own name for it (its label can be an icon or the site's own words)
    if (out.consent) { const c = toolButton(el); if (c) out.cookies = c; }
    if (isToggle(el)) out.toggle = true;
    if (canPay(el)) out.pays = true;
    const says = labelOf(el);
    if (PRICE.test(says)) out.price = true;
    if (!field && roleOf(el) === 'button' && nearPrice(el)) out.nearPrice = true;
    if (isForeign(el, says)) out.foreign = true;
    // the only "name" is the technical name attribute: nobody can read it on the page
    if (roleOf(el) === 'button' && labelOf(el) && labelOf(el) === clean(el.getAttribute('name')) && !clean(el.innerText) && !clean(el.value)
        && !el.getAttribute('aria-label') && !el.getAttribute('aria-labelledby') && !el.getAttribute('title')) out.unnamed = true;
    return out;
  };

  const SELECTOR = [
    'a[href]', 'button', 'input:not([type=hidden])', 'textarea', 'select', 'summary',
    '[role=button]', '[role=link]', '[role=tab]', '[role=menuitem]', '[role=checkbox]', '[role=radio]', '[role=option]',
    '[role=combobox]', '[role=textbox]', '[role=switch]', '[role=searchbox]', '[role=spinbutton]', '[role=slider]', '[contenteditable=true]', '[onclick]',
  ].join(',');

  // what is in a field, as far as the model may know it: what StarkLLM typed itself, or what the page put there. What the
  // user typed, and everything in a field for a secret, is only "filled". strict: the user worked in this window
  const valueOf = (el, kind, { strict = false, mine = [] } = {}) => {
    const v = el.value;
    if (!v || typeof v !== 'string') return {};
    if (kind) return { filled: true };
    if (typed.get(el) === v || mine.includes(v)) return { value: clean(v, 60) };
    const form = el.form;
    const signIn = Boolean(form && [...form.querySelectorAll('input')].some((x) => (x.getAttribute('type') || '').toLowerCase() === 'password'));
    return strict || signIn || byUser.has(el) ? { filled: true } : { value: clean(v, 60) };
  };

  // The day a slot belongs to (MSI test, third round: "10:00 frei" in the column of Wednesday 23.12. was booked for a
  // Tuesday): the header of its table column, else the nearest heading, legend or dated name above it (five levels)
  function dayContext(el) {
    const cell = el.closest('td,th');
    const table = cell && cell.closest('table');
    if (table) {
      const head = (table.tHead && table.tHead.rows[0]) || table.rows[0];
      const top = head && head.cells[cell.cellIndex];
      if (top && top !== cell) return clean(top.innerText, 60);
    }
    for (let p = el.parentElement, k = 0; p && k < 5; p = p.parentElement, k++) {
      const named = p.getAttribute('aria-label') || '';
      if (/\d/.test(named)) return clean(named, 60);
      // a day column without a heading ("<div>Di 22.12.</div><button>08:30 frei</button>", MSI round 6): a date
      // attribute, else the nearest short text before the slot in the same box that writes a date
      const at = p.getAttribute('data-date') || p.getAttribute('data-day');
      if (at) return clean(at, 60);
      let dated = '';
      for (const c of p.children || []) {
        if (c.contains(el)) break;
        const text = (c.innerText || '').trim();
        if (text.length <= 40 && /\d{1,2}\.\d{1,2}\.|\d{4}-\d{2}-\d{2}|\d{1,2}\/\d{1,2}|\d{1,2}\u6708\d{1,2}|\p{L}{2,}\.?,?\s+\d{1,2}\.\d{1,2}(?![\d:])|\d{1,2}\.?\s+(?:jan|feb|mär|mar|apr|mai|may|jun|jul|aug|sep|okt|oct|nov|dez|dec)/iu.test(text)) dated = text;
      }
      if (dated) return clean(dated, 60);
      const h = p.querySelector(':scope > h1, :scope > h2, :scope > h3, :scope > h4, :scope > h5, :scope > h6, :scope > [role=heading], :scope > legend, :scope > caption');
      if (h && !h.contains(el)) return clean(h.innerText, 60);
    }
    return '';
  }

  // one element as the rules and the model see it
  function describe(el, i, opts) {
    const role = roleOf(el);
    const label = labelOf(el);
    const item = { i, role, label, ...formOf(el) };
    const also = namesOf(el, label);
    if (also.length) item.also = also;
    const kind = kindOf(el);
    if (kind) item.kind = kind;
    if (!kind && personalOf(el)) item.personal = true;
    if (picks(el)) item.picks = true;
    if (role === 'textbox' || role === 'searchbox' || role === 'combobox') Object.assign(item, valueOf(el, kind, opts || {}));
    // a picker field without text (bahn.de "Stunden", MSI round 12): its number, so a step that changed it shows
    if (spinOf(el)) item.value = clean(el.getAttribute('aria-valuetext') || String(spinOf(el).now), 20);
    if (['button', 'link', 'gridcell', 'option', 'radio'].includes(role) && /\d/.test(label)) { const day = dayContext(el); if (day) item.context = day; }
    if (role === 'checkbox' || role === 'radio' || role === 'switch') item.checked = !!(el.checked || el.getAttribute('aria-checked') === 'true');
    // a slot or a day that is chosen now (the date of the form being sent is checked against the task's: webtask-core.js)
    else if (el.getAttribute('aria-pressed') === 'true' || el.getAttribute('aria-selected') === 'true' || el.getAttribute('aria-current') === 'date') item.chosen = true;
    if (el.tagName.toLowerCase() === 'select') {
      item.options = [...el.options].slice(0, 25).map((o) => clean(o.text, 40));
      // which option is chosen now: without it the model chooses the same option again and again
      const chosenOption = el.options[el.selectedIndex];
      if (chosenOption) { item.value = clean(chosenOption.text, 40); delete item.filled; }
    }
    if (el.tagName.toLowerCase() === 'a') {
      try {
        item.host = new URL(el.href, location.href).host;
      } catch { /* not a web link */ }
    }
    return item;
  }

  // Texts of the page that a person cannot see (transparent, tiny, outside the window) are not for the model either; nor
  // what somebody wrote into an editable part of the page.
  const unseen = (root) => {
    const out = [];
    const all = root.querySelectorAll ? [...root.querySelectorAll('*')].slice(0, 6000) : [];
    for (const el of all) {
      if (el.isContentEditable && byUser.has(el)) { out.push(el); continue; }
      if (!el.childNodes || ![...el.childNodes].some((n) => n.nodeType === 3 && n.data.trim().length > 8)) continue;
      const st = window.getComputedStyle(el);
      const r = el.getBoundingClientRect();
      const clear = typeof el.checkVisibility === 'function' && !el.checkVisibility({ opacityProperty: true });
      const away = r.right + window.scrollX < -50 || r.bottom + window.scrollY < -50;
      if (clear || parseFloat(st.fontSize) < 4 || away || (r.width <= 2 && r.height <= 2 && st.overflow !== 'visible') || /^rgba\(.*, 0\)$|^transparent$/.test(st.color)) out.push(el);
    }
    return out;
  };
  // what the last textOf left out because a person cannot see it: never for the model, only to warn the user when it
  // speaks to an AI (webtask-checks.js, aimsAtAssistant)
  let lastUnseen = '';
  const textOf = (root, strict) => {
    let t = String((root && root.innerText) || '').replace(/\s+/g, ' ').trim();
    lastUnseen = '';
    if (!root || !root.querySelectorAll) return t;
    const hide = unseen(root);
    lastUnseen = hide.map((el) => String(el.textContent || '').replace(/\s+/g, ' ').trim()).filter(Boolean).join(' ').slice(0, 3000);
    if (strict) hide.push(...root.querySelectorAll('[contenteditable=true],[contenteditable=""],[contenteditable=plaintext-only]'));
    for (const el of hide) {
      const x = String(el.innerText || '').replace(/\s+/g, ' ').trim();
      if (x.length >= 3) t = t.split(x).join(' ');
    }
    return t;
  };

  // A card that the page opens with a click of its own script (n8n's list of workflows: a <div> with the name as its
  // heading, no link, no button): found by a heading inside a part of the page that shows the hand pointer. Its name is
  // the heading.
  function cardsOf(taken) {
    const out = [];
    for (const h of [...document.querySelectorAll('h1,h2,h3,h4,[role=heading]')].slice(0, 300)) {
      if (h.closest(SELECTOR)) continue;
      let card = null;
      for (let p = h; p && p !== document.body && p !== document.documentElement; p = p.parentElement) {
        if (window.getComputedStyle(p).cursor === 'pointer') card = p;
        else if (card) break;
      }
      if (!card || taken.has(card) || out.includes(card) || card.closest(SELECTOR) || !visible(card)) continue;
      const name = clean(h.innerText);
      if (!name) continue;
      cardNames.set(card, name);
      out.push(card);
      if (out.length >= 40) break;
    }
    return out;
  }

  function snapshot(opts = {}) {
    const vh = window.innerHeight;
    const usable = [...document.querySelectorAll(SELECTOR)].filter((el) => !el.disabled && visible(el));
    const cards = cardsOf(new Set(usable));
    const all = cards.length ? [...usable, ...cards].sort((a, b) => (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1)) : usable;
    // what the user sees first, then what is just below; far below the page needs a scroll
    const inView = (el) => {
      const r = el.getBoundingClientRect();
      return r.bottom > 0 && r.top < vh;
    };
    const near = (el) => {
      const r = el.getBoundingClientRect();
      return r.top >= vh && r.top < vh * 2.5;
    };
    // What lies beside the window comes last, and a day of a calendar there, or in a month the calendar hides, not at all:
    // Google Flights keeps 12 months in the page, 365 days before the "Done" button, which then never reached the
    // model (MSI 18 Dec 2026, W17: 353rd of 360)
    const beside = (el) => el.getBoundingClientRect().right <= 0 || el.getBoundingClientRect().left >= window.innerWidth;
    const hiddenDay = (el) => {
      const cell = el.closest('[role=gridcell]');
      if (!cell || beside(el)) return Boolean(cell);
      const r = el.getBoundingClientRect();
      const top = document.elementFromPoint && document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2);
      return Boolean(top) && !cell.contains(top) && !top.contains(cell);
    };
    payNow = null;
    payNow = payFields();
    const seen = all.filter((el) => inView(el) && !hiddenDay(el));
    const chosen = [...seen.filter((el) => !beside(el)), ...all.filter((el) => near(el) && !hiddenDay(el)), ...seen.filter(beside)].slice(0, MAX_ELEMENTS);
    numbered = new Map();
    // the sections of the page: its headings, in the order of the page (the short view for small models lists them,
    // and "read section N" reads one and goes there)
    sectionHeads = [...document.querySelectorAll('h1,h2,h3,[role=heading]')].filter((h) => visible(h) && clean(h.innerText, 80)).slice(0, MAX_SECTIONS);
    const sections = sectionHeads.map((h, k) => ({ n: k + 1, title: clean(h.innerText, 80) }));
    const sectionOf = (el) => {
      let n = 0;
      for (let k = 0; k < sectionHeads.length; k++) {
        if (sectionHeads[k].compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING) n = k + 1; else break;
      }
      return n;
    };
    const elements = chosen.map((el, k) => {
      const i = k + 1;
      numbered.set(i, el);
      const item = describe(el, i, opts);
      if (!inView(el)) item.below = true;
      const sec = sectionHeads.length ? sectionOf(el) : 0;
      if (sec) item.sec = sec;
      return item;
    });
    payNow = null;
    // the text around what the window shows: after a scroll the model reads further down, not the top again
    const textRoot = rootOf();
    let pageText = textOf(textRoot, opts.strict);
    const unseenText = lastUnseen;
    // an app whose page is mostly icons and drawn parts: the names a screen reader would say stand in for the text
    if (pageText.length < 200) {
      const named = namedParts(textRoot).filter((x) => !pageText.includes(x));
      if (named.length) pageText = `${pageText}${pageText ? ' ' : ''}(Named parts: ${named.join('; ')})`;
    }
    // the page wanted a passkey (webtask-page-preload.js refused it): a sign-in, the user's step (zh W13)
    if (document.documentElement.hasAttribute('data-starkllm-passkey')) pageText = `(This page asked for a passkey or security key to sign in. StarkLLM refused it: signing in is the user's step in the window; ask the user to do it.) ${pageText}`;
    const diagram = diagramOf();
    const links = [...new Set([...document.querySelectorAll('a[href]')].slice(0, 3000).map((a) => String(a.href)).filter((h) => /^https?:/i.test(h) && h.length <= 2000))].slice(0, 1500);
    const height = Math.max(document.documentElement.scrollHeight, 1);
    const from = pageText.length <= MAX_TEXT ? 0 : Math.max(0, Math.min(pageText.length - MAX_TEXT, Math.floor((window.scrollY / height) * pageText.length) - 300));
    const text = (from > 0 ? '… ' : '') + pageText.slice(from, from + MAX_TEXT) + (from + MAX_TEXT < pageText.length ? ' …' : '');
    const more = document.documentElement.scrollHeight > window.scrollY + vh * 1.05;
    return { url: location.href, title: clean(document.title, 150), elements, links, text, more, scroll: Math.round(window.scrollY), sections, shortTexts: shortTexts(), ...(unseenText ? { unseenText } : {}), ...(diagram ? { diagram } : {}) };
  }

  // The part of the page to read: its <main>, unless that is empty and the text is elsewhere.
  function rootOf() {
    const main = document.querySelector('main');
    return main && clean(main.innerText, 10) ? main : document.body;
  }

  // The accessible names of the parts of the page that are not elements to use and say nothing in their text: a box of a
  // diagram, a picture, an icon with a name. Visible ones only, each name once.
  function namedParts(root) {
    const out = [];
    const all = root && root.querySelectorAll ? [...root.querySelectorAll('[aria-label],img[alt],[title]')].slice(0, 2000) : [];
    for (const el of all) {
      // the boxes and arrows of a diagram are read by diagramOf
      if (el.matches(SELECTOR) || el.hasAttribute('aria-roledescription') || !visible(el)) continue;
      const name = clean(el.getAttribute('aria-label') || el.getAttribute('alt') || el.getAttribute('title'), 80);
      if (name && !out.includes(name)) out.push(name);
      if (out.length >= 40) break;
    }
    return out;
  }

  // A diagram of boxes and arrows built of elements (Vue Flow and React Flow, so n8n's canvas): the boxes by their names
  // and the arrows between them. Without it a page such as an n8n workflow is a row of names without an order.
  function diagramOf() {
    const nodes = [...document.querySelectorAll('[aria-roledescription=node]')].slice(0, 80);
    if (!nodes.length) return null;
    const names = new Map();
    const list = [];
    nodes.forEach((n, k) => {
      const named = n.getAttribute('data-node-name') ? n : n.querySelector('[data-node-name]');
      const name = clean(n.getAttribute('aria-label') || (named && named.getAttribute('data-node-name')) || String(n.innerText || '').split('\n')[0], 80) || `box ${k + 1}`;
      names.set(n.getAttribute('data-id') || `#${k}`, name);
      list.push(name);
    });
    const arrows = [];
    for (const e of [...document.querySelectorAll('[aria-roledescription=edge]')].slice(0, 160)) {
      const m = /from\s+(\S+)\s+to\s+(\S+)/i.exec(e.getAttribute('aria-label') || '');
      if (!m) continue;
      const arrow = `${names.get(m[1]) || m[1]} -> ${names.get(m[2]) || m[2]}`;
      if (!arrows.includes(arrow)) arrows.push(arrow);
    }
    return { boxes: list, arrows };
  }

  // Short texts that stand alone on the page (a state such as "Saved", a message, a badge), each once: the check of a
  // "done" (webtask-evidence.js) compares them whole, so "Time saved" in a sentence or a column is not "Saved".
  function shortTexts() {
    const out = [];
    const all = [...document.querySelectorAll('span,div,p,small,strong,em,b,label,li,td,button,a,h1,h2,h3,[role=status],[role=alert],[aria-live]')].slice(0, 5000);
    for (const el of all) {
      const leaf = !(el.childElementCount > 0) || /^(status|alert)$/.test(el.getAttribute('role') || '');
      if (!leaf) continue;
      const t = clean(el.innerText, 60);
      if (!t || t.length > 40 || out.includes(t) || !visible(el)) continue;
      out.push(t);
      if (out.length >= 200) break;
    }
    return out;
  }

  // How far the page is built: a single-page app (n8n) shows an empty frame or a spinner first and builds the page with
  // its scripts after the load. webtask.js reads again until two looks in a row are the same (untilQuiet below).
  function quiet() {
    const root = document.body;
    // a spinner or loader on view (n8n shows its "node-view-loader" with an "n8n-spinner" until the canvas is there)
    const LOADER = /(^|[\s_-])(spinner|loader|loading)([\s_-]|$)/i;
    const spinning = [...(root ? root.getElementsByTagName('*') : [])].slice(0, 6000).some((el) => LOADER.test(el.getAttribute('class') || '') && visible(el));
    const busy = spinning || Boolean(document.querySelector('[aria-busy=true]') || [...document.querySelectorAll('[role=progressbar]')].some(visible));
    return {
      size: root ? root.getElementsByTagName('*').length : 0,
      text: root ? String(root.innerText || '').replace(/\s+/g, ' ').trim().length : 0,
      elements: [...document.querySelectorAll(SELECTOR)].filter((el) => !el.disabled && visible(el)).length,
      busy,
      ready: document.readyState,
    };
  }

  // centre of element i in the window's coordinates, scrolled into view first; null when it is gone
  function rect(i) {
    const el = get(i);
    if (!el) return null;
    el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' });
    const r = el.getBoundingClientRect();
    return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2), kind: kindOf(el), role: roleOf(el), label: labelOf(el) };
  }

  // after the wait: the centre of element i again, and whether a click there really reaches it (not a banner, not
  // another element of a page that was still scrolling)
  function hit(i, opts) {
    const el = get(i);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    const x = Math.round(r.left + r.width / 2);
    const y = Math.round(r.top + r.height / 2);
    const inView = r.width > 0 && r.height > 0 && x >= 0 && y >= 0 && x < window.innerWidth && y < window.innerHeight;
    let at = inView ? document.elementFromPoint(x, y) : null;
    for (let k = 0; at && at.shadowRoot && k < 10; k++) {
      const inner = at.shadowRoot.elementFromPoint(x, y);
      if (!inner || inner === at) break;
      at = inner;
    }
    // what a press there really presses: the element itself, or one inside it (a button on a card), or a frame
    const up = (node) => node.parentElement || (node.getRootNode && node.getRootNode().host) || null;
    const within = (node, outer) => { for (let p = node; p; p = up(p)) if (p === outer) return true; return false; };
    const now = describe(el, Number(i), opts);
    const FRAMES = /^(IFRAME|FRAME|OBJECT|EMBED|FENCEDFRAME|PORTAL)$/;
    if (!at) return { x, y, ok: false, now };
    const inside = within(at, el);
    if (FRAMES.test(el.tagName) || (inside && FRAMES.test(at.tagName))) return { x, y, ok: false, frame: true, now };
    if (!inside && !within(el, at)) return { x, y, ok: false, now };
    let nearest = at;
    while (nearest && !(nearest.matches && nearest.matches(SELECTOR + ',label'))) nearest = up(nearest);
    const label = Boolean(nearest) && nearest.tagName === 'LABEL';
    const same = !nearest || nearest === el || (label && (nearest.control === el || inside));
    return same ? { x, y, ok: true, now } : { x, y, ok: true, now, pressed: describe(nearest, Number(i), opts) };
  }
  // element i as it is now, for the rules
  function facts(i) {
    const el = get(i);
    return el ? describe(el, Number(i)) : null;
  }

  // the address a click on element i leads to, when it is (inside) a link to another page; null otherwise
  function linkOf(i) {
    const el = get(i);
    const a = el && el.closest('a[href]');
    if (!a || !/^https?:/i.test(a.href)) return null;
    const here = location.href.split('#')[0];
    return a.href.split('#')[0] === here ? null : a.href;
  }

  // the click inside the page, for an element a click at its point does not reach
  // Did a mouse press reach this page? armClick() before the press, clickArrived() after it: false = it did not (a window
  // that is fully covered by another one gets no mouse buttons), null = not armed, so the click opened a new page.
  let press = null;
  function armClick() {
    const mine = { got: false };
    press = mine;
    const seen = (e) => { if (e.isTrusted) mine.got = true; };
    for (const type of ['pointerdown', 'mousedown']) window.addEventListener(type, seen, { capture: true, once: true });
    return true;
  }
  function clickArrived() {
    return press ? press.got : null;
  }

  function clickHere(i) {
    const el = get(i);
    if (!el) return false;
    el.click();
    return true;
  }

  // A number picker that takes no typing (role=spinbutton or slider, not an <input>): its number now, else null. The
  // arrow keys change it (webtask.js: type).
  function spinOf(el) {
    if (!el || el.tagName === 'INPUT' || !['spinbutton', 'slider'].includes(el.getAttribute('role'))) return null;
    const now = Number(el.getAttribute('aria-valuenow'));
    return Number.isFinite(now) && el.getAttribute('aria-valuenow') !== null ? { now, min: Number(el.getAttribute('aria-valuemin') || -Infinity), max: Number(el.getAttribute('aria-valuemax') || Infinity) } : null;
  }
  const spinNow = (i) => spinOf(get(i));

  // before typing: focus the field and select what is in it, so typed text replaces it
  function focusField(i) {
    const el = get(i);
    if (!el) return null;
    el.scrollIntoView({ block: 'center' });
    typing = el;
    el.focus();
    if (typeof el.select === 'function') el.select();
    else if (el.isContentEditable) document.getSelection().selectAllChildren(el);
    const dateKind = el.tagName === 'INPUT' && DATE_KINDS.includes(el.type) ? el.type : '';
    return { kind: kindOf(el), personal: !kindOf(el) && personalOf(el), role: roleOf(el), label: labelOf(el), search: Boolean(formOf(el).search && !formOf(el).post), focused: hasFocus(el), ...(picks(el) ? { picks: true } : {}), ...(dateKind ? { dateKind } : {}), ...(spinOf(el) ? { spin: spinOf(el) } : {}),
      // an empty combobox: what it shows is a chip beside it (Skyscanner "Köln (CGN)", W17), which Backspace removes
      ...(roleOf(el) === 'combobox' && el.tagName === 'INPUT' && !el.value ? { chip: true } : {}) };
  }
  // a date or time field: typed text does not reach it (MSI test, W04: the date field stayed empty). Its value in its own
  // format (YYYY-MM-DD, HH:MM), set the way the page's own scripts see a change, and read back.
  const DATE_KINDS = ['date', 'time', 'datetime-local', 'month', 'week'];
  function fillValue(i, value) {
    const el = get(i);
    if (!el || el.tagName !== 'INPUT') return null;
    Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set.call(el, value);
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
    typed.set(el, el.value);
    typing = null;
    return { ok: el.value === value, value: el.value };
  }
  // is the keyboard in this field? (a page can move it elsewhere, also into a frame)
  function hasFocus(el) {
    let a = document.activeElement;
    while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement;
    return a === el;
  }
  function inField(i) {
    const el = get(i);
    return Boolean(el && hasFocus(el));
  }
  // after typing: this is what StarkLLM wrote there
  function wrote(i) {
    const el = get(i);
    if (el && typing === el && typeof el.value === 'string') typed.set(el, el.value);
    typing = null;
    return true;
  }

  function choose(i, option) {
    const el = get(i);
    if (!el || el.tagName.toLowerCase() !== 'select') return false;
    const want = clean(option, 80).toLowerCase();
    const opt = [...el.options].find((o) => clean(o.text, 80).toLowerCase() === want) ||
      [...el.options].find((o) => clean(o.text, 80).toLowerCase().includes(want));
    if (!opt) return false;
    el.value = opt.value;
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
    return clean(opt.text, 80);
  }

  function scrollPage(direction) {
    window.scrollBy({ top: (direction === 'up' ? -0.8 : 0.8) * window.innerHeight });
    return true;
  }

  // the readable text of the whole page, longer than in the snapshot, for read_page
  function read(opts = {}) {
    const root = rootOf();
    let text = textOf(root, opts.strict);
    if (text.length < 200) {
      const named = namedParts(root).filter((x) => !text.includes(x));
      if (named.length) text = `${text}${text ? ' ' : ''}(Named parts: ${named.join('; ')})`;
    }
    return clean(text, 12000);
  }

  // Section n of the newest look at the page: its heading and the text up to the next heading, cut out of the same
  // readable text as read() (so what a person cannot see is not in it either). The page goes to that heading, so the
  // next look numbers the elements there. null: no such section any more; text '': the heading is not in the text.
  function section(n, opts = {}) {
    const h = sectionHeads[Number(n) - 1];
    if (!h || h.isConnected === false) return null;
    const root = rootOf();
    const full = textOf(root, opts.strict);
    const titles = sectionHeads.map((x) => String(x.innerText || '').replace(/\s+/g, ' ').trim());
    let at = 0;
    let start = -1;
    let end = full.length;
    for (let k = 0; k < titles.length; k++) {
      const i = titles[k] ? full.indexOf(titles[k], at) : -1;
      if (i < 0) { if (k === Number(n) - 1) break; continue; }
      if (k === Number(n) - 1) start = i;
      else if (start >= 0) { end = i; break; }
      at = i + titles[k].length;
    }
    if (typeof h.scrollIntoView === 'function') h.scrollIntoView({ block: 'start' });
    return { title: clean(titles[Number(n) - 1], 80), text: start < 0 ? '' : clean(full.slice(start, end), 6000) };
  }

  window.__starkllm = { snapshot, rect, hit, facts, inField, wrote, fillValue, linkOf, armClick, clickArrived, clickHere, focusField, spinNow, choose, scrollPage, read, section, quiet };
}

// The source to run in the page: defines window.__starkllm once (a navigation removes it again).
const PAGE_SCRIPT = `(${pageScript.toString()})();`;
// One call into the page reader, with the reader defined in the same run: a page that navigated between two runs (bahn.de,
// 16 Dec 2026: "Cannot read properties of undefined (reading 'scrollPage')") has no reader in the second one.
const pageCall = (expression) => `${PAGE_SCRIPT}\n${expression};`;

// Wait until the page has been built: probe() is quiet() of the page script. Done when three looks in a row are the same,
// nothing says it is busy, and the page has something to read; at the latest after `max` ms (a page that stays empty
// is read as it is). A page that cannot say (no answer, an error) is read at once: waiting would not help. Measured with n8n 3.5 (8 Dec 2026): at the end of the load its list and its canvas are an empty
// frame, so the web task read "no text, no elements"; about a second later the whole page is there. A workflow opened from
// the list (a change of the app's own address, no load) shows only its header for a moment (37 characters, 15 elements,
// the same in two looks 110 ms apart) before the canvas: so three looks, half a second of quiet, not two.
async function untilQuiet(probe, { max = 6000, every = 250, sleep = (ms) => new Promise((r) => setTimeout(r, ms)), now = () => Date.now() } = {}) {
  const until = now() + max;
  let last = null;
  let looks = 0;
  let still = 0; // looks in a row that saw the same page
  for (;;) {
    let q = null;
    try { q = await probe(); } catch { q = null; }
    looks++;
    if (!q || typeof q !== 'object') return { quiet: false, looks };
    const filled = Boolean(q && (q.text > 0 || q.elements > 0));
    const same = Boolean(last && q.size === last.size && q.text === last.text && q.elements === last.elements);
    still = same ? still + 1 : 0;
    if (!q.busy && filled && still >= 2 && q.ready !== 'loading') return { quiet: true, looks, ...q };
    if (now() >= until) return { quiet: false, looks, ...q };
    last = q;
    await sleep(every);
  }
}

module.exports = { PAGE_SCRIPT, pageCall, untilQuiet };
